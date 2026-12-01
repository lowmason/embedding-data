'''Shared-coverage checks on synthetic published flows and independent workplace frames.'''

from dataclasses import replace

import polars as pl
import pytest
from geography_flow_fixtures import (
    DEFAULT_FLOWS,
    PRODUCT_ID,
    repin_predictors,
    write_evidence,
    write_predictors,
)

from embedding_data import geography_flow as flow
from embedding_data.acs_target_contract import STAT_KEY_COLUMNS
from embedding_data.geography_flow_evidence import (
    EndpointKey,
    FlowRefused,
    authenticate_evidence,
    read_panel,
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
