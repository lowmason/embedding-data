'''Physical layout and single-group I/O for the ACS worker-profile replicate table.'''

from compression import zstd
from contextlib import contextmanager
from itertools import batched

import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from embedding_data import acs_target_tables as layout

FOOTER_BYTES = 16 << 20
GROUPS = 1536
GROUP_ROWS = 32768
GROUP_RESERVATION = 16 << 10
GROUP_BYTES = layout.GROUP_BYTES
COLUMN_BYTES = layout.CHUNK_BYTES
READ_ROWS = 4096
READ_BYTES = 16 << 20
WRITE_ROWS = 1024
STRING_BYTES = 256
ROW_STRING_BYTES = 1024
SERIES_ROWS = 80


def check_strings(values):
    size = 0
    for v in values:
        if isinstance(v, str):
            length = len(v.encode()) if len(v) <= STRING_BYTES else STRING_BYTES + 1
            if length > STRING_BYTES:
                raise ValueError('ACS replicate string width')
            size += length
        elif not (v is None or type(v) is float or type(v) is int and v.bit_length() <= 64):
            raise ValueError('ACS replicate non-scalar field')
    if size > ROW_STRING_BYTES:
        raise ValueError('ACS replicate row width')


def footer_size(path):
    with path.open('rb') as stream:
        size = stream.seek(0, 2)
        if size < 12:
            raise ValueError('ACS replicate footer extent')
        stream.seek(0)
        magic = stream.read(4)
        stream.seek(-8, 2)
        trailer = stream.read(8)
        n = int.from_bytes(trailer[:4], 'little')
        if magic != b'PAR1' or trailer[4:] != b'PAR1' or not 0 < n <= min(FOOTER_BYTES, size-12):
            raise ValueError('ACS replicate footer extent')
        return n


@contextmanager
def metadata_reader(path, max_columns):
    footer = footer_size(path)
    with pq.ParquetFile(path, pre_buffer=False, memory_map=False,
                        thrift_string_size_limit=65536,
                        thrift_container_size_limit=GROUPS) as file:
        if (file.metadata.serialized_size != footer or file.num_row_groups > GROUPS
                or file.metadata.num_columns > max_columns
                or len(file.schema_arrow.serialize()) > 65536):
            raise ValueError('ACS replicate metadata extent')
        yield file


def _plain_pages(source, column, data_end):
    # The pinned PLAIN writer emits V1 data pages without a dictionary, checksum,
    # index, or statistics. Verify its small fixed compact-protocol record, then
    # skip the payload. A bounded column footer alone cannot authorize a larger page.
    source.seek(column.data_page_offset)
    end = source.tell() + column.total_compressed_size
    if source.tell() < 4 or end > data_end:
        raise ValueError('ACS replicate page extent')
    raw = count = 0
    def expect(literal):
        if source.read(len(literal)) != literal:
            raise ValueError('ACS replicate page layout')

    def positive_i32():
        size = 0
        for shift in range(0, 32, 7):
            byte = source.read(1)
            if not byte:
                break
            value = byte[0]
            size |= (value & 127) << shift
            if value < 128:
                if size & 1 or size > 0xfffffffe:
                    break
                return size // 2
        raise ValueError('ACS replicate page integer')

    while source.tell() < end:
        start = source.tell()
        expect(bytes.fromhex('150015'))  # DATA_PAGE, then uncompressed_page_size.
        plain = positive_i32()
        expect(b'\x15')
        packed = positive_i32()
        expect(bytes.fromhex('2c15'))  # data_page_header.num_values.
        count += positive_i32()
        # PLAIN, RLE definition/repetition levels, empty Statistics, end of both structs.
        expect(bytes.fromhex('1500150615061c000000'))
        data = source.tell()
        raw += data - start + plain
        if (raw > column.total_uncompressed_size or count > column.num_values
                or not 0 < packed <= end - data or not 0 < plain <= COLUMN_BYTES):
            raise ValueError('ACS replicate page extent')
        header = source.read(min(packed, 18))
        info = zstd.get_frame_info(header)
        if len(header) < 6 or info.decompressed_size != plain or info.dictionary_id != 0:
            raise ValueError('ACS replicate page compression')
        if not header[4] & 32:
            # Multi-segment frames declare a separate decompressor window.
            exponent, mantissa = divmod(header[5], 8)
            base = 1 << (exponent + 10)
            if base + (base >> 3) * mantissa > COLUMN_BYTES:
                raise ValueError('ACS replicate page compression window')
        source.seek(data + packed)
    if count != column.num_values or raw != column.total_uncompressed_size:
        raise ValueError('ACS replicate page totals')


@contextmanager
def reader(path, schema):
    with metadata_reader(path, len(schema)) as file, path.open('rb') as source:
        metadata = file.metadata
        wanted = pl.DataFrame(schema=schema).to_arrow().schema
        if (not file.schema_arrow.equals(wanted, check_metadata=True)
                or metadata.num_columns != len(schema)):
            raise ValueError('ACS replicate schema or metadata layout')
        data_end = path.stat().st_size - metadata.serialized_size - 8
        for i in range(file.num_row_groups):
            group = metadata.row_group(i)
            packed = plain = 0
            if not 0 < group.num_rows <= GROUP_ROWS:
                raise ValueError('ACS replicate group rows')
            for j in range(group.num_columns):
                col = group.column(j)
                if (col.file_path or col.compression != 'ZSTD'
                        or set(col.encodings) - {'RLE', 'PLAIN'} or col.has_dictionary_page
                        or col.is_stats_set or col.has_column_index or col.has_offset_index
                        or col.metadata or col.num_values != group.num_rows
                        or not 0 < col.total_compressed_size <= COLUMN_BYTES
                        or not 0 < col.total_uncompressed_size <= COLUMN_BYTES):
                    raise ValueError('ACS replicate column layout')
                _plain_pages(source, col, data_end)
                packed += col.total_compressed_size
                plain += col.total_uncompressed_size
            if max(packed, plain) > GROUP_BYTES or plain != group.total_byte_size:
                raise ValueError('ACS replicate group bytes')
        yield file


def batches(file):
    # Explicit groups and synchronous Arrow reads prevent native read-ahead across groups.
    for i in range(file.num_row_groups):
        for batch in file.iter_batches(batch_size=READ_ROWS, row_groups=[i], use_threads=False):
            if batch.get_total_buffer_size() > READ_BYTES or batch.num_rows > READ_ROWS:
                raise ValueError('ACS replicate decoded batch')
            total_width = pa.scalar(0, pa.int64())
            for field, column in zip(batch.schema, batch.columns, strict=True):
                if pa.types.is_large_string(field.type) or pa.types.is_string(field.type):
                    widths = pc.binary_length(column)
                    if (pc.max(widths).as_py() or 0) > STRING_BYTES:
                        raise ValueError('ACS replicate string width')
                    total_width = pc.add(total_width, pc.fill_null(widths, 0))
            if pc.max(total_width).as_py() > ROW_STRING_BYTES:
                raise ValueError('ACS replicate row width')
            yield batch


class _Writer(layout._Writer):
    def _stage(self, batch):
        # Every non-final group is exactly GROUP_ROWS rows. With at most 1024 UTF-8
        # bytes/row all columns together, this bounds both group count and payload.
        if self.batch_rows + batch.num_rows > GROUP_ROWS:
            self.flush()
        size = batch.get_total_buffer_size()
        if self.batch_bytes + size > GROUP_BYTES or size > layout.BATCH_BYTES:
            raise ValueError('ACS replicate output staging bytes')
        self.telemetry(dict(event='output-batch', rows=batch.num_rows, bytes=size))
        self.batches.append(batch)
        self.batch_rows += batch.num_rows
        self.batch_bytes += size

    def flush(self):
        if self.batches and self.groups >= GROUPS:
            raise ValueError('ACS replicate group limit')
        previous = self.footer_bound
        super().flush()
        # Stage 9 reserves a witnessed prospective envelope before the native append.
        # One witness group can grow that reservation before this narrower check.
        if self.footer_bound - previous > GROUP_RESERVATION or self.footer_bound > FOOTER_BYTES:
            raise ValueError('ACS replicate footer reservation')


def write(path, schema, keys, rows, observe):
    peaks = {}
    def event(info):
        if info['event'] in ('writer-group', 'output-batch'):
            label = 'group' if info['event'] == 'writer-group' else 'batch'
            for key in ('rows', 'bytes'):
                field = f'max_{label}_{key}'
                peaks[field] = max(peaks.get(field, 0), info[key])
        if info['event'] == 'writer-finished':
            observe('replicate_io', operation='write', rows=info['rows'], groups=info['groups'],
                    footer_bytes=info['footer'], reserved_footer_bytes=info['footer_bound'],
                    **peaks)
    writer = _Writer(path, schema, keys, event)
    try:
        for records in batched(rows, WRITE_ROWS):
            # Only flat scalars reach the Arrow converter. The byte limit applies to every
            # UTF-8 value, including repeated statistic IDs and nullable exact-mass strings.
            for row in records:
                check_strings(row.values())
            batch = pa.RecordBatch.from_pylist(records, schema=writer.arrow_schema)
            writer.append_batch(batch)
        writer.finish()
    finally:
        writer.close()


def equal(left, right, schema, observe):
    with reader(left, schema) as a, reader(right, schema) as b:
        if a.metadata.num_rows != b.metadata.num_rows:
            return False
        pairs = [iter(batches(a)), iter(batches(b))]
        parts = [None, None]
        offsets = [0, 0]
        checked = max_rows = simultaneous_bytes = 0
        while True:
            for i, stream in enumerate(pairs):
                if parts[i] is None or offsets[i] == parts[i].num_rows:
                    parts[i] = next(stream, None)
                    offsets[i] = 0
            if any(part is None for part in parts):
                break
            max_rows = max(max_rows, *(p.num_rows for p in parts))
            simultaneous_bytes = max(simultaneous_bytes,
                                     sum(p.get_total_buffer_size() for p in parts))
            size = min(p.num_rows - n for p, n in zip(parts, offsets, strict=True))
            if not parts[0].slice(offsets[0], size).equals(parts[1].slice(offsets[1], size)):
                return False
            checked += size
            offsets = [n + size for n in offsets]
        if not all(part is None for part in parts) or checked != a.metadata.num_rows:
            return False
        observe('replicate_io', operation='replay', rows=checked, groups=a.num_row_groups,
                max_batch_rows=max_rows, simultaneous_arrow_bytes=simultaneous_bytes)
        return True


def resident_limits(columns):
    # Two live file contexts cover replay. Each has a serialized footer, the native
    # Thrift/Arrow/Polars descriptors, and per-column objects. PLAIN flat strings can
    # expand only by validity, per-row offsets/views and scalar alignment when decoded.
    # Eight complete group images per context cover decode, conversion, key sort/hash,
    # previous/current windows, codec scratch and equality. The independent auditor
    # slices one group and retains a single stat vector, never an all-file Python list.
    group_image = GROUP_BYTES + GROUP_ROWS * columns * 32
    return dict(footers=2 * (32 * FOOTER_BYTES + GROUPS * columns * (16 << 10)),
                compressed_groups=2 * GROUP_BYTES, decoded_workspaces=2 * 8 * group_image,
                writer_staging=2 * (GROUP_BYTES + layout.BATCH_BYTES
                                    + layout.PYTHON_STAGING_BYTES),
                sqlite_series=8 * SERIES_ROWS * columns * (4 * STRING_BYTES + 256),
                # Batch of Python dictionaries, string objects, conversion lists/UTF8 cache.
                python_conversion=WRITE_ROWS * columns * (4 * STRING_BYTES + 256))
