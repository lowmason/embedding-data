'''Exercise immutable BEA bundles with synthetic, manifested workbooks.'''

import json
import shutil
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import polars as pl
import pytest
from bea_fixtures import use_sheet, write_workbook, write_zip
from tri_fixtures import module_file, seed_codes_bundle, subprocess_modules

import embedding_data.bea_io_bundle as bundle
from embedding_data import bea_io_layout, bea_io_raw, manifest, target_io

SNAPSHOT = date(2026, 1, 2)
TABLES = ('bea_io_use_targets', 'bea_io_codes', 'bea_io_totals')
FILES = {*(table + '.parquet' for table in TABLES), 'inputs.json', 'report.json'}


@dataclass(frozen=True)
class Source:
    data: Path
    run: str
    pin: str

    def build(self, run_id='first', *, snapshot=SNAPSHOT, layout=None, codes_pin=None):
        return bundle.build(
            self.data, run_id, snapshot=snapshot, layout=layout, codes_run=self.run,
            codes_outputs_sha256=self.pin if codes_pin is None else codes_pin,
        )


def _import_books(data, originals, *, snapshot=SNAPSHOT, value=10, header_ok=True,
                  gap=False):
    originals.mkdir()
    layout = bea_io_layout.load_layout()
    use = layout.use
    padding = (use.trailing_totals[0].position - use.first_column
               - (len(use.column_roles) - len(use.trailing_totals)) - 1)
    industries = {'1111A0': 'Mapped industry'}
    industries.update({f'8{i:05d}': f'Synthetic industry {i}' for i in range(padding)})
    commodities = {'1111A0': 'Mapped commodity', '1111B0': 'Unmapped commodity'}
    extra = {
        ('1111A0', use.intermediate_total_column): value + 3,
    } if gap else {}
    rows = use_sheet(commodities, industries, {
        ('1111A0', '1111A0'): value, ('1111B0', '1111A0'): 0,
    }, extra, use)
    if not header_ok:
        rows[0] = ['wrong table title']
    workbook = originals / 'use.xlsx'
    write_workbook(workbook, {use.sheet: rows})
    if use.member is not None:
        archive = originals / 'use.zip'
        write_zip(archive, {use.member: workbook.read_bytes()})
        workbook = archive

    concordance = layout.concordance
    code_row = [None] * (concordance.naics_column + 1)
    code_row[concordance.code_column] = '1111A0'
    code_row[concordance.code_column + 1] = 'Mapped commodity'
    code_row[concordance.naics_column] = '111110'
    codes = originals / 'codes.xlsx'
    write_workbook(codes, {concordance.sheet: [
        *map(list, concordance.header_rows), code_row, *map(list, concordance.footer),
    ]})

    bea_io_raw.import_file(data, 'use-detail', workbook, snapshot=snapshot)
    bea_io_raw.import_file(data, 'concordance', codes, snapshot=snapshot)


@pytest.fixture(scope='module')
def source(tmp_path_factory):
    root = tmp_path_factory.mktemp('bea-bundle')
    data = root / 'data'
    run, pin = seed_codes_bundle(data, root / 'stage4')
    _import_books(data, root / 'bea')
    return Source(data, run, pin)


@pytest.fixture(scope='module')
def built(source):
    return source.build()


def _repin(directory):
    target_io.write_json(directory / 'outputs.json', target_io.inventory(directory, sorted(FILES)))
    return manifest.sha256_file(directory / 'outputs.json')


def test_build_publishes_the_exact_file_set_and_detached_pin(built, source):
    directory = Path(built['directory'])
    assert directory == source.data / 'derived' / 'bea' / 'input-output' / 'first'
    assert built['run_id'] == 'first'
    assert {path.name for path in directory.iterdir()} == {*FILES, 'outputs.json'}
    inventory = json.loads((directory / 'outputs.json').read_text())
    assert set(inventory) == FILES
    assert inventory == target_io.inventory(directory, sorted(FILES))
    assert built['outputs_sha256'] == manifest.sha256_file(directory / 'outputs.json')


def test_verify_passes_then_refuses_a_changed_byte_report_or_pin(built, source, tmp_path):
    directory = Path(built['directory'])
    pin = built['outputs_sha256']
    result = bundle.verify_bundle(directory, source.data, expected_outputs_sha256=pin)
    assert result == {'run_id': 'first', 'outputs_sha256': pin, 'snapshot': SNAPSHOT.isoformat(),
                      'rows': {table: pl.read_parquet(directory / (table + '.parquet')).height
                               for table in TABLES}}

    copy = tmp_path / directory.name
    shutil.copytree(directory, copy)
    with pytest.raises(ValueError, match='detached'):
        bundle.verify_bundle(copy, source.data, expected_outputs_sha256='0' * 64)

    report_file = copy / 'report.json'
    report = json.loads(report_file.read_text())
    report['headline'] = 'changed'
    target_io.write_json(report_file, report)
    with pytest.raises(ValueError, match='inventory'):
        bundle.verify_bundle(copy, source.data, expected_outputs_sha256=pin)
    with pytest.raises(ValueError, match='report differs'):
        bundle.verify_bundle(copy, source.data, expected_outputs_sha256=_repin(copy))

    shutil.copyfile(directory / 'report.json', report_file)
    table = copy / 'bea_io_use_targets.parquet'
    table.write_bytes(table.read_bytes() + b'changed')
    with pytest.raises(ValueError, match='inventory'):
        bundle.verify_bundle(copy, source.data, expected_outputs_sha256=pin)


@pytest.mark.parametrize('table', TABLES)
def test_verify_accepts_same_rows_in_a_different_parquet_encoding(table, built, source, tmp_path):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    parquet = directory / (table + '.parquet')
    report_file = directory / 'report.json'
    report = json.loads(report_file.read_text())
    record = report['tables'][table]
    original_hash = record['sha256']

    pl.read_parquet(parquet).write_parquet(parquet, compression='uncompressed', row_group_size=1)
    record.update(target_io.file_record(parquet))
    assert record['sha256'] != original_hash
    target_io.write_json(report_file, report)
    pin = _repin(directory)

    result = bundle.verify_bundle(directory, source.data, expected_outputs_sha256=pin)

    assert result['outputs_sha256'] == pin
    assert result['rows'][table] == record['rows']
    assert manifest.sha256_file(parquet) == record['sha256']


@pytest.mark.parametrize(('field', 'value'), [('sha256', '0' * 64), ('size', 1)])
def test_verify_rejects_a_false_published_file_record(field, value, built, source, tmp_path):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    report_file = directory / 'report.json'
    report = json.loads(report_file.read_text())
    report['tables'][TABLES[0]][field] = value
    target_io.write_json(report_file, report)

    with pytest.raises(ValueError, match='report differs'):
        bundle.verify_bundle(directory, source.data, expected_outputs_sha256=_repin(directory))


@pytest.mark.parametrize(
    'change', ['known', 'old_verifier', 'other_file', 'dependency', 'current'],
)
def test_verify_only_allows_the_known_verifier_repair(
    change, built, source, tmp_path, monkeypatch,
):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    inputs_file = directory / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    files = inputs['software']['files']
    bundle_source = 'src/embedding_data/bea_io_bundle.py'
    files.pop('src/embedding_data/bea_io_verifier_compat.py', None)
    files[bundle_source] = {
        'sha256': '28e2f835f95190dcdc85e2ca34ff901180c842706823c35bcb75c1c443adf4e9',
        'size': 20635,
    }
    if change == 'old_verifier':
        files[bundle_source]['sha256'] = '0' * 64
    if change == 'other_file':
        files['uv.lock']['sha256'] = '0' * 64
    if change == 'dependency':
        inputs['software']['dependencies']['polars'] = 'changed'
    if change == 'current':
        current = bundle.freeze_software()
        current['files'][bundle_source]['sha256'] = '0' * 64
        monkeypatch.setattr(bundle, 'freeze_software', lambda: current)
    target_io.write_json(inputs_file, inputs)
    pin = _repin(directory)

    if change == 'known':
        assert bundle.verify_bundle(directory, source.data,
                                    expected_outputs_sha256=pin)['outputs_sha256'] == pin
    else:
        with pytest.raises(ValueError, match='executing software differs'):
            bundle.verify_bundle(directory, source.data, expected_outputs_sha256=pin)


@pytest.mark.parametrize(('change', 'reason'), [
    ('raw_byte', 'raw file changed'),
    ('header_row', 'does not match its layout'),
    ('occupied_final', 'already exists'),
    ('codes_pin', 'checksum'),
    ('other_layout', 'cannot be read'),
    ('gap_above_bound', 'gap above'),
])
def test_build_refuses(change, reason, source, tmp_path):
    data = tmp_path / 'data'
    shutil.copytree(source.data, data)
    snapshot = SNAPSHOT
    if change in {'header_row', 'gap_above_bound'}:
        snapshot = date(2026, 1, 4)
        _import_books(data, tmp_path / 'originals', snapshot=snapshot,
                      header_ok=change != 'header_row', gap=change == 'gap_above_bound')
    source = replace(source, data=data)
    final = bundle.run_directory(data, 'invalid')
    keywords = {'snapshot': snapshot}
    if change == 'occupied_final':
        final.mkdir(parents=True)
        (final / 'sentinel').write_bytes(b'prior run')
    elif change == 'raw_byte':
        file = bea_io_raw.raw_path(data, 'use-detail', SNAPSHOT)
        file.write_bytes(file.read_bytes() + b'changed')
    elif change == 'codes_pin':
        keywords['codes_pin'] = '0' * 64
    elif change == 'other_layout':
        layout = bea_io_layout.load_layout()
        keywords['layout'] = replace(layout, use=replace(layout.use, sheet='wrong sheet'))
    with pytest.raises(ValueError, match=reason):
        source.build('invalid', **keywords)
    if change == 'occupied_final':
        assert (final / 'sentinel').read_bytes() == b'prior run'
    else:
        assert not final.exists()
    assert not final.with_suffix('.part').exists()


def test_leftover_staging_is_refused_and_untouched(source, built):
    final = Path(built['directory']).with_name('interrupted')
    stage = final.with_suffix('.part')
    stage.mkdir()
    marker = stage / 'marker'
    marker.write_bytes(b'prior staging')
    with pytest.raises(ValueError, match='already exists'):
        source.build(final.name)
    assert marker.read_bytes() == b'prior staging'
    assert not final.exists()
    assert Path(source.build('fresh')['directory']).is_dir()


def test_software_change_before_publication_fails_without_a_final(monkeypatch, source):
    freeze = bundle.freeze_software
    software = freeze()
    values = iter([software, {**software, 'python': 'changed'}])
    monkeypatch.setattr(bundle, 'freeze_software', lambda: next(values))
    with pytest.raises(ValueError, match='software changed'):
        source.build('software_changed')
    final = bundle.run_directory(source.data, 'software_changed')
    assert not final.exists()
    assert not final.with_suffix('.part').exists()


def test_failure_removes_only_its_own_staging(monkeypatch, source):
    final = bundle.run_directory(source.data, 'fails')
    other = final.with_name('another.part')
    other.mkdir(parents=True)
    (other / 'sentinel').write_bytes(b'other staging')
    write_json = bundle._write_stage_json

    def fail_after_inputs(staging_fd, name, value):
        if name == 'report.json':
            assert (final.with_suffix('.part') / 'inputs.json').is_file()
            raise OSError('synthetic write failure')
        write_json(staging_fd, name, value)

    monkeypatch.setattr(bundle, '_write_stage_json', fail_after_inputs)
    with pytest.raises(OSError, match='synthetic write failure'):
        source.build(final.name)
    assert not final.exists()
    assert not final.with_suffix('.part').exists()
    assert (other / 'sentinel').read_bytes() == b'other staging'


def test_compare_runs_equal_and_unequal(source, built, tmp_path):
    first = Path(built['directory'])
    replay = Path(source.build('replay')['directory'])
    comparison = bundle.compare_runs(first, replay)
    assert comparison['equal'] is True
    assert comparison['inputs_equal'] is True
    assert comparison['report_equal'] is True
    assert comparison['trust_established'] is False
    assert set(comparison['tables']) == set(TABLES)
    assert all(record['values_equal'] for record in comparison['tables'].values())

    later = date(2026, 1, 3)
    _import_books(source.data, tmp_path / 'changed_books', snapshot=later, value=11)
    changed = Path(source.build('changed', snapshot=later)['directory'])
    comparison = bundle.compare_runs(first, changed)
    assert comparison['equal'] is False
    assert comparison['inputs_equal'] is False
    assert comparison['report_equal'] is False
    assert comparison['trust_established'] is False
    assert {name for name, item in comparison['tables'].items() if not item['values_equal']} == {
        'bea_io_use_targets', 'bea_io_totals',
    }


def test_report_has_no_run_identity(built):
    directory = Path(built['directory'])
    inputs = json.loads((directory / 'inputs.json').read_text())
    report = json.loads((directory / 'report.json').read_text())
    inventory = json.loads((directory / 'outputs.json').read_text())
    assert set(report) == {
        'contracts', 'snapshot', 'codes', 'use', 'tables', 'limits', 'universe', 'headline',
    }
    assert set(inputs) == {
        'run_id', 'contracts', 'codes', 'raw', 'snapshot', 'layout', 'rules', 'software',
        'execution',
    }
    assert report['headline'] == 'non_headline'
    assert list(report['tables']) == sorted(TABLES)
    assert report['tables'][TABLES[0]] == {
        **inventory[TABLES[0] + '.parquet'], 'schema_version': 'targets-published-v1',
    }
    for table in TABLES[1:]:
        assert report['tables'][table] == inventory[table + '.parquet']


def test_software_files_cover_the_bundle_import_closure():
    modules = (subprocess_modules('embedding_data.bea_io_bundle')
               | subprocess_modules('embedding_data.bea_io_tables'))
    assert bundle.SOFTWARE_FILES == tuple(sorted({
        *(module_file(module) for module in modules),
        'pyproject.toml', 'src/embedding_data/bea_io_layout.json', 'uv.lock',
    }))


@pytest.mark.parametrize(('change', 'reason'), [
    ('part', 'interrupted'),
    ('bad_syntax', 'invalid detached'),
    ('wrong_pin', 'detached inventory checksum differs'),
    ('extra_directory', 'file set differs'),
])
def test_verify_authenticates_pin_before_inspecting_bundle_contents(
    change, reason, built, source, tmp_path,
):
    directory = tmp_path / ('first.part' if change == 'part' else 'first')
    shutil.copytree(built['directory'], directory)
    (directory / 'extra').mkdir()
    (directory / 'inputs.json').unlink()
    pin = {'bad_syntax': 'invalid', 'wrong_pin': '0' * 64}.get(change, built['outputs_sha256'])
    with pytest.raises(ValueError, match=reason):
        bundle.verify_bundle(directory, source.data, expected_outputs_sha256=pin)


@pytest.mark.parametrize(('change', 'reason'), [
    ('inventory_format', 'not canonical'),
    ('inputs_duplicate', 'duplicate JSON key'),
    ('report_nonfinite', 'non-finite'),
    ('inventory_record', 'output inventory records differ'),
    ('run_id', 'recorded run ID'),
    ('contracts', 'contract versions'),
    ('layout', 'recorded layout differs'),
    ('software', 'executing software differs'),
    ('raw', 'cited raw provenance changed'),
    ('inputs_rules', 'recorded inputs differ'),
    ('table_order', 'published table differs'),
])
def test_verify_rejects_self_consistent_changes(change, reason, built, source, tmp_path):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    inputs_file = directory / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    outputs = directory / 'outputs.json'
    if change == 'inputs_duplicate':
        inputs_file.write_text('{"run_id":"duplicate",' + inputs_file.read_text()[1:])
    elif change == 'report_nonfinite':
        report_file = directory / 'report.json'
        report_file.write_text('{"custom":NaN,' + report_file.read_text()[1:])
    elif change == 'table_order':
        table = directory / 'bea_io_use_targets.parquet'
        pl.read_parquet(table).reverse().write_parquet(table)
    elif change == 'raw':
        inputs['raw'][0]['client'] = 'changed'
        target_io.write_json(inputs_file, inputs)
    elif change == 'inputs_rules':
        inputs['rules']['zero_cells'] = 'changed'
        target_io.write_json(inputs_file, inputs)
    elif change not in {'inventory_format', 'inventory_record'}:
        inputs[change] = 'changed'
        target_io.write_json(inputs_file, inputs)

    pin = _repin(directory)
    if change == 'inventory_format':
        outputs.write_bytes(outputs.read_bytes().replace(b'\n', b'\r\n'))
        pin = manifest.sha256_file(outputs)
    elif change == 'inventory_record':
        inventory = json.loads(outputs.read_text())
        del inventory['bea_io_use_targets.parquet']['schema']
        target_io.write_json(outputs, inventory)
        pin = manifest.sha256_file(outputs)
    with pytest.raises(ValueError, match=reason):
        bundle.verify_bundle(directory, source.data, expected_outputs_sha256=pin)


@pytest.mark.parametrize(('change', 'reason'), [
    ('raw', 'raw file changed'),
    ('codes', 'selected codes tables changed'),
    ('extra', 'file set differs'),
    ('new_final', 'final run name already exists'),
])
def test_publication_rechecks_inputs_file_set_and_final_name(
    change, reason, monkeypatch, source, tmp_path,
):
    data = tmp_path / 'data'
    shutil.copytree(source.data, data)
    source = replace(source, data=data)
    final = bundle.run_directory(data, 'race')
    write_json = bundle._write_stage_json

    def interrupt(staging_fd, name, value):
        write_json(staging_fd, name, value)
        if name != 'report.json':
            return
        if change == 'raw':
            raw = bea_io_raw.raw_path(data, 'use-detail', SNAPSHOT)
            raw.write_bytes(raw.read_bytes() + b'changed')
        elif change == 'codes':
            codes = data / 'derived' / 'codes' / source.run / 'outputs.json'
            codes.write_bytes(codes.read_bytes() + b'changed')
        elif change == 'extra':
            (final.with_suffix('.part') / 'extra').mkdir()
        elif change == 'new_final':
            final.mkdir()
            (final / 'sentinel').write_bytes(b'other publisher')

    monkeypatch.setattr(bundle, '_write_stage_json', interrupt)
    with pytest.raises(ValueError, match=reason):
        source.build('race')
    assert not final.with_suffix('.part').exists()
    if change == 'new_final':
        assert (final / 'sentinel').read_bytes() == b'other publisher'
    else:
        assert not final.exists()


@pytest.mark.parametrize('change', ['execution_only', 'inputs_only', 'report_only', 'order_only'])
def test_compare_detects_each_independent_difference(change, built, tmp_path):
    first = Path(built['directory'])
    second = tmp_path / 'second'
    shutil.copytree(first, second)
    inputs_file = second / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    inputs['run_id'] = 'second'
    inputs['execution'] = {'created_at': 'another time', 'commit': 'another commit', 'dirty': True}
    if change == 'inputs_only':
        inputs['rules']['zero_cells'] = 'changed'
    target_io.write_json(inputs_file, inputs)
    if change == 'report_only':
        report_file = second / 'report.json'
        report = json.loads(report_file.read_text())
        report['headline'] = 'changed'
        target_io.write_json(report_file, report)
    if change == 'order_only':
        file = second / 'bea_io_codes.parquet'
        pl.read_parquet(file).reverse().write_parquet(file)
    _repin(second)
    comparison = bundle.compare_runs(first, second)
    assert comparison['equal'] == (change == 'execution_only')
    assert comparison['inputs_equal'] == (change != 'inputs_only')
    assert comparison['report_equal'] == (change != 'report_only')
    assert comparison['tables']['bea_io_codes']['values_equal'] == (change != 'order_only')


@pytest.mark.parametrize(('transform', 'schema_equal', 'values_equal', 'second_rows'), [
    (lambda frame: frame, True, True, 2),
    (lambda frame: frame.reverse(), True, False, 2),
    (lambda frame: frame.select('label', 'value'), False, False, 2),
    (lambda frame: frame.head(1), True, False, 1),
    (lambda frame: frame.with_columns(pl.col('value').fill_null(2)), True, False, 2),
])
def test_ordered_equal_checks_schema_count_order_and_nulls(
    transform, schema_equal, values_equal, second_rows,
):
    first = pl.LazyFrame({'value': [1, None], 'label': ['same', 'same']})
    assert bundle.ordered_equal(first, transform(first)) == {
        'schema_equal': schema_equal, 'values_equal': values_equal,
        'first_rows': 2, 'second_rows': second_rows,
    }


def test_build_refuses_altered_serialized_values(monkeypatch, source):
    original = pl.DataFrame.write_parquet

    def altered(frame, file, *args, **kwargs):
        if Path(file).name == 'bea_io_totals.parquet':
            frame = frame.with_columns(pl.col('value') + 1)
        return original(frame, file, *args, **kwargs)

    monkeypatch.setattr(pl.DataFrame, 'write_parquet', altered)
    with pytest.raises(ValueError, match='bea_io_totals: serialized table differs'):
        source.build('bad_serialization')


@pytest.mark.parametrize('run_id', ['..', '../escape', 'bad.name', ''])
def test_build_refuses_unsafe_run_ids_before_staging(run_id, source):
    with pytest.raises(ValueError, match='unsafe run ID'):
        bundle.run_directory(source.data, run_id)
    with pytest.raises(ValueError, match='unsafe run ID'):
        source.build(run_id)


@pytest.mark.parametrize('execution', [
    None,
    {},
    {'commit': 'a' * 40, 'dirty': False, 'created_at': '2025-11-16T10:00:00',
     'extra': True},
    {'commit': 'b' * 40, 'dirty': 0, 'created_at': '2025-11-16T10:00:00+00:00'},
    {'commit': 'deadbee', 'dirty': False, 'created_at': '2025-11-16T10:00:00+00:00'},
    {'commit': 'z' * 40, 'dirty': False, 'created_at': '2025-11-16T10:00:00+00:00'},
    {'commit': 'a' * 40, 'dirty': False, 'created_at': '2025-11-16T10:00:00'},
    {'commit': 'a' * 40, 'dirty': False, 'created_at': '2025-02-30T10:00:00+00:00'},
    {'commit': 'a' * 40, 'dirty': False, 'created_at': 72},
])
def test_verify_refuses_invalid_execution(execution, built, source, tmp_path):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    inputs_file = directory / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    inputs['execution'] = execution
    target_io.write_json(inputs_file, inputs)
    with pytest.raises(ValueError, match='recorded execution'):
        bundle.verify_bundle(directory, source.data, expected_outputs_sha256=_repin(directory))


def test_verify_preserves_valid_historical_execution(built, source, tmp_path):
    directory = tmp_path / 'first'
    shutil.copytree(built['directory'], directory)
    inputs_file = directory / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    inputs['execution'] = {
        'commit': '0123456789abcdef' * 2 + '01234567',
        'dirty': True,
        'created_at': '2024-09-01T08:59:12.345678-04:00',
    }
    target_io.write_json(inputs_file, inputs)
    before = inputs_file.read_bytes()
    result = bundle.verify_bundle(
        directory, source.data, expected_outputs_sha256=_repin(directory),
    )
    assert result['run_id'] == 'first'
    assert inputs_file.read_bytes() == before


@pytest.mark.parametrize('point', [
    'write_failure', 'before_inventory', 'after_inventory', 'before_publication',
])
def test_build_preserves_a_replacement_staging_directory(point, source, monkeypatch):
    final = bundle.run_directory(source.data, f'replaced_{point}')
    stage = final.with_suffix('.part')
    parked = final.with_suffix('.parked')
    write_json = bundle._write_stage_json
    hash_file = manifest.sha256_file

    def replace_staging():
        stage.rename(parked)
        stage.mkdir()
        (stage / 'replacement').write_bytes(b'someone else')

    def interrupted_write(staging_fd, name, value):
        write_json(staging_fd, name, value)
        if ((point == 'after_inventory' and name == 'outputs.json')
                or (point in {'before_inventory', 'write_failure'} and name == 'report.json')):
            replace_staging()
            if point == 'write_failure':
                raise OSError('injected after replacement')

    def interrupted_hash(file):
        digest = hash_file(file)
        if point == 'before_publication' and file == stage / 'outputs.json':
            replace_staging()
        return digest

    monkeypatch.setattr(bundle, '_write_stage_json', interrupted_write)
    monkeypatch.setattr(manifest, 'sha256_file', interrupted_hash)
    error = OSError if point == 'write_failure' else ValueError
    reason = 'injected after replacement' if point == 'write_failure' else 'staging directory'
    with pytest.raises(error, match=reason):
        source.build(final.name)
    assert (stage / 'replacement').read_bytes() == b'someone else'
    assert (parked / 'report.json').is_file()
    assert not final.exists()


def test_verify_decodes_the_authenticated_inventory_without_reopening(built, source, monkeypatch):
    directory = Path(built['directory'])
    outputs = directory / 'outputs.json'
    original = Path.open
    opened = []

    def checked_open(path, *args, **kwargs):
        if path == outputs:
            opened.append(path)
            assert len(opened) == 1, 'inventory was reopened after authentication'
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', checked_open)
    result = bundle.verify_bundle(directory, source.data,
                                  expected_outputs_sha256=built['outputs_sha256'])
    assert result['run_id'] == 'first'
    assert opened == [outputs]


@pytest.mark.parametrize('point', ['execution', 'directory_open', 'metadata_write'])
def test_replaced_stage_cannot_redirect_metadata_writes(point, monkeypatch, source):
    final = bundle.run_directory(source.data, f'metadata_replacement_{point}')
    stage = final.with_suffix('.part')
    parked = final.with_suffix('.parked')
    sentinels = {'inputs.json': b'prior input metadata', 'report.json': b'prior report'}
    execution = {'commit': 'a' * 40, 'dirty': False, 'created_at': '2025-11-16T10:00:00Z'}

    def replace_staging():
        stage.rename(parked)
        stage.mkdir()
        for name, body in sentinels.items():
            (stage / name).write_bytes(body)

    def record_execution():
        if point == 'execution':
            replace_staging()
        return execution

    open_fd = bundle.os.open

    def interrupted_open(path, *args, **kwargs):
        if point == 'directory_open' and path == stage:
            replace_staging()
        return open_fd(path, *args, **kwargs)

    write_json = bundle._write_stage_json

    def interrupted_write(staging_fd, name, value):
        if point == 'metadata_write' and name == 'inputs.json':
            replace_staging()
        write_json(staging_fd, name, value)

    monkeypatch.setattr(bundle, '_execution', record_execution)
    monkeypatch.setattr(bundle.os, 'open', interrupted_open)
    monkeypatch.setattr(bundle, '_write_stage_json', interrupted_write)
    with pytest.raises(ValueError, match='staging directory'):
        source.build(final.name)
    assert {name: (stage / name).read_bytes() for name in sentinels} == sentinels
    assert not final.exists()
    assert (parked / 'bea_io_use_targets.parquet').is_file()
    assert (parked / 'inputs.json').exists() == (point == 'metadata_write')


def test_build_records_historical_execution(monkeypatch, source):
    execution = {'commit': 'a' * 40, 'dirty': True, 'created_at': '2025-11-16T10:00:00Z'}
    monkeypatch.setattr(bundle, '_execution', lambda: execution)
    built = source.build('historical_execution')
    directory = Path(built['directory'])
    assert json.loads((directory / 'inputs.json').read_bytes())['execution'] == execution
    result = bundle.verify_bundle(
        directory, source.data, expected_outputs_sha256=built['outputs_sha256'],
    )
    assert result['run_id'] == 'historical_execution'


@pytest.mark.parametrize('name', ['inputs.json', 'report.json', 'outputs.json'])
def test_build_requires_exclusive_metadata_files(name, monkeypatch, source):
    final = bundle.run_directory(source.data, 'exclusive_' + name.removesuffix('.json'))
    stage = final.with_suffix('.part')
    execution = bundle._execution

    def collide():
        (stage / name).write_bytes(b'previous metadata')
        return execution()

    monkeypatch.setattr(bundle, '_execution', collide)
    with pytest.raises(FileExistsError):
        source.build(final.name)
    assert not final.exists()
    assert not stage.exists()
