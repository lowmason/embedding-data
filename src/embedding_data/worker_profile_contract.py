'''Sorted, bounded serialization and relational checks for Stage 12 aggregate evidence.'''

import shutil
from bisect import bisect_right
from contextlib import ExitStack, closing
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from embedding_data import cps_staffing_comparison as comparison
from embedding_data import target_contract
from embedding_data import worker_profile_estimation as est
from embedding_data import worker_profile_replicates as replicas
from embedding_data.acs_wage_bundle import ordered_compare

VERSION = 'worker-profiles-v1'
BATCH = 8192
MAPPING = {f'staffing_{k}': v for k, v in comparison.MAPPING_SCHEMA.items()
           if k not in ('unit_type', 'unit')}
SCHEMAS = {**est.SCHEMAS, 'units': {**est.UNIT_SCHEMA, **MAPPING},
           'staffing_comparison': comparison.COMPARISON_SCHEMA}
KEYS = {**est.KEYS, 'staffing_comparison': ['policy', *comparison.PAIR]}
NULLABLE = {
    'targets': {'se'},
    'units': set(SCHEMAS['units']) - {'unit_type', 'unit', 'kind', 'label'},
    'features': {'label', 'pay_units', 'reference_period', 'topcode'},
    'support': {'point_reason', 'se_reason'},
    'replicates': {'numerator_sum_exact', 'estimate', 'reason'},
    'diagnostics': {'weight_sum_exact', 'weighted_mass'},
    'staffing_comparison': set(comparison.COMPARISON_SCHEMA) - {
        'policy', *comparison.PAIR, 'acs_present', 'cps_present'},
}
PERIODS = {'annual-core-2023-2024': ('acs', 80, 2),
           'monthly-2025-01-through-2026-09': ('cps', 200, 20),
           **{f'asec-{year}': ('cps', 160, 1) for year in (2025, 2026)}}


def tables(bundle):
    return tuple(est.SCHEMAS) + (('staffing_comparison',) if bundle == 'cps' else ())


def _batches(frame):
    return frame.collect_batches(chunk_size=BATCH, engine='streaming', maintain_order=True,
                                 lazy=True)


def _refuse(condition, reason):
    if not condition:
        raise ValueError(reason)


def _file_batches(file):
    with pq.ParquetFile(file, pre_buffer=False) as reader:
        for batch in reader.iter_batches(batch_size=BATCH):
            if batch.num_rows:
                est.observe('report_batch', rows=batch.num_rows, size=batch.nbytes)
                with est.buffer('report_readers', size=batch.nbytes):
                    yield pl.from_arrow(batch)


def _merged_batches(files, keys):
    '''Merge sorted fragments, holding one batch and its keys per input.'''
    with ExitStack() as scope:
        streams = [scope.enter_context(closing(_file_batches(f))) for f in files]
        pending = {}

        def advance(i):
            batch = next(streams[i], None)
            if batch is None:
                pending.pop(i, None)
            else:
                pending[i] = batch, batch.select(keys).rows(), 0

        for i in range(len(streams)):
            advance(i)
        while pending:
            order = sorted(pending, key=lambda i: pending[i][1][pending[i][2]])
            i = order[0]
            batch, values, start = pending[i]
            end = len(values)
            if len(order) > 1:
                _, other, offset = pending[order[1]]
                end = bisect_right(values, other[offset], lo=start)
            _refuse(end > start, 'fragment_order')
            yield batch.slice(start, end - start)
            if end == len(values):
                advance(i)
            else:
                pending[i] = batch, values, end


def write_tables(bundle, fragments, destination, work):
    mapping = None
    if bundle == 'cps':
        file, = [part['staffing_mapping'] for part in fragments if 'staffing_mapping' in part]
        # This registry has at most one row per released native code and survey.
        mapping = pl.read_parquet(file).rename({k.removeprefix('staffing_'): k for k in MAPPING})
    first_batch = True
    for name in tables(bundle):
        files = [part[name] for part in fragments if name in part]
        arrow = pl.DataFrame(schema=SCHEMAS[name]).to_arrow().schema
        dest = destination / (name + '.parquet')
        if bundle == 'acs' and name == 'replicates':
            # The SQLite primary key already orders the one ACS fragment. Retain its
            # witnessed plain-encoded groups through immutable bundle publication.
            source, = files
            with replicas.reader(source, SCHEMAS[name]) as reader:
                est.observe('replicate_io', operation='publish', rows=reader.metadata.num_rows,
                            groups=reader.num_row_groups)
            with source.open('rb') as inp, dest.open('xb') as out:
                shutil.copyfileobj(inp, out, length=1 << 20)
            continue
        with (pq.ParquetWriter(dest, arrow, compression='zstd') as writer,
              est.buffer('report_writers')):
            for batch in _merged_batches(files, KEYS[name]):
                if name == 'units':
                    batch = (batch.join(mapping, on=KEYS[name], how='left', maintain_order='left')
                             if mapping is not None else batch.with_columns(
                                 pl.lit(None, dtype).alias(k) for k, dtype in MAPPING.items()))
                if name == 'targets':
                    # The shared writer's uniqueness validation is bounded to this slice.
                    block = work / 'canonical-target-block.parquet'
                    target_contract.write_targets(batch, block)
                    batch = pl.read_parquet(block)
                    est.observe('before_cleanup')
                    block.unlink()
                with est.buffer('report_writer_batch', size=batch.estimated_size()):
                    writer.write_table(batch.to_arrow())
                if first_batch:
                    est.observe('phase', name='final_sort_active')
                    first_batch = False


def _valid_order(table, frame):
    _refuse(list(frame.collect_schema().items()) == list(SCHEMAS[table].items()), 'table_schema')
    return _ordered_count(table, _batches(frame))


def _ordered_count(table, batches):
    keys = KEYS[table]
    required = [k for k in SCHEMAS[table] if k not in NULLABLE[table]]
    previous = None
    count = 0
    last_stat = None
    last_id = 0
    for batch in batches:
        if batch.is_empty():
            continue
        _refuse(not any(batch.select(required).null_count().row(0)), 'table_null')
        ordered = batch.select(keys)
        _refuse(ordered.equals(ordered.sort(keys)) and ordered.n_unique() == batch.height and
                (previous is None or previous < ordered.row(0)), 'table_key')
        if table == 'replicates':
            stat = batch.select(*est.STAT)
            first = ordered['replicate'][0]
            _refuse(first == (last_id + 1 if stat.row(0) == last_stat else 1), 'replicate_id')
            if batch.height > 1:
                identity = pl.struct(list(est.STAT))
                changes = batch.select(identity.ne(identity.shift(1)).alias('changed'),
                                       pl.col('replicate').cast(pl.Int64).diff().alias('step'),
                                       pl.col('replicate'))[1:]
                changed, step, number = [pl.col(k) for k in changes.columns]
                _refuse(not changes.select(pl.when(changed).then(number != 1)
                        .otherwise(step != 1).any()).item(), 'replicate_id')
            last_stat, last_id = stat.row(-1), ordered['replicate'][-1]
        previous = ordered.row(-1)
        count += batch.height
    return count


def _family_design(name, source, shared):
    family, measure = pl.col('family'), pl.col('measure')
    a, b = pl.col('unit_a_type'), pl.col('unit_b_type')
    base = pl.col('universe').str.split(':').list.first()
    if name.startswith('asec-'):
        return (~shared & (family == 'migration_flow') & (a == 'state') & (b == 'state')
                & (pl.col('unit_a') != pl.col('unit_b'))
                & base.is_in(['interstate_movers', 'job_related_interstate_movers'])
                & measure.is_in(['annual_total', 'forward_share']))
    industry, occupation = (f'{source}_{axis}_category' for axis in ('industry', 'occupation'))
    profile = (~shared & (family == 'worker_profile') & a.is_in([industry, occupation])
               & b.str.starts_with(source + '_') & measure.is_in(['share', *est.QUARTILES])
               & base.is_in(['civilian_employed', 'private_wage_salary'] if source == 'acs'
                            else ['earner_study']))
    native_pair = (a == industry) & (b == occupation) & pl.lit(source == 'cps')
    shared_pair = (a == 'naics_sector') & (b == 'soc_major')
    staffing = ((family == 'staffing_pattern') & (base == 'civilian_employed')
                & ((shared & shared_pair) | (~shared & native_pair))
                & measure.is_in(['forward_share', 'annual_average_total' if source == 'acs'
                                 else 'monthly_average_total']))
    return profile | staffing


def _design_checks(frame, table, bundle):
    period = pl.col('sample_set')
    valid = pl.lit(False)
    for name, (source, width, divisor) in PERIODS.items():
        if bundle == 'acs' and source != 'acs':
            continue
        shared = pl.lit(False) if table == 'targets' else pl.col('frame') == 'sector_major'
        rule = ((period == name) & (pl.col('source') == source)
                & _family_design(name, source, shared))
        if table != 'targets':
            rule &= (pl.col('pool_divisor') == divisor)
            rule &= (((pl.col('frame') == 'native') & (pl.col('source') == bundle)) |
                     (shared & pl.lit(bundle == 'cps')))
            if table == 'replicates':
                rule &= pl.col('replicate').is_between(1, width)
        else:
            method = 'bootstrap' if width == 200 else 'replicate'
            rule &= ((pl.col('source') == bundle)
                     & pl.col('flags').list.contains('size_gate_pending')
                     & pl.col('se_method').is_in(['none', method]))
        valid |= rule
    valid &= pl.col('universe').str.contains(r'^[a-z_]+:(strict|sensitivity)$')
    _refuse(not frame.select((~valid.fill_null(False)).any()).collect(engine='streaming').item(),
            'statistic_design')


def _equal(left, right):
    with est.buffer('report_readers', count=2):
        check = ordered_compare(left, right, chunk_size=BATCH)
    return check['schema_equal'] and check['values_equal']


def _feature_membership(bundle, frames):
    # Target and replicate feature keys are checked against support below. Include
    # component and undefined support, unused endpoints, and unavailability diagnostics.
    documented = pl.lit('documented').alias('availability')
    units = frames['units'].filter(kind='profile_feature').select(
        pl.lit(bundle).alias('source'), pl.col('unit_type').alias('feature'), documented)
    support = frames['support'].filter(family='worker_profile').select(
        'source', pl.col('unit_b_type').alias('feature'), documented)
    diagnostics = frames['diagnostics'].filter(family='worker_profile').select(
        'source', 'feature', pl.when(pl.col('reason') == 'source_feature_unavailable')
        .then(pl.lit('unavailable')).otherwise(pl.lit('documented')).alias('availability'))
    keys = ['source', 'feature', 'availability']
    referenced = pl.concat([units, support, diagnostics]).unique().sort(keys)
    _refuse(_equal(referenced, frames['features'].select(keys)), 'feature_registry')


def _comparison_membership(pool, paired):
    keys = KEYS['staffing_comparison']
    shared = (pool.filter(frame='sector_major', point_status='defined')
              .with_columns(pl.col('universe').str.split(':').list.last().alias('policy')))
    # Each supported side contributes one presence flag, irrespective of its number of measures.
    sides = ['acs_present', 'cps_present']
    expected = (shared.group_by(keys).agg((pl.col('source') == source).any().alias(flag)
                for source, flag in zip(('acs', 'cps'), sides, strict=True)).sort(keys))
    _refuse(_equal(expected.select(*keys, *sides), paired.select(*keys, *sides)),
            'comparison_support')


def _acs_replica_checks(file, supported):
    # Exactly matching each series start to one ordered pooled statistic, consecutive
    # IDs in [1,80], and 80 rows per expected statistic proves both endpoints.
    keys = (key for frame in _batches(supported.select(*est.STAT)) for key in frame.iter_rows())
    expected = 0
    def checked(reader):
        nonlocal expected
        for arrow in replicas.batches(reader):
            batch = pl.from_arrow(arrow)
            _design_checks(batch.lazy(), 'replicates', 'acs')
            for key in batch.filter(replicate=1).select(*est.STAT).iter_rows():
                _refuse(key == next(keys, None), 'replicate_coverage')
                expected += 1
            yield batch
    with replicas.reader(file, SCHEMAS['replicates']) as reader:
        count = _ordered_count('replicates', checked(reader))
        _refuse(next(keys, None) is None and count == 80 * expected, 'replicate_coverage')
        est.observe('replicate_io', operation='validate', rows=count, groups=reader.num_row_groups)
    return count


def summarize(bundle, directory: Path, design):
    frames = {n: pl.scan_parquet(directory / (n + '.parquet')) for n in tables(bundle)
              if bundle != 'acs' or n != 'replicates'}
    counts = {n: _valid_order(n, frame) for n, frame in frames.items()}
    targets, support = frames['targets'], frames['support']
    for name in ('support', 'replicates', 'targets'):
        if name in frames:
            _design_checks(frames[name], name, bundle)
    _feature_membership(bundle, frames)
    units = frames['units'].select('unit_type', 'unit')
    for side in 'ab':
        endpoints = support.select(pl.col('unit_' + side + '_type').alias('unit_type'),
                                   pl.col('unit_' + side).alias('unit'))
        _refuse(endpoints.join(units, on=['unit_type', 'unit'], how='anti').limit(1)
                .collect(engine='streaming').is_empty(), 'unit_membership')
    pool = support.filter(record_kind='pool', component='pool')
    if bundle == 'cps':
        _comparison_membership(pool, frames['staffing_comparison'])
    native = pool.filter(frame='native', point_status='defined')
    method = (pl.when(pl.col('se_status') != 'defined').then(pl.lit('none'))
              .when(pl.col('sample_set').str.starts_with('monthly')).then(pl.lit('bootstrap'))
              .otherwise(pl.lit('replicate')))
    # Holding se_method constant leaves both streams in statistic-key order.
    for label in ('replicate', 'bootstrap', 'none'):
        actual = targets.filter(se_method=label).select(*est.STAT_KEY, 'n_unweighted',
                                                        'n_weighted')
        matched = native.filter(method == label).select(*est.STAT_KEY, 'n_unweighted',
                                                     pl.col('cell_mass').alias('n_weighted'))
        _refuse(_equal(actual, matched), 'target_support')
    # Every design has unique ordered IDs within [1, B]. Summing B for each supported
    # statistic plus equality of first/last statistic keys proves complete series coverage.
    expected = pool.filter((pl.col('frame') == 'sector_major') |
                           (pl.col('point_status') == 'defined'))
    if bundle == 'acs':
        counts['replicates'] = _acs_replica_checks(directory / 'replicates.parquet', expected)
    else:
        reps = frames['replicates']
        widths = {n: width for n, (_, width, _) in PERIODS.items()}
        total = expected.select(pl.col('sample_set').replace_strict(widths, return_dtype=pl.UInt64)
                                .sum()).collect(engine='streaming').item()
        _refuse(total == counts['replicates'] and
                _equal(expected.select(*est.STAT), reps.filter(replicate=1).select(*est.STAT))
                and _equal(expected.select(*est.STAT), reps.filter(pl.col('replicate') ==
                           pl.col('sample_set').replace_strict(widths)).select(*est.STAT)),
                'replicate_coverage')
    definitions = ['source', 'family', 'sample_set', 'universe', 'unit_a_type', 'unit_b_type',
                   'measure', 'se_method']
    products = targets.group_by(definitions).len().sort(definitions).collect(engine='streaming')
    support_keys = ['frame', *definitions[:-1], 'point_status', 'point_reason', 'se_status',
                    'se_reason']
    # Count statistics by cause. Support retains the individual replicate IDs and reasons.
    cause = (pl.col('se_reason').str.replace_all(r'\b\d+:', '').str.split(',')
             .list.unique().list.sort().list.join(','))
    availability = (pool.with_columns(cause).group_by(support_keys).len().sort(support_keys)
                    .collect(engine='streaming'))
    reasons = ['source', 'family', 'component', 'axis', 'base_universe', 'policy',
               'feature', 'partition_kind', 'reason']
    # Rollup diagnostics contain both a national total and its sector breakdown.
    # Use the national row once in the report. The table retains every sector row.
    national = frames['diagnostics'].filter((pl.col('feature') != 'sector_major') |
                                            (pl.col('unit_a') == 'all'))
    losses = (national.group_by(reasons).agg(pl.len().alias('records'),
                                             pl.col('n_unweighted').sum())
              .sort(reasons).collect(engine='streaming'))
    return dict(contract=VERSION, bundle=bundle, tables=counts, products=products.to_dicts(),
                designs={period: dict(source=s, replicates=n, pool_divisor=d) for period,
                         (s, n, d) in PERIODS.items() if s == bundle or bundle == 'cps'},
                support_availability=availability.to_dicts(), diagnostic_counts=losses.to_dicts(),
                **design)
