'''Bounded exact distributions and aggregate Parquet fragments for worker profiles.'''

import heapq
import json
import os
import sqlite3
from collections import defaultdict
from contextlib import ExitStack, closing, contextmanager
from contextvars import ContextVar
from decimal import Decimal, localcontext
from itertools import batched, groupby
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq

from embedding_data import worker_profile_replicates as replicas
from embedding_data.acs_mapping_contract import CODE_SCHEMA
from embedding_data.acs_target_estimation import replicate_se
from embedding_data.cps_flow_estimation import bootstrap_se
from embedding_data.cps_flow_units import UNIT_SCHEMA as CPS_UNIT_SCHEMA
from embedding_data.target_contract import TARGET_KEY_COLUMNS, TARGET_SCHEMA
from embedding_data.worker_profile_inputs import SAMPLE_IDS

SOURCE_BATCH = int(os.environ.get('WORKER_PROFILE_SOURCE_BATCH', 16_384))
REPLICATE_BLOCK = int(os.environ.get('WORKER_PROFILE_REPLICATE_BLOCK', 8))
MERGE_FAN_IN = int(os.environ.get('WORKER_PROFILE_MERGE_FAN_IN', 8))
IO_ROWS = 1024
# The guard installs a process-local observer. Normal publication uses identical calculations.
OBSERVER = ContextVar('stage12_resource_observer', default=None)


def observe(event, **values):
    if observer := OBSERVER.get():
        observer(event, **values)


@contextmanager
def buffer(kind, *, count=1, size=0):
    observer = OBSERVER.get()
    if observer:
        observer('buffer', kind=kind, count=count, size=size)
    try:
        yield
    finally:
        if observer:
            observer('buffer', kind=kind, count=-count, size=-size)


S, U, F = pl.String, pl.UInt64, pl.Float64
STAT_KEY = [name for name in TARGET_KEY_COLUMNS if name != 'se_method']
STAT = {'frame': S, **{name: TARGET_SCHEMA[name] for name in STAT_KEY}}
SUPPORT_SCHEMA = {
    **STAT, 'record_kind': S, 'component': S, 'pool_divisor': pl.UInt8,
    'n_unweighted': U, 'denominator_n_unweighted': U, 'cell_weight_sum_exact': S,
    'denominator_weight_sum_exact': S, 'cell_mass': F, 'denominator_mass': F,
    'point_status': S, 'point_reason': S, 'se_status': S, 'se_reason': S,
    'undefined_replicates': pl.List(pl.UInt16),
}
REPLICATE_SCHEMA = {
    **STAT, 'replicate': pl.UInt16, 'pool_divisor': pl.UInt8,
    'numerator_sum_exact': S, 'denominator_sum_exact': S, 'estimate': F, 'status': S, 'reason': S,
}
DIAGNOSTIC_KEYS = ['source', 'family', 'component', 'axis', 'base_universe', 'policy',
                   'feature', 'unit_a', 'partition_kind', 'reason']
DIAGNOSTIC_SCHEMA = {**dict.fromkeys(DIAGNOSTIC_KEYS, S), 'n_unweighted': U, 'weight_sum_exact': S,
                     'weighted_mass': F, 'reference_locators': pl.List(S)}
UNIT_SCHEMA = {'unit_type': S, 'unit': S, 'kind': S, 'label': S,
               **{'code_' + n: dtype for n, dtype in CODE_SCHEMA.items()},
               **{'cps_' + n: dtype for n, dtype in CPS_UNIT_SCHEMA.items()
                  if n not in ('unit_type', 'unit', 'label')}}
FEATURE_SCHEMA = {
    'source': S, 'feature': S, 'source_field': S, 'label': S, 'value_kind': S,
    'categories_json': S, 'released_categories_json': S, 'probabilities': pl.List(F),
    'pay_units': S, 'reference_period': S, 'topcode': S, 'availability': S,
    'applicable_flags': pl.List(S), 'rule_version': S, 'reference_locators': pl.List(S),
    'instructions': pl.List(S),
}
SCHEMAS = {'targets': TARGET_SCHEMA, 'support': SUPPORT_SCHEMA, 'replicates': REPLICATE_SCHEMA,
           'diagnostics': DIAGNOSTIC_SCHEMA, 'units': UNIT_SCHEMA, 'features': FEATURE_SCHEMA}
KEYS = {'targets': TARGET_KEY_COLUMNS, 'support': [*STAT, 'record_kind', 'component'],
        'replicates': [*STAT, 'replicate'], 'diagnostics': DIAGNOSTIC_KEYS,
        'units': ['unit_type', 'unit'], 'features': ['source', 'feature']}
CONFIG = ['unit_a_type', 'axis', 'base_universe', 'policy', 'feature', 'kind']
DESIGNS = {'acs': (80, 2, 'annual-core-2023-2024', 'acs-native', 'replicate'),
           'monthly': (200, 20, 'monthly-2025-01-through-2026-09', 'cps-native', 'bootstrap')}
QUARTILES = ('quantile_25', 'quantile_50', 'quantile_75')


def scaled_mass(value, divisor):
    '''Round once on publication, after dividing the exact pooled weight.'''
    with localcontext() as context:
        # The exact accumulator holds up to 58 digits. Divisors 1, 2 and 20 terminate.
        context.prec = 64
        return float(Decimal(value) / divisor)


def _write_rows(path, schema, rows):
    arrow = pl.DataFrame(schema=schema).to_arrow().schema
    with pq.ParquetWriter(path, arrow, compression='zstd') as writer:
        for batch in batched(rows, IO_ROWS):
            table = pl.DataFrame(batch, schema=schema, orient='row').to_arrow()
            writer.write_table(table)


class Fragments:
    '''Use disk-backed ordered keys to stream nested aggregate payloads to typed Parquets.'''

    def __init__(self, db, names, *, acs_series=False):
        self.acs_series = acs_series
        if acs_series:
            db.execute('PRAGMA mmap_size=0')
            db.execute('PRAGMA cache_spill=ON')
        self.db = db
        self.names = tuple(names)
        # Store a complete series once under its statistic key. Repeating long lookup
        # IDs and product strings for every survey replicate would dominate scratch usage.
        self.keys = {n: list(STAT) if n == 'replicates' else KEYS[n] for n in self.names}
        self.fields = {n: [f for f in SCHEMAS[n] if f not in self.keys[n]] for n in self.names}
        self.pending = {name: [] for name in self.names}
        for name in self.names:
            cols = self._columns(name)
            db.execute(f'CREATE TABLE {name} ({cols}, payload, PRIMARY KEY ({cols})) '
                       'WITHOUT ROWID')

    def _columns(self, name):
        return ','.join('k' + str(i) for i in range(len(self.keys[name])))

    def _append(self, name, row, values):
        self.pending[name].append((*[row[n] for n in self.keys[name]],
                                   json.dumps(values, allow_nan=False, separators=(',', ':'))))
        if len(self.pending[name]) >= (8 if name == 'replicates' else IO_ROWS):
            self.flush(name)

    def add(self, name, row):
        if name == 'replicates':
            raise ValueError('add a complete ordered series with add_replicates')
        self._append(name, row, [row.get(n) for n in self.fields[name]])

    def add_replicates(self, stat, rows):
        if self.acs_series:
            replicas.check_strings(stat.values())
        values = []
        for row in rows:
            if self.acs_series:
                if len(values) >= replicas.SERIES_ROWS:
                    raise ValueError('ACS replicate vector length')
                replicas.check_strings(row.values())
            values.append([row[n] for n in self.fields['replicates']])
        if self.acs_series and len(values) != replicas.SERIES_ROWS:
            raise ValueError('ACS replicate vector length')
        self._append('replicates', stat, values)

    def flush(self, name):
        marks = ','.join('?' for _ in range(len(self.keys[name]) + 1))
        self.db.executemany(f'INSERT INTO {name} VALUES ({marks})', self.pending[name])
        self.pending[name].clear()

    def _ordered(self, name):
        cols = self._columns(name)
        for record in self.db.execute(f'SELECT {cols},payload FROM {name} ORDER BY {cols}'):
            key = dict(zip(self.keys[name], record[:-1], strict=True))
            payload = json.loads(record[-1])
            for values in payload if name == 'replicates' else (payload,):
                yield key | dict(zip(self.fields[name], values, strict=True))

    def finish(self, scratch):
        paths = {}
        for name in self.names:
            self.flush(name)
            paths[name] = scratch / (name + '.parquet')
            if self.acs_series and name == 'replicates':
                replicas.write(paths[name], SCHEMAS[name], KEYS[name], self._ordered(name),
                               observe)
            else:
                _write_rows(paths[name], SCHEMAS[name], self._ordered(name))
        observe('before_cleanup')
        return paths


def disk_store(path):
    db = sqlite3.connect(path)
    db.execute('PRAGMA cache_size=-8192')
    db.execute('PRAGMA temp_store=FILE')
    return db


@contextmanager
def tracked_store(path):
    with closing(disk_store(path)) as db:
        cache_kib, = db.execute('PRAGMA cache_size').fetchone()
        with buffer('sqlite_caches', size=-cache_kib * 1024):
            yield db


def _mass_rows(source):
    def tuples(batch):
        with buffer('merge_readers', size=batch.nbytes):
            yield from zip(*(col.to_pylist() for col in batch.columns), strict=True)
    if isinstance(source, pa.Table):
        for batch in source.to_batches(max_chunksize=IO_ROWS):
            yield from tuples(batch)
    else:
        with pq.ParquetFile(source, pre_buffer=False) as reader:
            for batch in reader.iter_batches(batch_size=IO_ROWS):
                yield from tuples(batch)


def _mass_key(row):
    unit, value, component = row[:3]
    return unit, value is not None, value, component


def _merge_runs(paths, schema, dest):
    def merged():
        with ExitStack() as scope:
            streams = [scope.enter_context(closing(_mass_rows(p))) for p in paths]
            for _, ties in groupby(heapq.merge(*streams, key=_mass_key), key=_mass_key):
                first = next(ties)
                sums = list(first[3:])
                for row in ties:
                    sums = [a + b for a, b in zip(sums, row[3:], strict=True)]
                yield (*first[:3], *sums)
    with pq.ParquetWriter(dest, schema, compression='zstd') as writer, buffer('merge_writers'):
        for batch in batched(merged(), IO_ROWS):
            arrays = [pa.array(column, type=field.type) for column, field in
                      zip(zip(*batch, strict=True), schema, strict=True)]
            table = pa.Table.from_arrays(arrays, schema=schema)
            with buffer('writer_batch', size=table.nbytes):
                writer.write_table(table)
    observe('merge', path=dest, readers=len(paths))
    for path in paths:
        observe('remove_spill', path=path)
        path.unlink()


def _sorted_masses(rows, weights, work):
    keys = ['unit_a', 'value', 'component']
    projected = rows.select(*keys, *weights)
    chunks = projected.collect_batches(chunk_size=SOURCE_BATCH, engine='streaming', lazy=True)

    def aggregate(batch):
        observe('scanner', rows=batch.height, size=batch.estimated_size())
        if any(batch[n].null_count() for n in ['unit_a', 'component', *weights]):
            raise ValueError('null unit, component or weight in worker distribution')
        if 'point' in weights and batch['point'].min() < 0:
            raise ValueError('negative point weight')
        # Arrow's Decimal256 sum accommodates all Decimal128 inputs times UInt64 positions.
        table = batch.to_arrow()
        for name in weights:
            index = table.schema.get_field_index(name)
            scale = getattr(table.schema.field(index).type, 'scale', 0)
            table = table.set_column(index, name, table[name].cast(pa.decimal256(64, scale)))
        sums = table.group_by(keys, use_threads=False).aggregate(
            [([], 'count_all'), *[(name, 'sum') for name in weights]])
        with buffer('scanner_batches', size=batch.estimated_size() + table.nbytes + sums.nbytes):
            return sums.sort_by([(k, 'ascending') for k in keys], null_placement='at_start')

    # Only a single source batch or a fixed number of input runs is held at a time.
    first = next(chunks, None)
    if first is None or not first.height:
        return None
    frame = aggregate(first)
    del first
    second = next(chunks, None)
    if second is None:
        return frame
    pq.write_table(frame, work / '0-0', compression='zstd')
    observe('leaf', path=work / '0-0')
    schema = frame.schema
    del frame
    pq.write_table(aggregate(second), work / '0-1', compression='zstd')
    observe('leaf', path=work / '0-1')
    del second
    count = 2
    for batch in chunks:
        pq.write_table(aggregate(batch), work / f'0-{count}', compression='zstd')
        observe('leaf', path=work / f'0-{count}')
        count += 1
    level = 0
    while count > 1:
        for i, group in enumerate(batched(range(count), MERGE_FAN_IN)):
            paths = [work / f'{level}-{j}' for j in group]
            _merge_runs(paths, schema, work / f'{level + 1}-{i}')
        count = (count + MERGE_FAN_IN - 1) // MERGE_FAN_IN
        level += 1
    return work / f'{level}-0'


def _by_component(rows, width):
    result = defaultdict(lambda: [0] * (width + 1))
    for _, value, component, n, *mass in rows:
        subtotal = result[component]
        if value is not None:
            subtotal[0] += n
            for i, weight in enumerate(mass, 1):
                subtotal[i] += weight
    return result


def _pooled(parts, width):
    return [sum(values) for values in zip(*parts.values(), strict=True)] if parts else [0] * width


def _partial(db, key, start, cell, denominator, estimates, declining):
    pooled = _pooled(cell, len(estimates) + 1)
    total = _pooled(denominator, len(estimates) + 1)
    # One component/pool point contribution per statistic, plus bounded replicate blocks.
    parts = {k: [c[0], str(c[1]), denominator[k][0], str(denominator[k][1])]
             for k in denominator for c in [cell.get(k, [0, 0])]} if start == 0 else {}
    values = [[str(n), str(d), e, down] for n, d, e, down in zip(
        pooled[1:], total[1:], estimates, declining, strict=True)]
    db.execute('INSERT INTO partial VALUES (?,?,?,?,?,?)',
               (*key, start, json.dumps(parts), json.dumps(values, allow_nan=False)))


def _walk(db, unit, rows, denominator, kind, ids):
    width = len(ids)
    total = _pooled(denominator, width + 1)[1:]
    cumulative = [0] * width
    crossings = [[None] * width for _ in QUARTILES]
    declining = [False] * width
    any_value = False
    for value, ties in groupby(rows, itemgetter(1)):
        if value is None:
            continue
        any_value = True
        cell = _by_component(ties, width)
        if ids[0] == 0 and OBSERVER.get():
            observe('tie', positions=sum(part[0] for part in cell.values()))
        masses = _pooled(cell, width + 1)[1:]
        if kind == 'share':
            ratios = [float(n / d) if d else None for n, d in zip(masses, total, strict=True)]
            _partial(db, (unit, str(value), 'share'), ids[0], cell, denominator, ratios, declining)
        else:
            for i, mass in enumerate(masses):
                declining[i] |= mass < 0
                cumulative[i] += mass
                for q, results in enumerate(crossings, 1):
                    if results[i] is None and total[i] > 0 and 4 * cumulative[i] >= q * total[i]:
                        results[i] = float(value)
    if kind == 'quantile':
        for measure, results in zip(QUARTILES, crossings, strict=True):
            _partial(db, (unit, 'distribution', measure), ids[0], denominator, denominator,
                     results, declining)
    elif not any_value:
        _partial(db, (unit, 'distribution', 'share'), ids[0], {}, denominator, [None] * width,
                 declining)


def _block(db, rows, ids, kind, work):
    observe('replicate_block', width=len(ids))
    weights = ['point' if i == 0 else f'rep_{i}' for i in ids]
    path = _sorted_masses(rows, weights, work)
    if path is None:
        return
    with closing(_mass_rows(path)) as first, closing(_mass_rows(path)) as second:
        for (unit, count_rows), (_, value_rows) in zip(
                groupby(first, itemgetter(0)), groupby(second, itemgetter(0)), strict=True):
            denominator = _by_component(count_rows, len(ids))
            _walk(db, unit, value_rows, denominator, kind, ids)
    if isinstance(path, Path):
        observe('remove_spill', path=path)
        path.unlink()


def _emit_stat(out, key, meta, design, parts, series):
    unit, endpoint, measure = key
    count, divisor, samples, vintage, method = DESIGNS[design]
    if len(series) != count + 1:
        raise ValueError('incomplete worker profile replicate series')
    source = 'acs' if design == 'acs' else 'cps'
    feature = meta['feature']
    stat = dict(source=source, family='worker_profile', unit_a_type=meta['unit_a_type'],
                unit_a=unit, unit_b_type=feature, unit_b=f'feature:{feature}:{endpoint}',
                measure=measure, sample_set=samples, vintage=vintage,
                universe=meta['base_universe'] + ':' + meta['policy'])
    (_, _, point, _), *replicates = series
    reason = 'zero_denominator' if measure == 'share' else 'nonpositive_total'
    undefined = [i for i, (_, _, e, _) in enumerate(replicates, 1) if e is None]
    se = None
    if point is not None:
        values = [row[2] for row in replicates]
        se = replicate_se(point, tuple(values)) if design == 'acs' else bootstrap_se(values)
    se_reason = (','.join(f'{i}:{reason}' for i in undefined) or None
                 ) if point is not None else 'undefined_point'
    pool = [sum(p[0] for p in parts.values()), Decimal(series[0][0]),
            sum(p[2] for p in parts.values()), Decimal(series[0][1])]
    components = (('2023', '2024') if design == 'acs' else
                  sorted(s[3:7] + '-' + s[8:10] for s in SAMPLE_IDS['cps/monthly']))
    if not set(parts).issubset(components):
        raise ValueError('component outside declared worker profile design')
    part_rows = [(k, 'component', parts.get(k, [0] * 4)) for k in components]
    part_rows.append(('pool', 'pool', pool))
    for component, record_kind, (n, cell, denom_n, denom) in part_rows:
        out.add('support', {**stat, 'frame': 'native', 'component': component,
                'record_kind': record_kind, 'pool_divisor': divisor, 'n_unweighted': n,
                'denominator_n_unweighted': denom_n, 'cell_weight_sum_exact': str(cell),
                'denominator_weight_sum_exact': str(denom),
                'cell_mass': scaled_mass(cell, divisor),
                'denominator_mass': scaled_mass(denom, divisor),
                'point_status': 'defined' if point is not None else 'undefined',
                'point_reason': None if point is not None else reason,
                'se_status': 'defined' if se is not None else 'undefined', 'se_reason': se_reason,
                'undefined_replicates': undefined})
    if point is not None:
        flags = ['size_gate_pending'] if design == 'acs' else [
            'bootstrap_approximate', 'size_gate_pending']
        out.add('targets', {**stat, 'value': point, 'se': se, 'se_method': method if se is not None
                            else 'none', 'flags': flags, 'n_unweighted': pool[0],
                            'n_weighted': scaled_mass(pool[1], divisor)})
        out.add_replicates({**stat, 'frame': 'native'}, (
            {'replicate': i, 'pool_divisor': divisor,
             'numerator_sum_exact': n if measure == 'share' else None,
             'denominator_sum_exact': d, 'estimate': e,
             'status': 'defined' if e is not None else 'undefined',
             'reason': None if e is not None else reason}
            for i, (n, d, e, _) in enumerate(replicates, 1)))
    if measure == QUARTILES[0]:
        falling = sum(int(v[3]) for v in replicates)
        for label, n in [('nonmonotone_distributions', int(falling > 0)),
                         ('nonmonotone_group_replicates', falling),
                         ('monotone_only_lost_se_groups', int(falling > 0 and se is not None))]:
            out.add('diagnostics', {**meta, 'source': source, 'family': 'worker_profile',
                    'component': 'pool', 'unit_a': unit, 'partition_kind': 'quantile_curve',
                    'reason': label, 'n_unweighted': n, 'reference_locators': []})


def estimate_into(rows, *, design, scratch, out, meta, emit_stat=_emit_stat):
    '''One fixed configuration. Null values retain the base group with zero eligible support.'''
    count = DESIGNS[design][0]
    if (not 1 <= SOURCE_BATCH <= 16_384 or not 1 <= REPLICATE_BLOCK <= 8
            or not 2 <= MERGE_FAN_IN <= 8):
        raise ValueError('invalid worker distribution resource bounds')
    if meta['kind'] not in ('share', 'quantile'):
        raise ValueError('unknown worker profile measure')
    schema = rows.collect_schema()
    for n in ['point', *[f'rep_{i}' for i in range(1, count + 1)]]:
        if not (isinstance(schema[n], pl.Decimal) or schema[n].is_integer()):
            raise ValueError('exact integer or Decimal weight required')
    # Decimal(38,s) input times at most UInt64 positions fits 58 significant digits.
    with localcontext() as ctx, TemporaryDirectory(dir=scratch) as tmp:
        ctx.prec = 64
        work = Path(tmp)
        with tracked_store(work / 'partial.sqlite') as db:
            db.execute('CREATE TABLE partial (unit, endpoint, measure, first_id INTEGER, parts, '
                       'series, PRIMARY KEY(unit,endpoint,measure,first_id)) WITHOUT ROWID')
            for ids in batched(range(count + 1), REPLICATE_BLOCK):
                _block(db, rows, ids, meta['kind'], work)
            cursor = db.execute('SELECT * FROM partial ORDER BY unit, endpoint, measure, first_id')
            for key, group in groupby(cursor, lambda row: row[:3]):
                series, parts = [], {}
                for _, _, _, first_id, components, block in group:
                    if first_id != len(series):
                        raise ValueError('unordered worker replicate block')
                    if first_id == 0:
                        parts = json.loads(components)
                    series.extend(json.loads(block))
                emit_stat(out, key, meta, design, parts, series)
            observe('before_cleanup')


def write_distributions(rows: pl.LazyFrame, *, design: str, scratch: Path) -> dict[str, Path]:
    '''Consume one feature/axis/policy/universe with point and numbered rep_1…rep_B weights.'''
    scratch.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=scratch) as tmp, closing(disk_store(Path(tmp) / 'out')) as db:
        out = Fragments(db, ['targets', 'support', 'replicates', 'diagnostics'],
                        acs_series=design == 'acs')
        config = rows.select(CONFIG).head(1).collect(engine='streaming')
        if config.height:
            meta = config.row(0, named=True)
            if any(v is None for v in meta.values()):
                raise ValueError('missing distribution configuration')
            differs = pl.any_horizontal(pl.col(k).ne_missing(v) for k, v in meta.items())
            if rows.filter(differs).select(CONFIG).head(1).collect(engine='streaming').height:
                raise ValueError('exactly one distribution configuration per call')
            estimate_into(rows, design=design, scratch=scratch, out=out, meta=meta)
        return out.finish(scratch)
