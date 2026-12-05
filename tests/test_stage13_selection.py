import json

import pytest

from embedding_data import stage13_selection as selection
from embedding_data.stage13_v9 import SCOPE

PIN = 'a' * 64


def scope(source):
    return dict(zip(SCOPE, (source, 'worker_profile', 'native',
                            'annual-core-2023-2024' if source == 'acs' else 'asec-2025',
                            source + '-native', 'civilian_employed:strict', 'occupation',
                            'age', 'quantile_50'), strict=True))


def controls():
    publications = {s: {'run_id': s, 'sha256': PIN} for s in ('acs', 'cps')}
    scopes = [scope(s) for s in publications]
    decisions = {'schema': 'stage13-v9-decisions-v1', 'calibration_sha256': PIN,
                 'scopes': [{**row, **publications[row['source']], 'decision_id': 'fixture',
                             'evidence_sha256': PIN, 'reason': 'owner deferred',
                             'disposition': 'deferred', 'rule': None} for row in scopes]}
    calibration = {'schema': 'stage13-v9-v1', 'scopes': scopes, 'publications': publications,
                   'reconciliation': {s: {'discrepancies': []} for s in publications}}
    return decisions, calibration


@pytest.mark.parametrize('change', ['missing', 'extra', 'duplicate', 'discrepancy', 'wrong_pin'])
def test_complete_calibration_inventory(change):
    decisions, calibration = controls()
    selection.validate_calibration_decisions(decisions, calibration)
    if change == 'missing':
        decisions['scopes'].pop()
    elif change == 'extra':
        decisions['scopes'].append(dict(decisions['scopes'][-1], universe='another:strict'))
    elif change == 'duplicate':
        decisions['scopes'].append(decisions['scopes'][-1])
    elif change == 'discrepancy':
        calibration['reconciliation']['cps']['discrepancies'].append({})
    else:
        decisions['scopes'][-1]['sha256'] = 'b' * 64
    with pytest.raises(ValueError):
        selection.validate_calibration_decisions(decisions, calibration)


def test_calibration_pin(tmp_path):
    decisions, _ = controls()
    path = tmp_path / 'decisions.json'
    path.write_text(json.dumps(decisions))
    assert selection.read_v9_decisions(path, calibration_sha256=PIN) == decisions
    with pytest.raises(ValueError):
        selection.read_v9_decisions(path, calibration_sha256='b' * 64)


@pytest.mark.parametrize(('point', 'se', 'denominator', 'expected'), [
    (0.5, 0.15, 3, []), (0.5, 0.15000001, 3, ['outside_adopted_precision']),
    (0.5, None, 3, ['missing_required_se']),
    (None, None, 0, ['zero_eligible_denominator', 'missing_required_se']),
    (0.5, 0, 3, ['outside_adopted_precision']),
])
def test_published_precision(point, se, denominator, expected):
    row = dict(value=point, se=se, n_unweighted=1, denominator_n_unweighted=denominator)
    assert selection.shortfall_reasons(row, selection.PUBLISHED_PRECISION) == expected


@pytest.mark.parametrize(('measure', 'endpoint', 'record', 'expected'), [
    ('forward_share', None, 'denominator_status', False),
    ('share', 'feature:acs_age:distribution', 'pool', False),
    ('quantile_50', 'feature:acs_age:distribution', 'pool', True),
    ('share', 'feature:acs_age:16-24', 'pool', True),
])
def test_concrete_statistic(measure, endpoint, record, expected):
    row = dict(unit_a_type='acs_occupation_category', unit_a='typed-a', unit_b_type='acs_age',
               unit_b=endpoint, measure=measure, record_kind=record)
    assert selection.concrete(row) is expected


def test_historical_ownership():
    from embedding_data.acs_target_contract import PRODUCTS

    for product in PRODUCTS:
        for measure in ('annual_average_total', 'forward_share'):
            _, disposition, rule = selection.historical_rule(product, measure)
            if product.product_id in selection.FORWARD and measure == 'forward_share':
                assert rule == selection.PUBLISHED_PRECISION
                assert product.evidence_policy == 'strict'
                assert product.base_universe == 'civilian_employed'
            elif product.product_id in selection.COMMUTE:
                assert rule == {'kind': 'minimum_count', 'minimum': 32}
            elif product.product_id in selection.MIGRATION:
                assert disposition == 'secondary_only' and product.years == (2024,)
            else:
                assert rule is None and disposition == 'deferred'


def test_selection_from_published_schemas(tmp_path, monkeypatch):
    import polars as pl

    from embedding_data import acs_mapping_contract as mapping
    from embedding_data import acs_target_contract as acs
    from embedding_data import worker_profile_contract as profiles
    from embedding_data.acs_target_units import observed_unit
    from embedding_data.stage13_inputs import APPROVED, PinnedRun
    from embedding_data.target_contract import TARGET_SCHEMA

    def table(name, schema, rows=()):
        path = tmp_path / (name + '.parquet')
        pl.DataFrame(rows, schema=schema).write_parquet(path)
        return path

    def pinned(name, members):
        return PinnedRun(tmp_path, name, *APPROVED[name], {}, members, {}, True)

    product = next(p for p in acs.PRODUCTS if p.product_id.startswith('52407c90'))
    monkeypatch.setattr(acs, 'PRODUCTS', (product,))
    category, origin = observed_unit('naics', 'abc')
    occ, b = observed_unit('soc', 'xyz')
    stat = dict(source='acs', family=product.family, sample_set=product.sample_set,
                vintage=product.vintage, universe='civilian_employed:strict', unit_a_type=category,
                unit_a=origin, unit_b_type=occ, unit_b=b, measure='forward_share')
    support = dict(**stat, product_id=product.product_id, view='observed', pool_divisor=2,
                   component_year=0, record_kind='cell', point_status='defined',
                   n_unweighted=3, denominator_n_unweighted=6, cell_weight_sum_exact='3',
                   denominator_weight_sum_exact='6', cell_mass=1.5, denominator_mass=3.,
                   flags=['size_gate_pending'])
    null_b = dict(support, unit_b_type=None, unit_b=None, record_kind='denominator_status',
                  point_status='nonpositive_denominator', denominator_mass=0.)
    target = dict(stat, value=0.5, se=None, flags=['size_gate_pending'])
    units = [dict(unit_type=kind, unit=value, kind='observed_code')
             for kind, value in [(category, origin), (occ, b)]]
    s9 = pinned('acs_r5', {
        'target_units.parquet': table('s9unit', acs.UNIT_SCHEMA, units),
        'target_support.parquet': table('s9support', acs.SUPPORT_SCHEMA, [
            support, null_b, dict(support, measure='annual_average_total')]),
        'targets_observed.parquet': table('s9targets', TARGET_SCHEMA, [
            target, dict(target, measure='annual_average_total')])})
    feature = 'acs_uhrswork'
    profile = dict(stat, family='worker_profile', unit_b_type=feature,
                   unit_b=f'feature:{feature}:distribution', vintage='acs-native', frame='native',
                   record_kind='pool', component='pool', measure='quantile_50',
                   denominator_n_unweighted=0, denominator_mass=0., point_status='undefined')
    sentinel = dict(profile, measure='share')
    s12 = pinned('acs_profiles', {
        'support.parquet': table('s12support', profiles.SCHEMAS['support'], [profile, sentinel]),
        'targets.parquet': table('s12targets', TARGET_SCHEMA),
        'units.parquet': table('s12units', profiles.SCHEMAS['units'], [
            *units, dict(unit_type=feature, unit=profile['unit_b'], kind='profile_feature')]),
        'features.parquet': table('s12features', profiles.SCHEMAS['features'], [
            dict(source='acs', feature=feature, source_field='UHRSWORK', availability='documented',
                 applicable_flags=['QHRSWORK'])])})
    codes = [dict(system=system, code_lookup_id=lookup, source_scheme=scheme,
                  canonical_finest_candidates=candidates)
             for system, lookup, scheme, candidates in [('naics', 'abc', 'naics2022', ['a', 'b']),
                                                        ('soc', 'xyz', 'soc2018', ['c'])]]
    metadata = dict(sample_id='us2024c', component_years=list(range(2020, 2025)),
                    registry_paths={'acs_code_lookup': table('codes', mapping.CODE_SCHEMA, codes),
                                    'acs_area_lookup': table('areas', mapping.AREA_SCHEMA)},
                    ddi={'variables': [{'name': n} for n in [
                        'MULTYEAR', 'PERWT', 'EMPSTATD', 'QEMPSTAT', 'QIND', 'QOCC', 'IND',
                        'INDNAICS', 'OCC', 'OCCSOC', 'UHRSWORK', 'QHRSWORK',
                        *[f'REPWTP{i}' for i in range(1, 81)]]]})
    decisions, _ = controls()
    decisions['scopes'] = [{**decisions['scopes'][0], **{k: r[k] for k in SCOPE},
                            'run_id': s12.run_id, 'sha256': s12.pin} for r in (profile, sentinel)]
    ledger, receipt = selection.select_comparators((s9, s12), decisions, metadata)
    assert ledger.select('measure', 'reasons').rows() == [
        ('quantile_50', ['zero_eligible_denominator']), ('forward_share', ['missing_required_se'])]
    assert ledger['unit_a_candidates'].to_list() == [['a', 'b'], ['a', 'b']]
    assert ledger['flags'].to_list() == [[], ['size_gate_pending']]
    assert [s['coverage']['nonconcrete_denominator'] for s in receipt['scopes']] == [0, 1, 0, 1]
    assert receipt['scopes'][0]['applicability'] == 'inapplicable_total_weight_interpretation'
    decisions['scopes'].pop()
    with pytest.raises(ValueError, match='inventory'):
        selection.select_comparators((s9, s12), decisions, metadata)


def test_no_geography_expansion_or_other_role():
    typed = ('work_migration_puma', 'geography:2020:work_migration_puma:0900100')
    row = dict(family='commuting_flow', unit_b_type=typed[0], unit_b=typed[1])
    units = {typed: 'native_area'}
    assert selection._candidates(row, 'unit_b', {(*typed, 'migration'): []}, units) is None
    assert selection._candidates(row, 'unit_b', {(*typed, 'workplace'): []}, units) == []


def test_historical_non_acs_decisions():
    records = selection._other_dispositions()
    ita = [r for r in records if r['source'] == 'ita']
    assert {(r['family'], r['count_field'], r['minimum']) for r in ita} == {
        ('ita_area_mix', 'n_unweighted', 1), ('ita_text_pairs', 'n_headline_records', 1),
        ('ita_co_ownership', 'n_unweighted', 1)}
    cps = [r for r in records if r['source'] == 'cps']
    assert len(cps) == 10 and all(r['disposition'] == 'descriptive' for r in cps)
    assert {r['policy'] for r in cps if r['family'] == 'asec_retro'} == {'sensitivity'}


def test_no_rule_and_canonical_count_order():
    row = dict(value=None, se=None, denominator_n_unweighted=0, n_unweighted=0)
    assert selection.shortfall_reasons(row, None) == ['zero_eligible_denominator']
    assert selection.shortfall_reasons(row, {'kind': 'minimum_count', 'minimum': 32}) == [
        'zero_eligible_denominator', 'below_adopted_count']
    row.update(denominator_n_unweighted=50, n_unweighted=32)
    assert selection.shortfall_reasons(row, {'kind': 'minimum_count', 'minimum': 32}) == []
    assert selection.shortfall_reasons(row, None) == []


def test_comparable_total_requires_documentation_for_each_panel():
    evidence = {'reference': 'fixture source weight documentation',
                'all_components': 'defined over five component years',
                'recent_components': 'defined for the two-year subset',
                'annual_core': 'documented correspondence to the external annual total'}
    assert selection._total_weight_evidence({'annual_average_weights': {'A': evidence}},
                                            'A') == evidence
    assert selection._total_weight_evidence({'annual_average_weights': {'A': evidence}},
                                            'B') is None
    with pytest.raises(ValueError, match='weight interpretation'):
        selection._total_weight_evidence({'annual_average_weights': {'A': {
            **evidence, 'recent_components': ''}}}, 'A')


def test_allocated_geography_requires_reachable_workplace_county(tmp_path):
    import polars as pl

    from embedding_data import acs_mapping_contract as mapping

    def table(name, frame):
        path = tmp_path / (name + '.parquet')
        frame.write_parquet(path)
        return path

    def factor(area, county, origin='work_migration', weight=1.):
        return dict(area_type=origin, area_code=area, state_fips='09', county_geoid=county,
                    county_node_id='geography:2025:county:' + county, factor=weight,
                    factor_key=mapping.factor_key(origin, '09', area))

    factors = [factor('00100', '09001'), factor('00100', '09002', weight=0.),
               factor('00200', '09003'), factor('00300', '09004', 'residence')]
    counties = [dict(county_id=r['county_node_id'], county_geoid=r['county_geoid'],
                     cbsa_code='1234' + str(i), cbsa_type='metropolitan', cbsa_vintage=2023,
                     cbsa_id=f'geography:2023:cbsa:1234{i}') for i, r in enumerate(factors)]
    areas = [dict(profile='acs/five_year', sample_id='us2024c', puma_vintage=2020,
                  release_year=2024, component_year=2023,
                  area_status='applicable', area_type='work_migration', state_fips='09',
                  area_code=area, role=role) for area, role in [('00100', 'workplace'),
                                                                ('00200', 'migration')]]
    paths = {
        'acs_code_lookup': table('codes', pl.DataFrame(schema=mapping.CODE_SCHEMA)),
        'acs_area_lookup': table('areas', pl.DataFrame(areas, schema=mapping.AREA_SCHEMA)),
        'county_reference': table('counties', pl.DataFrame(counties)),
        'puma_county_factors': table('factors', pl.DataFrame(factors)),
        'puma_msa_factors': table('direct', pl.DataFrame({
            'msa_node_id': ['geography:2023:cbsa:99999']}))}
    registry = selection._metadata_registry(dict(sample_id='us2024c',
        component_years=list(range(2020, 2025)), registry_paths=paths))
    assert {key for key in registry if key[0] in ('county', 'cbsa')} == {
        ('county', 'geography:2025:county:09001'), ('cbsa', 'geography:2023:cbsa:12340')}
