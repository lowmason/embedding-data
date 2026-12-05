'''Source-only estimators for the O31 independent audit and bounded ACS pilot.'''

import hashlib
import json
import math
import random
import statistics
from array import array
from collections import defaultdict
from decimal import Decimal
from functools import cache
from itertools import batched, groupby, product

import polars as pl

FEATURES = {
    'acs': {'EDUCD': ('QEDUC',), 'SEX': ('QSEX',), 'AGE': ('QAGE',),
            'DEGFIELD': ('QDEGFIELD',), 'DEGFIELD2': ('QDEGFIELD',),
            'INCWAGE_CPIU_2010': ('QINCWAGE',), 'UHRSWORK': ('QUHRSWOR',),
            'WKSWORK2': ('QWKSWORK2',)},
    'cps': {'EDUC': ('QEDUC',), 'SEX': ('QSEX',), 'AGE': ('QAGE',),
            'EARNWEEK2': ('QEARNWEE',), 'HOURWAGE2': ('QHOURWAG', 'QPAIDHOU'),
            'UHRSWORK1': ('QUHRSWORK1',)}}
FLAGS = {f for fields in FEATURES.values() for flags in fields.values() for f in flags} | {
    'QIND', 'QOCC', 'QEMPSTAT', 'QCLASSWK', 'QMIGRAT1', 'QMIGST1B', 'QMIGRAT1G', 'QWHYMOVE'}
RAW_FIELDS = {'EMPSTAT', 'EMPSTATD', 'CLASSWKRD', 'AGE', 'ELIGORG', 'PAIDHOUR', 'MISH',
              'YEAR', 'MONTH', 'INCWAGE', 'CPSID', 'WHYMOVE', 'MIGRATE1', 'MIGSTA1', 'STATEFIP',
              *FEATURES['acs'], *FEATURES['cps']}
QUANTILES = {'INCWAGE_CPIU_2010', 'UHRSWORK', 'WKSWORK2', 'EARNWEEK2', 'HOURWAGE2', 'UHRSWORK1'}
SENTINELS = {'EDUCD': (0, 1, 999), 'EDUC': (0, 1, 999), 'SEX': (9,), 'AGE': (999,),
             'DEGFIELD': (0,), 'DEGFIELD2': (0,), 'INCWAGE_CPIU_2010': (999998, 999999),
             'UHRSWORK': (0,), 'WKSWORK2': (0,), 'EARNWEEK2': (99999999,), 'HOURWAGE2': (99999,),
             'UHRSWORK1': (997, 999)}
POLICIES = ('strict', 'sensitivity')
AXES = ('industry', 'occupation')
PERIOD = {'acs': 'annual-core-2023-2024', 'cps': 'monthly-2025-01-through-2026-09'}
SEED = 20261123
WEIGHT_BLOCK = 8


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def select_units(stratum, units):
    supported = [u for u in units if units[u] > 0]
    if not supported:
        return set()
    selected = {min(supported, key=lambda u: (units[u], u)),
                min(supported, key=lambda u: (-units[u], u))}
    remaining = set(supported) - selected
    if remaining:
        def rank(unit):
            return hashlib.sha256(compact(['O31-profile-v1', stratum, unit]).encode()).digest()
        selected.add(min(remaining, key=lambda u: (rank(u), u)))
    return selected


def require(condition):
    if not condition:
        raise ValueError('independent_source')


def rows(frame):
    for batch in frame.collect_batches(chunk_size=2048, engine='streaming', lazy=True,
                                       maintain_order=True):
        yield from batch.iter_rows(named=True)


def components(survey, samples):
    return sorted(s[2:6] if survey == 'acs' else s[3:7] + '-' + s[8:10] for s in samples)


def design(source, files, frame, ddi, samples, scratch):
    '''Attach independently identified native units, components and design parameters.'''
    monthly = source == 'cps'
    meta = dict(source=source, ddi=ddi, components=components(source, samples),
                count=200 if monthly else 80, divisor=20 if monthly else 2,
                point='EARNWT' if monthly else 'PERWT')
    registry = pl.read_parquet(files['cps_category_units' if monthly else 'acs_code_lookup'])
    for axis, system, field in zip(AXES, ('naics', 'soc'), ('IND', 'OCC'), strict=True):
        kind = source + '_' + axis + '_category'
        if monthly:
            lookup = registry.filter(unit_type=kind).select(
                pl.col('code').alias(field), pl.col('unit').alias(axis),
                (pl.col('status') == 'special_military').alias(axis + '_special'))
            require(lookup[field].n_unique() == lookup.height)
            frame = frame.join(lookup.lazy(), on=field, how='left')
            eligible_codes = registry.filter(unit_type=kind).filter(
                pl.col('status').is_in(['mapped', 'special_military']))['code'].to_list()
            invalid = ~pl.col(field).is_in(['0000', *eligible_codes]).fill_null(False)
            require(not frame.select(invalid.any()).collect(engine='streaming').item())
        else:
            key = axis + '_code_lookup_id'
            code = 'INDNAICS' if axis == 'industry' else 'OCCSOC'
            scheme = 'naics2022' if axis == 'industry' else 'soc2018'
            lookup = registry.filter(system=system, source_scheme=scheme).select(
                pl.col('paired_census_code').alias(field), pl.col('source_token').alias(code),
                pl.col('code_lookup_id').alias('independent_' + key),
                pl.format('feature:' + kind + ':{}', 'code_lookup_id').alias(axis),
                (pl.col('mapping_status') == 'documented_special').alias(axis + '_special'))
            require(lookup.select(field, code).n_unique() == lookup.height)
            frame = frame.join(lookup.lazy(), on=[field, code], how='left')
            mismatch = pl.col(key).ne_missing(pl.col('independent_' + key))
            require(not frame.select(mismatch.any()).collect(engine='streaming').item())
    component = pl.col('YEAR').cast(pl.String)
    if monthly:
        component = pl.concat_str(component, pl.col('MONTH').cast(pl.String).str.zfill(2),
                                  separator='-')
    frame = frame.with_columns(component.alias('component'))
    dest = scratch / (source + '-units.parquet')
    frame.sink_parquet(dest, engine='streaming', row_group_size=8192)
    frame = pl.scan_parquet(dest)
    if monthly:
        pay = pl.col('HOURWAGE2')
        caps = dict(frame.group_by('component').agg(pay.filter(pay != 99999).max())
                    .collect(engine='streaming').iter_rows())
        require(sorted(caps) == meta['components'] and None not in caps.values())
        meta['caps'] = caps
        meta['ceiling'] = min(caps.values())
        ids = frame.filter(pl.col('CPSID') > 0).select('CPSID').unique().sort('CPSID').collect(
            engine='streaming')['CPSID']
        meta['households'] = len(ids)
        rng = random.Random(SEED)
        meta['draws'] = {}
        for block in batched(range(1, 201), WEIGHT_BLOCK):
            data = {'CPSID': ids}
            for r in block:
                counts = array('I', [0]) * len(ids)
                for _ in range(len(ids)):
                    counts[int(rng.random() * len(ids))] += 1
                data['r' + str(r)] = counts
            file = scratch / f'draw-{block[0]}.parquet'
            pl.DataFrame(data).write_parquet(file)
            meta['draws'][block[0]] = file
    return frame, meta


def civil(meta):
    if meta['source'] == 'acs':
        return pl.col('EMPSTATD').is_in([10, 12])
    return (pl.col('EMPSTAT').is_in([10, 12]) & (pl.col('AGE') >= 16)
            & pl.col('AGE').is_in([int(c) for c in meta['ddi']['AGE']]))


def original(meta, flag):
    if flag not in meta['ddi']:
        return pl.lit(False)
    if meta['source'] == 'cps' and flag in ('QEMPSTAT', 'QIND', 'QOCC'):
        codes = [int(c) for c, label in meta['ddi'][flag].items()
                 if label == 'No change or children or armed forces']
        require(codes)
    else:
        codes = [-1, 0] if flag == 'QPAIDHOU' else [0]
    return pl.col(flag).is_in(codes)


def released(meta, field):
    value = pl.col(field)
    raw = pl.col('INCWAGE') if field == 'INCWAGE_CPIU_2010' else value
    usable = raw.is_not_null() & value.is_not_null() & ~raw.is_in(SENTINELS[field])
    domain = meta['ddi'][field]
    if field == 'UHRSWORK1':
        usable &= raw.is_between(0, 99)
    elif field in ('EARNWEEK2', 'HOURWAGE2'):
        usable &= raw >= 0
        if field == 'HOURWAGE2':
            usable &= pl.col('PAIDHOUR') == 2
            value = value.clip(upper_bound=meta['ceiling'])
        value = value.cast(pl.Decimal(24, 0)) * pl.lit(Decimal('0.01'))
    elif field == 'INCWAGE_CPIU_2010':
        usable &= raw.is_between(0, 9999999)
    elif domain:
        usable &= raw.is_in([int(v) for v in domain])
    if field == 'AGE':
        value = (pl.when(value < 16).then(pl.lit('under_16'))
                 .when(value < 25).then(pl.lit('16-24')).when(value < 35).then(pl.lit('25-34'))
                 .when(value < 45).then(pl.lit('35-44')).when(value < 55).then(pl.lit('45-54'))
                 .when(value < 65).then(pl.lit('55-64')).otherwise(pl.lit('65+')))
    elif field not in QUANTILES:
        value = value.replace_strict({int(c): c for c in domain}, default=None,
                                     return_dtype=pl.String)
    return usable, value


def members(frame, meta, base, axis, policy, field):
    source = meta['source']
    population = civil(meta) & pl.col(axis).is_not_null() & ~pl.col(axis + '_special')
    flags = ['QEMPSTAT', 'QIND' if axis == 'industry' else 'QOCC', *FEATURES[source][field]]
    if base == 'private_wage_salary':
        population &= pl.col('CLASSWKRD').is_in([22, 23])
        flags.append('QCLASSWK')
    if source == 'cps':
        population &= (pl.col('EARNWT') > 0) & (pl.col('ELIGORG') == 1) & pl.col('MISH').is_in(
            [4, 8])
    valid, value = released(meta, field)
    if policy == 'strict':
        valid &= pl.all_horizontal(original(meta, f) for f in flags)
    return frame.filter(population).with_columns(pl.col(axis).alias('unit'),
                                                 pl.when(valid).then(value).alias('v'))


def weighted(frame, meta, ids):
    if meta['source'] == 'acs' or meta.get('annual'):
        return frame.with_columns(pl.col(f'REPWTP{r}').alias(f'r{r}') for r in ids)
    for block, file in meta['draws'].items():
        cols = [f'r{i}' for i in ids if block <= i < block + WEIGHT_BLOCK]
        if cols:
            draws = pl.scan_parquet(file).select('CPSID', *cols)
            frame = frame.join(draws, on='CPSID', how='left')
            frame = frame.with_columns(pl.col(c) * pl.col(meta['point']) for c in cols)
    return frame


def se(point, reps, method):
    if point is None or None in reps:
        return None
    if method == 'bootstrap':
        return statistics.stdev(reps)
    return math.sqrt(4 / len(reps) * math.fsum((r - point)**2 for r in reps))


def emit(stat, segments, series, *, divisor, method, flags, shared=False):
    '''Serialize one independently computed statistic using the public support vocabulary.'''
    quantile = stat['measure'].startswith('quantile')
    reason = 'nonpositive_total' if quantile else 'zero_denominator'
    point, *replicates = [v for _, _, v in series]
    undefined = [i for i, v in enumerate(replicates, 1) if v is None]
    error = se(point, replicates, method)
    num, den, _ = series[0]
    point_reason = (('nonpositive_denominator' if point is None else
                     'no_positive_cell_mass' if not num else None) if shared
                    else reason if point is None else None)
    se_reason = ('undefined_point' if point is None else
                 ','.join(f'{i}:{reason}' for i in undefined) or None)
    for component, (n, weight, count, denominator) in segments.items():
        yield 'support', dict(**stat, component=component,
            record_kind='pool' if component == 'pool' else 'component', pool_divisor=divisor,
            n_unweighted=n, denominator_n_unweighted=count, cell_weight_sum_exact=str(weight),
            denominator_weight_sum_exact=str(denominator), cell_mass=float(weight / divisor),
            denominator_mass=float(denominator / divisor),
            point_status='undefined' if point_reason else 'defined', point_reason=point_reason,
            se_status='defined' if error is not None else 'undefined', se_reason=se_reason,
            undefined_replicates=undefined)
    if not shared and point is not None:
        target = {k: v for k, v in stat.items() if k != 'frame'}
        yield 'targets', dict(**target, value=point, se=error,
            se_method=method if error is not None else 'none', flags=flags,
            n_unweighted=segments['pool'][0], n_weighted=float(num / divisor))
    if shared or point is not None:
        for i, (a, b, val) in enumerate(series[1:], 1):
            yield 'replicates', dict(**stat, replicate=i, pool_divisor=divisor,
                numerator_sum_exact=None if quantile else str(a), denominator_sum_exact=str(b),
                estimate=val, status='defined' if val is not None else 'undefined',
                reason=reason if val is None else None)


def profile_mass(frame, meta, field, endpoints):
    '''Read one selected unit in bounded weight blocks. Collapse equal values before crossing.'''
    quantile = field in QUANTILES
    labels = ['quantile_25', 'quantile_50', 'quantile_75'] if quantile else endpoints
    if not labels:
        labels = ['distribution']
    series = {key: [] for key in labels}
    segments = {key: {} for key in labels}
    count = meta['count']
    members_count = frame.select(pl.len()).collect().item()
    if meta['source'] == 'cps' and members_count:
        require(not frame.select((pl.col('CPSID') <= 0).fill_null(True).any()).collect().item())
    for block in batched(range(1, count + 1), count if members_count <= 2048 else WEIGHT_BLOCK):
        names = [f'r{i}' for i in block]
        work = weighted(frame, meta, block)
        if block[0] == 1:
            names.insert(0, meta['point'])
            support = frame.group_by('component', *([] if quantile else ['v'])).agg(
                pl.len().alias('n'), pl.col(meta['point']).sum().alias('w'))
            cells = defaultdict(dict)
            totals = defaultdict(lambda: [0, 0])
            for row in rows(support):
                c = row['component']
                totals[c][0] += row['n']
                totals[c][1] += row['w']
                cells[c][row.get('v')] = (row['n'], row['w'])
            for key in labels:
                for c in meta['components']:
                    d = totals[c]
                    n, mass = d if quantile else cells[c].get(key, (0, 0))
                    segments[key][c] = (n, mass, *d)
                segments[key]['pool'] = tuple(map(sum, zip(*segments[key].values(), strict=True)))
        totals = work.select(pl.col(names).sum()).collect(engine='streaming').row(0)
        histogram = work.group_by('v').agg(pl.col(names).sum()).sort('v')
        if quantile:
            reached = {key: [None] * len(names) for key in labels}
            cumulative = [0] * len(names)
            for row in rows(histogram):
                for i, col in enumerate(names):
                    cumulative[i] += row[col]
                    for q, key in enumerate(labels, 1):
                        if (reached[key][i] is None and totals[i] > 0
                                and 4 * cumulative[i] >= q * totals[i]):
                            reached[key][i] = float(row['v'])
            for key in labels:
                series[key].extend(zip(totals, totals, reached[key], strict=True))
        else:
            masses = {r['v']: [r[n] for n in names] for r in rows(histogram)}
            for key in labels:
                for n, d in zip(masses.get(key, [0] * len(names)), totals, strict=True):
                    series[key].append((n, d, float(n / d) if d else None))
    return segments, series


def profiles(frame, meta, scratch, coverage, *, all_units=False, wage_groups=None):
    source = meta['source']
    bases = ('civilian_employed', 'private_wage_salary') if source == 'acs' else ('earner_study',)
    fields = list(FEATURES[source])
    if source == 'cps':
        fields.extend(('DEGFIELD', 'DEGFIELD2', 'WKSWORK2'))
    for base, axis, policy, field in product(bases, AXES, POLICIES, fields):
        kind = f'{source}_{axis}_category'
        feature = source + '_' + field.lower()
        stratum = [source, base, axis, policy, feature]
        if wage_groups is not None and (field != 'INCWAGE_CPIU_2010' or
                not any(g[:3] == (base, axis, policy) for g in wage_groups)):
            continue
        inventory = dict(stratum=stratum, eligible_units=0, eligible_statistics=0,
                         sampled_units=0, sampled_statistics=0, undefined_units=0)
        coverage.append(inventory)
        if field not in FEATURES[source]:
            continue
        members_lf = members(frame, meta, base, axis, policy, field)
        population = members_lf.group_by('unit').agg(pl.col('v').count().alias('n'),
            pl.col('v').drop_nulls().n_unique().alias('categories') if field not in QUANTILES
            else pl.lit(3).alias('categories'),
            pl.col(meta['point']).filter(pl.col('v').is_not_null()).sum().alias('weight')
        ).collect(engine='streaming')
        counts = {(kind, u): n for u, n, _, _ in population.iter_rows()}
        positive = {u: w > 0 for u, _, _, w in population.iter_rows()}
        selected = set(counts) if all_units else select_units(stratum, counts)
        if wage_groups is not None:
            selected = {(kind, u) for b, a, p, u in wage_groups
                        if (b, a, p) == (base, axis, policy)}
            require(selected <= counts.keys())
        inventory.update(eligible_units=sum(n > 0 for n in counts.values()),
                         eligible_statistics=sum(c for _, n, c, _ in population.iter_rows() if n),
                         sampled_units=sum(counts[u] > 0 for u in selected),
                         undefined_units=sum(n == 0 for n in counts.values()))
        inventory['selected'] = [dict(unit_type=k, unit=u, eligible_positions=counts[k, u])
                                 for k, u in sorted(selected) if counts[k, u]]
        # Undefined base units have no distributions to sample. Check every zero-support
        # placeholder and its complete component evidence, including wholly empty strata.
        if not all_units and wage_groups is None:
            selected.update(u for u, n in counts.items() if n == 0)
        if not all_units and wage_groups is None:
            # Establish the complete statistic-key census before opening the publication.
            # Only the preselected units receive a full independent numerical comparison.
            if field in QUANTILES:
                census = ((u, 'distribution', measure, n) for u, n, _, _ in population.iter_rows()
                          for measure in ('quantile_25', 'quantile_50', 'quantile_75'))
            else:
                counted = members_lf.filter(pl.col('v').is_not_null()).group_by('unit', 'v').len()
                census = ((r['unit'], r['v'], 'share', r['len']) for r in rows(counted))
            for u, endpoint, measure, n in census:
                if (kind, u) not in selected:
                    yield 'profile_census', dict(frame='native', source=source,
                        family='worker_profile', unit_a_type=kind, unit_a=u, unit_b_type=feature,
                        unit_b=f'feature:{feature}:{endpoint}', measure=measure,
                        sample_set=PERIOD[source], vintage=source + '-native',
                        universe=base + ':' + policy, n_unweighted=n, defined=positive[u])
        if not selected:
            continue
        valid = members_lf.filter(pl.col('v').is_not_null() &
                                  pl.col('unit').is_in([u for _, u in selected]))
        keep = ['component', 'unit', 'v', meta['point'], *(
            [f'REPWTP{i}' for i in range(1, 81)] if source == 'acs' else ['CPSID'])]
        cache = scratch / 'selected-profile.parquet'
        valid.select(keep).sink_parquet(cache, engine='streaming', row_group_size=8192)
        for _, unit in sorted(selected):
            lf = pl.scan_parquet(cache).filter(unit=unit)
            endpoints = [] if field in QUANTILES else lf.select('v').unique().collect()['v']
            parts, series = profile_mass(lf, meta, field, list(endpoints))
            inventory['sampled_statistics'] += len(series) if counts[kind, unit] else 0
            for label, values in series.items():
                q = field in QUANTILES
                stat = dict(frame='native', source=source, family='worker_profile',
                    unit_a_type=kind, unit_a=unit, unit_b_type=feature,
                    unit_b=f'feature:{feature}:' + ('distribution' if q else label),
                    measure=label if q else 'share', sample_set=PERIOD[source],
                    vintage=source + '-native', universe=base + ':' + policy)
                flags = ['size_gate_pending'] if source == 'acs' else [
                    'bootstrap_approximate', 'size_gate_pending']
                yield from emit(stat, parts[label], values, divisor=meta['divisor'],
                                method='replicate' if source == 'acs' else 'bootstrap',
                                flags=flags)
        cache.unlink()


def group_cells(frame, meta, scratch):
    '''Yield one native pair at a time, joining ordered aggregate blocks by their typed keys.'''
    keys = ['a', 'b']
    point = meta['point']
    base = frame.group_by(*keys, 'component').agg(pl.len().alias('n'),
                                                  pl.col(point).sum().alias('w')).sort(
                                                      *keys, 'component')
    parts = groupby(rows(base), lambda r: (r['a'], r['b']))
    width = meta['count']
    block_size = width if frame.select(pl.len()).collect().item() <= 2048 else WEIGHT_BLOCK
    streams = []
    for block in batched(range(1, width + 1), block_size):
        names = [f'r{i}' for i in block]
        output = scratch / f'pairs-{block[0]}.parquet'
        weighted(frame, meta, block).group_by(keys).agg(pl.col(names).sum()).sort(keys
            ).sink_parquet(output, engine='streaming', row_group_size=1024)
        streams.append((names, rows(pl.scan_parquet(output)), output))
    for key, records in parts:
        components = {r['component']: [r['n'], r['w']] for r in records}
        counts, weight = map(sum, zip(*components.values(), strict=True))
        masses = [weight]
        for names, stream, _ in streams:
            item = next(stream)
            require((item['a'], item['b']) == key)
            masses.extend(item[n] for n in names)
        yield key, (counts, masses, components)
    for _, stream, output in streams:
        require(next(stream, None) is None)
        output.unlink()


def flow(stat, cell, denominator, periods, divisor, method, flags):
    n, amounts, c = cell
    dn, denoms, d = denominator
    segments = {p: (*c.get(p, (0, 0)), *d.get(p, (0, 0))) for p in periods}
    segments['pool'] = (n, amounts[0], dn, denoms[0])
    total = stat['measure'] != 'forward_share'
    series = [(a, b, float(a / divisor) if total else float(a / b) if b else None)
              for a, b in zip(amounts, denoms, strict=True)]
    return emit(stat, segments, series, divisor=divisor, method=method, flags=flags,
                shared=stat['frame'] == 'sector_major')


def accumulate(target, cell):
    n, vec, components = cell
    target[0] += n
    for i, v in enumerate(vec):
        target[1][i] += v
    for period, (count, mass) in components.items():
        part = target[2].setdefault(period, [0, 0])
        part[0] += count
        part[1] += mass


def empty_cell(width):
    return [0, [0] * (width + 1), {}]


def native_monthly(frame, meta, policy):
    flags = ('QEMPSTAT', 'QIND', 'QOCC')
    eligible = civil(meta) & (pl.col('WTFINL') > 0)
    eligible &= pl.all_horizontal(pl.col(a).is_not_null() for a in AXES)
    specials = [pl.col(a + '_special') for a in AXES]
    eligible &= ~pl.all_horizontal(specials)
    if policy == 'strict':
        eligible &= ~pl.any_horizontal(specials) & pl.all_horizontal(original(meta, f)
                                                                     for f in flags)
    selected = frame.filter(eligible)
    require(not selected.select((pl.col('CPSID') <= 0).fill_null(True).any()).collect().item())
    return selected.with_columns(pl.col('industry').alias('a'), pl.col('occupation').alias('b'))


def paired_products(cells, stat, measures, periods, divisor, method, special=()):
    for _, pairs in groupby(cells, lambda item: item[0][0]):
        # At most one industry's destination units or one state's destinations in memory.
        pairs = list(pairs)
        denom = empty_cell(len(pairs[0][1][1]) - 1)
        for _, cell in pairs:
            accumulate(denom, cell)
        for (a, b), cell in pairs:
            flags = ['size_gate_pending']
            if method == 'bootstrap':
                flags.insert(0, 'bootstrap_approximate')
            if a in special or b in special:
                flags.append('special_military')
            for measure in measures:
                yield from flow(dict(**stat, unit_a=a, unit_b=b, measure=measure), cell, denom,
                                periods, divisor, method, flags)


def r5_cells(files, policy, report):
    product_record, = [e for e in report['products'] if all(e['product'][k] == v for k, v in
        dict(view='observed', family='staffing_pattern', dimension='industry_occupation',
             base_universe='civilian_employed', evidence_policy=policy, years=[2023, 2024],
             sample_set=PERIOD['acs'], pool_divisor=2).items())]
    p = product_record['product']
    chosen = dict(product_id=p['product_id'], view='observed', measure='annual_average_total')
    support = pl.scan_parquet(files['target_support']).filter(**chosen, record_kind='cell',
                                                             component_year=0)
    series = pl.scan_parquet(files['replicate_estimates']).filter(**chosen)
    targets = pl.scan_parquet(files['targets_observed']).filter(source='acs',
        family='staffing_pattern', measure='annual_average_total', vintage=p['vintage'],
        universe='civilian_employed:' + policy, sample_set=PERIOD['acs'])
    points = rows(targets.select('unit_a', 'unit_b', 'n_unweighted', 'value'))
    reps = rows(series.select('unit_a', 'unit_b', 'replicate', 'numerator_sum_exact'))
    seen = 0
    last = None
    for r in rows(support.select('unit_a', 'unit_b', 'n_unweighted', 'cell_weight_sum_exact')):
        key = (r['unit_a'], r['unit_b'])
        require(last is None or last < key)
        last = key
        n, m = r['n_unweighted'], Decimal(r['cell_weight_sum_exact'])
        if m:
            point = next(points)
            require((point['unit_a'], point['unit_b']) == key and point['n_unweighted'] == n and
                    point['value'] == float(m / 2))
        vec = [m]
        for i in range(1, 81):
            rep = next(reps)
            require((rep['unit_a'], rep['unit_b']) == key and rep['replicate'] == i)
            vec.append(Decimal(rep['numerator_sum_exact']))
        seen += 1
        yield key, (n, vec, {})
    require(next(reps, None) is None and next(points, None) is None and
            2 * seen == product_record['supported_statistics'])


def frame_projection(files):
    nodes = {r['node_id']: r for table in ('naics_nodes', 'soc_nodes')
             for r in rows(pl.scan_parquet(files[table]))}
    paths = {r['node_id']: r['path'] for r in rows(pl.scan_parquet(files['code_paths']))}
    native = {}
    for survey, table in [('acs', 'target_units'), ('cps', 'cps_category_units')]:
        registry = pl.scan_parquet(files[table])
        if survey == 'acs':
            registry = registry.filter(kind='observed_code')
        for row in rows(registry):
            require(row['unit'] not in native)
            native[row['unit']] = row

    @cache
    def project(unit):
        row = native[unit]
        system, vintage, level = (('naics', 2022, 'sector') if 'industry' in row['unit_type']
                                  else ('soc', 2018, 'major'))
        if row['unit_type'].startswith('acs_'):
            candidates = row['code_canonical_finest_candidates']
            require(row['code_native_vintage'] == vintage and row['code_system'] == system)
            claims = row['code_canonical_candidate_paths']
            ids = [p[-1] for p in claims]
            status = row['code_mapping_status']
        else:
            candidates, ids = row['candidates'], row['candidate_node_ids']
            claims, status = None, row['status']
        groups = set()
        for i, (leaf, code) in enumerate(zip(ids, candidates, strict=True)):
            path = paths[leaf]
            require(path[-1] == leaf and nodes[leaf]['code'] == code and
                    (claims is None or path == claims[i]))
            for depth, step in enumerate(path):
                node = nodes[step]
                require(paths[step] == path[:depth + 1] and node['system'] == system and
                        node['vintage'] == vintage)
            require(nodes[path[0]]['level'] == level)
            groups.add(path[0])
        group = next(iter(groups)) if len(groups) == 1 else None
        return group, 'assigned' if group else 'cross_group' if groups else status

    specials = {u for u, r in native.items() if r.get('status') == 'special_military'}
    return project, specials


def diag(source, year, base, policy, kind, reason, n, w, *, scope='all', staffing=False):
    return 'diagnostics', dict(source=source,
        family='staffing_pattern' if staffing else 'migration_flow',
        component=str(year), axis='industry_occupation' if staffing else 'origin_destination',
        base_universe=base, policy=policy, feature='sector_major' if staffing else 'migration',
        unit_a=scope, partition_kind=kind, reason=reason, n_unweighted=n, weight_sum_exact=str(w),
        weighted_mass=float(w / ({'acs': 2, 'cps': 20}[source] if staffing else 1)))


def staffing(frame, meta, files, scratch, coverage):
    report = json.loads(files['r5_report'].read_bytes())
    project_unit, special = frame_projection(files)
    meta = dict(meta, point='WTFINL')
    for policy in POLICIES:
        sides = defaultdict(dict)
        for survey, width, divisor, total in [('cps', 200, 20, 'monthly_average_total'),
                                             ('acs', 80, 2, 'annual_average_total')]:
            method = 'bootstrap' if survey == 'cps' else 'replicate'
            base = 'civilian_employed'
            stat = dict(family='staffing_pattern', source=survey, sample_set=PERIOD[survey],
                        universe=base + ':' + policy)
            cells = (group_cells(native_monthly(frame, meta, policy), meta, scratch)
                     if survey == 'cps' else r5_cells(files, policy, report))
            shared = defaultdict(lambda: empty_cell(width))
            losses = defaultdict(lambda: [0, 0])
            scopes = {'all', 'unassignable_industry'}
            for _, industry in groupby(cells, lambda item: item[0][0]):
                group = list(industry)
                if survey == 'cps':
                    native = dict(**stat, frame='native', vintage='cps-native',
                                  unit_a_type='cps_industry_category',
                                  unit_b_type='cps_occupation_category')
                    yield from paired_products(group, native, (total, 'forward_share'),
                                               meta['components'], divisor, method, special)
                for (a, b), (count, weights, _) in group:
                    (sector, why_a), (major, why_b) = project_unit(a), project_unit(b)
                    region = sector or 'unassignable_industry'
                    scopes.add(region)
                    reasons = ['pre_rollup']
                    if sector and major:
                        reasons.append('retained')
                        accumulate(shared[sector, major], (count, weights, {}))
                    else:
                        reasons.extend(['excluded', ('occupation_' + why_b if sector
                                                     else 'industry_' + why_a)])
                    for scope, why in product(('all', region), reasons):
                        loss = losses[scope, why]
                        loss[0] += count
                        loss[1] += weights[0]
            for scope, why in product(scopes, ('pre_rollup', 'excluded', 'retained')):
                losses.setdefault((scope, why), [0, 0])
            for (scope, why), (n, w) in losses.items():
                kind = 'rollup_summary' if why in ('pre_rollup', 'excluded', 'retained') else (
                    'rollup_loss')
                yield diag(survey, 'pool', base, policy, kind, why, n, w, scope=scope,
                           staffing=True)
            denominators = defaultdict(lambda: empty_cell(width))
            for (a, _), cell in shared.items():
                accumulate(denominators[a], cell)
            for (a, b), cell in shared.items():
                dn, d, _ = denominators[a]
                n, m, _ = cell
                side = dict(present=True, n_unweighted=n, denominator_n_unweighted=dn,
                            cell_weight_sum_exact=str(m[0]),
                            denominator_weight_sum_exact=str(d[0]),
                            denominator=float(d[0] / divisor))
                for measure, label in [(total, 'total'), ('forward_share', 'share')]:
                    key = dict(**stat, frame='sector_major', vintage='naics2022-soc2018',
                               unit_a_type='naics_sector', unit_a=a, unit_b_type='soc_major',
                               unit_b=b, measure=measure)
                    yield from flow(key, cell, denominators[a], (), divisor, method, [])
                    values = [(float(v / divisor) if label == 'total' else float(v / den)
                              if den else None) for v, den in zip(m, d, strict=True)]
                    side[label] = values[0]
                    side[label + '_se'] = se(values[0], values[1:], method)
                if m[0] > 0:
                    sides[a, b][survey] = side
        one_sided = {s: [0, 0, 0] for s in ('acs', 'cps')}
        for (a, b), values in sides.items():
            example = next(iter(values.values()))
            row = dict(policy=policy, unit_a_type='naics_sector', unit_a=a,
                       unit_b_type='soc_major',
                       unit_b=b)
            for survey in ('cps', 'acs'):
                for key in example:
                    row[survey + '_' + key] = values.get(survey, {'present': False}).get(key)
            row['delta_pp'] = None
            if len(values) == 2:
                row['delta_pp'] = 100 * (values['cps']['share'] - values['acs']['share'])
            else:
                survey, = values
                part = one_sided[survey]
                part[0] += 1
                part[1] += example['n_unweighted']
                part[2] += Decimal(example['cell_weight_sum_exact'])
            yield 'staffing_comparison', row
        for survey, (cells, n, mass) in one_sided.items():
            coverage.append(dict(source=survey, policy=policy, cells=cells, n_unweighted=n,
                weight_sum_exact=str(mass), total=float(mass / (2 if survey == 'acs' else 20))))


def migration(frame, ddi, files, scratch):
    states = {}
    for row in rows(pl.scan_parquet(files['geography_nodes']).filter(level='state')):
        code = row['code']
        require(row['vintage'] == 2025 and row['system'] == 'geography' and
                row['node_id'] == f'geography:2025:state:{code}' and
                ddi['MIGSTA1'][code] == ddi['STATEFIP'][code] == row['title'])
        states[int(code)] = row['node_id']
    require(set(states) == set(range(1, 57)) - {3, 7, 14, 43, 52})
    known = {int(c) for c in ddi['WHYMOVE']} - {0}
    job = {4, 5, 6, 8}
    flags = ('QMIGRAT1', 'QMIGST1B', 'QMIGRAT1G', 'QWHYMOVE')
    fields = ['YEAR', 'AGE', 'MIGRATE1', 'MIGSTA1', 'STATEFIP', 'WHYMOVE', *flags]
    ages = {int(c) for c in ddi['AGE']} - {0}
    nonstates = {int(c) for c in ddi['STATEFIP'] if c not in ddi['MIGSTA1']}
    def movement(r):
        if r['AGE'] not in ages:
            return 'age_ineligible'
        code = r['MIGRATE1']
        if code != 5:
            label = 'unavailable' if code is None else (
                str(code) if str(code) in ddi['MIGRATE1'] else 'undocumented')
            return 'movement:' + label
        if r['MIGSTA1'] not in states:
            return 'origin:' + {None: 'unavailable', 0: 'not_applicable', 91: 'abroad',
                                99: 'same_house'}.get(r['MIGSTA1'], 'out_of_frame')
        if r['STATEFIP'] not in states:
            code = r['STATEFIP']
            label = ('nonstate' if code in nonstates else 'unavailable' if code in (None, 99)
                     else 'out_of_frame')
            return 'destination:' + label
        if r['MIGSTA1'] == r['STATEFIP']:
            return 'same_state'
        return 'nonpositive_weight' if not r['positive'] else 'eligible'

    meta = dict(source='cps', annual=True, count=160, point='ASECWT')
    compressed = frame.with_columns((pl.col('ASECWT') > 0).alias('positive')).group_by(
        *fields, 'positive').agg(pl.len().alias('n'), pl.col('ASECWT').sum().alias('w'))
    stats = defaultdict(lambda: [0, 0])
    populations = ('interstate_movers', 'job_related_interstate_movers')
    for r in rows(compressed):
        geo = movement(r)
        reason = r['WHYMOVE']
        evidence = {'QSTATEFIP': 'QSTATEFIP:unavailable'}
        for flag in flags if reason in known else flags[:3]:
            code = r[flag]
            status = ('unavailable' if code is None else 'nonallocation' if code == 0 else
                      'substate_only' if flag == 'QMIGRAT1G' and code in (2, 3, 4, 5) else
                      'allocated')
            evidence[flag] = flag + ':' + ('' if code is None else str(code) + ':') + status
        for base, policy in product(populations, POLICIES):
            subset = base == populations[1]
            tags = []
            decision = geo
            if decision == 'eligible' and subset and reason not in job:
                decision = 'non_job_reason' if reason in known else 'missing_reason'
            if decision == 'eligible':
                tags.extend(('applicable_evidence', label) for label in evidence.values())
                if policy == 'strict':
                    decision = next((evidence[f] for f in (flags if subset else flags[:3])
                        if r[f] != 0 and not (f == 'QMIGRAT1G' and r[f] in (2, 3, 4, 5))),
                        'eligible')
            if decision == 'eligible':
                decision = 'selected'
                tags.extend(('retained_evidence', label) for label in evidence.values())
                tags.append(('primary_reason', f'{reason:02}' if reason in known
                             else 'missing_reason'))
                if r['AGE'] < 18:
                    tags.append(('age_interpretation', 'minor_household_reason'))
            tags.append(('first_exclusion', decision))
            for kind, why in tags:
                part = stats[r['YEAR'], base, policy, kind, why]
                part[0] += r['n']
                part[1] += r['w']
    for year, base, policy in product((2025, 2026), populations, POLICIES):
        scope = year, base, policy
        for why in job:
            stats.setdefault((*scope, 'primary_reason', f'{why:02}'), [0, 0])
        stats[*scope, 'reference_period', f'march_1_{year-1}_to_{year}_interview'] = (
            stats[*scope, 'first_exclusion', 'selected'])
        eligible = ((pl.col('YEAR') == year) & pl.col('AGE').is_in(ages) &
            (pl.col('MIGRATE1') == 5) & (pl.col('ASECWT') > 0) &
            pl.col('MIGSTA1').is_in(list(states)) & pl.col('STATEFIP').is_in(list(states)) &
            (pl.col('MIGSTA1') != pl.col('STATEFIP')))
        if base == populations[1]:
            eligible &= pl.col('WHYMOVE').is_in(job)
        if policy == 'strict':
            eligible &= ((pl.col('QMIGRAT1') == 0) & (pl.col('QMIGST1B') == 0) &
                         pl.col('QMIGRAT1G').is_in([0, 2, 3, 4, 5]))
            if base == populations[1]:
                eligible &= pl.col('QWHYMOVE') == 0
        selected = frame.filter(eligible).with_columns(pl.lit(str(year)).alias('component'),
            pl.col('MIGSTA1').replace_strict(states).alias('a'),
            pl.col('STATEFIP').replace_strict(states).alias('b'))
        stat = dict(family='migration_flow', source='cps', sample_set=f'asec-{year}',
                    universe=base + ':' + policy, frame='native', vintage='geography-2025',
                    unit_a_type='state', unit_b_type='state')
        yield from paired_products(group_cells(selected, meta, scratch), stat,
                                   ('annual_total', 'forward_share'), [str(year)], 1, 'replicate')
    for (year, base, policy, kind, reason), (count, mass) in stats.items():
        yield diag('cps', year, base, policy, kind, reason, count, mass)
