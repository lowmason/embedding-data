'''Shared-coverage checks on synthetic published flows and independent workplace frames.'''

import json
import math
import random
from dataclasses import asdict, replace
from pathlib import Path

import polars as pl
import pytest
from geography_flow_fixtures import (
    DEFAULT_FLOWS,
    PRODUCT_ID,
    SCORE_FLOWS,
    repin_evidence,
    repin_predictors,
    write_evidence,
    write_opening,
    write_predictors,
)

from embedding_data import geography_flow as flow
from embedding_data.acs_target_contract import STAT_KEY_COLUMNS
from embedding_data.geography_flow_evidence import (
    EndpointKey,
    FlowRefused,
    authenticate_evidence,
    read_panel,
    read_replicates,
)
from embedding_data.geography_flow_prediction import FrozenPredictors, load_predictors

FOUR_ORIGINS = (
    ('01', '01', 32, '1', '7'), ('01', '02', 40, '2', '7'), ('01', '04', 31, '4', '7'),
    ('02', '01', 32, '8', '8'), ('04', '02', 31, '3', '3'), ('05', '02', 32, '5', '5'),
)


def panel_at(root, flows=DEFAULT_FLOWS):
    return read_panel(authenticate_evidence(write_evidence(root, flows=flows)))


def set_gap(package, role, state, field):
    path = package.root / 'features.parquet'
    rows = pl.read_parquet(path)
    match = (pl.col('role') == role) & (pl.col('state_fips') == state)
    rows.with_columns(pl.when(match).then(None).otherwise(pl.col(field)).alias(field)
                      ).write_parquet(path)
    return load_predictors(repin_predictors(package))


def counts(origins, cells, support):
    return {'origins': origins, 'cells': cells, 'support': support}


def loss(cells, support):
    return {'cells': cells, 'support': support}


def test_audit_precedes_floor(tmp_path, monkeypatch):
    flows = (*DEFAULT_FLOWS[:2], ('02', '01', 40, '0.2', '0.4'), ('02', '05', 31, '0.2', '0.4'))
    panel = panel_at(tmp_path / 'evidence', flows)
    predictors = load_predictors(write_predictors(tmp_path / 'predictors'))
    monkeypatch.setattr(FrozenPredictors, 'predict_origin',
                        lambda *_: pytest.fail('predicted before compatibility audit'))
    with pytest.raises(FlowRefused, match='^frame_compatibility$'):
        flow.build_coverage(panel, predictors, flow.CoverageMinimums(1, 1))


@pytest.mark.parametrize('field,reason,models', [
    ('vector', 'missing_vector', ('candidate',)),
    ('jobs', 'missing_jobs', ('reference', 'candidate')),
], ids=['candidate-vector', 'both-jobs'])
def test_frame_only_gap_blocks_every_affected_origin(tmp_path, field, reason, models):
    predictors = set_gap(write_predictors(tmp_path / 'predictors'), 'workplace', '04', field)
    result = flow.build_coverage(panel_at(tmp_path / 'evidence'), predictors,
                                 flow.CoverageMinimums(1, 1))
    assert not result.passed
    assert result.score_cells.is_empty()
    assert list(result.scored_destinations_by_origin.values()) == [0, 0]
    summary = result.summary
    assert summary['stages']['endpoint'] == counts(2, 2, 72)
    assert summary['stages']['scored'] == counts(0, 0, 0)
    reason = 'full_frame_' + reason
    assert summary['losses'] == {'below_floor': loss(1, 31), reason: loss(2, 72)}
    assert summary['by_origin_state']['02']['losses'] == {reason: loss(1, 40)}
    for model, reasons in summary['model_losses'].items():
        assert reasons == ({reason: loss(2, 72)} if model in models else {})


def test_shared_coverage_retains_zero_cell_origins(tmp_path):
    panel = panel_at(tmp_path / 'evidence', FOUR_ORIGINS)
    predictors = load_predictors(write_predictors(tmp_path / 'predictors', extra_origins=('04',)))
    result = flow.build_coverage(panel, predictors, flow.CoverageMinimums(2, 3))
    assert result.passed
    assert result.scored_destinations_by_origin == {
        EndpointKey('residence_puma', state, '00001', 2020): n
        for state, n in zip(('01', '02', '04', '05'), (2, 1, 0, 0), strict=True)
    }
    summary = result.summary
    assert set(summary) == {'stages', 'losses', 'model_losses', 'by_origin_state', 'retention',
                            'scored_destinations_histogram', 'minimums', 'passed'}
    assert summary['minimums'] == {'min_origins': 2, 'min_cells': 3}
    assert summary['passed'] is True
    assert summary['stages'] == {
        'published': counts(4, 6, 198), 'floor': counts(3, 4, 136),
        'endpoint': counts(2, 3, 104), 'scored': counts(2, 3, 104),
    }
    assert summary['scored_destinations_histogram'] == {'0': 2, '1': 1, '2': 1}
    assert summary['retention'] == {
        'origins_of_published': 0.5, 'cells_of_published': 0.5, 'cells_of_floor': 0.75,
        'support_of_published': 104 / 198, 'support_of_floor': 104 / 136,
    }
    endpoint_loss = {'origin_missing': loss(1, 32)}
    assert summary['losses'] == {'below_floor': loss(2, 62), **endpoint_loss}
    assert summary['model_losses'] == {'reference': endpoint_loss, 'candidate': endpoint_loss}
    states = summary['by_origin_state']
    assert set(states) == {'01', '02', '04', '05'}
    assert states['01']['losses'] == states['04']['losses'] == {'below_floor': loss(1, 31)}
    assert states['05']['losses'] == endpoint_loss
    assert states['02']['losses'] == {}
    for state, expected in zip(('01', '02', '04', '05'),
                               [counts(1, 2, 72), counts(1, 1, 32), counts(0, 0, 0),
                                counts(0, 0, 0)], strict=True):
        assert states[state]['stages']['scored'] == expected
        assert set(states[state]) == {'stages', 'losses', 'model_losses'}
    for stage, totals in summary['stages'].items():
        for name, value in totals.items():
            assert sum(s['stages'][stage][name] for s in states.values()) == value
    scored = flow.require_score_cells(result)
    expected = panel.cells.filter(pl.col('n_unweighted') >= 32,
                                  pl.col('origin_state_fips') != '05')
    assert scored.select(panel.cells.columns).sort(STAT_KEY_COLUMNS).equals(
        expected.sort(STAT_KEY_COLUMNS))
    assert scored.select('product_id').unique().item() == PRODUCT_ID
    assert scored.sort('unit_a', 'unit_b')['reference_share'].to_list() == pytest.approx([1/3] * 3)
    assert scored.sort('unit_a', 'unit_b')['candidate_share'].to_list() == pytest.approx(
        [1/7, 2/7, 4/7])


@pytest.mark.parametrize('origins,cells,passed', [
    (2216, 5805, True), (2215, 5805, False), (2216, 5804, False),
    (2217, 5806, True),
], ids=['on-both', 'one-fewer-origin', 'one-fewer-cell', 'above-both'])
def test_coverage_minimum_boundaries(origins, cells, passed):
    assert flow.CoverageMinimums().allows(origins, cells) is passed


@pytest.mark.parametrize('mode', ['below-minimum', 'empty', 'all-below-floor'])
def test_require_score_cells_refuses_unscoreable_panel(tmp_path, mode):
    panel = panel_at(tmp_path / 'evidence')
    predictors = load_predictors(write_predictors(tmp_path / 'predictors'))
    minimums = flow.CoverageMinimums(2, 3)
    if mode == 'empty':
        panel = replace(panel, cells=panel.cells.clear())
        minimums = flow.CoverageMinimums(0, 0)
    if mode == 'all-below-floor':
        panel = replace(panel, cells=panel.cells.with_columns(pl.lit(31).alias('n_unweighted')))
    result = flow.build_coverage(panel, predictors, minimums)
    assert not result.passed
    if mode == 'empty':
        assert set(result.summary['retention'].values()) == {None}
        with pytest.raises(FlowRefused, match='^coverage_minimum$'):
            flow.require_score_cells(replace(result, passed=True))
    if mode == 'below-minimum':
        assert result.score_cells.height == 2
    if mode == 'all-below-floor':
        assert result.summary['retention']['cells_of_floor'] is None
        assert result.summary['retention']['support_of_published'] == 0.
    with pytest.raises(FlowRefused, match='^coverage_minimum$'):
        flow.require_score_cells(result)


def test_surviving_probabilities_invariant_to_floor(tmp_path):
    panel = panel_at(tmp_path / 'evidence')
    promoted = replace(panel, cells=panel.cells.with_columns(pl.col('n_unweighted').clip(32)))
    predictors = load_predictors(write_predictors(tmp_path / 'predictors'))
    original, expanded = (flow.require_score_cells(flow.build_coverage(
        p, predictors, flow.CoverageMinimums(1, 1))) for p in (panel, promoted))
    assert (original.height, expanded.height) == (2, 3)
    common = expanded.join(original.select(STAT_KEY_COLUMNS), on=STAT_KEY_COLUMNS, how='semi')
    columns = [*STAT_KEY_COLUMNS, 'value', 'denominator_mass',
               'reference_share', 'candidate_share']
    assert original.select(columns).sort(STAT_KEY_COLUMNS).equals(
        common.select(columns).sort(STAT_KEY_COLUMNS))


@pytest.mark.parametrize('role,state,field,expected', [
    ('origin', '02', 'vector', 'origin_missing_vector'),
    ('workplace', '01', 'latitude_deg', 'workplace_missing_point'),
], ids=['candidate-origin', 'both-workplace'])
def test_endpoint_losses_precede_full_frame_losses(tmp_path, role, state, field, expected):
    predictors = set_gap(write_predictors(tmp_path / 'predictors'), role, state, field)
    result = flow.build_coverage(panel_at(tmp_path / 'evidence'), predictors,
                                 flow.CoverageMinimums(1, 1))
    assert result.summary['by_origin_state']['02']['losses'] == {expected: loss(1, 40)}
    assert result.summary['model_losses']['candidate'][expected] == loss(1, 40)
    if role == 'origin':
        assert result.summary['model_losses']['reference'] == {}
        assert result.summary['stages']['scored'] == counts(1, 1, 32)
    else:
        frame_loss = 'full_frame_missing_point'
        assert result.summary['model_losses']['reference'] == {
            expected: loss(1, 40), frame_loss: loss(1, 32)}
        assert result.summary['losses'] == {
            expected: loss(1, 40), 'below_floor': loss(1, 31), frame_loss: loss(1, 32)}


def test_two_endpoint_gaps_keep_model_specific_first_losses(tmp_path):
    package = write_predictors(tmp_path / 'predictors')
    path = package.root / 'features.parquet'
    features = pl.read_parquet(path)
    candidate_only = (pl.col('role') == 'origin') & (pl.col('state_fips') == '02')
    both_models = (pl.col('role') == 'workplace') & (pl.col('state_fips') == '01')
    features.with_columns(
        pl.when(candidate_only).then(None).otherwise(pl.col('vector')).alias('vector'),
        pl.when(both_models).then(None).otherwise(pl.col('jobs')).alias('jobs'),
    ).write_parquet(path)
    result = flow.build_coverage(panel_at(tmp_path / 'evidence'),
                                 load_predictors(repin_predictors(package)),
                                 flow.CoverageMinimums(1, 1))
    state = result.summary['by_origin_state']['02']
    assert state['losses'] == {'origin_missing_vector': loss(1, 40)}
    assert state['model_losses'] == {
        'reference': {'workplace_missing_jobs': loss(1, 40)},
        'candidate': {'origin_missing_vector': loss(1, 40)},
    }


def test_distinct_origin_areas_in_one_state(tmp_path):
    panel = panel_at(tmp_path / 'evidence')
    moved = pl.col('origin_state_fips') == '02'
    cells = panel.cells.with_columns(
        pl.lit('01').alias('origin_state_fips'),
        pl.when(moved).then(pl.lit('00002')).otherwise(pl.col('origin_area_code'))
        .alias('origin_area_code'),
        pl.when(moved).then(pl.lit('geography:2020:residence_puma:0100002'))
        .otherwise(pl.col('unit_a')).alias('unit_a'),
    )
    result = flow.build_coverage(replace(panel, cells=cells),
                                 load_predictors(write_predictors(tmp_path / 'predictors')),
                                 flow.CoverageMinimums(1, 1))
    assert result.scored_destinations_by_origin == {
        EndpointKey('residence_puma', '01', '00001', 2020): 1,
        EndpointKey('residence_puma', '01', '00002', 2020): 0,
    }
    state = result.summary['by_origin_state']['01']
    assert state['stages']['published'] == counts(2, 3, 103)
    assert state['stages']['scored'] == counts(1, 1, 32)
    assert state['losses'] == {'below_floor': loss(1, 31), 'origin_missing': loss(1, 40)}


@pytest.mark.parametrize('count', [31, 32], ids=['below-floor', 'at-floor'])
def test_unframed_area_in_a_registered_state(tmp_path, monkeypatch, count):
    # Each state's published unit is 00001. State 01 is in the registry with a different area.
    flows = (('01', '01', count, '32', '128'), DEFAULT_FLOWS[1],
             ('02', '02', 40, '0.2', '0.2'))
    panel = panel_at(tmp_path / 'evidence', flows)
    package = write_predictors(tmp_path / 'predictors')
    frame = package.root / 'frame.parquet'
    pl.read_parquet(frame).with_columns(
        pl.when(pl.col('state_fips') == '01').then(pl.lit('00002')).otherwise(pl.col('area_code'))
        .alias('area_code')).write_parquet(frame)
    predictors = load_predictors(repin_predictors(package))
    monkeypatch.setattr(FrozenPredictors, 'predict_origin',
                        lambda *_: pytest.fail('predicted on an incompatible area registry'))
    with pytest.raises(FlowRefused, match='^frame_compatibility$'):
        flow.build_coverage(panel, predictors, flow.CoverageMinimums(1, 1))


def test_counts_both_workplace_areas_in_one_state(tmp_path):
    flows = (('01', '01', 32, '1', '3'), ('01', '02', 40, '2', '3'))
    panel = panel_at(tmp_path / 'evidence', flows)
    second_area = pl.col('destination_state_fips') == '02'
    panel = replace(panel, cells=panel.cells.with_columns(
        pl.lit('01').alias('destination_state_fips'),
        pl.when(second_area).then(pl.lit('00002')).otherwise('destination_area_code')
        .alias('destination_area_code'),
        pl.when(second_area).then(pl.lit('geography:2020:work_migration_puma:0100002'))
        .otherwise('unit_b').alias('unit_b'),
    ))

    package = write_predictors(tmp_path / 'predictors')
    workplace = (pl.col('unit_type') == 'work_migration_puma') & (pl.col('state_fips') == '02')
    for name in ('frame.parquet', 'endpoint_map.parquet', 'features.parquet'):
        path = package.root / name
        pl.read_parquet(path).with_columns(
            pl.when(workplace).then(pl.lit('01')).otherwise('state_fips').alias('state_fips'),
            pl.when(workplace).then(pl.lit('00002')).otherwise('area_code').alias('area_code'),
        ).write_parquet(path)
    result = flow.build_coverage(panel, load_predictors(repin_predictors(package)),
                                 flow.CoverageMinimums(1, 2))
    assert result.passed
    assert result.scored_destinations_by_origin == {EndpointKey('residence_puma', '01',
                                                                '00001', 2020): 2}
    assert result.summary['scored_destinations_histogram'] == {'2': 1}


def test_origin_minimum_uses_scored_origins_when_cell_minimum_is_met(tmp_path):
    panel = panel_at(tmp_path / 'evidence', FOUR_ORIGINS)
    predictors = load_predictors(write_predictors(tmp_path / 'predictors', extra_origins=('04',)))
    result = flow.build_coverage(panel, predictors, flow.CoverageMinimums(3, 3))
    assert result.summary['stages']['floor'] == counts(3, 4, 136)
    assert result.summary['stages']['scored'] == counts(2, 3, 104)
    assert not result.passed
    with pytest.raises(FlowRefused, match='^coverage_minimum$'):
        flow.require_score_cells(result)


@pytest.fixture(scope='module')
def scoring_panel(tmp_path_factory):
    root = tmp_path_factory.mktemp('paired-score')
    evidence = authenticate_evidence(write_evidence(root / 'evidence', flows=SCORE_FLOWS))
    coverage = flow.build_coverage(
        read_panel(evidence), load_predictors(write_predictors(root / 'predictors')),
        flow.CoverageMinimums(2, 3),
    )
    cells = flow.require_score_cells(coverage).sort('unit_a', 'unit_b').with_columns(
        pl.Series('reference_share', [0.25, 0.25, 0.25]),
        pl.Series('candidate_share', [0.5, 0.375, 0.375]),
    )
    reps = read_replicates(evidence, cells).sort('unit_a', 'unit_b', 'replicate')
    return replace(coverage, score_cells=cells), reps


def changed_row(reps, index, **changes):
    row = reps.slice(index, 1).with_columns(
        pl.lit(value, dtype=reps.schema[key]).alias(key) for key, value in changes.items())
    return pl.concat([reps.head(index), row, reps.slice(index + 1)])


def test_equal_origin_loss_and_paired_replicate_interval(scoring_panel):
    coverage, reps = scoring_panel
    reps = (reps.with_columns(pl.when(pl.col('replicate') != 1).then('estimate')
                              .when(pl.col('unit_a') == reps['unit_a'][0]).then(-0.125)
                              .otherwise(0.5).alias('estimate'))
            .sample(fraction=1, shuffle=True, seed=102))
    result = flow.score_panel(coverage, reps)
    assert (result.reference_loss_pp, result.candidate_loss_pp, result.improvement_pp) == (
        18.75, 6.25, 12.5)
    se = 100 * math.sqrt((4 / 80) * 0.1875 ** 2)
    assert result.se_pp == pytest.approx(se)
    assert result.interval_pp == pytest.approx((12.5 - 1.96 * se, 12.5 + 1.96 * se))
    assert result.decision == 'candidate_better'
    assert result.undefined_replicate_reasons == {}

    swapped = coverage.score_cells.with_columns(
        pl.col('reference_share').alias('candidate_share'),
        pl.col('candidate_share').alias('reference_share'))
    reverse = flow.score_panel(replace(coverage, score_cells=swapped), reps)
    assert (reverse.reference_loss_pp, reverse.candidate_loss_pp, reverse.improvement_pp) == (
        6.25, 18.75, -12.5)
    assert reverse.se_pp == pytest.approx(se)
    assert reverse.interval_pp == pytest.approx(tuple(-x for x in reversed(result.interval_pp)))
    assert reverse.decision == 'reference_better'


@pytest.mark.parametrize('swap', [False, True], ids=['lower-zero', 'upper-zero'])
def test_interval_touching_zero_is_inconclusive(scoring_panel, swap):
    coverage, reps = scoring_panel
    cell = coverage.score_cells.head(1).with_columns(
        value=pl.lit(0.745), reference_share=pl.lit(float(swap)),
        candidate_share=pl.lit(float(not swap)))
    reps = reps.head(80).with_columns(
        pl.when(pl.col('replicate') <= 20).then(0.62).otherwise(0.745).alias('estimate'))
    score = flow.score_panel(replace(coverage, score_cells=cell), reps)
    assert score.se_pp == 25.
    assert score.interval_pp == ((-98., 0.) if swap else (0., 98.))
    assert score.decision == 'inconclusive'


def test_exact_tie_and_subdecimal_replicate_precision(scoring_panel):
    coverage, reps = scoring_panel
    midpoint = 0.375
    cell = coverage.score_cells.head(1).with_columns(value=pl.lit(midpoint))
    coverage = replace(coverage, score_cells=cell)
    reps = reps.head(80).with_columns(estimate=pl.lit(midpoint))
    tied = flow.score_panel(coverage, reps)
    assert (tied.reference_loss_pp, tied.candidate_loss_pp, tied.improvement_pp) == (12.5, 12.5, 0)
    assert (tied.se_pp, tied.interval_pp, tied.decision) == (0., (0., 0.), 'inconclusive')

    offset = 2. ** -40
    score = flow.score_panel(coverage, changed_row(reps, 79, estimate=midpoint + offset))
    assert score.se_pp == pytest.approx(200 * offset * math.sqrt(4 / 80), abs=1e-20)
    assert score.interval_pp[0] < 0 < score.interval_pp[1]
    assert score.decision == 'inconclusive'

    tiny = flow.score_panel(replace(coverage, score_cells=cell.with_columns(
        value=pl.lit(midpoint + offset))), reps.with_columns(estimate=pl.lit(midpoint + offset)))
    assert tiny.improvement_pp == 200 * offset
    assert tiny.decision == 'candidate_better'


def test_two_scored_origins_in_one_state_receive_equal_weight(scoring_panel):
    coverage, reps = scoring_panel
    # Move the second fixture origin to another area in the first origin's state.
    promoted = coverage.score_cells['unit_a'][-1]
    area = 'geography:2020:residence_puma:0100002'
    renamed = pl.when(pl.col('unit_a') == promoted).then(pl.lit(area)).otherwise('unit_a')
    cells = coverage.score_cells.with_columns(
        renamed.alias('unit_a'), origin_state_fips=pl.lit('01'),
        origin_area_code=pl.when(pl.col('unit_a') == promoted).then(pl.lit('00002'))
        .otherwise('origin_area_code'))
    score = flow.score_panel(replace(coverage, score_cells=cells),
                             reps.with_columns(renamed.alias('unit_a')))
    assert (score.reference_loss_pp, score.candidate_loss_pp) == (18.75, 6.25)


def test_undefined_and_malformed_replicates(scoring_panel):
    coverage, reps = scoring_panel
    for index, status in ((0, 'zero_denominator'), (1, 'zero_denominator'),
                          (239, 'nonfinite_ratio')):
        reps = changed_row(reps, index, estimate=None, status=status, reason=status)
    score = flow.score_panel(coverage, reps)
    assert (score.reference_loss_pp, score.candidate_loss_pp, score.improvement_pp) == (
        18.75, 6.25, 12.5)
    assert (score.se_pp, score.interval_pp, score.decision) == (None, None, 'inconclusive')
    assert score.undefined_replicate_reasons == {'zero_denominator': 2, 'nonfinite_ratio': 1}
    with pytest.raises(FlowRefused, match='^replicate_key$'):
        flow.score_panel(coverage, reps.slice(1))
    with pytest.raises(FlowRefused, match='^replicate_status$'):
        flow.score_panel(coverage, changed_row(reps, 238, estimate=math.inf))


@pytest.mark.parametrize('key', [*STAT_KEY_COLUMNS, 'product_id'])
def test_every_replicate_statistic_and_product_key_must_match(scoring_panel, key):
    coverage, reps = scoring_panel
    one_cell = replace(coverage, score_cells=coverage.score_cells.tail(1))
    with pytest.raises(FlowRefused, match='^replicate_key$'):
        flow.score_panel(one_cell, changed_row(reps.tail(80), 79, **{key: 'unselected'}))


@pytest.mark.parametrize('shape', ['missing', 'duplicate', 'repeated-id', 'missing-cell',
                                   'extra-product', 'zero', '81', 'null', 'fractional'])
def test_exactly_one_row_per_scored_cell_and_replicate(scoring_panel, shape):
    coverage, reps = scoring_panel
    if shape == 'missing':
        reps = reps.head(239)
    elif shape == 'duplicate':
        reps = pl.concat([reps, reps.tail(1)])
    elif shape == 'repeated-id':
        reps = changed_row(reps, 239, replicate=79)
    elif shape == 'missing-cell':
        reps = reps.head(160)
    elif shape == 'extra-product':
        reps = pl.concat([reps, reps.tail(1).with_columns(product_id=pl.lit('other'))])
    elif shape == 'fractional':
        reps = changed_row(reps.cast({'replicate': pl.Float64}), 239, replicate=79.5)
    else:
        reps = changed_row(reps, 239, replicate={'zero': 0, '81': 81, 'null': None}[shape])
    with pytest.raises(FlowRefused, match='^replicate_key$'):
        flow.score_panel(coverage, reps)


@pytest.mark.parametrize('status,estimate,reason', [
    ('defined', None, None), ('defined', math.nan, None), ('defined', math.inf, None),
    ('defined', -math.inf, None), ('defined', 0.5, ''),
    ('zero_denominator', 0., 'zero_denominator'),
    ('nonfinite_ratio', math.nan, 'nonfinite_ratio'), ('zero_denominator', None, None),
    ('nonfinite_ratio', None, 'zero_denominator'), ('unknown', None, 'unknown'),
    (None, None, None),
], ids=['defined-null', 'nan', 'inf', 'minus-inf', 'defined-reason', 'zero-has-estimate',
        'ratio-has-estimate', 'zero-no-reason', 'ratio-wrong-reason', 'unknown', 'null-status'])
def test_replicate_status_requires_exact_payload(scoring_panel, status, estimate, reason):
    coverage, reps = scoring_panel
    with pytest.raises(FlowRefused, match='^replicate_status$'):
        flow.score_panel(coverage, changed_row(reps, 239, status=status, estimate=estimate,
                                              reason=reason))


def test_score_requires_passed_coverage(scoring_panel):
    coverage, reps = scoring_panel
    with pytest.raises(FlowRefused, match='^coverage_minimum$'):
        flow.score_panel(replace(coverage, passed=False), reps)


@pytest.mark.parametrize('column', ['unit_a', 'product_id', 'replicate', 'estimate',
                                    'status', 'reason'])
def test_missing_replicate_column_is_refused(scoring_panel, column):
    coverage, reps = scoring_panel
    error = 'replicate_status' if column in ('estimate', 'status', 'reason') else 'replicate_key'
    with pytest.raises(FlowRefused, match=f'^{error}$'):
        flow.score_panel(coverage, reps.drop(column))


@pytest.mark.parametrize('column', ['product_id', 'estimate', 'status', 'reason'])
def test_mistyped_replicate_column_is_refused(scoring_panel, column):
    coverage, reps = scoring_panel
    error = 'replicate_key' if column == 'product_id' else 'replicate_status'
    value = '0.5' if column == 'estimate' else 1
    with pytest.raises(FlowRefused, match=f'^{error}$'):
        flow.score_panel(coverage, reps.with_columns(pl.lit(value).alias(column)))


def test_above_one_replicate_is_a_defined_estimate(scoring_panel):
    coverage, reps = scoring_panel
    one_cell = replace(coverage, score_cells=coverage.score_cells.head(1))
    # The point is 0.5. A value above both frozen predictions has the same contrast.
    score = flow.score_panel(one_cell, changed_row(reps.head(80), 0, estimate=1.125))
    assert (score.improvement_pp, score.se_pp, score.decision) == (25., 0., 'candidate_better')


@pytest.mark.parametrize('swap', [False, True], ids=['positive-point', 'negative-point'])
def test_nonzero_point_with_crossing_interval(scoring_panel, swap):
    coverage, reps = scoring_panel
    cell = coverage.score_cells.head(1)
    if swap:
        cell = cell.with_columns(pl.col('reference_share').alias('candidate_share'),
                                 pl.col('candidate_share').alias('reference_share'))
    reps = reps.head(80).with_columns(estimate=pl.lit(0.25))
    score = flow.score_panel(replace(coverage, score_cells=cell), reps)
    assert score.improvement_pp == (-25. if swap else 25.)
    assert score.se_pp == 100.
    assert score.interval_pp == pytest.approx((-221., 171.) if swap else (-171., 221.))
    assert score.decision == 'inconclusive'


@pytest.mark.parametrize('status', ['zero_denominator', 'nonfinite_ratio'])
def test_one_undefined_estimate_keeps_point(scoring_panel, status):
    coverage, reps = scoring_panel
    reps = changed_row(reps, 239, status=status, estimate=None, reason=status)
    score = flow.score_panel(coverage, reps)
    assert (score.reference_loss_pp, score.candidate_loss_pp, score.improvement_pp) == (
        18.75, 6.25, 12.5)
    assert (score.se_pp, score.interval_pp, score.decision) == (None, None, 'inconclusive')
    assert score.undefined_replicate_reasons == {status: 1}


def test_identical_replicates_have_zero_se_on_many_origins(scoring_panel):
    coverage, reps = scoring_panel
    # Different stored shares exercise the two levels of floating-point averaging.
    rng = random.Random(803)
    origins = pl.DataFrame({
        'origin_area_code': [f'{i:05d}' for i in range(1, 101)],
        'value': [0.75 + rng.random() / 4 for _ in range(100)],
        'reference_share': [2. ** -60] * 100, 'candidate_share': [2. ** -59] * 100,
    })
    cells = (coverage.score_cells.head(1).drop(origins.columns).join(origins, how='cross')
             .with_columns(pl.concat_str(pl.lit('geography:2020:residence_puma:01'),
                                         'origin_area_code').alias('unit_a')))
    ids = reps.head(80).select('replicate', 'status', 'reason')
    identical = (cells.select(*STAT_KEY_COLUMNS, 'product_id', pl.col('value').alias('estimate'))
                 .join(ids, how='cross').sample(fraction=1, shuffle=True, seed=803))
    score = flow.score_panel(replace(coverage, score_cells=cells), identical)
    assert score.se_pp == 0.
    assert score.improvement_pp == 100 * 2. ** -60
    assert score.interval_pp == (score.improvement_pp, score.improvement_pp)


@pytest.mark.parametrize('estimate', [1e308, -1e308], ids=['positive', 'negative'])
def test_extreme_finite_replicates_preserve_the_paired_difference(scoring_panel, estimate):
    coverage, reps = scoring_panel
    # Above both probabilities the pointwise contrast is candidate minus reference.
    # Below both, it has the opposite sign. The equal-origin mean is +/-0.1875.
    reps = reps.with_columns(estimate=pl.lit(estimate))
    score = flow.score_panel(coverage, reps)
    expected_contrast = math.copysign(0.1875, estimate)
    assert score.se_pp == pytest.approx(200 * abs(expected_contrast - 0.125))


def test_tiny_paired_deviations_can_change_the_decision(scoring_panel):
    coverage, reps = scoring_panel
    a = 2. ** -600
    cell = coverage.score_cells.head(1).with_columns(
        value=pl.lit(0.5), reference_share=pl.lit(a), candidate_share=pl.lit(2 * a))
    score = flow.score_panel(replace(coverage, score_cells=cell),
                             reps.head(80).with_columns(estimate=pl.lit(0.)))
    assert score.improvement_pp == 100 * a
    assert score.se_pp == 400 * a
    assert score.interval_pp == pytest.approx((100 * a * (1 - 1.96 * 4),
                                               100 * a * (1 + 1.96 * 4)), abs=0)
    assert score.decision == 'inconclusive'


def test_replicate_deviation_smaller_than_one_contrast_ulp(scoring_panel):
    coverage, reps = scoring_panel
    point = 0.0625
    cell = coverage.score_cells.head(1).with_columns(
        value=pl.lit(point), reference_share=pl.lit(point), candidate_share=pl.lit(0.8125))
    reps = reps.head(80).with_columns(estimate=pl.lit(point))
    score = flow.score_panel(replace(coverage, score_cells=cell),
                             changed_row(reps, 79, estimate=math.nextafter(point, math.inf)))
    assert score.improvement_pp == -75.
    assert score.se_pp == pytest.approx(100 * math.sqrt(4 / 80) * 2. ** -55, abs=0)


def test_subnormal_se_is_preserved_in_percentage_points(scoring_panel):
    coverage, reps = scoring_panel
    unit = math.ulp(0.)
    cell = coverage.score_cells.head(1).with_columns(
        value=pl.lit(0.), reference_share=pl.lit(0.), candidate_share=pl.lit(unit))
    reps = reps.head(80).with_columns(estimate=pl.lit(0.))
    score = flow.score_panel(replace(coverage, score_cells=cell),
                             changed_row(reps, 0, estimate=unit))
    assert score.improvement_pp == -100 * unit
    assert score.se_pp == (200 * math.sqrt(4 / 80)) * unit
    assert score.interval_pp == (-188 * unit, -12 * unit)
    assert score.decision == 'reference_better'


@pytest.mark.parametrize('swap', [False, True], ids=['lower', 'upper'])
@pytest.mark.parametrize('step', [0, -1, 1], ids=['touch', 'cross', 'clear'])
def test_exact_decimal_interval_and_adjacent_points(scoring_panel, swap, step):
    coverage, reps = scoring_panel
    offset = step * math.ulp(177 / 256)
    point = 177 / 256 + offset
    perturbed = 152 / 256 + offset
    cell = coverage.score_cells.head(1).with_columns(
        value=pl.lit(point), reference_share=pl.lit(float(swap)),
        candidate_share=pl.lit(float(not swap)))
    reps = reps.head(80).with_columns(
        pl.when(pl.col('replicate') <= 20).then(perturbed).otherwise(point).alias('estimate'))
    score = flow.score_panel(replace(coverage, score_cells=cell), reps)
    # The shared shift moves the contrast by 2 * offset and leaves the SE at 25/128.
    assert score.se_pp == 100 * 25 / 128
    lower, upper = 200 * offset, 100 * (98 / 128 + 2 * offset)
    assert score.interval_pp == ((-upper, -lower) if swap else (lower, upper))
    direction = 'reference_better' if swap else 'candidate_better'
    assert score.decision == (direction if step > 0 else 'inconclusive')


def score_one_cell_origins(scoring_panel, points, perturbations, swap, *, second_group=None):
    coverage, reps = scoring_panel
    origins = pl.DataFrame({'origin_area_code': [f'{i:05d}' for i in range(1, len(points) + 1)],
                            'value': points, 'perturbed': perturbations,
                            'second': points if second_group is None else second_group})
    cells = (coverage.score_cells.head(1).drop('origin_area_code', 'value')
             .join(origins, how='cross')
             .with_columns(pl.concat_str(pl.lit('geography:2020:residence_puma:01'),
                                         'origin_area_code').alias('unit_a'),
                           reference_share=pl.lit(7 / 8 if swap else 1 / 8),
                           candidate_share=pl.lit(1 / 8 if swap else 7 / 8)))
    ids = reps.head(80).select('replicate', 'status', 'reason')
    reps = (cells.select(*STAT_KEY_COLUMNS, 'product_id', 'value', 'perturbed', 'second')
            .join(ids, how='cross')
            .with_columns(pl.when(pl.col('replicate') <= 20).then('perturbed')
                          .when(pl.col('replicate') <= 40).then('second').otherwise('value')
                          .alias('estimate')).drop('value', 'perturbed', 'second'))
    return flow.score_panel(replace(coverage, score_cells=cells.drop('perturbed', 'second')), reps)


@pytest.mark.parametrize('swap', [False, True], ids=['lower', 'upper'])
@pytest.mark.parametrize('sign', [1, -1], ids=['clear', 'cross'])
def test_origin_average_keeps_a_sub_ulp_endpoint(scoring_panel, swap, sign):
    step = sign * 2. ** -53
    points = [177 / 256 + step] + [177 / 256] * 15
    perturbed = [152 / 256 + step] + [152 / 256] * 15
    score = score_one_cell_origins(scoring_panel, points, perturbed, swap)
    assert score.se_pp == 100 * 25 / 128
    near = sign * 100 * 2. ** -56
    assert score.interval_pp == ((-76.5625, -near) if swap else (near, 76.5625))
    direction = 'reference_better' if swap else 'candidate_better'
    assert score.decision == (direction if sign > 0 else 'inconclusive')


@pytest.mark.parametrize('swap', [False, True], ids=['lower', 'upper'])
def test_exact_nonbinary_origin_mean_touches_zero(scoring_panel, swap):
    score = score_one_cell_origins(scoring_panel, [177 / 256, 0.5, 0.5],
                                   [152 / 256, 0.5, 0.5], swap)
    # Two origins contribute zero to the contrast, so both center and width are exactly 49/384.
    far = 9_800 / 384
    assert score.se_pp == 2_500 / 384
    assert score.interval_pp == ((-far, 0.) if swap else (0., far))
    assert score.decision == 'inconclusive'


@pytest.mark.parametrize('swap', [False, True], ids=['lower', 'upper'])
def test_mixed_replicate_deviations_touch_zero(scoring_panel, swap):
    score = score_one_cell_origins(scoring_panel, [1661 / 2048, 0.5, 0.5],
                                   [1536 / 2048, 0.5, 0.5], swap,
                                   second_group=[1361 / 2048, 0.5, 0.5])
    # 125, 300 and 325 form a Pythagorean triple. The scaled floating sqrt rounds down.
    point = 63_700 / 3072
    assert score.improvement_pp == (-point if swap else point)
    assert score.se_pp == pytest.approx(32_500 / 3072)
    assert score.interval_pp[1 if swap else 0] == 0.
    assert score.interval_pp[0 if swap else 1] == pytest.approx(-2 * point if swap else 2 * point)
    assert score.decision == 'inconclusive'


def opening_events(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def evaluate(inputs, minimums=flow.CoverageMinimums(2, 3)):
    evidence, package, path = inputs
    return flow.evaluate_fixture(evidence, package, minimums=minimums, log_path=path)


def test_logged_fixture_opens_in_order(tmp_path, monkeypatch):
    inputs = write_opening(tmp_path)
    evidence, package, path = inputs
    stages = ['load_predictors', 'authenticate_evidence', 'read_panel', 'build_coverage',
              'read_replicates', 'score_panel']
    calls = []

    def observed(stage, original):
        def invoke(*args, **kwargs):
            assert [event['event'] for event in opening_events(path)] == ['start']
            calls.append(stage)
            return original(*args, **kwargs)
        return invoke

    for stage in stages:
        monkeypatch.setattr(flow, stage, observed(stage, getattr(flow, stage)))
    result = evaluate(inputs)
    assert calls == stages
    assert result.status == 'scored' and result.reason is None
    assert result.coverage['stages']['scored'] == counts(2, 3, 152)
    start, terminal = opening_events(path)
    assert [start['event'], terminal['event']] == ['start', 'terminal']
    for event in (start, terminal):
        assert event['purpose'] == 'fixture_software_check'
        assert event['run_id'] == evidence.run_id
        assert event['product_id'] == PRODUCT_ID
        assert event['spec_base'] == '24a8b250aafe6e5ad9fe5beef3a3befb03d5d1d1'
    assert start['expected'] == {'outputs_sha256': evidence.outputs_sha256,
                                 'members': evidence.member_pins,
                                 'package_sha256': package.package_sha256}
    assert start['rules']['count_floor'] == 32
    assert start['rules']['minimums'] == {'min_origins': 2, 'min_cells': 3}
    assert start['rules']['replicates'] == 80
    assert start['rules']['interval_multiplier'] == 1.96
    assert start['rules']['margin_pp'] == 0
    assert start['rules']['frame'] == 'complete_2020_domestic_workplace_pumas'
    assert start['rules']['loss'] == 'mean_origin_mean_absolute_share_error'
    assert terminal['verified']['evidence'] == {'outputs_sha256': evidence.outputs_sha256,
                                                'members': evidence.member_pins}
    manifest = json.loads((package.root / 'package.json').read_text())
    assert terminal['verified']['prediction'] == {
        'package_id': manifest['package_id'], 'package_sha256': package.package_sha256,
        'members': {name: entry['sha256'] for name, entry in manifest['files'].items()}}
    assert terminal['coverage'] == result.coverage
    assert terminal['score'] == json.loads(json.dumps(asdict(result.score)))
    assert terminal['status'] == 'scored' and terminal['reason'] is None
    assert result.score.improvement_pp == pytest.approx(
        result.score.reference_loss_pp - result.score.candidate_loss_pp)
    published = json.dumps([start, terminal, asdict(result)], allow_nan=False)
    for field in ['unit_a', 'unit_b', 'area_code', 'feature_id', 'vector', 'W', 'score_cells',
                  'scored_destinations_by_origin', 'estimate', 'reference_share',
                  'candidate_share']:
        assert json.dumps(field) not in published
    assert 'geography:2020:' not in published and str(tmp_path) not in published


@pytest.mark.parametrize('failure,reason', [
    ('member', 'member_identity'), ('frame', 'frame_compatibility'),
    ('minimum', 'coverage_minimum'), ('minimum_cells', 'coverage_minimum'),
    ('package', 'detached_pin'), ('schema', 'prediction_receipt'),
])
def test_failed_opening_cannot_produce_score(tmp_path, monkeypatch, failure, reason):
    flows = (*SCORE_FLOWS[:-1], ('02', '05', 31, '1', '4')) if failure == 'frame' else SCORE_FLOWS
    evidence, package, path = write_opening(tmp_path, flows=flows)
    if failure == 'member':
        member = evidence.data_root / 'derived/acs/targets' / evidence.run_id / 'report.json'
        member.write_text('changed')
    elif failure == 'package':
        package = replace(package, package_sha256='0' * 64)
    elif failure == 'schema':
        manifest = package.root / 'package.json'
        wrong_schema = json.loads(manifest.read_text()) | {'schema_version': 'v2'}
        manifest.write_text(json.dumps(wrong_schema))
        package = repin_predictors(package)
    monkeypatch.setattr(flow, 'score_panel', lambda *_: pytest.fail('scored after failed gate'))
    monkeypatch.setattr(flow, 'read_replicates', lambda *_: pytest.fail('parsed replicate rows'))
    minimums = flow.CoverageMinimums(3 if failure == 'minimum' else 2,
                                    4 if failure == 'minimum_cells' else 3)
    result = evaluate((evidence, package, path), minimums)
    assert (result.status, result.reason, result.score) == ('refused', reason, None)
    start, terminal = opening_events(path)
    assert [start['event'], terminal['event']] == ['start', 'terminal']
    assert terminal['purpose'] == 'fixture_software_check'
    assert (terminal['status'], terminal['reason'], terminal['score']) == ('refused', reason, None)
    assert result.coverage == terminal['coverage']
    threshold_failure = failure in ('minimum', 'minimum_cells')
    assert (result.coverage is not None) == threshold_failure
    if threshold_failure:
        assert result.coverage['passed'] is False
        assert result.coverage['stages']['scored'] == counts(2, 3, 152)
    assert ('prediction' in terminal['verified']) == (failure != 'package')
    if failure == 'schema':
        manifest = json.loads((package.root / 'package.json').read_text())
        assert terminal['verified']['prediction'] == {
            'package_sha256': package.package_sha256,
            'members': {name: entry['sha256'] for name, entry in manifest['files'].items()},
        }
    assert ('evidence' in terminal['verified']) == (failure == 'frame' or threshold_failure)


@pytest.mark.parametrize('boundary,reason', [
    ('production', 'admission_pending'), ('occupied', 'opening_log'),
])
def test_opening_boundary_precedes_input_lookup(tmp_path, monkeypatch, boundary, reason):
    evidence, package, path = write_opening(tmp_path)
    if boundary == 'production':
        evidence = replace(evidence, run_id='stage9_acs_targets_20261126_r5')
    else:
        path.write_text('previous opening\n')

    def forbidden(*_args, **_kwargs):
        pytest.fail('unexpected filesystem lookup or input authentication')

    with monkeypatch.context() as guard:
        for method in ('stat', 'lstat'):
            guard.setattr(Path, method, forbidden)
        for method in ('load_predictors', 'authenticate_evidence'):
            guard.setattr(flow, method, forbidden)
        if boundary == 'production':
            guard.setattr(Path, 'open', forbidden)
        result = evaluate((evidence, package, path))
    assert asdict(result) == dict(status='refused', reason=reason, coverage=None, score=None)
    if boundary == 'production':
        assert not path.exists()
    else:
        assert path.read_text() == 'previous opening\n'


@pytest.mark.parametrize('source', ['evidence', 'prediction'])
def test_opening_rechecks_verified_inputs_before_publication(tmp_path, monkeypatch, source):
    inputs = write_opening(tmp_path)
    evidence, package, path = inputs
    member = (evidence.data_root / 'derived/acs/targets' / evidence.run_id / 'report.json'
              if source == 'evidence' else package.root / 'features.parquet')
    original = flow.score_panel

    def change_after_scoring(*args):
        score = original(*args)
        member.write_bytes(b'changed')
        return score

    monkeypatch.setattr(flow, 'score_panel', change_after_scoring)
    result = evaluate(inputs)
    assert (result.status, result.reason, result.score) == ('refused', 'member_identity', None)
    _, terminal = opening_events(path)
    assert terminal['reason'] == result.reason and terminal['score'] is None


@pytest.mark.parametrize('kind,reason', [
    ('undefined', None), ('duplicate', 'replicate_key'), ('absent', 'replicate_key'),
    ('invalid', 'replicate_key'),
])
def test_opening_propagates_replicate_outcome(tmp_path, kind, reason):
    evidence, package, path = write_opening(tmp_path)
    directory = evidence.data_root / 'derived/acs/targets' / evidence.run_id
    member = directory / 'replicate_estimates.parquet'
    rows = pl.read_parquet(member)
    first = rows.head(1)
    if kind == 'undefined':
        first = first.with_columns(estimate=pl.lit(None, pl.Float64),
                                   reason=pl.lit('zero_denominator'),
                                   status=pl.lit('zero_denominator'))
        rows = pl.concat([first, rows.slice(1)])
    elif kind == 'absent':
        rows = rows.slice(1)
    elif kind == 'invalid':
        invalid = first.with_columns(pl.lit(0, dtype=rows.schema['replicate']).alias('replicate'))
        rows = pl.concat([invalid, rows.slice(1)])
    else:
        rows = pl.concat([rows, first])
    rows.write_parquet(member)
    result = evaluate((repin_evidence(evidence), package, path))
    _, terminal = opening_events(path)
    assert result.reason == terminal['reason'] == reason
    if kind == 'undefined':
        assert result.status == terminal['status'] == 'scored'
        assert result.score.interval_pp is None and result.score.se_pp is None
        assert math.isfinite(result.score.improvement_pp)
        assert result.score.decision == 'inconclusive'
        assert result.score.undefined_replicate_reasons == {'zero_denominator': 1}
    else:
        assert result.status == terminal['status'] == 'refused'
        assert result.score is terminal['score'] is None


def test_opening_logs_a_fixed_input_parse_refusal(tmp_path, monkeypatch):
    inputs = write_opening(tmp_path)

    def corrupt_page(*_args):
        raise pl.exceptions.ComputeError('private page decoder diagnostic')

    monkeypatch.setattr(flow, 'read_replicates', corrupt_page)
    result = evaluate(inputs)
    assert (result.status, result.reason, result.score) == ('refused', 'input_format', None)
    _, terminal = opening_events(inputs[-1])
    assert terminal['reason'] == 'input_format' and terminal['score'] is None
    assert 'private page' not in inputs[-1].read_text()


def test_terminal_log_failure_withholds_score(tmp_path, monkeypatch):
    inputs = write_opening(tmp_path)
    original = flow._write_event

    def failing_terminal(stream, event):
        if event['event'] == 'terminal':
            raise OSError('disk full')
        original(stream, event)

    monkeypatch.setattr(flow, '_write_event', failing_terminal)
    result = evaluate(inputs)
    assert (result.status, result.reason, result.score) == ('refused', 'opening_log', None)
    assert [event['event'] for event in opening_events(inputs[-1])] == ['start']


def test_terminal_fsync_failure_cannot_publish_a_score(tmp_path, monkeypatch):
    inputs = write_opening(tmp_path)
    path = inputs[-1]
    fsync = flow.os.fsync
    flushed_terminals = []

    def fail_after_terminal_flush(fd):
        inode = flow.os.fstat(fd).st_ino
        for member in tmp_path.iterdir():
            if member.is_file() and member.stat().st_ino == inode:
                events = opening_events(member)
                if len(events) == 2:
                    assert [event['event'] for event in events] == ['start', 'terminal']
                    assert events[1]['status'] == 'scored'
                    flushed_terminals.append(events[1])
                    raise OSError('terminal data could not be synchronized')
        fsync(fd)

    monkeypatch.setattr(flow.os, 'fsync', fail_after_terminal_flush)
    result = evaluate(inputs)
    assert len(flushed_terminals) == 1
    assert (result.status, result.reason, result.score) == ('refused', 'opening_log', None)
    assert [event['event'] for event in opening_events(path)] == ['start']
    assert [member for member in tmp_path.iterdir() if member.is_file()] == [path]


@pytest.mark.parametrize('source', ['evidence', 'prediction'])
def test_replacement_during_scored_terminal_sync_refuses(tmp_path, monkeypatch, source):
    inputs = write_opening(tmp_path)
    evidence, package, path = inputs
    member = (evidence.data_root / 'derived/acs/targets' / evidence.run_id / 'report.json'
              if source == 'evidence' else package.root / 'features.parquet')
    fsync = flow.os.fsync
    synced = []

    def replace_member_on_sync(fd):
        fsync(fd)
        inode = flow.os.fstat(fd).st_ino
        for stage in tmp_path.iterdir():
            if stage.is_file() and stage != path and stage.stat().st_ino == inode:
                events = opening_events(stage)
                if len(events) == 2:
                    synced.append(events[1]['status'])
                    assert [e['event'] for e in opening_events(path)] == ['start']
                    if events[1]['status'] == 'scored':
                        replacement = member.with_suffix('.replacement')
                        replacement.write_bytes(member.read_bytes())
                        replacement.replace(member)

    monkeypatch.setattr(flow.os, 'fsync', replace_member_on_sync)
    result = evaluate(inputs)
    assert (result.status, result.reason, result.score) == ('refused', 'member_identity', None)
    assert synced == ['scored', 'refused']
    start, terminal = opening_events(path)
    assert start['event'] == 'start' and terminal['event'] == 'terminal'
    assert (terminal['status'], terminal['reason'], terminal['score']) == (
        'refused', 'member_identity', None)
    assert terminal['coverage'] == result.coverage
    assert result.coverage['stages']['scored'] == counts(2, 3, 152)
    assert terminal['verified']['evidence']['members'] == evidence.member_pins
    assert terminal['verified']['prediction']['package_sha256'] == package.package_sha256
    assert [member for member in tmp_path.iterdir() if member.is_file()] == [path]


def test_opening_keeps_digests_on_predictor_frame_refusal(tmp_path, monkeypatch):
    evidence, package, path = write_opening(tmp_path)
    frame = package.root / 'frame.parquet'
    pl.read_parquet(frame).head(0).write_parquet(frame)
    package = repin_predictors(package)
    monkeypatch.setattr(flow, 'authenticate_evidence', lambda *_: pytest.fail('opened evidence'))
    result = evaluate((evidence, package, path))
    _, terminal = opening_events(path)
    assert (result.status, result.reason, result.score) == ('refused', 'prediction_frame', None)
    assert (terminal['status'], terminal['reason'], terminal['score']) == (
        'refused', 'prediction_frame', None)
    manifest = json.loads((package.root / 'package.json').read_text())
    assert terminal['verified'] == {'prediction': {
        'package_sha256': package.package_sha256,
        'members': {name: entry['sha256'] for name, entry in manifest['files'].items()},
    }}
