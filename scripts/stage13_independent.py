'''Independent numerical checks for the Stage 13 ACS comparator.'''

import gzip
import json
import shutil
from collections import defaultdict
from decimal import Decimal
from itertools import groupby
from math import fsum, sqrt

import polars as pl
import stage9_independent_estimates as annual
import stage12_independent_estimates as profile_audit

from embedding_data import stage13_acs_source as source_inputs
from embedding_data.acs_area_references import ROLE_COLUMNS
from embedding_data.acs_target_rules import FLAG_VALUES
from embedding_data.acs_target_units import SELECTED_NODE_FRAMES, observed_unit, puma_unit
from embedding_data.worker_profile_rules import FLAG_CODES

def paired_sdr(full, recent):
    '''Return the common-ID differences, undefined draw IDs and their ACS SDR error.'''
    if len(full) != 81 or len(recent) != 81:
        raise ValueError('expected a point and 80 common ACS draws')
    differences = [
        a - b if a is not None and b is not None else None
        for a, b in zip(full, recent, strict=True)
    ]
    point, *draws = differences
    missing = [i for i, draw in enumerate(draws, start=1) if draw is None]
    if missing or point is None:
        return differences, missing, None
    return differences, missing, sqrt(fsum((draw - point) ** 2 for draw in draws) / 20)


def shortfalls(row, rule):
    '''Evaluate a pooled annual support row against its adopted rule.'''
    reasons = []
    if 0 in (row['denominator_mass'], row['denominator_n_unweighted']):
        reasons.append('zero_eligible_denominator')
    if rule is None:
        return reasons
    kind = rule['kind']
    if kind == 'minimum_count':
        if row['n_unweighted'] < rule['minimum']:
            reasons.append('below_adopted_count')
        return reasons
    se = row['se']
    if se is None:
        reasons.append('missing_required_se')
        return reasons
    if kind == 'absolute_se':
        precision = se
    elif kind == 'relative_se':
        point = row['value']
        precision = se / point if point is not None and point > 0 else float('inf')
    else:
        raise ValueError('unknown precision rule')
    if precision > rule['limit'] or (rule['positive_se'] and se <= 0):
        reasons.append('outside_adopted_precision')
    return reasons


STAT = annual.STAT[1:]
KEY = ['annual_run_id', 'product_id', *STAT]
SCOPE = [
    'source',
    'family',
    'frame',
    'sample_set',
    'vintage',
    'universe',
    'unit_a_type',
    'unit_b_type',
    'measure',
]
SUPPORT = [
    'pool_divisor',
    'n_unweighted',
    'denominator_n_unweighted',
    'cell_weight_sum_exact',
    'denominator_weight_sum_exact',
    'cell_mass',
    'denominator_mass',
    'point_status',
    'point_reason',
    'se_status',
    'se_reason',
]
ROLES = {
    'staffing_pattern': (),
    'commuting_flow': ('workplace', 'residence'),
    'area_mix': ('workplace',),
    'migration_flow': ('migration', 'residence'),
}


def rows(frame):
    for batch in frame.collect_batches(engine='streaming', chunk_size=2048, maintain_order=True):
        yield from batch.iter_rows(named=True)


def historical(product, measure):
    precision = dict(kind='relative_se', limit=0.30, positive_se=True)
    family = product['family']
    if product['evidence_policy'] == 'strict':
        if family == 'commuting_flow':
            return 'stage28-commuting', 'adopted', dict(kind='minimum_count', minimum=32)
        if family == 'migration_flow' and product['years'] == [2024]:
            return 'stage28-secondary-migration', 'secondary_only', precision
        if (
            product['base_universe'] == 'civilian_employed'
            and measure == 'forward_share'
            and product['view'] in ('observed', 'canonical')
            and family in ('staffing_pattern', 'area_mix')
            and (product['view'], product['dimension']) != ('canonical', 'industry')
        ):
            return 'stage28-forward-share', 'adopted', precision
    return 'stage28-deferred', 'deferred', None


def scope_fields(product, scope, feature):
    base, policy = scope['universe'].split(':')
    needed = {*annual.WEIGHTS, 'MULTYEAR', 'EMPSTATD'}
    if base == 'private_wage_salary':
        needed.add('CLASSWKRD')
    if product:
        needed.update(['IND', 'INDNAICS', 'OCC', 'OCCSOC'])
        family = product['family']
        if family == 'migration_flow':
            needed.add('MIGRATE1')
        if family in ('area_mix', 'commuting_flow'):
            needed.add('TRANWORK')
        for role in ROLES[family]:
            needed.update(ROLE_COLUMNS[role][:2])
        if policy == 'strict':
            needed.update(annual.required_flags(product))
    else:
        if feature is None or feature['availability'] != 'documented':
            return None
        industry = scope['unit_a_type'] == 'acs_industry_category'
        needed.update(('IND', 'INDNAICS') if industry else ('OCC', 'OCCSOC'))
        needed.add(feature['source_field'])
        if feature['source_field'] == 'INCWAGE_CPIU_2010':
            needed.add('INCWAGE')
        if policy == 'strict':
            needed.update(
                ('QEMPSTAT', 'QIND' if industry else 'QOCC', *feature['applicable_flags'])
            )
            if base == 'private_wage_salary':
                needed.add('QCLASSWK')
    return needed


def workplace_links(paths):
    '''Verify county closure, including micropolitan and unassigned metro residuals.'''
    factors = pl.read_parquet(paths['puma_county_factors']).filter(area_type='work_migration')
    counties = pl.read_parquet(
        paths['county_reference'], columns=['county_id', 'cbsa_id', 'cbsa_type']
    )
    if factors.select(pl.struct('factor_key', 'county_node_id').is_duplicated().any()).item():
        raise ValueError('duplicate workplace county contribution')
    factor = pl.col('factor')
    if factors.filter(factor.is_null() | ~factor.is_finite() | ~factor.is_between(0, 1)).height:
        raise ValueError('invalid workplace allocation factor')
    counties = counties.with_columns(pl.lit(True).alias('_county_known'))
    linked = factors.join(
        counties, left_on='county_node_id', right_on='county_id', how='left', validate='m:1'
    )
    if (
        linked['_county_known'].null_count()
        or linked.filter(
            ~pl.col('cbsa_type').is_in(['metropolitan', 'micropolitan'])
            | (pl.col('cbsa_type').is_null() != pl.col('cbsa_id').is_null())
        ).height
    ):
        raise ValueError('invalid workplace county membership')
    metro = (pl.col('cbsa_type') == 'metropolitan').fill_null(False)
    closure = linked.group_by('factor_key').agg(
        factor.filter(metro).sum().alias('metro'), factor.filter(~metro).sum().alias('residual')
    )
    if closure.filter((pl.col('metro') + pl.col('residual') - 1).abs() > 1e-12).height:
        raise ValueError('workplace metro and residual factor closure')
    return linked.lazy().filter(factor > 0)


def endpoint_registry(paths):
    registry = {}
    for r in rows(pl.scan_parquet(paths['acs_code_lookup'])):
        if r['source_scheme'] != {'naics': 'naics2022', 'soc': 'soc2018'}[r['system']]:
            continue
        key = observed_unit(r['system'], r['code_lookup_id'])
        registry[(*key, '')] = sorted(r['canonical_finest_candidates'])
        if node := r['canonical_scalar_node_id']:
            kind = 'soc_detailed' if r['system'] == 'soc' else 'naics_national_industry'
            registry[kind, node, ''] = [node]
    areas = (
        pl.scan_parquet(paths['acs_area_lookup'])
        .filter(
            sample_id='us2024c',
            profile='acs/five_year',
            area_status='applicable',
            puma_vintage=2020,
            release_year=2024,
        )
        .filter(pl.col('component_year').is_between(2020, 2024))
    )
    workplaces = set()
    for r in rows(
        areas.select('area_type', 'area_code', 'state_fips', 'role', 'factor_key').unique()
    ):
        registry[(*puma_unit(r['area_type'], r['state_fips'], r['area_code']), r['role'])] = []
        if r['role'] == 'workplace':
            workplaces.add(r['factor_key'])
    linked = (
        workplace_links(paths)
        .filter(pl.col('factor_key').is_in(workplaces))
        .select('county_node_id', 'cbsa_id', 'cbsa_type')
        .unique()
    )
    for r in rows(linked):
        registry['county', r['county_node_id'], ''] = []
        if r['cbsa_type'] == 'metropolitan':
            registry['cbsa', r['cbsa_id'], ''] = []
    return registry


def endpoints(row, units, registry):
    result = {}
    for side in ('unit_a', 'unit_b'):
        kind, label = row[side + '_type'], row[side]
        if (kind, label) not in units:
            return None
        role = ''
        if kind == 'residence_puma':
            role = 'residence'
        if kind == 'work_migration_puma':
            role = 'migration' if row['family'] == 'migration_flow' else 'workplace'
        candidates = (
            [] if units[kind, label] == 'profile_feature' else registry.get((kind, label, role))
        )
        if candidates is None:
            return None
        result[side + '_candidates'] = candidates
    return result


def selected_rows(run, decisions, metadata, registry):
    profile = run.key == 'acs_profiles'
    units_path = run.members['units.parquet' if profile else 'target_units.parquet']
    units = {
        (k, u): v
        for k, u, v in pl.read_parquet(
            units_path, columns=['unit_type', 'unit', 'kind']
        ).iter_rows()
    }
    available = {v['name'] for v in metadata['ddi']['variables']}
    if profile:
        support = pl.scan_parquet(run.members['support.parquet']).filter(component='pool')
        features = {
            r['feature']: r for r in rows(pl.scan_parquet(run.members['features.parquet']))
        }
        scopes = {
            tuple(r[k] for k in SCOPE): r for r in decisions['scopes'] if r['source'] == 'acs'
        }
        actual = set(support.select(SCOPE).unique().collect().iter_rows())
        if actual != scopes.keys():
            raise ValueError('ACS native decision inventory')
        targets = pl.scan_parquet(run.members['targets.parquet'])
        for identity, dec in scopes.items():
            scope = dict(zip(SCOPE, identity, strict=True))
            if (
                dec['run_id'] != run.run_id
                or dec['sha256'] != run.pin
                or scope['frame'] != 'native'
            ):
                raise ValueError('decision publication identity')
            fields = scope_fields(None, scope, features.get(scope['unit_b_type']))
            if fields is None or fields - available:
                continue
            filtered = targets.filter(**{k: v for k, v in scope.items() if k in STAT})
            yield from admitted(
                run, support.filter(**scope), filtered, units, registry, None, None, 'native', dec
            )
    else:
        support = pl.scan_parquet(run.members['target_support.parquet']).filter(component_year=0)
        products = annual.products()
        actual = set(support.select('product_id').unique().collect()['product_id'])
        if actual - {p['product_id'] for p in products}:
            raise ValueError('unknown annual support product')
        for p in products:
            table = p['view'] if not p['view'].startswith('allocated') else 'allocated_area_mix'
            targets = pl.scan_parquet(run.members['targets_' + table + '.parquet'])
            for measure in ('annual_average_total', 'forward_share'):
                scope = dict(
                    universe=p['base_universe'] + ':' + p['evidence_policy'],
                    family=p['family'],
                    sample_set=p['sample_set'],
                    vintage=p['vintage'],
                    measure=measure,
                    source='acs',
                )
                canonical = p['view'] == 'canonical'
                industry = 'naics_national_industry' if canonical else 'acs_industry_category'
                occupation = 'soc_detailed' if canonical else 'acs_occupation_category'
                area = {'allocated_county': 'county', 'allocated_msa': 'cbsa'}.get(
                    p['view'], 'work_migration_puma'
                )
                endpoints = {
                    'staffing_pattern': (industry, occupation),
                    'area_mix': (area, industry if p['dimension'] == 'industry' else occupation),
                    'migration_flow': ('work_migration_puma', 'residence_puma'),
                    'commuting_flow': ('residence_puma', 'work_migration_puma'),
                }[p['family']]
                a, b = endpoints
                subset = support.filter(product_id=p['product_id'], measure=measure)
                valid = pl.all_horizontal(
                    pl.col(k) == v
                    for k, v in {
                        **scope,
                        'view': p['view'],
                        'pool_divisor': p['pool_divisor'],
                        'unit_a_type': a,
                    }.items()
                )
                valid &= (pl.col('unit_b_type') == b) | (
                    (pl.col('record_kind') == 'denominator_status')
                    & pl.col('unit_b_type').is_null()
                    & pl.col('unit_b').is_null()
                )
                if (
                    subset.filter(~valid.fill_null(False))
                    .limit(1)
                    .collect(engine='streaming')
                    .height
                ):
                    raise ValueError('annual support physical scope')
                if measure == 'annual_average_total':
                    evidence = metadata.get('annual_average_weights', {}).get(p['product_id'])
                    if evidence is None:
                        continue
                    if set(evidence) != {
                        'reference',
                        'all_components',
                        'recent_components',
                        'annual_core',
                    } or not all(isinstance(v, str) and v.strip() for v in evidence.values()):
                        raise ValueError('annual-average weight evidence')
                if scope_fields(p, scope, None) - available:
                    continue
                decision, disposition, rule = historical(p, measure)
                dec = dict(decision_id=decision, disposition=disposition, rule=rule)
                yield from admitted(
                    run,
                    subset,
                    targets.filter(**scope, unit_a_type=a, unit_b_type=b),
                    units,
                    registry,
                    p['product_id'],
                    p['view'],
                    None,
                    dec,
                )


def admitted(run, support, targets, units, registry, product_id, view, frame, decision):
    fields = [*STAT, *SUPPORT, 'record_kind']
    if 'flags' in support.collect_schema():
        fields.append('flags')
    points = targets.select(*STAT, 'value', 'se', pl.col('flags').alias('_target_flags'))
    duplicate = (
        points.group_by(STAT).len().filter(pl.col('len') > 1).limit(1).collect(engine='streaming')
    )
    if duplicate.height:
        raise ValueError('duplicate annual point key')
    missing = points.select(STAT).join(support.select(STAT), on=STAT, how='anti').limit(1)
    if missing.collect(engine='streaming').height:
        raise ValueError('annual point lacks support')
    joined = support.select(fields).join(points, on=STAT, how='left')
    for r in rows(joined):
        if (r['value'] is not None) != (r['point_status'] == 'defined'):
            raise ValueError('annual target and support disagree')
        if r['record_kind'] == 'denominator_status' or not all(r[k] for k in annual.PAIR):
            continue
        if (
            r['measure'] == 'share'
            and r['unit_b'] == 'feature:' + r['unit_b_type'] + ':distribution'
        ):
            continue
        reasons = shortfalls(r, decision['rule'])
        if not reasons:
            continue
        candidates = endpoints(r, units, registry)
        if candidates is not None:
            flags = r['_target_flags'] if r['_target_flags'] is not None else r.get('flags')
            yield {
                **{k: r[k] for k in (*STAT, *SUPPORT, 'value', 'se')},
                **candidates,
                'flags': flags or [],
                'annual_run_id': run.run_id,
                'annual_sha256': run.pin,
                'product_id': product_id,
                'view': view,
                'frame': frame,
                'reasons': reasons,
                'decision_id': decision['decision_id'],
                'disposition': decision['disposition'],
            }


def verify_prefix(original, companion, record):
    source = pl.scan_parquet(original)
    target = pl.scan_parquet(companion)
    schema = source.collect_schema()
    observed = target.collect_schema()
    if (
        list(observed.items())[: len(schema)] != list(schema.items())
        or observed['source_row'] != pl.UInt64
    ):
        raise ValueError('companion source prefix or ordinal schema')
    annotated = target.select(*schema.names(), 'source_row', 'source_parquet_sha256')
    position = 0
    for a, b in annual.aligned_batches(
        iter(source.collect_batches(chunk_size=4096)),
        iter(annotated.collect_batches(chunk_size=4096)),
    ):
        end = position + a.height
        if (
            not a.equals(b.select(schema.names()))
            or not b['source_row'].equals(pl.int_range(position, end, dtype=pl.UInt64, eager=True))
            or b['source_parquet_sha256'].null_count()
            or not (b['source_parquet_sha256'] == record['sha256']).all()
        ):
            raise ValueError('companion positional values, ordinals or source hash')
        position = end
    if position != record['rows']:
        raise ValueError('companion selected source row count')
    return position


def aligned(root, runs, work, identities):
    _, mapping, delivery, counts, paths = source_inputs._selection(
        root, runs['ipums'], runs['mapping'], observations=True, identities=identities
    )
    companion = mapping.members[source_inputs.COMPANION]
    original = delivery.parquet
    n = verify_prefix(original, companion, delivery.parquet_record)
    annual.io.stage8.source_identity(mapping.inputs['sources']['acs/five_year'], companion)
    categories = annual.delivered_categories(delivery.xml)
    expected = {
        v['name']: {c['value']: c['label'] for c in v['categories']}
        for v in delivery.ddi['variables']
    }
    if categories != expected:
        raise ValueError('lexical DDI differs')
    csv = work / 'lexical.csv'
    with gzip.open(delivery.csv_gz, 'rb') as src, csv.open('xb') as dest:
        shutil.copyfileobj(src, dest)
    raw = pl.scan_csv(csv, infer_schema=False, null_values='')
    schema = pl.read_parquet_schema(original)
    if raw.collect_schema().names() != schema.names():
        raise ValueError('lexical source schema')
    regex = r'^-?[0-9]+(?:\.[0-9]+)?$'
    width, digits, total = 0, 0, 0
    for lex, stored in annual.aligned_batches(
        iter(raw.collect_batches(chunk_size=4096)),
        iter(pl.scan_parquet(original).collect_batches(chunk_size=4096)),
    ):
        if not lex.select(pl.col(k).cast(t) for k, t in schema.items()).equals(stored):
            raise ValueError('lexical and original positions differ')
        weights = lex.select(annual.WEIGHTS).unpivot().get_column('value')
        if (
            weights.has_nulls()
            or not weights.str.contains(regex).all()
            or (lex['PERWT'].cast(pl.Float64) < 0).any()
        ):
            raise ValueError('invalid lexical estimator weight')
        width = max(width, weights.str.extract(r'\.([0-9]+)$', 1).str.len_chars().max() or 0)
        digits = max(digits, weights.str.extract(r'^-?([0-9]+)', 1).str.len_chars().max())
        total += lex.height
    if total != n or width + digits > 38:
        raise ValueError('lexical row count or decimal range')
    companion_frame = pl.scan_parquet(companion)
    actual = companion_frame.group_by('MULTYEAR').len().collect()
    if dict(actual.iter_rows()) != dict(counts.select('multyear', 'rows').iter_rows()):
        raise ValueError('five-year component counts')
    combined = pl.concat(
        [
            companion_frame.select(pl.exclude(annual.WEIGHTS)),
            raw.select(pl.col(w).cast(pl.Decimal(38, width)) for w in annual.WEIGHTS),
        ],
        how='horizontal',
    )
    path = work / 'aligned.parquet'
    names = {
        'acs_sample_id',
        *annual.WEIGHTS,
        *annual.QFIELDS,
        'YEAR',
        'SAMPLE',
        'MULTYEAR',
        'MIGRATE1',
        'MIGPLAC1',
        'EMPSTATD',
        'CLASSWKRD',
        'TRANWORK',
        'PWSTATE2',
        'INDNAICS',
        'OCCSOC',
        'INCWAGE',
        *profile_audit.FEATURES['acs'],
        *(f for flags in profile_audit.FEATURES['acs'].values() for f in flags),
        *(
            f'{axis}_{field}'
            for axis in ('industry', 'occupation')
            for field in ('code_lookup_id', 'canonical_scalar_node_id')
        ),
        *(
            f'{role}_{field}'
            for role in ('migration', 'workplace', 'residence')
            for field in ('state_fips', 'area_code', 'area_status', 'factor_key')
        ),
    }
    projected = [k for k, t in combined.collect_schema().items() if k in names or t == pl.Boolean]
    combined.select(projected).sink_parquet(path, row_group_size=4096, engine='streaming')
    return pl.scan_parquet(path), categories


def native_facts(source, product, categories, metadata, origins, work):
    core = (source, source.collect_schema(), categories, None, None)
    base, codes, usable = annual.semantic_frame(core)
    family = product['family']
    left, right = {
        'commuting_flow': ('residence', 'workplace'),
        'migration_flow': ('migration', 'residence'),
        'area_mix': ('workplace', product['dimension']),
        'staffing_pattern': ('industry', 'occupation'),
    }[family]
    dims = [d for d in (left, right) if d in ('industry', 'occupation')]
    roles = ROLES[family]
    tests = [
        pl.col('acs_sample_id') == 'us2024c',
        pl.col('MULTYEAR').is_between(2020, 2024),
        codes('EMPSTATD', ['10', '12']),
        *(usable[d] for d in dims),
    ]
    if product['base_universe'] == 'private_wage_salary':
        tests.append(codes('CLASSWKRD', ['22', '23']))
    for role in roles:
        tests.extend(
            [pl.col(role + '_unit').is_not_null(), pl.col(role + '_area_status') == 'applicable']
        )
    if family in ('area_mix', 'commuting_flow'):
        tests.extend([codes('EMPSTATD', ['10']), codes('TRANWORK', list(annual.TRANSPORT))])
    if family == 'migration_flow':
        tests.append(codes('MIGRATE1', ['2', '3']))
    required = annual.required_flags(product)
    if product['evidence_policy'] == 'strict':
        tests.extend(pl.col('_q_' + q) == 'nonallocation' for q in required)
        recodes = ['flag_source_industry_recoded'] if 'industry' in dims else []
        recodes.extend(role + '_flag_source_geography_recoded' for role in roles)
        tests.extend(~pl.col(k).fill_null(False) for k in recodes)
    flags = [
        pl.lit('size_gate_pending'),
        *(pl.lit(r + '_puma_specific_evidence_unavailable') for r in roles),
    ]
    flags.extend(
        pl.when(pl.col(k)).then(pl.lit(k))
        for k, t in source.collect_schema().items()
        if t == pl.Boolean
    )
    for q in required:
        status = pl.col('_q_' + q)
        flags.append(
            pl.when(status.is_in(['allocated', 'edited_failed_edit', 'unavailable'])).then(
                pl.concat_str(pl.lit('source_evidence_' + q + '_'), status)
            )
        )
    members = base.filter(*tests).with_columns(
        unit_a=pl.col(left + '_unit'),
        unit_b=pl.col(right + '_unit'),
        _flags=pl.concat_list(flags).list.drop_nulls().list.unique().list.sort(),
    )
    view = product['view']
    coverage = None
    if view == 'canonical':
        nodes = {}
        for dim in dims:
            kind = {'industry': 'naics_national_industry', 'occupation': 'soc_detailed'}[dim]
            system, vintage, level = SELECTED_NODE_FRAMES[kind]
            nodes[dim] = (
                pl.read_parquet(metadata['node_paths'][system])
                .filter(system=system, vintage=vintage, level=level)['node_id']
                .to_list()
            )
        if product['family'] == 'staffing_pattern':
            members = members.filter(
                pl.col('industry_canonical_scalar_node_id').is_in(nodes['industry'])
            ).with_columns(unit_a=pl.col('industry_canonical_scalar_node_id'))
        members = members.filter(pl.col('unit_a').is_in(origins))
        coverage = members.group_by('unit_a', 'MULTYEAR').agg(
            pl.len().alias('n'), pl.col('PERWT').sum().alias('mass')
        )
        members = members.filter(
            annual.canonical_filter(members, dims, product, nodes)
        ).with_columns(unit_b=pl.col(dims[-1] + '_canonical_scalar_node_id'))
    if view.startswith('allocated'):
        paths = metadata['registry_paths']
        links = workplace_links(paths)
        county = view == 'allocated_county'
        if not county:
            links = links.filter(cbsa_type='metropolitan')
        links = links.select(
            'factor_key',
            'factor',
            pl.col('county_node_id' if county else 'cbsa_id').alias('destination'),
        )
        # Combine a workplace's multiple county paths to the same metro before counting its people.
        links = (
            links.filter(pl.col('destination').is_in(origins))
            .group_by('factor_key', 'destination')
            .agg(pl.col('factor').sum(), (pl.col('factor') < 1).any().alias('split'))
        )
        workplaces = links.select(pl.col('factor_key').alias('workplace_factor_key')).unique()
        native = (
            members.join(workplaces, on='workplace_factor_key', how='semi')
            .group_by('workplace_factor_key', 'unit_b', 'MULTYEAR')
            .agg(
                pl.len().cast(pl.UInt64).alias('persons'),
                pl.col('_flags')
                .list.explode(keep_nulls=False, empty_as_null=False)
                .unique()
                .sort(),
                *[pl.col(w).sum() for w in annual.WEIGHTS],
            )
        )
        members = native.join(
            links, left_on='workplace_factor_key', right_on='factor_key'
        ).with_columns(
            unit_a=pl.col('destination'),
            frac=pl.col('persons') * pl.col('factor'),
            _flags=pl.concat_list(
                '_flags',
                pl.lit(annual.ALLOCATION_FLAGS),
                pl.when(pl.col('split')).then(pl.lit('flag_fractional_split')),
            ).list.drop_nulls(),
            *[(pl.col(w).cast(pl.Float64) * pl.col('factor')).alias(w) for w in annual.WEIGHTS],
        )
    else:
        members = members.filter(pl.col('unit_a').is_in(origins)).with_columns(
            frac=pl.lit(0.0), persons=pl.lit(1, dtype=pl.UInt64)
        )
    path = work / 'facts.parquet'
    members.group_by('unit_a', 'unit_b', 'MULTYEAR').agg(
        pl.col('persons').sum().alias('n'),
        pl.col('frac').sum(),
        pl.col('_flags').list.explode(keep_nulls=False, empty_as_null=False).unique().sort(),
        *[pl.col(w).sum() for w in annual.WEIGHTS],
    ).sink_parquet(path, engine='streaming')
    if coverage is not None:
        coverage.sink_parquet(work / 'baseline.parquet', engine='streaming')
    return pl.scan_parquet(path)


def mass(n, d, value, reason, exact):
    return dict(
        estimate=value,
        reason=reason if value is None else None,
        cell_weight_sum_exact=str(n) if n is not None and exact else None,
        denominator_weight_sum_exact=str(d) if exact else None,
        cell_mass=float(n) if n is not None else None,
        denominator_mass=float(d),
    )


def summarize(row, years, data, baseline, *, profile=False):
    from math import fsum

    allocated = (row['view'] or '').startswith('allocated')
    canonical = row['view'] == 'canonical'
    quantile = row['measure'].startswith('quantile_')
    fields = (
        'native_coverage_n',
        'native_coverage_mass',
        'fractional_support_mass',
        'denominator_fractional_support_mass',
    )

    def empty():
        return dict(n=0, dn=0, w=[0] * 81, dw=[0] * 81, frac=0.0, dfrac=0.0)

    parts = defaultdict(empty)
    flags = {'size_gate_pending'}
    for year, part, used_flags in data.data:
        if year in years:
            parts[year] = part
            flags.update(used_flags)

    def extra(y):
        cov = [v for k, v in baseline.items() if k in (years if y is None else [y])]
        p = pooled if y is None else parts[y]
        return dict(
            zip(
                fields,
                (
                    sum(v[0] for v in cov) if canonical else None,
                    float(sum(v[1] for v in cov)) if canonical else None,
                    p['frac'] if allocated else None,
                    p['dfrac'] if allocated else None,
                ),
                strict=True,
            )
        )

    pooled = empty()
    for p in parts.values():
        for k in ('n', 'dn', 'frac', 'dfrac'):
            pooled[k] += p[k]
        for i in range(81):
            pooled['w'][i] += p['w'][i]
            pooled['dw'][i] += p['dw'][i]
    components = []
    for y in sorted(parts) if profile else years:
        p = parts[y]
        m = mass(p['w'][0], p['dw'][0], None, None, not allocated)
        components.append(
            dict(
                component_year=y,
                n_unweighted=p['n'],
                denominator_n_unweighted=p['dn'],
                **{k: v for k, v in m.items() if k not in ('estimate', 'reason')},
                **extra(y),
            )
        )
    values = [None] * 81
    if quantile:
        q = int(row['measure'].split('_')[-1])
        cumulative = [0] * 81
        for fact in data.ties(years):
            for i, w in enumerate(annual.WEIGHTS):
                v = fact[w]
                if v < 0:
                    flags.add('nonmonotone_signed_cdf')
                cumulative[i] += v
                total = pooled['dw'][i]
                if total > 0 and values[i] is None and 100 * cumulative[i] >= q * total:
                    values[i] = float(fact['unit_b'])
    series = []
    for i, (n, d) in enumerate(zip(pooled['w'], pooled['dw'], strict=True)):
        value = values[i] if quantile else float(n) / float(d) if d else None
        if row['measure'] == 'annual_average_total':
            value = float(n)
        series.append(
            mass(
                None if quantile and i else n,
                d,
                value,
                'nonpositive_total' if quantile else 'zero_denominator',
                not allocated,
            )
        )
    point = series[0]['estimate']
    missing = [i for i in range(1, 81) if series[i]['estimate'] is None]
    se = (
        None
        if point is None or missing
        else sqrt(fsum((r['estimate'] - point) ** 2 for r in series[1:]) / 20)
    )
    support = dict(
        **series[0],
        **extra(None),
        components=components,
        se=se,
        flags=sorted(flags),
        n_unweighted=pooled['n'],
        denominator_n_unweighted=pooled['dn'],
        requested_years=list(years),
        undefined_replicates=missing,
        cell_component_years=[r['component_year'] for r in components if r['n_unweighted']],
        component_years=[r['component_year'] for r in components if r['denominator_n_unweighted']],
        point_status='undefined' if point is None else 'defined',
        se_status='undefined' if se is None else 'defined',
        se_reason='undefined_point'
        if point is None
        else 'undefined_replicate'
        if missing
        else None,
    )
    return support, series


def profile_facts(source, row, categories, metadata, origins, work):
    axis = 'industry' if row['unit_a_type'] == 'acs_industry_category' else 'occupation'
    system, code = ('naics', 'INDNAICS') if axis == 'industry' else ('soc', 'OCCSOC')
    field = row['unit_b_type'].removeprefix('acs_').upper()
    base, policy = row['universe'].split(':')
    lookup = (
        pl.scan_parquet(metadata['registry_paths']['acs_code_lookup'])
        .filter(system=system)
        .select(
            pl.col('code_lookup_id').alias(axis + '_code_lookup_id'),
            (pl.col('mapping_status') == 'documented_special').alias(axis + '_special'),
            pl.concat_str(
                pl.lit('feature:' + row['unit_a_type'] + ':'), pl.col('code_lookup_id')
            ).alias(axis),
        )
    )
    key = axis + '_code_lookup_id'
    duplicate = (
        lookup.filter(pl.col(key).is_not_null()).group_by(key).len().filter(pl.col('len') > 1)
    )
    if duplicate.limit(1).collect(engine='streaming').height:
        raise ValueError('duplicate profile axis lookup key')
    frame = source.join(lookup, on=key).filter(
        pl.col(axis).is_in(origins), pl.col(code).cast(pl.String).str.strip_chars() != ''
    )
    if axis == 'industry' and policy == 'strict':
        frame = frame.filter(~pl.col('flag_source_industry_recoded').fill_null(False))
    required = [
        'QEMPSTAT',
        'QIND' if axis == 'industry' else 'QOCC',
        *profile_audit.FEATURES['acs'][field],
    ]
    if base == 'private_wage_salary':
        required.append('QCLASSWK')
    flags = []
    for name in required:
        if name in FLAG_CODES['acs/core']:
            mapping = {
                str(i): status for status, ids in FLAG_CODES['acs/core'][name].items() for i in ids
            }
        else:
            rule = {'QSEX': 'QOCC', 'QINCWAGE': 'QEMPSTAT'}.get(name, name)
            mapping = {str(i): v[1] for i, v in FLAG_VALUES[rule].items()}
        status = (
            pl.col(name)
            .cast(pl.Int64)
            .cast(pl.String)
            .replace_strict(mapping, default='unavailable', return_dtype=pl.String)
            if name in categories
            else pl.lit('unavailable')
        )
        flags.append(
            pl.when(status.is_in(['allocated', 'edited_failed_edit', 'unavailable'])).then(
                pl.concat_str(pl.lit('source_evidence_' + name + '_'), status)
            )
        )
    if axis == 'industry':
        flags.append(
            pl.when(pl.col('flag_source_industry_recoded')).then(
                pl.lit('flag_source_industry_recoded')
            )
        )
    # Raw INCWAGE supplies integer applicability codes. The released adjustment can
    # have fractional dollars and must keep its original precision at CDF crossings.
    applicability_field = 'INCWAGE' if field == 'INCWAGE_CPIU_2010' else field
    numeric = {applicability_field, 'EMPSTATD', 'CLASSWKRD', *required}
    frame = frame.with_columns(
        pl.col(k).cast(pl.Int64) for k in numeric if k in frame.collect_schema()
    )
    members = profile_audit.members(
        frame, dict(source='acs', ddi=categories), base, axis, policy, field
    )
    path = work / 'facts.parquet'
    members.with_columns(
        unit_a=pl.col('unit'), unit_b=pl.col('v'), _flags=pl.concat_list(flags).list.drop_nulls()
    ).group_by('unit_a', 'unit_b', 'MULTYEAR').agg(
        pl.len().alias('n'),
        pl.lit(0.0).alias('frac'),
        pl.col('_flags').list.explode(keep_nulls=False, empty_as_null=False).unique().sort(),
        *[pl.col(w).sum() for w in annual.WEIGHTS],
    ).sink_parquet(path, engine='streaming')
    return pl.scan_parquet(path)


class FactIndex:
    """Index one scope's cell and origin/year denominator vectors on disk."""

    def __init__(self, db, facts, *, profile, allocated):
        self.db = db
        self.profile = profile
        self.allocated = allocated
        db.execute(
            'CREATE TABLE facts (origin, endpoint, year, payload, '
            'PRIMARY KEY(origin, endpoint, year)) WITHOUT ROWID'
        )
        db.execute(
            'CREATE TABLE denoms (origin, year, payload, PRIMARY KEY(origin, year)) WITHOUT ROWID'
        )
        stored = facts.filter(pl.col('unit_b').is_not_null())
        self.db.executemany(
            'INSERT INTO facts VALUES (?,?,?,?)',
            ((r['unit_a'], str(r['unit_b']), r['MULTYEAR'], self.encode(r)) for r in rows(stored)),
        )
        # Null released values retain a component witness for profiles, with no eligible mass.
        keep = pl.col('unit_b').is_not_null()
        totals = facts.group_by('unit_a', 'MULTYEAR').agg(
            pl.col('n').filter(keep).sum(),
            pl.col('frac').filter(keep).sum(),
            pl.col('_flags')
            .filter(keep)
            .list.explode(keep_nulls=False, empty_as_null=False)
            .unique()
            .sort(),
            *[pl.col(w).filter(keep).sum() for w in annual.WEIGHTS],
        )
        self.db.executemany(
            'INSERT INTO denoms VALUES (?,?,?)',
            ((r['unit_a'], r['MULTYEAR'], self.encode(r)) for r in rows(totals)),
        )

    def encode(self, r):
        return json.dumps([r['n'], r['frac'], r['_flags'], *[str(r[w]) for w in annual.WEIGHTS]])

    def decode(self, payload):
        n, frac, flags, *weights = json.loads(payload)
        cast = float if self.allocated else Decimal
        return n, frac, flags, [cast(w) for w in weights]

    def slot(self, row):
        endpoint = (
            row['unit_b'].removeprefix('feature:' + row['unit_b_type'] + ':')
            if self.profile
            else row['unit_b']
        )
        return IndexedSlot(self, row['unit_a'], endpoint, row['measure'].startswith('quantile_'))


class IndexedSlot:
    def __init__(self, index, origin, endpoint, quantile):
        self.index = index
        self.origin = origin
        self.data = []
        cells = dict(
            index.db.execute(
                'SELECT year,payload FROM facts WHERE origin=? AND endpoint=?', (origin, endpoint)
            )
        )
        for year, payload in index.db.execute(
            'SELECT year,payload FROM denoms WHERE origin=?', (origin,)
        ):
            dn, dfrac, dflags, dw = index.decode(payload)
            if quantile:
                n, frac, flags, w = dn, dfrac, dflags, dw
            elif year in cells:
                n, frac, flags, w = index.decode(cells[year])
            else:
                n, frac, flags, w = 0, 0.0, [], [0] * 81
            self.data.append(
                (
                    year,
                    dict(n=n, dn=dn, frac=frac, dfrac=dfrac, w=w, dw=dw),
                    dflags if index.profile else flags,
                )
            )

    def ties(self, years):
        query = (
            'SELECT endpoint,payload FROM facts WHERE origin=? AND year BETWEEN ? AND ? '
            'ORDER BY CAST(endpoint AS REAL),endpoint,year'
        )
        result = self.index.db.execute(query, (self.origin, min(years), max(years)))
        for value, group in groupby(result, key=lambda pair: pair[0]):
            sums = [0] * 81
            for _, payload in group:
                for i, w in enumerate(self.index.decode(payload)[3]):
                    sums[i] += w
            yield {'unit_b': value, **dict(zip(annual.WEIGHTS, sums, strict=True))}
