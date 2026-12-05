'''Stage 13 descriptive V9 calibration of authenticated Stage 12 aggregates.'''

from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from itertools import groupby
from math import ceil, isfinite
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from embedding_data import acs_target_estimation, cps_flow_estimation
from embedding_data import worker_profile_contract as contract
from embedding_data import worker_profile_estimation as estimation
from embedding_data import worker_profile_replicates as bounded
from embedding_data.stage13_inputs import BUNDLES, PinnedRun

STAT = list(estimation.STAT)
SCOPE = ['source', 'family', 'frame', 'sample_set', 'vintage', 'universe', 'unit_a_type',
         'unit_b_type', 'measure']
GRID = (1, 2, 5, 10, 20, 30, 50, 100, 200)
BATCH_ROWS = 8192


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scan(path, name):
    frame = pl.scan_parquet(path)
    require(list(frame.collect_schema().items()) == list(contract.SCHEMAS[name].items()),
            'Stage 12 schema ' + name)
    return frame


def key(row, fields=STAT):
    return tuple(row[field] for field in fields)


def ordered_rows(frame):
    for batch in frame.collect_batches(chunk_size=BATCH_ROWS, maintain_order=True, lazy=True,
                                       engine='streaming'):
        yield from batch.iter_rows(named=True)


def vectors(path, source):
    '''Carry only the current statistic's vector across Arrow batch boundaries.'''
    schema = contract.SCHEMAS['replicates']
    if source != 'acs':
        scan(path, 'replicates')
    columns = [*STAT, 'replicate', 'pool_divisor', 'estimate', 'status', 'reason',
               'numerator_sum_exact', 'denominator_sum_exact']
    with (bounded.reader(path, schema) if source == 'acs' else
          pq.ParquetFile(path, pre_buffer=False)) as reader:
        batches = (bounded.batches(reader) if source == 'acs' else
                   reader.iter_batches(batch_size=BATCH_ROWS, columns=columns, use_threads=False))
        def records():
            for batch in batches:
                yield from pl.from_arrow(batch).select(columns).iter_rows()
        for identity, entries in groupby(records(), key=lambda row: row[:len(STAT)]):
            period = identity[STAT.index('sample_set')]
            require(period in contract.PERIODS, 'replicate sample set')
            survey, width, divisor = contract.PERIODS[period]
            require(identity[STAT.index('source')] == survey, 'replicate source')
            measure = identity[STAT.index('measure')]
            values, reasons = [], []
            for number, row in enumerate(entries, 1):
                i, scale, estimate, status, reason, numerator, denominator = row[len(STAT):]
                denom = Decimal(denominator)
                if measure in estimation.QUARTILES:
                    require(numerator is None and (estimate is None) == (denom <= 0),
                            'quantile replicate mass')
                else:
                    mass = Decimal(numerator)
                    expected = (float(mass / divisor) if measure.endswith('total') else
                                float(mass / denom) if denom else None)
                    require(estimate == expected, 'replicate exact mass')
                require(i == number <= width and scale == divisor, 'replicate ID or divisor')
                if estimate is None:
                    allowed = ('nonpositive_total' if measure in estimation.QUARTILES
                               else 'zero_denominator')
                    require(status == 'undefined' and reason == allowed, 'replicate reason')
                    reasons.append((i, reason))
                else:
                    require(status == 'defined' and reason is None and isfinite(estimate),
                            'replicate status')
                values.append(estimate)
            require(len(values) == width, 'incomplete replicate vector')
            yield identity, values, reasons


def close_enough(actual, expected):
    if actual is None or expected is None:
        return actual is expected
    return abs(actual - expected) <= 1e-8 + 1e-12 * abs(expected)


def mass_point(row):
    cell = Decimal(row['cell_weight_sum_exact'])
    denom = Decimal(row['denominator_weight_sum_exact'])
    if row['measure'] in ('forward_share', 'share'):
        return float(cell / denom) if denom else None
    return float(cell / row['pool_divisor'])


def check_pooled_point(row):
    width = contract.PERIODS[row['sample_set']][1]
    undefined = row['undefined_replicates']
    require(undefined == sorted(set(undefined)) and all(1 <= i <= width for i in undefined),
            'undefined replicate ID domain')
    cell = Decimal(row['cell_weight_sum_exact'])
    denominator = Decimal(row['denominator_weight_sum_exact'])
    divisor = row['pool_divisor']
    require((row['cell_mass'], row['denominator_mass']) ==
            (float(cell / divisor), float(denominator / divisor)), 'pooled exact mass')
    if row['frame'] == 'sector_major':
        expected_reason = ('nonpositive_denominator' if mass_point(row) is None else
                           'no_positive_cell_mass' if not cell else None)
    elif row['measure'] in estimation.QUARTILES:
        expected_reason = 'nonpositive_total' if denominator <= 0 else None
    else:
        expected_reason = 'zero_denominator' if mass_point(row) is None else None
    require(row['point_reason'] == expected_reason and
            row['point_status'] == ('defined' if expected_reason is None else 'undefined'),
            'pooled point reason')


def standard_error(point, values):
    if point is None:
        return None
    if len(values) == 80:
        return acs_target_estimation.replicate_se(point, tuple(values))
    if len(values) == 160:
        return cps_flow_estimation.replicate_se(point, values)
    return cps_flow_estimation.bootstrap_se(values)


def _reconcile(support, replicates, targets, source, observe):
    pool = scan(support, 'support')
    projected = scan(targets, 'targets')
    contract._design_checks(pool, 'support', source)
    contract._design_checks(projected, 'targets', source)
    projected = projected.with_columns(frame=pl.lit('native')).sort(STAT)
    target_rows = ordered_rows(projected)
    rep_rows = vectors(replicates, source)
    checked = 0
    discrepancies = []
    support_only_ids = []
    coverage = defaultdict(Counter)
    previous = None
    for row in ordered_rows(pool.filter(record_kind='pool')):
        identity = key(row)
        require(row['component'] == 'pool' and (previous is None or previous < identity),
                'pooled statistic key')
        previous = identity
        counts = coverage[key(row, SCOPE)]
        counts['pooled_statistics'] += 1
        check_pooled_point(row)
        shared = row['frame'] == 'sector_major'
        defined = row['point_status'] == 'defined'
        target = None
        if defined and not shared:
            target = next(target_rows, None)
            require(target is not None and key(target) == identity, 'target projection coverage')
            require((target['n_unweighted'], target['n_weighted']) ==
                    (row['n_unweighted'], row['cell_mass']), 'target count or mass')
            if row['measure'] not in estimation.QUARTILES:
                require(target['value'] == mass_point(row), 'native point versus exact mass')
        if not shared and not defined:
            counts['support_only'] += 1
            require(row['se_status'] == 'undefined' and row['se_reason'] == 'undefined_point',
                    'undefined native point')
            if ids := row['undefined_replicates']:
                counts['support_only_published_undefined_replicates'] += len(ids)
                support_only_ids.append({**dict(zip(STAT, identity, strict=True)),
                                         'se_reason': row['se_reason'],
                                         'undefined_replicates': ids})
            observe(row, None, None, None)
            continue
        series = next(rep_rows, None)
        require(series is not None and series[0] == identity, 'replicate coverage')
        _, values, reasons = series
        counts['replicate_series'] += 1
        counts['replicate_rows'] += len(values)
        counts['undefined_replicates'] += len(reasons)
        point = mass_point(row) if shared else target['value']
        ids = [i for i, _ in reasons]
        reason = ('undefined_point' if point is None else
                  ','.join(f'{i}:{r}' for i, r in reasons) or None)
        require(row['undefined_replicates'] == ids and reason == row['se_reason'],
                'undefined replicate IDs or reason')
        width = len(values)
        se = standard_error(point, values)
        require(row['se_status'] == ('undefined' if se is None else 'defined'), 'SE status')
        if target:
            method = 'none' if se is None else 'bootstrap' if width == 200 else 'replicate'
            require(target['se_method'] == method, 'target SE method')
            if not close_enough(target['se'], se):
                discrepancies.append({**dict(zip(STAT, identity, strict=True)),
                                      'published_se': target['se'], 'recomputed_se': se})
        weeks = row['unit_b_type'] == 'acs_wkswork2' and row['measure'] in estimation.QUARTILES
        changes = sum(v != point for v in values if v is not None) if weeks else None
        observe(row, target, se, changes)
        checked += 1
    require(next(target_rows, None) is None, 'extra projected target')
    require(next(rep_rows, None) is None, 'extra replicate vector')
    labels = ('pooled_statistics', 'support_only', 'replicate_series', 'replicate_rows',
              'undefined_replicates', 'support_only_published_undefined_replicates')
    return {'series_checked': checked, 'discrepancies': discrepancies,
            'support_only_undefined_replicates': support_only_ids,
            'coverage': [{**dict(zip(SCOPE, scope, strict=True)),
                          **{label: counts[label] for label in labels}}
                         for scope, counts in sorted(coverage.items())]}


def reconcile_uncertainty(support: Path, replicates: Path, targets: Path, *, source: str) -> dict:
    '''Check native and shared series from a single preauthenticated publication.'''
    with localcontext(prec=80):
        return _reconcile(support, replicates, targets, source, lambda *args: None)


def distribution(values):
    ordered = sorted(values)
    return {label: (ordered[max(0, ceil(p * len(ordered) / 100) - 1)] if ordered else None)
            for label, p in [('min', 0), ('p10', 10), ('p25', 25), ('p50', 50),
                             ('p75', 75), ('p90', 90), ('max', 100)]}


def expected_periods(period):
    if period.startswith('monthly'):
        return {s[3:7] + '-' + s[8:10] for s in estimation.SAMPLE_IDS['cps/monthly']}
    if period.startswith('asec-'):
        return {period[-4:]}
    return {'2023', '2024'}


def support_values(row):
    return (row['n_unweighted'], row['denominator_n_unweighted'],
            Decimal(row['cell_weight_sum_exact']), Decimal(row['denominator_weight_sum_exact']))


def period_stats():
    return {'counts': [], 'cell_weight_sum_exact_with_multiplicity': Decimal(0),
            'undefined_point_count': 0, 'point_reasons': Counter(), 'se_reasons': Counter(),
            'undefined_weights': Decimal(0), 'undefined_positions': 0}


def period_receipt(stats):
    counts = stats['counts']
    zero = counts.count(0)
    return {'cell_count': len(counts), 'cell_n_unweighted_with_multiplicity': sum(counts),
            'cell_weight_sum_exact_with_multiplicity':
                str(stats['cell_weight_sum_exact_with_multiplicity']),
            'undefined_point_count': stats['undefined_point_count'],
            'point_reasons': dict(sorted(stats['point_reasons'].items())),
            'se_reasons': dict(sorted(stats['se_reasons'].items())),
            'undefined_cell_weight_sum_exact_with_multiplicity': str(stats['undefined_weights']),
            'undefined_cell_n_unweighted_with_multiplicity': stats['undefined_positions'],
            'zero_cell_count': zero, 'zero_cell_share': zero / len(counts),
            'cell_n_unweighted': distribution(counts)}


def count_grid(cells):
    roster = {origin for origin, _, _, _ in cells}
    result = []
    for cutoff in GRID:
        kept = [(origin, weight) for origin, n, weight, defined in cells
                if defined and n >= cutoff]
        retained = Counter(origin for origin, _ in kept)
        ones = sum(n == 1 for n in retained.values())
        result.append({'minimum': cutoff, 'retained_cells': len(kept),
                       'retained_cell_weight_sum_exact_with_multiplicity':
                           str(sum((w for _, w in kept), Decimal(0))),
                       'groups': {'zero': len(roster) - len(retained), 'one': ones,
                                  'two_or_more': len(retained) - ones}})
    return result


def denominator_receipt(denominators):
    by_period = defaultdict(list)
    for (period, _), values in denominators.items():
        by_period[period].append(values)
    return {period: {'denominators': len(values), 'denominator_n_unweighted':
                     distribution(n for n, _ in values),
                     'denominator_n_unweighted_sum': sum(n for n, _ in values),
                     'denominator_weight_sum_exact': str(sum(w for _, w in values)),
                     'zero_denominator_count': sum(n == 0 for n, _ in values)}
            for period, values in sorted(by_period.items())}


def summarize_support(frame):
    periods = defaultdict(lambda: defaultdict(period_stats))
    cells, recurrence = defaultdict(list), defaultdict(list)
    denominators = defaultdict(dict)
    for _, records in groupby(ordered_rows(frame), key=key):
        parts = {}
        for row in records:
            period = row['component']
            require(period not in parts, 'duplicate support component')
            parts[period] = row
        pool = parts.get('pool')
        require(pool is not None and pool['record_kind'] == 'pool', 'missing pool')
        scope = key(pool, SCOPE)
        divisor = contract.PERIODS[pool['sample_set']][2]
        component_names = set(parts) - {'pool'}
        expected = expected_periods(pool['sample_set']) if pool['frame'] == 'native' else set()
        require(component_names == expected, 'support component roster')
        pooled = support_values(pool)
        if component_names:
            totals = tuple(map(sum, zip(*(support_values(parts[p]) for p in component_names),
                                        strict=True)))
            require(totals == pooled, 'component totals')
        cells[scope].append((pool['unit_a'], pooled[0], pooled[2],
                             pool['point_status'] == 'defined'))
        recurrence[scope].append(sum(parts[p]['n_unweighted'] > 0 for p in component_names))
        for period, row in parts.items():
            require(row['record_kind'] == ('pool' if period == 'pool' else 'component'),
                    'support record kind')
            for field in ('point_status', 'point_reason', 'se_status', 'se_reason',
                          'undefined_replicates'):
                require(row[field] == pool[field], 'component pooled status')
            n, dn, weight, denom = support_values(row)
            require(row['pool_divisor'] == divisor and
                    (row['cell_mass'], row['denominator_mass']) ==
                    (float(weight / divisor), float(denom / divisor)), 'exact support mass')
            stats = periods[scope][period]
            stats['counts'].append(n)
            stats['cell_weight_sum_exact_with_multiplicity'] += weight
            stats['undefined_point_count'] += row['point_status'] == 'undefined'
            if row['point_reason']:
                stats['point_reasons'][row['point_reason']] += 1
                stats['undefined_weights'] += weight
                stats['undefined_positions'] += n
            if row['se_reason']:
                stats['se_reasons'][row['se_reason']] += 1
            # Each released profile has one denominator per origin and feature. The same
            # origin margin also underlies the paired total and share of a flow.
            margins = denominators[scope[:-1]]
            pair = (period, pool['unit_a'])
            require(margins.setdefault(pair, (dn, denom)) == (dn, denom),
                    'inconsistent distribution denominator')
    scopes = [{**dict(zip(SCOPE, scope, strict=True)),
               'pool_divisor': contract.PERIODS[scope[SCOPE.index('sample_set')]][2],
               'periods': {p: period_receipt(s) for p, s in sorted(parts.items())},
               'component_recurrence': distribution(recurrence[scope]),
               'count_grid': count_grid(cells[scope])}
              for scope, parts in sorted(periods.items())]
    margins = [{**dict(zip(SCOPE[:-1], scope, strict=True)), 'periods': denominator_receipt(d)}
               for scope, d in sorted(denominators.items())]
    return scopes, margins


def record_shared_side(evidence, row, point, se):
    pair = (row['universe'].rsplit(':', 1)[-1], *key(row, contract.comparison.PAIR))
    fields = ('n_unweighted', 'denominator_n_unweighted',
              'cell_weight_sum_exact', 'denominator_weight_sum_exact')
    support = {'present': True, 'denominator': row['denominator_mass'],
               **{k: row[k] for k in fields}}
    side = evidence.setdefault((pair, row['source']), support.copy())
    require(all(side[k] == v for k, v in support.items()), 'shared measure support mismatch')
    label = 'share' if row['measure'] == 'forward_share' else 'total'
    require(label not in side, 'duplicate shared measure')
    side.update({label: point, label + '_se': se})


def compare_shared(frame, evidence):
    published = []
    counts = dict(both=0, acs_only=0, cps_only=0)
    seen = set()
    for row in ordered_rows(frame):
        pair = key(row, contract.KEYS['staffing_comparison'])
        require(pair not in seen, 'duplicate staffing comparison')
        seen.add(pair)
        sides = {}
        for survey in ('acs', 'cps'):
            side = evidence.get((pair, survey), {'present': False})
            sides[survey] = side
            for field in contract.comparison.SIDE:
                actual = row[survey + '_' + field]
                require(not side['present'] or field in side, 'missing shared measure')
                expected = side.get(field)
                match = (close_enough(actual, expected) if field.endswith('_se')
                         else actual == expected)
                require(match, 'staffing comparison ' + survey + ' ' + field)
        acs, cps = sides.values()
        require(acs['present'] or cps['present'], 'empty shared pair')
        case = 'both' if acs['present'] and cps['present'] else ('acs_only' if acs['present']
                                                                else 'cps_only')
        counts[case] += 1
        delta = 100 * (cps['share'] - acs['share']) if case == 'both' else None
        require(row['delta_pp'] == delta, 'staffing comparison delta')
        published.append({**row, 'case': case})
    require(seen == {pair for pair, _ in evidence}, 'missing staffing comparison')
    return {'status': 'descriptive', 'case_counts': counts, 'pairs': published}


def check_registries(members, support):
    registry = scan(members['units.parquet'], 'units').select('unit_type', 'unit')
    features = scan(members['features.parquet'], 'features').select('source', 'feature')
    for registry_frame in (registry, features):
        require(registry_frame.select(pl.struct(pl.all()).is_duplicated().any()).collect().item()
                is False, 'duplicate registry key')
    for side in 'ab':
        endpoints = support.select(pl.col(f'unit_{side}_type').alias('unit_type'),
                                   pl.col(f'unit_{side}').alias('unit')).unique()
        require(endpoints.join(registry, on=['unit_type', 'unit'], how='anti').limit(1)
                .collect().is_empty(), 'typed endpoint registry')
    required = support.filter(family='worker_profile').select(
        'source', pl.col('unit_b_type').alias('feature')).unique()
    require(required.join(features, on=['source', 'feature'], how='anti').limit(1)
            .collect().is_empty(), 'profile feature registry')


def precision_receipt(records, measure):
    points = [point for point, _, _, _, _ in records if point is not None]
    errors = [se for _, se, _, _, _ in records if se is not None]
    relative = [se / point for point, se, _, _, _ in records if se is not None and
                point is not None and point > 0 and measure not in estimation.QUARTILES]
    flags = Counter(flag for _, _, _, labels, _ in records for flag in labels)
    return {'point': distribution(points), 'null_points': len(records) - len(points),
            'zero_points': points.count(0),
            'tied_points_beyond_first': len(points) - len(set(points)),
            'se_native_units': distribution(errors), 'relative_se': distribution(relative),
            'se_counts': {'null': len(records)-len(errors), 'zero': errors.count(0),
                          'positive': sum(se > 0 for se in errors)},
            'changed_replicate_weeks_bands': sum(n for _, _, n, _, _ in records if n is not None),
            'published_flags': dict(sorted(flags.items()))}


def measure_v9(acs: PinnedRun, cps: PinnedRun) -> dict:
    '''Measure the two authenticated publications and retain their detached identities.'''
    with localcontext(prec=80):
        return _measure(acs, cps)


def _measure(acs, cps):
    scopes, margins, shared, reconciliation, pins = [], [], {}, {}, {}
    for survey, run in [('acs', acs), ('cps', cps)]:
        require(run.whole and BUNDLES.get(run.key) == survey, 'wrong Stage 12 publication')
        members = run.members
        support = scan(members['support.parquet'], 'support')
        check_registries(members, support)
        unit_labels = {key(r, ['source', 'feature']): r['pay_units']
                       for r in ordered_rows(scan(members['features.parquet'], 'features'))}
        local, denominators = summarize_support(support)
        measurements = defaultdict(list)

        def observe(row, target, se, changes):
            point = target['value'] if target else None
            if row['frame'] == 'sector_major' and row['point_status'] == 'defined':
                point = mass_point(row)
                record_shared_side(shared, row, point, se)
            measurements[key(row, SCOPE)].append((point, se, changes, target['flags']
                                                  if target else [], row['n_unweighted']))

        reconciliation[survey] = _reconcile(
            members['support.parquet'], members['replicates.parquet'], members['targets.parquet'],
            survey, observe)
        for scope in local:
            records = measurements[key(scope, SCOPE)]
            if scope['measure'] in estimation.QUARTILES:
                scope['native_se_unit'] = unit_labels[scope['source'], scope['unit_b_type']]
            else:
                scope['native_se_unit'] = ('share' if scope['measure'].endswith('share')
                                           else 'weighted positions')
            scope['base_universe'], scope['policy'] = scope['universe'].rsplit(':', 1)
            scope['endpoint_margin_applies'] = scope['measure'] not in estimation.QUARTILES
            scope['precision'] = precision_receipt(records, scope['measure'])
            for period in scope['periods'].values():
                mass = Decimal(period['cell_weight_sum_exact_with_multiplicity'])
                period['cell_mass_with_multiplicity'] = str(mass / scope['pool_divisor'])
            for item in scope['count_grid']:
                retained = [r for r in records if r[0] is not None and r[-1] >= item['minimum']]
                item['precision'] = precision_receipt(retained, scope['measure'])
                weight = Decimal(item['retained_cell_weight_sum_exact_with_multiplicity'])
                item['retained_cell_mass_with_multiplicity'] = str(weight / scope['pool_divisor'])
        scopes.extend(local)
        margins.extend(denominators)
        pins[survey] = {'run_id': run.run_id, 'sha256': run.pin}
    comparison = compare_shared(scan(cps.members['staffing_comparison.parquet'],
                                     'staffing_comparison'), shared)
    return {'schema': 'stage13-v9-v1', 'publications': pins,
            'scopes': sorted(scopes, key=lambda s: key(s, SCOPE)),
            'denominators': sorted(margins, key=lambda s: key(s, SCOPE[:-1])),
            'shared_staffing': comparison, 'reconciliation': reconciliation}
