'''Durable product lifetimes and exact complete-prefix table assembly.'''

from pathlib import Path

import polars as pl
import pytest
from acs_target_fixtures import minimal_target

from embedding_data import acs_target_tables as tables
from embedding_data.acs_target_contract import AUXILIARY_KEYS, AUXILIARY_SCHEMAS
from embedding_data.target_contract import TARGET_KEY_COLUMNS, TARGET_SCHEMA

def fragment(name, frame, root, label):
    helper = getattr(tables, '_sink_table_fragment', None)
    assert helper is not None, 'owned durable table fragments are required'
    return helper(name, frame.lazy(), root / (label + '.parquet'))


def assemble(name, records, root):
    helper = getattr(tables, '_assemble_table_spilled', None)
    assert helper is not None, 'complete leading-prefix assembly is required'
    return helper(name, records, root)


@pytest.mark.parametrize('name', tables.TARGET_TABLES)
def test_global_prefix_order_preserves_variants_and_duplicate_corruption(tmp_path, name):
    records, frames = [], []
    for i, policy in enumerate(['strict', 'sensitivity', 'strict']):
        frame = pl.DataFrame([
            minimal_target(unit_a=a, unit_b=b, universe='civilian_employed:' + policy)
            for a in ['a', 'b'] for b in ['z', 'a']
        ], schema=TARGET_SCHEMA).sort(TARGET_KEY_COLUMNS)
        frames.append(frame)
        records.append(fragment(name, frame, tmp_path, str(i)))
    expected = pl.concat(frames).sort(TARGET_KEY_COLUMNS)
    assert not pl.concat(frames).equals(expected)
    actual = assemble(name, records, tmp_path).collect()
    assert actual.equals(expected)
    assert actual.height == 12  # Original duplicate strict rows must reach validation.


def test_typed_empty_and_residual_replicate_before_kind_order(tmp_path):
    schema = AUXILIARY_SCHEMAS['allocation_residuals']
    rows = []
    for kind in ['non_msa_no_cbsa', 'non_msa_micropolitan']:
        for rep in [0, 37, 80]:
            row = {name: None for name in schema}
            row.update(source='acs', family='area_mix', workplace_unit_type='puma',
                workplace_unit='a', code_unit_type='code', code_unit='b', sample_set='s',
                vintage='v', universe='u', product_id='p', component_year=0, replicate=rep,
                residual_type=kind, pool_divisor=2, weighted_mass=1., n_input_support=1,
                fractional_support_mass=1., flags=[])
            rows.append(row)
    frame = pl.DataFrame(rows, schema=schema)
    records = [fragment('allocation_residuals', frame.head(3), tmp_path, 'first'),
               fragment('allocation_residuals', frame.tail(3), tmp_path, 'last')]
    assert assemble('allocation_residuals', records, tmp_path).collect().equals(
        frame.sort(AUXILIARY_KEYS['allocation_residuals']))
    for name in tables.TABLES:
        child = tmp_path / ('empty-' + name)
        child.mkdir()
        actual = assemble(name, [], child).collect()
        expected = TARGET_SCHEMA if name in tables.TARGET_TABLES else AUXILIARY_SCHEMAS[name]
        assert list(actual.schema.items()) == list(expected.items())
        assert actual.is_empty()


def legacy_tables(selected, scratch):
    '''Small public-path oracle retaining the original eager assembly recipe.'''
    from embedding_data.acs_target_contract import PRODUCTS, RESIDUAL_SCHEMA, observed_counterpart
    from embedding_data.acs_target_estimation import aggregate_native, estimate
    from embedding_data.acs_target_membership import family_rows
    from embedding_data.acs_target_projection import allocate_area_mix, canonical_rows
    from embedding_data.acs_target_rules import read_rules
    from embedding_data.acs_target_units import build_units
    from embedding_data.acs_target_weights import weighted_source

    units = build_units(selected)
    rules = read_rules(selected.upstream.sources['acs/core'])
    nodes = {system: pl.read_parquet(selected.upstream.codes[system + '_nodes'])
             for system in ('naics', 'soc')}
    factors = pl.read_parquet(selected.tables['puma_county_factors'])
    counties = pl.read_parquet(selected.upstream.geography['county_reference'])
    outputs = {name: [] for name in tables.TABLES}
    outputs['target_units'].append(units)
    with weighted_source(selected, scratch) as source:
        for product in PRODUCTS:
            if product.view != 'observed':
                continue
            rows = family_rows(source.frame, product, rules, units)
            native = aggregate_native(rows)
            derived = [(native, pl.LazyFrame(schema=RESIDUAL_SCHEMA))]
            for projected in PRODUCTS:
                if projected.view == 'observed' or observed_counterpart(projected) != product:
                    continue
                if projected.view == 'canonical':
                    derived.append((aggregate_native(canonical_rows(rows, nodes)),
                                    pl.LazyFrame(schema=RESIDUAL_SCHEMA)))
                else:
                    derived.append(allocate_area_mix(native, factors, counties, projected))
            for aggregates, residuals in derived:
                estimates = estimate(aggregates)
                name = {'observed': 'targets_observed', 'canonical': 'targets_canonical',
                        'allocated_county': 'targets_allocated_area_mix',
                        'allocated_msa': 'targets_allocated_area_mix'}[aggregates.product.view]
                for table, frame in [(name, estimates['targets']),
                    ('target_support', estimates['support']),
                    ('replicate_estimates', estimates['replicates']),
                    ('eligibility_diagnostics', aggregates.diagnostics),
                    ('allocation_residuals', residuals)]:
                    outputs[table].append(frame.collect())
    result = {}
    for name, frames in outputs.items():
        schema = TARGET_SCHEMA if name in tables.TARGET_TABLES else AUXILIARY_SCHEMAS[name]
        keys = TARGET_KEY_COLUMNS if name in tables.TARGET_TABLES else AUXILIARY_KEYS[name]
        result[name] = (pl.concat(frames) if frames else pl.DataFrame(schema=schema)).sort(
            keys, nulls_last=False)
    return result


@pytest.fixture(scope='module')
def genuine_selection(tmp_path_factory):
    from acs_target_fixtures import authenticated_mapping, prepare_v12_delivery

    from embedding_data.acs_target_inputs import select_targets

    with pytest.MonkeyPatch.context() as patches:
        fixture = authenticated_mapping(tmp_path_factory.mktemp('assembly-selected'), patches,
                                        prepare_acs=prepare_v12_delivery)
        yield select_targets(fixture['data_dir'], 'mapping',
            expected_mapping_outputs_sha256=fixture['mapping_outputs_sha256'],
            request=fixture['request'])


def test_real_fifty_product_derive_write_and_source_independent_lifetimes(
    tmp_path, monkeypatch, genuine_selection
):
    from collections import Counter

    from embedding_data.acs_target_contract import PRODUCTS

    oracle_scratch, scratch, destination = [tmp_path / p for p in ('oracle', 'spill', 'bundle')]
    for path in (oracle_scratch, scratch, destination):
        path.mkdir()
    expected = legacy_tables(genuine_selection, oracle_scratch)
    from contextlib import contextmanager

    calls, native_roots, durable, target_writes = [], [], [], []
    original_rows = tables.family_rows
    original_native = tables._aggregate_native_spilled
    original_product = tables._spill_product_outputs
    original_source = tables.weighted_source
    source_closed = False

    def begin_product(*args, **kwargs):
        assert all(not root.exists() for root in native_roots), (
            'prior observed product aggregate files must be released')
        for record in durable:
            assert pl.scan_parquet(record.path).select(pl.len()).collect().item() == record.rows
        return original_rows(*args, **kwargs)

    def native(rows, workspace, **kwargs):
        result = original_native(rows, workspace, **kwargs)
        if result.product.view == 'observed':
            root = workspace / ('native-' + result.product.product_id)
            assert root.is_dir()
            native_roots.append(root)
        return result

    def product(*args, **kwargs):
        records = original_product(*args, **kwargs)
        durable.extend(records)
        return records

    @contextmanager
    def source(*args, **kwargs):
        nonlocal source_closed
        with original_source(*args, **kwargs) as weighted:
            yield weighted
        source_closed = True

    monkeypatch.setattr(tables, 'family_rows', begin_product)
    monkeypatch.setattr(tables, '_aggregate_native_spilled', native)
    monkeypatch.setattr(tables, '_spill_product_outputs', product)
    monkeypatch.setattr(tables, 'weighted_source', source)
    actual = tables.derive_tables(genuine_selection, scratch)
    assert list(actual) == list(tables.TABLES)
    assert all(isinstance(frame, pl.LazyFrame) for frame in actual.values())
    assert source_closed
    assert len(native_roots) == 22
    assert all(not root.exists() for root in native_roots)
    assert len(durable) == 50 * 5
    assert not list(scratch.glob('ipums-*'))
    for name, frame in actual.items():
        assert frame.collect().equals(expected[name]), name
    assert set(actual['target_support'].select('view').unique().collect()['view']) == {
        'observed', 'canonical', 'allocated_county', 'allocated_msa'}
    assert actual['eligibility_diagnostics'].select('product_id').unique().collect().height == 50
    original_compare, original_writer = tables.ipums_parity.compare_ordered, tables.write_targets

    def compare(left, right, **kwargs):
        assert isinstance(left, pl.LazyFrame) and isinstance(right, pl.LazyFrame)
        calls.append('parity')
        return original_compare(left, right, **kwargs)

    def writer(frame, path):
        target_writes.append(Path(path).stem)
        return original_writer(frame, path)

    monkeypatch.setattr(tables.ipums_parity, 'compare_ordered', compare)
    monkeypatch.setattr(tables, 'write_targets', writer)
    records = tables.write_tables(destination, actual)
    assert len(calls) == 8
    assert Counter(target_writes) == Counter(tables.TARGET_TABLES)
    assert set(records) == set(tables.TABLES)
    assert {p.name for p in destination.iterdir()} == {name + '.parquet' for name in tables.TABLES}
    for name in tables.TABLES:
        assert pl.read_parquet(destination / (name + '.parquet')).equals(expected[name])
    assert len(PRODUCTS) == 50


def test_serialized_equality_uses_scan_streams_and_drains_changed_tail(tmp_path, monkeypatch):
    from test_acs_target_contract import valid_tables

    frames = valid_tables()
    validations, comparisons = [], []
    monkeypatch.setattr(tables, 'validate_complete_tables', validations.append)
    original = tables.ipums_parity.compare_ordered

    def compare(left, right, **kwargs):
        assert isinstance(left, pl.LazyFrame) and isinstance(right, pl.LazyFrame)
        comparisons.append(original(left, right, chunk_size=1))
        return comparisons[-1]

    monkeypatch.setattr(tables.ipums_parity, 'compare_ordered', compare)
    tables.write_tables(tmp_path, frames)
    assert len(validations) == 2
    assert all(isinstance(frame, pl.LazyFrame) for frame in validations[-1].values())
    assert len(comparisons) == 8
    assert all(item['values_equal'] for item in comparisons)


def test_prefix_predicates_skip_unrelated_sorted_row_groups(tmp_path, monkeypatch, capfd):
    import re

    monkeypatch.setattr(tables, '_ASSEMBLY_ROW_GROUP_SIZE', 16)
    frame = pl.DataFrame([
        minimal_target(unit_a=f'a-{a:02d}', unit_b=f'b-{b:02d}')
        for a in range(8) for b in range(16)
    ], schema=TARGET_SCHEMA)
    record = fragment('targets_observed', frame, tmp_path, 'locality')
    with pl.Config(verbose=True):
        actual = assemble('targets_observed', [record], tmp_path).collect()
    logs = capfd.readouterr().err
    groups = [(int(read), int(total)) for read, total in re.findall(
        r'Slice pushdown: reading (\d+) / (\d+) row groups', logs)]
    assert len(groups) == 8, logs
    assert all(read == 1 and total == 8 for read, total in groups), logs
    assert actual.equals(frame.sort(TARGET_KEY_COLUMNS))
    assert sorted(p.name for p in (tmp_path / 'targets_observed').iterdir()) == [
        'prefixes.parquet', *[f'range-{i:08d}.parquet' for i in range(8)]]


def test_null_prefix_rows_are_not_lost_or_repaired(tmp_path):
    frame = pl.DataFrame([minimal_target(unit_a=None), minimal_target(unit_a='a')],
                         schema=TARGET_SCHEMA)
    record = fragment('targets_observed', frame, tmp_path, 'null')
    assert assemble('targets_observed', [record], tmp_path).collect().equals(
        frame.sort(TARGET_KEY_COLUMNS, nulls_last=False))


@pytest.mark.parametrize('kind', ['occupied', 'symlink', 'ancestor_symlink'])
def test_exclusive_fragment_paths_preserve_existing_content(tmp_path, kind):
    original = tmp_path / 'original'
    original.write_bytes(b'caller bytes')
    path = tmp_path / 'output.parquet'
    if kind == 'occupied':
        path.write_bytes(b'occupied bytes')
    elif kind == 'symlink':
        path.symlink_to(original)
    else:
        link = tmp_path / 'alias'
        link.symlink_to(tmp_path, target_is_directory=True)
        path = link / 'output.parquet'
    with pytest.raises((ValueError, FileExistsError)):
        tables._sink_table_fragment('targets_observed',
            pl.DataFrame([minimal_target()], schema=TARGET_SCHEMA).lazy(), path)
    assert original.read_bytes() == b'caller bytes'
    if kind == 'occupied':
        assert path.read_bytes() == b'occupied bytes'


@pytest.mark.parametrize('kind', ['occupied', 'symlink', 'late_failure'])
def test_assembly_cleanup_is_owned_and_keeps_input_fragments(tmp_path, monkeypatch, kind):
    frame = pl.DataFrame([minimal_target(unit_a=a) for a in ['a', 'b', 'c']],
                         schema=TARGET_SCHEMA)
    record = fragment('targets_observed', frame, tmp_path, 'input')
    old_bytes = record.path.read_bytes()
    sentinel = tmp_path / 'sentinel'
    sentinel.write_bytes(b'caller')
    directory = tmp_path / 'targets_observed'
    if kind == 'occupied':
        directory.mkdir()
        (directory / 'existing').write_bytes(b'existing')
    elif kind == 'symlink':
        directory.symlink_to(tmp_path, target_is_directory=True)
    else:
        original = tables._sink_table_fragment

        def fail(name, source, destination):
            if Path(destination).name == 'range-00000002.parquet':
                raise OSError('synthetic ENOSPC')
            return original(name, source, destination)

        monkeypatch.setattr(tables, '_sink_table_fragment', fail)
    with pytest.raises((ValueError, FileExistsError, OSError)):
        assemble('targets_observed', [record], tmp_path)
    assert record.path.read_bytes() == old_bytes
    assert sentinel.read_bytes() == b'caller'
    if kind == 'occupied':
        assert (directory / 'existing').read_bytes() == b'existing'
    elif kind == 'symlink':
        assert directory.is_symlink()
    else:
        assert not directory.exists()


def test_durable_product_outputs_are_independent_of_removed_native_work(tmp_path):
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_estimation import _aggregate_native_spilled, estimate

    helper = getattr(tables, '_spill_product_outputs', None)
    assert helper is not None, 'durable per-product completion is required'
    work, output = tmp_path / 'work', tmp_path / 'output'
    work.mkdir()
    output.mkdir()
    case = projection_case()
    native = _aggregate_native_spilled(case['rows'], work)
    expected = {name: frame.collect() for name, frame in estimate(native).items()}
    records = helper(native, pl.LazyFrame(schema=AUXILIARY_SCHEMAS['allocation_residuals']),
                     output)
    import shutil

    shutil.rmtree(work)
    result = {record.name: pl.read_parquet(record.path) for record in records}
    for table, label in [('targets_observed', 'targets'), ('target_support', 'support'),
                         ('replicate_estimates', 'replicates')]:
        assert result[table].equals(expected[label]), table
    assert result['allocation_residuals'].is_empty()
    assert not list(output.rglob('estimates-*'))


@pytest.mark.parametrize('defect', ['value', 'schema', 'rows', 'order'])
def test_serialized_parity_rejects_wrong_values_schema_counts_and_order(
    tmp_path, monkeypatch, defect
):
    from test_acs_target_contract import valid_tables

    frames = valid_tables()
    monkeypatch.setattr(tables, 'validate_complete_tables', lambda frames: None)
    original = pl.LazyFrame.sink_parquet

    def corrupt(frame, output, *args, **kwargs):
        if Path(getattr(output, 'name', '')).stem == 'replicate_estimates':
            if defect == 'value':
                frame = frame.with_columns((pl.col('estimate') + 1).alias('estimate'))
            elif defect == 'schema':
                frame = frame.with_columns(pl.lit('extra').alias('extra'))
            elif defect == 'rows':
                frame = frame.head(0)
            else:
                frame = frame.reverse()
        return original(frame, output, *args, **kwargs)

    monkeypatch.setattr(pl.LazyFrame, 'sink_parquet', corrupt)
    with pytest.raises(ValueError, match='replicate_estimates: serialized table differs'):
        tables.write_tables(tmp_path, frames)


def test_late_product_failure_removes_only_owned_output_and_keeps_native(tmp_path, monkeypatch):
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_estimation import _aggregate_native_spilled

    work, output = tmp_path / 'work', tmp_path / 'output'
    work.mkdir()
    output.mkdir()
    native = _aggregate_native_spilled(projection_case()['rows'], work)
    before = {path: path.read_bytes() for path in work.rglob('*.parquet')}
    sentinel = output / 'sentinel'
    sentinel.write_bytes(b'caller')
    original = tables._sink_table_fragment

    def fail(name, frame, destination):
        if name == 'eligibility_diagnostics':
            raise OSError('synthetic ENOSPC after estimates')
        return original(name, frame, destination)

    monkeypatch.setattr(tables, '_sink_table_fragment', fail)
    with pytest.raises(OSError, match='ENOSPC'):
        tables._spill_product_outputs(native,
            pl.LazyFrame(schema=AUXILIARY_SCHEMAS['allocation_residuals']), output)
    assert list(output.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b'caller'
    assert {path: path.read_bytes() for path in work.rglob('*.parquet')} == before


@pytest.mark.parametrize('kind', ['occupied', 'symlink'])
def test_derive_refuses_unowned_scratch_child_before_selected_reads(tmp_path, kind):
    child = tmp_path / 'target-assembly'
    if kind == 'occupied':
        child.mkdir()
        (child / 'sentinel').write_bytes(b'caller')
    else:
        child.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises((FileExistsError, ValueError)):
        tables.derive_tables(None, tmp_path)
    if kind == 'occupied':
        assert (child / 'sentinel').read_bytes() == b'caller'
    else:
        assert child.is_symlink()


RESIDUALS = 'allocation_residuals'


def residual_frame(units):
    '''One residual row per workplace unit; the order of units is the row order.'''
    rows = [dict(source='acs', family='area_mix', workplace_unit_type='puma',
                 workplace_unit=unit, code_unit_type='code', code_unit='b', sample_set='s',
                 vintage='v', universe='u', product_id='p', component_year=0, replicate=0,
                 residual_type='non_msa_no_cbsa', pool_divisor=2, weighted_mass=float(i),
                 n_input_support=1, fractional_support_mass=1., flags=['f'])
            for i, unit in enumerate(units)]
    return pl.DataFrame(rows, schema=AUXILIARY_SCHEMAS[RESIDUALS])


def ordered_sink(name, frame, destination):
    helper = getattr(tables, '_sink_ordered_table_fragment', None)
    assert helper is not None, 'ordered residual fragments must be written without a sort'
    return helper(name, frame, destination)


def test_ordered_sink_writes_sorted_helper_rows_without_sorting(tmp_path, monkeypatch):
    frame = residual_frame([None, *[f'w-{i:03d}' for i in range(40)]])
    pieces = [frame.slice(0, 7), frame.slice(7, 0), frame.slice(7, 34)]
    source = pl.concat([piece.lazy() for piece in pieces])
    expected = tables._sink_table_fragment(RESIDUALS, source, tmp_path / 'sorted.parquet')

    def refuse(*args, **kwargs):
        raise AssertionError('ordered residual sink must not sort')

    monkeypatch.setattr(pl.LazyFrame, 'sort', refuse)
    actual = ordered_sink(RESIDUALS, source, tmp_path / 'ordered.parquet')
    assert (actual.name, actual.schema, actual.rows) == (
        expected.name, expected.schema, expected.rows)
    assert pl.read_parquet(actual.path).equals(pl.read_parquet(expected.path))
    assert pl.read_parquet(actual.path).equals(frame)


def test_ordered_sink_refuses_descent_and_removes_its_file(tmp_path):
    destination = tmp_path / 'residuals.parquet'
    with pytest.raises(ValueError, match='^allocation_residuals: fragment is not ordered$'):
        ordered_sink(RESIDUALS, residual_frame(['a', 'c', 'b']).lazy(), destination)
    assert not destination.exists()
    assert list(tmp_path.iterdir()) == []


def spy_batches(monkeypatch, rows):
    monkeypatch.setattr(tables, '_VALIDATION_PASS_ROWS', rows)
    heights = []
    original = tables._validation_batches

    def spy(frame):
        for batch in original(frame):
            heights.append(batch.height)
            yield batch

    monkeypatch.setattr(tables, '_validation_batches', spy)
    return heights


def test_ordered_sink_refuses_descent_exactly_on_a_chunk_boundary(tmp_path, monkeypatch):
    heights = spy_batches(monkeypatch, 4)
    units = ['a', 'b', 'c', 'e', 'd', 'f', 'g', 'h']  # Each chunk alone is ordered.
    destination = tmp_path / 'residuals.parquet'
    with pytest.raises(ValueError, match='^allocation_residuals: fragment is not ordered$'):
        ordered_sink(RESIDUALS, residual_frame(units).lazy(), destination)
    assert heights == [4, 4]
    assert not destination.exists()


@pytest.mark.parametrize(('column', 'values'), [
    ('workplace_unit', ['a', 'b', None, 'c']),  # Null after a value descends.
    ('component_year', [-1, 5, 3, 7]),
    ('replicate', [0, 9, 8, 10]),
    ('residual_type', ['a', 'c', 'b', 'd']),  # Last key.
])
def test_ordered_sink_refuses_boundary_descent_in_each_key_kind(
    tmp_path, monkeypatch, column, values
):
    heights = spy_batches(monkeypatch, 2)
    frame = residual_frame(['a'] * 4).with_columns(
        pl.Series(column, values, dtype=AUXILIARY_SCHEMAS[RESIDUALS][column]))
    destination = tmp_path / 'residuals.parquet'
    with pytest.raises(ValueError, match='^allocation_residuals: fragment is not ordered$'):
        ordered_sink(RESIDUALS, frame.lazy(), destination)
    assert heights == [2, 2]
    assert not destination.exists()


def test_ordered_sink_accepts_equal_keys_across_a_chunk_boundary(tmp_path, monkeypatch):
    heights = spy_batches(monkeypatch, 2)
    frame = residual_frame([None, 'b', 'b', 'b', 'c'])
    record = ordered_sink(RESIDUALS, frame.lazy(), tmp_path / 'residuals.parquet')
    assert heights == [2, 2, 1]
    assert record.rows == 5
    assert pl.read_parquet(record.path).equals(frame)


@pytest.mark.parametrize('kind', ['occupied', 'symlink', 'ancestor_symlink'])
def test_ordered_sink_refuses_unowned_destinations_and_keeps_bytes(tmp_path, kind):
    original = tmp_path / 'original'
    original.write_bytes(b'caller bytes')
    path = tmp_path / 'output.parquet'
    if kind == 'occupied':
        path.write_bytes(b'occupied bytes')
    elif kind == 'symlink':
        path.symlink_to(original)
    else:
        link = tmp_path / 'alias'
        link.symlink_to(tmp_path, target_is_directory=True)
        path = link / 'output.parquet'
    # A descending frame would trigger cleanup if the refusal came after the write.
    with pytest.raises((ValueError, FileExistsError)):
        ordered_sink(RESIDUALS, residual_frame(['b', 'a']).lazy(), path)
    assert original.read_bytes() == b'caller bytes'
    if kind == 'occupied':
        assert path.read_bytes() == b'occupied bytes'
    elif kind == 'symlink':
        assert path.is_symlink()
    else:
        assert not (tmp_path / 'output.parquet').exists()


def test_ordered_sink_matches_sorted_sink_on_multi_fragment_producer_output(
    tmp_path, monkeypatch
):
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_projection import _allocate_area_mix_spilled

    spy_batches(monkeypatch, 7)
    case = projection_case()
    _, residuals = _allocate_area_mix_spilled(case['native'], case['factors'], case['counties'],
                                              case['msa_product'], tmp_path, batch_size=1)
    directory = tmp_path / ('projection-' + case['msa_product'].product_id)
    assert len(list(directory.glob('residual-long-*.parquet'))) > 1
    expected = tables._sink_table_fragment(RESIDUALS, residuals, tmp_path / 'sorted.parquet')
    actual = ordered_sink(RESIDUALS, residuals, tmp_path / 'ordered.parquet')
    assert (actual.schema, actual.rows) == (expected.schema, expected.rows)
    assert actual.rows > 7
    assert pl.read_parquet(actual.path).equals(pl.read_parquet(expected.path))


def test_ordered_sink_refuses_schema_mismatch_before_writing(tmp_path):
    destination = tmp_path / 'residuals.parquet'
    frame = residual_frame(['a']).lazy().with_columns(pl.col('replicate').cast(pl.Int64))
    with pytest.raises(ValueError, match='^allocation_residuals: fragment schema differs$'):
        ordered_sink(RESIDUALS, frame, destination)
    assert not destination.exists()


def test_product_outputs_route_only_residuals_to_the_ordered_sink(tmp_path, monkeypatch):
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_estimation import _aggregate_native_spilled

    work, output = tmp_path / 'work', tmp_path / 'output'
    work.mkdir()
    output.mkdir()
    native = _aggregate_native_spilled(projection_case()['rows'], work)
    residuals = residual_frame(['a', 'b', 'c'])
    sorted_names, ordered_names = [], []
    original_sorted = tables._sink_table_fragment
    original_ordered = getattr(tables, '_sink_ordered_table_fragment', None)
    assert original_ordered is not None, (
        'ordered residual fragments must be written without a sort')

    def sorted_sink(name, frame, destination):
        sorted_names.append(name)
        if name == RESIDUALS:
            raise AssertionError('residuals must not take the sorting sink')
        return original_sorted(name, frame, destination)

    def ordered(name, frame, destination):
        ordered_names.append(name)
        return original_ordered(name, frame, destination)

    monkeypatch.setattr(tables, '_sink_table_fragment', sorted_sink)
    monkeypatch.setattr(tables, '_sink_ordered_table_fragment', ordered)
    records = tables._spill_product_outputs(native, residuals.lazy(), output)
    assert ordered_names == [RESIDUALS]
    assert sorted_names == ['eligibility_diagnostics']
    result = {record.name: record for record in records}
    assert pl.read_parquet(result[RESIDUALS].path).equals(residuals)
    assert result[RESIDUALS].rows == 3


def test_product_outputs_refuse_unordered_residuals_and_remove_owned_output(tmp_path):
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_estimation import _aggregate_native_spilled

    assert getattr(tables, '_sink_ordered_table_fragment', None) is not None, (
        'ordered residual fragments must be written without a sort')
    work, output = tmp_path / 'work', tmp_path / 'output'
    work.mkdir()
    output.mkdir()
    native = _aggregate_native_spilled(projection_case()['rows'], work)
    sentinel = output / 'sentinel'
    sentinel.write_bytes(b'caller')
    with pytest.raises(ValueError, match='^allocation_residuals: fragment is not ordered$'):
        tables._spill_product_outputs(native, residual_frame(['b', 'a']).lazy(), output)
    assert list(output.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b'caller'


# A1: assembly slices each prefix by its proven row range in only the fragments that hold it.

ASSEMBLED = tuple(name for name in tables.TABLES if name != 'target_units')
MERGED = (*tables.TARGET_TABLES, 'target_support', 'replicate_estimates')


def filler(dtype, i):
    '''A deterministic value of one published column type.'''
    if dtype == pl.String:
        return f's{i:03d}'
    if dtype == pl.Boolean:
        return i % 2 == 0
    if dtype == pl.Float64:
        return i + 0.25
    if dtype.is_integer():
        return i % 200
    if isinstance(dtype, pl.List):
        return [filler(dtype.inner, i)]
    raise AssertionError(dtype)


def prefix_values(name, j, null=None):
    schema, _ = tables._table_layout(name)
    prefix = tables._ASSEMBLY_PREFIXES[name]
    return tuple(None if c == null else filler(schema[k], j) for c, k in enumerate(prefix))


def synthetic(name, prefixes, per_prefix, *, variant=0, key_offset=0):
    '''Sorted rows: per prefix, distinct first non-prefix keys; values differ by variant.'''
    schema, keys = tables._table_layout(name)
    prefix = tables._ASSEMBLY_PREFIXES[name]
    rest = [key for key in keys if key not in prefix]
    rows = []
    for values in prefixes:
        for i in range(per_prefix):
            row = {column: filler(dtype, 0 if column in keys else i + variant)
                   for column, dtype in schema.items()}
            row.update(zip(prefix, values, strict=True))
            row[rest[0]] = filler(schema[rest[0]], i + key_offset)
            rows.append(row)
    return pl.DataFrame(rows, schema=schema).sort(keys, nulls_last=False)


def merged(name, frame, root, label, monkeypatch, rows=4):
    '''A durable fragment from the production merged writer (no statistics), in small groups.'''
    schema, keys = tables._table_layout(name)
    monkeypatch.setattr(tables, 'GROUP_ROWS', rows)
    monkeypatch.setattr(tables, 'BATCH_ROWS', rows)
    work = root / (label + '-input')
    work.mkdir()
    manifest = work / 'fragments.jsonl'
    with manifest.open('x') as out:
        path = work / 'input.parquet'
        frame.write_parquet(path)
        tables.append_fragment(out, path, schema, keys, frame.height,
            frame.select(keys).row(0) if frame.height else None,
            frame.select(keys).row(-1) if frame.height else None)
    result = tables.merge_fragments(manifest, root / (label + '.parquet'), schema, keys)
    return tables._TableFragment(name, result.path, result.schema, result.row_count)


def reference_assembly(name, fragments, workspace):
    '''Verbatim pre-A1 _assemble_table_spilled: every prefix filters every fragment.'''
    schema, keys = tables._table_layout(name)
    directory = workspace / name
    directory.mkdir()
    frames = [pl.scan_parquet(record.path, use_statistics=True) for record in fragments]
    source = pl.concat(frames) if frames else pl.LazyFrame(schema=schema)
    prefix = tables._ASSEMBLY_PREFIXES[name]
    registry = directory / 'prefixes.parquet'
    with registry.open('xb') as output:
        source.select(prefix).unique().sort(prefix, nulls_last=False).sink_parquet(
            output, maintain_order=True, engine='streaming')
    paths = []
    for batch in pl.scan_parquet(registry).collect_batches(
        chunk_size=1024, maintain_order=True, lazy=True, engine='streaming'
    ):
        for values in batch.iter_rows():
            predicate = pl.all_horizontal([
                pl.col(key).eq_missing(pl.lit(value, dtype=schema[key]))
                for key, value in zip(prefix, values, strict=True)])
            path = directory / f'range-{len(paths):08d}.parquet'
            tables._sink_table_fragment(name, source.filter(predicate), path)
            paths.append(path)
    if not paths:
        path = directory / 'empty.parquet'
        tables._sink_table_fragment(name, pl.LazyFrame(schema=schema), path)
        paths.append(path)
    return pl.concat([pl.scan_parquet(path) for path in paths])


def directory_bytes(directory):
    return {path.name: path.read_bytes() for path in sorted(directory.iterdir())}


def test_merged_fragments_read_only_the_row_groups_each_prefix_spans(
    tmp_path, monkeypatch, capfd
):
    import re

    import pyarrow.parquet as pq

    name = 'targets_observed'
    # Three rows per prefix in four-row groups: runs start mid-group and span one or two groups.
    first = merged(name, synthetic(name, [prefix_values(name, j) for j in range(6)], 3),
                   tmp_path, 'first', monkeypatch)
    second = merged(name, synthetic(name, [prefix_values(name, j) for j in range(3, 9)], 3,
                                    variant=1, key_offset=3), tmp_path, 'second', monkeypatch)
    totals = {pq.ParquetFile(record.path).metadata.num_row_groups for record in (first, second)}
    assert totals == {5}
    capfd.readouterr()
    with pl.Config(verbose=True):
        actual = assemble(name, [first, second], tmp_path).collect()
    logs = capfd.readouterr().err
    sliced = [(int(read), int(total)) for read, total in re.findall(
        r'Slice pushdown: reading (\d+) / (\d+) row groups', logs)]
    filtered = [(int(read), int(total)) for read, total in re.findall(
        r'Predicate pushdown: reading (\d+) / (\d+) row groups', logs)]
    spans = []
    for record in (first, second):
        metadata = pq.ParquetFile(record.path).metadata
        starts = [0]
        for i in range(metadata.num_row_groups):
            starts.append(starts[-1] + metadata.row_group(i).num_rows)
        for _, offset, length in tables._fragment_runs(
            record, tables._ASSEMBLY_PREFIXES[name], name
        ):
            spans.append(sum(start < offset + length and offset < end
                             for start, end in zip(starts, starts[1:])))
    # Prefixes 3-5 are in both fragments: 6 + 6 sliced scans, never a whole-fragment filter.
    # Each scan reads exactly the groups its run spans (line order within a sink is not fixed).
    assert sorted(spans) == [1] * 6 + [2] * 6
    assert sorted(read for read, _ in sliced) == sorted(spans), logs
    assert all(total == 5 for _, total in sliced), logs
    assert all(total <= 2 for _, total in filtered), logs
    expected = pl.concat([pl.read_parquet(first.path), pl.read_parquet(second.path)])
    assert actual.equals(expected.sort(TARGET_KEY_COLUMNS, nulls_last=False))


def equivalence_cases(name, root, monkeypatch, writer, *, duplicates=False):
    '''Fragments sharing prefixes, nulls, an empty and a one-fragment prefix.'''
    nulls = [prefix_values(name, 50, null=c) for c in range(len(tables._ASSEMBLY_PREFIXES[name]))]
    shared = [prefix_values(name, j) for j in range(4)] + nulls + [(None,) * len(nulls)]
    # Prefix 90 is only in the first fragment; prefix 60 is only in the second and sorts between.
    frames = [synthetic(name, shared + [prefix_values(name, 90)], 3),
              synthetic(name, shared + [prefix_values(name, 60)], 3, variant=7,
                        key_offset=0 if duplicates else 3),
              synthetic(name, [], 0)]
    if writer == 'merged':
        return [merged(name, frame, root, f'case-{i}', monkeypatch)
                for i, frame in enumerate(frames)]
    return [fragment(name, frame, root, f'case-{i}') for i, frame in enumerate(frames)]


@pytest.mark.parametrize('order', ['forward', 'reverse'])
@pytest.mark.parametrize(('name', 'writer'), [
    *[(name, 'sorted') for name in ASSEMBLED], *[(name, 'merged') for name in MERGED]])
def test_sliced_assembly_equals_the_pre_a1_method_byte_for_byte(
    tmp_path, monkeypatch, name, writer, order
):
    heights = spy_batches(monkeypatch, 2)  # Runs of three rows cross every batch boundary.
    records = equivalence_cases(name, tmp_path, monkeypatch, writer)
    if order == 'reverse':
        records = records[::-1]
    reference, actual = tmp_path / 'reference', tmp_path / 'actual'
    reference.mkdir()
    actual.mkdir()
    expected = reference_assembly(name, records, reference).collect()
    assert assemble(name, records, actual).collect().equals(expected)
    assert expected.height == sum(record.rows for record in records)
    assert directory_bytes(actual / name) == directory_bytes(reference / name)
    assert heights and max(heights) == 2


@pytest.mark.parametrize('order', ['forward', 'reverse'])
@pytest.mark.parametrize(('name', 'writer'), [
    *[(name, 'sorted') for name in ASSEMBLED], *[(name, 'merged') for name in MERGED]])
def test_sliced_assembly_keeps_duplicate_key_rows_in_key_order(
    tmp_path, monkeypatch, name, writer, order
):
    # The range sort is not stable, so tied rows have no fixed order in either method (validation
    # refuses duplicate keys); both must keep every row and the same key order.
    _, keys = tables._table_layout(name)
    records = equivalence_cases(name, tmp_path, monkeypatch, writer, duplicates=True)
    if order == 'reverse':
        records = records[::-1]
    reference, actual = tmp_path / 'reference', tmp_path / 'actual'
    reference.mkdir()
    actual.mkdir()
    expected = reference_assembly(name, records, reference).collect()
    result = assemble(name, records, actual).collect()
    assert result.select(keys).equals(expected.select(keys))
    everything = list(result.columns)
    assert result.sort(everything, nulls_last=False).equals(
        expected.sort(everything, nulls_last=False))
    assert result.select(keys).is_duplicated().any()
    assert sorted(path.name for path in (actual / name).iterdir()) == sorted(
        path.name for path in (reference / name).iterdir())


@pytest.mark.parametrize('name', ASSEMBLED)
def test_sliced_assembly_of_empty_inputs_equals_the_pre_a1_method(tmp_path, name):
    empty = fragment(name, synthetic(name, [], 0), tmp_path, 'empty')
    for records in ([], [empty]):
        reference = tmp_path / f'reference-{len(records)}'
        actual = tmp_path / f'actual-{len(records)}'
        reference.mkdir()
        actual.mkdir()
        expected = reference_assembly(name, records, reference).collect()
        assert assemble(name, records, actual).collect().equals(expected)
        assert directory_bytes(actual / name) == directory_bytes(reference / name)


def unsorted_fragment(name, frame, root, label):
    '''A descriptor for rows written in exactly the given order (no sort).'''
    path = root / (label + '.parquet')
    frame.write_parquet(path)
    schema, _ = tables._table_layout(name)
    return tables._TableFragment(name, path, tuple(schema.items()), frame.height)


@pytest.mark.parametrize('order', [[0, 1, 0], [1, 0]])
def test_assembly_refuses_split_or_descending_prefix_runs(tmp_path, order):
    name = 'targets_observed'
    frame = pl.concat([synthetic(name, [prefix_values(name, j)], 2) for j in order])
    record = unsorted_fragment(name, frame, tmp_path, 'unordered')
    message = '^targets_observed: fragment prefixes are not contiguous and ordered$'
    with pytest.raises(ValueError, match=message):
        assemble(name, [record], tmp_path)
    assert not (tmp_path / name).exists()


def corrupt_runs(monkeypatch, change):
    original = tables._prefix_runs

    def corrupted(path, prefix):
        return change(list(original(path, prefix)))

    monkeypatch.setattr(tables, '_prefix_runs', corrupted)


@pytest.mark.parametrize(('change', 'message'), [
    (lambda runs: [*runs[:-1], (runs[-1][0], runs[-1][1], runs[-1][2] - 1)],
     'fragment prefix runs do not partition its rows'),
    (lambda runs: [*runs[:-1], (runs[-1][0], runs[-1][1] + 1, runs[-1][2])],
     'fragment prefix runs do not partition its rows'),
    (lambda runs: [(('zzz',) + runs[-1][0][1:], *runs[-1][1:]) if run is runs[-1] else run
                   for run in runs],
     'prefix registry differs from fragment runs'),
    # Splitting the last run into an extra unregistered prefix keeps the partition.
    (lambda runs: [*runs[:-1], (runs[-1][0], runs[-1][1], runs[-1][2] - 1),
                   (('zzz',) + runs[-1][0][1:], runs[-1][1] + runs[-1][2] - 1, 1)],
     'prefix registry differs from fragment runs'),
    # A shifted boundary keeps the partition; only the predicate keeps foreign rows out.
    (lambda runs: [(runs[0][0], 0, runs[0][2] + 1), (runs[1][0], runs[1][1] + 1, runs[1][2] - 1),
                   *runs[2:]],
     'prefix range rows differ from its runs'),
])
def test_assembly_refuses_runs_that_do_not_partition_or_match_the_registry(
    tmp_path, monkeypatch, change, message
):
    name = 'targets_observed'
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(3)], 2),
                      tmp_path, 'input')
    corrupt_runs(monkeypatch, change)
    with pytest.raises(ValueError, match=f'^targets_observed: {message}$'):
        assemble(name, [record], tmp_path)
    assert not (tmp_path / name).exists()


def test_assembly_refuses_a_range_whose_rows_differ_from_its_runs(tmp_path, monkeypatch):
    from dataclasses import replace

    name = 'targets_observed'
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(3)], 2),
                      tmp_path, 'input')
    original = tables._sink_table_fragment

    def short(name, frame, destination):
        written = original(name, frame, destination)
        return replace(written, rows=written.rows - 1) if 'range-' in destination.name else written

    monkeypatch.setattr(tables, '_sink_table_fragment', short)
    with pytest.raises(ValueError,
                       match='^targets_observed: prefix range rows differ from its runs$'):
        assemble(name, [record], tmp_path)
    assert not (tmp_path / name).exists()


def test_prefix_run_pass_reads_bounded_batches_of_prefix_columns_only(tmp_path, monkeypatch):
    monkeypatch.setattr(tables, '_VALIDATION_PASS_ROWS', 3)
    seen = []
    original = tables._validation_batches

    def spy(frame):
        for batch in original(frame):
            seen.append((batch.columns, batch.height))
            yield batch

    monkeypatch.setattr(tables, '_validation_batches', spy)
    name = 'target_support'
    records = [fragment(name, synthetic(name, [prefix_values(name, j) for j in range(4)], 2,
                                        variant=v), tmp_path, f'input-{v}') for v in range(2)]
    assemble(name, records, tmp_path)
    prefix = tables._ASSEMBLY_PREFIXES[name]
    _, keys = tables._table_layout(name)
    runs = [height for columns, height in seen if columns == prefix]
    # The only other bounded pass is the consolidation order proof over the full keys.
    assert all(columns == list(keys) and height <= 3
               for columns, height in seen if columns != prefix)
    assert runs and all(height <= 3 for height in runs)
    assert sum(runs) == sum(record.rows for record in records)


# C1: each assembled table is consolidated, in bounded chunks, into one ordered file.


def scan_sources(frame):
    '''The parquet files that one lazy plan scans, in plan order.'''
    import re

    return re.findall(r'Parquet SCAN \[([^\]]+)\]', frame.explain())


def range_concatenation(directory):
    '''The pre-C1 return value: the explicit concatenation of the range files.'''
    paths = sorted(directory.glob('range-*.parquet')) or [directory / 'empty.parquet']
    return pl.concat([pl.scan_parquet(path) for path in paths])


@pytest.mark.parametrize('duplicates', [False, True])
@pytest.mark.parametrize('order', ['forward', 'reverse'])
@pytest.mark.parametrize(('name', 'writer'), [
    *[(name, 'sorted') for name in ASSEMBLED], *[(name, 'merged') for name in MERGED]])
def test_consolidated_table_equals_the_range_concatenation_row_for_row(
    tmp_path, monkeypatch, name, writer, order, duplicates
):
    records = equivalence_cases(name, tmp_path, monkeypatch, writer, duplicates=duplicates)
    if order == 'reverse':
        records = records[::-1]
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    actual = assemble(name, records, workspace).collect()
    # Duplicate key rows keep their range-file order, because consolidation never sorts.
    assert actual.equals(range_concatenation(workspace / name).collect())
    assert actual.height == sum(record.rows for record in records)
    for records in ([], [fragment(name, synthetic(name, [], 0), tmp_path, 'empty')]):
        empty = tmp_path / f'empty-{len(records)}'
        empty.mkdir()
        result = assemble(name, records, empty)
        assert result.collect().equals(range_concatenation(empty / name).collect())
        assert scan_sources(result) == [str(empty / ('consolidated-' + name) / 'table.parquet')]


@pytest.mark.parametrize('name', ASSEMBLED)
def test_assembled_table_scans_one_file_in_the_consolidated_directory(tmp_path, name):
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(5)], 2),
                      tmp_path, 'input')
    result = assemble(name, [record], tmp_path)
    final = tmp_path / ('consolidated-' + name) / 'table.parquet'
    assert scan_sources(result) == [str(final)]
    assert [path.name for path in final.parent.iterdir()] == ['table.parquet']
    assert len(list((tmp_path / name).glob('range-*.parquet'))) == 5


@pytest.mark.parametrize('name', ASSEMBLED)
def test_consolidated_file_keeps_small_row_groups_and_prefix_statistics(
    tmp_path, monkeypatch, name
):
    import pyarrow.parquet as pq

    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(6)], 5),
                      tmp_path, 'input')
    monkeypatch.setattr(tables, '_ASSEMBLY_ROW_GROUP_SIZE', 4)
    assemble(name, [record], tmp_path)
    metadata = pq.ParquetFile(tmp_path / ('consolidated-' + name) / 'table.parquet').metadata
    assert metadata.num_rows == 30
    assert metadata.num_row_groups >= 30 // 4
    columns = [metadata.schema.column(i).name for i in range(metadata.num_columns)]
    for group in range(metadata.num_row_groups):
        row_group = metadata.row_group(group)
        assert row_group.num_rows <= 4
        for key in tables._ASSEMBLY_PREFIXES[name]:
            statistics = row_group.column(columns.index(key)).statistics
            assert statistics is not None and statistics.has_min_max, (group, key)


def test_consolidation_fan_in_bounds_every_sink_and_removes_intermediates(
    tmp_path, monkeypatch
):
    name = 'targets_observed'
    monkeypatch.setattr(tables, '_CONSOLIDATION_FAN_IN', 2)
    original = tables._sink_ordered_table_fragment
    sinks = []

    def spy(table, frame, destination):
        sinks.append((len(scan_sources(frame)), Path(destination)))
        return original(table, frame, destination)

    monkeypatch.setattr(tables, '_sink_ordered_table_fragment', spy)
    records = equivalence_cases(name, tmp_path, monkeypatch, 'sorted')
    reference, workspace = tmp_path / 'reference', tmp_path / 'workspace'
    reference.mkdir()
    workspace.mkdir()
    expected = reference_assembly(name, records, reference).collect()
    ranges = len(list((reference / name).glob('range-*.parquet')))
    sinks.clear()
    result = assemble(name, records, workspace)
    assert result.collect().equals(expected)
    consolidated = workspace / ('consolidated-' + name)
    # Each level writes ceil(n / 2) files from n inputs until one final file is left.
    widths, count = [], ranges
    while count > 1:
        widths.append(count)
        count = (count + 1) // 2
    assert len(widths) >= 3
    assert len(sinks) == sum((n + 1) // 2 for n in widths)
    assert all(1 <= inputs <= 2 for inputs, _ in sinks)
    assert all(path.parent == consolidated for _, path in sinks)
    assert sinks[-1][1] == consolidated / 'table.parquet'
    assert [path.name for path in consolidated.iterdir()] == ['table.parquet']
    assert directory_bytes(workspace / name) == directory_bytes(reference / name)


def drop_a_row(table, frame, destination, original):
    return original(table, frame.slice(1), destination)


@pytest.mark.parametrize('defect', ['rows', 'order', 'late', 'fan_in'])
def test_consolidation_refuses_defects_and_leaves_neither_directory(
    tmp_path, monkeypatch, defect
):
    name = 'targets_observed'
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(5)], 2),
                      tmp_path, 'input')
    old_bytes = record.path.read_bytes()
    monkeypatch.setattr(tables, '_CONSOLIDATION_FAN_IN', 2)
    original = tables._sink_ordered_table_fragment
    if defect == 'rows':
        message, error = '^targets_observed: consolidated rows differ$', ValueError
        monkeypatch.setattr(tables, '_sink_ordered_table_fragment',
            lambda table, frame, destination: drop_a_row(table, frame, destination, original))
    elif defect == 'order':
        message, error = '^targets_observed: fragment is not ordered$', ValueError
        consolidate = getattr(tables, '_consolidate', None)
        assert consolidate is not None, 'bounded consolidation is required'
        monkeypatch.setattr(tables, '_consolidate',
            lambda table, paths, *args: consolidate(table, paths[::-1], *args))
    elif defect == 'late':
        message, error = 'synthetic ENOSPC', OSError

        def late(table, frame, destination):
            if Path(destination).name == 'table.parquet':
                raise OSError('synthetic ENOSPC')
            return original(table, frame, destination)

        monkeypatch.setattr(tables, '_sink_ordered_table_fragment', late)
    else:
        message, error = '^targets_observed: consolidation fan-in must be at least 2$', ValueError
        monkeypatch.setattr(tables, '_CONSOLIDATION_FAN_IN', 1)
    with pytest.raises(error, match=message):
        assemble(name, [record], tmp_path)
    assert not (tmp_path / name).exists()
    assert not (tmp_path / ('consolidated-' + name)).exists()
    assert record.path.read_bytes() == old_bytes


@pytest.mark.parametrize('kind', ['occupied', 'symlink'])
def test_consolidation_refuses_an_unowned_directory_and_keeps_it(tmp_path, kind):
    name = 'targets_observed'
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(3)], 2),
                      tmp_path, 'input')
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    directory = tmp_path / ('consolidated-' + name)
    if kind == 'occupied':
        directory.mkdir()
        (directory / 'existing').write_bytes(b'existing')
    else:
        directory.symlink_to(elsewhere, target_is_directory=True)
    error = FileExistsError if kind == 'occupied' else ValueError
    with pytest.raises(error):
        assemble(name, [record], tmp_path)
    assert not (tmp_path / name).exists()
    if kind == 'occupied':
        assert [path.name for path in directory.iterdir()] == ['existing']
        assert (directory / 'existing').read_bytes() == b'existing'
    else:
        assert directory.is_symlink() and list(elsewhere.iterdir()) == []


def test_complete_write_validates_assembled_tables_from_single_files(
    tmp_path, monkeypatch, genuine_selection
):
    from embedding_data import acs_target_contract as contract

    scratch, destination = tmp_path / 'spill', tmp_path / 'bundle'
    scratch.mkdir()
    destination.mkdir()
    actual = tables.derive_tables(genuine_selection, scratch)
    ranges = {path.name: len(list(path.glob('range-*.parquet'))) for path in scratch.rglob('*')
              if path.is_dir() and path.name in ASSEMBLED}
    assert set(ranges) == set(ASSEMBLED)
    assert max(ranges.values()) > 4, ranges  # The pre-C1 concatenations are wider than 4.
    sources = []

    def spy(original):
        def partitions(frames, *args, **kwargs):
            sources.extend(scan_sources(contract._lazy(frame)) for frame in frames)
            return original(frames, *args, **kwargs)
        return partitions

    monkeypatch.setattr(contract, '_validation_partitions',
                        spy(contract._validation_partitions))
    monkeypatch.setattr(tables, '_validation_partitions', spy(tables._validation_partitions))
    tables.write_tables(destination, actual)
    # One file per table: the allocated targets join the unit registry, so four at most.
    assert sources and all(len(set(scans)) == len(scans) <= 4 for scans in sources), sources
    assert not [scan for scans in sources for scan in scans if 'range-' in Path(scan).name]
    assert max(len(scans) for scans in sources) == 4


def test_consolidation_refuses_a_short_chunk_before_the_next_sink(tmp_path, monkeypatch):
    name = 'targets_observed'
    record = fragment(name, synthetic(name, [prefix_values(name, j) for j in range(5)], 2),
                      tmp_path, 'input')
    monkeypatch.setattr(tables, '_CONSOLIDATION_FAN_IN', 2)
    original, sinks = tables._sink_ordered_table_fragment, []

    def first_short(table, frame, destination):
        sinks.append(Path(destination).name)
        return original(table, frame.slice(1) if len(sinks) == 1 else frame, destination)

    monkeypatch.setattr(tables, '_sink_ordered_table_fragment', first_short)
    with pytest.raises(ValueError, match='^targets_observed: consolidated rows differ$'):
        assemble(name, [record], tmp_path)
    # A level-total check would write the whole level (three chunks) before refusing.
    assert sinks == ['level-00-00000000.parquet']
    assert not (tmp_path / name).exists()
    assert not (tmp_path / ('consolidated-' + name)).exists()
