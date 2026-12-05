'''Authenticated synthetic monthly delivery, common household design and exact native masses.'''

import json
import statistics
import weakref
from array import array
from collections import Counter
from decimal import Decimal

import polars as pl
import pytest
from cps_flow_fixtures import tree_frames
from test_cps_flow_units import build as stage11_registry
from worker_profile_fixtures import seed_profiles

from embedding_data import cps_worker_profiles as monthly
from embedding_data import worker_profile_references
from embedding_data.cps_flow_estimation import household_draws
from embedding_data.target_contract import validate_targets
from embedding_data.worker_profile_inputs import select_inputs

IND = 'feature:cps_industry_category:'
OCC = 'feature:cps_occupation_category:'


def people(rows):
    # A repeated visible source position, an outgoing worker and a nonworker in every month.
    months = [rows[0], *rows[2:]]
    rows.clear()
    for i, base in enumerate(months):
        worker = {**base, 'CPSID': 100 + i % 8, 'IND': 170, 'OCC': 10 if i % 2 else 20,
                  'AGE': (16, 25, 35, 45, 55, 65)[i % 6], 'WTFINL': '100' if i == 19 else '10',
                  'EARNWT': '40' if i == 19 else '2', 'MISH': 4 if i % 2 else 8,
                  'EMPSTAT': 12 if i % 3 else 10, 'EDUC': 73, 'HOURWAGE2': '10.00',
                  'EARNWEEK2': str(200 + 41 * i)}
        rows.extend([worker, {**worker, 'CPSID': 123, 'EMPSTAT': 20,
                              'HOURWAGE2': '31.15' if i == 0 else '50.25'},
                     {**worker, 'CPSID': 124, 'ELIGORG': 0, 'HOURWAGE2': '999.99'}])
        if i == 0:
            rows.append(worker.copy())
        if i < 2:
            rows.append({**worker, 'IND': 1370, 'EARNWT': str(1 + 2 * i),
                         'HOURWAGE2': ('20.00', '40.00')[i],
                         'EARNWEEK2': ('612.34', '700.10')[i]})
    # A separate occupation isolates the full hour domain and the sex-specific denominator.
    for hours, sex, weight in [(0, 1, 1), (99, 2, 3), (40, 9, 1), (100, 2, 1), (998, 1, 9),
                               (997, 9, 17), (999, 9, 13), (-1, 9, 5), (None, 9, 2)]:
        rows.append({**rows[0], 'IND': 0, 'OCC': 8025, 'CPSID': 125, 'EARNWT': str(weight),
                     'UHRSWORK1': hours, 'SEX': sex, 'QSEX': 0, 'QUHRSWORK1': 0})
    extra = {**rows[0], 'IND': 1380, 'OCC': 30, 'CPSID': 125, 'EARNWT': '1.25',
             'WTFINL': '7.50', 'QAGE': 3, 'EDUC': 73}
    for change in ({'QPAIDHOU': 4}, {'PAIDHOUR': 1}, {'UHRSWORK1': 997}, {'UHRSWORK1': 999},
                   {'UHRSWORK1': 99}, {'EARNWEEK2': '999999.99'}, {'HOURWAGE2': '999.99'},
                   {'QIND': 4}, {'QOCC': 4}, {'QEMPSTAT': 6}, {'QSEX': None, 'QEDUC': 6},
                   {'QHOURWAG': 4, 'QEARNWEE': 4, 'QUHRSWORK1': 21},
                   {'QPAIDHOU': -1, 'EDUC': 0}, {'IND': 0}, {'OCC': 0},
                   {'IND': 9890}, {'OCC': 9840}, {'IND': 9890, 'OCC': 9840},
                   {'EARNWT': '0'}, {'WTFINL': '0'}, {'MISH': 3}, {'AGE': 15}):
        rows.append(extra | change)


def selected_at(root, modify=people):
    fixture = seed_profiles(root, source_cases={'cps/monthly': {'rows': modify}})
    units = stage11_registry(tree_frames())
    path = fixture.dirs['cps_units'] / 'cps_category_units.parquet'
    units.write_parquet(path)
    fixture.repin('cps_units', path.name)
    return select_inputs(fixture.root, 'cps', fixture.cps)


@pytest.fixture(scope='module')
def observed(tmp_path_factory):
    root = tmp_path_factory.mktemp('monthly')
    selected = selected_at(root)
    paths = monthly.write_monthly(selected, root / 'fragments')
    return {key: pl.read_parquet(path) if path.suffix == '.parquet' else
            json.loads(path.read_text()) for key, path in paths.items()}


def profile(tables, *, field, unit=IND + '1380', policy='strict', component='pool',
            measure='quantile_50', table='support'):
    return tables[table].filter(unit_a=unit, unit_b_type='cps_' + field,
                                universe='earner_study:' + policy, measure=measure,
                                **({'component': component} if table == 'support' else {}))


def test_caps_precede_filters(observed):
    meta = observed['monthly_design']
    assert meta['caps_cents'][:2] == [3115, 5025]
    assert meta['caps_cents'][2:] == [5025] * 18
    assert meta['ceiling_cents'] == 3115
    assert meta['periods'][-1] == '2026-09' and '2025-10' not in meta['periods']
    for field, expected in [('hourwage2', 31.15), ('earnweek2', 700.10)]:
        assert profile(observed, field=field, unit=IND + '1370', table='targets')['value'].item(
            ) == pytest.approx(expected)
    cap = observed['diagnostics'].filter(reason='common_ceiling_applied', axis='industry')
    assert set(cap['policy']) == {'strict', 'sensitivity'}
    assert set(cap['component']) == {'2025-02'}
    assert cap['n_unweighted'].to_list() == [1, 1]
    assert all(Decimal(w) == 3 for w in cap['weight_sum_exact'])
    assert cap['weighted_mass'].to_list() == [0.15, 0.15]


def test_full_delivery_month_without_a_cap_refuses(tmp_path):
    def only_niu(rows):
        for row in rows:
            if row['MONTH'] == 1:
                row['HOURWAGE2'] = '999.99'
    with pytest.raises(ValueError, match='monthly hourly cap'):
        monthly.write_monthly(selected_at(tmp_path, only_niu), tmp_path / 'out')


@pytest.mark.parametrize('bad', [None, 0, -11, '101.5'])
def test_eligible_record_without_valid_household_refuses_with_count(tmp_path, bad):
    def invalid(rows):
        rows[0].update(CPSID=bad, EARNWT='0')
        rows[1].update(CPSID=bad, WTFINL='0')
    with pytest.raises(ValueError, match='invalid household identity: 2'):
        monthly.write_monthly(selected_at(tmp_path, invalid), tmp_path / 'out')


def test_common_household_draws(observed, tmp_path, monkeypatch):
    monkeypatch.setattr(monthly.estimation, 'SOURCE_BATCH', 3)
    monkeypatch.setattr(monthly.estimation, 'IO_ROWS', 4)
    ids = [*range(100, 108), 123, 124, 125]
    source = pl.DataFrame({'CPSID': [*reversed(ids), 100, None, 0]}).lazy()
    path, size = monthly._draw_file(source, tmp_path)
    assert size == len(ids) == observed['monthly_design']['households']
    draws = pl.read_parquet(path)
    assert draws['CPSID'].to_list() == ids
    expected = household_draws(ids)
    quartiles, ratios = [], []
    for r in range(1, 201):
        vector = expected.filter(replicate=r)['draws'].to_list()
        assert draws[f'draw_{r}'].to_list() == vector
        counts = dict(zip(ids, vector, strict=True))
        wage = Counter()
        numerator = denominator = 0
        for i in [0, *range(20)]:
            household = 100 + i % 8
            wage[200 + 41 * i] += counts[household] * (40 if i == 19 else 2)
            weight = counts[household] * (100 if i == 19 else 10)
            numerator += weight if i % 2 else 0
            denominator += weight
        # ELIGORG=0 households also enter staffing in each month.
        numerator += counts[124] * 190
        denominator += counts[124] * 290
        ratios.append(numerator / denominator)
        running = 0
        for value, mass in sorted(wage.items()):
            running += mass
            if running * 4 >= sum(wage.values()):
                quartiles.append(value)
                break
    target = profile(observed, field='earnweek2', unit=IND + '0170',
                     measure='quantile_25', table='targets').row(0, named=True)
    staffing = observed['targets'].filter(unit_a=IND + '0170', unit_b=OCC + '0010',
        universe='civilian_employed:strict', measure='forward_share').row(0, named=True)
    for stat, values in [(target, quartiles), (staffing, ratios)]:
        assert stat['se'] == pytest.approx(statistics.stdev(values))
        assert stat['se_method'] == 'bootstrap'
        assert stat['flags'] == ['bootstrap_approximate', 'size_gate_pending']
        actual = observed['replicates'].filter(unit_a=stat['unit_a'], unit_b=stat['unit_b'],
            measure=stat['measure'], universe=stat['universe']).sort('replicate')
        assert actual['replicate'].to_list() == list(range(1, 201))
        assert actual['estimate'].to_list() == pytest.approx(values)
    assert observed['monthly_design']['seed'] == 20261123
    assert 'replacement' in observed['monthly_design']['algorithm']


def test_month_20_uses_both_weights_and_divides_once(observed):
    p = profile(observed, field='earnweek2', unit=IND + '0170', component='2026-09')
    s = observed['support'].filter(unit_a=IND + '0170', unit_b=OCC + '0010',
        measure='monthly_average_total', universe='civilian_employed:strict', component='2026-09')
    assert p['cell_mass'].item() == 2
    # The non-earner in this month has the same full weight and is counted in staffing too.
    assert s['cell_mass'].item() / s['n_unweighted'].item() == 5
    assert p['n_unweighted'].item() == 1 and s['n_unweighted'].item() == 2
    assert profile(observed, field='earnweek2', unit=IND + '0170',
                   component='2025-01')['n_unweighted'].item() == 2


def test_feature_and_axis_evidence_and_substantive_membership(observed):
    # Independent count for each feature and axis in the isolated January category.
    base = {'YEAR': 2025, 'MONTH': 1}
    cases = [base.copy() for _ in range(21)]
    people(cases)
    specials = cases[-22:]
    for axis, unit, flag in [('IND', IND + '1380', 'QIND'), ('OCC', OCC + '0030', 'QOCC')]:
        for policy in ('strict', 'sensitivity'):
            available = [r for r in specials if r[axis] == (1380 if axis == 'IND' else 30)
                         and r['AGE'] >= 16 and r['MISH'] in (4, 8) and Decimal(r['EARNWT']) > 0]
            for field, measure, tests, flags in [
                ('earnweek2', 'quantile_50', lambda r: r['EARNWEEK2'] != '999999.99',
                 ['QEARNWEE']),
                ('hourwage2', 'quantile_50', lambda r: r['HOURWAGE2'] != '999.99'
                 and r.get('PAIDHOUR', 2) == 2, ['QPAIDHOU', 'QHOURWAG']),
                ('uhrswork1', 'quantile_50', lambda r: r.get('UHRSWORK1') not in (997, 999),
                 ['QUHRSWORK1']),
                ('educ', 'share', lambda r: r['EDUC'] != 0, ['QEDUC']),
                ('sex', 'share', lambda r: True, ['QSEX']),
                ('age', 'share', lambda r: True, ['QAGE'])]:
                n = sum(tests(r) and (policy == 'sensitivity' or all(
                    r.get(f, 0) in (-1, 0) for f in ['QEMPSTAT', flag, *flags]))
                        for r in available)
                stat = profile(observed, field=field, unit=unit, policy=policy, measure=measure)
                assert stat['denominator_n_unweighted'].unique().to_list() == [n]
                assert all(Decimal(x) == Decimal('1.25') * n for x in
                           stat['denominator_weight_sum_exact'])
                if n == 0:
                    assert stat['point_status'].item() == 'undefined'
                    assert stat['point_reason'].item() == 'zero_denominator'
                    assert profile(observed, field=field, unit=unit, policy=policy,
                                   measure=measure, table='targets').is_empty()
    diag = observed['diagnostics']
    assert {'hours_vary', 'not_applicable_or_missing'} <= set(diag.filter(
        feature='cps_uhrswork1', partition_kind='first_exclusion')['reason'])
    assert {'QPAIDHOU:allocated', 'QSEX:unavailable', 'QEDUC:longitudinal'} <= set(
        diag.filter(policy='sensitivity', partition_kind='retained_evidence')['reason'])
    assert 'feature:cps_educ:073' in observed['targets']['unit_b']
    assert set(observed['targets'].filter(unit_a=IND + '0170', unit_b_type='cps_age',
        universe='earner_study:strict')['unit_b']) == {
        'feature:cps_age:' + band for band in ['16-24', '25-34', '35-44', '45-54', '55-64', '65+']}


def test_military_pair_masses_and_zero_draws(observed):
    pairs = observed['native_pair_masses']
    assert pairs.n_unique() == pairs.height
    for a, b in [('1380', '9840'), ('9890', '0030')]:
        cell = pairs.filter(unit_a=IND + a, unit_b=OCC + b)
        assert set(cell['policy']) == {'sensitivity'}
        assert cell['replicate'].to_list() == list(range(201))
        assert Decimal(cell['weight_sum_exact'][0]) == Decimal('7.5')
        assert set(cell['n_unweighted']) == {1} and set(cell['pool_divisor']) == {20}
        assert any(Decimal(x) == 0 for x in cell['weight_sum_exact'])
        stat = observed['targets'].filter(unit_a=IND + a, unit_b=OCC + b).sort('measure')
        assert stat['measure'].to_list() == ['forward_share', 'monthly_average_total']
        assert all('special_military' in flags for flags in stat['flags'].to_list())
        assert stat['value'][1] == 0.375
        assert stat['se_method'].to_list() == ['none', 'bootstrap']
        rep = observed['replicates'].filter(unit_a=IND + a, unit_b=OCC + b,
                                            measure='forward_share')
        ids = rep.filter(status='undefined')['replicate'].to_list()
        support = observed['support'].filter(unit_a=IND + a, unit_b=OCC + b,
            measure='forward_share', component='pool').row(0, named=True)
        assert ids and ids == support['undefined_replicates']
        assert rep.filter(status='undefined')['reason'].unique().to_list() == ['zero_denominator']
    assert pairs.filter(unit_a=IND + '9890', unit_b=OCC + '9840').is_empty()
    assert observed['targets'].filter(family='worker_profile',
                                     unit_a=OCC + '9840').is_empty()
    cell = pairs.filter(unit_a=IND + '1380', unit_b=OCC + '0030', replicate=0)
    assert dict(cell.select('policy', 'n_unweighted').iter_rows()) == {
        'strict': 12, 'sensitivity': 15}
    native = observed['targets'].filter(unit_a=IND + '1380', unit_b=OCC + '9840',
        measure='forward_share')['value'].item()
    assert native == 1 / 16


def test_metadata_and_fragment_closure(observed):
    validate_targets(observed['targets'])
    meta = observed['features'].filter(feature='cps_hourwage2').row(0, named=True)
    assert meta['pay_units'] == 'nominal dollars per hour'
    assert meta['reference_period'] == 'current job' and 'minimum' in meta['topcode']
    assert set(meta['applicable_flags']) == {'QHOURWAG', 'QPAIDHOU'}
    assert 'PAIDHOUR' in ' '.join(meta['reference_locators'])
    assert any('hourly_topcodes' in ref for ref in meta['reference_locators'])
    absent = observed['features'].filter(availability='unavailable')
    assert set(absent['source_field']) == {'DEGFIELD', 'DEGFIELD2', 'WKSWORK2'}
    assert set(observed['targets']['unit_a']) <= set(observed['units']['unit'])
    assert set(observed['targets']['unit_b']) <= set(observed['units']['unit'])
    assert observed['replicates'].height == 200 * observed['targets'].height
    assert observed['support'].group_by('unit_a', 'unit_b', 'universe', 'measure').len()[
        'len'].unique().to_list() == [21]
    for table in ('support', 'diagnostics', 'native_pair_masses', 'replicates'):
        assert not {'CPSID', 'source_row'} & set(observed[table].columns)
    assert observed['units'].filter(unit=IND + '0170')['cps_candidates'].item().to_list(
        ) == ['211120']


def test_unavailable_features_have_component_coverage_and_decision_evidence(observed):
    diagnostics = observed['diagnostics']
    for feature in ('cps_degfield', 'cps_degfield2', 'cps_wkswork2'):
        rows = diagnostics.filter(feature=feature, reason='source_feature_unavailable')
        assert rows.height == 2 * 2 * 20
        september = rows.filter(axis='industry', policy='strict', component='2026-09')
        assert september['n_unweighted'].item() == 1
        assert Decimal(september['weight_sum_exact'].item()) == 40
    flag = diagnostics.filter(reason='QSEX:unavailable', partition_kind='retained_evidence')
    assert flag.height > 0
    assert flag['reference_locators'].unique().to_list() == [['dataDscr/var[@name="QSEX"]']]
    selected = diagnostics.filter(reason='selected', feature='cps_educ', axis='industry',
                                  policy='strict')['reference_locators'][0].to_list()
    assert 'dataDscr/var[@name="IND"]' in selected
    assert 'dataDscr/var[@name="QIND"]' in selected
    assert 'dataDscr/var[@name="QEDUC"]' in selected
    assert 'dataDscr/var[@name="QOCC"]' not in selected
    hours = diagnostics.filter(reason='hours_vary')['reference_locators'][0].to_list()
    assert any('uhrswork1.html' in loc for loc in hours)
    assert not any('earnweek2.html' in loc for loc in hours)


def test_each_native_mass_matches_literal_weight_and_common_multiplicity(observed):
    pairs = observed['native_pair_masses']
    keys = ['policy', 'unit_a', 'unit_b', 'replicate']
    assert pairs.select(keys).n_unique() == pairs.height
    source = [{'YEAR': 2025, 'MONTH': 1} for _ in range(21)]
    people(source)
    ids = sorted({r['CPSID'] for r in source})
    draws = household_draws(ids)['draws'].to_list()
    for policy in ('strict', 'sensitivity'):
        native = pairs.filter(policy=policy)
        expected = {}
        for row in source:
            a, b, w = row['IND'], row['OCC'], Decimal(row['WTFINL'])
            if (not a or not b or (a, b) == (9890, 9840) or w == 0 or
                    row['AGE'] < 16 or row['EMPSTAT'] not in (10, 12)):
                continue
            if policy == 'strict' and (a == 9890 or b == 9840 or
                    any(row.get(f) for f in ('QIND', 'QOCC', 'QEMPSTAT'))):
                continue
            household = ids.index(row['CPSID'])
            key = (IND + f'{a:04d}', OCC + f'{b:04d}')
            weights = expected.setdefault(key, [Decimal(0)] * 201)
            weights[0] += w
            for r, k in enumerate(draws[household::len(ids)], 1):
                weights[r] += w * k
        assert native.height == len(expected) * 201
        for (a, b), weights in expected.items():
            cell = native.filter(unit_a=a, unit_b=b).sort('replicate')
            assert list(map(Decimal, cell['weight_sum_exact'])) == weights


def test_ineligible_household_and_unlisted_codes(tmp_path):
    # A null cluster is permitted on a nonworker, but its pay still sets the cap.
    def ineligible(rows):
        people(rows)
        for row in rows:
            if row['EMPSTAT'] == 20:
                row['CPSID'] = None
    selected = selected_at(tmp_path, ineligible)
    units = pl.read_parquet(selected.members['cps_category_units'])
    rules = monthly.feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    work = tmp_path / 'work'
    work.mkdir()
    frame = monthly._source_file(selected, rules, units, work)
    monthly._check_clusters(frame)
    assert monthly._caps(frame, sorted(set(frame.select('period').collect()['period'])), rules)[0
        ] == 3115
    with pytest.raises(ValueError, match='delivered code'):
        monthly._source_file(selected, rules, units.filter(pl.col('code') != '0170'), work)


def test_documented_special_evidence_required(tmp_path):
    fixture = seed_profiles(tmp_path, source_cases={'cps/monthly': {'rows': people}})
    units = stage11_registry(tree_frames()).with_columns(evidence_monthly=pl.when(
        pl.col('code') == '9840').then(pl.lit('unresolved')).otherwise('evidence_monthly'))
    path = fixture.dirs['cps_units'] / 'cps_category_units.parquet'
    units.write_parquet(path)
    fixture.repin('cps_units', path.name)
    selected = select_inputs(fixture.root, 'cps', fixture.cps)
    with pytest.raises(ValueError, match='native unit evidence'):
        monthly.write_monthly(selected, tmp_path / 'out')


@pytest.mark.parametrize('remove_ddi_flag', [True, False], ids=['absent-DDI', 'documented-DDI'])
def test_absent_flag_removes_only_its_strict_feature(tmp_path, remove_ddi_flag):
    def without_flag(rows):
        for row in rows:
            row.pop('QHOURWAG')
    def without_metadata(meta):
        if remove_ddi_flag:
            meta.pop('QHOURWAG')
    fixture = seed_profiles(tmp_path, source_cases={'cps/monthly': {
        'rows': without_flag, 'metadata': without_metadata}})
    path = fixture.dirs['cps_units'] / 'cps_category_units.parquet'
    stage11_registry(tree_frames()).write_parquet(path)
    fixture.repin('cps_units', path.name)
    selected = select_inputs(fixture.root, 'cps', fixture.cps)
    work = tmp_path / 'analysis'
    work.mkdir()
    rules = monthly.feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    source = monthly._source_file(selected, rules, pl.read_parquet(path), work)
    for field, policy, reason in [('HOURWAGE2', 'strict', 'QHOURWAG:unavailable'),
                                  ('HOURWAGE2', 'sensitivity', 'selected'),
                                  ('EARNWEEK2', 'strict', 'selected')]:
        rows, _ = monthly._members(source, rules, {'axis': 'industry', 'policy': policy},
                                   field, 1500)
        assert rows.select(pl.col('reason').unique()).collect().item() == reason


def test_missing_household_column_reports_eligible_position_count(tmp_path):
    def missing(rows):
        for row in rows:
            del row['CPSID']
    with pytest.raises(ValueError, match='invalid household identity: 21'):
        monthly.write_monthly(selected_at(tmp_path, missing), tmp_path / 'out')


def test_undocumented_age_cannot_establish_worker_eligibility(tmp_path):
    def ages(rows):
        rows[0]['AGE'] = 100
        rows[1]['AGE'] = 99
    selected = selected_at(tmp_path, ages)
    rules = monthly.feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    work = tmp_path / 'analysis'
    work.mkdir()
    units = pl.read_parquet(selected.members['cps_category_units'])
    source = monthly._source_file(selected, rules, units, work)
    for axis, field in [('industry', 'EARNWEEK2'), ('occupation', 'EDUC'),
                        ('industry_occupation', None)]:
        for policy in ('strict', 'sensitivity'):
            rows, _ = monthly._members(source, rules, {'axis': axis, 'policy': policy},
                                       field, 1500)
            reasons = dict(rows.filter(pl.col('AGE') >= 99).select('AGE', 'reason').collect(
                ).iter_rows())
            assert reasons == {99: 'selected', 100: 'outside_civilian_universe'}

def test_hours_release_band_controls_quantiles_support_and_evidence(observed):
    for policy in ('strict', 'sensitivity'):
        for measure, expected in [('quantile_25', 40), ('quantile_50', 99), ('quantile_75', 99)]:
            group = dict(field='uhrswork1', policy=policy, measure=measure, unit=OCC + '8025')
            assert profile(observed, table='targets', **group)['value'].item() == expected
            for component in ('2025-01', 'pool'):
                support = profile(observed, component=component, **group)
                assert support['denominator_n_unweighted'].item() == 3
                assert Decimal(support['denominator_weight_sum_exact'].item()) == 5
        # All four unavailable responses belong to this group; 997/999 are distinct releases.
        diag = observed['diagnostics'].filter(feature='cps_uhrswork1', component='2025-01',
            axis='occupation', policy=policy, partition_kind='first_exclusion')
        missing = diag.filter(reason='unavailable').row(0, named=True)
        assert missing['n_unweighted'] == 4 and Decimal(missing['weight_sum_exact']) == 17
        for reason in ('hours_vary', 'not_applicable_or_missing'):
            assert diag.filter(reason=reason)['n_unweighted'].item() == 2
    registry = observed['features'].filter(feature='cps_uhrswork1').row(0, named=True)
    assert registry['topcode'] == '99 = 99 hours per week or more'
    assert any(r.endswith('uhrswork1.html#99 = 99 hours per week or more')
               for r in registry['reference_locators'])


def test_sex_shares_use_both_released_categories_and_exclude_niu(observed):
    for policy in ('strict', 'sensitivity'):
        group = dict(field='sex', policy=policy, unit=OCC + '8025', measure='share')
        target = profile(observed, table='targets', **group).sort('unit_b')
        assert target['unit_b'].to_list() == ['feature:cps_sex:1', 'feature:cps_sex:2']
        assert target['value'].to_list() == pytest.approx([10 / 14, 4 / 14])
        for component in ('pool', '2025-01'):
            support = profile(observed, component=component, **group).sort('unit_b')
            assert support['n_unweighted'].to_list() == [2, 2]
            assert support['denominator_n_unweighted'].to_list() == [4, 4]
            assert list(map(Decimal, support['cell_weight_sum_exact'])) == [10, 4]
            assert list(map(Decimal, support['denominator_weight_sum_exact'])) == [14, 14]


def test_monthly_design_serializes_only_aggregate_metadata(observed):
    prefix = 'references/stage12-cps-earnings/earnings_fixture/hourly_topcodes.html#'
    locators = [prefix + value for value in
                worker_profile_references.REGISTRY['hourly_topcodes'].rules.values()]
    periods = [f'2025-{m:02d}' for m in range(1, 13) if m != 10]
    periods.extend(f'2026-{m:02d}' for m in range(1, 10))
    allowed = {
        'periods': periods, 'caps_cents': [3115] + [5025] * 19, 'ceiling_cents': 3115,
        'households': 11, 'seed': 20261123, 'replicates': 200, 'pool_divisor': 20,
        'frame': 'sorted distinct positive CPSID in full monthly labor-force delivery',
        'algorithm': 'one random.Random stream, choices(range(H), k=H) with replacement',
        'se_label': 'bootstrap_approximate', 'reference_locators': locators,
    }
    # Compare the complete JSON tree including integer vs. floating-point encodings. A label
    # or extra nested member cannot conceal source positions, household IDs or draw vectors.
    assert json.dumps(observed['monthly_design'], sort_keys=True) == json.dumps(
        allowed, sort_keys=True)


def test_next_household_vector_is_allocated_after_previous_release(tmp_path, monkeypatch):
    vectors = []

    class TrackedArray(array):
        def __mul__(self, size):
            assert all(ref() is None for ref in vectors), 'previous household counts still live'
            counts = super().__mul__(size)
            vectors.append(weakref.ref(counts))
            return counts

    monkeypatch.setattr(monthly, 'array', TrackedArray)
    source = pl.DataFrame({'CPSID': list(range(1, 38))}).lazy()
    path, n = monthly._draw_file(source, tmp_path)
    assert n == 37 and pl.scan_parquet(path).select(pl.len()).collect().item() == n
    assert len(vectors) == 200 and all(ref() is None for ref in vectors)
