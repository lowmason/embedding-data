'''Supervise one Stage 12 ACS operation and measure the prescribed source-backed pilot.'''

import argparse
import hashlib
import json
import math
import os
import re
import signal
import stat
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
import pyarrow.parquet as pq
import reconcile_stage12 as independent
import stage9_guard as stage9

from embedding_data import acs_worker_profiles as acs
from embedding_data import worker_profile_bundle as bundle
from embedding_data import worker_profile_contract as contract
from embedding_data import worker_profile_estimation as est
from embedding_data import worker_profile_inputs as inputs
from embedding_data import worker_profile_replicates as replicas
from embedding_data.paths import manifest_path

Limits = stage9.Limits
Refusal = stage9.GuardRefusal
SAMPLE_PER_YEAR = 50_000
WAGE = 'INCWAGE_CPIU_2010'
SCIENCE_TABLES = ('targets', 'support', 'replicates')
REPOSITORY = Path(__file__).resolve().parents[1]
PROFILE = {**stage9.RUN_PROFILE, 'WORKER_PROFILE_SOURCE_BATCH': '16384',
           'WORKER_PROFILE_REPLICATE_BLOCK': '8', 'WORKER_PROFILE_MERGE_FAN_IN': '8'}


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(file, value):
    partial = file.with_suffix('.part')
    partial.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n')
    partial.replace(file)


def read(file):
    return json.loads(file.read_bytes())


def positions_by_year(source, limit):
    columns = source.select('period', 'source_row')
    counts = dict(columns.group_by('period').len().collect(engine='streaming').iter_rows())
    if set(counts) != {'2023', '2024'} or limit < 2:
        raise Refusal('invalid ACS components')
    positions = set()
    for year, count in counts.items():
        n = min(limit, count)
        ranks = sorted({i * (count - 1) // max(n - 1, 1) for i in range(n)})
        # Filtering in original position order handles even interleaved components.
        frame = (columns.filter(period=year).with_row_index('rank')
                 .filter(pl.col('rank').is_in(ranks)).select('source_row'))
        values = frame.collect(engine='streaming')['source_row']
        if len(values) != n:
            raise Refusal('incomplete sample')
        positions.update(values)
    if len(positions) != sum(min(n, limit) for n in counts.values()):
        raise Refusal('duplicate source positions')
    return positions, counts


def winners(groups):
    if not groups:
        raise Refusal('no eligible wage group')
    keys = (min(groups, key=lambda k: (-groups[k][stat], k))
            for stat in ('eligible_positions', 'distinct_values'))
    return list(dict.fromkeys(keys))


def source_census(selected, work, limit):
    '''Count released statistic cardinalities without computing any full replicate series.'''
    rules = acs.feature_rules(acs.PROFILE, selected.deliveries[acs.PROFILE].ddi)
    groups, counts = {}, Counter()
    with est.tracked_store(work / 'registry.sqlite') as db:
        registry, _ = acs._unit_table(selected, est.Fragments(db, ['units']))
        source = acs._source_file(selected, rules, registry, work)
        # The authenticated converted Parquet is in original CSV order. The mapped
        # producer frame can reorder at its registry joins and still carries source_row.
        original = pl.scan_parquet(selected.deliveries[acs.PROFILE].parquet,
                                   row_index_name='source_row')
        positions, available = positions_by_year(original.select(
            'source_row', pl.col('YEAR').cast(pl.String).alias('period')), limit)
        configs = product(acs.AXES, acs.BASES, acs.POLICIES, rules['fields'])
        for axis, base, policy, field in configs:
            domain, flags = acs._membership(source, rules, axis, base, policy, field)
            valid = pl.col('reason') == 'selected'
            members = domain.filter(population='usable_axis').select(
                'unit_a', pl.when(valid).then(pl.col('released_value')).alias('value'),
                pl.when(valid).then(pl.col('PERWT')).otherwise(0).alias('point'))
            # Share counts have finite DDI domains. Quantiles have exactly three keys
            # per usable group (including unsupported groups) regardless of wage diversity.
            cells = (pl.lit(3) if field in acs.QUANTILES else
                     pl.col('value').drop_nulls().n_unique().clip(lower_bound=1))
            units = members.group_by('unit_a').agg(cells.alias('cells'), pl.col('point').sum())
            unit_count = 0
            for _, size, weight in units.collect(engine='streaming').iter_rows():
                unit_count += 1
                counts['support'] += 3 * size
                if weight > 0:
                    counts['targets'] += size
                    counts['replicates'] += 80 * size
            # Two component years, two base/first-exclusion partitions plus retained
            # flag/value evidence. Use the complete registered reason domain for both.
            reasons = 20 + len(rules['fields'][field]['sentinels']) + sum(
                len(rules['flags'][f]['statuses']) + len(rules['flags'][f].get('categories', {}))
                for f in flags)
            counts['diagnostics'] += 2 * 4 * reasons
            if field in acs.QUANTILES:
                counts['diagnostics'] += 3 * unit_count
            if field == WAGE:
                # Pool ties across years and source batches before counting distinct values.
                histogram = (members.filter(pl.col('value').is_not_null())
                             .group_by('unit_a', 'value').len())
                file = work / 'wage-histogram.parquet'
                histogram.sink_parquet(file, engine='streaming')
                census = pl.scan_parquet(file).group_by('unit_a').agg(
                    pl.col('len').cast(pl.UInt64).sum(), pl.len().alias('distinct'),
                    pl.col('len').max().alias('tie'))
                for unit, n, distinct, tie in census.collect(engine='streaming').iter_rows():
                    groups[base, axis, policy, unit] = dict(
                        eligible_positions=n, distinct_values=distinct, largest_tie=tie)
                est.observe('before_cleanup')
                file.unlink()
        est.observe('before_cleanup')
    return positions, available, {k: groups[k] for k in winners(groups)}, dict(counts)


def tree_bytes(root):
    '''Count live files including hidden engine temporaries, without following links.'''
    total = 0
    if not root.exists():
        return total
    if root.is_file():
        entry = root.stat()
        return max(entry.st_size, entry.st_blocks * 512)
    for parent, _, names in os.walk(root):
        for name in names:
            path = Path(parent) / name
            try:
                stat = path.lstat()
            except FileNotFoundError:  # A concurrently closed Polars spill.
                continue
            total += max(stat.st_size, stat.st_blocks * 512)
    return total


class Resources:
    '''Receive synchronous estimator boundaries, including the output/input overlap at a merge.'''

    def __init__(self, control, paths, *, supervised=False,
                 footprint_limit=Limits().footprint_bytes):
        self.control = control
        self.supervised = supervised
        self.footprint_limit = footprint_limit
        self.stop_reason = None
        self.full_sources = set()
        self.retained_outputs = []
        self.generation = 0
        self.paths = paths
        self.prefix = ''
        self.phase = 'launch'
        self.phases = {}
        self.high = Counter()
        self.spill_bytes = 0
        self.live = Counter()
        self.live_bytes = 0
        self.buffers = {}
        self.replicate_io = {}

    def snapshot(self):
        size = sum(tree_bytes(p) for p in self.paths)
        footprint = stage9.phys_footprint(os.getpid())
        high = self.phases.setdefault(self.phase, Counter())
        native = tree_bytes(self.control / 'temp')
        workspace = max(0, size - native)
        if self.phase == 'slice_independent_alignment':
            fixed = max(0, workspace - sum(tree_bytes(p) for p in self.retained_outputs))
        elif self.phase.startswith('slice_') and not self.phase.endswith('alignment'):
            fixed = min(workspace, sum(tree_bytes(p) for p in self.full_sources))
        else:
            fixed = workspace
        for key, value in [('scratch_bytes', size), ('native_temp_bytes', native),
                           ('fixed_workspace_bytes', fixed),
                           ('variable_workspace_bytes', workspace - fixed)]:
            high[key] = max(high[key], value)
        high['footprint_bytes'] = max(high['footprint_bytes'], footprint)
        self.high['peak_scratch_bytes'] = max(self.high['peak_scratch_bytes'], size)
        self.high['peak_footprint_bytes'] = max(self.high['peak_footprint_bytes'], footprint)
        if footprint >= self.footprint_limit:
            self.stop_reason = 'footprint'
        save(self.control / 'resources.json', self.result())
        if self.stop_reason:
            if self.supervised:
                os.kill(os.getpid(), signal.SIGKILL)
            raise Refusal(self.stop_reason)

    def set_phase(self, name):
        self.phase = self.prefix + name
        phase = self.control / 'phase'
        part = phase.with_suffix('.part')
        self.generation += 1
        ticket = f'{self.generation} {self.phase}'
        part.write_text(ticket if self.supervised else self.phase)
        part.replace(phase)
        self.snapshot()
        if self.supervised:
            # A fast final sort can finish between consecutive footprint ticks. Hold an
            # actual phase boundary until the direct child's footprint has been sampled.
            ack = self.control / 'phase-seen'
            while not ack.exists() or ack.read_text() != ticket:
                time.sleep(.01)

    def __call__(self, event, **v):
        if event == 'phase':
            self.set_phase(v['name'])
        elif event == 'full_source':
            self.full_sources.add(v['path'])
        elif event == 'before_cleanup':
            self.snapshot()
        elif event == 'replicate_io':
            self.replicate_io.setdefault(self.phase, {})[v['operation']] = v
        elif event == 'buffer':
            kind = v['kind']
            self.live[kind] += v['count']
            self.live_bytes += v['size']
            peaks = self.buffers.setdefault(self.phase, Counter())
            peaks[kind] = max(peaks[kind], self.live[kind])
            peaks['simultaneous_bytes'] = max(peaks['simultaneous_bytes'], self.live_bytes)
            peaks['simultaneous_buffers'] = max(peaks['simultaneous_buffers'],
                                                sum(self.live.values()))
        elif event == 'scanner':
            self.high['max_scanner_rows'] = max(self.high['max_scanner_rows'], v['rows'])
            self.high['max_scanner_bytes'] = max(self.high['max_scanner_bytes'], v['size'])
        elif event == 'report_batch':
            self.high['max_report_rows'] = max(self.high['max_report_rows'], v['rows'])
            self.high['max_report_bytes'] = max(self.high['max_report_bytes'], v['size'])
        elif event == 'replicate_block':
            self.high['replicate_blocks'] += 1
            self.high['max_weight_width'] = max(self.high['max_weight_width'], v['width'])
        elif event == 'tie':
            peaks = self.phases.setdefault(self.phase, Counter())
            peaks['largest_merged_tie'] = max(peaks['largest_merged_tie'], v['positions'])
            self.high['largest_merged_tie'] = max(self.high['largest_merged_tie'], v['positions'])
        elif event in ('leaf', 'merge', 'remove_spill'):
            stat = v['path'].stat()
            size = max(stat.st_size, stat.st_blocks * 512)
            if event == 'remove_spill':
                self.spill_bytes -= size
                return
            self.spill_bytes += size
            self.high[event + '_spills'] += 1
            self.high['peak_spill_bytes'] = max(self.high['peak_spill_bytes'], self.spill_bytes)
            readers = v.get('readers', 0)
            self.high['max_merge_readers'] = max(self.high['max_merge_readers'], readers)
            # At this boundary the new output and its predecessors still exist.
            if self.spill_bytes >= self.high['peak_spill_bytes']:
                self.snapshot()

    def result(self):
        return {**self.high, 'phases': self.phases, 'buffers_by_phase': self.buffers,
                'stop_reason': self.stop_reason, 'replicate_io': self.replicate_io}


def compare_domain(expected, directory, scratch, *, bounded_acs=False):
    with est.tracked_store(scratch / 'expected.sqlite') as db:
        book = independent.Book(db, ('2023', '2024'))
        for table, row in expected:
            if table not in SCIENCE_TABLES:
                raise Refusal('unexpected pilot aggregate')
            book.add(table, row)
        book.flush()
        for table in SCIENCE_TABLES:
            if bounded_acs and table == 'replicates':
                proof = book.compare(directory, table, bounded_acs=True)
                est.observe('replicate_io', operation='audit', **proof)
            else:
                book.compare(directory, table)
        est.observe('before_cleanup')
        return book.result()


def measure_domain(label, selected, observer, work, **selector):
    observer.prefix = label + '_'
    observer.set_phase('alignment')
    directory = work / 'aggregate'
    directory.mkdir()
    parts = acs.write_acs_profiles(selected, work / 'profiles', **selector)
    bundle.write_aggregate_tables('acs', [parts], directory, work, {})
    report_file = directory / 'report.json'
    report = read(report_file)
    observer.snapshot()
    observer.retained_outputs = [directory, work / 'profiles']
    observer.set_phase('replay')
    replicate_path = directory / 'replicates.parquet'
    if not replicas.equal(replicate_path, parts['replicates'], est.REPLICATE_SCHEMA, est.observe):
        raise Refusal('pilot replicate replay')
    observer.set_phase('independent_alignment')
    def prepared(path):
        observer('full_source', path=path)
        observer.set_phase('independent')
    expected = independent.acs_pilot_estimates(selected.data_dir, selected.selection, work,
                                               prepared=prepared, **selector)
    check = compare_domain(expected, directory, work, bounded_acs=True)
    tables = report['tables']
    sizes = {}
    for name, n in tables.items():
        path = directory / (name + '.parquet')
        context = (replicas.reader(path, est.REPLICATE_SCHEMA) if name == 'replicates'
                   else pq.ParquetFile(path))
        with context as file:
            metadata = file.metadata
            if metadata.num_rows != n:
                raise Refusal('table cardinality')
            # Row-group total_byte_size is the uncompressed column-chunk size.
            raw = sum(metadata.row_group(i).total_byte_size
                      for i in range(metadata.num_row_groups))
            batches = (replicas.batches(file) if name == 'replicates'
                       else file.iter_batches(batch_size=contract.BATCH))
            decoded = sum(batch.nbytes for batch in batches)
            if name == 'replicates':
                est.observe('replicate_io', operation='measure', rows=n,
                            groups=file.num_row_groups)
        sizes[name] = dict(rows=n, bytes=path.stat().st_size, uncompressed=raw, decoded=decoded)
    return dict(tables=tables, table_sizes=sizes, report_bytes=report_file.stat().st_size,
                independent_comparison=check)


def missing_capacity(needed, measured):
    return [name for name, count in needed.items() if measured.get('max_' + name, 0) < count]


def disk_projection(phases, timed, *, source_factor, output_factor, output_bytes):
    '''Project each operation at its own peak, retaining full-source files at measured size.'''
    phases_bytes = {}
    operations = {op: dict(data_bytes=output_bytes, temp_bytes=0, shared_bytes=output_bytes)
                  for op in ('build', 'verify', 'reconcile')}
    if 'launch' in timed:
        phases = {'launch': dict(fixed_workspace_bytes=0, variable_workspace_bytes=0,
                                 native_temp_bytes=0), **phases}
    for name, observed in phases.items():
        factor = 1
        if name in ('slice_estimate', 'slice_independent'):
            factor = max(source_factor, output_factor)
        elif name.startswith('slice_') and not name.endswith('alignment'):
            factor = output_factor
        fixed = observed['fixed_workspace_bytes']
        work = fixed + factor * observed['variable_workspace_bytes']
        if name == 'slice_independent_alignment':
            # The producer fragments stay on disk while the audit aligns every source row.
            work = fixed + output_factor * observed['variable_workspace_bytes']
        native = factor * observed['native_temp_bytes']
        sample = timed.get(name, {})
        # The full aligned source persists during estimation. A phase-entry reading
        # can also contain variable allocations; only the identified fixed bytes
        # may escape expansion. Unattributed growth may land on either device.
        baseline = min(fixed, sample.get('entry_growth_bytes', 0))
        observed_peak = sample.get('peak_growth_bytes', 0)
        expanded = baseline + factor * max(0, observed_peak - baseline)
        if name == 'slice_independent_alignment':
            expanded += (output_factor - 1) * observed['variable_workspace_bytes']
        unknown = max(0, expanded - work - native)
        total = work + native + unknown
        phases_bytes[name] = total
        if 'independent' in name:
            ops = ('reconcile',)
        else:
            ops = ('build', 'verify')
        for op in ops:
            # Build stages on the data device. Replay and independent calculation
            # run entirely in private temporary space beside the retained bundle.
            data = output_bytes + (work + unknown if op == 'build' else 0)
            temp = native + unknown if op == 'build' else total
            budget = operations[op]
            for key, value in [('data_bytes', data), ('temp_bytes', temp),
                               ('shared_bytes', output_bytes + total)]:
                budget[key] = max(budget[key], value)
    return dict(operations=operations, phase_scratch_bytes=phases_bytes,
                scratch_bytes=max(phases_bytes.values()),
                **{key: max(op[key] for op in operations.values())
                   for key in ('data_bytes', 'temp_bytes', 'shared_bytes')})


def _has_replicate_witnesses(proof, domain, rows):
    # The writer fills all nonfinal groups and feeds them equal-size batches. Replay
    # reads those same groups from two files. Each domain can attest only to its own rows.
    groups = (rows + replicas.GROUP_ROWS - 1) // replicas.GROUP_ROWS
    group_rows = min(rows, replicas.GROUP_ROWS)
    write_rows = min(rows, replicas.WRITE_ROWS)
    read_rows = min(rows, replicas.READ_ROWS)
    footer_limit = min(replicas.FOOTER_BYTES, 256 + groups * replicas.GROUP_RESERVATION)
    decoded_limit = replicas.GROUP_BYTES + group_rows * len(est.REPLICATE_SCHEMA) * 32
    fields = {
        ('estimate', 'write'): {
            'max_group_rows': (group_rows, group_rows), 'max_batch_rows': (write_rows, write_rows),
            'max_group_bytes': (1, replicas.GROUP_BYTES),
            'max_batch_bytes': (1, replicas.layout.BATCH_BYTES),
            'footer_bytes': (1, footer_limit), 'reserved_footer_bytes': (1, footer_limit)},
        ('final_sort_active', 'publish'): {}, ('report', 'validate'): {},
        ('replay', 'replay'): {'max_batch_rows': (read_rows, read_rows),
                               'simultaneous_arrow_bytes': (1, 2 * replicas.READ_BYTES)},
        ('independent', 'audit'): {
            'max_group_rows': (group_rows, group_rows), 'footer_bytes': (1, footer_limit),
            'max_decoded_bytes': (1, decoded_limit),
            'max_compressed_bytes': (1, replicas.GROUP_BYTES),
            'max_uncompressed_bytes': (1, replicas.GROUP_BYTES)},
        ('independent', 'measure'): {},
    }
    witnessed = {}
    for (phase, op), bounds in fields.items():
        operations = proof.get(f'{domain}_{phase}')
        if not isinstance(operations, dict):
            return False
        record = operations.get(op)
        if not isinstance(record, dict) or record.get('operation') != op:
            return False
        for key, (low, high) in dict(bounds, rows=(rows, rows), groups=(groups, groups)).items():
            value = record.get(key)
            if type(value) is not int or not low <= value <= high:
                return False
        witnessed[op] = record
    write, audit = witnessed['write'], witnessed['audit']
    return (audit.get('plain') is True
            and audit['footer_bytes'] == write['footer_bytes'] <= write['reserved_footer_bytes']
            and write['max_batch_bytes'] <= write['max_group_bytes'])


def replicate_memory(measured, resources, full_rows):
    # Fixed group sizes translate the complete source census into a prospective footer
    # bound. A partial slice must also exercise every window the full run will reach.
    full_groups = ((full_rows + replicas.GROUP_ROWS - 1) // replicas.GROUP_ROWS
                   if type(full_rows) is int and full_rows > 0 else 0)
    details = dict(method='complete_table', full_groups=full_groups)
    if (not full_groups or full_groups > replicas.GROUPS
            or 256 + full_groups * replicas.GROUP_RESERVATION > replicas.FOOTER_BYTES):
        return details
    proof = resources.get('replicate_io')
    if not isinstance(proof, dict):
        return details
    for domain in ('slice', 'wage_groups'):
        source = measured.get(domain)
        tables = source.get('tables') if isinstance(source, dict) else None
        rows = tables.get('replicates') if isinstance(tables, dict) else None
        if (type(rows) is not int or not 0 < rows <= full_rows
                or not _has_replicate_witnesses(proof, domain, rows)):
            return details
        if domain == 'slice' and rows < min(full_rows, replicas.GROUP_ROWS):
            return details
    allocations = replicas.resident_limits(len(est.REPLICATE_SCHEMA))
    return dict(details, method='bounded_groups', allocations=allocations,
                charged_bytes=sum(allocations.values()))


def projection(measured, available, census, resources):
    '''Use full input/output cardinalities for data-dependent native and report operations.

    No fixed number of scanner batches bounds the engine's final report joins. Charge the
    full size of unbounded tables to resident memory. A proven ACS replicate path has
    a separate fixed working set. Disk includes the entire expanded output in both cases.
    '''
    slice_ = measured['slice']
    physical = resources['peak_footprint_bytes']
    scale = max(math.ceil(n / measured['selected_rows'][year]) for year, n in available.items())
    row_bounds = dict(slice_['tables'])
    if scale > 1:
        row_bounds.update(census)
    rep_memory = replicate_memory(measured, resources, row_bounds['replicates'])
    output, max_table, scale_tables = 0, 0, 1
    for name, size in slice_['table_sizes'].items():
        full = row_bounds[name]
        if full and not size['rows']:
            raise Refusal('unmeasured output width')
        factor = max(1, math.ceil(full / max(1, size['rows'])))
        scale_tables = max(scale_tables, factor)
        bytes_ = factor * max(size['bytes'], size['uncompressed'], size['decoded'])
        output += bytes_
        if name == 'replicates':
            rep_memory['full_table_bytes'] = bytes_
        if name != 'replicates' or rep_memory['method'] != 'bounded_groups':
            max_table = max(max_table, bytes_)
    report = slice_['report_bytes'] * scale_tables
    # A single thread, fixed fan-in and block width. Add the worst-case simultaneous
    # Arrow/Python/native representations plus two live 8 MiB SQLite caches. The
    # baseline includes full original-source alignment and the complete winning groups.
    buffers = dict(scanner_rows=est.SOURCE_BATCH, merge_readers=est.MERGE_FAN_IN,
                   merge_writers=1, final_mass_readers=2, io_rows=est.IO_ROWS,
                   report_readers=2, report_writers=1, report_rows=contract.BATCH,
                   sqlite_caches=2, sqlite_cache_bytes=8 << 20)
    retained = max(v.get('simultaneous_bytes', 0) for v in resources['buffers_by_phase'].values())
    # Reserve a second complete resident buffer set for allocator/native copies and charge
    # the largest aggregate whose read, join or publication still depends on full cardinality.
    charged_buffers = (max_table * 8 + report * 16 + 2 * buffers['sqlite_cache_bytes']
                       + 2 * retained + rep_memory.get('charged_bytes', 0))
    factors = dict(source_factor=scale, output_factor=scale_tables, output_bytes=output + report)
    disk = disk_projection(resources['phases'], {}, **factors)
    n = sum(available.values())
    runs = math.ceil(n / est.SOURCE_BATCH)
    needed = dict(scanner_rows=min(n, est.SOURCE_BATCH),
                  merge_readers=min(runs, est.MERGE_FAN_IN) if runs > 1 else 0,
                  report_rows=min(contract.BATCH, max(census.values())))
    # A complete census on a tiny source establishes the realized capacity directly.
    # On a sample an unexercised merge fan-in, scanner or report bound is inconclusive.
    missing = missing_capacity(needed, resources) if scale > 1 else []
    return dict(capacity_required=needed, insufficient_evidence=missing, **factors, **disk,
                footprint=physical + charged_buffers, resident_buffer_bytes=charged_buffers,
                buffers=buffers, full_table_row_bounds=row_bounds, replicate_memory=rep_memory,
                largest_unbounded_table_bytes=max_table)


def permits(projected, free, same_device, limits):
    if not all(type(projected.get(k)) is int and projected[k] > 0
               for k in ('footprint', 'data_bytes', 'temp_bytes')):
        return False
    data, temp = projected['data_bytes'], projected['temp_bytes']
    shared = projected.get('shared_bytes', data + temp)
    remainder = (min(free.values()) - shared if same_device else
                 min(free['data'] - data, free['temp'] - temp))
    return (not projected.get('insufficient_evidence')
            and projected['footprint'] < limits.footprint_bytes
            and remainder >= limits.disk_soft_bytes)


def measure_pilot(data_dir, selection, control, observer=None):
    observer = observer or Resources(control, [control])
    token = est.OBSERVER.set(observer)
    try:
        observer.set_phase('source_census')
        selected = inputs.select_inputs(data_dir, 'acs', selection)
        with TemporaryDirectory(dir=control) as tmp:
            positions, available, chosen, census = source_census(
                selected, Path(tmp), SAMPLE_PER_YEAR)
        measured = dict(available_rows=available,
                        selected_rows={k: min(n, SAMPLE_PER_YEAR) for k, n in available.items()},
                        selected_groups=[dict(key=k, **v) for k, v in chosen.items()])
        for label, selector in [('slice', dict(positions=positions)),
                                ('wage_groups', dict(wage_groups=set(chosen)))]:
            with TemporaryDirectory(dir=control) as tmp:
                measured[label] = measure_domain(label, selected, observer, Path(tmp), **selector)
                observer.snapshot()
        selected.verify()
        measured['resources'] = observer.result()
        measured['projection'] = projection(measured, available, census, observer.result())
        return measured
    finally:
        est.OBSERVER.reset(token)



def phase_name(control):
    try:
        name = (control / 'phase').read_text()
    except FileNotFoundError:
        return 'launch'
    phase = name.split(' ')[-1]
    return phase if re.fullmatch('[a-z_]{1,64}', phase) else 'unknown'


def require_pilot(file, identity, free, volumes, limits):
    try:
        record = read(file / 'result.json')
        measurement = read(file / 'response.json')
        valid = (record['operation'] == 'pilot' and record['success'] is True
                 and record['stop_reason'] is None and record['exit_code'] == 0
                 and record['identity'] == identity
                 and record['response_sha256'] == digest(file / 'response.json')
                 and all(measurement[k]['independent_comparison']['status'] == 'equal'
                         for k in ('slice', 'wage_groups'))
                 and permits(record['projection'], free, volumes['same_device'], limits))
    except (ValueError, KeyError, TypeError, OSError):
        valid = False
    if not valid:
        raise Refusal('approved matching pilot measurement required')


def software_identity():
    scripts = [Path(__file__), Path(stage9.__file__), Path(independent.__file__),
               Path(independent.science.__file__), Path(independent.replica_io.__file__)]
    frozen = json.dumps(dict(producer=bundle.software(),
                             scripts={path.name: digest(path) for path in scripts}),
                        sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(frozen).hexdigest()


def identity(repository, data_dir, selection):
    git = stage9.git_state(repository)
    if git['porcelain']:
        raise Refusal('checkout is dirty')
    return dict(commit=git['head'], repository=str(repository), root=str(data_dir),
                selection_sha256=digest(selection), software_sha256=software_identity(),
                profile=PROFILE)


def dispatch(operation, run, data_dir, selection, pin, control, observer):
    if operation == 'pilot':
        return measure_pilot(data_dir, selection, control, observer)
    if operation == 'build':
        observer.set_phase('estimate')
        # Bracket the producer's final input authentication and the handoff to the parent.
        pins = inputs._pins(data_dir, 'acs', selection)
        inventory = pins['ipums']
        file_identity(inventory.with_name('inputs.json'))
        metadata, _ = inputs._checked_member(inventory.parent, read(inventory), 'inputs.json')
        delivery = read(metadata)['deliveries'][acs.PROFILE]['delivery_id']
        baseline = input_snapshot(data_dir, selection, delivery)
        response = bundle.build(data_dir, 'acs', run, selection, prepare_only=True)
        response['input_snapshot_sha256'] = baseline
        observer.set_phase('authenticate_staging')
        final = bundle.run_directory(data_dir, 'acs', run)
        authenticate_prepared(final.with_name(run + '.part'), response)
        return response
    if operation == 'verify':
        observer.set_phase('verify')
        return bundle.verify(data_dir, 'acs', run, selection, outputs_sha256=pin)
    observer.set_phase('independent_reconcile')
    with TemporaryDirectory(dir=control) as tmp:
        response = independent.reconcile('acs', run, data_dir, selection, pin, Path(tmp))
        observer.snapshot()
    return response


def worker(control, parent):
    stage9.install_stop_handler()
    stage9.install_quiet_hooks()
    try:
        if parent != os.getppid():
            raise Refusal('supervisor missing')
        stage9.start_parent_watch(parent)
        launch = read(control / 'launch.json')
        operation, root, run = launch['operation'], Path(launch['identity']['root']), launch['run']
        snapshot = control / 'selection.json'
        if digest(snapshot) != launch['identity']['selection_sha256']:
            raise Refusal('selection changed')
        roots = [control]
        if operation == 'build':
            final = bundle.run_directory(root, 'acs', run)
            roots.append(final.with_name(run + '.part'))
        observer = Resources(control, roots, supervised=True,
                             footprint_limit=launch['limits']['footprint_bytes'])
        # Capture the high-water boundary before original CSVs, SQLite stores and
        # independent-audit temporaries are unlinked, including TemporaryDirectory cleanup.
        def before_unlink(event, args):
            if event == 'os.remove' and isinstance(args[0], (str, bytes)):
                observer.snapshot()
        sys.addaudithook(before_unlink)
        token = est.OBSERVER.set(observer)
        try:
            result = dispatch(operation, run, root, read(snapshot), launch['outputs_sha256'],
                              control, observer)
            observer.snapshot()
        finally:
            est.OBSERVER.reset(token)
        save(control / 'response.json', result)
        return 0
    except BaseException as error:
        stage9.write_failure(control, error)
        return 2


def control_conflicts(control, data_dir, repository):
    protected = [data_dir / 'raw', *(data_dir / p for p in inputs.ROOTS.values()),
                 *(data_dir / p for p in bundle.ROOTS.values()),
                 *(data_dir / 'derived' / p for p in inputs.DELIVERIES),
                 repository / '.git', repository / '.venv']
    if ('.git' in control.parts or any(control.is_relative_to(p) or p.is_relative_to(control)
                                      for p in protected)):
        return True
    # An ignored sibling in a checkout (notably its local data tree) keeps Git clean.
    # Refuse a directory that would make the mandatory final checkout check fail.
    if control.is_relative_to(repository):
        return subprocess.run(
            ['git', 'check-ignore', '-q', '--', str(control / 'launch.json')], cwd=repository,
            env=stage9._git_environment(), check=False).returncode != 0
    return False


def destination_volume(final, operation):
    path = final if operation in ('verify', 'reconcile') else final.parent
    bundle.safe_path(path)
    while not path.exists():
        path = path.parent
    if not path.is_dir():
        raise Refusal('destination volume unavailable')
    return path


def _preflight(operation, run, data_dir, selection, control, repository, pin, probes, limits,
               pilot_control):
    try:
        for path in (data_dir, selection, control, repository):
            bundle.safe_path(path)
        final = bundle.run_directory(data_dir, 'acs', run)
        if (operation not in ('pilot', 'build', 'verify', 'reconcile') or not data_dir.is_dir()
                or not control.parent.is_dir() or os.path.lexists(control)
                or not selection.is_file() or control_conflicts(control, data_dir, repository)):
            raise Refusal('invalid operation, input or occupied control')
        if operation in ('verify', 'reconcile'):
            bundle.check_pin(final, pin)
        elif pin is not None:
            raise Refusal('unexpected output pin')
        if operation == 'build' and (os.path.lexists(final)
                                     or os.path.lexists(final.with_name(run + '.part'))):
            raise Refusal('run or staging already exists')
        destination = destination_volume(final, operation)
        free = {'data': probes.free_bytes(destination), 'temp': probes.free_bytes(control.parent)}
        volumes = stage9.watched_volumes(destination, control.parent)
        if operation == 'build' and free['data'] < limits.launch_floor_bytes:
            raise Refusal('below build launch floor')
        evidence = identity(repository, data_dir, selection)
        if operation == 'build':
            pilot = pilot_control or control.parent / 'acs-pilot'
            bundle.safe_path(pilot)
            require_pilot(pilot, evidence, free, volumes, limits)
    except (ValueError, OSError, subprocess.CalledProcessError):
        raise Refusal('invalid path, pin or checkout') from None
    return final, evidence, volumes, free


def file_identity(file):
    info = file.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise Refusal('expected a regular file')
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def input_snapshot(root, selection, delivery):
    '''Bind every file authenticated for ACS and the physical directories that name it.'''
    if set(selection) != set(inputs.KEYS['acs']) or not re.fullmatch(r'usa_[0-9]+', delivery):
        raise Refusal('invalid ACS input selection')
    bundle.safe_path(root)
    files = [manifest_path(root)]
    for key in inputs.KEYS['acs']:
        run = selection[key]['id']
        if not inputs.RUN_ID.fullmatch(run):
            raise Refusal('invalid ACS input selection')
        directory = root / inputs.ROOTS[key] / run
        files.extend(directory / name for name in ('outputs.json', 'inputs.json'))
        files.extend(directory / (name + '.parquet') for name in inputs.SCHEMAS[key])
        if key == 'codes':
            files.append(directory / 'report.json')
        if key == 'mapping':
            files.append(directory / 'acs_core_canonical.parquet')
    raw = root / 'raw' / acs.PROFILE / delivery
    files.extend((raw / 'extract.json', raw / (delivery + '.xml'), raw / (delivery + '.csv.gz'),
                  root / 'derived' / acs.PROFILE / (delivery + '.parquet')))

    identities = {}
    for parent in sorted({p for file in files for p in file.parents}):
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise Refusal('invalid ACS input directory')
        # Sibling writes, including creation of the run's staging, can change directory times.
        identities[str(parent)] = [info.st_dev, info.st_ino]
    identities.update((str(file), file_identity(file)) for file in files)
    return hashlib.sha256(json.dumps(identities, sort_keys=True).encode()).hexdigest()


def staged_members(staged):
    bundle.safe_path(staged)
    expected = set(bundle._names('acs')) | {'outputs.json'}
    if set(os.listdir(staged)) != expected:
        raise Refusal('staging membership changed')
    return {name: file_identity(staged / name) for name in expected}


def authenticate_prepared(staged, response):
    owner = tuple(response['staging_identity'])
    if bundle._identity(staged) != owner:
        raise Refusal('staging ownership changed')
    before = staged_members(staged)
    bundle._authenticate(staged, 'acs', response['outputs_sha256'])
    if staged_members(staged) != before or bundle._identity(staged) != owner:
        raise Refusal('staging changed during authentication')
    response['authenticated_members'] = before


def _complete(result, response, operation, run, final, pin, limits, probes, control):
    if operation == 'pilot':
        projected = dict(response['projection'])
        child_peak = response['resources']['peak_footprint_bytes']
        worker_peak = result.get('resources', {}).get('peak_footprint_bytes', 0)
        measured = max(worker_peak, result['footprint_peak_bytes'])
        projected['footprint'] += max(0, measured - child_peak)
        phases = response['resources']['phases']
        observed = result['phases']
        missing = {name for name in phases if not {'data', 'temp'}.issubset(
            observed.get(name, {}).get('disk_low_bytes', {}))}
        missing.update(set(observed) - set(phases) - {'launch'})
        projected['insufficient_evidence'] = [
            *projected['insufficient_evidence'], *('volume:' + name for name in sorted(missing))]
        factors = {k: projected[k] for k in ('source_factor', 'output_factor', 'output_bytes')}
        projected.update(disk_projection(phases, observed, **factors))
        result['projection'] = projected
        free_now = {k: probes.free_bytes(Path(result['volumes'][k])) for k in ('data', 'temp')}
        return (all(response[k]['independent_comparison']['status'] == 'equal'
                    for k in ('slice', 'wage_groups'))
                and permits(projected, free_now, result['volumes']['same_device'], limits))
    if operation in ('verify', 'reconcile'):
        return (response['run_id'] == run and response['outputs_sha256'] == pin
                and response['status'] == ('verified' if operation == 'verify' else 'equal'))
    staged = final.with_name(run + '.part')
    owner = tuple(response['staging_identity'])
    if response['run_id'] != run or bundle._identity(staged) != owner:
        return False
    bundle.check_pin(staged, response['outputs_sha256'])
    if min(probes.free_bytes(p) for p in (final.parent, control)) < limits.disk_soft_bytes:
        return False
    baseline = response.get('input_snapshot_sha256')
    if not isinstance(baseline, str) or not inputs.PIN.fullmatch(baseline):
        return False
    bundle.safe_path(staged)
    metadata = staged / 'inputs.json'
    if file_identity(metadata) != response['authenticated_members']['inputs.json']:
        return False
    recorded = read(metadata)
    selector = (control / 'selection.json').read_bytes()
    if hashlib.sha256(selector).hexdigest() != result['identity']['selection_sha256']:
        return False
    selection = json.loads(selector)
    if (recorded['selection'] != selection
            or staged_members(staged) != response['authenticated_members']
            or bundle._identity(staged) != owner):
        return False
    root = Path(result['identity']['root'])
    delivery = recorded['deliveries'][acs.PROFILE]['delivery_id']
    if input_snapshot(root, selection, delivery) != baseline:
        return False
    bundle.publish_directory(staged, final)
    result['outputs_sha256'] = response['outputs_sha256']
    return True


def supervise(operation, run, *, data_dir, selection, control, pin=None, repository=REPOSITORY,
              probes=None, limits=Limits(), child_prefix=None, pilot_control=None):
    data_dir, selection, control, repository = (Path(p).absolute() for p in
                                                (data_dir, selection, control, repository))
    probes = probes or stage9.Probes.default()
    final, evidence, volumes, free = _preflight(operation, run, data_dir, selection, control,
                                               repository, pin, probes, limits, pilot_control)
    control.mkdir(mode=0o700)
    temp = control / 'temp'
    temp.mkdir(mode=0o700)
    destination = destination_volume(final, operation)
    volumes = stage9.watched_volumes(destination, temp)
    launch = dict(operation=operation, run=run, identity=evidence, limits=asdict(limits),
                  outputs_sha256=pin, volumes=volumes, free_bytes=free, started_at=stage9._now())
    save(control / 'launch.json', launch)
    snapshot = control / 'selection.json'
    snapshot.write_bytes(selection.read_bytes())
    if digest(snapshot) != evidence['selection_sha256']:
        raise Refusal('selection changed during preflight')
    prefix = child_prefix or [sys.executable, str(Path(__file__).resolve()), '_worker',
                              str(control), str(os.getpid()), 'embedding_data.worker_profiles']
    env = {**stage9._git_environment(), **PROFILE, 'TMPDIR': str(temp), 'TMP': str(temp),
           'TEMP': str(temp), 'SQLITE_TMPDIR': str(temp), 'POLARS_TEMP_DIR': str(temp)}
    # The direct monitored process performs every native sort, report, replay and audit.
    with open(control / 'child.stdout', 'xb') as out, open(control / 'child.stderr', 'xb') as err:
        process = subprocess.Popen(prefix, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                   env=env)
    started = probes.clock()
    phases = {}
    staged = final.with_name(run + '.part')
    pending_lows = {}
    def observe_free(phase, role, value):
        lows = phase.setdefault('disk_low_bytes', {})
        lows[role] = min(value, lows.get(role, value))
        if role == 'temp':
            growth = max(0, free['temp'] - value)
            phase.setdefault('entry_growth_bytes', growth)
            phase['peak_growth_bytes'] = max(phase.get('peak_growth_bytes', 0), growth)

    def sample(pid):
        marker = control / 'phase'
        ticket = marker.read_text() if marker.exists() else 'launch'
        phase = ticket.split(' ')[-1]
        peak = phases.setdefault(phase, Counter())
        n = probes.footprint(pid)
        if re.fullmatch(r'[0-9]+ [a-z_]+', ticket):
            ack = control / 'phase-seen'
            if not ack.exists() or ack.read_text() != ticket:
                for role, path in [('data', destination), ('temp', temp)]:
                    value = probes.free_bytes(path)
                    observe_free(peak, role, value)
                    pending_lows[role] = min(value, pending_lows.get(role, value))
                if min(pending_lows.values()) < limits.disk_soft_bytes:
                    return n
                part = ack.with_suffix('.part')
                part.write_text(ticket)
                part.replace(ack)
        peak['footprint_bytes'] = max(peak['footprint_bytes'], n)
        return n

    def space(path):
        phase = phases.setdefault(phase_name(control), Counter())
        size = tree_bytes(control) if path == temp else (
            tree_bytes(staged) if operation == 'build' else 0)
        key = 'temporary_bytes' if path == temp else 'staging_bytes'
        phase[key] = max(phase[key], size)
        role = 'temp' if path == temp else 'data'
        available = probes.free_bytes(path)
        observe_free(phase, role, available)
        return min(available, pending_lows.pop(role, available))

    try:
        watched = stage9._watch(process.pid, control, destination, temp, limits,
                                stage9.Probes(sample, space, probes.clock), started)
        process.returncode = os.waitstatus_to_exitcode(watched.status)
    except BaseException:
        stage9._send(process.pid, signal.SIGKILL)
        process.wait()
        raise
    result = dict(success=False, operation=operation, run=run, identity=evidence, volumes=volumes,
                  launch_free_bytes=free, stop_reason=watched.stop_reason,
                  kill_reason=watched.kill_reason,
                  disk_low_bytes=watched.disk_low, exit_code=process.returncode,
                  elapsed_seconds=watched.ended - started,
                  footprint_peak_bytes=watched.peak_footprint,
                  peak_rss_bytes=watched.usage.ru_maxrss * (1 if sys.platform == 'darwin' else
                                                           1024),
                  footprint_probe_failures=watched.footprint_failures, phases=phases,
                  last_phase=phase_name(control))
    for phase in phases.values():
        for role, low in phase.get('disk_low_bytes', {}).items():
            current = result['disk_low_bytes'][role]
            result['disk_low_bytes'][role] = min(low, current) if current is not None else low
    details = control / 'resources.json'
    if details.is_file():
        result['resources'] = read(details)
        child_peak = result['resources'].get('peak_footprint_bytes', 0)
        result['footprint_peak_bytes'] = max(child_peak, watched.peak_footprint or 0)
        if child_peak >= limits.footprint_bytes or result['resources'].get('stop_reason'):
            result['stop_reason'] = result['stop_reason'] or 'footprint'
            if process.returncode == -signal.SIGKILL:
                result['kill_reason'] = result['kill_reason'] or 'footprint'
    if process.returncode == 0 and result['stop_reason'] is None and watched.peak_footprint:
        try:
            if identity(repository, data_dir, selection) != evidence:
                raise Refusal('checkout or selector changed')
            response_file = control / 'response.json'
            response = read(response_file)
            result['response_sha256'] = digest(response_file)
            result['success'] = _complete(result, response, operation, run, final, pin, limits,
                                          probes, control)
        except (ValueError, OSError, KeyError, TypeError, Refusal, subprocess.CalledProcessError):
            result['refusal'] = 'completion_evidence'
    save(control / 'result.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('pilot', 'build', 'verify', 'reconcile'))
    parser.add_argument('survey', choices=('acs',))
    parser.add_argument('run')
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--control-dir', type=Path, required=True)
    parser.add_argument('--outputs-sha256')
    parser.add_argument('--pilot-control', type=Path)
    args = parser.parse_args(argv)
    try:
        result = supervise(args.operation, args.run, data_dir=args.data_dir,
                           selection=args.selection,
                           control=args.control_dir, pin=args.outputs_sha256,
                           pilot_control=args.pilot_control)
    except (Refusal, OSError) as error:
        print(error.reason if isinstance(error, Refusal) else 'control or host unavailable',
              file=sys.stderr)
        return 1
    print(json.dumps({k: result[k] for k in ('success', 'operation', 'stop_reason', 'exit_code')}))
    return 0 if result['success'] else 1


if __name__ == '__main__':
    if (len(sys.argv) == 5 and sys.argv[1] == '_worker'
            and sys.argv[4] == 'embedding_data.worker_profiles'):
        raise SystemExit(worker(Path(sys.argv[2]), int(sys.argv[3])))
    raise SystemExit(main())
