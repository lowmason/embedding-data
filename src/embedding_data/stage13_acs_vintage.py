'''Measure 2022 ACS comparator applicability on authenticated aggregate frames.'''


import hashlib
from pathlib import Path

import polars as pl

from embedding_data import acs_target_contract as products
from embedding_data import acs_target_membership as membership
from embedding_data import acs_target_projection as projection
from embedding_data import acs_worker_profiles as profiles
from embedding_data import stage13_acs_panels as panels
from embedding_data import stage13_acs_source as source_pins
from embedding_data import stage13_inputs as pins
from embedding_data import target_io, worker_profile_rules
from embedding_data.acs_area_references import ROLE_COLUMNS
from embedding_data.acs_code_mapping import source_sample_mapping
from embedding_data.acs_mapping_contract import SourceInput
from embedding_data.acs_target_rules import read_rules, required_flags
from embedding_data.acs_target_units import observed_unit, puma_unit
from embedding_data.acs_target_weights import WEIGHT_NAMES
from embedding_data.stage13_v9 import SCOPE
from embedding_data.target_inputs import CODE_SCHEMAS

def classify_industry(row, sector_nodes):
    '''Classify a Stage 8 candidate set on its complete typed classification paths.'''
    candidates = row['canonical_finest_candidates']
    paths = row['canonical_candidate_paths']
    scalar = row['canonical_scalar_node_id']
    sectors = set()
    for _, path in zip(candidates, paths, strict=True):
        matches = sector_nodes.intersection(path)
        if len(matches) != 1:
            raise ValueError('candidate lacks a unique NAICS 2022 sector')
        sectors.update(matches)
    if scalar is not None and (len(paths) != 1 or paths[0][-1] != scalar):
        raise ValueError('reversible scalar differs from candidate path')
    sector = next(iter(sectors)) if len(sectors) == 1 else None
    if scalar:
        status = 'exact_reversible'
    elif sector:
        status = 'common_sector'
    else:
        status = 'cross_sector' if sectors else 'unmapped'
    return dict(status=status, sector_node_id=sector, candidates=candidates,
                candidate_paths=paths, scalar_node_id=scalar)


def _node_paths(root, upstream, identities):
    request, codes = upstream['request'], upstream['provenance']['codes']
    name, pin = codes['run_id'], codes['outputs_sha256']
    pins._record(dict(id=name, sha256=pin))
    if (name, pin) != (request['codes_run'], request['codes_outputs_sha256']):
        raise ValueError('Stage 8 codes lineage differs')
    inventory = target_io.relative_file(root, f'derived/codes/{name}/outputs.json')
    source_pins._remember(identities, inventory)
    raw = pins._RegularFile(inventory).read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('Stage 4 detached codes inventory pin')
    records = pins._object(raw)
    paths = {}
    for system, table in [('naics', 'naics_nodes'), ('soc', 'soc_nodes'), ('paths', 'code_paths')]:
        member = table + '.parquet'
        provenance = codes['tables'][table]
        if any(records[member][k] != provenance[k] for k in ('size', 'sha256')):
            raise ValueError('Stage 4 node provenance differs')
        path = target_io.relative_file(inventory.parent, member)
        identity = pins._bytes(path, records[member])
        identities[path] = identity
        pins._check_table(path, provenance, identity, CODE_SCHEMAS[table])
        paths[system] = path
    source_pins._unchanged(identities)
    return paths


def authenticated_node_paths(data_dir: Path, mapping: pins.PinnedRun) -> dict[str, Path]:
    '''Open canonical node registries transitively pinned by the selected Stage 8 run.'''
    identities = {}
    mapping = source_pins._members(data_dir, mapping, 'mapping', [], identities)
    paths = _node_paths(data_dir, mapping.inputs['selected_upstreams'], identities)
    return {k: paths[k] for k in ('naics', 'soc')}


PROFILE = 'acs/vintage'
SAMPLE = 'us2022a'
COMPANION = 'acs_vintage_canonical.parquet'
COMPONENT_LIMIT = dict(sample_id='us2024c', release_year=2024, component_year=2022,
                       reason='suppressed_migration_endpoint', source_state='988',
                       source_area='88888')


def _missing_reason(scope, missing):
    if (scope['family'] == 'migration_flow' and scope['universe'].endswith(':strict')
            and 'QMIGRAT1' in missing):
        return 'annual_missing_strict_migration_quality'
    return 'missing_delivered_field'


def _coverage(groups, codes):
    counts = {}
    for key, positions in groups.select('industry_code_lookup_id', 'positions').group_by(
            'industry_code_lookup_id').sum().iter_rows():
        status = codes[key]['status'] if key is not None else 'unmapped'
        bucket = counts.setdefault(status, dict(positions=0, typed_units=0))
        bucket['positions'] += positions
        bucket['typed_units'] += int(key is not None)
    return dict(positions=sum(c['positions'] for c in counts.values()),
                typed_units=sum(c['typed_units'] for c in counts.values()), by_status=counts)


def _selected(root, ipums, mapping, identities):
    ipums = source_pins._members(root, ipums, 'ipums', [source_pins.COUNTS], identities)
    registries = [name + '.parquet' for name in source_pins.REGISTRIES]
    mapping = source_pins._members(root, mapping, 'mapping', [COMPANION, *registries], identities)
    pins.validate_lineage({'ipums': ipums, 'mapping': mapping})
    parent = ipums.inputs['deliveries'][PROFILE]
    source_pins._remember(identities, target_io.relative_file(root, 'raw/manifest.jsonl'),
                          *(target_io.relative_file(root / 'raw', c['path'])
                            for c in parent['raw_citations'] if not c['path'].endswith('.gz')))
    delivery = pins.open_delivery(root, ipums, PROFILE, data_members=False)
    if mapping.inputs['sources'][PROFILE] != {
        'profile': PROFILE, **{key: parent[key] for key in (
            'delivery_id', 'parquet', 'parquet_record', 'raw_citations', 'definition', 'ddi')}
    }:
        raise ValueError('Stage 8 annual delivery lineage differs')
    path = mapping.members[COMPANION]
    source = SourceInput(PROFILE, delivery.delivery_id, path, delivery.parquet_record,
                         delivery.raw_citations, delivery.definition, delivery.ddi)
    samples = source_sample_mapping(source)
    counts = pl.read_parquet(ipums.members[source_pins.COUNTS]).filter(extract_key=PROFILE)
    expected = ('acs', 'vintage', 2022, None, '202201', None, SAMPLE, '2022 ACS')
    keys = ['source', 'set_name', 'year', 'month', 'sample', 'multyear', 'sample_id',
            'sample_label']
    n = delivery.parquet_record['rows']
    if (counts.select(keys).rows() != [expected] or counts['rows'].to_list() != [n] or n <= 0
            or samples != {'202201': SAMPLE}):
        raise ValueError('Stage 7 annual sample counts or DDI identity')
    frame = pl.scan_parquet(path)
    same = dict(acs_profile=PROFILE, acs_sample_id=SAMPLE, acs_release_year=2022,
                acs_component_year=2022, industry_delivered_scheme='naics2017',
                occupation_delivered_scheme='soc2018', YEAR=2022,
                source_parquet_sha256=delivery.parquet_record['sha256'])
    identity = pl.all_horizontal(*(pl.col(k).eq(v) for k, v in same.items()),
                                 pl.col('SAMPLE').cast(pl.String).eq('202201'))
    checks = frame.select(pl.len(), identity.fill_null(False).all().alias('identity'),
                          (pl.col('source_row') == pl.int_range(pl.len())).fill_null(False)
                          .all().alias('ordinal'))
    if checks.collect(engine='streaming').row(0) != (n, True, True):
        raise ValueError('Stage 8 annual companion identity, ordinals or positions')
    upstream = mapping.inputs['selected_upstreams']
    return (source, frame, counts, mapping, _node_paths(root, upstream, identities),
            source_pins._county_reference(root, upstream, identities))


def _units(codes, areas):
    records = [(*observed_unit(system, key), 'observed_code', key, [])
               for system, key in codes.select('system', 'code_lookup_id').iter_rows()]
    locations = areas.filter(area_status='applicable', puma_vintage=2020).select(
        'area_type', 'state_fips', 'area_code', 'factor_key').unique()
    records.extend((*puma_unit(t, s, c), 'native_area', None, [key])
                   for t, s, c, key in locations.iter_rows())
    return pl.DataFrame(records, orient='row', schema={
        'unit_type': pl.String, 'unit': pl.String, 'kind': pl.String,
        'code_code_lookup_id': pl.String, 'factor_keys': pl.List(pl.String)})


def _profile_rules(variables, field, necessary):
    '''Check the domains consumed by this scope against the annual profile rules.'''
    delivery = 'acs/core'
    domains = worker_profile_rules.DOMAIN_DIGESTS[delivery]
    evidence = {name: worker_profile_rules._evidence(variables[name], domains[name])
                for name in sorted(domains.keys() & necessary)}
    flags = {}
    for name, item in evidence.items():
        if name.startswith('Q'):
            statuses = worker_profile_rules._flag_map(delivery, name, item['categories'])
            flags[name] = {**item, 'statuses': statuses}
    required = worker_profile_rules.FEATURES[delivery][field][0]
    spec = {**evidence[field], 'flags': required,
            'sentinels': {str(k): v for k, v in
                          worker_profile_rules.SENTINELS[delivery].get(field, {}).items()},
            'applicability_field': 'INCWAGE' if field == 'INCWAGE_CPIU_2010' else field}
    if field == 'INCWAGE_CPIU_2010':
        spec['applicability_range'] = [0, 9_999_999]
    return dict(fields={field: spec}, flags=flags)


def _profile_members(frame, rules, axis, base, policy, field):
    flags = []
    for name, domain in rules['flags'].items():
        statuses = {c: profiles.flag_status(rules, name, c)
                    for c in {*domain['statuses'], *domain.get('categories', {})}}
        raw = pl.col(name).cast(pl.String) if name in frame.collect_schema() else pl.lit(None)
        flags.append(raw.cast(pl.String).replace_strict(
            statuses, default='unavailable', return_dtype=pl.String).alias(name))
    frame = frame.with_columns(*flags, period=pl.lit('2022'),
                               **{axis + '_mapping': pl.col(axis + '_mapping_status')})
    if axis == 'industry' and policy == 'strict':
        frame = frame.filter(~pl.col('flag_source_industry_recoded').fill_null(False))
    members, _ = profiles._membership(frame, rules, axis, base, policy, field)
    return members.filter(reason='selected')


def _group(frame, dimensions, roles, *, released_category=False):
    keys = [d + '_code_lookup_id' for d in dimensions] + [r + '_unit' for r in roles]
    if released_category:
        keys.append('released_value')
    return frame.group_by(keys).agg(pl.len().cast(pl.UInt64).alias('positions')).collect(
        engine='streaming')


def _frame_summary(groups, dimensions, codes, view, policy, areas, *, common_sector=False):
    '''Project grouped native endpoints and count each contributing position once.'''
    rows = groups
    reasons = []
    if view in ('allocated_county', 'allocated_msa'):
        rows = rows.filter(pl.col('workplace_unit').is_in(list(areas[view])))
        reasons.append('population_allocation_positive_membership_only')
    if 'industry' in dimensions:
        if common_sector:
            projected = {k: r['sector_node_id'] for k, r in codes.items() if r['sector_node_id']}
        elif view != 'canonical':
            projected = {}
            reasons.append('different_native_industry_frame')
        elif policy == 'strict':
            projected = {}
            reasons.append('strict_canonical_excludes_vintage_crosswalk')
        else:
            projected = {k: r['scalar_node_id'] for k, r in codes.items()
                         if r['status'] == 'exact_reversible'}
            reasons.append('reversible_scalar_required')
        rows = rows.filter(pl.col('industry_code_lookup_id').is_in(list(projected))).with_columns(
            pl.col('industry_code_lookup_id').replace_strict(
                projected, default=None, return_dtype=pl.String))
    if view == 'canonical' and 'occupation' in dimensions:
        detailed = areas['detail']
        rows = rows.filter(pl.col('occupation_code_lookup_id').is_in(list(detailed))).with_columns(
            pl.col('occupation_code_lookup_id').replace_strict(
                detailed, default=None, return_dtype=pl.String))
        reasons.append('supported_detailed_soc_required')
    positions = rows['positions'].sum()
    endpoints = rows.drop('positions')
    if view in ('allocated_county', 'allocated_msa'):
        schema = {'workplace_unit': pl.String, 'targets': pl.List(pl.String)}
        locations = pl.DataFrame(list(areas[view].items()), orient='row', schema=schema)
        endpoints = endpoints.join(locations, on='workplace_unit').drop('workplace_unit').explode(
            'targets', empty_as_null=False)
    return dict(disposition='applicable' if positions else 'inapplicable',
                reasons=reasons or ['compatible_native_endpoints' if positions else 'no_support'],
                contributing_positions=positions, typed_endpoint_groups=endpoints.n_unique())


def _assess(scope, context, cache):
    fields, frame, rules, variables, codes, areas = context
    base, policy = scope['universe'].split(':')
    family, view = scope['family'], scope['view']
    needed = {'EMPSTATD', *WEIGHT_NAMES}
    if base == 'private_wage_salary':
        needed.add('CLASSWKRD')
    if family == 'worker_profile':
        if scope['frame'] != 'native' or scope['product_id'] is not None or view is not None:
            raise ValueError('unsupported worker profile frame')
        axis = {'acs_industry_category': 'industry', 'acs_occupation_category': 'occupation'}[
            scope['unit_a_type']]
        field = scope['unit_b_type'].removeprefix('acs_').upper()
        dimensions, roles = [axis], []
        needed.update([field, profiles.AXES[axis][1]])
        flags = worker_profile_rules.FEATURES['acs/core'][field][0]
        if field == 'INCWAGE_CPIU_2010':
            needed.add('INCWAGE')
        if policy == 'strict':
            needed.update(['QEMPSTAT', profiles.AXES[axis][2], *flags])
            if base == 'private_wage_salary':
                needed.add('QCLASSWK')
        signature = (family, axis, base, policy, field)
    else:
        product = next(p for p in products.PRODUCTS if p.product_id == scope['product_id'])
        dimensions, roles = membership.FAMILY_INPUTS[family, product.dimension]
        endpoint_types = scope['unit_a_type'], scope['unit_b_type']
        if ((family, view, base, policy, scope['sample_set'], scope['vintage']) != (
                product.family, product.view, product.base_universe, product.evidence_policy,
                product.sample_set, product.vintage)
                or products._endpoint_types(product) != endpoint_types
                or scope['measure'] not in products.MEASURES):
            raise ValueError('annual product identity differs')
        if policy == 'strict':
            needed.update(required_flags(family, base))
        for dimension in dimensions:
            needed.update(('IND', 'INDNAICS') if dimension == 'industry' else ('OCC', 'OCCSOC'))
        for role in roles:
            needed.update(ROLE_COLUMNS[role][:2])
        if 'workplace' in roles:
            needed.add('TRANWORK')
        if 'migration' in roles:
            needed.add('MIGRATE1')
        signature = (family, product.dimension, base, policy)
    missing = needed - fields
    if missing:
        return dict(disposition='inapplicable', reasons=[_missing_reason(scope, missing)],
                    missing_fields=sorted(missing), contributing_positions=None)
    if signature not in cache:
        if family == 'worker_profile':
            try:
                profile_rules = _profile_rules(variables, field, needed)
            except ValueError as error:
                return dict(disposition='inapplicable', reasons=['incompatible_profile_ddi'],
                            ddi_evidence=str(error), contributing_positions=None)
            members = _profile_members(frame, profile_rules, axis, base, policy, field)
        else:
            members = panels._native_members(frame, product, rules)
        categorical = family == 'worker_profile' and field not in profiles.QUANTILES
        cache[signature] = _group(members, dimensions, roles, released_category=categorical)
    groups = cache[signature]
    result = _frame_summary(groups, dimensions, codes, view, policy, areas)
    result['eligible_positions'] = groups['positions'].sum()
    if 'industry' in dimensions:
        result['common_naics2022_sector'] = {
            **_coverage(groups, codes),
            **_frame_summary(groups, dimensions, codes, view, policy, areas, common_sector=True)}
    return result


def vintage_dispositions(data_dir: Path, ipums: pins.PinnedRun, mapping: pins.PinnedRun,
                         annual_products: dict) -> dict:
    '''Assess the annual inventory using grouped eligible positions, without fitting estimators.'''
    if (annual_products.get('schema') != 'stage13-r32-applicability-v1'
            or not isinstance(annual_products.get('scopes'), list)):
        raise ValueError('expected annual scope receipt')
    identities = {}
    source, frame, counts, selected, nodes, county = _selected(
        data_dir, ipums, mapping, identities)
    paths = selected.members
    codes = pl.read_parquet(paths['acs_code_lookup.parquet'])
    areas = pl.read_parquet(paths['acs_area_lookup.parquet']).filter(
        profile=PROFILE, sample_id=SAMPLE, release_year=2022, component_year=2022)
    naics = pl.read_parquet(nodes['naics']).filter(system='naics', vintage=2022)
    sectors = set(naics.filter(level='sector')['node_id'])
    leaves = dict(naics.filter(level='national_industry').select('code', 'node_id').iter_rows())
    paths_by_node = dict(pl.read_parquet(nodes['paths']).select('node_id', 'path').iter_rows())
    industries = {}
    for row in codes.filter(system='naics', native_vintage=2017).iter_rows(named=True):
        classification = classify_industry(row, sectors)
        for code, path in zip(classification['candidates'], classification['candidate_paths'],
                              strict=True):
            if leaves.get(code) != path[-1] or paths_by_node.get(path[-1]) != path:
                raise ValueError('candidate path differs from selected Stage 4 registry')
        industries[row['code_lookup_id']] = classification
    detail = pl.read_parquet(nodes['soc']).filter(system='soc', vintage=2018, level='detailed')
    relations = projection._allocation_relations(
        pl.read_parquet(paths['puma_county_factors.parquet']), pl.read_parquet(county)
    ).filter(pl.col('factor') > 0)
    reach = {'detail': dict(codes.filter(system='soc').join(
        detail, left_on='canonical_scalar_node_id', right_on='node_id', how='semi'
    ).select('code_lookup_id', 'canonical_scalar_node_id').iter_rows())}
    for view in ('allocated_county', 'allocated_msa'):
        relevant = relations
        if view == 'allocated_msa':
            relevant = relevant.filter(cbsa_type='metropolitan')
        target = 'county_node_id' if view == 'allocated_county' else 'cbsa_id'
        reach[view] = dict(relevant.group_by('origin_workplace_unit').agg(
            pl.col(target).unique().sort()).collect().iter_rows())
    variables = {v['name']: v for v in source.ddi['variables']}
    fields = variables.keys() & set(frame.collect_schema())
    rules = read_rules(source)
    if fields.intersection(WEIGHT_NAMES) != set(WEIGHT_NAMES):
        raise ValueError('incomplete annual point or signed replicate weight evidence')
    original = frame.with_columns(MULTYEAR=pl.col('acs_component_year'))
    members = panels._with_evidence(original, rules, _units(codes, areas))
    context = fields, members, rules, variables, industries, reach
    scopes, cache = [], {}
    for request in annual_products['scopes']:
        scope = {k: request[k] for k in [*SCOPE, 'product_id', 'view', 'annual_run_id',
                                          'annual_sha256', 'decision_id']}
        for name in ('disposition', 'rule', 'evidence_sha256'):
            if name in request:
                scope['annual_' + name] = request[name]
        if scope['source'] != 'acs':
            raise ValueError('non-ACS annual scope')
        scopes.append({**scope, **_assess(scope, context, cache)})
    groups = _group(frame, ['industry'], [])
    coverage = _coverage(groups, industries)
    positions = dict(groups.iter_rows())
    registry = [dict(unit_type='acs_industry_category', code_lookup_id=k, **r,
                     positions=positions.get(k, 0))
                for k, r in sorted(industries.items())]
    puma_roles = {}
    for role in ('residence', 'workplace', 'migration'):
        key, status = role + '_area_lookup_id', role + '_area_status'
        rows = frame.group_by(key, status).agg(pl.len().alias('positions')).collect()
        puma_roles[role] = dict(positions=rows['positions'].sum(), vintage=2020,
                                by_status=rows.group_by(status).agg(
                                    pl.col('positions').sum(), pl.col(key).drop_nulls().n_unique()
                                    .alias('typed_units')).sort(status).to_dicts())
    soc_groups = _group(frame, ['occupation'], [])
    soc_rows = soc_groups.join(codes.filter(system='soc', native_vintage=2018),
                               left_on='occupation_code_lookup_id', right_on='code_lookup_id',
                               how='left', validate='m:1')
    soc_rows = soc_rows.with_columns(pl.when(pl.col('mapping_status') == 'documented_special')
        .then(pl.lit('documented_special')).when(pl.col('native_vintage').is_null())
        .then(pl.lit('unmapped'))
        .when(pl.col('occupation_code_lookup_id').is_in(list(reach['detail'])))
        .then(pl.lit('supported_detail')).otherwise(pl.lit('native_category')).alias('status'))
    soc = dict(positions=soc_rows['positions'].sum(), by_status=soc_rows.group_by('status').agg(
        pl.col('positions').sum(), pl.col('occupation_code_lookup_id').drop_nulls().n_unique()
        .alias('typed_units')).sort('status').to_dicts())
    source_pins._unchanged(identities)
    return dict(schema='stage13-vintage-v1', sample_id=SAMPLE, response_year=2022,
                period_interpretation='A comparison combines period and classification changes.',
                ipums_run_id=ipums.run_id, ipums_sha256=ipums.pin, mapping_run_id=mapping.run_id,
                mapping_sha256=mapping.pin, companion=selected.records[COMPANION],
                delivery_id=source.delivery_id, source_sha256=source.parquet_record['sha256'],
                raw_citations=source.raw_citations, sample_counts=counts.to_dicts(),
                weights=dict(divisor=1, point='PERWT', signed_replicates=80,
                             delivered_fields=sorted(fields.intersection(WEIGHT_NAMES))),
                naics2017_units=registry, industry_coverage=coverage, soc2018=soc,
                puma_roles=puma_roles, allocations=dict(
                    factor_basis='2020 population', county_frame='2025 inventory',
                    metropolitan_frame='July 2023 delineation', crosswalk_weights_applied=False,
                    interpretation='Positive memberships deduplicate each contributing position.'),
                codes_lineage={k: selected.inputs['selected_upstreams']['provenance']['codes'][k]
                               for k in ('run_id', 'outputs_sha256')},
                component_limitation=COMPONENT_LIMIT.copy(), scopes=scopes)
