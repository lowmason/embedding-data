'''Numerical and relational witnesses for Stage 13 calibration.'''

from math import sqrt

import polars as pl
import pytest

from embedding_data import stage13_v9 as v9
from embedding_data import worker_profile_contract as contract
from embedding_data import worker_profile_replicates as bounded

def fixture(directory, period, *, mutate=None):
    source, width, divisor = contract.PERIODS[period]
    monthly = width == 200
    asec = width == 160
    key = dict(source=source, family='migration_flow' if asec else 'worker_profile',
               unit_a_type='state' if asec else source + '_industry_category', unit_a='a',
               unit_b_type='state' if asec else source + '_education', unit_b='b',
               measure='forward_share' if asec else 'share', sample_set=period,
               vintage='frozen', universe=('interstate_movers' if asec else
               'earner_study' if monthly else 'civilian_employed') + ':strict')
    point = 1.25 if monthly else .5
    se = sqrt(200 / 199 if monthly else 4 / width)
    target = dict(**key, value=point, se=se, se_method='bootstrap' if monthly else 'replicate',
                  n_unweighted=2, n_weighted=10/divisor, flags=['size_gate_pending'])
    stat = dict(**key, frame='native')
    support = dict(**stat, record_kind='pool', component='pool', pool_divisor=divisor,
                   n_unweighted=2, denominator_n_unweighted=4, cell_weight_sum_exact='10',
                   denominator_weight_sum_exact='8' if monthly else '20', cell_mass=10/divisor,
                   denominator_mass=(8 if monthly else 20)/divisor, point_status='defined',
                   se_status='defined', undefined_replicates=[])
    rows = []
    for i in range(1, width+1):
        value = (0 if i <= 100 else 2) if monthly else (-.5 if i == 1 else .5)
        rows.append(dict(**stat, replicate=i, pool_divisor=divisor,
                         numerator_sum_exact=str(value*2), denominator_sum_exact='2',
                         estimate=value, status='defined', reason=None))
    tables = dict(targets=[target], support=[support], replicates=rows)
    if mutate:
        mutate(tables)
    for name, records in tables.items():
        path = directory / (name + '.parquet')
        if source == 'acs' and name == 'replicates':
            bounded.write(path, contract.SCHEMAS[name], contract.KEYS[name], records,
                          lambda *args, **kwargs: None)
        else:
            pl.DataFrame(records, schema=contract.SCHEMAS[name]).write_parquet(path)
    return v9.reconcile_uncertainty(*(directory / (s + '.parquet') for s in
                                      ('support', 'replicates', 'targets')), source=source)


@pytest.mark.parametrize('period', contract.PERIODS)
def test_signed_and_bootstrap_series(tmp_path, period):
    receipt = fixture(tmp_path, period)
    assert receipt['series_checked'] == 1
    assert receipt['discrepancies'] == []


@pytest.mark.parametrize('mutation', ['duplicate', 'missing', 'divisor', 'reason', 'method'])
def test_malformed_series_or_projection(tmp_path, monkeypatch, mutation):
    monkeypatch.setattr(v9, 'BATCH_ROWS', 100)
    def mutate(tables):
        rows = tables['replicates']
        if mutation == 'duplicate':
            rows[100]['replicate'] = 100
        elif mutation == 'missing':
            rows.pop(100)
        elif mutation == 'divisor':
            rows[100]['pool_divisor'] = 2
        elif mutation == 'reason':
            rows[100].update(reason='wrong', status='undefined', estimate=None)
        else:
            tables['targets'].append(dict(tables['targets'][0], se_method='none'))
    with pytest.raises(ValueError):
        fixture(tmp_path, 'monthly-2025-01-through-2026-09', mutate=mutate)


def test_coverage_keeps_zero_components_support_only_groups_and_one_denominator():
    rows = []
    for unit, endpoint, counts in [('a', 'x', [0, 2]), ('a', 'y', [1, 0]), ('b', 'z', [0, 0])]:
        for period, n, dn in zip(['2023', '2024', 'pool'], [*counts, sum(counts)],
                                 [1, 2, 3] if unit == 'a' else [0, 0, 0], strict=True):
            rows.append(dict(frame='native', source='acs', family='worker_profile',
                             unit_a_type='industry', unit_a=unit, unit_b_type='acs_educ',
                             unit_b=endpoint, measure='share', sample_set='annual-core-2023-2024',
                             vintage='frozen', universe='workers:strict', component=period,
                             record_kind='pool' if period == 'pool' else 'component',
                             pool_divisor=2, n_unweighted=n, denominator_n_unweighted=dn,
                             cell_weight_sum_exact=str(n), denominator_weight_sum_exact=str(dn),
                             cell_mass=n/2, denominator_mass=dn/2,
                             point_status='defined' if unit == 'a' else 'undefined',
                             point_reason=None if unit == 'a' else 'zero_denominator',
                             se_status='undefined', se_reason='undefined_point',
                             undefined_replicates=[]))
    support = pl.DataFrame(rows, schema=contract.SCHEMAS['support']).sort(contract.KEYS['support'])
    scopes, denominators = v9.summarize_support(support.lazy())
    scope, = scopes
    assert scope['periods']['2023']['zero_cell_count'] == 2
    assert scope['periods']['pool']['undefined_point_count'] == 1
    assert scope['count_grid'][1]['groups'] == {'zero': 1, 'one': 1, 'two_or_more': 0}
    assert scope['component_recurrence']['p50'] == 1
    assert denominators[0]['periods']['pool']['denominator_weight_sum_exact'] == '3'


def test_descriptive_pairs_preserve_single_sided_denominators():
    rows, evidence = [], {}
    for endpoint, acs, cps in [('X', 4, 40), ('Y', 2, None)]:
        row = dict(policy='strict', unit_a_type='naics_sector', unit_a='A',
                   unit_b_type='soc_major', unit_b=endpoint)
        identity = tuple(row.values())
        for source, cell, den, scale in [('acs', acs, 6, 2), ('cps', cps, 40, 20)]:
            side = dict(present=cell is not None)
            if cell is not None:
                side.update(n_unweighted=1, denominator_n_unweighted=2 if source=='acs' else 1,
                            cell_weight_sum_exact=str(cell), denominator_weight_sum_exact=str(den),
                            total=cell/scale, denominator=den/scale, share=cell/den,
                            total_se=0., share_se=0.)
                evidence[identity, source] = side.copy()
            row.update({source+'_'+k: v for k,v in side.items()})
        row['delta_pp'] = 100*(1-4/6) if endpoint=='X' else None
        rows.append(row)
    paired = pl.DataFrame(rows, schema=contract.SCHEMAS['staffing_comparison'])
    result = v9.compare_shared(paired.lazy(), evidence)
    assert result['case_counts'] == {'both': 1, 'acs_only': 1, 'cps_only': 0}
    first, second = result['pairs']
    assert first['delta_pp'] == pytest.approx(100*(1-4/6))
    assert (second['acs_denominator_weight_sum_exact'], second['acs_total']) == ('6', 1.)
    with pytest.raises(ValueError):
        v9.compare_shared(paired.with_columns(acs_denominator=pl.lit(2.)).lazy(), evidence)


@pytest.mark.parametrize('damage', ['replicate_weight', 'target_weight', 'point_reason'])
def test_inconsistent_published_evidence(tmp_path, damage):
    def mutate(tables):
        if damage == 'replicate_weight':
            tables['replicates'][21]['numerator_sum_exact'] = '991'
        elif damage == 'target_weight':
            tables['targets'][0]['n_weighted'] += 1
        else:
            tables['support'][0]['point_reason'] = 'zero_denominator'
    with pytest.raises(ValueError):
        fixture(tmp_path, 'asec-2025', mutate=mutate)


def test_published_se_outside_tolerance_is_named(tmp_path):
    def mutate(tables):
        tables['targets'][0]['se'] += 1e-7
    result = fixture(tmp_path, 'annual-core-2023-2024', mutate=mutate)
    discrepancy, = result['discrepancies']
    assert discrepancy['unit_a'] == 'a'
    assert discrepancy['recomputed_se'] == pytest.approx(sqrt(4/80))


def test_worked_weeks_reports_changed_band_and_native_units(tmp_path):
    def mutate(tables):
        for records in tables.values():
            for row in records:
                row.update(unit_b_type='acs_wkswork2', unit_b='feature:acs_wkswork2:distribution',
                           measure='quantile_50')
        tables['targets'][0].update(value=3., se=sqrt(4/80))
        for i, row in enumerate(tables['replicates']):
            row.update(numerator_sum_exact=None, estimate=4. if i==0 else 3.)
    fixture(tmp_path, 'annual-core-2023-2024', mutate=mutate)
    observed = []
    v9._reconcile(*(tmp_path / (n+'.parquet') for n in ('support', 'replicates', 'targets')),
                  'acs', lambda *args: observed.append(args))
    _, target, se, changes = observed[0]
    result = v9.precision_receipt([(target['value'], se, changes, [], 2)], 'quantile_50')
    assert result['changed_replicate_weeks_bands'] == 1
    assert result['se_native_units']['p50'] == pytest.approx(sqrt(4/80))
    assert result['relative_se']['max'] is None


def test_measure_v9_full_receipt_and_typed_membership(tmp_path):
    from embedding_data.stage13_inputs import PinnedRun

    runs = []
    for survey, period in [('acs', 'annual-core-2023-2024'), ('cps', 'asec-2025')]:
        directory = tmp_path / survey
        directory.mkdir()
        fixture(directory, period)
        path = directory / 'support.parquet'
        support = pl.read_parquet(path).to_dicts()[0]
        components = sorted(v9.expected_periods(period))
        records = [support]
        for index, component in enumerate(components):
            row = dict(support, component=component, record_kind='component')
            if index:
                row.update(n_unweighted=0, denominator_n_unweighted=0,
                           cell_weight_sum_exact='0', denominator_weight_sum_exact='0',
                           cell_mass=0., denominator_mass=0.)
            records.append(row)
        pl.DataFrame(records, schema=contract.SCHEMAS['support']).sort(
            contract.KEYS['support']).write_parquet(path)
        units = [dict(unit_type=support['unit_'+k+'_type'], unit=support['unit_'+k],
                      kind='fixture', label='fixture') for k in 'ab']
        features = ([dict(source=survey, feature=support['unit_b_type'])]
                    if survey=='acs' else [])
        for name, rows in [('features', features), ('units', units), ('staffing_comparison', [])]:
            pl.DataFrame(rows, schema=contract.SCHEMAS[name]).write_parquet(
                directory / (name+'.parquet'))
        members = {f.name: f for f in directory.iterdir()}
        name = 'acs_profiles' if survey == 'acs' else 'cps_sections'
        runs.append(PinnedRun(directory, name, survey+'_release', '0'*64, {}, members, {}, True))
    add_shared_staffing(runs[1].members)
    receipt = v9.measure_v9(*runs)
    assert receipt['schema'] == 'stage13-v9-v1'
    assert [scope['source'] for scope in receipt['scopes']
            if scope['frame'] == 'native'] == ['acs', 'cps']
    assert receipt['shared_staffing']['case_counts'] == dict(both=1, acs_only=1, cps_only=0)
    paired, single = receipt['shared_staffing']['pairs']
    assert paired['delta_pp'] == pytest.approx(100 * (1 - 4/6))
    assert single['acs_denominator'] == 3.
    assert single['acs_total'] == 1.
    native = next(s for s in receipt['scopes'] if s['frame'] == 'native' and s['source'] == 'acs')
    assert native['precision']['se_counts']['positive'] == 1
    assert native['count_grid'][-1]['groups']['zero'] == 1
    assert all(not section['discrepancies'] for section in receipt['reconciliation'].values())
    acs = runs[0]
    path = acs.members['units.parquet']
    pl.read_parquet(path).with_columns(unit_type=pl.lit('wrong')).write_parquet(path)
    with pytest.raises(ValueError, match='typed endpoint registry'):
        v9.measure_v9(*runs)


def test_ordered_null_reason_evidence_survives_batch_edge(tmp_path, monkeypatch):
    monkeypatch.setattr(v9, 'BATCH_ROWS', 100)

    def undefined(tables):
        tables['replicates'][100].update(denominator_sum_exact='0', estimate=None,
                                         reason='zero_denominator', status='undefined')
        tables['support'][0].update(undefined_replicates=[101], se_status='undefined',
                                    se_reason='101:zero_denominator')
        tables['targets'][0].update(se=None, se_method='none')

    def changed(tables):
        undefined(tables)
        tables['support'][0]['se_reason'] = '101:nonpositive_total'

    assert fixture(tmp_path, 'monthly-2025-01-through-2026-09',
                   mutate=undefined)['discrepancies'] == []
    with pytest.raises(ValueError, match='IDs or reason'):
        fixture(tmp_path, 'monthly-2025-01-through-2026-09', mutate=changed)


def add_shared_staffing(members):
    tables = {n: pl.read_parquet(members[n+'.parquet']).to_dicts()
              for n in ('support', 'replicates', 'units', 'staffing_comparison')}
    for kind, unit in [('naics_sector', 'A'), ('soc_major', 'X'), ('soc_major', 'Y')]:
        tables['units'].append(dict(unit_type=kind, unit=unit, kind='fixture', label=unit))
    for major, acs, cps in [('X', 4, 40), ('Y', 2, None)]:
        pair = dict(unit_a_type='naics_sector', unit_a='A', unit_b_type='soc_major', unit_b=major)
        published = dict(**pair, policy='strict')
        for survey, cell, denom, width, divisor, period in [
                ('acs', acs, 6, 80, 2, 'annual-core-2023-2024'),
                ('cps', cps, 40, 200, 20, 'monthly-2025-01-through-2026-09')]:
            published[survey+'_present'] = cell is not None
            if cell is None:
                continue
            common = dict(n_unweighted=1, denominator_n_unweighted=2 if survey=='acs' else 1,
                          cell_weight_sum_exact=str(cell), denominator_weight_sum_exact=str(denom))
            side = dict(**common, total=cell/divisor, denominator=denom/divisor, share=cell/denom,
                        total_se=0., share_se=0.)
            published.update({survey+'_'+k: v for k, v in side.items()})
            total = 'annual_average_total' if survey=='acs' else 'monthly_average_total'
            for measure in ('forward_share', total):
                stat = dict(**pair, source=survey, sample_set=period, measure=measure,
                            universe='civilian_employed:strict', family='staffing_pattern',
                            frame='sector_major', vintage='naics2022-soc2018')
                tables['support'].append(dict(**stat, **common, cell_mass=cell/divisor,
                    denominator_mass=denom/divisor, point_status='defined', se_status='defined',
                    undefined_replicates=[], component='pool', record_kind='pool',
                    pool_divisor=divisor))
                for i in range(1, width+1):
                    tables['replicates'].append(dict(**stat, replicate=i, pool_divisor=divisor,
                        numerator_sum_exact=str(cell), denominator_sum_exact=str(denom),
                        estimate=side['share' if measure=='forward_share' else 'total'],
                        status='defined'))
        published['delta_pp'] = 100*(1-4/6) if major=='X' else None
        tables['staffing_comparison'].append(published)
    for name, records in tables.items():
        frame = pl.DataFrame(records, schema=contract.SCHEMAS[name]).sort(contract.KEYS[name])
        frame.write_parquet(members[name + '.parquet'])


def test_support_only_published_ids_are_distinct_from_checked_vectors(tmp_path):
    def add_support_only(tables):
        tables['support'].append(dict(tables['support'][0], unit_a='z',
            n_unweighted=0, denominator_n_unweighted=0, cell_weight_sum_exact='0',
            denominator_weight_sum_exact='0', cell_mass=0., denominator_mass=0.,
            point_status='undefined', point_reason='zero_denominator', se_status='undefined',
            se_reason='undefined_point', undefined_replicates=[1, 41, 80]))

    receipt = fixture(tmp_path, 'annual-core-2023-2024', mutate=add_support_only)
    published, = receipt['support_only_undefined_replicates']
    assert published == dict(frame='native', source='acs', family='worker_profile',
        unit_a_type='acs_industry_category', unit_a='z', unit_b_type='acs_education', unit_b='b',
        measure='share', sample_set='annual-core-2023-2024', vintage='frozen',
        universe='civilian_employed:strict', se_reason='undefined_point',
        undefined_replicates=[1, 41, 80])
    counts, = receipt['coverage']
    assert counts['support_only_published_undefined_replicates'] == 3
    assert counts['undefined_replicates'] == 0
    assert counts['support_only'] == counts['replicate_series'] == receipt['series_checked'] == 1
    assert counts['replicate_rows'] == 80
