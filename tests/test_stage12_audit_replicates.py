'''Independent bounded ACS replica audit and disk-vector regression.'''

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reconcile_stage12 as audit

def stat(i):
    return dict(frame='native', source='acs', family='worker_profile', unit_a_type='industry',
                unit_a=f'code{i:07}', unit_b_type='feature', unit_b='category', measure='share',
                sample_set='annual-core-2023-2024', vintage='acs-native', universe='workers')


def series(i):
    return [dict(replicate=j, pool_divisor=2, numerator_sum_exact=str(i * 81 + j),
                 denominator_sum_exact=str(40000 + i), estimate=(i * 81 + j) / (40000 + i),
                 status='defined', reason=None) for j in range(1, 81)]


def published(directory, mode='ok'):
    records = [dict(**stat(i), **r) for i in range(3) for r in series(i)]
    if mode == 'duplicate':
        records[33] = records[32]
    if mode == 'missing':
        del records[33]
    if mode == 'altered':
        records[33]['numerator_sum_exact'] = '998877'
    schema = {**dict.fromkeys(stat(0), pl.String), 'replicate': pl.UInt16,
              'pool_divisor': pl.UInt8,
              'numerator_sum_exact': pl.String, 'denominator_sum_exact': pl.String,
              'estimate': pl.Float64, 'status': pl.String, 'reason': pl.String}
    data = pl.DataFrame(records, schema=schema)
    path = directory / 'replicates.parquet'
    pq.write_table(data.to_arrow(), path, use_dictionary=False, write_statistics=False,
                   compression='zstd', row_group_size=33, data_page_version='1.0')
    return path, data


@pytest.mark.parametrize('mode', ['ok', 'duplicate', 'missing', 'altered'])
def test_bounded_audit_crosses_group_inside_one_scientific_vector(tmp_path, monkeypatch, mode):
    file, data = published(tmp_path, mode)
    scan = pl.scan_parquet
    groups = []

    def checked_scan(source, **kwargs):
        assert source != file and kwargs['parallel'] == 'none'
        groups.append(pq.ParquetFile(source).metadata.num_row_groups)
        source.seek(0)
        return scan(source, **kwargs)

    monkeypatch.setattr(pl, 'scan_parquet', checked_scan)
    with closing(sqlite3.connect(tmp_path / 'book.sqlite')) as db:
        book = audit.Book(db, ('2023', '2024'))
        for i in range(3):
            book.put('replicates', stat(i), series(i))
        proof = book.compare(tmp_path, 'replicates', bounded_acs=True)
        result = book.result()
        assert proof['rows'] == data.height and proof['groups'] == len(groups)
        assert groups == [1] * 8 and proof['max_group_rows'] == 33
        assert proof['max_compressed_bytes'] and proof['max_uncompressed_bytes']
        assert result['status'] == ('equal' if mode == 'ok' else 'unequal')
        if mode == 'duplicate':
            assert result['reasons']['table_order'] and result['missing_rows'] == 1
        if mode == 'missing':
            assert result['missing_rows'] == 1
        if mode == 'altered':
            assert result['field_mismatches'] == {'numerator_sum_exact': 1}


def test_audit_refuses_oversize_before_polars_scan(tmp_path, monkeypatch):
    file, _ = published(tmp_path)
    size = file.stat().st_size
    with file.open('r+b') as stream:
        stream.seek(-8, 2)
        stream.write((size + 1).to_bytes(4, 'little'))
    monkeypatch.setattr(pl, 'scan_parquet', lambda *a, **kw: pytest.fail('decoded before bounds'))
    with closing(sqlite3.connect(':memory:')) as db, pytest.raises(ValueError, match='replicate'):
        audit.Book(db, ()).compare(tmp_path, 'replicates', bounded_acs=True)


def test_sqlite_replica_vectors_compress_on_disk_and_keep_missing_counts(tmp_path):
    plain = tmp_path / 'plain.sqlite'
    packed = tmp_path / 'packed.sqlite'
    count = 256
    for file in [plain, packed]:
        with closing(sqlite3.connect(file)) as db:
            book = audit.Book(db, ('2023', '2024'))
            for i in range(count):
                row, payload = stat(i), series(i)
                if file == packed:
                    book.put('replicates', row, payload)
                else:
                    key = audit.public_key('replicates', row)
                    db.execute('INSERT INTO expected VALUES (?,?,?,?,?)',
                               ('replicates', key, audit.category('replicates', row),
                                key, audit.science.compact(payload)))
            db.commit()
            if file == packed:
                assert book.result()['missing_rows'] == count * 80
    assert packed.stat().st_size * 2 < plain.stat().st_size


def test_legacy_dictionary_series_survives_compatible_read_but_cannot_prove_plain(tmp_path):
    file, sample = published(tmp_path)
    data = pl.concat([sample] * 24)
    pq.write_table(data.to_arrow(), file, compression='zstd', row_group_size=2000)
    proof = {}
    out = pl.concat(audit.replica_io.windows(file, proof, strict=False))
    assert out.equals(data) and proof['plain'] is False
    with pytest.raises(ValueError, match='replicate'):
        list(audit.replica_io.windows(file, {}, strict=True))


def test_published_string_limit_refuses_extreme_value(tmp_path):
    file, frame = published(tmp_path)
    pq.write_table(frame.with_columns(pl.lit('x' * 257).alias('reason')).to_arrow(), file,
                   use_dictionary=False, write_statistics=False, compression='zstd')
    with pytest.raises(ValueError, match='replicate'):
        list(audit.replica_io.windows(file, {}, strict=True))


def test_refuses_oversize_page_before_decoding(tmp_path, monkeypatch):
    file, _ = published(tmp_path)
    with file.open('r+b') as source:
        _, reader, _, _ = audit.replica_io.replicated_file(source)
        meta = reader.value(12)[1][1][1][0][3][1]
        source.seek(meta[9][1])
        header = audit.replica_io.Compact(source.read(64))
        number, kind = header.field(0)
        header.value(kind)
        assert header.field(number) == (2, 5)
        source.seek(meta[9][1] + header.pos)
        source.write(audit.replica_io.integer(1 << 30))
    monkeypatch.setattr(pl, 'scan_parquet', lambda *a, **kw: pytest.fail('decoded before bounds'))
    with pytest.raises(ValueError, match='replicate'):
        list(audit.replica_io.windows(file, {}, strict=True))


def test_empty_historical_replicate_file_preserves_zero_population(tmp_path):
    file, frame = published(tmp_path)
    pq.write_table(frame.head(0).to_arrow(), file, compression='zstd')
    assert audit.replica_io.identity(file) == (frame.schema, 0)
    proof = {}
    assert list(audit.replica_io.windows(file, proof, strict=False)) == []
    assert proof['rows'] == 0


@pytest.mark.parametrize('header_bytes', [bytes([0, 160]), bytes([40, 255])])
def test_invalid_compression_frame_stops_before_native_decode(tmp_path, monkeypatch, header_bytes):
    file, _ = published(tmp_path)
    with file.open('r+b') as source:
        _, reader, _, _ = audit.replica_io.replicated_file(source)
        meta = reader.value(12)[1][1][1][0][3][1]
        start = meta[9][1]
        source.seek(start)
        header = audit.replica_io.Compact(source.read(128))
        header.descriptor(12)
        source.seek(start + header.pos)
        assert source.read(4) == b'\x28\xb5\x2f\xfd'
        source.write(header_bytes)  # 1 GiB window or reserved ZSTD header bit
    monkeypatch.setattr(pl, 'scan_parquet', lambda *a, **kw: pytest.fail('decoded before bounds'))
    with pytest.raises(ValueError, match='replicate'):
        list(audit.replica_io.windows(file, {}, strict=True))


def test_expected_vectors_use_a_bounded_file_backed_sqlite_cache(tmp_path):
    with closing(sqlite3.connect(tmp_path / 'cache.sqlite')) as db:
        db.execute('PRAGMA cache_size=-262144')
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA cache_spill=OFF')
        db.execute('PRAGMA mmap_size=1073741824')
        audit.Book(db, ('2023', '2024'))
        assert db.execute('PRAGMA cache_size').fetchone() == (-8192,)
        assert db.execute('PRAGMA temp_store').fetchone() == (1,)
        assert db.execute('PRAGMA cache_spill').fetchone()[0] > 0
        assert db.execute('PRAGMA mmap_size').fetchone() == (0,)
