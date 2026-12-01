'''Independent checks on the BEA reconciliation command.'''
import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/reconcile_bea_io_tables.py'


@pytest.fixture
def reconcile():
    assert SCRIPT.is_file()
    spec = importlib.util.spec_from_file_location('bea_independent', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reconciler_layout_equals_the_committed_layout(reconcile):
    from embedding_data import bea_io_layout

    assert reconcile.LAYOUT == bea_io_layout.layout_json(bea_io_layout.load_layout())


def test_reconciler_imports_no_embedding_data_module():
    tree = ast.parse(SCRIPT.read_text())
    assert not [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                and 'embedding_data' in ast.unparse(n)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name.split('.')[0] in sys.stdlib_module_names | {'polars'}
                       for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module.split('.')[0] in sys.stdlib_module_names | {'polars'}


def test_wrong_pin_precedes_inventory_decode(tmp_path, monkeypatch, reconcile):
    bundle = tmp_path / 'derived/bea/input-output/safe'
    bundle.mkdir(parents=True)
    (bundle / 'outputs.json').write_text('not JSON')
    def reject_decode(*args):
        pytest.fail('decoded the inventory before authenticating its pin')

    monkeypatch.setattr(reconcile.json, 'loads', reject_decode)
    with pytest.raises(ValueError):
        reconcile.pinned_inventory(bundle, '0' * 64)
    result = subprocess.run([sys.executable, str(SCRIPT), '--data-dir', str(tmp_path),
                             '--run', 'safe', '--outputs-sha256', '0' * 64],
                            capture_output=True, text=True)
    assert result.returncode == 2
    assert result.stdout == ''
    assert result.stderr == ('BEA input-output reconcile failed: validation; run safe; '
                             'path derived/bea/input-output/safe\n')


def test_xml_cells_preserve_code_spelling_and_resolve_sheet_name(tmp_path, reconcile):
    from bea_fixtures import RawCell, Stored, write_workbook

    file = tmp_path / 'example.xlsx'
    write_workbook(file, {'decoy': [[0]], 'chosen': [
        [Stored('00017'), ' label ', RawCell('', '<f>1+1</f><v>2.00</v>'), None, 0]]})
    grid = reconcile.read_sheet(file, 'chosen')
    assert grid[0] == {0: '00017', 1: ' label ', 2: '2.00', 4: '0'}
    assert reconcile.amount(grid[0][2]) == reconcile.Decimal('2.0')


@pytest.mark.parametrize('attributes,body', [
    ('', '<f>1+1</f>'), (' t="e"', '<v>#REF!</v>'), (' t="b"', '<v>1</v>')])
def test_xml_refuses_unusable_cells(tmp_path, reconcile, attributes, body):
    from bea_fixtures import RawCell, write_workbook

    file = tmp_path / 'example.xlsx'
    write_workbook(file, {'chosen': [[RawCell(attributes, body)]]})
    with pytest.raises(ValueError):
        reconcile.read_sheet(file, 'chosen')


@pytest.fixture(scope='module')
def v12(tmp_path_factory):
    from bea_fixtures import run_bea_v12
    from typer.testing import CliRunner

    with pytest.MonkeyPatch.context() as patch:
        return run_bea_v12(tmp_path_factory.mktemp('reconcile'), patch, CliRunner())


def test_rebuild_agrees_with_v12(reconcile, v12):
    result = reconcile.compare(v12['data_dir'], v12['first'].name, v12['first_pin'])
    assert result['equal']
    assert result['target_rows'] == 9
    assert result['review_lines'] == 1


def test_xml_reads_rich_shared_strings(tmp_path, reconcile):
    from zipfile import ZipFile

    from bea_fixtures import NAMESPACE, RawCell, write_workbook

    book = tmp_path / 'book.xlsx'
    write_workbook(book, {'chosen': [[RawCell(' t="s"', '<v>0</v>')]]})
    with ZipFile(book, 'a') as archive:
        archive.writestr('xl/sharedStrings.xml', f'<sst xmlns="{NAMESPACE}"><si>'
                         '<r><t>000</t></r><r><t>012</t></r></si></sst>')
    assert reconcile.read_sheet(book, 'chosen')[0][0] == '000012'


def test_amount_retains_numeric_precision_and_refuses_nonfinite_values(reconcile):
    assert str(reconcile.amount(reconcile.NumericCell('9.8765432101234567E-7'))) == (
        '9.876543210123456E-7')
    for cell in ['1e999', 'NaN', 'n.a.', ' -1', '*']:
        with pytest.raises(ValueError):
            reconcile.amount(cell)


def test_decimal_gaps_use_published_total_minus_sum(reconcile):
    from decimal import Decimal

    key = ('commodity', 'A')
    lines = {key: [Decimal(1), Decimal(1)]}
    report = reconcile.gap_report(lines, {key: Decimal(3)})
    assert report['lines'] == [{'line': 'commodity', 'code': 'A', 'gap': '1'}]
    with pytest.raises(ValueError):
        reconcile.gap_report(lines, {key: Decimal(4)})


@pytest.mark.parametrize('mode', ['duplicate', 'reopened', 'changed classification', 'mixed',
                                  'empty token', 'missing code', 'changed footer', 'unicode'])
def test_concordance_group_refusals(reconcile, mode):
    layout = reconcile.LAYOUT['concordance']
    entries = [{6: 'A', 7: 'title', 9: 'first', 11: '1111'},
               {6: 'A', 7: 'title', 9: 'second', 11: '111111*'}]
    if mode == 'duplicate':
        entries[1][11] = '1111*'
    elif mode == 'reopened':
        entries.insert(1, {6: 'B', 7: 'title', 11: '2222'})
    elif mode == 'changed classification':
        entries[1][0] = 'changed'
    elif mode == 'mixed':
        entries[0][11] = 'n.a.'
    elif mode == 'empty token':
        del entries[1][11]
    elif mode == 'missing code':
        del entries[1][6]
    elif mode == 'unicode':
        entries[1][11] = '１２３'
    rows = [dict(enumerate(row)) for row in layout['header_rows']]
    rows.extend(entries)
    rows.extend(dict(enumerate(row)) for row in layout['footer'])
    if mode == 'changed footer':
        rows[-1][0] = 'unregistered'
    with pytest.raises(ValueError):
        reconcile.groups(dict(enumerate(rows)))


@pytest.fixture
def copy_run(tmp_path, v12):
    import shutil

    data = tmp_path / 'data'
    shutil.copytree(v12['data_dir'], data)
    return data, data / v12['first'].relative_to(v12['data_dir']), v12['first_pin']


def repin(bundle, changed_file):
    import hashlib

    inventory = bundle / 'outputs.json'
    records = json.loads(inventory.read_bytes())
    payload = changed_file.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    records[changed_file.name].update(size=len(payload), sha256=digest)
    inventory.write_text(json.dumps(records, sort_keys=True))
    return hashlib.sha256(inventory.read_bytes()).hexdigest()


def invoke(data, run, pin):
    return subprocess.run([sys.executable, str(SCRIPT), '--data-dir', str(data),
                           '--run', run, '--outputs-sha256', pin], capture_output=True, text=True)


@pytest.mark.parametrize('table,column,selector', [
    ('bea_io_use_targets', 'value', ('measure', 'input_share')),
    ('bea_io_totals', 'value', ('column_code', 'T004')),
    ('bea_io_totals', 'value', ('column_code', 'T007')),
    ('bea_io_codes', 'title', ('is_commodity', True))])
def test_repinned_semantic_changes_are_unequal(copy_run, table, column, selector):
    import polars as pl

    data, bundle, _ = copy_run
    path = bundle / (table + '.parquet')
    original = pl.read_parquet(path)
    replacement = pl.lit('changed title') if column == 'title' else pl.col(column) + 0.25
    changed = original.with_columns(pl.when(pl.col(selector[0]) == selector[1])
                                    .then(replacement).otherwise(pl.col(column)).alias(column))
    assert not original.equals(changed)
    changed.write_parquet(path)
    command = invoke(data, bundle.name, repin(bundle, path))
    assert command.returncode == 1, command.stderr
    assert command.stderr == ''
    result = json.loads(command.stdout)
    assert result['equal'] is False and result[table + '_equal'] is False


@pytest.mark.parametrize('field', ['gap', 'quantile', 'candidate_counts'])
def test_repinned_changed_report_is_unequal(copy_run, field):
    data, bundle, _ = copy_run
    path = bundle / 'report.json'
    report = json.loads(path.read_bytes())
    if field == 'gap':
        report['use']['total_gaps']['outside_nonzero_bound'][0]['gap'] = '100'
    elif field == 'quantile':
        report['use']['share_distributions']['input_share']['quantiles']['0.5'] = -100
    else:
        report['codes']['naics_2017_candidate_counts']['0'] = 99999
    path.write_text(json.dumps(report))
    command = invoke(data, bundle.name, repin(bundle, path))
    assert command.returncode == 1
    assert json.loads(command.stdout)['equal'] is False


@pytest.mark.parametrize('defect', ['raw source', 'stage4 parquet', 'codes pin', 'codes inventory',
                                    'raw path', 'duplicate citation', 'symbolic link'])
def test_provenance_refusals(copy_run, defect):
    data, bundle, pin = copy_run
    file = bundle / 'inputs.json'
    inputs = json.loads(file.read_bytes())
    if defect == 'raw source':
        path = data / 'raw' / inputs['raw'][0]['path']
        original = path.read_bytes()
        path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
    elif defect == 'stage4 parquet':
        path = data / 'derived/codes' / inputs['codes']['run_id'] / 'naics_nodes.parquet'
        import polars as pl

        original = pl.read_parquet(path)
        original.write_parquet(path, compression='uncompressed')
        assert pl.read_parquet(path).equals(original)
    elif defect == 'symbolic link':
        path = data / 'raw' / inputs['raw'][0]['path']
        target = path.rename(path.with_suffix('.elsewhere'))
        path.symlink_to(target)
    else:
        if defect == 'codes pin':
            inputs['codes']['outputs_sha256'] = '0' * 64
        elif defect == 'codes inventory':
            inputs['codes']['outputs'] = {}
        elif defect == 'raw path':
            inputs['raw'][0]['path'] = '../' + inputs['raw'][0]['path']
        else:
            inputs['raw'].append(inputs['raw'][0])
        file.write_text(json.dumps(inputs))
        pin = repin(bundle, file)
    command = invoke(data, bundle.name, pin)
    assert command.returncode == 2
    assert command.stdout == ''
    assert command.stderr.startswith('BEA input-output reconcile failed: validation;')
    assert len(command.stderr.splitlines()) == 1


@pytest.mark.parametrize('run', ['../path', 'é', 'x\nEXPOSED'])
def test_reconcile_refuses_invalid_runs_without_echo(tmp_path, run):
    command = invoke(tmp_path, run, '0' * 64)
    assert command.returncode == 2
    assert run not in command.stderr
    assert command.stderr.startswith('BEA input-output reconcile failed: validation;')
    assert len(command.stderr.splitlines()) == 1


def test_numeric_xml_and_text_values_have_distinct_decimal_grammars(tmp_path, reconcile):
    from decimal import Decimal

    from bea_fixtures import Stored, write_workbook

    file = tmp_path / 'book.xlsx'
    write_workbook(file, {'chosen': [[Stored('1.234567890123456789e-5'),
                                    '1.234567890123456789', '1.2e-5']]})
    row = reconcile.read_sheet(file, 'chosen')[0]
    assert reconcile.amount(row[0]) == Decimal('0.000012345678901234568')
    assert reconcile.amount(row[1]) == Decimal('1.2345678901234567')
    with pytest.raises(ValueError):
        reconcile.amount(row[2])


def test_valid_bundle_wrong_pin_is_refused(v12):
    result = invoke(v12['data_dir'], v12['first'].name, 'f' * 64)
    assert result.returncode == 2
    assert 'failed: validation' in result.stderr


def test_boolean_is_not_an_equal_report_count(copy_run):
    data, bundle, _ = copy_run
    path = bundle / 'report.json'
    report = json.loads(path.read_bytes())
    count = report['use']['cell_counts']['negative']
    assert count == 1
    report['use']['cell_counts']['negative'] = True
    path.write_text(json.dumps(report))
    command = invoke(data, bundle.name, repin(bundle, path))
    assert command.returncode == 1


def test_code_table_expands_every_member_and_keeps_unmapped_flags(reconcile):
    rows = {'B': (6, 'commodity', 'commodity'), 'absent': (7, 'special', 'commodity')}
    cols = {'B': (2, 'industry', 'industry'), 'C': (3, 'buyer', 'industry')}
    members = {'B': {'1234', '456789*'}, 'C': set(), 'elsewhere': {'456789'}}
    leaves = {'123456': 'old-1', '123457': 'old-2', '456789': 'old-3'}
    edges = {'123456': [('new-1', 'm:m'), ('new-2', '1:m')], '456789': [('new-1', 'm:1')]}
    result, report = reconcile.code_rows(rows, cols, members,
                                         (set(leaves) | {'1234'}, leaves, edges))
    assert [row[0] for row in result] == ['B', 'C', 'absent']
    assert result[0][1] == 'commodity'
    assert result[0][6:] == (['1234', '456789*'], ['old-1', 'old-2', 'old-3'], ['new-1', 'new-2'],
                             ['crosswalk_many_to_many', 'crosswalk_many_to_one',
                              'crosswalk_one_to_many', 'naics_2022_unmapped', 'naics_expanded',
                              'naics_partial_member', 'naics_shared'])
    assert result[1][-1] == ['no_naics_member']
    assert result[2][-1] == ['no_naics_member', 'not_in_concordance']
    assert report['concordance_only_codes'] == 1 and report['title_differs_by_role'] == 1
    assert report['no_member_share'] == 2 / 3
    with pytest.raises(ValueError):
        reconcile.code_rows(rows, cols, members, (set(leaves), leaves, edges))


def test_nearest_ranks_include_ties_and_exclude_nulls(reconcile):
    distribution = reconcile.distribution([2, None, -1, 0.5, 0.5])
    assert distribution['quantiles'] == {'0': -1, '0.01': -1, '0.05': -1, '0.1': -1,
                                          '0.25': -1, '0.5': 0.5, '0.75': 0.5, '0.9': 2,
                                          '0.95': 2, '0.99': 2, '1': 2}
    assert (distribution['rows'], distribution['null_values'], distribution['below_zero'],
            distribution['above_one']) == (5, 1, 1, 1)
    assert set(reconcile.distribution([None])['quantiles'].values()) == {None}


@pytest.mark.parametrize('defect', ['duplicate code', 'changed title', 'extra column',
                                    'coded trailing total', 'missing role', 'footer'])
def test_use_axis_refusals(reconcile, v12, defect):
    from io import BytesIO
    from zipfile import ZipFile

    layout = reconcile.LAYOUT['use']
    inputs = json.loads((v12['first'] / 'inputs.json').read_bytes())
    path = next(x['path'] for x in inputs['raw'] if x['path'].endswith('.zip'))
    with ZipFile(v12['data_dir'] / 'raw' / path) as archive:
        grid = reconcile.read_sheet(BytesIO(archive.read(layout['member'])), layout['sheet'])
    code_cells = grid[layout['code_row']]
    first = layout['first_column']
    trailing = layout['trailing_totals'][0]['position']
    if defect == 'duplicate code':
        code_cells[first + 1] = code_cells[first]
    elif defect == 'changed title':
        grid[layout['title_row']][trailing] += ' changed'
    elif defect == 'coded trailing total':
        code_cells[trailing] = 'T004'
    elif defect == 'extra column':
        grid[layout['first_row']][trailing + 2] = '0'
    elif defect == 'missing role':
        col = next(key for key, code in code_cells.items() if code == 'T001')
        code_cells[col] = 'unregistered'
    else:
        grid[max(grid) + 2] = {0: 'unregistered note'}
    with pytest.raises(ValueError):
        reconcile.use_axes(grid)


def test_reconciler_cli_prints_sorted_success(v12):
    result = invoke(v12['data_dir'], v12['first'].name, v12['first_pin'])
    assert result.returncode == 0 and result.stderr == ''
    payload = json.loads(result.stdout)
    assert payload['equal'] and payload['review_lines'] == 1
    assert result.stdout == json.dumps(payload, sort_keys=True) + '\n'


def test_reconciler_gap_strings_equal_the_build_on_whole_number_cells(tmp_path, monkeypatch):
    import bea_fixtures
    from typer.testing import CliRunner

    make_sheet = bea_fixtures.use_sheet
    selected = []

    def whole_number_line(commodities, industries, cells, extra, layout):
        code = next(iter(commodities))
        selected.append(code)
        altered = {pair: 1 if pair[0] == code else value for pair, value in cells.items()}
        assert sum(1 for pair in altered if pair[0] == code) == 2
        return make_sheet(commodities, industries, altered,
                          {**extra, (code, layout.intermediate_total_column): 3}, layout)

    monkeypatch.setattr(bea_fixtures, 'use_sheet', whole_number_line)
    bundle = bea_fixtures.run_bea_v12(tmp_path, monkeypatch, CliRunner())
    report = json.loads((bundle['first'] / 'report.json').read_bytes())
    assert {'line': 'commodity', 'code': selected[0], 'gap': '1'} in (
        report['use']['total_gaps']['lines'])
    command = invoke(bundle['data_dir'], bundle['first'].name, bundle['first_pin'])
    assert command.returncode == 0
    assert json.loads(command.stdout)['use_report_equal']


def test_blank_concordance_row_between_distinct_groups_is_refused(reconcile):
    layout = reconcile.LAYOUT['concordance']
    rows = [dict(enumerate(row)) for row in layout['header_rows']]
    rows.extend([{6: 'A', 11: '111111'}, {}, {6: 'B', 11: '222222'}])
    rows.extend(dict(enumerate(row)) for row in layout['footer'])
    with pytest.raises(ValueError):
        reconcile.groups({i: row for i, row in enumerate(rows) if row})


def test_dual_role_code_can_lack_an_industry_title(reconcile, v12):
    from io import BytesIO
    from zipfile import ZipFile

    layout = reconcile.LAYOUT['use']
    inputs = json.loads((v12['first'] / 'inputs.json').read_bytes())
    path = next(x['path'] for x in inputs['raw'] if x['path'].endswith('.zip'))
    with ZipFile(v12['data_dir'] / 'raw' / path) as archive:
        grid = reconcile.read_sheet(BytesIO(archive.read(layout['member'])), layout['sheet'])
    index = layout['first_column']
    code = grid[layout['code_row']][index]
    del grid[layout['title_row']][index]
    rows, cols = reconcile.use_axes(grid)
    codes, _ = reconcile.code_rows(rows, cols, {}, (set(), {}, {}))
    assert next(row for row in codes if row[0] == code)[1] == 'Grouped commodity'
    _, totals, _ = reconcile.use_tables(grid, rows, cols, codes, inputs['snapshot'])
    labels = [row[3] for row in totals if row[1] == code]
    assert labels and all(label is None for label in labels)
    for absent in (None, '   '):
        rows[code] = (rows[code][0], absent, 'commodity')
        with pytest.raises(ValueError):
            reconcile.code_rows(rows, cols, {}, (set(), {}, {}))


def test_non_object_report_is_a_sanitized_refusal(copy_run):
    data, bundle, _ = copy_run
    file = bundle / 'report.json'
    file.write_text('[]')
    result = invoke(data, bundle.name, repin(bundle, file))
    assert result.returncode == 2 and result.stdout == ''
    assert result.stderr == (f'BEA input-output reconcile failed: validation; run {bundle.name}; '
                             f'path derived/bea/input-output/{bundle.name}\n')


@pytest.mark.parametrize('table', ['bea_io_codes', 'bea_io_totals', 'bea_io_use_targets'])
@pytest.mark.parametrize('change', ['increment', 'float'])
def test_recompute_report_table_rows(copy_run, table, change):
    data, bundle, _ = copy_run
    file = bundle / 'report.json'
    report = json.loads(file.read_bytes())
    count = report['tables'][table]['rows']
    report['tables'][table]['rows'] = count + 1 if change == 'increment' else float(count)
    file.write_text(json.dumps(report))
    result = invoke(data, bundle.name, repin(bundle, file))
    assert result.returncode == 1 and result.stderr == ''
    assert json.loads(result.stdout)['equal'] is False


def test_official_short_node_may_have_no_leaves(reconcile):
    rows = {'A': (0, 'Commodity', 'commodity')}
    official = {'1234', '123456'}
    result, _ = reconcile.code_rows(rows, {}, {'A': {'1234'}}, (official, {}, {}))
    assert result[0][6:] == (['1234'], [], [], ['naics_expanded'])
    with pytest.raises(ValueError):
        reconcile.code_rows(rows, {}, {'A': {'123456'}}, (official, {}, {}))


def test_refuse_symlink_data_root(v12, tmp_path):
    link = tmp_path / 'linked'
    link.symlink_to(v12['data_dir'], target_is_directory=True)
    result = invoke(link, v12['first'].name, v12['first_pin'])
    assert result.returncode == 2
    assert result.stdout == '' and 'failed: validation;' in result.stderr
