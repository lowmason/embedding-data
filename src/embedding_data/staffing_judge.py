'''Score the sealed staffing fixture using equal industry weights and coordinated replicates.'''

import math
from collections import defaultdict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from embedding_data.acs_target_contract import REPLICATES
from embedding_data.staffing_evidence import (
    EvidenceSource,
    FixtureApproval,
    OpeningReceipt,
    OpeningRequest,
    StaffingRefused,
    open_staffing_evidence,
)
from embedding_data.staffing_panel import StatKey, read_replicates, read_staffing_panel
from embedding_data.staffing_predictions import FrozenInputs, PairPanel, make_pairs

_PUBLISHED = 257
_MIN_USABLE = 232
_MIN_GAIN = Fraction(1, 50)


@dataclass(frozen=True)
class Decision:
    positive: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ScoreSummary:
    waterfall: tuple[int, int, int, int]
    exclusions: Mapping[str, int]
    pair_count: int
    candidate_score_ties: int
    reference_score_ties: int
    coverage: float
    decision: Decision
    candidate_mean: float | None = None
    reference_mean: float | None = None
    delta: float | None = None
    replicate_se: float | None = None
    replicate_range: tuple[float, float] | None = None
    replicate_positive: int | None = None


@dataclass(frozen=True)
class FixtureReport:
    receipt: OpeningReceipt
    summary: ScoreSummary
    evidence_kind: Literal['fixture'] = 'fixture'


def concordance_credit(observed_order: int, predicted_order: int) -> int:
    '''Return half-point units for sign orders in {-1, 0, 1}.'''
    return 1 + observed_order * predicted_order


def staffing_decision(
    usable: int, delta: Fraction | None, replicate_deltas: tuple[Fraction, ...],
) -> Decision:
    if not usable:
        return Decision(False, ('no_usable_pairs',))
    reasons = []
    if usable < _MIN_USABLE:
        reasons.append('coverage_below_floor')
    if delta is None or delta < _MIN_GAIN:
        reasons.append('gain_below_floor')
    if len(replicate_deltas) != len(REPLICATES):
        reasons.append('replicate_integrity')
    elif min(replicate_deltas) <= 0:
        reasons.append('replicates_not_all_positive')
    return Decision(not reasons, tuple(reasons))


def _required_keys(panel):
    return frozenset(point.key for pair in panel.pairs for point in (pair.left, pair.right))


def _replicate_value(value):
    if isinstance(value, int) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, float) and math.isfinite(value):
        return float(value)
    raise StaffingRefused('replicate_integrity')


def _required_vectors(panel, replicates):
    vectors = {}
    for key in _required_keys(panel):
        vector = replicates.get(key)
        if not isinstance(vector, tuple) or len(vector) != len(REPLICATES):
            raise StaffingRefused('replicate_integrity')
        vectors[key] = tuple(_replicate_value(value) for value in vector)
    return vectors


def _industry_credits(pairs, replicates):
    candidate = reference = 0
    differences = [0] * len(REPLICATES)
    for pair in pairs:
        left, right = pair.left, pair.right
        order = int(left.value > right.value) - int(left.value < right.value)
        candidate += concordance_credit(order, pair.candidate_order)
        reference += concordance_credit(order, pair.reference_order)
        for index, (a, b) in enumerate(zip(replicates[left.key], replicates[right.key])):
            order = (a > b) - (a < b)
            differences[index] += (
                concordance_credit(order, pair.candidate_order)
                - concordance_credit(order, pair.reference_order)
            )
    return candidate, reference, differences


def score_staffing(
    pairs: PairPanel, replicates: Mapping[StatKey, tuple[float, ...]],
) -> ScoreSummary:
    counts = dict(
        waterfall=(pairs.published, pairs.screened, pairs.mapped, pairs.usable),
        exclusions=pairs.exclusions,
        pair_count=len(pairs.pairs),
        candidate_score_ties=sum(p.candidate_order == 0 for p in pairs.pairs),
        reference_score_ties=sum(p.reference_order == 0 for p in pairs.pairs),
        coverage=pairs.usable / _PUBLISHED,
    )
    if not pairs.pairs:
        return ScoreSummary(**counts, decision=staffing_decision(0, None, ()))

    vectors = _required_vectors(pairs, replicates)
    industries = defaultdict(list)
    for pair in pairs.pairs:
        industries[pair.left.industry].append(pair)

    candidate_mean = reference_mean = Fraction()
    replicate_means = [Fraction()] * len(REPLICATES)
    for industry_pairs in industries.values():
        candidate, reference, differences = _industry_credits(industry_pairs, vectors)
        # Every industry's half-point counts receive the same total weight across its pairs.
        denominator = 2 * len(industry_pairs) * len(industries)
        candidate_mean += Fraction(candidate, denominator)
        reference_mean += Fraction(reference, denominator)
        for index, difference in enumerate(differences):
            replicate_means[index] += Fraction(difference, denominator)

    delta = candidate_mean - reference_mean
    variance = Fraction(4, len(REPLICATES)) * sum((r - delta) ** 2 for r in replicate_means)
    return ScoreSummary(
        **counts, decision=staffing_decision(pairs.usable, delta, tuple(replicate_means)),
        candidate_mean=float(candidate_mean), reference_mean=float(reference_mean),
        delta=float(delta), replicate_se=math.sqrt(variance),
        replicate_range=(float(min(replicate_means)), float(max(replicate_means))),
        replicate_positive=sum(r > 0 for r in replicate_means),
    )


def evaluate_fixture(
    request: OpeningRequest, approval: FixtureApproval | None, source: EvidenceSource,
    frozen: FrozenInputs, record_opening: Callable[[OpeningRequest], None],
) -> FixtureReport:
    if frozen.identity != request.frozen:
        raise StaffingRefused('frozen_identity')
    with open_staffing_evidence(request, approval, source, record_opening) as evidence:
        panel = read_staffing_panel(evidence)
        if len(panel.published_industries) != _PUBLISHED:
            raise StaffingRefused('published_roster')
        pairs = make_pairs(panel, frozen)
        replicates = read_replicates(evidence, _required_keys(pairs))
        return FixtureReport(evidence.receipt, score_staffing(pairs, replicates))
