'''Exercise the bounded writer, systematic validation and replay on synthetic ACS aggregates.'''

import sys
from pathlib import Path

import polars as pl
import pytest

from embedding_data import worker_profile_contract as contract
from embedding_data import worker_profile_estimation as est
from embedding_data import worker_profile_replicates as replicas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import stage12_guard as guard  # noqa: E402

def rows(count):
    for i in range(count):
        group, rep = divmod(i, 80)
        yield dict(frame='native', source='acs', family='worker_profile',
                   unit_a_type='acs_industry_category', unit_a=f'{group:09d}',
                   unit_b_type='acs_age', unit_b='q25', universe='civilian_employed:strict',
                   sample_set='annual-core-2023-2024', vintage='acs-native', measure='quantile_25',
                   replicate=rep+1, pool_divisor=2, numerator_sum_exact=None,
                   denominator_sum_exact=str(137 * (rep + 1)), estimate=17., status='defined',
                   reason=None)


def publish(path, stream):
    replicas.write(path, est.REPLICATE_SCHEMA, est.KEYS['replicates'], stream, est.observe)


@pytest.mark.parametrize('n', [80 * 110, 80 * 2100])
def test_replicate_physical_limits_and_exact_replay(n, tmp_path):
    file = tmp_path / 'observed.parquet'
    control = tmp_path / 'expected.parquet'
    publish(file, rows(n))
    publish(control, rows(n))
    assert replicas.equal(file, control, est.REPLICATE_SCHEMA, est.observe)
    with replicas.reader(file, est.REPLICATE_SCHEMA) as opened:
        batches = [batch.num_rows for batch in replicas.batches(opened)]
        assert sum(batches) == n and max(batches) <= replicas.READ_ROWS
        assert opened.num_row_groups >= (2 if n > replicas.GROUP_ROWS else 1)
    support = pl.DataFrame([r for r in rows(n) if r['replicate'] == 1]).select(*est.STAT)
    assert contract._acs_replica_checks(file, support.lazy()) == n


@pytest.mark.parametrize('fault', ['alter', 'missing', 'duplicate', 'bad_stat', 'null', 'design'])
def test_late_cross_batch_disagreement(fault, tmp_path):
    file, other = [tmp_path / (name + '.parquet') for name in ('first', 'second')]
    n = replicas.READ_ROWS + 160
    n -= n % 80
    def altered():
        for i, row in enumerate(rows(n)):
            if i == replicas.READ_ROWS:
                if fault == 'missing':
                    continue
                if fault == 'duplicate':
                    yield row
                if fault == 'alter':
                    row['estimate'] += .25
                if fault == 'null':
                    row['status'] = None
                if fault == 'bad_stat':
                    row['unit_a'] = 'unexpected'
                if fault == 'design':
                    row['pool_divisor'] = 3
            yield row
    publish(file, rows(n))
    publish(other, altered())
    assert not replicas.equal(file, other, est.REPLICATE_SCHEMA, est.observe)
    support = pl.DataFrame([r for r in rows(n) if r['replicate'] == 1]).select(*est.STAT)
    if fault != 'alter':
        with pytest.raises(ValueError):
            contract._acs_replica_checks(other, support.lazy())


def test_refuses_oversize_variable_width_and_footer_before_decoding(tmp_path, monkeypatch):
    row = next(rows(1))
    row['unit_b'] = 'é' * (replicas.STRING_BYTES // 2 + 1)
    with pytest.raises(ValueError, match='width'):
        publish(tmp_path / 'wide.parquet', [row])
    file = tmp_path / 'footer.parquet'
    publish(file, rows(80))
    monkeypatch.setattr(replicas, 'FOOTER_BYTES', 6)
    with pytest.raises(ValueError, match='footer'):
        with replicas.reader(file, est.REPLICATE_SCHEMA):
            pytest.fail('opened an oversized footer')


def test_projection_requires_witnesses_and_retains_other_tables():
    def size(n):
        return dict(rows=n, bytes=n, uncompressed=2*n, decoded=8*n)
    measured = dict(selected_rows={'2023': 100}, slice=dict(
        tables={'support': 100, 'replicates': 8000},
        table_sizes={'support': size(100), 'replicates': size(8000)}, report_bytes=1))
    resources = dict(peak_footprint_bytes=100, phases={'slice_estimate': dict(
        fixed_workspace_bytes=0, variable_workspace_bytes=50, native_temp_bytes=100)},
        buffers_by_phase={'slice_report': {'simultaneous_bytes': 10}})
    results = guard.projection(measured, {'2023': 200},
                               {'support': 1_000, 'replicates': 80_000}, resources)
    assert results['replicate_memory']['method'] == 'complete_table'
    assert results['replicate_memory']['full_table_bytes'] == 640_000
    assert results['largest_unbounded_table_bytes'] == 640_000


def test_refuse_unsubstantiated_page_before_native_decode(tmp_path):
    doc = tmp_path / 'page.parquet'
    publish(doc, rows(80))
    # Only the compressed data-page declaration changes. The encoded footer and the
    # nominal column extent still match the witness, but may no longer authorize decode.
    with doc.open('r+b') as f:
        f.seek(4)
        assert f.read(3) == bytes.fromhex('150015')
        original = f.read(1)
        f.seek(-1, 1)
        f.write(bytes([original[0] ^ 2]))
    with pytest.raises(ValueError, match='page'):
        with replicas.reader(doc, est.REPLICATE_SCHEMA):
            pytest.fail('inconsistent page reached native decode')


def test_writer_refuses_an_oversized_combined_row_or_untyped_input(tmp_path):
    for fault in ('aggregate', 'bytes'):
        row = next(rows(1))
        if fault == 'aggregate':
            row.update({k: 'a' * 256 for k in list(est.STAT)[:5]})
        else:
            row['reason'] = b'x' * 1400
        with pytest.raises(ValueError, match='width|scalar'):
            publish(tmp_path / (fault + '.parquet'), [row])


def test_empty_expected_and_changed_statistic_keys(tmp_path):
    file = tmp_path / 'series.parquet'
    publish(file, rows(160))
    keys = pl.DataFrame([next(rows(1))]).select(*est.STAT)
    for wrong in (keys.head(0), keys, keys.with_columns(pl.lit('other').alias('unit_a'))):
        with pytest.raises(ValueError, match='replicate_coverage'):
            contract._acs_replica_checks(file, wrong.lazy())

def test_acs_vector_store_uses_its_primary_key_and_capped_file_pages(tmp_path):
    from contextlib import closing

    with closing(est.disk_store(tmp_path / 'fragments.db')) as db:
        db.execute('PRAGMA mmap_size=104857600')
        db.execute('PRAGMA cache_spill=OFF')
        out = est.Fragments(db, ['replicates'], acs_series=True)
        assert db.execute('PRAGMA mmap_size').fetchone() == (0,)
        assert db.execute('PRAGMA cache_size').fetchone() == (-8192,)
        assert db.execute('PRAGMA cache_spill').fetchone()[0] > 0
        cols = out._columns('replicates')
        plan = db.execute(f'EXPLAIN QUERY PLAN SELECT {cols},payload FROM replicates '
                          f'ORDER BY {cols}').fetchall()
        assert [row[-1] for row in plan] == ['SCAN replicates']
