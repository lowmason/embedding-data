'''Selected synthetic r5 totals and Stage 11 categories on the pinned Stage 4 forest.'''

import json
import math
import shutil
import statistics
from dataclasses import asdict, replace
from decimal import Decimal as D

import polars as pl
import pytest
from acs_target_fixtures import estimation_rows, weights
from cps_flow_fixtures import tree_frames
from test_cps_flow_units import build as build_cps_registry
from worker_profile_fixtures import ProfileFixture, seed_profiles

from embedding_data import acs_target_contract as r5
from embedding_data import cps_staffing_comparison as comparison
from embedding_data import target_io
from embedding_data.acs_target_estimation import aggregate_native, estimate
from embedding_data.acs_target_units import observed_unit
from embedding_data.cps_worker_profiles import PAIR_SCHEMA
from embedding_data.worker_profile_inputs import InputError, select_inputs

SECTOR = 'naics:2022:sector:31-33'
MAJORS = ['soc:2018:major:' + code for code in ('13-0000', '25-0000', '51-0000')]
POLICIES = ('sensitivity', 'strict')
PAIRS = ['unit_a_type', 'unit_a', 'unit_b_type', 'unit_b']


def _acs_units():
    paths = dict(tree_frames()[2].iter_rows())
    rows = []
    for key, system, members in [
            ('ind', 'naics', ['311811', '333242']), ('amb', 'naics', ['211120', '333415']),
            ('mining', 'naics', ['211120']), ('a', 'soc', ['13-2051']),
            ('a2', 'soc', ['13-2052', '13-2054']),
            ('b', 'soc', ['25-1011']), ('x', 'soc', ['25-1011', '51-4041']),
            ('special', 'soc', [])]:
        ty, unit = observed_unit(system, key)
        version, leaf = (2022, 'national_industry') if system == 'naics' else (2018, 'detailed')
        claims = [paths[f'{system}:{version}:{leaf}:{c}'] for c in members]
        rows.append(dict(unit_type=ty, unit=unit, kind='observed_code', code_code_lookup_id=key,
            code_system=system, code_source_scheme=f'{system}{version}',
            code_native_vintage=version,
            code_canonical_vintage=version, code_canonical_finest_candidates=members,
            code_native_finest_candidates=members, code_canonical_candidate_paths=claims,
            code_mapping_status='mapped' if members else 'documented_special',
            code_source_token=key if members else '559830',
            code_paired_census_code=key if members else '9830',
            code_special_reason=None if members else 'military, unclassifiable',
            code_reference_ids=['acs-list'], code_reference_locators=['acs-list#' + key],
            reference_ids=['acs-list'], reference_locators=['acs-list#' + key]))
    return pl.DataFrame(rows, schema=r5.UNIT_SCHEMA)


def _acs_products(fixture, extra=None):
    rows = {'targets_observed': [], 'target_support': [], 'replicate_estimates': []}
    products, eligible = [], []
    for policy in POLICIES:
        records = [('ind', 'a', '4', {37: '2', 80: '-4'}), ('ind', 'a2', '2', {37: '0'}),
                   ('ind', 'b', '2', {37: '6', 80: '1'})]
        if policy == 'sensitivity':
            records += [('ind', 'x', '0.2', {}), ('amb', 'b', '0.1', {}),
                        ('ind', 'special', '0.7', {}), ('amb', 'x', '0.6', {})]
        if extra:
            records = extra(records)
        members = estimation_rows([dict(year=2023, a=i, b=o, **weights(w, rep))
                                   for i, o, w, rep in records])
        product = next(p for p in r5.PRODUCTS if p.view == 'observed'
                       and p.family == 'staffing_pattern'
                       and p.base_universe == 'civilian_employed'
                       and p.evidence_policy == policy)
        tables = estimate(aggregate_native(replace(members, product=product)))
        for dest, src in zip(rows, ('targets', 'support', 'replicates'), strict=True):
            rows[dest].append(tables[src].collect())
        products.append(dict(product=asdict(product), target_rows=2 * len(records),
                             supported_statistics=2 * len(records)))
        eligible.append(dict(product_id=product.product_id, component_year=2023,
            partition_kind='first_exclusion', reason='eligible', n_unweighted=len(records),
            weighted_mass=float(sum(D(r[2]) for r in records) / 2)))
    dest = fixture.dirs['acs_staffing']
    for name, frames in rows.items():
        keys = r5.STAT_KEY_COLUMNS[1:] if name == 'targets_observed' else r5.STAT_KEY_COLUMNS
        suffix = {'targets_observed': [], 'target_support': ['record_kind', 'component_year'],
                  'replicate_estimates': ['replicate']}[name]
        pl.concat(frames).sort([*keys, *suffix]).write_parquet(dest / (name + '.parquet'))
        fixture.repin('acs_staffing', name + '.parquet')
    report = dict(schema_version='acs-targets-v1', run_id=dest.name, products=products,
                  diagnostic_partitions=eligible)
    target_io.write_json(dest / 'report.json', report)
    fixture.repin('acs_staffing', 'report.json')
    _acs_units().write_parquet(dest / 'target_units.parquet')
    fixture.repin('acs_staffing', 'target_units.parquet')


def _pair_file(path):
    rows = []
    for policy in POLICIES:
        cells = [('1370', '0010', '8', {37: '16', 80: '0'}),
                 ('1370', '0020', '12', {37: '24', 80: '0'}),
                 ('1380', '7000', '20', {37: '10', 80: '0'})]
        if policy == 'sensitivity':
            cells += [('1370', '9840', '0.2', {}), ('9890', '7000', '0.1', {})]
        for ind, occ, mass, overrides in sorted(cells):
            for r in range(201):
                rows.append((policy, 'cps_industry_category',
                    'feature:cps_industry_category:' + ind,
                    'cps_occupation_category', 'feature:cps_occupation_category:' + occ,
                    r, 2, overrides.get(r, mass), 20))
    pl.DataFrame(rows, schema=PAIR_SCHEMA, orient='row').write_parquet(path)


@pytest.fixture(scope='module')
def base(tmp_path_factory):
    path = tmp_path_factory.mktemp('staffing')
    fixture = seed_profiles(path)
    _acs_products(fixture)
    build_cps_registry(tree_frames()).write_parquet(
        fixture.dirs['cps_units'] / 'cps_category_units.parquet')
    fixture.repin('cps_units', 'cps_category_units.parquet')
    _pair_file(path / 'native_pair_masses.parquet')
    return fixture


def _run(fixture, scratch):
    selected = select_inputs(fixture.root, 'cps', fixture.cps)
    monthly = {'native_pair_masses': fixture.root.parent / 'native_pair_masses.parquet'}
    return comparison.write_staffing_comparison(selected, monthly, scratch)


@pytest.fixture(scope='module')
def result(base):
    paths = _run(base, base.root.parent / 'out')
    return {k: pl.read_parquet(p) if p.suffix == '.parquet' else json.loads(p.read_text())
            for k, p in paths.items()}


@pytest.fixture
def editable(base, tmp_path):
    root = tmp_path / 'data'
    shutil.copytree(base.root, root)
    shutil.copyfile(base.root.parent / 'native_pair_masses.parquet',
                    tmp_path / 'native_pair_masses.parquet')
    return ProfileFixture(root, {k: root / v.relative_to(base.root) for k, v in base.dirs.items()},
                          {}, {k: dict(v) for k, v in base.cps.items()})


def test_one_sided_destinations_keep_their_mass(result):
    rows = result['staffing_comparison']
    for policy in POLICIES:
        a, b, c = rows.filter(policy=policy).sort('unit_b').to_dicts()
        assert [r['unit_b'] for r in (a, b, c)] == MAJORS
        assert (a['unit_a_type'], a['unit_a'], a['unit_b_type']) == ('naics_sector', SECTOR,
                                                                      'soc_major')
        assert (a['acs_share'], a['cps_share'], a['delta_pp']) == (0.75, 0.50, -25.0)
        assert (a['acs_denominator'], a['cps_denominator']) == (4, 2)
        assert (a['acs_total'], a['cps_total'], a['acs_n_unweighted'], a['cps_n_unweighted']) == (
            3, 1, 2, 4)
        for present, absent, row in [('acs', 'cps', b), ('cps', 'acs', c)]:
            assert row[present + '_present'] and not row[absent + '_present']
            assert row[present + '_total'] == 1 and row['delta_pp'] is None
            assert all(row[absent + '_' + name] is None for name in
                       ('share', 'total', 'denominator', 'n_unweighted', 'total_se', 'share_se'))
        evidence = result['replicates'].filter(unit_a=SECTOR, unit_b=MAJORS[0],
            universe='civilian_employed:' + policy, measure='forward_share')
        acs = evidence.filter(source='acs', replicate=37).row(0, named=True)
        cps = evidence.filter(source='cps', replicate=37).row(0, named=True)
        assert acs['estimate'] == .25
        cps_mass = D(cps['numerator_sum_exact']), D(cps['denominator_sum_exact'])
        assert (*cps_mass, cps['estimate']) == (40, 50, .8)
        assert a['acs_share_se'] == pytest.approx(math.sqrt((.5**2 + 1.25**2) / 20))
        assert a['cps_share_se'] is None
        assert a['cps_total_se'] == pytest.approx(statistics.stdev([1] * 198 + [2, 0]))
        assert a['acs_total_se'] == pytest.approx(math.sqrt((2**2 + 4**2) / 20))


def test_losses_conserve_mass_and_positions(result):
    diagnostics = result['diagnostics']
    for source, pre, n, retained, retained_n, ind_loss, reasons in [
        ('acs', '9.6', 7, '8', 3, '0.7', {'occupation_cross_group': '0.2',
                                          'occupation_documented_special': '0.7'}),
        ('cps', '40.3', 10, '40', 6, '0.1', {'occupation_special_military': '0.2'})]:
        frame = diagnostics.filter(source=source, policy='sensitivity')
        overall = {r['reason']: r for r in frame.filter(unit_a='all').to_dicts()
                   if r['partition_kind'] == 'rollup_summary'}
        for name, mass, count in [('pre_rollup', pre, n), ('retained', retained, retained_n),
                                  ('excluded', D(pre) - D(retained), n - retained_n)]:
            assert (D(overall[name]['weight_sum_exact']), overall[name]['n_unweighted']) == (
                D(mass), count)
        missing = frame.filter(unit_a='unassignable_industry', reason='excluded')
        assert D(missing['weight_sum_exact'].item()) == D(ind_loss)
        if source == 'acs':
            losses = frame.filter(partition_kind='rollup_loss')
            # The 0.6 cross-sector, cross-major pair and 0.1 industry-only loss each
            # contribute one position to industry loss. Only the separate 0.2 pair
            # contributes to the cross-major occupation loss.
            sector_loss = losses.filter(unit_a='unassignable_industry').row(0, named=True)
            assert losses.filter(unit_a='unassignable_industry').height == 1
            assert (sector_loss['reason'], sector_loss['n_unweighted'],
                    D(sector_loss['weight_sum_exact'])) == ('industry_cross_group', 2, D('0.7'))
            disjoint = {r['reason']: (r['n_unweighted'], D(r['weight_sum_exact']))
                        for r in losses.filter(unit_a='all').to_dicts()}
            assert disjoint == {'industry_cross_group': (2, D('0.7')),
                                'occupation_cross_group': (1, D('0.2')),
                                'occupation_documented_special': (1, D('0.7'))}
            assert sum(x[0] for x in disjoint.values()) == n - retained_n
            assert sum(x[1] for x in disjoint.values()) == D(pre) - D(retained)
        for reason, mass in reasons.items():
            row = frame.filter(unit_a=SECTOR, reason=reason).row(0, named=True)
            assert D(row['weight_sum_exact']) == D(mass)
            assert row['reference_locators'] and row['partition_kind'] == 'rollup_loss'
        strict = diagnostics.filter(source=source, policy='strict', unit_a='all',
                                    reason='excluded')
        assert strict['n_unweighted'].item() == 0
        one = [r for r in result['staffing_design']['one_sided'] if r['source'] == source]
        assert {(r['policy'], r['cells'], r['total']) for r in one} == {
            ('sensitivity', 1, 1.0), ('strict', 1, 1.0)}


def test_registered_paths_evidence_and_comparability(result):
    table = result['staffing_mapping']
    for source, unit, leaves in [('acs', 'feature:acs_occupation_category:a2',
                                  ['13-2052', '13-2054']),
                                 ('cps', 'feature:cps_occupation_category:0020',
                                  ['13-2051', '13-2052', '13-2054'])]:
        row = table.filter(source=source, unit=unit).row(0, named=True)
        assert row['candidates'] == leaves and row['frame_unit'] == MAJORS[0]
        assert [p[-1].split(':')[-1] for p in row['candidate_paths']] == leaves
        assert all(p[0] == MAJORS[0] for p in row['candidate_paths'])
        assert row['reference_ids'] and row['reference_locators']
        assert row['disposition'] == 'assigned' and row['frame_unit_type'] == 'soc_major'
    assert set(result['units']['unit']) >= {SECTOR, *MAJORS}
    assert set(result['staffing_design']['comparability']) == {
        'period', 'age', 'coverage', 'native_codes', 'evidence_rules'}
    assert all(result['staffing_design']['comparability'].values())


def test_shared_statistics_complete_with_signed_and_undefined_ratios(result):
    reps, support = result['replicates'], result['support']
    assert set(reps['frame']) == set(support['frame']) == {'sector_major'}
    for source, years, divisor in [('acs', 80, 2), ('cps', 200, 20)]:
        total = 'annual_average_total' if source == 'acs' else 'monthly_average_total'
        for policy in POLICIES:
            common = dict(source=source, universe='civilian_employed:' + policy, unit_b=MAJORS[0])
            for measure in (total, 'forward_share'):
                series = reps.filter(**common, measure=measure).sort('replicate')
                assert series['replicate'].to_list() == list(range(1, years + 1))
                assert series['pool_divisor'].unique().item() == divisor
                row = support.filter(**common, measure=measure).row(0, named=True)
                assert (row['component'], row['record_kind'], row['point_status']) == (
                    'pool', 'pool', 'defined')
                assert (row['denominator_n_unweighted'], row['n_unweighted']) == (
                    (3, 2) if source == 'acs' else (6, 4))
                undefined = source == 'cps' and measure == 'forward_share'
                assert row['undefined_replicates'] == ([80] if undefined else [])
                assert row['se_status'] == ('undefined' if undefined else 'defined')
                if measure == 'forward_share':
                    rep = series.filter(replicate=80).row(0, named=True)
                    assert rep['estimate'] == (None if undefined else 2.0)
                    assert rep['reason'] == ('zero_denominator' if undefined else None)


@pytest.mark.parametrize('member,change', [
    ('native_pair_masses', 'duplicate'), ('native_pair_masses', 'missing'),
    ('native_pair_masses', 'count'), ('native_pair_masses', 'policy'),
    ('native_pair_masses', 'pool_divisor'), ('native_pair_masses', 'negative'),
    ('target_support', 'duplicate'), ('replicate_estimates', 'missing'),
    ('replicate_estimates', 'duplicate'), ('targets_observed', 'value'),
    ('targets_observed', 'n_unweighted'), ('targets_observed', 'type'),
    ('report', 'product'), ('report', 'target_rows'), ('report', 'positions'),
    ('report', 'eligible_mass'), ('target_units', 'path'), ('target_units', 'empty'),
    ('target_units', 'fake_special'), ('cps_category_units', 'leaf'),
    ('cps_category_units', 'empty')])
def test_refuses_inconsistent_evidence(editable, tmp_path, member, change):
    bundle = 'cps_units' if member == 'cps_category_units' else 'acs_staffing'
    if member == 'report':
        file = editable.dirs[bundle] / 'report.json'
        report = json.loads(file.read_text())
        if change == 'product':
            report['products'].append(report['products'][0])
        elif change == 'target_rows':
            report['products'][0]['target_rows'] -= 1
        else:
            field = 'weighted_mass' if change == 'eligible_mass' else 'n_unweighted'
            report['diagnostic_partitions'][0][field] += 1
        target_io.write_json(file, report)
    else:
        folder = tmp_path if member == 'native_pair_masses' else editable.dirs[bundle]
        file = folder / (member + '.parquet')
        table = pl.read_parquet(file)
        select = pl.lit(True)
        if member in ('target_support', 'replicate_estimates', 'targets_observed'):
            select = (pl.col('universe') == 'civilian_employed:strict') & (
                pl.col('measure') == 'annual_average_total')
        if member == 'target_support':
            select &= (pl.col('component_year') == 0) & (pl.col('record_kind') == 'cell')
        if member == 'target_units':
            key = 'special' if change == 'fake_special' else 'a2'
            select = pl.col('unit') == 'feature:acs_occupation_category:' + key
        if member == 'cps_category_units':
            select = pl.col('unit') == 'feature:cps_occupation_category:0020'
        rows = table.to_dicts()
        index = table.with_row_index().filter(select)['index'][0]
        row = rows[index]
        if change == 'duplicate':
            rows.insert(index, row)
        elif change == 'missing':
            rows.pop(index + 2)
        elif change in ('value', 'n_unweighted', 'pool_divisor'):
            row[change] += 1
        elif change == 'count':
            rows[index + 2]['n_unweighted'] += 1
        elif change == 'policy':
            row['policy'] = 'other'
        elif change == 'negative':
            rows[index + 2]['weight_sum_exact'] = '-1'
        elif change == 'type':
            row['unit_a_type'] = 'naics_sector'
        elif change == 'path':
            row['code_canonical_candidate_paths'][0].pop(0)
        elif change == 'empty':
            for key in (('candidates', 'candidate_node_ids') if member == 'cps_category_units'
                        else ('code_canonical_finest_candidates',
                              'code_canonical_candidate_paths')):
                row[key] = []
        elif change == 'fake_special':
            row['code_source_token'] = '123'
        elif change == 'leaf':
            row['candidate_node_ids'][0] = MAJORS[0]
        pl.DataFrame(rows, schema=table.schema).write_parquet(file)
    if member != 'native_pair_masses':
        editable.repin(bundle, file.name)
    with pytest.raises(ValueError):
        _run(editable, tmp_path / 'refused')


def test_selected_bytes_reverified_before_using_aggregates(editable, tmp_path):
    selected = select_inputs(editable.root, 'cps', editable.cps)
    report = selected.members['acs_staffing_report']
    report.write_text(report.read_text() + '\n')
    with pytest.raises(InputError):
        comparison.write_staffing_comparison(selected,
            {'native_pair_masses': tmp_path / 'native_pair_masses.parquet'}, tmp_path / 'stale')


def test_zero_acs_denominator_and_complete_cps_share_series(editable, tmp_path):
    def all_zero(records):
        return [('ind', 'b', '0', {37: '8'})]

    _acs_products(editable, all_zero)
    # With zero point mass Stage 9 retains support but emits no defined targets.
    file = editable.dirs['acs_staffing'] / 'report.json'
    report = json.loads(file.read_text())
    for entry in report['products']:
        entry['target_rows'] = 0
    target_io.write_json(file, report)
    editable.repin('acs_staffing', file.name)
    file = tmp_path / 'native_pair_masses.parquet'
    cps = pl.read_parquet(file).with_columns(weight_sum_exact=pl.when(pl.col('replicate') == 80)
        .then(pl.lit('20')).otherwise(pl.col('weight_sum_exact')))
    cps.write_parquet(file)
    paths = _run(editable, tmp_path / 'zero')
    stats = pl.read_parquet(paths['support']).filter(source='acs', measure='forward_share')
    for row in stats.to_dicts():
        assert (row['point_status'], row['point_reason']) == (
            'undefined', 'nonpositive_denominator')
        assert row['se_reason'] == 'undefined_point' and row['cell_mass'] == 0
        assert row['n_unweighted'] == 1
        assert row['undefined_replicates'] == [r for r in range(1, 81) if r != 37]
    acs = pl.read_parquet(paths['replicates']).filter(source='acs', measure='forward_share')
    assert acs.filter(replicate=37)['estimate'].to_list() == [1., 1.]
    assert set(acs.filter(replicate=80)['reason']) == {'zero_denominator'}
    draw = pl.read_parquet(paths['replicates']).filter(source='cps', measure='forward_share',
        unit_b=MAJORS[0], replicate=80)
    for row in draw.to_dicts():
        assert (D(row['numerator_sum_exact']), D(row['denominator_sum_exact'])) == (40, 60)
        assert row['estimate'] == 2 / 3
    table = pl.read_parquet(paths['staffing_comparison']).filter(unit_b=MAJORS[0])
    assert table['acs_present'].to_list() == [False, False]
    expected = statistics.stdev([.5] * 198 + [.8, 2/3])
    assert table['cps_share_se'].to_list() == pytest.approx([expected, expected])


def test_literal_precision_and_undelivered_mapping_evidence(editable, tmp_path):
    file = tmp_path / 'native_pair_masses.parquet'
    cells = pl.read_parquet(file)
    row = cells.filter(unit_b='feature:cps_occupation_category:0010', policy='strict')
    unavailable = row.with_columns(unit_b=pl.lit('feature:cps_occupation_category:9830'),
                                   weight_sum_exact=pl.lit('0.0001'))
    mass = '12345678901234567890123456789.1234'
    cells = cells.with_columns(weight_sum_exact=pl.when(
        (pl.col('unit_b') == 'feature:cps_occupation_category:0010')
        & (pl.col('policy') == 'strict'))
        .then(pl.lit(mass)).otherwise(pl.col('weight_sum_exact')))
    pl.concat([cells, unavailable]).sort('policy', *PAIRS, 'replicate').write_parquet(file)
    paths = _run(editable, tmp_path / 'precise')
    table = pl.read_parquet(paths['support']).filter(source='cps', unit_b=MAJORS[0],
        universe='civilian_employed:strict', measure='forward_share')
    assert table['cell_weight_sum_exact'].item() == '12345678901234567890123456801.1234'
    assert table['denominator_weight_sum_exact'].item() == '12345678901234567890123456821.1234'
    losses = pl.read_parquet(paths['diagnostics']).filter(source='cps', unit_a=SECTOR,
        policy='strict', partition_kind='rollup_loss', reason='occupation_no_soc_equivalent')
    assert D(losses['weight_sum_exact'].item()) == D('0.0001')
    assert losses['n_unweighted'].item() == 2


def test_missing_pinned_leaf_path_refused(tmp_path, monkeypatch):
    import worker_profile_fixtures as fixtures

    naics, soc, paths = tree_frames()
    bad = paths.filter(pl.col('node_id') != 'soc:2018:detailed:13-2054')
    monkeypatch.setattr(fixtures, 'tree_frames', lambda: (naics, soc, bad))
    fixture = seed_profiles(tmp_path)
    _acs_products(fixture)
    _pair_file(tmp_path / 'native_pair_masses.parquet')
    with pytest.raises(ValueError, match='selected path'):
        _run(fixture, tmp_path / 'refused')


def test_refuses_previously_seen_unit_on_opposite_axis(editable, tmp_path):
    file = tmp_path / 'native_pair_masses.parquet'
    cells = pl.read_parquet(file)
    extra = cells.filter(unit_b='feature:cps_occupation_category:0010', policy='strict')
    extra = extra.with_columns(unit_a_type=pl.col('unit_b_type'), unit_a=pl.col('unit_b'))
    pl.concat([cells, extra]).sort('policy', *PAIRS, 'replicate').write_parquet(file)
    with pytest.raises(ValueError):
        _run(editable, tmp_path / 'wrong-axis')


def test_documented_military_code_cannot_claim_civilian_leaves(editable, tmp_path):
    file = editable.dirs['cps_units'] / 'cps_category_units.parquet'
    units = pl.read_parquet(file)
    source = units.filter(unit='feature:cps_occupation_category:0010').row(0, named=True)
    rows = units.to_dicts()
    for row in rows:
        if row['unit'] == 'feature:cps_occupation_category:9840':
            fields = ('status', 'candidates', 'candidate_node_ids')
            row.update({key: source[key] for key in fields})
    pl.DataFrame(rows, schema=units.schema).write_parquet(file)
    editable.repin('cps_units', file.name)
    with pytest.raises(ValueError):
        _run(editable, tmp_path / 'military')


def test_report_documents_population_coverage_and_observed_products(result):
    design = result['staffing_design']
    assert design['acs_product_ids'] == {
        'strict': '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79',
        'sensitivity': 'fd42a6de23643e114b08850122a66e0c50dcadcbdb2633354da0d72fdc660d6a'}
    coverage = design['comparability']['coverage'].lower()
    assert 'group quarters' in coverage and 'noninstitutional' in coverage
    assert design['interpretation'] == (
        'Descriptive cross-period comparison with no agreement threshold.')


def test_exact_aggregated_monthly_mass_can_exceed_single_person_precision(editable, tmp_path):
    path = tmp_path / 'native_pair_masses.parquet'
    cells = pl.read_parquet(path).with_columns(
        weight_sum_exact=pl.when(pl.col('unit_b') == 'feature:cps_occupation_category:0010')
        .then(pl.lit('110000000000000000000000000000000000000')).otherwise('weight_sum_exact'))
    cells.write_parquet(path)
    out = _run(editable, tmp_path / 'large')
    evidence = pl.read_parquet(out['support']).filter(source='cps', unit_b=MAJORS[0],
        measure='forward_share', universe='civilian_employed:strict').row(0, named=True)
    assert evidence['cell_weight_sum_exact'] == '110000000000000000000000000000000000012'
    assert evidence['denominator_weight_sum_exact'] == '110000000000000000000000000000000000032'


def test_pair_series_cross_batch_boundaries_without_collecting(base, tmp_path, monkeypatch):
    original_batches = pl.LazyFrame.collect_batches
    original_collect = pl.LazyFrame.collect
    seen = set()

    def batches(frame, *args, **kwargs):
        columns = frame.collect_schema().names()
        if {'unit_a', 'unit_b'} <= set(columns):
            seen.add(tuple(columns))
            assert kwargs['chunk_size'] == 17 and kwargs['engine'] == 'streaming'
        return original_batches(frame, *args, **kwargs)

    def collect(frame, *args, **kwargs):
        columns = frame.collect_schema().names()
        assert not {'unit_a', 'unit_b', 'replicate'} <= set(columns)
        return original_collect(frame, *args, **kwargs)

    monkeypatch.setattr(comparison.fragments, 'IO_ROWS', 17)
    monkeypatch.setattr(pl.LazyFrame, 'collect_batches', batches)
    monkeypatch.setattr(pl.LazyFrame, 'collect', collect)
    paths = _run(base, tmp_path / 'stream')
    assert len(seen) == 4
    count = pl.scan_parquet(paths['replicates']).select(pl.len()).collect().item()
    assert count == (80 + 200) * 2 * 2 * 2


def test_documented_acs_military_identity_retains_its_special_evidence(result):
    row = result['staffing_mapping'].filter(unit='feature:acs_occupation_category:special').row(
        0, named=True)
    assert (row['native_code'], row['vintage'], row['native_status'], row['disposition']) == (
        '559830', 'soc2018', 'documented_special', 'documented_special')
    assert row['frame_unit'] is None and row['frame_unit_type'] is None
    assert row['candidates'] == row['candidate_paths'] == []
    assert row['reference_locators'] == ['acs-list#special']


@pytest.mark.parametrize('native', [[], ['13-2051']])
def test_reserved_acs_military_pair_cannot_claim_civilian_paths(editable, tmp_path, native):
    file = editable.dirs['acs_staffing'] / 'target_units.parquet'
    table = pl.read_parquet(file)
    civilian = table.filter(unit='feature:acs_occupation_category:a').row(0, named=True)
    rows = table.to_dicts()
    for row in rows:
        if row['unit'] == 'feature:acs_occupation_category:special':
            row['code_mapping_status'] = 'mapped'
            row['code_native_finest_candidates'] = native
            for name in ('code_canonical_finest_candidates', 'code_canonical_candidate_paths'):
                row[name] = civilian[name]
    pl.DataFrame(rows, schema=table.schema).write_parquet(file)
    editable.repin('acs_staffing', file.name)
    with pytest.raises(ValueError, match='contradictory ACS special classification'):
        _run(editable, tmp_path / 'forged')


@pytest.mark.parametrize('native,reason', [
    ([], 'mapped ACS unit lacks native candidates'),
    (None, 'mapped ACS unit lacks native candidates'),
    (['51-4041'], 'native ACS candidates differ from same-vintage canonical claims')])
def test_mapped_acs_unit_requires_native_candidates(editable, tmp_path, native, reason):
    file = editable.dirs['acs_staffing'] / 'target_units.parquet'
    table = pl.read_parquet(file)
    rows = table.to_dicts()
    for row in rows:
        if row['unit'] == 'feature:acs_occupation_category:a':
            row['code_native_finest_candidates'] = native
    pl.DataFrame(rows, schema=table.schema).write_parquet(file)
    editable.repin('acs_staffing', file.name)
    with pytest.raises(ValueError, match=reason):
        _run(editable, tmp_path / 'no-native-claim')


def test_two_industry_sectors_have_distinct_point_and_replicate_denominators(editable, tmp_path):
    mining = 'naics:2022:sector:21'
    _acs_products(editable, lambda records: [*records, ('mining', 'a', '1', {37: '8'}),
                                             ('mining', 'b', '9', {37: '12'})])
    file = tmp_path / 'native_pair_masses.parquet'
    table = pl.read_parquet(file)
    extra = []
    for row in table.to_dicts():
        occ = row['unit_b'].rsplit(':', 1)[-1]
        # Add two mining occupations to both policies using the pinned industry 0170.
        if row['unit_a'].endswith(':9890') or occ not in ('0010', '7000'):
            continue
        point, draw = {'0010': ('5', '3'), '7000': ('15', '7')}[occ]
        extra.append({**row, 'unit_a': 'feature:cps_industry_category:0170',
                      'weight_sum_exact': draw if row['replicate'] == 37 else point})
    pl.concat([table, pl.DataFrame(extra, schema=PAIR_SCHEMA)]).sort(
        'policy', *PAIRS, 'replicate').write_parquet(file)
    paths = _run(editable, tmp_path / 'two-sectors')
    points = pl.read_parquet(paths['staffing_comparison']).filter(unit_b=MAJORS[0])
    reps = pl.read_parquet(paths['replicates']).filter(unit_b=MAJORS[0], measure='forward_share',
                                                       replicate=37)
    for policy in POLICIES:
        for sector, acs_point, cps_point, acs_rep, cps_draw in [
                (mining, (5., .1), (1., .25), (8, 20, .4), (3, 10, .3)),
                (SECTOR, (4., .75), (2., .5), (2, 8, .25), (40, 50, .8))]:
            point = points.filter(unit_a=sector, policy=policy).row(0, named=True)
            for source, expected, replicate in [('acs', acs_point, acs_rep),
                                               ('cps', cps_point, cps_draw)]:
                assert (point[source + '_denominator'], point[source + '_share']) == expected
                r = reps.filter(unit_a=sector, universe='civilian_employed:' + policy,
                                source=source).row(0, named=True)
                assert (D(r['numerator_sum_exact']), D(r['denominator_sum_exact']),
                        r['estimate']) == replicate
        point = points.filter(unit_a=mining, policy=policy).row(0, named=True)
        assert point['acs_share_se'] == pytest.approx(math.sqrt((.4 - .1)**2 / 20))
        assert point['cps_share_se'] == pytest.approx(statistics.stdev([.25] * 199 + [.3]))


@pytest.mark.parametrize('field', ['code_native_node_id', 'code_canonical_common_node_id',
                                   'code_canonical_scalar_node_id', 'code_canonical_scalar_code'])
def test_reserved_acs_special_refuses_scalar_claims(editable, tmp_path, field):
    file = editable.dirs['acs_staffing'] / 'target_units.parquet'
    units = pl.read_parquet(file)
    rows = units.to_dicts()
    for row in rows:
        if row['unit'] == 'feature:acs_occupation_category:special':
            row[field] = '13-2051' if field.endswith('_code') else 'soc:2018:detailed:13-2051'
    pl.DataFrame(rows, schema=units.schema).write_parquet(file)
    editable.repin('acs_staffing', file.name)
    with pytest.raises(ValueError, match='contradictory ACS special evidence'):
        _run(editable, tmp_path / 'stale-node')
