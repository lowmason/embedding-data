'''Read one flat ACS replicate row group at a time with only stdlib and Polars.

The compact-Thrift reader accepts the primitive/container types present in native Parquet
metadata. The complete file's footer never goes to a native decoder. A synthetic, one-group
Parquet footer preserves the original schema and column metadata and rebases page offsets.
Only the selected chunks, the PAR1 framing and that footer reach the Polars scanner.
'''

from compression import zstd
from io import BytesIO

import polars as pl

FOOTER_BYTES = 16 << 20
GROUPS = 1536
GROUP_ROWS = 32768
LEGACY_ROWS = 65536
GROUP_BYTES = 64 << 20
CHUNK_BYTES = 32 << 20
DESCRIPTOR_BYTES = 64 << 10
COLUMNS = 18
# Compact protocol type tags used by the pinned writer.
I32, I64, BINARY, LIST, STRUCT = 5, 6, 8, 9, 12


def check(ok):
    if not ok:
        raise ValueError('replicate physical envelope')


class Compact:
    def __init__(self, data):
        self.data = memoryview(data)
        self.pos = 0

    def take(self, n):
        end = self.pos + n
        check(0 <= n and end <= len(self.data))
        value = self.data[self.pos:end]
        self.pos = end
        return value

    def descriptor(self, kind):
        cursor = Compact(self.data[self.pos:self.pos + DESCRIPTOR_BYTES])
        value = cursor.value(kind)
        self.pos += cursor.pos
        return value

    def byte(self):
        return self.take(1)[0]

    def unsigned(self):
        n = 0
        for shift in range(0, 70, 7):
            b = self.byte()
            n |= (b & 127) << shift
            if b < 128:
                return n
        raise ValueError('replicate compact integer')

    def integer(self):
        value = self.unsigned()
        return (value >> 1) ^ -(value & 1)

    def field(self, previous):
        h = self.byte()
        if h == 0:
            return 0, 0
        delta, kind = divmod(h, 16)
        number = previous + delta if delta else self.integer()
        check(0 < number <= 32767 and kind != 0)
        return number, kind

    def sequence(self):
        size, kind = divmod(self.byte(), 16)
        return (self.unsigned() if size == 15 else size), kind

    def value(self, kind, depth=0):
        check(depth < 12)
        if kind in (1, 2):
            return None
        if kind in (3, 7):
            return self.take(1 if kind == 3 else 8)
        if kind in (4, I32, I64):
            return self.integer()
        if kind == BINARY:
            n = self.unsigned()
            check(n <= DESCRIPTOR_BYTES)
            return self.take(n)
        if kind == LIST:
            n, item = self.sequence()
            check(n <= 64)
            return item, [self.value(item, depth + 1) for _ in range(n)]
        check(kind == STRUCT)
        result = {}
        field = 0
        while True:
            field, typ = self.field(field)
            if not typ:
                return result
            check(field not in result and len(result) < 64)
            result[field] = (typ, self.value(typ, depth + 1))


def unsigned(n):
    result = bytearray()
    while n >= 128:
        result.append((n & 127) | 128)
        n >>= 7
    result.append(n)
    return result


def integer(n):
    return unsigned((n << 1) ^ (n >> 63))


def encode(kind, value):
    if kind in (1, 2):
        return b''
    if kind in (3, 7):
        return value
    if kind in (4, I32, I64):
        return integer(value)
    if kind == BINARY:
        return unsigned(len(value)) + value
    if kind == LIST:
        item, entries = value
        n = len(entries)
        encoded = bytearray([min(n, 15) * 16 + item])
        if n >= 15:
            encoded.extend(unsigned(n))
        for entry in entries:
            encoded.extend(encode(item, entry))
        return encoded
    check(kind == STRUCT)
    encoded = bytearray()
    previous = 0
    for number, (typ, entry) in sorted(value.items()):
        delta = number - previous
        if 0 < delta < 16:
            encoded.append(delta * 16 + typ)
        else:
            encoded.append(typ)
            encoded.extend(integer(number))
        encoded.extend(encode(typ, entry))
        previous = number
    encoded.append(0)
    return encoded


def item(fields, index, typ):
    check(index in fields and fields[index][0] == typ)
    return fields[index][1]


def replicated_file(source):
    size = source.seek(0, 2)
    check(size >= 12)
    source.seek(0)
    check(source.read(4) == b'PAR1')
    source.seek(-8, 2)
    length = int.from_bytes(source.read(4), 'little')
    check(source.read(4) == b'PAR1' and 0 < length <= min(size - 12, FOOTER_BYTES))
    start = size - length - 8
    source.seek(start)
    reader = Compact(source.read(length))
    fields = {}
    previous = 0
    # FileMetaData version, schema and num_rows precede the row-group list. All versions of
    # the producer and Polars fixture writer use this field order.
    for expected, typ in [(1, I32), (2, LIST), (3, I64), (4, LIST)]:
        number, kind = reader.field(previous)
        check((number, kind) == (expected, typ))
        if number < 4:
            fields[number] = kind, reader.descriptor(kind)
        previous = number
    check(item(fields, 1, I32) in (1, 2) and item(fields, 3, I64) >= 0)
    child, schema = item(fields, 2, LIST)
    check(child == STRUCT and len(schema) == COLUMNS + 1 and item(schema[0], 5, I32) == COLUMNS)
    check(all(5 not in f and item(f, 3, I32) in (0, 1)
              and item(f, 1, I32) in (1, 5, 6) for f in schema[1:]))
    groups, kind = reader.sequence()
    check(kind == STRUCT and 0 <= groups <= GROUPS and reader.pos <= DESCRIPTOR_BYTES)
    return fields, reader, groups, start


def finish_view(stream, fields, rows, groups):
    footer = encode(STRUCT, {**fields, 3: (I64, rows), 4: (LIST, (STRUCT, groups))})
    check(len(footer) <= DESCRIPTOR_BYTES)
    stream.write(footer)
    stream.write(len(footer).to_bytes(4, 'little') + b'PAR1')
    stream.seek(0)
    return stream


def identity(file):
    with file.open('rb') as source:
        fields, _, _, _ = replicated_file(source)
    with BytesIO(b'PAR1') as empty:
        empty.seek(4)
        schema = pl.read_parquet_schema(finish_view(empty, fields, 0, []))
    return schema, item(fields, 3, I64)


def dictionary_width(page, n, size, codec):
    if codec == 6:
        decoder = zstd.ZstdDecompressor(options={zstd.DecompressionParameter.window_log_max: 25})
        page = decoder.decompress(page, max_length=size + 1)
        check(decoder.eof and not decoder.unused_data)
    else:
        check(codec == 0)
    check(len(page) == size)
    content = Compact(page)
    width = 0
    for _ in range(n):
        length = int.from_bytes(content.take(4), 'little')
        width = max(width, length)
        content.take(length)
    check(content.pos == size)
    return width


def validate_codec(page, codec, size):
    if codec == 0:
        check(len(page) == size)
        return
    check(codec == 6 and len(page) >= 6 and page[:4] == bytes.fromhex('28b52ffd'))
    info = zstd.get_frame_info(page)
    check(info.decompressed_size in (None, size) and info.dictionary_id == 0)
    if not page[4] & 32:  # Multi-segment ZSTD frames carry a separate window descriptor.
        exponent, mantissa = divmod(page[5], 8)
        base = 1 << (10 + exponent)
        check(base + (base >> 3) * mantissa <= CHUNK_BYTES)


def validate_pages(blob, meta, plain, rows):
    cursor = Compact(blob)
    raw = values = 0
    dictionary = False
    string = item(meta, 1, I32) == 6
    declared = item(meta, 6, I64)
    while cursor.pos < len(blob):
        start = cursor.pos
        header = cursor.descriptor(STRUCT)
        kind, size = item(header, 1, I32), item(header, 2, I32)
        raw += cursor.pos - start + size
        check(0 <= size <= CHUNK_BYTES and raw <= declared)
        page = cursor.take(item(header, 3, I32))
        validate_codec(page, item(meta, 4, I32), size)
        if kind == 2:  # DictionaryPage
            definition = item(header, 7, STRUCT)
            n = item(definition, 1, I32)
            check(not plain and not dictionary and start == 0 and 0 <= n <= rows
                  and item(definition, 2, I32) in (0, 2))
            if string:
                width = dictionary_width(page, n, size, item(meta, 4, I32))
                check(width <= max(256, GROUP_BYTES // (COLUMNS * rows)))
            dictionary = True
        else:
            check(kind == 0)
            definition = item(header, 5, STRUCT)
            n, encoding = item(definition, 1, I32), item(definition, 2, I32)
            check(0 < n <= rows - values)
            values += n
            if encoding in (2, 8):
                check(dictionary)
            elif encoding != 0:
                # Only small compatible delta-encoded strings can be expanded by a codec.
                check(not plain and (not string or rows * size <= GROUP_BYTES // COLUMNS))
    check(values == rows and raw == declared)


def one_group(source, stream, fields, group, data_end, strict):
    chunk_type, chunks = item(group, 1, LIST)
    rows, raw = item(group, 3, I64), item(group, 2, I64)
    check(chunk_type == STRUCT and len(chunks) == COLUMNS
          and 0 < rows <= (GROUP_ROWS if strict else LEGACY_ROWS) and 0 < raw <= GROUP_BYTES)
    raw_sum = encoded_sum = 0
    rebased, layout = [], True
    schema = item(fields, 2, LIST)[1][1:]
    for chunk, field in zip(chunks, schema, strict=True):
        check(1 not in chunk)  # an external column file is never a bundle member
        meta = item(chunk, 3, STRUCT)
        physical = item(meta, 1, I32)
        check(physical == item(field, 1, I32) and item(meta, 3, LIST) ==
              (BINARY, [item(field, 4, BINARY)]) and item(meta, 5, I64) == rows)
        uncompressed, compressed = item(meta, 6, I64), item(meta, 7, I64)
        raw_sum += uncompressed
        encoded_sum += compressed
        check(0 < uncompressed <= CHUNK_BYTES and 0 < compressed <= CHUNK_BYTES
              and encoded_sum <= GROUP_BYTES and raw_sum <= raw)
        data_page = item(meta, 9, I64)
        start = item(meta, 11, I64) if 11 in meta else data_page
        check(4 <= start <= data_page < start + compressed <= data_end)
        types, encodings = item(meta, 2, LIST)
        plain = (types == I32 and set(encodings) <= {0, 3} and item(meta, 4, I32) == 6
                 and set(meta) <= {1, 2, 3, 4, 5, 6, 7, 9, 13, 16} and set(chunk) <= {2, 3})
        if not plain:
            check(not strict)
            layout = False
        relative = stream.tell()
        source.seek(start)
        blob = source.read(compressed)
        check(len(blob) == compressed)
        try:
            validate_pages(blob, meta, plain, rows)
        except zstd.ZstdError as exc:
            raise ValueError('replicate compression frame') from exc
        stream.write(blob)
        # Copy only required metadata, including the original encoding list. Page indexes and
        # statistics can refer to removed data or drive extra reads and are unnecessary here.
        updated = {k: meta[k] for k in (1, 2, 3, 4, 5, 6, 7)}
        updated[9] = I64, relative + data_page - start
        if 11 in meta:
            updated[11] = I64, relative
        rebased.append({2: (I64, 0), 3: (STRUCT, updated)})
    check(raw_sum == raw)
    record = {1: (LIST, (STRUCT, rebased)), 2: (I64, raw), 3: (I64, rows)}
    finish_view(stream, fields, rows, [record])
    return rows, raw, encoded_sum, layout


def windows(file, proof, *, strict):
    with file.open('rb') as source:
        fields, reader, groups, data_end = replicated_file(source)
        proof.update(rows=0, groups=0, max_group_rows=0, max_compressed_bytes=0,
                     max_uncompressed_bytes=0, max_decoded_bytes=0, footer_bytes=len(reader.data),
                     plain=True)
        for _ in range(groups):
            group = reader.descriptor(STRUCT)
            if item(group, 3, I64) == 0:
                chunks = item(group, 1, LIST)[1]
                check(not strict and 0 <= item(group, 2, I64) <= GROUP_BYTES
                      and len(chunks) == COLUMNS
                      and all(item(item(c, 3, STRUCT), 5, I64) == 0 for c in chunks))
                proof['plain'] = False
                proof['groups'] += 1
                continue
            with BytesIO(b'PAR1') as view:
                view.seek(4)
                n, raw, encoded, plain = one_group(source, view, fields, group, data_end, strict)
                frame = (pl.scan_parquet(view, parallel='none', low_memory=True, cache=False)
                         .slice(0, n).collect(engine='streaming'))
            check(frame.height == n)
            if strict:
                widths = [pl.col(k).str.len_bytes() for k, dtype in frame.schema.items()
                          if dtype == pl.String]
                check(not frame.select((pl.max_horizontal(widths) > 256).any()
                                       | (pl.sum_horizontal(widths) > 1024).any()).item())
            proof['groups'] += 1
            proof['rows'] += n
            proof['plain'] &= plain
            for k, v in [('group_rows', n), ('compressed_bytes', encoded),
                         ('uncompressed_bytes', raw), ('decoded_bytes', frame.estimated_size())]:
                key = 'max_' + k
                proof[key] = max(proof[key], v)
            yield frame
            del frame
        check(proof['rows'] == item(fields, 3, I64))
