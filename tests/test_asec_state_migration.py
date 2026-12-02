'''Annual ASEC evidence, signed replicates and authenticated state endpoints.'''

import gzip
from decimal import Decimal
from math import sqrt
from pathlib import Path

import polars as pl
import pytest
import worker_profile_fixtures as fixtures

from embedding_data import asec_state_migration as migration
from embedding_data import geography_parsers, worker_profile_estimation
from embedding_data.geography_tables import NODE_SCHEMA
from embedding_data.worker_profile_inputs import select_inputs
from embedding_data.worker_profile_rules import feature_rules

PROFILE = 'cps/asec'
ALL = 'interstate_movers'
JOB = 'job_related_interstate_movers'
POLICIES = ('strict', 'sensitivity')


def node(code):
    return f'geography:2025:state:{code:02}'


def state_frame():
    archive = Path(__file__).parent / 'fixtures/acs_mapping/national/state-geocodes-v2025.xlsx.gz'
    raw = pl.read_excel(gzip.decompress(archive.read_bytes()), has_header=False,
                        drop_empty_rows=False, read_options={'dtypes': 'string'})
    states = geography_parsers.parse_states(raw)['states']
    return pl.DataFrame([(node(int(code)), 'geography', 2025, 'state', code, title)
                         for code, title in states.select('state_fips', 'state_title').rows()],
                        schema=NODE_SCHEMA, orient='row')


def delivery_rows(rows):
    base = rows[0].copy()
    rows.clear()

    def add(origin, dest, weight=1, reason=4, *, year=2025, reps=None, **fields):
        row = {**base, 'YEAR': year, 'SERIAL': len(rows) + 1, 'MIGSTA1': origin, 'STATEFIP': dest,
               'ASECWT': weight, 'WHYMOVE': reason, 'EMPSTAT': 32, 'ELIGORG': 0,
               'IND': 0, 'OCC': 0, **fields}
        row.update({f'REPWTP{i}': (reps or {}).get(i, weight) for i in range(1, 161)})
        rows.append(row)

    add(1, 9, 6, AGE=1, reps={1: 2})
    add(1, 51, 4, reason=7, reps={1: 8}, EMPSTAT=10, OCC=10)
    add(9, 1, 3, year=2026)
    add(1, 9, 9, year=2026, reason=8)
    # Last replicate has a negative origin mass. Another origin sums to zero.
    add(11, 2, '3.25', reason=5, reps={160: 1})
    add(11, 6, '1.75', reason=6, reps={160: -3})
    add(6, 11, 2, reps={159: -1})
    add(6, 2, 3, reps={159: 1})
    # Different weights identify every retained/excluded flag and primary reason.
    for flag, weight in enumerate((10, 20, 30, 40, 50, 60)):
        add(4, 11, weight, reason=(4, 5, 6, 8, 4, 5)[flag], QMIGRAT1G=flag)
    add(4, 11, 7, QWHYMOVE=2)
    add(4, 11, 11, QMIGRAT1=2, QMIGST1B=4, QMIGRAT1G=1, QWHYMOVE=3)
    add(4, 11, 13, QMIGST1B=None)
    add(4, 11, 17, reason=None)
    add(4, 11, 19, reason=0)
    add(4, 11, 23, reason=17)
    add(4, 11, 29, QWHYMOVE=None)
    add(4, 11, 31, AGE=17, QMIGRAT1=1)
    add(4, 11, 37, AGE=18, QMIGST1B=9)
    add(4, 11, 41, AGE=99, QMIGRAT1G=None)
    add(4, 9, 79, AGE=100)
    add(4, 9, 83, AGE=0, QMIGST1B=2)
    add(4, 9, 89, AGE=None)
    add(4, 9, 0, reps={1: 100})
    add(91, 9, 43)
    add(99, 9, 47)
    add(0, 9, 53)
    add(None, 9, 59)
    add(72, 9, 61)
    add(4, 72, 67)
    add(4, 99, 71)
    add(4, None, 73)
    add(4, 4, 97)
    add(4, 9, 5, MIGRATE1=6200)
    for move in (None, 0, 1, 2, 3, 4, 6, 9):
        add(4, 9, 5, MIGRATE1=move, QMIGRAT1=3)


def selected_fixture(directory, states, *, metadata=None, rows=delivery_rows):
    graph = fixtures._graph_run

    def seeded(path, version, tables):
        if version == 'geography-v1':
            tables = {'geography_nodes': states}
        return graph(path, version, tables)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(fixtures, '_graph_run', seeded)
        setup = fixtures.seed_profiles(directory, source_cases={
            PROFILE: {'rows': rows, 'metadata': metadata}})
    return select_inputs(setup.root, 'cps', setup.cps)


@pytest.fixture(scope='module')
def product(tmp_path_factory):
    directory = tmp_path_factory.mktemp('asec')
    states = state_frame()
    selected = selected_fixture(directory, states)
    paths = migration.write_migration(selected, directory / 'scratch')
    return selected, {name: pl.read_parquet(path) for name, path in paths.items()}


def cell(tables, name, origin, dest, *, year=2025, base=ALL, policy='strict',
         measure='forward_share', **extra):
    return tables[name].filter(sample_set=f'asec-{year}', universe=f'{base}:{policy}',
                               unit_a=node(origin), unit_b=node(dest), measure=measure, **extra)


def diagnostic(tables, base=ALL, policy='strict', year=2025, kind='first_exclusion'):
    rows = tables['diagnostics'].filter(base_universe=base, policy=policy, component=str(year),
                                        partition_kind=kind)
    return {r['reason']: r for r in rows.iter_rows(named=True)}


def test_origin_and_job_denominators(product):
    _, tables = product
    for policy in POLICIES:
        pair = dict(policy=policy)
        total = cell(tables, 'targets', 1, 9, measure='annual_total', **pair).row(0, named=True)
        assert (total['value'], total['n_unweighted'], total['n_weighted']) == (6, 1, 6)
        share = cell(tables, 'targets', 1, 9, **pair).row(0, named=True)
        assert share['value'] == 0.6
        assert share['se'] == pytest.approx(sqrt(4 / 160 * (0.2 - 0.6)**2))
        reps = cell(tables, 'replicates', 1, 9, **pair)
        assert reps['replicate'].to_list() == list(range(1, 161))
        assert reps['estimate'].to_list() == [0.2] + [0.6] * 159
        job = cell(tables, 'support', 1, 9, base=JOB, **pair, component='pool').row(0, named=True)
        assert Decimal(job['denominator_weight_sum_exact']) == 6
        assert cell(tables, 'targets', 1, 9, base=JOB, **pair)['value'].item() == 1
        assert cell(tables, 'targets', 9, 1, year=2026, measure='annual_total',
                    **pair)['value'].item() == 3
        assert cell(tables, 'targets', 9, 1, **pair).is_empty()
        assert cell(tables, 'targets', 1, 9, year=2026, measure='annual_total',
                    **pair)['value'].item() == 9


def test_signed_and_zero_replicate_denominators(product):
    _, tables = product
    for base in (ALL, JOB):
        for policy in POLICIES:
            pair = dict(base=base, policy=policy)
            support = cell(tables, 'support', 11, 2, **pair)
            assert set(support['component']) == {'2025', 'pool'}
            for row in support.iter_rows(named=True):
                assert (Decimal(row['cell_weight_sum_exact']),
                        Decimal(row['denominator_weight_sum_exact'])) == (Decimal('3.25'), 5)
                assert (row['n_unweighted'], row['denominator_n_unweighted']) == (1, 2)
                assert row['pool_divisor'] == 1
            r = cell(tables, 'replicates', 11, 2, **pair, replicate=160).row(0, named=True)
            assert (Decimal(r['numerator_sum_exact']), Decimal(r['denominator_sum_exact']),
                    r['estimate'], r['status']) == (1, -2, -0.5, 'defined')
            assert cell(tables, 'targets', 11, 2, **pair)['se'].item() == pytest.approx(
                sqrt(4 / 160 * (-0.5 - 0.65)**2))
            target = cell(tables, 'targets', 6, 11, **pair).row(0, named=True)
            assert (target['value'], target['se'], target['se_method']) == (0.4, None, 'none')
            r = cell(tables, 'replicates', 6, 11, **pair, replicate=159).row(0, named=True)
            assert (Decimal(r['denominator_sum_exact']), r['estimate'], r['reason'],
                    r['status']) == (0, None, 'zero_denominator', 'undefined')
            s = cell(tables, 'support', 6, 11, **pair, component='pool').row(0, named=True)
            assert s['undefined_replicates'] == [159] and s['se_reason'] == '159:zero_denominator'
            rt = cell(tables, 'replicates', 6, 11, measure='annual_total', **pair, replicate=159)
            assert rt['estimate'].item() == -1
            tot = cell(tables, 'targets', 6, 11, measure='annual_total', **pair).row(0, named=True)
            assert tot['se'] == pytest.approx(sqrt(4 / 160 * 9))
            assert tot['se_method'] == 'replicate'


def test_quality_policy_membership_and_weighted_reasons(product):
    _, tables = product
    for policy, all_mass, job_mass in [('strict', 285, 190), ('sensitivity', 438, 379)]:
        for base, mass in [(ALL, all_mass), (JOB, job_mass)]:
            assert cell(tables, 'targets', 4, 11, policy=policy, base=base,
                        measure='annual_total')['value'].item() == mass
    for policy, weights in [('strict', [60, 60, 30, 40]), ('sensitivity', [229, 80, 30, 40])]:
        reasons = diagnostic(tables, base=JOB, policy=policy, kind='primary_reason')
        # Origin 01 contributes 6 to code 04, DC contributes fractional masses to 05 and 06.
        for code, value in zip(['04', '05', '06', '08'], weights, strict=True):
            assert Decimal(reasons[code]['weight_sum_exact']) == value + {
                '04': 11, '05': Decimal('3.25'), '06': Decimal('1.75'), '08': 0}[code]
            assert reasons[code]['weighted_mass'] == float(reasons[code]['weight_sum_exact'])
            assert any('WHYMOVE' in ref for ref in reasons[code]['reference_locators'])
    reasons = diagnostic(tables, policy='sensitivity', year=2026, base=JOB, kind='primary_reason')
    assert {k: Decimal(v['weight_sum_exact']) for k, v in reasons.items()} == {
        '04': 3, '05': 0, '06': 0, '08': 9}


def test_quality_evidence_and_substantive_exclusions(product):
    _, tables = product
    reasons = diagnostic(tables)
    for reason, expected in [('age_ineligible', 251), ('nonpositive_weight', 0),
                             ('origin:abroad', 43), ('origin:same_house', 47),
                             ('origin:not_applicable', 53), ('origin:unavailable', 59),
                             ('origin:out_of_frame', 61), ('destination:nonstate', 67),
                             ('destination:unavailable', 144), ('same_state', 97)]:
        assert Decimal(reasons[reason]['weight_sum_exact']) == expected
        assert reasons[reason]['n_unweighted'] >= 1 and reasons[reason]['reference_locators']
    for code in ('undocumented', 'unavailable', '0', '1', '2', '3', '4', '6', '9'):
        excluded = reasons['movement:' + code]
        assert (excluded['n_unweighted'], excluded['weighted_mass']) == (1, 5)
        assert any('MIGRATE1' in ref for ref in excluded['reference_locators'])
    for code, weight in [(1, 31), (2, 30), (3, 40), (4, 50), (5, 60)]:
        row = diagnostic(tables, policy='sensitivity', kind='retained_evidence')[
            f'QMIGRAT1G:{code}:' + ('allocated' if code == 1 else 'substate_only')]
        assert row['weighted_mass'] == weight
        assert any('QMIGRAT1G' in ref for ref in row['reference_locators'])
    flags = diagnostic(tables, policy='sensitivity', kind='retained_evidence')
    for code, mass in [('QMIGRAT1:2:allocated', 11), ('QMIGST1B:4:allocated', 11),
                       ('QWHYMOVE:3:allocated', 11), ('QMIGST1B:unavailable', 13),
                       ('QMIGRAT1G:unavailable', 41), ('QWHYMOVE:unavailable', 29)]:
        assert flags[code]['weighted_mass'] == mass
    assert 'QMIGST1B:2:allocated' not in flags and 'QMIGRAT1:3:allocated' not in flags
    assert flags['QMIGRAT1G:0:nonallocation']['n_unweighted'] > 0
    strict_n = reasons['selected']['n_unweighted']
    assert flags['QSTATEFIP:unavailable']['n_unweighted'] == strict_n + 6
    assert any('QSTATEFIP' in ref and 'absent' in ref
               for ref in flags['QSTATEFIP:unavailable']['reference_locators'])
    job = diagnostic(tables, base=JOB)
    assert job['missing_reason']['weighted_mass'] == 36
    assert job['non_job_reason']['weighted_mass'] == 27
    assert diagnostic(tables, kind='primary_reason')['missing_reason']['weighted_mass'] == 36
    for policy, weight in [('strict', 6), ('sensitivity', 37)]:
        minor = diagnostic(tables, policy=policy, kind='age_interpretation')[
            'minor_household_reason']
        assert minor['weighted_mass'] == weight
        refs = minor['reference_locators']
        assert all(any(field in r for r in refs) for field in ['AGE', 'WHYMOVE'])
        assert any('asec-interstate-migration' in r for r in refs)


def test_fragments_and_state_registry(product):
    _, tables = product
    assert set(tables) == {'targets', 'support', 'replicates', 'diagnostics', 'units'}
    for name, table in tables.items():
        assert table.schema == worker_profile_estimation.SCHEMAS[name]
        keys = worker_profile_estimation.KEYS[name]
        assert table.equals(table.sort(keys)) and table.select(keys).n_unique() == table.height
    units = tables['units']
    assert set(units['unit']) == {node(int(s)) for s in geography_parsers.SCOPE}
    dc = units.filter(unit=node(11)).row(0, named=True)
    assert (dc['unit_type'], dc['label'], dc['code_native_vintage']) == (
        'state', 'District of Columbia', 2025)
    assert any('geography_nodes' in r for r in dc['code_reference_locators'])
    target = tables['targets']
    assert set(target['family']) == {'migration_flow'} and set(target['source']) == {'cps'}
    assert set(target['unit_a_type']) == set(target['unit_b_type']) == {'state'}
    assert target['flags'].to_list() == [['size_gate_pending']] * target.height
    assert set(target['vintage']) == {'geography-2025'}
    assert all(a != b and {a, b} <= set(units['unit'])
               for a, b in target.select('unit_a', 'unit_b').iter_rows())
    assert set(tables['support']['frame']) == {'native'}
    assert set(tables['replicates']['pool_divisor']) == {1}
    for year in (2025, 2026):
        periods = diagnostic(tables, year=year, kind='reference_period')
        entry = periods[f'march_1_{year-1}_to_{year}_interview']
        assert entry['weighted_mass'] == diagnostic(tables, year=year)['selected']['weighted_mass']
        refs = entry['reference_locators']
        assert all(any(f in r for r in refs) for f in ['STATEFIP', 'MIGSTA1'])


@pytest.mark.parametrize('field', ['MIGSTA1', 'STATEFIP'])
def test_each_endpoint_domain_matches_selected_titles(product, field):
    selected, _ = product
    rules = feature_rules(PROFILE, selected.deliveries[PROFILE].ddi)
    rules['fields'][field]['categories']['11'] = 'Delaware'
    with pytest.raises(ValueError, match=field):
        migration.state_registry(selected, rules)


@pytest.mark.parametrize('change', ['missing_dc', 'duplicate', 'territory', 'county', 'metro',
                                     'foreign', 'system', 'vintage', 'title'])
def test_invalid_declared_state_frame(tmp_path, change):
    states = state_frame()
    idx = states['code'].to_list().index('11')
    rows = states.to_dicts()
    dc = rows[idx]
    if change == 'missing_dc':
        rows.pop(idx)
    elif change == 'duplicate':
        rows.append(dc)
    elif change == 'territory':
        rows.append({**dc, 'code': '72', 'node_id': node(72)})
    else:
        field, value = {'county': ('node_id', 'geography:2025:county:11001'),
                        'metro': ('node_id', 'geography:2023:cbsa:47900'),
                        'foreign': ('node_id', node(91)), 'system': ('system', 'soc'),
                        'vintage': ('vintage', 2023), 'title': ('title', 'Delaware')}[change]
        dc[field] = value
    selected = selected_fixture(tmp_path, pl.DataFrame(rows, schema=NODE_SCHEMA))
    with pytest.raises(ValueError, match='state'):
        migration.write_migration(selected, tmp_path / 'scratch')


@pytest.mark.parametrize('endpoint', ['geography:2025:county:11001', 'geography:2023:cbsa:47900',
                                      'geography:2025:state:72', 'geography:2025:state:91'])
def test_reject_invalid_published_endpoint(product, endpoint):
    selected, tables = product
    rules = feature_rules(PROFILE, selected.deliveries[PROFILE].ddi)
    states = migration.state_registry(selected, rules)
    row = tables['targets'].head(1)
    for side in ('a', 'b'):
        corrupt = row.with_columns(pl.lit(endpoint).alias('unit_' + side))
        with pytest.raises(ValueError, match='endpoint'):
            migration.validate_migration_endpoints(corrupt.lazy(), states)
        incorrect_type = row.with_columns(pl.lit('county').alias('unit_' + side + '_type'))
        with pytest.raises(ValueError, match='endpoint'):
            migration.validate_migration_endpoints(incorrect_type.lazy(), states)
    with pytest.raises(ValueError, match='endpoint'):
        migration.validate_migration_endpoints(row.with_columns(unit_b=pl.col('unit_a')).lazy(),
                                              states)

def test_absent_quality_field_and_empty_strict_flow(tmp_path):
    def absent(rows):
        delivery_rows(rows)
        for row in rows:
            del row['QMIGRAT1']

    selected = selected_fixture(tmp_path, state_frame(), rows=absent,
                                metadata=lambda fields: fields.pop('QMIGRAT1'))
    paths = migration.write_migration(selected, tmp_path / 'scratch')
    tables = {k: pl.read_parquet(path) for k, path in paths.items()}
    assert tables['targets'].filter(pl.col('universe').str.ends_with(':strict')).is_empty()
    assert cell(tables, 'targets', 1, 9, policy='sensitivity')['value'].item() == 0.6
    for year in (2025, 2026):
        reason = diagnostic(tables, year=year)['QMIGRAT1:unavailable']
        retained = diagnostic(tables, year=year, policy='sensitivity')['selected']
        assert (reason['n_unweighted'], reason['weight_sum_exact']) == (
            retained['n_unweighted'], retained['weight_sum_exact'])
        assert any('QMIGRAT1' in r and 'absent' in r for r in reason['reference_locators'])
        assert diagnostic(tables, kind='reference_period', year=year)[
            f'march_1_{year-1}_to_{year}_interview']['weighted_mass'] == 0


def test_complete_cells_and_diagnostic_closure(product):
    _, tables = product
    for year, policy, population in ((y, p, u) for y in (2025, 2026) for p in POLICIES
                                     for u in (ALL, JOB)):
        base = dict(base_universe=population, policy=policy, component=str(year))
        universe = f'{population}:{policy}'
        targets = tables['targets'].filter(sample_set=f'asec-{year}', universe=universe,
                                           measure='annual_total')
        expected = {(1, 9): 6, (11, 2): 3.25, (11, 6): 1.75, (6, 11): 2, (6, 2): 3}
        if population == ALL:
            expected[1, 51] = 4
        expected[4, 11] = {(ALL, 'strict'): 285, (ALL, 'sensitivity'): 438,
                           (JOB, 'strict'): 190, (JOB, 'sensitivity'): 379}[population, policy]
        if year == 2026:
            expected = {(1, 9): 9, (9, 1): 3}
        assert {(a, b): v for a, b, v in targets.select('unit_a', 'unit_b', 'value').rows()} == {
            (node(a), node(b)): v for (a, b), v in expected.items()}
        partitions = tables['diagnostics'].filter(**base, partition_kind='first_exclusion')
        assert partitions['n_unweighted'].sum() == (44 if year == 2025 else 2)
        accepted = partitions.filter(reason='selected')
        assert accepted['weighted_mass'].item() == sum(expected.values())
        assert accepted['n_unweighted'].item() == targets['n_unweighted'].sum()


def test_no_eligible_movers(tmp_path):
    def nonmovers(rows):
        for row in rows:
            row['MIGRATE1'] = 1

    selected = selected_fixture(tmp_path, state_frame(), rows=nonmovers)
    paths = migration.write_migration(selected, tmp_path / 'scratch')
    tables = {k: pl.read_parquet(path) for k, path in paths.items()}
    assert all(tables[k].is_empty() for k in ['targets', 'replicates', 'support'])
    for y in (2025, 2026):
        for p in POLICIES:
            for u in (ALL, JOB):
                partition = diagnostic(tables, year=y, policy=p, base=u)
                assert partition['movement:1']['n_unweighted'] == (2 if y == 2025 else 1)
                assert partition['selected']['n_unweighted'] == 0
                assert not diagnostic(tables, year=y, policy=p, base=u, kind='applicable_evidence')


def test_mixed_employment_full_flow(product):
    selected, tables = product
    rows = pl.read_parquet(selected.deliveries[PROFILE].parquet).filter(YEAR=2025, MIGSTA1=1)
    assert rows.select('AGE', 'EMPSTAT', 'OCC').sort('AGE').rows() == [
        (1, 32, '0000'), (35, 10, '0010')]
    for policy in POLICIES:
        totals = tables['targets'].filter(sample_set='asec-2025', universe=f'{ALL}:{policy}',
                                          unit_a=node(1), measure='annual_total')
        assert (totals['n_unweighted'].sum(), totals['value'].sum()) == (2, 10)
        assert dict(totals.select('unit_b', 'value').rows()) == {node(9): 6, node(51): 4}
        pool = cell(tables, 'support', 1, 51, policy=policy, component='pool')
        support = pool.row(0, named=True)
        assert (support['denominator_n_unweighted'],
                Decimal(support['denominator_weight_sum_exact'])) == (2, 10)


def test_policy_specific_origin_denominators(product):
    _, tables = product
    for base, strict, sensitivity in [(ALL, 285, 438), (JOB, 190, 379)]:
        for policy, expected in [('strict', strict), ('sensitivity', sensitivity)]:
            pair = dict(base=base, policy=policy)
            actual = cell(tables, 'targets', 4, 11, **pair)['value'].item()
            support = cell(tables, 'support', 4, 11, **pair, component='pool').row(0, named=True)
            assert (Decimal(support['cell_weight_sum_exact']),
                    Decimal(support['denominator_weight_sum_exact']), actual) == (
                        expected, expected, 1.0)


def test_signed_ratio_above_one(product):
    _, tables = product
    for base in (ALL, JOB):
        for policy in POLICIES:
            pair = dict(base=base, policy=policy)
            r = cell(tables, 'replicates', 11, 6, **pair, replicate=160).row(0, named=True)
            assert (Decimal(r['numerator_sum_exact']), Decimal(r['denominator_sum_exact']),
                    r['estimate'], r['status']) == (-3, -2, 1.5, 'defined')
            target = cell(tables, 'targets', 11, 6, **pair).row(0, named=True)
            assert (target['value'], target['se_method']) == (0.35, 'replicate')
            assert target['se'] == pytest.approx(sqrt(4 / 160 * (1.5 - 0.35)**2))


def test_defined_zero_numerator(tmp_path):
    def with_zero_replicate(rows):
        # The two 2025 records leave the same origin for different destinations.
        for row, destination, weight in zip(rows, [6, 11, 6], [3, 2, 1], strict=True):
            row.update(STATEFIP=destination, ASECWT=weight)
            row.update({f'REPWTP{i}': weight for i in range(1, 161)})
        rows[0]['REPWTP158'] = 0

    selected = selected_fixture(tmp_path, state_frame(), rows=with_zero_replicate)
    paths = migration.write_migration(selected, tmp_path / 'scratch')
    tables = {k: pl.read_parquet(path) for k, path in paths.items()}
    for base in (ALL, JOB):
        for policy in POLICIES:
            pair = dict(base=base, policy=policy)
            r = cell(tables, 'replicates', 23, 6, **pair, replicate=158).row(0, named=True)
            assert (Decimal(r['numerator_sum_exact']), Decimal(r['denominator_sum_exact']),
                    r['estimate'], r['status'], r['reason']) == (0, 2, 0.0, 'defined', None)
            target = cell(tables, 'targets', 23, 6, **pair).row(0, named=True)
            assert (target['value'], target['se_method']) == (0.6, 'replicate')
            assert target['se'] == pytest.approx(sqrt(4 / 160 * (0 - 0.6)**2))
