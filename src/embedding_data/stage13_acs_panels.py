'''Matched estimates from the delivered five-year ACS and its recent components.'''

import json
from contextlib import ExitStack, closing
from dataclasses import replace
from itertools import batched, groupby
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import acs_target_estimation as native
from embedding_data import acs_target_membership as membership
from embedding_data import acs_target_projection as projection
from embedding_data import acs_worker_profiles as profiles
from embedding_data import worker_profile_estimation as estimation
from embedding_data.acs_mapping_companions import _join as join_registry
from embedding_data.acs_target_contract import PRODUCTS, observed_counterpart
from embedding_data.acs_target_estimation import replicate_se
from embedding_data.acs_target_rules import required_flags
from embedding_data.acs_target_units import observed_unit, puma_unit
from embedding_data.stage13_selection import LEDGER, STAT, _total_weight_evidence
from embedding_data.stage13_v9 import ordered_rows
from embedding_data.worker_profile_rules import DOMAIN_DIGESTS

KEY = ['annual_run_id', 'product_id', *STAT]
IDS = range(1, 81)
YEARS = tuple(range(2020, 2025))
EXTRA_SUPPORT = {
    'native_coverage_n': pl.UInt64,
    'native_coverage_mass': pl.Float64,
    'fractional_support_mass': pl.Float64,
    'denominator_fractional_support_mass': pl.Float64,
}
PARTS = pl.List(
    pl.Struct(
        {
            'component_year': pl.UInt16,
            'n_unweighted': pl.UInt64,
            'cell_weight_sum_exact': pl.String,
            'cell_mass': pl.Float64,
            'denominator_n_unweighted': pl.UInt64,
            'denominator_weight_sum_exact': pl.String,
            'denominator_mass': pl.Float64,
            **EXTRA_SUPPORT,
        }
    )
)
SUPPORT = {
    **EXTRA_SUPPORT,
    'cell_component_years': pl.List(pl.UInt16),
    'estimate': pl.Float64,
    'se': pl.Float64,
    'reason': pl.String,
    'point_status': pl.String,
    'se_status': pl.String,
    'se_reason': pl.String,
    'undefined_replicates': pl.List(pl.UInt16),
    'requested_years': pl.List(pl.UInt16),
    'component_years': pl.List(pl.UInt16),
    'components': PARTS,
    'flags': pl.List(pl.String),
    'n_unweighted': pl.UInt64,
    'denominator_n_unweighted': pl.UInt64,
    'cell_weight_sum_exact': pl.String,
    'denominator_weight_sum_exact': pl.String,
    'cell_mass': pl.Float64,
    'denominator_mass': pl.Float64,
}
REP = {
    k: SUPPORT[k]
    for k in (
        'estimate',
        'reason',
        'cell_weight_sum_exact',
        'denominator_weight_sum_exact',
        'cell_mass',
        'denominator_mass',
    )
}
COMMON = {'sample_id': pl.String, 'paired_difference': pl.Float64}
COMPARISON = {
    **LEDGER,
    **COMMON,
    'full': pl.Struct(SUPPORT),
    'recent': pl.Struct(SUPPORT),
    'paired_se': pl.Float64,
    'undefined_paired_replicates': pl.List(pl.UInt16),
    'paired_reason': pl.String,
    'no_additional_component_support': pl.Boolean,
}
REPLICATES = {
    **{k: LEDGER[k] for k in KEY},
    **COMMON,
    'replicate': pl.UInt16,
    'full': pl.Struct(REP),
    'recent': pl.Struct(REP),
    'paired_reason': pl.String,
}


def _paired(full, recent):
    differences = [
        None if a is None or b is None else a - b for a, b in zip(full, recent, strict=True)
    ]
    undefined = [i for i in IDS if differences[i] is None]
    se = None if differences[0] is None else replicate_se(differences[0], tuple(differences[1:]))
    return differences, se, undefined


def _mass(numerator, denominator, estimate, reason, *, exact=True):
    return dict(
        estimate=estimate,
        reason=reason if estimate is None else None,
        cell_weight_sum_exact=str(numerator) if exact and numerator is not None else None,
        denominator_weight_sum_exact=str(denominator) if exact else None,
        cell_mass=float(numerator) if numerator is not None else None,
        denominator_mass=float(denominator),
    )


def _component(year, n, numerator, dn, denominator, exact=True):
    return dict(
        component_year=int(year),
        n_unweighted=n,
        denominator_n_unweighted=dn,
        **{
            k: v
            for k, v in _mass(numerator, denominator, None, '', exact=exact).items()
            if k not in ('reason', 'estimate')
        },
    )


def _support(series, components, flags, years):
    point, *replicates = series
    values = tuple(r['estimate'] for r in replicates)
    missing = [i for i, v in enumerate(values, 1) if v is None]
    se = None if point['estimate'] is None else replicate_se(point['estimate'], values)
    used = sorted(r['component_year'] for r in components if r['denominator_n_unweighted'])
    return {
        **point,
        'components': components,
        'cell_component_years': sorted(
            r['component_year'] for r in components if r['n_unweighted']
        ),
        'flags': sorted(flags),
        'component_years': used,
        'requested_years': list(years),
        'se': se,
        'undefined_replicates': missing,
        'se_reason': (
            'undefined_point'
            if point['estimate'] is None
            else 'undefined_replicate'
            if missing
            else None
        ),
        'se_status': 'undefined' if se is None else 'defined',
        'point_status': 'undefined' if point['estimate'] is None else 'defined',
        'n_unweighted': sum(r['n_unweighted'] for r in components),
        'denominator_n_unweighted': sum(r['denominator_n_unweighted'] for r in components),
    }


def _profile(source, rows, metadata, years, scratch):
    '''Estimate a feature for selected origins, retaining their complete eligible distributions.'''
    head = rows.head(1).collect().row(0, named=True)
    axis = {'acs_industry_category': 'industry', 'acs_occupation_category': 'occupation'}[
        head['unit_a_type']
    ]
    base, policy = head['universe'].split(':')
    feature = head['unit_b_type']
    field = feature.removeprefix('acs_').upper()
    rules = metadata.get('profile_rules') or profiles.feature_rules('acs/core', metadata['ddi'])
    codes = pl.read_parquet(metadata['registry_paths']['acs_code_lookup']).filter(
        system=profiles.AXES[axis][0]
    )
    lookup = codes.select(
        pl.col('code_lookup_id').alias(axis + '_code_lookup_id'),
        pl.col('mapping_status').alias(axis + '_mapping'),
    ).with_columns(
        pl.Series(
            axis + '_unit',
            [
                observed_unit(s, k)[1]
                for s, k in codes.select('system', 'code_lookup_id').iter_rows()
            ],
            dtype=pl.String,
        )
    )
    origins = rows.select('unit_a').unique()
    # The selected-origin semi join also excludes every unmatched lookup (null unit).
    domain = join_registry(
        source.drop(axis + '_unit', strict=False), lookup, [axis + '_code_lookup_id']
    ).join(
        origins.rename({'unit_a': axis + '_unit'}),
        on=axis + '_unit',
        how='semi',
        maintain_order='left',
    )
    schema = domain.collect_schema()
    expressions = []
    for name, flag in rules['flags'].items():
        statuses = {
            code: profiles.flag_status(rules, name, code)
            for code in {*flag['statuses'], *flag.get('categories', {})}
        }
        raw = pl.col(name).cast(pl.String) if name in schema else pl.lit(None, dtype=pl.String)
        expressions.append(
            raw.replace_strict(statuses, default='unavailable', return_dtype=pl.String).alias(name)
        )
    domain = domain.with_columns(*expressions, period=pl.col('MULTYEAR').cast(pl.String))
    if axis == 'industry' and policy == 'strict':
        domain = domain.filter(~pl.col('flag_source_industry_recoded').fill_null(False))
    members, required = profiles._membership(domain, rules, axis, base, policy, field)
    flags = {}
    for name in required:
        for status in ('allocated', 'edited_failed_edit', 'unavailable'):
            flags['source_evidence_' + name + '_' + status] = pl.col(name) == status
    if axis == 'industry':
        flags['flag_source_industry_recoded'] = pl.col('flag_source_industry_recoded')
    # Materialize normalized eligibility once, then obtain both flags and distributions from disk.
    members = members.filter(population='usable_axis').select(
        'unit_a',
        'component',
        pl.when(pl.col('reason') == 'selected').then(pl.col('released_value')).alias('value'),
        pl.col('PERWT').alias('point'),
        *[pl.col(f'REPWTP{i}').alias(f'rep_{i}') for i in IDS],
        *[
            (predicate & (pl.col('reason') == 'selected')).alias(name)
            for name, predicate in flags.items()
        ],
    )
    path = scratch / 'members.parquet'
    members.sink_parquet(path, engine='streaming')
    members = pl.scan_parquet(path)
    observed = members.group_by('unit_a').agg(pl.col(k).any() for k in flags).collect()
    present = {row['unit_a']: [k for k in flags if row[k]] for row in observed.to_dicts()}
    with closing(estimation.disk_store(scratch / 'distributions.sqlite')) as db:
        db.execute(
            'CREATE TABLE results (unit, endpoint, measure, series, '
            'PRIMARY KEY(unit,endpoint,measure)) WITHOUT ROWID'
        )
        db.execute('CREATE TABLE witnesses (unit PRIMARY KEY, series) WITHOUT ROWID')
        db.execute(
            'CREATE TABLE wanted (unit, endpoint, measure, '
            'PRIMARY KEY(unit,endpoint,measure)) WITHOUT ROWID'
        )
        db.executemany(
            'INSERT INTO wanted VALUES(?,?,?)',
            (
                (r['unit_a'], r['unit_b'], r['measure'])
                for r in ordered_rows(rows.select('unit_a', 'unit_b', 'measure').unique())
            ),
        )

        def emit(out, key, meta, design, parts, series):
            unit, endpoint, measure = key
            payload = json.dumps((parts, series), allow_nan=False)
            db.execute('INSERT OR IGNORE INTO witnesses VALUES(?,?)', (unit, payload))
            db.execute(
                'INSERT INTO results SELECT unit,endpoint,measure,? FROM wanted '
                'WHERE unit=? AND endpoint=? AND measure=?',
                (payload, unit, 'feature:' + feature + ':' + endpoint, measure),
            )

        kind = 'quantile' if field in profiles.QUANTILES else 'share'
        estimation.estimate_into(
            pl.scan_parquet(path),
            design='acs',
            scratch=scratch,
            out=None,
            meta={'kind': kind},
            emit_stat=emit,
        )
        for row in ordered_rows(rows):
            stat = (row['unit_a'], row['unit_b'], row['measure'])
            found = db.execute(
                'SELECT series FROM results WHERE unit=? AND endpoint=? AND measure=?', stat
            ).fetchone()
            absent = found is None
            if absent:
                found = db.execute(
                    'SELECT series FROM witnesses WHERE unit=?', (row['unit_a'],)
                ).fetchone()
            parts, raw = json.loads(found[0]) if found else ({}, [('0', '0', None, False)] * 81)
            reason = 'zero_denominator' if kind == 'share' else 'nonpositive_total'
            series = []
            flags_used = ['size_gate_pending', *present.get(row['unit_a'], [])]
            for replicate, (n, d, value, decline) in enumerate(raw):
                if absent:
                    n, value = '0', 0.0 if kind == 'share' and float(d) else None
                series.append(
                    _mass(n if kind == 'share' or replicate == 0 else None, d, value, reason)
                )
                if decline:
                    flags_used.append('nonmonotone_signed_cdf')
            components = [
                _component(y, 0 if absent else n, '0' if absent else w, dn, dw)
                for y, (n, w, dn, dw) in sorted(parts.items())
            ]
            yield _support(series, components, set(flags_used), years), series


def _write_group(rows, panels, directory, index):
    comparisons, replicates = [], []
    for row, (full, a), (recent, b) in zip(rows, *panels, strict=True):
        differences, se, missing = _paired([r['estimate'] for r in a], [r['estimate'] for r in b])
        key = {k: row[k] for k in KEY}
        common = dict(sample_id='us2024c')
        reasons = [
            ','.join(
                side + ':' + r['reason'] for side, r in [('full', x), ('recent', y)] if r['reason']
            )
            or None
            for x, y in zip(a, b, strict=True)
        ]
        comparisons.append(
            {
                **row,
                **common,
                'full': full,
                'recent': recent,
                'paired_difference': differences[0],
                'paired_se': se,
                'paired_reason': reasons[0] or ('undefined_replicate' if missing else None),
                'undefined_paired_replicates': missing,
                'no_additional_component_support': row['universe'].endswith(':strict')
                and full['component_years'] == recent['component_years'],
            }
        )
        for i in IDS:
            replicates.append(
                {
                    **key,
                    **common,
                    'replicate': i,
                    'full': a[i],
                    'recent': b[i],
                    'paired_difference': differences[i],
                    'paired_reason': reasons[i],
                }
            )
    for name, schema, records in [
        ('comparison', COMPARISON, comparisons),
        ('replicates', REPLICATES, replicates),
    ]:
        pl.DataFrame(records, schema=schema).write_parquet(directory / f'{name}-{index}.parquet')


def estimate_panels(
    source: pl.LazyFrame, ledger: pl.LazyFrame, metadata: dict, scratch: Path
) -> dict[str, Path]:
    '''Write the two aggregate fragments while the authenticated five-year context is open.'''
    if metadata['sample_id'] != 'us2024c':
        raise ValueError('unexpected five-year sample')
    scratch.mkdir(parents=True, exist_ok=True)
    group = ['annual_run_id', 'product_id', 'family', 'unit_a_type', 'unit_b_type', 'universe']
    paths = {}
    with TemporaryDirectory(dir=scratch) as tmp:
        work = Path(tmp)
        count = 0
        if ledger.limit(1).collect().height:
            # Align the authenticated observations once, inside their caller-owned context.
            keys = {
                'YEAR',
                'SAMPLE',
                'MULTYEAR',
                *native.WEIGHT_NAMES,
                *DOMAIN_DIGESTS['acs/core'],
                *membership.SUBSTANTIVE_FIELDS,
                'MIGRATE1',
                'MIGPLAC1',
                'PWSTATE2',
                'TRANWORK',
                'INDNAICS',
                'OCCSOC',
                'industry_code_lookup_id',
                'occupation_code_lookup_id',
                'industry_canonical_scalar_node_id',
                'occupation_canonical_scalar_node_id',
            }
            keys.update(
                f'{role}_{field}'
                for role in ('residence', 'migration', 'workplace')
                for field in ('factor_key', 'area_status', 'state_fips')
            )
            if ledger.filter(pl.col('family') != 'worker_profile').limit(1).collect().height:
                source = _with_evidence(
                    source, metadata['flag_rules'], _units(metadata['registry_paths'])
                )
                keys.update('_evidence_' + k for k in membership.SUBSTANTIVE_FIELDS)
                keys.update(
                    d + '_unit' + suffix
                    for d in ('industry', 'occupation', 'residence', 'workplace', 'migration')
                    for suffix in ('', '_type')
                )
            schema = source.collect_schema()
            source.select(
                k for k, t in schema.items() if k in keys or t == pl.Boolean
            ).sink_parquet(work / 'aligned.parquet', row_group_size=16384, engine='streaming')
            source = pl.scan_parquet(work / 'aligned.parquet')
        for scope in ordered_rows(ledger.select(group).unique().sort(group)):
            selected = ledger.filter(
                pl.all_horizontal(pl.col(k).eq_missing(v) for k, v in scope.items())
            )
            with TemporaryDirectory(dir=work) as scope_dir, ExitStack() as stack:
                root = Path(scope_dir)
                selection = root / 'selection.parquet'
                selected.sort('unit_a', 'unit_b', 'measure').sink_parquet(
                    selection, engine='streaming'
                )
                rows = pl.scan_parquet(selection)
                run = _profile if scope['family'] == 'worker_profile' else _stage9
                panels = []
                for years in (YEARS, YEARS[-2:]):
                    domain = source.filter(
                        pl.col('MULTYEAR').cast(pl.Int64).is_in(years),
                        pl.col('YEAR').cast(pl.Int64) == 2024,
                        pl.col('SAMPLE').cast(pl.Int64) == 202403,
                    )
                    folder = root / str(years[0])
                    folder.mkdir()
                    panels.append(
                        stack.enter_context(closing(run(domain, rows, metadata, years, folder)))
                    )
                matched = zip(ordered_rows(rows), *panels, strict=True)
                for batch in batched(matched, 128):
                    selected_rows, full, recent = zip(*batch, strict=True)
                    _write_group(selected_rows, (full, recent), work, count)
                    count += 1
        for name, schema in [('comparison', COMPARISON), ('replicates', REPLICATES)]:
            output = 'five_year_' + name
            paths[output] = scratch / (output + '.parquet')
            if count:
                pl.scan_parquet(work / f'{name}-*.parquet').sort(
                    [*KEY, *(['replicate'] if name == 'replicates' else [])]
                ).sink_parquet(paths[output], engine='streaming')
            else:
                pl.DataFrame(schema=schema).write_parquet(paths[output])
    return paths


def _units(paths):
    codes = pl.read_parquet(paths['acs_code_lookup'], columns=['system', 'code_lookup_id'])
    areas = (
        pl.scan_parquet(paths['acs_area_lookup'])
        .filter(sample_id='us2024c', area_status='applicable')
        .select('area_type', 'state_fips', 'area_code', 'factor_key')
        .unique()
        .collect()
    )
    records = [
        (*observed_unit(system, key), 'observed_code', key, [])
        for system, key in codes.iter_rows()
    ]
    records.extend(
        (*puma_unit(t, s, c), 'native_area', None, [f]) for t, s, c, f in areas.iter_rows()
    )
    return pl.DataFrame(
        records,
        orient='row',
        schema={
            'unit_type': pl.String,
            'unit': pl.String,
            'kind': pl.String,
            'code_code_lookup_id': pl.String,
            'factor_keys': pl.List(pl.String),
        },
    )


def _usable_codes():
    return {
        d: pl.col(d + '_unit').is_not_null() & pl.col(code).str.strip_chars().ne('')
        for d, code in [('industry', 'INDNAICS'), ('occupation', 'OCCSOC')]
    }


def _attach_units(frame, units):
    '''Bind typed Stage 9 endpoints after checking each small registry for uniqueness.'''
    for prefix, kind in [
        ('industry', 'acs_industry_category'),
        ('occupation', 'acs_occupation_category'),
    ]:
        lookup = units.filter(pl.col('unit_type').eq(kind)).select(
            pl.col('code_code_lookup_id').alias(prefix + '_code_lookup_id'),
            pl.col('unit_type').alias(prefix + '_unit_type'),
            pl.col('unit').alias(prefix + '_unit'),
        )
        frame = join_registry(frame, lookup, [prefix + '_code_lookup_id'])
    areas = (
        units.filter(pl.col('kind').eq('native_area'))
        .select('unit_type', 'unit', 'factor_keys')
        .explode('factor_keys')
        .drop_nulls('factor_keys')
    )
    for role in ('residence', 'workplace', 'migration'):
        lookup = areas.select(
            pl.col('factor_keys').alias(role + '_factor_key'),
            pl.col('unit_type').alias(role + '_unit_type'),
            pl.col('unit').alias(role + '_unit'),
        )
        frame = join_registry(frame, lookup, [role + '_factor_key'])
    return frame


def _with_evidence(source, rules, units):
    return membership._evidence(
        _attach_units(source, units), rules, source.collect_schema(), _usable_codes()
    )


def _native_members(source, product, rules, units=None):
    '''Apply the annual family predicates to actual comparator years and used endpoint roles.'''
    if units is not None:
        source = _with_evidence(source, rules, units)
    schema = source.collect_schema()
    dims, roles = membership.FAMILY_INPUTS[product.family, product.dimension]
    usable = _usable_codes()
    codes = membership._in_codes
    tests = [codes('EMPSTATD', ('10', '12'), schema)]
    if product.base_universe == 'private_wage_salary':
        tests.append(codes('CLASSWKRD', ('22', '23'), schema))
    tests.extend(usable[d] for d in dims)
    for role in roles:
        tests.extend(
            [pl.col(role + '_unit').is_not_null(), pl.col(role + '_area_status') == 'applicable']
        )
    if product.family == 'migration_flow':
        tests.append(codes('MIGRATE1', ('2', '3'), schema))
    if product.family in ('commuting_flow', 'area_mix'):
        tests += [
            codes('EMPSTATD', ('10',), schema),
            codes('TRANWORK', rules.universe_categories['TRANWORK']['eligible'], schema),
            ~codes('TRANWORK', ('80',), schema),
        ]
    required = required_flags(product.family, product.base_universe)
    if product.evidence_policy == 'strict':
        tests.extend(pl.col('_evidence_' + name) == 'nonallocation' for name in required)
        recoded = ['flag_source_industry_recoded'] if 'industry' in dims else []
        recoded.extend(r + '_flag_source_geography_recoded' for r in roles)
        tests.extend(~pl.col(name).fill_null(False) for name in recoded)
    pair = {
        'staffing_pattern': ('industry', 'occupation'),
        'area_mix': ('workplace', product.dimension),
        'commuting_flow': ('residence', 'workplace'),
        'migration_flow': ('migration', 'residence'),
    }[product.family]
    flags = [
        pl.when(pl.col(name)).then(pl.lit(name))
        for name, dtype in schema.items()
        if dtype == pl.Boolean
    ]
    for name in required:
        status = pl.col('_evidence_' + name)
        flags.append(
            pl.when(status.is_in(['allocated', 'edited_failed_edit', 'unavailable'])).then(
                pl.concat_str(pl.lit('source_evidence_' + name + '_'), status)
            )
        )
    flags.extend(pl.lit(r + '_puma_specific_evidence_unavailable') for r in roles)
    return source.filter(*tests).with_columns(
        *[
            pl.col(d + '_unit' + suffix).alias('unit_' + side + suffix)
            for d, side in zip(pair, 'ab', strict=True)
            for suffix in ('_type', '')
        ],
        flags=pl.concat_list(pl.lit('size_gate_pending'), *flags)
        .list.drop_nulls()
        .list.unique()
        .list.sort(),
        YEAR=pl.col('MULTYEAR').cast(pl.Int64),
    )


def _canonical(frame, product, metadata):
    dims, _ = membership.FAMILY_INPUTS[product.family, product.dimension]
    tables = {
        d: pl.read_parquet(metadata['node_paths'][system])
        for d, system in [('industry', 'naics'), ('occupation', 'soc')]
        if d in dims
    }
    baseline = frame
    if product.family == 'staffing_pattern':
        baseline = projection._supported_members(
            frame, 'industry', tables['industry']
        ).with_columns(
            unit_a_type=pl.lit('naics_national_industry'),
            unit_a=pl.col('industry_canonical_scalar_node_id'),
        )
    coverage = projection._coverage_baselines(baseline, product)
    for d in dims:
        frame = projection._supported_members(frame, d, tables[d])
        if product.evidence_policy == 'strict':
            prohibited = (
                d + '_flag_vintage_crosswalk',
                d + '_source_allocated',
                'flag_source_' + d + '_recoded',
            )
            schema = frame.collect_schema()
            frame = frame.filter(
                ~pl.any_horizontal(pl.col(k).fill_null(False) for k in prohibited if k in schema)
            )
        side = 'a' if product.family == 'staffing_pattern' and d == 'industry' else 'b'
        kind = 'naics_national_industry' if d == 'industry' else 'soc_detailed'
        frame = frame.with_columns(
            pl.lit(kind).alias('unit_' + side + '_type'),
            pl.col(d + '_canonical_scalar_node_id').alias('unit_' + side),
        )
    return frame, coverage


def _allocate(cells, relations, counties, product, selected, scratch):
    '''Reduce native workplaces through counties, preserving residuals during metro closure.'''
    if cells.select(pl.len()).collect().item() == 0:
        empty = projection._float_native_vectors(cells)
        return empty, empty.drop('unit_b_type', 'unit_b')
    masses = projection._MASS_COLUMNS
    source = projection._float_native_vectors(cells).rename({'unit_a': 'origin_workplace_unit'})
    both = source.join(relations, on='origin_workplace_unit', how='inner').filter(
        pl.col('factor') > 0
    )
    both = both.with_columns(
        *[(pl.col(k) * pl.col('factor')).alias(k) for k in masses],
        fractional_support_mass=pl.col('n_unweighted') * pl.col('factor'),
        flags=pl.concat_list(
            'flags',
            pl.lit(projection.ALLOCATION_FLAGS),
            pl.when(pl.col('factor') < 1).then(pl.lit('flag_fractional_split')),
        )
        .list.drop_nulls()
        .list.unique()
        .list.sort(),
        unit_a=pl.col('county_node_id'),
        unit_a_type=pl.lit('county'),
    )
    both = projection._sink_projection(both, scratch, 'contributions')
    keys = ['origin_workplace_unit', 'unit_b_type', 'unit_b', 'component_year']
    projection._wide_conservation(
        source, projection._ordered_reduce(both, keys, ['county_node_id'], masses), keys
    )
    cells = projection._sink_projection(projection._wide_destination(both), scratch, 'county')
    if product.view == 'allocated_msa':
        metro = both.filter(cbsa_type='metropolitan').with_columns(
            unit_a=pl.col('cbsa_id'), unit_a_type=pl.lit('cbsa')
        )
        county_mass = (
            cells.rename({'unit_a': 'county_node_id'})
            .join(
                counties.select(
                    pl.col('county_id').alias('county_node_id'), 'cbsa_id', 'cbsa_type'
                ).lazy(),
                on='county_node_id',
                validate='m:1',
            )
            .filter(cbsa_type='metropolitan')
            .with_columns(
                unit_a=pl.col('cbsa_id'),
                unit_a_type=pl.lit('cbsa'),
                origin_workplace_unit=pl.col('county_node_id'),
            )
        )
        metro_cells = projection._sink_projection(
            projection._wide_destination(county_mass, metro), scratch, 'metro'
        )
        residual = both.filter(
            (pl.col('cbsa_type') != 'metropolitan').fill_null(True)
        ).with_columns(
            residual_type=pl.when(pl.col('cbsa_type') == 'micropolitan')
            .then(pl.lit('micropolitan'))
            .otherwise(pl.lit('no_cbsa'))
        )
        # The panel divisor is one; the residual vectors already contain each raw signed mass.
        residual = projection._sink_projection(
            projection._wide_residuals(residual, product),
            scratch,
            'residual-wide',
            engine='streaming',
        )
        keys = ['unit_b_type', 'unit_b', 'component_year']
        actual = pl.concat(
            [
                metro_cells.select(*keys, 'unit_a', *masses),
                residual.select(
                    *keys,
                    pl.concat_str('origin_workplace_unit', 'residual_type').alias('unit_a'),
                    *masses,
                ),
            ]
        )
        projection._wide_conservation(
            projection._ordered_reduce(cells, keys, ['unit_a'], masses),
            projection._ordered_reduce(actual, keys, ['unit_a'], masses),
            keys,
        )
        cells = metro_cells
    denominators = projection._wide_denominators(cells).join(
        selected.select('unit_a').unique(), on='unit_a', how='semi'
    )
    cells = cells.join(selected, on=['unit_a', 'unit_b'], how='semi')
    return cells, denominators


def _stage9(source, rows, metadata, years, scratch):
    '''Estimate one published product with its typed endpoints and the panel delivered weights.'''
    head = rows.head(1).collect().row(0, named=True)
    annual = next(p for p in PRODUCTS if p.product_id == head['product_id'])
    product = replace(annual, years=tuple(years), pool_divisor=1, sample_set='us2024c')
    paths = metadata['registry_paths']
    members = _native_members(source, product, metadata['flag_rules'])
    coverage = {}
    if product.view == 'canonical':
        origin = (
            'industry_canonical_scalar_node_id'
            if product.family == 'staffing_pattern'
            else 'unit_a'
        )
        members = members.join(
            rows.select(pl.col('unit_a').alias(origin)).unique(), on=origin, how='semi'
        )
        members.sink_parquet(scratch / 'native-members.parquet', engine='streaming')
        members = pl.scan_parquet(scratch / 'native-members.parquet')
        # An empty native spool has zero coverage for every selected origin. Avoid the
        # pinned optimizer's empty canonical group-by/join cardinality panic.
        if members.select(pl.len()).collect().item():
            members, baseline = _canonical(members, product, metadata)
            baseline = (
                baseline.join(rows.select('unit_a').unique(), on='unit_a', how='semi')
                .explode(projection.COVERAGE_COLUMN)
                .unnest(projection.COVERAGE_COLUMN)
            )
            coverage = {
                (r['unit_a'], r['component_year']): {
                    k: r[k] for k in ('native_coverage_n', 'native_coverage_mass')
                }
                for r in ordered_rows(baseline)
            }
    allocated = product.view.startswith('allocated_')
    native_product = product
    origins = rows.select('unit_a').unique().collect()['unit_a'].to_list()
    if allocated:
        counties = pl.read_parquet(paths['county_reference'])
        relations = projection._allocation_relations(
            pl.read_parquet(paths['puma_county_factors']), counties
        )
        eligible = (
            relations.filter(pl.col('county_node_id').is_in(origins))
            if product.view == 'allocated_county'
            else relations.filter(pl.col('cbsa_id').is_in(origins), cbsa_type='metropolitan')
        )
        workplaces = (
            eligible.filter(pl.col('factor') > 0)
            .select(pl.col('origin_workplace_unit').alias('unit_a'))
            .unique()
        )
        members = members.join(workplaces, on='unit_a', how='semi')
        native_product = replace(
            observed_counterpart(annual), years=tuple(years), pool_divisor=1, sample_set='us2024c'
        )
    else:
        members = members.filter(pl.col('unit_a').is_in(origins), unit_a_type=head['unit_a_type'])
    path = scratch / 'eligible.parquet'
    members.select('YEAR', *native.PAIR_KEYS, 'flags', *native.WEIGHT_NAMES).sink_parquet(
        path, engine='streaming'
    )
    members = pl.scan_parquet(path)
    scale = native._weight_scale(membership.FamilyRows(members, pl.LazyFrame(), native_product))

    def wide(keys, name):
        annual, pooled = native._native_wide_groups(members, keys, scale)
        frame = pl.concat([annual, pooled], how='diagonal')
        return projection._sink_projection(frame, scratch, name, engine='streaming')

    cells = wide(native.PAIR_KEYS, 'native-cells')
    native._reject_any(cells, pl.col('PERWT') < 0, 'negative full cell mass')
    selected = rows.select('unit_a', 'unit_b').unique()
    if allocated:
        cells, denoms = _allocate(cells, relations, counties, product, selected, scratch)
        weights = projection._MASS_COLUMNS
    else:
        denoms = wide(native.DENOMINATOR_KEYS, 'native-denominators')
        cells = cells.filter(unit_b_type=head['unit_b_type']).join(
            selected, on=['unit_a', 'unit_b'], how='semi'
        )
        weights = native.WEIGHT_NAMES
    den = _ordered_lookup(denoms, ['unit_a'])
    cell = _ordered_lookup(cells, ['unit_a', 'unit_b'])
    for row in ordered_rows(rows):
        denominator = den(row)
        numerator = cell(row)

        def supplement(year, numerator, denominator):
            extra = coverage.get((row['unit_a'], year), {})
            if product.view == 'canonical' and not extra:
                extra = {'native_coverage_n': 0, 'native_coverage_mass': 0.0}
            if allocated:
                extra = {
                    **extra,
                    'fractional_support_mass': numerator.get('fractional_support_mass', 0.0),
                    'denominator_fractional_support_mass': denominator.get(
                        'fractional_support_mass', 0.0
                    ),
                }
            return extra

        series, components = [], []
        for y in (0, *years):
            for i in [0, *IDS] if y == 0 else [0]:
                a = numerator.get(y, {})
                b = denominator.get(y, {})
                n, d = a.get(weights[i], 0), b.get(weights[i], 0)
                if not allocated:
                    n, d = _decimal_string(n), _decimal_string(d)
                if y:
                    components.append(
                        _component(
                            y,
                            a.get('n_unweighted', 0),
                            n,
                            b.get('n_unweighted', 0),
                            d,
                            not allocated,
                        )
                    )
                    components[-1].update(supplement(y, a, b))
                    continue
                value = float(n) / float(d) if float(d) else None
                reason = 'zero_denominator'
                if row['measure'] == 'annual_average_total':
                    if _total_weight_evidence(metadata, annual.product_id):
                        value = float(n)
                    else:
                        value, reason = None, 'inapplicable_total_weight_interpretation'
                series.append(_mass(n, d, value, reason, exact=not allocated))
        point_den = denominator.get(0, {})
        point_cell = numerator.get(0, {})
        flags = {'size_gate_pending', *point_cell.get('flags', [])}
        panel = _support(series, components, flags, years)
        panel.update(supplement(0, point_cell, point_den))
        yield panel, series


def _ordered_lookup(frame, keys):
    '''Merge sorted selection slots with one aggregate series at a time.'''

    def key(row):
        return tuple(row[k] for k in keys)

    groups = (
        (k, {r['component_year']: r for r in group})
        for k, group in groupby(ordered_rows(frame.sort(keys)), key=key)
    )
    current, values = next(groups, (None, {}))

    def lookup(row):
        nonlocal current, values
        wanted = key(row)
        while current is not None and current < wanted:
            current, values = next(groups, (None, {}))
        return values if current == wanted else {}

    return lookup


def _decimal_string(value):
    text = format(value, 'f')
    return text.rstrip('0').rstrip('.') if '.' in text else text
