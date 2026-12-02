'''Shared coverage and paired agreement on the sealed, published commuting-flow panel.'''

import json
import os
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import asdict, dataclass
from fractions import Fraction
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from tempfile import NamedTemporaryFile

import polars as pl

from .acs_target_contract import STAT_KEY_COLUMNS
from .acs_target_estimation import REPLICATE_COUNT, replicate_se
from .geography_flow_evidence import (
    PRODUCT_ID,
    REQUIRED_MEMBERS,
    EndpointKey,
    EvidenceSelection,
    FlowRefused,
    PublishedPanel,
    authenticate_evidence,
    read_panel,
    read_replicates,
    require_fixture_run,
)
from .geography_flow_prediction import FrozenPredictors, PredictionSelection, load_predictors

COUNT_FLOOR = 32
INTERVAL_MULTIPLIER = Fraction(49, 25)
ORIGIN_FIELDS = ['unit_a_type', 'origin_state_fips', 'origin_area_code', 'origin_puma_vintage']
DESTINATION_FIELDS = ['unit_b_type', 'destination_state_fips', 'destination_area_code',
                      'destination_puma_vintage']
STAGES = ('published', 'floor', 'endpoint', 'scored')


@dataclass(frozen=True)
class CoverageMinimums:
    min_origins: int = 2_216
    min_cells: int = 5_805

    def allows(self, origins: int, cells: int) -> bool:
        return (origins > 0 and cells > 0 and origins >= self.min_origins
                and cells >= self.min_cells)


@dataclass(frozen=True)
class CoverageResult:
    passed: bool
    summary: dict
    scored_destinations_by_origin: Mapping[EndpointKey, int]
    score_cells: pl.DataFrame


@dataclass
class _Tally:
    cells: int = 0
    support: int = 0

    def add(self, support):
        self.cells += 1
        self.support += support


class _Audit:
    def __init__(self):
        self.stages = {stage: _Tally() for stage in STAGES}
        self.origins = {stage: set() for stage in STAGES}
        self.losses = defaultdict(_Tally)
        self.model_losses = {model: defaultdict(_Tally) for model in ('reference', 'candidate')}

    def record(self, origin, support, last_stage, reason, model_reasons):
        for stage in STAGES:
            self.stages[stage].add(support)
            self.origins[stage].add(origin)
            if stage == last_stage:
                break
        if reason is not None:
            self.losses[reason].add(support)
        for model, gap in zip(self.model_losses, model_reasons, strict=True):
            if gap:
                self.model_losses[model][gap].add(support)

    def summary(self):
        return {
            'stages': {k: {'origins': len(self.origins[k]), **asdict(v)}
                       for k, v in self.stages.items()},
            'losses': {k: asdict(v) for k, v in self.losses.items()},
            'model_losses': {model: {k: asdict(v) for k, v in reasons.items()}
                             for model, reasons in self.model_losses.items()},
        }


def _reasons(stage, reasons):
    return tuple(f'{stage}_{r}' if r else None for r in reasons)


def _retention(stages):
    scored = stages['scored']
    fractions = {}
    for base in ('published', 'floor'):
        measures = ('origins', 'cells', 'support') if base == 'published' else ('cells', 'support')
        for measure in measures:
            denominator = stages[base][measure]
            fraction = scored[measure] / denominator if denominator else None
            fractions[f'{measure}_of_{base}'] = fraction
    return fractions


@dataclass(frozen=True)
class _Disposition:
    last_stage: str
    loss: str | None = None
    model_losses: tuple[str | None, str | None] = (None, None)
    shares: tuple[float, float] | None = None


def _origin_cells(origin, rows, predictors):
    origin_gaps = prediction = None
    for index, _, workplace, support in rows:
        destination = EndpointKey(*(workplace[k] for k in DESTINATION_FIELDS))
        if support < COUNT_FLOOR:
            yield index, destination, support, _Disposition('published', 'below_floor')
            continue

        if origin_gaps is None:
            origin_gaps = _reasons('origin', predictors.endpoint_disposition(origin, 'origin'))
        workplace_gaps = _reasons('workplace', predictors.endpoint_disposition(
            destination, 'workplace'))
        # If both endpoints fail, count this cell once, with origin taking precedence.
        endpoint_reason = next((r for r in (*origin_gaps, *workplace_gaps) if r), None)
        if endpoint_reason:
            model_gaps = tuple(o or w for o, w in zip(origin_gaps, workplace_gaps, strict=True))
            yield index, destination, support, _Disposition('floor', endpoint_reason, model_gaps)
            continue

        if prediction is None:
            prediction = predictors.predict_origin(origin)
        gaps = _reasons('full_frame', (prediction.reference_reason, prediction.candidate_reason))
        if gaps[0] or gaps[1]:
            disposition = _Disposition('endpoint', gaps[0] or gaps[1], gaps)
        else:
            shares = prediction.reference[destination], prediction.candidate[destination]
            disposition = _Disposition('scored', shares=shares)
        yield index, destination, support, disposition


def build_coverage(panel: PublishedPanel, predictors: FrozenPredictors,
                   minimums: CoverageMinimums) -> CoverageResult:
    '''Audit the original domain first, then classify each cell at its first shared loss.'''
    cells = panel.cells
    published_destinations = {EndpointKey(*row) for row in
                              cells.select(DESTINATION_FIELDS).unique().iter_rows()}
    if not published_destinations.issubset(predictors.frame):
        raise FlowRefused('frame_compatibility')

    overall = _Audit()
    by_state = defaultdict(_Audit)
    counts_by_origin = {}
    indices, reference, candidate = [], [], []
    rows = (cells.select(pl.struct(ORIGIN_FIELDS).alias('origin'),
                         pl.struct(DESTINATION_FIELDS).alias('destination'), 'n_unweighted')
            .with_row_index().sort('origin').iter_rows())
    for native, group in groupby(rows, key=itemgetter(1)):
        origin = EndpointKey(*(native[k] for k in ORIGIN_FIELDS))
        scopes = overall, by_state[origin.state_fips]
        destinations = set()
        for index, destination, support, result in _origin_cells(origin, group, predictors):
            for audit in scopes:
                audit.record(origin, support, result.last_stage, result.loss, result.model_losses)
            if result.shares is not None:
                indices.append(index)
                reference.append(result.shares[0])
                candidate.append(result.shares[1])
                destinations.add(destination)
        counts_by_origin[origin] = len(destinations)

    score_cells = cells[indices].with_columns(pl.Series('reference_share', reference, pl.Float64),
                                              pl.Series('candidate_share', candidate, pl.Float64))
    summary = overall.summary()
    scored = summary['stages']['scored']
    passed = minimums.allows(scored['origins'], scored['cells'])
    histogram = Counter(counts_by_origin.values())
    summary.update(
        by_origin_state={state: audit.summary() for state, audit in by_state.items()},
        retention=_retention(summary['stages']),
        scored_destinations_histogram={str(n): histogram[n] for n in sorted(histogram)},
        minimums=asdict(minimums), passed=passed,
    )
    return CoverageResult(passed, summary, counts_by_origin, score_cells)


def require_score_cells(coverage: CoverageResult) -> pl.DataFrame:
    if not coverage.passed or coverage.score_cells.is_empty():
        raise FlowRefused('coverage_minimum')
    return coverage.score_cells


@dataclass(frozen=True)
class ScoreResult:
    reference_loss_pp: float
    candidate_loss_pp: float
    improvement_pp: float
    se_pp: float | None
    interval_pp: tuple[float, float] | None
    decision: str
    undefined_replicate_reasons: Mapping[str, int]


def _attach_replicates(cells, replicates):
    keys = [*STAT_KEY_COLUMNS, 'product_id']
    schema = replicates.schema
    if (any(schema.get(key) != cells.schema[key] for key in keys)
            or not schema.get('replicate', pl.Null).is_integer()):
        raise FlowRefused('replicate_key')
    if (schema.get('estimate') not in (pl.Float64, pl.Float32, pl.Null)
            or any(schema.get(key) not in (pl.String, pl.Null) for key in ('status', 'reason'))):
        raise FlowRefused('replicate_status')
    vectors = replicates.group_by(keys).agg(
        pl.col('replicate').sort(), pl.col('estimate').sort_by('replicate'))
    joined = cells.join(vectors, on=keys, how='inner')
    if joined.height != cells.height or joined.height != vectors.height:
        raise FlowRefused('replicate_key')
    required = pl.lit(list(range(1, REPLICATE_COUNT + 1)))
    if not joined.select(pl.col('replicate').eq(required).all()).item():
        raise FlowRefused('replicate_key')
    return joined


def _undefined_reasons(replicates):
    status, estimate, reason = pl.col('status'), pl.col('estimate'), pl.col('reason')
    defined = (status == 'defined') & estimate.is_finite() & reason.is_null()
    undefined = (status.is_in(['zero_denominator', 'nonfinite_ratio'])
                 & estimate.is_null() & (reason == status))
    if not replicates.select((defined | undefined).fill_null(False).all()).item():
        raise FlowRefused('replicate_status')
    return dict(replicates.filter(undefined).group_by('reason').len().iter_rows())


def _origin_losses(rows):
    '''Average each model's errors over this origin for the point and each replicate.'''
    _, references, candidates, cell_samples = zip(*rows, strict=True)
    predictions = tuple(map(Fraction, references)), tuple(map(Fraction, candidates))
    for sample in zip(*cell_samples, strict=True):
        truths = tuple(map(Fraction, sample))
        yield tuple(sum(abs(pred - truth) for pred, truth in zip(model, truths, strict=True))
                    / len(truths) for model in predictions)


def _panel_losses(panel, include_replicates):
    # Exact binary fractions keep even extreme signed estimates and avoid artificial sampling
    # variance when identical numbers are reduced in a different order across replicates.
    sample_columns = ['value', 'estimate'] if include_replicates else ['value']
    rows = panel.select(pl.struct(ORIGIN_FIELDS).alias('origin'), 'reference_share',
                        'candidate_share', pl.concat_list(sample_columns).alias('samples'))
    rows = rows.sort('origin').iter_rows()
    sample_count = 1 + REPLICATE_COUNT if include_replicates else 1
    sums = [[Fraction(), Fraction()] for _ in range(sample_count)]
    for origin_count, (_, group) in enumerate(groupby(rows, key=itemgetter(0)), start=1):
        for total, (reference, candidate) in zip(sums, _origin_losses(group), strict=True):
            total[0] += reference
            total[1] += candidate
    return [(reference / origin_count, candidate / origin_count) for reference, candidate in sums]


def _paired_uncertainty(point_contrast, replicate_losses):
    deviations = tuple(ref - cand - point_contrast for ref, cand in replicate_losses)
    scale = max(map(abs, deviations))
    if not scale:
        return Fraction(), Fraction()
    # Scaling preserves tiny deviations in the shared floating-point SE implementation.
    scaled = tuple(float(deviation / scale) for deviation in deviations)
    se = scale * Fraction(replicate_se(0.0, scaled))
    variance = Fraction(4, REPLICATE_COUNT) * sum(d * d for d in deviations)
    return se, INTERVAL_MULTIPLIER**2 * variance


def _interval_pp(point, se, radius_squared):
    if not se:
        point_pp = float(100 * point)
        return point_pp, point_pp
    radius = INTERVAL_MULTIPLIER * se
    far = abs(point) + radius
    # Rationalize the difference so square-root rounding cannot reverse its sign at zero.
    near = (point**2 - radius_squared) / far
    if radius**2 == radius_squared:
        # Preserve a touch when the center is exactly the binary64 rounding of the known
        # decimal radius. Normalize first to keep subnormal percentage-point endpoints.
        exponent = radius.numerator.bit_length() - radius.denominator.bit_length()
        unit = Fraction(2) ** exponent
        if abs(point) == unit * Fraction(float(radius / unit)):
            near = Fraction()
            far = 2 * abs(point)
    lower, upper = (-far, -near) if point < 0 else (near, far)
    return float(100 * lower), float(100 * upper)


def score_panel(coverage: CoverageResult, replicates: pl.DataFrame) -> ScoreResult:
    '''Compare frozen predictions with the published shares on the same fixed panel.

    The approximate normal interval uses paired ACS sampling uncertainty conditional on the
    panel. It omits mapping, artifact and panel selection uncertainty. Absolute-error ties
    can also affect the normal approximation.
    '''
    panel = _attach_replicates(require_score_cells(coverage), replicates)
    reasons = _undefined_reasons(replicates)
    point, *replicate_losses = _panel_losses(panel, include_replicates=not reasons)
    reference, candidate = point
    improvement = reference - candidate
    losses_pp = (float(100 * reference), float(100 * candidate), float(100 * improvement))
    if reasons:
        return ScoreResult(*losses_pp, None, None, 'inconclusive', reasons)

    se, radius_squared = _paired_uncertainty(improvement, replicate_losses)
    lower, upper = _interval_pp(improvement, se, radius_squared)
    decision = 'inconclusive'
    if lower > 0:
        decision = 'candidate_better'
    elif upper < 0:
        decision = 'reference_better'
    return ScoreResult(*losses_pp, float(100 * se), (lower, upper), decision, reasons)


@dataclass(frozen=True)
class EvaluationResult:
    status: str
    reason: str | None
    coverage: dict | None
    score: ScoreResult | None


def _write_event(stream, event):
    stream.write(json.dumps(event, allow_nan=False, sort_keys=True) + '\n')
    stream.flush()
    os.fsync(stream.fileno())


def _publish_terminal(log_path, start, terminal, authenticated_files=()):
    # The public start survives a failed write, flush, fsync, close or replacement.
    private = NamedTemporaryFile(mode='w', encoding='utf-8', dir=log_path.parent,
                                prefix='.opening-', delete=False)
    try:
        with private:
            _write_event(private, start)
            _write_event(private, terminal)
        for files in authenticated_files:
            files.recheck()
        os.replace(private.name, log_path)
    except BaseException:
        with suppress(OSError):
            os.unlink(private.name)
        raise


def _rules(minimums):
    return {
        'measure': 'forward_share', 'policy': 'strict', 'view': 'observed',
        'universe': 'civilian_employed', 'period': [2023, 2024], 'count_floor': COUNT_FLOOR,
        'minimums': asdict(minimums), 'size_flag': 'size_gate_pending',
        'denominator': 'original_published', 'frame': 'complete_2020_domestic_workplace_pumas',
        'paired_coverage': 'shared_cells_complete_frame_both_models',
        'reference': 'distance_jobs_gravity', 'candidate': 'reference_plus_directed_bilinear',
        'loss': 'mean_origin_mean_absolute_share_error', 'scale': 'percentage_points',
        'contrast': 'reference_minus_candidate', 'replicates': REPLICATE_COUNT,
        'variance_factor': '4/80', 'interval_multiplier': float(INTERVAL_MULTIPLIER),
        'margin_pp': 0, 'undefined_replicate': 'point_only_inconclusive',
    }


def _log_pin(value):
    # Only detached digests belong in the audit trail, including on a malformed selection.
    return value if isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) else None


def _member_digests(files):
    return {name: record['sha256'] for name, record in files.records.items()}


def _evaluate_opening(evidence, prediction, minimums, verified):
    summary = None

    def record_digests(files):
        verified['prediction'] = {'package_sha256': prediction.package_sha256,
                                  'members': _member_digests(files)}

    try:
        predictors = load_predictors(prediction, on_authenticated=record_digests)
        verified['prediction']['package_id'] = predictors.files.manifest['package_id']
        authenticated = authenticate_evidence(evidence)
        verified['evidence'] = {'outputs_sha256': evidence.outputs_sha256,
                                'members': _member_digests(authenticated.files)}
        panel = read_panel(authenticated)
        coverage = build_coverage(panel, predictors, minimums)
        summary = coverage.summary
        replicates = read_replicates(authenticated, require_score_cells(coverage))
        score = score_panel(coverage, replicates)
        files = authenticated.files, predictors.files
        return EvaluationResult('scored', None, summary, score), files
    except FlowRefused as error:
        return EvaluationResult('refused', error.reason, summary, None), ()
    except (OSError, ValueError, OverflowError, pl.exceptions.PolarsError):
        # A decoder may discover malformed column pages only when reading the selected rows.
        return EvaluationResult('refused', 'input_format', summary, None), ()


def evaluate_fixture(evidence: EvidenceSelection, prediction: PredictionSelection, *,
                     minimums: CoverageMinimums, log_path: Path) -> EvaluationResult:
    '''Open one trusted synthetic selection and publish an aggregate after its terminal event.'''
    try:
        require_fixture_run(evidence.run_id)
    except FlowRefused as error:
        return EvaluationResult('refused', error.reason, None, None)

    metadata = {
        'purpose': 'fixture_software_check', 'spec': 'specs/geography-flow.md',
        'spec_base': '24a8b250aafe6e5ad9fe5beef3a3befb03d5d1d1', 'product_id': PRODUCT_ID,
        'run_id': evidence.run_id, 'source_attribution': 'IPUMS USA',
    }
    expected = {
        'outputs_sha256': _log_pin(evidence.outputs_sha256),
        'package_sha256': _log_pin(prediction.package_sha256),
        'members': {name: _log_pin(evidence.member_pins[name]) for name in REQUIRED_MEMBERS
                    if isinstance(evidence.member_pins, Mapping) and name in evidence.member_pins},
    }
    start = metadata | {'event': 'start', 'rules': _rules(minimums),
                        'expected': expected, 'status': 'started'}
    try:
        with log_path.open('x', encoding='utf-8') as stream:
            _write_event(stream, start)
        verified = {}
        result, files = _evaluate_opening(evidence, prediction, minimums, verified)
        terminal = metadata | {'event': 'terminal', 'verified': verified}
        try:
            _publish_terminal(log_path, start, terminal | asdict(result), files)
        except FlowRefused as error:
            result = EvaluationResult('refused', error.reason, result.coverage, None)
            _publish_terminal(log_path, start, terminal | asdict(result))
    except (OSError, ValueError):
        return EvaluationResult('refused', 'opening_log', None, None)
    return result
