'''Freeze Stage 13 shortfalls from authenticated annual support and owner decisions.'''

from collections import Counter
from math import isfinite
from pathlib import Path

import polars as pl

from embedding_data import acs_target_contract as stage9
from embedding_data import stage13_v9 as v9
from embedding_data.acs_wage_inputs import read_json
from embedding_data.cps_flow_inputs import PIN
from embedding_data.stage13_inputs import APPROVED, PinnedRun
from embedding_data.worker_profile_contract import PERIODS

# specs/naics-evaluation-data-stage-28-findings.md §§1–1.1, owner 2026-12-01.
FORWARD = {
    '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79',
    '8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb',
    '03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a',
    '62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48',
    'ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9',
}
COMMUTE = {
    '150b962cb0d0a88013519cbb23585b138cf89ca680cc2fa680b55dc3a527f68c',
    '8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a',
}
# specs/findings/acs-migration-secondary-panel.md#owner-decision, 2026-11-30.
MIGRATION = {
    '6dba282015514413b9c234ce9538874ae370ea768658e413452c8299063c0c05',
    '9c1a46892bcbe15133eae87f9209e076c96a6fb0143f5fbb8cc0b3037ec4600d',
}
PUBLISHED_PRECISION = {'kind': 'relative_se', 'limit': 0.30, 'positive_se': True}
SCOPE = v9.SCOPE
STAT = stage9.TARGET_STAT_KEY_COLUMNS
STRINGS = ('annual_run_id', 'annual_sha256', 'product_id', 'view', 'frame', *STAT,
           'decision_id', 'disposition', 'cell_weight_sum_exact', 'denominator_weight_sum_exact',
           'point_status', 'point_reason', 'se_status', 'se_reason')
LEDGER = {**dict.fromkeys(STRINGS, pl.String), 'pool_divisor': pl.UInt8,
          'n_unweighted': pl.UInt64, 'denominator_n_unweighted': pl.UInt64,
          **dict.fromkeys(('cell_mass', 'denominator_mass', 'value', 'se'), pl.Float64),
          **dict.fromkeys(('flags', 'reasons', 'unit_a_candidates', 'unit_b_candidates'),
                          pl.List(pl.String))}
SUPPORT = ['pool_divisor', 'n_unweighted', 'denominator_n_unweighted', 'cell_weight_sum_exact',
           'denominator_weight_sum_exact', 'cell_mass', 'denominator_mass',
           'point_status', 'point_reason', 'se_status', 'se_reason']


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _pin(value):
    return isinstance(value, str) and PIN.fullmatch(value)


def _decision_index(decisions):
    require(isinstance(decisions, dict) and decisions.get('schema') == 'stage13-v9-decisions-v1'
            and _pin(decisions.get('calibration_sha256')) and isinstance(decisions.get('scopes'),
                                                                         list), 'decision schema')
    index = {}
    for row in decisions['scopes']:
        require(isinstance(row, dict) and all(isinstance(row.get(k), str) and row[k].strip()
                for k in [*SCOPE, 'run_id', 'decision_id', 'reason']), 'decision identity')
        require(row['frame'] == 'native' and PERIODS.get(row['sample_set'], (None,))[0]
                == row['source'] and row['source'] in ('acs', 'cps') and _pin(row.get('sha256'))
                and row.get('evidence_sha256') == decisions['calibration_sha256'],
                'decision evidence or source')
        rule = row.get('rule')
        require('rule' in row and row.get('disposition') in ('adopted', 'deferred', 'descriptive')
                and (row['disposition'] == 'adopted') == (rule is not None), 'owner disposition')
        if rule is not None:
            require(isinstance(rule, dict), 'decision rule')
            if rule.get('kind') == 'minimum_count':
                require(set(rule) == {'kind', 'minimum'} and type(rule['minimum']) is int
                        and rule['minimum'] > 0, 'minimum count')
            else:
                require(set(rule) == {'kind', 'limit', 'positive_se'} and rule['kind'] in
                        ('relative_se', 'absolute_se') and type(rule['limit']) in (int, float)
                        and isfinite(rule['limit']) and rule['limit'] >= 0
                        and type(rule['positive_se']) is bool, 'precision rule')
        identity = v9.key(row, SCOPE)
        require(identity not in index, 'duplicate decision')
        index[identity] = row
    return index


def read_v9_decisions(path: Path, *, calibration_sha256: str) -> dict:
    decisions = read_json(path)
    require(decisions.get('calibration_sha256') == calibration_sha256, 'calibration pin')
    _decision_index(decisions)
    return decisions


def validate_calibration_decisions(decisions: dict, calibration: dict) -> None:
    index = _decision_index(decisions)
    require(calibration.get('schema') == 'stage13-v9-v1'
            and set(calibration.get('reconciliation', {})) == {'acs', 'cps'}
            and set(calibration.get('publications', {})) == {'acs', 'cps'}
            and all(r.get('discrepancies') == [] for r in calibration['reconciliation'].values()),
            'calibration reconciliation')
    native = [v9.key(s, SCOPE) for s in calibration['scopes'] if s['frame'] == 'native']
    require(all(s['frame'] in ('native', 'sector_major') for s in calibration['scopes']),
            'unexpected calibration frame')
    require(len(native) == len(index) and set(native) == index.keys(), 'decision inventory')
    for row in index.values():
        require(calibration['publications'][row['source']] ==
                {k: row[k] for k in ('run_id', 'sha256')}, 'decision publication')


def shortfall_reasons(row, rule):
    reasons = []
    if row['denominator_n_unweighted'] == 0 or row.get('denominator_mass') == 0:
        reasons.append('zero_eligible_denominator')
    if rule is None:
        return reasons
    if rule['kind'] == 'minimum_count':
        if row['n_unweighted'] < rule['minimum']:
            reasons.append('below_adopted_count')
        return reasons
    se, value = row['se'], row['value']
    if se is None:
        reasons.append('missing_required_se')
    elif ((rule['positive_se'] and se <= 0)
          or (rule['kind'] == 'absolute_se' and se > rule['limit'])
          or (rule['kind'] == 'relative_se' and
              (value is None or value <= 0 or se / value > rule['limit']))):
        reasons.append('outside_adopted_precision')
    return reasons


def historical_rule(product, measure):
    if product.product_id in COMMUTE:
        return 'stage28-commuting', 'adopted', {'kind': 'minimum_count', 'minimum': 32}
    if product.product_id in MIGRATION:
        return 'stage28-secondary-migration', 'secondary_only', PUBLISHED_PRECISION
    if product.product_id in FORWARD and measure == 'forward_share':
        return 'stage28-forward-share', 'adopted', PUBLISHED_PRECISION
    return 'stage28-deferred', 'deferred', None


def concrete(row):
    return (row['record_kind'] != 'denominator_status'
            and all(row.get(k) for k in ('unit_a_type', 'unit_a', 'unit_b_type', 'unit_b'))
            and not (row['measure'] == 'share'
                     and row['unit_b'] == f"feature:{row['unit_b_type']}:distribution"))


def _metadata_registry(metadata):
    from embedding_data.acs_code_mapping import scheme_for
    from embedding_data.acs_target_projection import _allocation_relations
    from embedding_data.acs_target_units import observed_unit, puma_unit

    require(metadata.get('sample_id') == 'us2024c' and sorted(metadata['component_years']) ==
            list(range(2020, 2025)), 'five-year sample or component roster')
    schemes = scheme_for('five_year', 'us2024c', 2024, 2024)
    registry = {}
    paths = metadata['registry_paths']
    for row in v9.ordered_rows(pl.scan_parquet(paths['acs_code_lookup']).select(
            'system', 'source_scheme', 'code_lookup_id', 'canonical_scalar_node_id',
            'canonical_finest_candidates')):
        axis = {'naics': 'industry', 'soc': 'occupation'}[row['system']]
        if row['source_scheme'] != schemes[axis + '_delivered_scheme']:
            continue
        key = observed_unit(row['system'], row['code_lookup_id'])
        registry[key] = sorted(row['canonical_finest_candidates'])
        if node := row['canonical_scalar_node_id']:
            kind = 'soc_detailed' if row['system'] == 'soc' else 'naics_national_industry'
            registry[kind, node] = [node]
    areas = pl.scan_parquet(paths['acs_area_lookup']).filter(
        (pl.col('sample_id') == 'us2024c') & (pl.col('profile') == 'acs/five_year')
        & (pl.col('release_year') == 2024) & pl.col('component_year').is_in(range(2020, 2025))
        & (pl.col('puma_vintage') == 2020) & (pl.col('area_status') == 'applicable'))
    areas = areas.select('role', 'area_type', 'state_fips', 'area_code').unique()
    for row in v9.ordered_rows(areas):
        typed = puma_unit(row['area_type'], row['state_fips'], row['area_code'])
        registry[(*typed, row['role'])] = []
    if any(product.view.startswith('allocated') for product in stage9.PRODUCTS):
        require({'puma_county_factors', 'county_reference'} <= paths.keys(),
                'missing workplace allocation registry')
        relations = _allocation_relations(pl.read_parquet(paths['puma_county_factors']),
                                          pl.read_parquet(paths['county_reference']))
        workplaces = [typed[1] for typed in registry
                      if typed[0] == 'work_migration_puma' and typed[-1] == 'workplace']
        reachable = relations.filter(pl.col('origin_workplace_unit').is_in(workplaces),
                                     pl.col('factor') > 0)
        for row in v9.ordered_rows(reachable.select('county_node_id', 'cbsa_type', 'cbsa_id')
                                   .unique()):
            registry['county', row['county_node_id']] = []
            if row['cbsa_type'] == 'metropolitan':
                registry['cbsa', row['cbsa_id']] = []
    return registry


def _total_weight_evidence(metadata, product_id):
    evidence = metadata.get('annual_average_weights', {}).get(product_id)
    if evidence is not None:
        require(isinstance(evidence, dict) and set(evidence) == {
            'reference', 'all_components', 'recent_components', 'annual_core'}
            and all(isinstance(v, str) and v.strip() for v in evidence.values()),
            'incomplete comparable weight interpretation')
    return evidence


def _availability(scope, fields, feature, weight_evidence=None):
    from embedding_data.acs_area_references import ROLE_COLUMNS
    from embedding_data.acs_target_rules import required_flags

    if scope['measure'] == 'annual_average_total' and weight_evidence is None:
        return 'inapplicable_total_weight_interpretation'
    family = scope['family']
    base, policy = scope['universe'].rsplit(':', 1)
    needed = {'EMPSTATD', 'PERWT', 'MULTYEAR', *[f'REPWTP{i}' for i in range(1, 81)]}
    if base == 'private_wage_salary':
        needed.add('CLASSWKRD')
    if family == 'worker_profile':
        if feature is None or feature['availability'] != 'documented':
            return 'unavailable_measurement'
        field = feature['source_field']
        needed.add(field)
        industry = scope['unit_a_type'] == 'acs_industry_category'
        needed.update(('IND', 'INDNAICS') if industry else ('OCC', 'OCCSOC'))
        if field == 'INCWAGE_CPIU_2010':
            needed.add('INCWAGE')
        if policy == 'strict':
            needed.update(('QEMPSTAT', 'QIND' if industry else 'QOCC'))
            needed.update(feature['applicable_flags'])
            if base == 'private_wage_salary':
                needed.add('QCLASSWK')
    else:
        needed.update(('IND', 'INDNAICS', 'OCC', 'OCCSOC'))
        roles = {'staffing_pattern': (), 'area_mix': ('workplace',),
                 'commuting_flow': ('residence', 'workplace'),
                 'migration_flow': ('migration', 'residence')}[family]
        if family in ('area_mix', 'commuting_flow'):
            needed.add('TRANWORK')
        if family == 'migration_flow':
            needed.add('MIGRATE1')
        for role in roles:
            needed.update(ROLE_COLUMNS[role][:2])
        if policy == 'strict':
            needed.update(required_flags(family, base))
    return 'unavailable_measurement' if needed - fields else None


def _candidates(row, side, registry, units):
    typed = row[side + '_type'], row[side]
    if typed not in units:
        return None
    if units[typed] == 'profile_feature':
        return []
    if typed[0] in ('residence_puma', 'work_migration_puma'):
        role = ('residence' if typed[0] == 'residence_puma' else
                'migration' if row['family'] == 'migration_flow' else 'workplace')
        return registry.get((*typed, role))
    return registry.get(typed)


def _inventory(scope, run, decision):
    reference, disposition, rule = decision
    return {**scope, 'annual_run_id': run.run_id, 'annual_sha256': run.pin,
            'decision_id': reference, 'disposition': disposition, 'rule': rule,
            'coverage': Counter(), 'denominator_evidence': []}


def _evaluate(rows, receipt, unavailable, registry, units, admitted):
    coverage = receipt['coverage']
    receipt['applicability'] = unavailable or 'applicable'
    for row in v9.ordered_rows(rows):
        require(row.get('scope_matches', True), 'annual product scope')
        if not unavailable:
            require((row['value'] is not None) == (row['point_status'] == 'defined'),
                    'annual point and support differ')
        coverage['annual_statistics'] += 1
        if not concrete(row):
            coverage['nonconcrete_denominator'] += 1
            receipt['denominator_evidence'].append({k: row[k] for k in
                ('unit_a_type', 'unit_a', 'unit_b_type', 'unit_b', *SUPPORT)})
            continue
        if unavailable:
            coverage[unavailable] += 1
            continue
        a = _candidates(row, 'unit_a', registry, units)
        b = _candidates(row, 'unit_b', registry, units)
        if a is None or b is None:
            coverage['incompatible_endpoint'] += 1
            continue
        reasons = shortfall_reasons(row, receipt['rule'])
        if not reasons:
            coverage['no_adopted_rule' if receipt['rule'] is None else 'within_rule'] += 1
            continue
        coverage['admitted'] += 1
        evidence = {k: receipt[k] for k in ('annual_run_id', 'annual_sha256', 'product_id',
                                             'view', 'frame', 'decision_id', 'disposition')}
        admitted.append({**evidence, **row, 'flags': row['flags'] or [], 'reasons': reasons,
                         'unit_a_candidates': a, 'unit_b_candidates': b})
    receipt['denominator_evidence'].sort(key=lambda r: (r['unit_a_type'], r['unit_a']))


def _with_targets(support, targets):
    projected = targets.select(*STAT, 'value', 'se', pl.col('flags').alias('target_flags'))
    joined = support.join(projected, on=STAT, how='left', validate='m:1')
    flags = (pl.coalesce('target_flags', 'flags') if 'flags' in support.collect_schema() else
             pl.col('target_flags'))
    return joined.with_columns(flags.alias('flags')).drop('target_flags')


def _units(path):
    return {(a, b): kind for a, b, kind in
            pl.read_parquet(path, columns=['unit_type', 'unit', 'kind']).iter_rows()}


def _unavailable_product(local, receipt, reason):
    cells = local.filter(record_kind='cell').select(
        pl.len().alias('n'), pl.col('scope_matches').fill_null(False).all().alias('valid')
    ).collect(engine='streaming').row(0, named=True)
    require(cells['valid'], 'annual product scope')
    receipt['coverage'].update(annual_statistics=cells['n'])
    receipt['coverage'][reason] += cells['n']
    statuses = local.filter(pl.col('record_kind') != 'cell')
    _evaluate(statuses, receipt, reason, {}, {}, [])


def _stage9(run, metadata, fields, registry, admitted):
    units = _units(run.members['target_units.parquet'])
    support = pl.scan_parquet(run.members['target_support.parquet']).filter(
        pl.col('component_year') == 0)
    scopes = []
    for product in stage9.PRODUCTS:
        scope = dict(source='acs', family=product.family, view=product.view, frame=None,
                     product_id=product.product_id, sample_set=product.sample_set,
                     universe=f'{product.base_universe}:{product.evidence_policy}',
                     vintage=product.vintage)
        name = ('allocated_area_mix' if product.view.startswith('allocated') else product.view)
        axis_a, axis_b = stage9._endpoint_types(product)
        for measure in stage9.MEASURES:
            identity = {**scope, 'measure': measure}
            receipt = _inventory({**identity, 'unit_a_type': axis_a, 'unit_b_type': axis_b},
                                 run, historical_rule(product, measure))
            filt = {k: v for k, v in identity.items() if k in STAT}
            local = support.filter(product_id=product.product_id, measure=measure)
            scope_matches = pl.all_horizontal(pl.col(k).eq(v) for k, v in
                                               {**filt, 'view': product.view,
                                                'pool_divisor': product.pool_divisor}.items())
            scope_matches &= (pl.col('unit_a_type') == axis_a) & (
                (pl.col('unit_b_type') == axis_b)
                | ((pl.col('record_kind') == 'denominator_status') & pl.col('unit_b').is_null()
                   & pl.col('unit_b_type').is_null()))
            local = local.select(*STAT, *SUPPORT, 'flags', 'record_kind',
                                 scope_matches.alias('scope_matches'))
            weights = None
            if measure == 'annual_average_total':
                weights = _total_weight_evidence(metadata, product.product_id)
                receipt['annual_average_weights'] = weights
            unavailable = _availability(identity, fields, None, weights)
            if unavailable:
                _unavailable_product(local, receipt, unavailable)
            else:
                targets = pl.scan_parquet(run.members[f'targets_{name}.parquet'])
                stored = targets.filter(**filt, unit_a_type=axis_a, unit_b_type=axis_b)
                _evaluate(_with_targets(local, stored), receipt, None, registry, units, admitted)
            if product.product_id in MIGRATION:
                receipt['nationwide_headline'] = 'deferred'
            scopes.append(receipt)
    return sorted(scopes, key=lambda s: (s['product_id'], s['measure']))


def _stage12(run, index, fields, registry, admitted):
    support = v9.scan(run.members['support.parquet'], 'support').filter(component='pool')
    targets = v9.scan(run.members['targets.parquet'], 'targets')
    units = _units(run.members['units.parquet'])
    features = {r['feature']: r for r in v9.ordered_rows(v9.scan(run.members['features.parquet'],
                                                                   'features'))}
    actual = support.select(SCOPE).unique().collect().to_dicts()
    expected = {k for k, row in index.items() if row['source'] == 'acs'}
    require({v9.key(r, SCOPE) for r in actual} == expected, 'ACS decision inventory')
    receipts = []
    for scope in sorted(actual, key=lambda r: v9.key(r, SCOPE)):
        row = index[v9.key(scope, SCOPE)]
        require(scope['source'] == 'acs' and scope['family'] == 'worker_profile'
                and scope['frame'] == 'native' and (row['run_id'], row['sha256']) ==
                (run.run_id, run.pin), 'ACS decision publication')
        receipt = _inventory({**scope, 'product_id': None, 'view': None}, run,
                             (row['decision_id'], row['disposition'], row['rule']))
        receipt.update(evidence_sha256=row['evidence_sha256'], reason=row['reason'])
        local = support.filter(**scope).select(*STAT, *SUPPORT, 'record_kind')
        stored = targets.filter(**{k: v for k, v in scope.items() if k in STAT})
        _evaluate(_with_targets(local, stored), receipt,
                  _availability(scope, fields, features.get(scope['unit_b_type'])),
                  registry, units, admitted)
        receipts.append(receipt)
    return receipts


def _other_dispositions():
    # specs/findings/v9-ita-naics-minimum-counts.md §1 and Stage 29 findings §1.
    records = []
    for family, run, count, period in (
            ('ita_co_ownership', 'ita_establishment', 'n_unweighted', '2023-2025'),
            ('ita_area_mix', 'ita_area', 'n_unweighted', '2023'),
            ('ita_text_pairs', 'ita_establishment', 'n_headline_records', '2023-2025')):
        records.append(dict(source='ita', family=family, period=period, minimum=1,
                            count_field=count,
                            decision_id='v9-ita-naics-minimum-counts#1-decision',
                            required_flag='flag_headline' if family == 'ita_text_pairs' else None,
                            annual_run_id=APPROVED[run][0], annual_sha256=APPROVED[run][1]))
    for flow in ('monthly_ee', 'monthly_ue', 'asec_retro'):
        for policy in (('sensitivity',) if flow == 'asec_retro' else ('strict', 'sensitivity')):
            for axis in ('industry', 'occupation'):
                records.append(dict(source='cps', family=flow, policy=policy, axis=axis,
                                    disposition='descriptive', rule=None,
                                    decision_id='stage29#1-decision',
                                    verified_replay='stage11_cps_job_flows_20261124_r1_replay',
                                    replay_sha256=(
                                        'ded7bdf9db63ba2087d1baf617e903e51'
                                        'e4fd1d98b7e832818c8003a93814dbe'),
                                    annual_run_id=APPROVED['cps_flows'][0],
                                    annual_sha256=APPROVED['cps_flows'][1]))
    return records


def select_comparators(annual: tuple[PinnedRun, PinnedRun], decisions: dict,
                       metadata: dict) -> tuple[pl.DataFrame, dict]:
    stage9_run, profiles = annual
    require(stage9_run.key == 'acs_r5' and profiles.key == 'acs_profiles' and profiles.whole,
            'annual comparator sources')
    for run in annual:
        require((run.run_id, run.pin) == APPROVED[run.key], 'unapproved annual publication')
    index = _decision_index(decisions)
    registry = _metadata_registry(metadata)
    fields = {v['name'] for v in metadata['ddi']['variables']}
    admitted = []
    scopes = _stage9(stage9_run, metadata, fields, registry, admitted)
    scopes.extend(_stage12(profiles, index, fields, registry, admitted))
    ledger = pl.DataFrame(admitted, schema=LEDGER).sort('annual_run_id', 'product_id', *STAT)
    require(ledger.select('annual_run_id', 'product_id', *STAT).n_unique() == ledger.height,
            'duplicate annual statistic')
    return ledger, {'schema': 'stage13-r32-applicability-v1', 'sample_id': 'us2024c',
                    'calibration_sha256': decisions['calibration_sha256'], 'scopes': scopes,
                    'historical': _other_dispositions(),
                    'stage12_native_decisions': [index[k] for k in sorted(index)],
                    'shared_staffing': {'frame': 'sector_major', 'disposition': 'descriptive',
                                        'rule': None, 'sources': ['acs', 'cps']}}
