'''Native profile membership and exact signed distribution estimates on synthetic records.'''

import math
from decimal import Decimal

import polars as pl
import pytest
from test_acs_mapping_contract import code_row
from worker_profile_fixtures import seed_profiles

from embedding_data import acs_mapping_contract as mapping
from embedding_data import worker_profile_estimation as estimation
from embedding_data.acs_worker_profiles import write_acs_profiles
from embedding_data.target_contract import validate_targets
from embedding_data.worker_profile_inputs import select_inputs

def inputs(values, point, first, *, kind='quantile', design='acs'):
    n = len(values)
    unit = 'acs_industry_category' if design == 'acs' else 'cps_industry_category'
    frame = pl.DataFrame({
        'unit_a': [f'feature:{unit}:example'] * n, 'unit_a_type': [unit] * n,
        'component': ['2023' if design == 'acs' else '2025-01'] * n,
        'axis': ['industry'] * n, 'base_universe': ['workers'] * n, 'policy': ['strict'] * n,
        'feature': ['acs_test' if design == 'acs' else 'cps_test'] * n,
        'kind': [kind] * n, 'value': values,
        'point': list(map(Decimal, point)),
        **{f'rep_{r}': list(map(Decimal, first if r == 1 else point))
           for r in range(1, (80 if design == 'acs' else 200) + 1)},
    })
    return frame.lazy()


def read(paths, name):
    return pl.read_parquet(paths[name])


@pytest.mark.parametrize('order', [[0, 1, 2, 3], [1, 0, 2, 3]])
def test_first_crossing_across_batches(tmp_path, monkeypatch, order):
    monkeypatch.setattr(estimation, 'SOURCE_BATCH', 1)
    monkeypatch.setattr(estimation, 'MERGE_FAN_IN', 2)
    frame = inputs([10, 10, 20, 30], [1] * 4, [2, 1, -2, 3]).collect()[order].lazy()
    paths = estimation.write_distributions(frame, design='acs', scratch=tmp_path)
    targets = read(paths, 'targets').sort('measure')
    assert targets['value'].to_list() == [10, 10, 20]
    assert targets['se'][2] == pytest.approx(math.sqrt(4 / 80 * 100))
    series = read(paths, 'replicates')
    assert series.height == 240 and series['replicate'].dtype == pl.UInt16
    assert series.filter(pl.col('replicate') == 1)['estimate'].to_list() == [10, 10, 10]
    diag = read(paths, 'diagnostics')
    counts = dict(diag.select('reason', 'n_unweighted').iter_rows())
    assert counts['nonmonotone_distributions'] == counts['nonmonotone_group_replicates'] == 1
    assert counts['monotone_only_lost_se_groups'] == 1


def test_signed_tie_before_crossing(tmp_path, monkeypatch):
    monkeypatch.setattr(estimation, 'SOURCE_BATCH', 1)
    paths = estimation.write_distributions(
        inputs([10, 10, 20], [1, 1, 1], [5, -4, 3]), design='acs', scratch=tmp_path)
    row = read(paths, 'replicates').filter(measure='quantile_50', replicate=1).row(0, named=True)
    assert row['estimate'] == 20


@pytest.mark.parametrize('negative', [0, -1])
def test_undefined_replicate_retains_point(tmp_path, negative):
    paths = estimation.write_distributions(
        inputs([10, 20], [1, 1], [1, negative - 1]), design='acs', scratch=tmp_path)
    row = read(paths, 'targets').filter(measure='quantile_50').row(0, named=True)
    assert (row['value'], row['se'], row['se_method']) == (10, None, 'none')
    support = read(paths, 'support').filter(record_kind='pool', measure='quantile_50')
    assert support['undefined_replicates'][0].to_list() == [1]
    assert '1:nonpositive_total' in support['se_reason'][0]
    series = read(paths, 'replicates').filter(replicate=1)
    assert series['estimate'].null_count() == 3
    assert series['reason'].to_list() == ['nonpositive_total'] * 3


def test_signed_ratio_and_empty_point(tmp_path):
    paths = estimation.write_distributions(
        inputs(['01', '02'], [1, 2], [1, -3], kind='share'), design='acs', scratch=tmp_path / 'a')
    series = read(paths, 'replicates').filter(replicate=1).sort('unit_b')
    assert series['estimate'].to_list() == [-0.5, 1.5]
    row = read(paths, 'support').filter(record_kind='pool').sort('unit_b').row(0, named=True)
    assert (Decimal(row['cell_weight_sum_exact']), Decimal(row['denominator_weight_sum_exact']),
            row['cell_mass'], row['denominator_mass']) == (1, 3, 0.5, 1.5)
    empty = estimation.write_distributions(
        inputs([10], [0], [1]), design='acs', scratch=tmp_path / 'b')
    assert read(empty, 'targets').is_empty()
    assert set(read(empty, 'support')['point_status']) == {'undefined'}


def test_monthly_shared_estimator(tmp_path):
    paths = estimation.write_distributions(
        inputs([12, 21], [1, 1], [0, 2], design='monthly'), design='monthly', scratch=tmp_path)
    row = read(paths, 'targets').filter(measure='quantile_50').row(0, named=True)
    assert (row['se_method'], row['value'], row['n_weighted']) == ('bootstrap', 12, 0.1)
    assert row['se'] == pytest.approx(9 / math.sqrt(200))
    assert row['flags'] == ['bootstrap_approximate', 'size_gate_pending']
    assert read(paths, 'replicates').height == 600


def code(system, token, *, special=False):
    row = code_row()
    row.update(system=system, source_token=token, source_scheme=system + '_fixture',
               reference_ids=['fixture'], reference_locators=['table, row 1'])
    if special:
        row.update(mapping_status='documented_special',
                   special_reason='military_rank_not_specified',
                   native_finest_candidates=[], canonical_finest_candidates=[],
                   canonical_candidate_paths=[], native_node_id=None,
                   canonical_common_node_id=None,
                   canonical_scalar_code=None, canonical_scalar_node_id=None)
    row['code_lookup_id'] = mapping.lookup_id([row[k] for k in mapping.NATURAL_KEYS['code']])
    return row


@pytest.fixture(scope='module')
def published(tmp_path_factory):
    root = tmp_path_factory.mktemp('acs')
    industry, occupation, military = code('naics', '111111'), code('soc', '111011'), code(
        'soc', '559830', special=True)
    ages = [15, 16, 24, 25, 34, 35, 44, 45, 54, 55, 64, 65]

    def people(rows):
        base = rows.copy()
        rows.clear()
        for i, age in enumerate(ages):
            rows.append(dict(base[0 if i < 6 else -1], AGE=age, WKSWORK2=i % 6 + 1,
                             EMPSTATD=12 if i == 0 else 10, CLASSWKRD=24 if i == 1 else 22,
                             QCLASSWK=4 if i == 2 else 0, QIND=3 if i == 3 else 0,
                             QOCC=4 if i == 4 else 0, QDEGFIELD=4 if i == 5 else 0,
                             DEGFIELD2=0 if i == 6 else 11, QEDUC=5,
                             INCWAGE=[0, 20, 999998, 999999][min(i, 3)],
                             INCWAGE_CPIU_2010=[0.0, 17.25, 48123.5][min(i, 2)],
                             INDNAICS='111111', OCCSOC='559830' if i == 11 else '111011',
                             PERWT=1, **{f'REPWTP{r}': 1 for r in range(1, 81)}))

        rows.append(dict(rows[-1], EMPSTATD=20, QEMPSTAT=4, QIND=4))

    def annotations(frame):
        return frame.with_columns(
            industry_code_lookup_id=pl.lit(industry['code_lookup_id']),
            occupation_code_lookup_id=pl.when(pl.col('source_row') == 11).then(
                pl.lit(military['code_lookup_id'])).otherwise(pl.lit(occupation['code_lookup_id'])))

    fixture = seed_profiles(root, source_cases={'acs/core': {'rows': people,
                                                             'companion': annotations}})
    registry = pl.DataFrame([industry, occupation, military], schema=mapping.CODE_SCHEMA).sort(
        list(mapping.NATURAL_KEYS['code']))
    registry.write_parquet(fixture.dirs['mapping'] / 'acs_code_lookup.parquet')
    fixture.repin('mapping', 'acs_code_lookup.parquet')
    selected = select_inputs(fixture.root, 'acs', fixture.acs)
    return write_acs_profiles(selected, root / 'scratch'), registry


def test_acs_feature_denominators(published):
    paths, registry = published
    support = read(paths, 'support').filter(record_kind='pool')

    def denominator(axis, policy, field='sex', base='civilian_employed'):
        rows = support.filter(unit_a_type=f'acs_{axis}_category', unit_b_type='acs_' + field,
                              universe=base + ':' + policy)
        return rows['denominator_n_unweighted'].unique().to_list()

    assert denominator('industry', 'strict') == [11]
    assert denominator('occupation', 'strict') == [10]
    assert denominator('industry', 'strict', base='private_wage_salary') == [9]
    assert denominator('industry', 'sensitivity', base='private_wage_salary') == [11]
    assert denominator('industry', 'strict', 'degfield') == [10]
    assert denominator('industry', 'strict', 'degfield2') == [9]
    assert denominator('industry', 'sensitivity', 'degfield') == [12]
    assert denominator('industry', 'sensitivity', 'degfield2') == [11]
    diag = read(paths, 'diagnostics').filter(axis='industry', policy='sensitivity',
                                           base_universe='civilian_employed',
                                            feature='acs_degfield')
    totals = dict(diag.group_by('reason').agg(pl.col('n_unweighted').sum()).iter_rows())
    assert totals['QIND:unavailable'] == totals['QDEGFIELD:allocated'] == 1
    assert totals['eligible_base'] == 12
    units = read(paths, 'units').filter(kind='observed_code')
    original = units.select(pl.col('code_' + n).alias(n) for n in registry.columns)
    assert original.sort('code_lookup_id').equals(registry.sort('code_lookup_id'))


def test_acs_released_scales(published):
    paths, _ = published
    targets = read(paths, 'targets').filter(
        universe='civilian_employed:sensitivity', unit_a_type='acs_industry_category')
    wage = targets.filter(unit_b_type='acs_incwage_cpiu_2010').sort('measure')
    assert wage['value'].to_list() == [0.0, 0.0, 17.25]
    assert wage['n_unweighted'].to_list() == [2] * 3
    age = targets.filter(unit_b_type='acs_age').sort('unit_b')
    assert dict(zip([k.split(':')[-1] for k in age['unit_b']], age['n_unweighted'], strict=True)
                ) == {'under_16': 1, '16-24': 2, '25-34': 2, '35-44': 2, '45-54': 2,
                      '55-64': 2, '65+': 1}
    weeks = targets.filter(unit_b_type='acs_wkswork2').sort('measure')
    assert weeks['value'].to_list() == [2, 3, 5]
    registry = read(paths, 'features')
    bands = registry.filter(feature='acs_wkswork2')['categories_json'].item()
    assert all(band in bands for band in ['1-13', '14-26', '27-39', '40-47', '48-49', '50-52'])
    money = registry.filter(feature='acs_incwage_cpiu_2010').row(0, named=True)
    assert '2010' in money['pay_units'] and money['reference_period'] == 'past 12 months'
    assert 'state' in money['topcode']
    diag = read(paths, 'diagnostics').filter(
        feature='acs_incwage_cpiu_2010', axis='industry', policy='sensitivity',
        base_universe='civilian_employed', reason='valid_zero_wage')
    assert diag['n_unweighted'].sum() == 1 and diag['weighted_mass'].sum() == 0.5

def test_absent_component_has_zero_contribution(tmp_path):
    paths = estimation.write_distributions(
        inputs([10, 12], [1, 1], [0, 2]), design='acs', scratch=tmp_path)
    rows = read(paths, 'support').filter(record_kind='component', measure='quantile_25')
    assert rows['component'].to_list() == ['2023', '2024']
    assert rows['n_unweighted'].to_list() == [2, 0]
    assert rows['cell_mass'].to_list() == [1.0, 0.0]


def test_large_integer_masses_remain_exact(tmp_path):
    mass = 2**62
    frame = inputs([10, 10, 20], [mass] * 3, [mass] * 3).with_columns(
        pl.col('point', '^rep_.*$').cast(pl.Int64))
    paths = estimation.write_distributions(frame, design='acs', scratch=tmp_path)
    rows = read(paths, 'replicates').filter(measure='quantile_50', replicate=1)
    assert rows['estimate'].item() == 10
    assert Decimal(rows['denominator_sum_exact'].item()) == 3 * mass


def test_entirely_excluded_strict_feature_preserves_support(tmp_path):
    frame = inputs([1, 2], [2, 3], [4, 0], kind='share').with_columns(
        pl.lit(None, dtype=pl.String).alias('value'))
    paths = estimation.write_distributions(frame, design='acs', scratch=tmp_path)
    assert read(paths, 'targets').is_empty()
    support = read(paths, 'support').filter(record_kind='pool').row(0, named=True)
    assert support['point_reason'] == 'zero_denominator'
    assert support['denominator_n_unweighted'] == 0 and support['denominator_mass'] == 0



def test_decimal_ties_exceed_a_single_decimal128_sum(tmp_path, monkeypatch):
    monkeypatch.setattr(estimation, 'SOURCE_BATCH', 2)
    mass = '6' + '0' * 37
    frame = inputs([10, 10, 10, 20], [mass] * 4, [mass] * 4)
    paths = estimation.write_distributions(frame, design='acs', scratch=tmp_path)
    row = read(paths, 'replicates').filter(measure='quantile_75', replicate=1).row(0, named=True)
    assert row['estimate'] == 10
    assert Decimal(row['denominator_sum_exact']) == Decimal('24' + '0' * 37)

def test_profile_fragment_closure_and_full_feature_loss(published):
    paths, _ = published
    for table, keys in estimation.KEYS.items():
        frame = read(paths, table)
        assert frame.schema == estimation.SCHEMAS[table]
        assert frame.equals(frame.sort(keys))
        assert not frame.select(keys).is_duplicated().any()
    targets = read(paths, 'targets')
    validate_targets(targets)
    assert targets.filter(unit_b_type='acs_educd', universe='civilian_employed:strict').is_empty()
    retained = targets.filter(unit_b_type='acs_educd', universe='civilian_employed:sensitivity')
    assert set(retained['unit_b']) == {'feature:acs_educd:101'}
    counts = read(paths, 'diagnostics').filter(
        feature='acs_educd', axis='industry', policy='strict', base_universe='civilian_employed',
        partition_kind='first_exclusion').group_by('reason').agg(pl.col('n_unweighted').sum())
    assert dict(counts.iter_rows()) == {
        'outside_civilian_universe': 1, 'QIND:unavailable': 1, 'QEDUC:allocated': 11}
    assert set(targets['flags'].explode()) == {'size_gate_pending'}


def test_missing_and_niu_raw_wages_with_valid_adjusted_amounts(published):
    paths, _ = published
    diag = read(paths, 'diagnostics').filter(
        feature='acs_incwage_cpiu_2010', axis='industry', policy='sensitivity',
        base_universe='civilian_employed', partition_kind='first_exclusion')
    counts = dict(diag.group_by('reason').agg(pl.col('n_unweighted').sum()).iter_rows())
    assert counts == {'outside_civilian_universe': 1, 'unavailable': 1,
                      'not_applicable': 9, 'selected': 2}


@pytest.fixture(scope='module')
def review_profiles(tmp_path_factory):
    root = tmp_path_factory.mktemp('acs-decisions')
    a, b = code('naics', '111111'), code('naics', '222222')
    occ, military = code('soc', '111011'), code('soc', '559830', special=True)
    military['reference_locators'] = ['military reference table, SOC row 559830']

    def people(rows):
        early, late = sorted((rows[0], rows[-1]), key=lambda row: row['YEAR'])
        changes = [
            dict(CLASSWKRD=23, SEX=1, INCWAGE=999999, INCWAGE_CPIU_2010=None),
            dict(QEMPSTAT=4, QEDUC=None, INCWAGE=10, INCWAGE_CPIU_2010=None),
            dict(QIND=4, QDEGFIELD=4, QEDUC=5, INCWAGE=999998, INCWAGE_CPIU_2010=None),
            dict(SEX=1, QEDUC=5), dict(CLASSWKRD=24, QEDUC=None), dict(), dict(EMPSTATD=20),
        ]
        rows.clear()
        for i, change in enumerate(changes):
            mass = 3 if i == 3 else 1
            row = dict(early if i < 3 else late, SEX=2, CLASSWKRD=22, DEGFIELD=11,
                       INCWAGE=5200, INCWAGE_CPIU_2010=4000.0, UHRSWORK=99,
                       INDNAICS='111111' if i < 3 else ('222222' if i != 5 else None),
                       OCCSOC='559830' if i == 5 else '111011', PERWT=mass,
                       **{f'REPWTP{r}': mass for r in range(1, 81)})
            if i == 0:
                row['REPWTP80'] = 5
            rows.append({**row, **change})

    def annotations(frame):
        return frame.with_columns(
            industry_code_lookup_id=pl.when(pl.col('source_row') < 3).then(
                pl.lit(a['code_lookup_id'])).when(pl.col('source_row') != 5).then(
                pl.lit(b['code_lookup_id'])),
            occupation_code_lookup_id=pl.when(pl.col('source_row') == 5).then(
                pl.lit(military['code_lookup_id'])).otherwise(pl.lit(occ['code_lookup_id'])))

    fixture = seed_profiles(root, source_cases={'acs/core': {'rows': people,
                                                             'companion': annotations}})
    registry = pl.DataFrame([a, b, occ, military], schema=mapping.CODE_SCHEMA).sort(
        list(mapping.NATURAL_KEYS['code']))
    registry.write_parquet(fixture.dirs['mapping'] / 'acs_code_lookup.parquet')
    fixture.repin('mapping', 'acs_code_lookup.parquet')
    selected = select_inputs(fixture.root, 'acs', fixture.acs)
    return write_acs_profiles(selected, root / 'scratch'), a, b, military


def test_raw_wage_class_precedes_missing_adjustment(review_profiles):
    paths, *_ = review_profiles
    diag = read(paths, 'diagnostics').filter(
        feature='acs_incwage_cpiu_2010', axis='industry', policy='sensitivity',
        base_universe='civilian_employed', component='2023', partition_kind='first_exclusion')
    assert dict(diag.select('reason', 'n_unweighted').iter_rows()) == {
        'not_applicable': 1, 'unavailable': 1, 'adjusted_value_unavailable': 1}


def test_diagnostics_cite_the_membership_decision(review_profiles):
    paths, _, _, military = review_profiles
    diag = read(paths, 'diagnostics').filter(feature='acs_incwage_cpiu_2010')

    def locators(reason, *, axis='industry', base='civilian_employed', policy='sensitivity',
                 partition='first_exclusion'):
        rows = diag.filter(reason=reason, axis=axis, base_universe=base, policy=policy,
                           partition_kind=partition)
        assert rows.height
        return [set(group) for group in rows['reference_locators']]

    def ddi(field):
        return f'dataDscr/var[@name="{field}"]'

    industry = {ddi('INDNAICS'), 'acs_core_canonical.parquet#industry_code_lookup_id',
                'acs_code_lookup.parquet#code_lookup_id,mapping_status'}
    assert locators('outside_civilian_universe') == [{ddi('EMPSTATD')}]
    assert locators('outside_private_universe', base='private_wage_salary') == [{ddi('CLASSWKRD')}]
    assert locators('unusable_industry_category') == [industry]
    assert locators('special_military', axis='occupation') == [{
        ddi('OCCSOC'), 'acs_core_canonical.parquet#occupation_code_lookup_id',
        'acs_code_lookup.parquet#code_lookup_id,mapping_status',
        'acs_code_lookup.parquet#code_lookup_id=' + military['code_lookup_id'],
        'military reference table, SOC row 559830'}]
    assert locators('not_applicable') == [{ddi('INCWAGE')}]
    assert locators('unavailable') == [{ddi('INCWAGE')}]
    assert locators('adjusted_value_unavailable') == [{ddi('INCWAGE_CPIU_2010')}]
    assert all(group == industry | {ddi(f) for f in ('EMPSTATD', 'CLASSWKRD', 'QEMPSTAT',
                                                       'QIND', 'QCLASSWK')}
               for group in locators('eligible_base', base='private_wage_salary',
                                     policy='strict', partition='base'))


def test_private_nonprofit_and_applicable_employment_evidence(review_profiles):
    paths, a, *_ = review_profiles
    unit = 'feature:acs_industry_category:' + a['code_lookup_id']
    rows = read(paths, 'support').filter(record_kind='pool', unit_b_type='acs_sex', unit_a=unit)
    strict = rows.filter(universe='private_wage_salary:strict')
    assert strict['denominator_n_unweighted'].to_list() == [1]
    assert strict['unit_b'].to_list() == ['feature:acs_sex:1']
    diag = read(paths, 'diagnostics').filter(
        axis='industry', base_universe='private_wage_salary', feature='acs_sex', component='2023')
    counts = dict(diag.filter(policy='strict', partition_kind='first_exclusion')
                  .select('reason', 'n_unweighted').iter_rows())
    assert counts == {'selected': 1, 'QEMPSTAT:allocated': 1, 'QIND:allocated': 1}
    retained = diag.filter(policy='sensitivity', reason='QEMPSTAT:allocated',
                           partition_kind='retained_evidence')
    assert retained['n_unweighted'].to_list() == [1]


def test_retained_overlapping_and_null_evidence(review_profiles):
    paths, *_ = review_profiles
    rows = read(paths, 'diagnostics').filter(
        axis='industry', base_universe='civilian_employed', component='2023',
        policy='sensitivity', partition_kind='retained_evidence')
    counts = rows.select('feature', 'reason', 'n_unweighted')
    degrees = dict(counts.filter(feature='acs_degfield').drop('feature').iter_rows())
    assert degrees == {'QEMPSTAT:allocated': 1, 'QIND:allocated': 1, 'QDEGFIELD:allocated': 1}
    education = dict(counts.filter(feature='acs_educd').drop('feature').iter_rows())
    assert education == {'QEMPSTAT:allocated': 1, 'QIND:allocated': 1,
                         'QEDUC:allocated': 1, 'QEDUC:unavailable': 1}


def test_strict_distinguishes_null_from_allocated_feature_flag(review_profiles):
    paths, *_ = review_profiles
    diag = read(paths, 'diagnostics').filter(
        axis='industry', base_universe='civilian_employed', component='2024', feature='acs_educd',
        policy='strict', partition_kind='first_exclusion')
    counts = dict(diag.select('reason', 'n_unweighted').iter_rows())
    assert counts == {'QEDUC:allocated': 1, 'QEDUC:unavailable': 1, 'outside_civilian_universe': 1,
                      'unusable_industry_category': 1}


def test_category_share_within_each_native_unit_and_terminal_replicate(review_profiles):
    paths, a, b, _ = review_profiles
    selected = {'unit_b': 'feature:acs_sex:1', 'universe': 'civilian_employed:sensitivity',
                'unit_a_type': 'acs_industry_category'}
    targets = read(paths, 'targets').filter(**selected)
    unit_a, unit_b = ['feature:acs_industry_category:' + row['code_lookup_id'] for row in (a, b)]
    assert dict(targets.select('unit_a', 'value').iter_rows()) == {unit_a: 1 / 3, unit_b: 3 / 4}
    series = read(paths, 'replicates').filter(**selected, unit_a=unit_a)
    assert series['estimate'].to_list() == [1 / 3] * 79 + [5 / 7]
    assert targets.filter(unit_a=unit_a)['se'].item() == pytest.approx(
        math.sqrt((4 / 80) * (5 / 7 - 1 / 3)**2))


def test_released_hours_topcode_and_registry(review_profiles):
    paths, *_ = review_profiles
    targets = read(paths, 'targets').filter(unit_b_type='acs_uhrswork', measure='quantile_75')
    assert targets.height and set(targets['value']) == {99.0}
    meta = read(paths, 'features').filter(feature='acs_uhrswork').row(0, named=True)
    assert meta['topcode'] == '99 (Topcode)' and meta['pay_units'] == 'hours per week'
    assert meta['reference_period'] == 'usual week in past 12 months'
