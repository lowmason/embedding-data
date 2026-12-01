'''The BEA preflight script: inspect, rows, draft and measure, on synthetic workbooks.

Every workbook here is made up, never BEA data. The header cells, titles and codes only
resemble what BEA may deliver, because nobody has read the real files yet. Fixture results show
software readiness, never benchmarks.
'''

import importlib.util
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import httpx
import pytest
from bea_fixtures import (
    TEST_LAYOUT,
    RawCell,
    Stored,
    grouped_layout_value,
    use_sheet,
    write_workbook,
    write_zip,
)
from target_fixtures import forbid_external_access
from tri_fixtures import seed_codes_bundle

from embedding_data import bea_io_layout, bea_io_raw, manifest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'preflight_bea.py'
SNAPSHOT = date(2025, 6, 1)
MEMBER = 'Use_Detail.xlsx'
USE = replace(TEST_LAYOUT.use, member=MEMBER)
CONCORDANCE = TEST_LAYOUT.concordance
LAYOUT = bea_io_layout.Layout(use=USE, concordance=CONCORDANCE)
COMMODITIES = {'111CA': 'Farms', '2122A0': 'Iron ore', '2122B0': 'Copper ore'}
INDUSTRIES = {'111CA': 'Farm industry', '2122A0': 'Iron mining', 'S00102': 'Scrap industry'}
CELLS = {('111CA', '111CA'): 30, ('111CA', '2122A0'): -2.5, ('2122A0', '2122A0'): 7,
         ('2122B0', 'S00102'): Stored('12.5')}
ENTRIES = [('111CA', '111110, 111120*'), ('2122A0', '212221, 212299'),
           ('2122B0', '212221, 2122*'), ('S00102', 'n.a.'), ('F01000', 'n.a.'),
           ('3399A0', '339991')]
ERROR = RawCell(' t="e"', '<v>#N/A</v>')
USE_FLAGS = ('row_roles', 'column_roles', 'intermediate_total_row', 'intermediate_total_column',
             'zero_marker')
CONCORDANCE_FLAGS = ('separators', 'partial_marker', 'no_member', 'continuation')
SHARE_ASK = 'no_member_share_above_5_percent'


@dataclass
class Env:
    data_dir: Path
    scratch: Path
    run: str | None = None
    pin: str | None = None


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    '''No socket, no `.env` read, no credential and no HTTP client for any command.'''
    forbid_external_access(monkeypatch)

    def forbidden(*args, **kwargs):
        raise AssertionError('an offline command constructed an HTTP client')

    monkeypatch.setattr(bea_io_raw, 'make_client', forbidden)
    monkeypatch.setattr(httpx, 'Client', forbidden)


@pytest.fixture(scope='module')
def codes(tmp_path_factory):
    '''One real Stage 4 bundle for the module: its directory, run and pin.'''
    root = tmp_path_factory.mktemp('bea-preflight-codes')
    run, pin = seed_codes_bundle(root / 'data', root / 'originals')
    return root / 'data' / 'derived' / 'codes' / run, run, pin


@pytest.fixture
def home(tmp_path):
    '''A data root with no codes bundle, for the commands that need none.'''
    return Env(tmp_path / 'data', tmp_path / 'scratch')


@pytest.fixture
def env(tmp_path, codes):
    bundle, run, pin = codes
    shutil.copytree(bundle, tmp_path / 'data' / 'derived' / 'codes' / run)
    return Env(tmp_path / 'data', tmp_path / 'scratch', run, pin)


@pytest.fixture(scope='module')
def script():
    assert SCRIPT.is_file(), 'preflight script is missing'
    spec = importlib.util.spec_from_file_location('preflight_bea', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def concordance_sheet(entries: list[tuple]) -> list[list]:
    sheet = [list(row) for row in CONCORDANCE.header_rows]
    for code, naics in entries:
        row = [None] * (CONCORDANCE.naics_column + 1)
        row[CONCORDANCE.code_column] = code
        row[CONCORDANCE.code_column + 1] = None if code is None else f'Title of {code}'
        row[CONCORDANCE.naics_column] = naics
        sheet.append(row)
    return sheet


def known_rows(layout=USE, *, cells=None, extra=None, commodities=None, industries=None):
    return use_sheet(commodities or COMMODITIES, industries or INDUSTRIES,
                     CELLS if cells is None else cells, extra or {}, layout)


def book_bytes(scratch: Path, sheets: dict, name: str = 'book.xlsx') -> bytes:
    scratch.mkdir(parents=True, exist_ok=True)
    write_workbook(scratch / name, sheets)
    return (scratch / name).read_bytes()


def stage(env: Env, use_rows=None, entries=ENTRIES, *, concordance_rows=None, members=None,
          use_book=None):
    '''Import a ZIP that holds the Use workbook, and the concordance workbook.'''
    env.scratch.mkdir(parents=True, exist_ok=True)
    body = use_book or book_bytes(env.scratch, {
        USE.sheet: known_rows() if use_rows is None else use_rows}, 'use-book.xlsx')
    archive = env.scratch / 'original.zip'
    write_zip(archive, {MEMBER: body, **(members or {})})
    bea_io_raw.import_file(env.data_dir, 'use-detail', archive, snapshot=SNAPSHOT)
    original = env.scratch / 'original.xlsx'
    write_workbook(original, {CONCORDANCE.sheet: (
        concordance_sheet(entries) if concordance_rows is None else concordance_rows)})
    bea_io_raw.import_file(env.data_dir, 'concordance', original, snapshot=SNAPSHOT)


class Report(dict):
    '''A parsed report that keeps the one line the script printed.'''

    text = ''


def invoke(script, capsys, env, command, *argv, expect=0, snapshot=SNAPSHOT):
    status = script.main([command, '--data-dir', str(env.data_dir),
                          '--snapshot', snapshot.isoformat(), *map(str, argv)])
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert len(lines) == 1 and captured.err == '', captured
    report = Report(json.loads(lines[0]))
    report.text = lines[0]
    assert lines[0] == json.dumps(json.loads(lines[0]), sort_keys=True)
    assert status == expect, lines[0]
    return report


def write_layout(env: Env, layout=LAYOUT, name: str = 'layout.json') -> Path:
    env.scratch.mkdir(parents=True, exist_ok=True)
    file = env.scratch / name
    file.write_text(json.dumps(bea_io_layout.layout_json(layout)))
    return file


def run_measure(script, capsys, env, layout=LAYOUT, *, layout_file=None, run=None, pin=None,
                **options):
    return invoke(script, capsys, env, 'measure', '--layout',
                  layout_file or write_layout(env, layout), '--codes-run', run or env.run,
                  '--codes-outputs-sha256', pin or env.pin, **options)


def staged_measure(script, capsys, env, use_rows=None, entries=ENTRIES, layout=LAYOUT, *,
                   concordance_rows=None, **options):
    stage(env, use_rows, entries, concordance_rows=concordance_rows)
    return run_measure(script, capsys, env, layout, **options)


def draft_use_arguments(**changes):
    values = {'code-row': USE.code_row, 'title-row': USE.title_row,
              'code-column': USE.code_column, 'title-column': USE.title_column,
              'first-row': USE.first_row, 'first-column': USE.first_column, **changes}
    return ['--kind', 'use-detail', '--member', MEMBER, '--sheet', USE.sheet,
            *(item for key, value in values.items() if value is not None
              for item in (f'--{key}', value))]


def draft_concordance_arguments(**changes):
    values = {'code-column': CONCORDANCE.code_column, 'naics-column': CONCORDANCE.naics_column,
              'first-row': CONCORDANCE.first_row, **changes}
    return ['--kind', 'concordance', '--sheet', CONCORDANCE.sheet,
            *(item for key, value in values.items() if value is not None
              for item in (f'--{key}', value))]


def stops_of(report) -> list[str]:
    return [stop['reason'] for stop in report['stops']]


def grid(commodities: int, industries: int, missing=(), extra=None):
    '''A table of commodities C00.. and industries I00.. and a concordance for each of them.

    Every code but those in `missing` lists the member 111110. A code in `missing` is listed
    with `n.a.`, and `('absent', code)` leaves the code out of the concordance.
    '''
    commodity = {f'C{index:02d}': f'Commodity {index}' for index in range(commodities)}
    industry = {f'I{index:02d}': f'Industry {index}' for index in range(industries)}
    industry_codes = list(industry)
    cells = {(code, industry_codes[index % industries]): index + 1
             for index, code in enumerate(commodity)}
    entries = []
    for code in [*commodity, *industry]:
        if ('absent', code) in missing:
            continue
        entries.append((code, 'n.a.' if code in missing else '111110'))
    rows = use_sheet(commodity, industry, cells, extra or {}, USE)
    return rows, entries


# inspect


def test_inspect_lists_zip_members_and_sheets(script, capsys, home):
    book = book_bytes(home.scratch, {USE.sheet: known_rows(), 'Other': [['a', 'b'], ['c']]})
    second = book_bytes(home.scratch, {'Only': [['x']]}, 'second.xlsx')
    members = {'notes.txt': b'hello', 'folder/': b'', 'folder/Second.xlsx': second,
               'bad.xlsx': b'not a workbook', 'UPPER.XLSX': second}
    stage(home, use_book=book, members=members)
    report = invoke(script, capsys, home, 'inspect')
    assert sorted(report) == ['files', 'snapshot']
    assert report['snapshot'] == '2025-06-01'
    assert sorted(report['files']) == ['concordance', 'use-detail']
    archive = home.data_dir / 'raw/bea/input-output/2025-06-01/AllTablesIO.zip'
    entry = report['files']['use-detail']
    assert entry['path'] == 'raw/bea/input-output/2025-06-01/AllTablesIO.zip'
    assert entry['size'] == archive.stat().st_size
    assert entry['sha256'] == manifest.sha256_file(archive)
    assert entry['members'] == [
        {'name': MEMBER, 'size': len(book),
         'sheets': [{'name': 'Use', 'rows': 12, 'columns': 7},
                    {'name': 'Other', 'rows': 2, 'columns': 2}]},
        {'name': 'notes.txt', 'size': 5},
        {'name': 'folder/Second.xlsx', 'size': len(second),
         'sheets': [{'name': 'Only', 'rows': 1, 'columns': 1}]},
        {'name': 'bad.xlsx', 'size': 14, 'sheets': None},
        {'name': 'UPPER.XLSX', 'size': len(second),
         'sheets': [{'name': 'Only', 'rows': 1, 'columns': 1}]},
    ]
    assert 'sheets' not in entry
    assert str(home.data_dir) not in report.text


def test_inspect_lists_the_sheets_of_a_plain_workbook_and_no_members(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'inspect')
    concordance = report['files']['concordance']
    file = home.data_dir / 'raw/bea/input-output/2025-06-01' / (
        bea_io_raw.REGISTRY['concordance'].file_name)
    assert concordance == {
        'path': file.relative_to(home.data_dir).as_posix(), 'size': file.stat().st_size,
        'sha256': manifest.sha256_file(file),
        'sheets': [{'name': 'NAICS Codes', 'rows': 9, 'columns': 7}]}


def test_inspect_refuses_a_use_archive_that_is_not_a_zip(script, capsys, home):
    home.scratch.mkdir(parents=True)
    garbage = home.scratch / 'garbage.zip'
    garbage.write_bytes(b'this is not a ZIP archive')
    bea_io_raw.import_file(home.data_dir, 'use-detail', garbage, snapshot=SNAPSHOT)
    original = home.scratch / 'original.xlsx'
    write_workbook(original, {'S': [['x']]})
    bea_io_raw.import_file(home.data_dir, 'concordance', original, snapshot=SNAPSHOT)
    report = invoke(script, capsys, home, 'inspect', expect=2)
    assert report == {'ok': False, 'reason': 'raw file is not a readable ZIP archive'}


def test_inspect_refuses_a_raw_file_that_changed_after_it_was_recorded(script, capsys, home):
    stage(home)
    file = home.data_dir / 'raw/bea/input-output/2025-06-01' / (
        bea_io_raw.REGISTRY['concordance'].file_name)
    file.write_bytes(b'not a workbook')
    report = invoke(script, capsys, home, 'inspect', expect=2)
    assert report == {'ok': False, 'reason': 'raw files cannot be selected'}


# rows


def test_rows_prints_the_requested_rows_as_strings_and_nulls(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'rows', '--kind', 'use-detail', '--member', MEMBER,
                    '--sheet', 'Use', '--start', 3, '--stop', 6)
    assert report == {
        'kind': 'use-detail', 'member': MEMBER, 'sheet': 'Use', 'start': 3, 'stop': 6,
        'height': 12,
        'rows': [
            [None, None, '111CA', '2122A0', 'S00102', 'T001', 'F01000'],
            [None, None, 'Farm industry', 'Iron mining', 'Scrap industry', 'Line T001',
             'Line F01000'],
            ['111CA', 'Farms', '30', '-2.5', None, '27.5', None]]}


def test_rows_starts_at_row_zero(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'rows', '--kind', 'use-detail', '--member', MEMBER,
                    '--sheet', 'Use', '--start', 0, '--stop', 1)
    assert report['start'] == 0 and report['stop'] == 1
    assert report['rows'] == [['The use of commodities by industries, synthetic'] + [None] * 6]


def test_rows_stops_at_the_end_of_the_sheet(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'rows', '--kind', 'concordance', '--sheet',
                    'NAICS Codes', '--start', 7, '--stop', 50)
    assert report['start'] == 7 and report['stop'] == report['height'] == 9
    assert [row[CONCORDANCE.code_column] for row in report['rows']] == ['F01000', '3399A0']
    assert report['member'] is None


BAD = 'bad arguments'
UNREADABLE = 'sheet cannot be read'


@pytest.mark.parametrize('arguments, reason', [
    (['--kind', 'use-detail', '--sheet', 'Use', '--start', 0, '--stop', 2], BAD),
    (['--kind', 'use-detail', '--member', 'Missing.xlsx', '--sheet', 'Use', '--start', 0,
      '--stop', 2], UNREADABLE),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Nope', '--start', 0,
      '--stop', 2], UNREADABLE),
    (['--kind', 'concordance', '--member', MEMBER, '--sheet', 'NAICS Codes', '--start', 0,
      '--stop', 2], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--start', -1,
      '--stop', 2], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--start', 4,
      '--stop', 4], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--start', 5,
      '--stop', 4], BAD),
    (['--kind', 'other', '--sheet', 'Use', '--start', 0, '--stop', 2], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--start', 'one',
      '--stop', 2], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--start', 0], BAD),
])
def test_rows_refuses_bad_arguments_and_unreadable_sheets(
        arguments, reason, script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'rows', *arguments, expect=2)
    assert report == {'ok': False, 'reason': reason}


# draft


def test_draft_copies_header_rows_and_lists_every_code(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert sorted(report) == ['column_codes', 'kind', 'row_codes', 'to_fill', 'use']
    assert report['kind'] == 'use-detail'
    assert report['to_fill'] == sorted(USE_FLAGS)
    assert report['use'] == {
        'member': MEMBER, 'sheet': 'Use',
        'header_rows': [['The use of commodities by industries, synthetic'],
                        ['Millions of dollars, not BEA data'], []],
        'code_row': 3, 'title_row': 4, 'code_column': 0, 'title_column': 1, 'first_row': 5,
        'first_column': 2, 'row_roles': {}, 'column_roles': {},
        'intermediate_total_row': '', 'intermediate_total_column': '', 'zero_marker': None,
        'footer': [['Note. Synthetic cells for the Stage 15 tests.']]}
    assert report['row_codes'] == [
        ['111CA', 'Farms'], ['2122A0', 'Iron ore'], ['2122B0', 'Copper ore'],
        ['T005', 'Line T005'], ['V00100', 'Line V00100']]
    assert report['column_codes'] == [
        ['111CA', 'Farm industry'], ['2122A0', 'Iron mining'], ['S00102', 'Scrap industry'],
        ['T001', 'Line T001'], ['F01000', 'Line F01000']]
    assert str(home.data_dir) not in report.text


def filled_use(draft: dict) -> dict:
    return {**draft['use'], 'row_roles': dict(USE.row_roles),
            'column_roles': dict(USE.column_roles),
            'intermediate_total_row': USE.intermediate_total_row,
            'intermediate_total_column': USE.intermediate_total_column,
            'zero_marker': USE.zero_marker}


def filled_concordance(draft: dict) -> dict:
    return {**draft['concordance'], 'separators': list(CONCORDANCE.separators),
            'partial_marker': CONCORDANCE.partial_marker,
            'no_member': list(CONCORDANCE.no_member),
            'continuation': CONCORDANCE.continuation}


def drafted_layout(script, capsys, home) -> dict:
    use = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    concordance = invoke(script, capsys, home, 'draft', *draft_concordance_arguments())
    return {'version': 'bea-io-layout-v1', 'use': filled_use(use),
            'concordance': filled_concordance(concordance)}


def test_a_draft_filled_in_is_a_layout_that_the_scans_accept(script, capsys, env):
    stage(env)
    document = drafted_layout(script, capsys, env)
    assert bea_io_layout.parse_layout(document) == LAYOUT
    file = env.scratch / 'filled.json'
    file.write_text(json.dumps(document))
    report = run_measure(script, capsys, env, layout_file=file)
    assert report['use']['problems']['header_rows_differ'] == 0
    assert report['use']['problems']['footer_differs'] == 0
    assert report['concordance']['problems']['header_rows_differ'] == 0
    assert report['ok'] is True and report['stops'] == []


def test_a_draft_is_refused_by_parse_layout_until_it_is_filled(script, capsys, home):
    stage(home)
    use = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    concordance = invoke(script, capsys, home, 'draft', *draft_concordance_arguments())
    fixed = bea_io_layout.layout_json(LAYOUT)
    with pytest.raises(ValueError):
        bea_io_layout.parse_layout({**fixed, 'use': use['use']})
    with pytest.raises(ValueError):
        bea_io_layout.parse_layout({**fixed, 'concordance': concordance['concordance']})
    # Every field that it leaves blank is needed: one blank field alone is refused.
    for name in USE_FLAGS:
        partial = {**filled_use(use), name: use['use'][name]}
        with pytest.raises(ValueError):
            bea_io_layout.parse_layout({**fixed, 'use': partial})
    partial = {**filled_concordance(concordance),
               'separators': concordance['concordance']['separators']}
    with pytest.raises(ValueError):
        bea_io_layout.parse_layout({**fixed, 'concordance': partial})


def test_draft_concordance_copies_the_header_rows(script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'draft', *draft_concordance_arguments())
    assert sorted(report) == ['concordance', 'kind', 'to_fill']
    assert report['kind'] == 'concordance'
    assert report['to_fill'] == sorted(CONCORDANCE_FLAGS)
    assert report['concordance'] == {
        'member': None, 'sheet': 'NAICS Codes',
        'header_rows': [['BEA codes and the NAICS concordance, synthetic'], [],
                        ['Sector', 'Summary', 'U.Summary', 'Detail', 'Title', 'Notes',
                         'Related 2017 NAICS Codes']],
        'code_column': 3, 'naics_column': 6, 'first_row': 3, 'separators': [],
        'partial_marker': None, 'no_member': [], 'continuation': False}


def test_draft_exposes_blank_coded_trailing_titles_for_source_registration(script, capsys, home):
    rows = known_rows()
    rows[USE.title_row].extend(['Final uses', 'Commodity output'])
    rows[USE.first_row].extend([15, 42.5])
    stage(home, rows)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert 'trailing_totals' in report['to_fill']
    assert report['use']['trailing_totals'] == [
        {'position': 7, 'source_code': None, 'title': 'Final uses', 'code': '', 'provenance': []},
        {'position': 8, 'source_code': None, 'title': 'Commodity output',
         'code': '', 'provenance': []}]


def test_draft_shows_repeated_detail_codes_and_the_exact_observed_footer(script, capsys, home):
    rows = concordance_sheet([('A', '111110'), ('A', '111120'), ('B', '531')])
    rows.extend([['First note'], ['Second note']])
    stage(home, concordance_rows=rows)
    report = invoke(script, capsys, home, 'draft', *draft_concordance_arguments())
    assert report['consecutive_repeated_codes'] == ['A']
    assert report['concordance']['group_through_column'] is None
    assert report['concordance']['footer'] == [['First note'], ['Second note']]
    assert {'group_through_column', 'footer'} <= set(report['to_fill'])


def test_draft_trims_header_rows_and_drops_empty_footer_rows(script, capsys, env):
    rows = known_rows()
    rows[0] = ['The use of commodities by industries, synthetic', '', None, '  ']
    rows[1] = ['Millions of dollars, not BEA data', None]
    rows.extend([[], ['Second note', ''], [None, ''], ['Third note']])
    stage(env, rows)
    draft = invoke(script, capsys, env, 'draft', *draft_use_arguments())
    assert draft['use']['header_rows'] == [
        ['The use of commodities by industries, synthetic', '', None, '  '],
        ['Millions of dollars, not BEA data'], []]
    assert draft['use']['footer'] == [['Note. Synthetic cells for the Stage 15 tests.'],
                                      ['Second note'], ['Third note']]
    document = drafted_layout(script, capsys, env)
    file = env.scratch / 'filled.json'
    file.write_text(json.dumps(document))
    report = run_measure(script, capsys, env, layout_file=file)
    assert report['use']['problems']['header_rows_differ'] == 0
    assert report['use']['problems']['footer_differs'] == 0


@pytest.mark.parametrize('empty', [None, ''])
def test_draft_ends_the_block_at_the_first_empty_code_and_copies_the_rest_to_the_footer(
        empty, script, capsys, home):
    rows = known_rows()
    rows[USE.first_row + 2][USE.code_column] = empty
    rows[USE.code_row][USE.first_column + 3] = empty
    stage(home, rows)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert [code for code, _ in report['row_codes']] == ['111CA', '2122A0']
    assert [code for code, _ in report['column_codes']] == ['111CA', '2122A0', 'S00102']
    assert report['use']['footer'][:3] == [
        [empty, 'Copper ore', None, None, '12.5', '12.5'],
        ['T005', 'Line T005', '30', '4.5', '12.5', '47'],
        ['V00100', 'Line V00100']]
    assert report['use']['footer'][-1] == ['Note. Synthetic cells for the Stage 15 tests.']


def test_draft_finds_no_rows_when_the_first_row_code_is_empty(script, capsys, home):
    rows = known_rows()
    rows[USE.first_row][USE.code_column] = None
    stage(home, rows)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert report['row_codes'] == []
    assert len(report['column_codes']) == 5
    assert report['use']['footer'][0] == [None, 'Farms', '30', '-2.5', None, '27.5']
    assert len(report['use']['footer']) == 6


def test_draft_finds_no_columns_when_the_first_column_code_is_empty(script, capsys, home):
    rows = known_rows()
    rows[USE.code_row][USE.first_column] = None
    stage(home, rows)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert report['column_codes'] == []
    assert len(report['row_codes']) == 5


def test_draft_gives_a_null_for_an_empty_title_cell(script, capsys, home):
    rows = known_rows()
    rows[USE.first_row][USE.title_column] = None
    rows[USE.title_row][USE.first_column + 1] = None
    stage(home, rows)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments())
    assert report['row_codes'][0] == ['111CA', None]
    assert report['column_codes'][1] == ['2122A0', None]


POSITIONS = 'positions cannot form a layout'


@pytest.mark.parametrize('change, reason', [
    ({'code-row': 4}, POSITIONS),
    ({'title-row': 3}, POSITIONS),
    ({'first-row': 4}, POSITIONS),
    ({'first-row': 3}, POSITIONS),
    ({'code-column': 1}, POSITIONS),
    ({'title-column': 2}, POSITIONS),
    ({'first-column': 1}, POSITIONS),
    ({'first-row': 12}, 'first row is below the sheet'),
    ({'first-row': 40}, 'first row is below the sheet'),
    ({'code-row': None}, BAD),
    ({'first-column': None}, BAD),
    ({'code-row': -1}, POSITIONS),
])
def test_draft_refuses_unusable_positions(change, reason, script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'draft', *draft_use_arguments(**change), expect=2)
    assert report == {'ok': False, 'reason': reason}


@pytest.mark.parametrize('arguments, reason', [
    (['--kind', 'use-detail', '--sheet', 'Use', '--code-row', 3, '--title-row', 4,
      '--code-column', 0, '--title-column', 1, '--first-row', 5, '--first-column', 2], BAD),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Nope', '--code-row', 3,
      '--title-row', 4, '--code-column', 0, '--title-column', 1, '--first-row', 5,
      '--first-column', 2], UNREADABLE),
    (['--kind', 'use-detail', '--member', '', '--sheet', 'Use', '--code-row', 3,
      '--title-row', 4, '--code-column', 0, '--title-column', 1, '--first-row', 5,
      '--first-column', 2], POSITIONS),
    (['--kind', 'use-detail', '--member', MEMBER, '--sheet', 'Use', '--code-row', 3,
      '--title-row', 4, '--code-column', 0, '--title-column', 1, '--first-row', 5,
      '--first-column', 2, '--naics-column', 6], BAD),
    (['--kind', 'concordance', '--sheet', 'NAICS Codes', '--code-column', 3,
      '--first-row', 3], BAD),
    (['--kind', 'concordance', '--sheet', 'NAICS Codes', '--code-column', 3,
      '--naics-column', 6, '--first-row', 3, '--code-row', 1], BAD),
    (['--kind', 'concordance', '--member', MEMBER, '--sheet', 'NAICS Codes',
      '--code-column', 3, '--naics-column', 6, '--first-row', 3], BAD),
    (['--kind', 'concordance', '--sheet', 'NAICS Codes', '--code-column', 3,
      '--naics-column', 3, '--first-row', 3], POSITIONS),
    (['--kind', 'concordance', '--sheet', 'NAICS Codes', '--code-column', 3,
      '--naics-column', 6, '--first-row', 9], 'first row is below the sheet'),
])
def test_draft_refuses_other_bad_arguments(arguments, reason, script, capsys, home):
    stage(home)
    report = invoke(script, capsys, home, 'draft', *arguments, expect=2)
    assert report == {'ok': False, 'reason': reason}


# measure


def test_measure_counts_a_small_known_table(script, capsys, env):
    report = staged_measure(script, capsys, env)
    assert report['use']['industry_codes'] == ['111CA', '2122A0', 'S00102']
    assert report['use']['negative_cells'] == 1
    assert report['concordance']['shared_naics'] == {'212221': ['2122A0', '2122B0']}
    assert report['ok'] is True


def test_measure_reads_the_grouped_layout_with_source_blank_trailing_totals(script, capsys, env):
    layout = bea_io_layout.parse_layout(grouped_layout_value(LAYOUT))
    rows = known_rows(layout.use, extra={('111CA', 'T004'): 21, ('111CA', 'T007'): 48.5})
    concordance = concordance_sheet([('111CA', '111110'), ('111CA', '111120*'),
                                     ('2122A0', '212221'), ('2122B0', '212221'),
                                     ('S00102', 'n.a.')])
    concordance.extend([list(note) for note in layout.concordance.footer])
    report = staged_measure(script, capsys, env, rows, layout=layout, concordance_rows=concordance)
    assert report['stops'] == []
    assert report['use']['total_column_codes'] == ['T001', 'T004', 'T007']
    assert report['use']['industry_codes'] == list(INDUSTRIES)
    assert report['concordance']['shared_naics'] == {'212221': ['2122A0', '2122B0']}
    assert report['concordance']['partial_marker_codes'] == ['111CA']


def test_measure_lists_the_use_table_codes_and_cell_forms(script, capsys, env):
    report = staged_measure(script, capsys, env)
    use = report['use']
    assert use['sheet'] == 'Use' and use['member'] == MEMBER
    assert use['header_rows'] == [['The use of commodities by industries, synthetic'],
                                  ['Millions of dollars, not BEA data'], []]
    assert use['commodity_codes'] == ['111CA', '2122A0', '2122B0']
    assert use['final_demand_codes'] == ['F01000']
    assert use['value_added_codes'] == ['V00100']
    assert use['total_row_codes'] == ['T005']
    assert use['total_column_codes'] == ['T001']
    assert use['cell_forms'] == {'number': 11, 'zero_marker': 0, 'empty': 14, 'unknown': 0}
    assert use['zero_forms'] == {'': 14}
    assert use['unknown_texts'] == {}
    assert use['negative_cells'] == 1
    assert use['negative_cells_outside_interior'] == 0
    assert use['problems'] == {
        'header_rows_differ': 0, 'footer_differs': 0, 'cells_right_of_block': 0,
        'duplicate_codes': 0, 'missing_registered_codes': 0, 'blank_code_inside_block': 0,
        'unreadable_cells': 0}
    assert str(env.data_dir) not in report.text


def test_measure_counts_negative_cells_outside_the_interior_apart(script, capsys, env):
    rows = known_rows(extra={('V00100', '111CA'): -4, ('2122A0', 'F01000'): -1})
    report = staged_measure(script, capsys, env, rows)
    assert report['use']['negative_cells'] == 1
    assert report['use']['negative_cells_outside_interior'] == 2


def test_measure_reports_the_gaps_of_each_axis(script, capsys, env):
    rows = known_rows(extra={('2122A0', 'T001'): Stored('7.4'), ('2122B0', 'T001'): Stored('9.5')})
    report = staged_measure(script, capsys, env, rows, expect=1)
    gaps = report['use']['gaps']
    assert gaps['commodity'] == {
        'largest': {'code': '2122B0', 'gap': '-3', 'cells': 1, 'total': '9.5'},
        'by_ceiling': {'0': 1, '1': 1, '3': 1}, 'unknown': 0,
        'outside_bound': {'count': 1, 'first': [
            {'code': '2122B0', 'gap': '-3', 'cells': 1, 'total': '9.5'}]},
        'outside_nonzero_bound': {'count': 1, 'lines': [
            {'code': '2122B0', 'gap': '-3', 'nonzero_cells': 1, 'numeric_cells': 1,
             'total': '9.5', 'component_sum': '12.5'}]}}
    assert gaps['industry'] == {
        'largest': {'code': '111CA', 'gap': '0', 'cells': 1, 'total': '30.0'},
        'by_ceiling': {'0': 3}, 'unknown': 0, 'outside_bound': {'count': 0, 'first': []},
        'outside_nonzero_bound': {'count': 0, 'lines': []}}
    assert stops_of(report) == ['line_outside_gap_bound']
    assert report['stops'][0]['count'] == 1


def test_measure_rounds_each_gap_up_to_its_ceiling(script, capsys, env):
    shifted = {'111CA': '27.50000001', '2122A0': '8', '2122B0': '12.4'}
    extra = {(code, 'T001'): Stored(total) for code, total in shifted.items()}
    report = staged_measure(script, capsys, env, known_rows(extra=extra))
    # gaps 0.00000001, 1 and -0.1: ceilings 1, 1 and 1
    assert report['use']['gaps']['commodity']['by_ceiling'] == {'1': 3}
    assert report['use']['gaps']['commodity']['largest']['code'] == '2122A0'
    assert report['use']['gaps']['commodity']['largest']['gap'] == '1'
    assert report['use']['gaps']['commodity']['outside_bound']['count'] == 0


def test_measure_keeps_the_first_line_of_equal_gaps_and_the_first_twenty_outside(
        script, capsys, env):
    extra = {(f'C{index:02d}', 'T001'): Stored('1000') for index in range(25)}
    rows, entries = grid(25, 25, extra=extra)
    report = staged_measure(script, capsys, env, rows, entries, expect=1)
    commodity = report['use']['gaps']['commodity']
    assert commodity['outside_bound']['count'] == 25
    assert [line['code'] for line in commodity['outside_bound']['first']] == [
        f'C{index:02d}' for index in range(20)]
    assert commodity['outside_nonzero_bound']['count'] == 25
    assert [line['code'] for line in commodity['outside_nonzero_bound']['lines']] == [
        f'C{index:02d}' for index in range(25)]
    assert commodity['largest']['code'] == 'C00'
    assert commodity['largest']['gap'] == '999'
    assert report['use']['gaps']['industry']['outside_bound'] == {'count': 0, 'first': []}


def test_measure_counts_unknown_totals_as_unknown_gaps(script, capsys, env):
    rows = known_rows(cells={**CELLS, ('111CA', '2122A0'): '(D)'})
    report = staged_measure(script, capsys, env, rows, expect=1)
    use = report['use']
    assert use['unknown_texts'] == {'(D)': 1}
    assert use['cell_forms'] == {'number': 10, 'zero_marker': 0, 'empty': 14, 'unknown': 1}
    assert use['gaps']['commodity']['unknown'] == 1
    assert use['gaps']['industry']['unknown'] == 1
    assert use['gaps']['commodity']['by_ceiling'] == {'0': 2}
    assert use['gaps']['commodity']['outside_bound']['count'] == 1
    assert use['gaps']['commodity']['outside_bound']['first'] == [
        {'code': '111CA', 'gap': None, 'cells': 1, 'total': '30.0'}]
    assert use['gaps']['commodity']['outside_nonzero_bound'] == {'count': 0, 'lines': []}
    assert stops_of(report) == ['line_outside_gap_bound', 'unknown_cell_text']
    assert [stop['count'] for stop in report['stops']] == [2, 1]


def test_measure_counts_each_occurrence_of_an_unknown_cell_text(script, capsys, env):
    rows = known_rows(cells={**CELLS, ('111CA', '2122A0'): '(D)', ('2122A0', '2122A0'): '(D)',
                             ('2122B0', 'S00102'): '(X)'})
    report = staged_measure(script, capsys, env, rows, expect=1)
    assert report['use']['unknown_texts'] == {'(D)': 2, '(X)': 1}
    stop = [item for item in report['stops'] if item['reason'] == 'unknown_cell_text']
    assert stop == [{'reason': 'unknown_cell_text', 'count': 3}]


@pytest.mark.parametrize('unreadable', [
    ERROR, RawCell('', '<f>1</f>'), RawCell('', '<f>1</f><v/>'),
])
def test_measure_excludes_unreadable_excel_cells_from_blanks_and_rounding(
        script, capsys, env, unreadable):
    rows = known_rows(extra={('111CA', 'S00102'): unreadable})
    # The registry indexes the used range, while worksheet XML records absolute addresses.
    shifted = [[], [], *[[None, None, *row] for row in rows]]
    report = staged_measure(script, capsys, env, shifted, expect=1)
    use = report['use']
    assert stops_of(report) == ['line_outside_gap_bound', 'use_unreadable_cells']
    assert use['zero_forms'] == {'': 13}
    assert use['cell_forms'] == {'number': 11, 'zero_marker': 0, 'empty': 13, 'unknown': 1}
    assert use['interior_cell_forms'] == {
        'positive': 3, 'negative': 1, 'empty': 4, 'numeric_zero': 0, 'zero_marker': 0,
        'unknown': 1}
    assert use['gaps']['commodity']['unknown'] == use['gaps']['industry']['unknown'] == 1
    assert use['unknown_texts'] == {}


def test_measure_reads_the_concordance(script, capsys, env):
    report = staged_measure(script, capsys, env)
    concordance = report['concordance']
    assert concordance['sheet'] == 'NAICS Codes' and concordance['member'] is None
    assert concordance['header_rows'] == [['BEA codes and the NAICS concordance, synthetic'], [],
                                          ['Sector', 'Summary', 'U.Summary', 'Detail', 'Title',
                                           'Notes', 'Related 2017 NAICS Codes']]
    assert concordance['naics_column_header'] == ['Related 2017 NAICS Codes']
    assert concordance['detail_codes'] == ['111CA', '2122A0', '2122B0', '3399A0', 'F01000',
                                           'S00102']
    assert concordance['naics_codes_by_digits'] == {'4': 1, '6': 5}
    assert concordance['partial_marker_codes'] == ['111CA', '2122B0']
    assert concordance['no_member_codes'] == [['F01000', None], ['S00102', 'Scrap industry']]
    assert concordance['shared_naics'] == {'212221': ['2122A0', '2122B0']}
    assert concordance['unknown_tokens'] == {}
    assert concordance['not_in_nodes_2017'] == []
    assert concordance['problems'] == {
        'header_rows_differ': 0, 'repeated_codes': 0, 'unexplained_rows': 0,
        'blank_naics_cells': 0, 'unreadable_cells': 0}


def test_measure_lists_only_the_nonempty_cells_of_the_naics_column_header(script, capsys, env):
    sheet = concordance_sheet(ENTRIES)
    sheet[0] = [None] * 6 + ['', 'Next column']
    sheet[1] = [None] * 6 + ['Second heading']
    report = staged_measure(script, capsys, env, concordance_rows=sheet, expect=1)
    assert report['concordance']['naics_column_header'] == [
        'Second heading', 'Related 2017 NAICS Codes']
    assert report['concordance']['header_rows'][0] == [None] * 6 + ['', 'Next column']


def test_measure_counts_the_naics_digits_of_distinct_codes_without_the_marker(
        script, capsys, env):
    entries = [('111CA', '1111*, 11111, 111110, 111110*'), ('2122A0', '111110, 21, 2122'),
               ('2122B0', '212, 212*')]
    report = staged_measure(script, capsys, env, entries=entries)
    concordance = report['concordance']
    assert concordance['naics_codes_by_digits'] == {'2': 1, '3': 1, '4': 2, '5': 1, '6': 1}
    assert concordance['partial_marker_codes'] == ['111CA', '2122B0']
    assert concordance['shared_naics'] == {'111110': ['111CA', '2122A0']}


def test_measure_shares_a_code_once_per_bea_code_not_per_token(script, capsys, env):
    entries = [('111CA', '111110, 111110*'), ('2122A0', '111120'), ('2122B0', '111120*'),
               ('S00102', '111130')]
    report = staged_measure(script, capsys, env, entries=entries)
    assert report['concordance']['shared_naics'] == {'111120': ['2122A0', '2122B0']}


def test_measure_with_no_partial_marker_lists_no_partial_codes(script, capsys, env):
    layout = replace(LAYOUT, concordance=replace(CONCORDANCE, partial_marker=None))
    entries = [('111CA', '111110'), ('2122A0', '111120*')]
    report = staged_measure(script, capsys, env, entries=entries, layout=layout, expect=1)
    assert report['concordance']['partial_marker_codes'] == []
    assert report['concordance']['unknown_tokens'] == {'111120*': 1}
    assert report['concordance']['naics_codes_by_digits'] == {'6': 1}
    assert stops_of(report) == ['unknown_token_form']


def test_measure_gives_a_dual_role_code_its_commodity_title(script, capsys, env):
    rows = use_sheet({'AAA': 'Comm A'}, {'AAA': 'Ind A', 'BBB': 'Ind B'},
                     {('AAA', 'AAA'): 1, ('AAA', 'BBB'): 2}, {}, USE)
    entries = [('AAA', 'n.a.'), ('BBB', 'n.a.')]
    report = staged_measure(script, capsys, env, rows, entries)
    assert report['concordance']['no_member_codes'] == [['AAA', 'Comm A'], ['BBB', 'Ind B']]


def test_measure_compares_the_use_codes_with_the_concordance(script, capsys, env):
    report = staged_measure(script, capsys, env)
    assert report['cross'] == {
        'use_codes_not_in_concordance': [],
        'registered_codes_not_in_concordance': ['T001', 'T005', 'V00100'],
        'concordance_codes_not_in_use': ['3399A0'],
        'use_code_count': 4, 'no_member_use_codes': 1, 'no_member_share': 0.25}


def test_measure_counts_a_use_code_that_the_concordance_omits_as_no_member(script, capsys, env):
    entries = [('111CA', '111110'), ('2122A0', '212221')]
    report = staged_measure(script, capsys, env, entries=entries)
    assert report['cross']['use_codes_not_in_concordance'] == ['2122B0', 'S00102']
    assert report['cross']['concordance_codes_not_in_use'] == []
    assert report['cross']['registered_codes_not_in_concordance'] == [
        'F01000', 'T001', 'T005', 'V00100']
    assert report['cross']['no_member_use_codes'] == 2
    assert report['cross']['no_member_share'] == 0.5
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]
    assert report['asks'][0] == {'reason': SHARE_ASK, 'no_member': 2, 'use_codes': 4}


def test_measure_reports_its_inputs_and_writes_nothing(script, capsys, env):
    stage(env)
    layout_file = write_layout(env)
    before = sorted(path.relative_to(env.data_dir).as_posix()
                    for path in env.data_dir.rglob('*'))
    sizes = {path: path.stat().st_size for path in env.data_dir.rglob('*') if path.is_file()}
    report = run_measure(script, capsys, env, layout_file=layout_file)
    after = sorted(path.relative_to(env.data_dir).as_posix() for path in env.data_dir.rglob('*'))
    assert before == after
    assert sizes == {path: path.stat().st_size for path in env.data_dir.rglob('*')
                     if path.is_file()}
    raw = env.data_dir / 'raw/bea/input-output/2025-06-01'
    concordance_name = bea_io_raw.REGISTRY['concordance'].file_name
    assert report['inputs'] == {
        'codes_outputs_sha256': env.pin, 'codes_run': env.run,
        'files': {
            'concordance': {
                'path': f'raw/bea/input-output/2025-06-01/{concordance_name}',
                'sha256': manifest.sha256_file(raw / concordance_name)},
            'use-detail': {
                'path': 'raw/bea/input-output/2025-06-01/AllTablesIO.zip',
                'sha256': manifest.sha256_file(raw / 'AllTablesIO.zip')}},
        'layout_sha256': manifest.sha256_file(layout_file),
        'snapshot': '2025-06-01'}
    assert sorted(report) == ['asks', 'concordance', 'cross', 'inputs', 'ok', 'stops', 'use']
    assert str(env.data_dir) not in report.text


def entries_with(**replaced):
    entries = dict(ENTRIES)
    entries.update(replaced)
    return list(entries.items())


@pytest.mark.parametrize('case, expected', [
    ('range_token', ['unknown_token_form']),
    ('not_a_2017_code', ['naics_not_in_nodes_2017']),
    ('gap_above_bound', ['line_outside_gap_bound']),
    ('unknown_text', ['line_outside_gap_bound', 'unknown_cell_text']),
    ('header_rows_differ', ['use_header_rows_differ']),
    ('footer_differs', ['use_footer_differs']),
    ('cells_right_of_block', ['use_cells_right_of_block']),
    ('duplicate_code', ['use_duplicate_codes']),
    ('missing_registered', ['use_missing_registered_codes']),
    ('blank_code_inside_block', ['use_blank_code_inside_block']),
    ('error_cell', ['line_outside_gap_bound', 'use_unreadable_cells']),
    ('concordance_header_differs', ['concordance_header_rows_differ']),
    ('concordance_repeated_code', ['concordance_repeated_codes']),
    ('concordance_unexplained_row', ['concordance_unexplained_rows']),
    ('concordance_error_cell', ['concordance_blank_naics_cells',
                                'concordance_unreadable_cells']),
    ('short_code_not_a_node', ['naics_not_in_nodes_2017']),
    ('sector_prefix', ['naics_not_in_nodes_2017']),
])
def test_measure_reports_each_stop_and_exits_1(case, expected, script, capsys, env):
    rows, entries = known_rows(), list(ENTRIES)
    concordance_rows = None
    layout = LAYOUT
    if case == 'range_token':
        entries = entries_with(**{'2122B0': '212221-212299'})
    elif case == 'not_a_2017_code':
        entries = entries_with(**{'2122B0': '999999'})
    elif case == 'gap_above_bound':
        rows = known_rows(extra={('111CA', 'T001'): Stored('1000')})
    elif case == 'unknown_text':
        rows = known_rows(cells={**CELLS, ('111CA', '2122A0'): '(D)'})
    elif case == 'header_rows_differ':
        rows[0] = ['A different title']
    elif case == 'footer_differs':
        rows[-1] = ['A different note']
    elif case == 'cells_right_of_block':
        rows[USE.first_row].append('stray')
    elif case == 'duplicate_code':
        rows.insert(USE.first_row + 5, list(rows[USE.first_row + 4]))
    elif case == 'missing_registered':
        rows[USE.first_row + 4][USE.code_column] = 'V00101'
    elif case == 'blank_code_inside_block':
        memo = [None, 'Memo', '5']
        rows.insert(USE.first_row + 5, memo)
        footer = (tuple(memo), *USE.footer)
        layout = replace(LAYOUT, use=replace(USE, footer=footer))
    elif case == 'error_cell':
        rows = known_rows(extra={('111CA', 'S00102'): ERROR})
    elif case == 'concordance_header_differs':
        concordance_rows = concordance_sheet(entries)
        concordance_rows[0] = ['Another title']
    elif case == 'concordance_repeated_code':
        entries = [*entries, ('2122A0', '212221')]
    elif case == 'concordance_unexplained_row':
        entries = [*entries, (None, '339992')]
    elif case == 'concordance_error_cell':
        concordance_rows = concordance_sheet(entries)
        concordance_rows[CONCORDANCE.first_row + 4][CONCORDANCE.naics_column] = ERROR
    elif case == 'short_code_not_a_node':
        entries = entries_with(**{'2122B0': '2122*, 21999'})
    elif case == 'sector_prefix':
        entries = entries_with(**{'2122B0': '31'})
    report = staged_measure(script, capsys, env, rows, entries, layout,
                            concordance_rows=concordance_rows, expect=1)
    assert stops_of(report) == expected
    assert report['ok'] is False


def test_measure_stop_counts_and_the_codes_that_are_not_2017_codes(script, capsys, env):
    entries = entries_with(**{'2122B0': '999999, 888888*, 212221', 'S00102': '999999'})
    report = staged_measure(script, capsys, env, entries=entries, expect=1)
    assert report['concordance']['not_in_nodes_2017'] == ['888888', '999999']
    assert report['stops'] == [{'reason': 'naics_not_in_nodes_2017', 'count': 2}]


def test_measure_counts_each_unknown_token_occurrence(script, capsys, env):
    entries = entries_with(**{'2122B0': '3-4, all, 212221', 'S00102': 'all'})
    report = staged_measure(script, capsys, env, entries=entries, expect=1)
    assert report['concordance']['unknown_tokens'] == {'3-4': 1, 'all': 2}
    assert report['stops'] == [{'reason': 'unknown_token_form', 'count': 3}]


def test_measure_lists_every_stop_of_a_table_with_several_defects(script, capsys, env):
    rows = known_rows(cells={**CELLS, ('111CA', '2122A0'): '(D)'})
    rows[0] = ['A different title']
    entries = entries_with(**{'2122B0': '212221-212299', 'S00102': '999999'})
    report = staged_measure(script, capsys, env, rows, entries, expect=1)
    assert stops_of(report) == ['line_outside_gap_bound', 'naics_not_in_nodes_2017',
                                'unknown_cell_text', 'unknown_token_form',
                                'use_header_rows_differ']


def test_measure_asks_above_five_percent_and_exits_0(script, capsys, env):
    report = staged_measure(script, capsys, env)
    assert report['ok'] is True and report['stops'] == []
    assert report['asks'] == [{'reason': SHARE_ASK, 'no_member': 1, 'use_codes': 4}]


@pytest.mark.parametrize('commodities, industries, missing, asked', [
    (10, 10, ['C00'], False),
    (10, 9, ['C00'], True),
    (10, 10, ['C00', 'I03'], True),
    (10, 10, [('absent', 'C00')], False),
    (10, 9, [('absent', 'C00')], True),
    (10, 10, [], False),
])
def test_measure_asks_only_above_five_percent_of_the_use_codes(
        commodities, industries, missing, asked, script, capsys, env):
    rows, entries = grid(commodities, industries, missing)
    report = staged_measure(script, capsys, env, rows, entries)
    assert report['ok'] is True
    assert [ask['reason'] for ask in report['asks']] == ([SHARE_ASK] if asked else [])
    assert report['cross']['use_code_count'] == commodities + industries


def test_measure_gives_no_share_for_a_table_with_no_commodity_or_industry(script, capsys, env):
    rows = use_sheet({}, {}, {}, {(USE.intermediate_total_row,
                                   USE.intermediate_total_column): None}, USE)
    report = staged_measure(script, capsys, env, rows, [('F01000', 'n.a.')])
    assert report['cross']['use_code_count'] == 0
    assert report['cross']['no_member_share'] is None
    assert report['ok'] is True and report['asks'] == []


def test_measure_reports_blank_and_printed_zero_without_repeating_the_owner_ask(
        script, capsys, env):
    rows = known_rows(extra={('2122B0', '2122A0'): 0})
    report = staged_measure(script, capsys, env, rows)
    assert report['use']['zero_forms'] == {'': 13, '0.0': 1}
    assert report['ok'] is True
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]
    assert report['use']['interior_cell_forms'] == {
        'positive': 3, 'negative': 1, 'empty': 4, 'numeric_zero': 1, 'zero_marker': 0,
        'unknown': 0}


def test_measure_records_both_screen_only_breaches_without_a_stop(script, capsys, env):
    cells = {('111CA', '111CA'): 30, ('111CA', '2122A0'): 0, ('111CA', 'S00102'): 0,
             ('2122A0', '111CA'): 0, ('2122B0', '111CA'): 0}
    rows = known_rows(cells=cells, extra={('111CA', 'T001'): 32, ('T005', '111CA'): 32})
    report = staged_measure(script, capsys, env, rows)
    assert report['ok'] and report['stops'] == []
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]
    for axis in ('commodity', 'industry'):
        gaps = report['use']['gaps'][axis]
        assert gaps['outside_bound'] == {'count': 0, 'first': []}
        assert gaps['outside_nonzero_bound'] == {'count': 1, 'lines': [
            {'code': '111CA', 'total': '32.0', 'component_sum': '30', 'gap': '2',
             'nonzero_cells': 1, 'numeric_cells': 3}]}


def test_measure_counts_a_negative_zero_as_its_own_zero_form(script, capsys, env):
    rows = known_rows(extra={('2122B0', '2122A0'): Stored('-0')})
    report = staged_measure(script, capsys, env, rows)
    assert report['use']['zero_forms'] == {'': 13, '-0.0': 1}
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]


@pytest.mark.parametrize('keep_blanks, expected_forms', [
    (True, {'': 12, '0.0': 1, '-0.0': 1}), (False, {'0.0': 13, '-0.0': 1}),
], ids=['with-blanks', 'without-blanks'])
def test_measure_preserves_both_numeric_zero_signs_without_an_ask(
        keep_blanks, expected_forms, script, capsys, env):
    rows = known_rows(extra={('2122B0', '2122A0'): Stored('-0'), ('111CA', 'S00102'): 0})
    if not keep_blanks:
        for row in rows[USE.first_row:]:
            row[USE.first_column:] = [0 if value is None else value
                                      for value in row[USE.first_column:]]
    report = staged_measure(script, capsys, env, rows)
    assert report['use']['zero_forms'] == expected_forms
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]


def test_measure_reads_a_nonempty_zero_marker(script, capsys, env):
    layout = replace(LAYOUT, use=replace(USE, zero_marker='...'))
    rows = known_rows(layout.use)
    report = staged_measure(script, capsys, env, rows, layout=layout)
    assert report['use']['cell_forms'] == {'number': 11, 'zero_marker': 14, 'empty': 0,
                                           'unknown': 0}
    assert report['use']['zero_forms'] == {'...': 14}
    assert report['ok'] is True
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK]


@pytest.mark.parametrize('zero, spelling', [(0, '0.0'), (Stored('-0'), '-0.0')],
                         ids=['positive-zero', 'negative-zero'])
def test_measure_asks_for_a_numeric_zero_beside_a_nonempty_marker(zero, spelling, script,
                                                                 capsys, env):
    layout = replace(LAYOUT, use=replace(USE, zero_marker='...'))
    rows = known_rows(layout.use, extra={('2122B0', '2122A0'): zero})
    report = staged_measure(script, capsys, env, rows, layout=layout)
    assert report['use']['zero_forms'] == {'...': 13, spelling: 1}
    assert [ask['reason'] for ask in report['asks']] == [SHARE_ASK, 'several_zero_forms']
    assert report['asks'][1]['forms'] == {'...': 13, spelling: 1}


def test_measure_counts_an_empty_cell_as_unknown_when_the_marker_is_not_empty(
        script, capsys, env):
    layout = replace(LAYOUT, use=replace(USE, zero_marker='...'))
    rows = known_rows(layout.use, extra={('2122B0', '2122A0'): None})
    report = staged_measure(script, capsys, env, rows, layout=layout, expect=1)
    assert report['use']['cell_forms']['unknown'] == 1
    assert report['use']['unknown_texts'] == {'': 1}
    assert 'unknown_cell_text' in stops_of(report)


# refusals


def test_every_command_refuses_a_table_that_is_not_recorded(script, capsys, env):
    for command, arguments in (
            ('inspect', []),
            ('rows', ['--kind', 'concordance', '--sheet', 'S', '--start', 0, '--stop', 1]),
            ('draft', draft_concordance_arguments()),
            ('measure', ['--layout', write_layout(env), '--codes-run', env.run,
                         '--codes-outputs-sha256', env.pin])):
        report = invoke(script, capsys, env, command, *arguments, expect=2)
        assert report == {'ok': False, 'reason': 'raw files cannot be selected'}


def test_preflight_refuses_an_unrecorded_file(script, capsys, env):
    stage(env)
    raw = env.data_dir / 'raw/bea/input-output/2025-06-01'
    extra = raw / 'extra.xlsx'
    extra.write_bytes(b'unrecorded')
    report = run_measure(script, capsys, env, expect=2)
    assert report == {'ok': False, 'reason': 'raw files cannot be selected'}
    extra.unlink()
    (raw / 'AllTablesIO.zip').write_bytes(b'changed')
    report = run_measure(script, capsys, env, expect=2)
    assert report == {'ok': False, 'reason': 'raw files cannot be selected'}


def test_preflight_refuses_a_snapshot_directory_that_cannot_be_read(script, capsys, env):
    stage(env)
    directory = env.data_dir / 'raw/bea/input-output/2025-06-01'
    directory.chmod(0o000)
    try:
        report = run_measure(script, capsys, env, expect=2)
    finally:
        directory.chmod(0o755)
    assert report == {'ok': False, 'reason': 'raw files cannot be selected'}


def test_preflight_refuses_a_snapshot_with_one_file(script, capsys, env):
    stage(env)
    (env.data_dir / 'raw/bea/input-output/2025-06-01/AllTablesIO.zip').unlink()
    report = run_measure(script, capsys, env, expect=2)
    assert report['reason'] == 'raw files cannot be selected'
    other = invoke(script, capsys, env, 'inspect', snapshot=date(2025, 6, 2), expect=2)
    assert other['reason'] == 'raw files cannot be selected'


@pytest.mark.parametrize('case', ['missing', 'not_json', 'not_an_object', 'bad_version',
                                  'draft_blank'])
def test_measure_refuses_an_unreadable_layout(case, script, capsys, env):
    stage(env)
    file = env.scratch / 'bad.json'
    if case == 'missing':
        file = env.scratch / 'nothing.json'
    elif case == 'not_json':
        file.write_text('{not json')
    elif case == 'not_an_object':
        file.write_text('[1, 2]')
    elif case == 'bad_version':
        document = bea_io_layout.layout_json(LAYOUT)
        file.write_text(json.dumps({**document, 'version': 'bea-io-layout-v0'}))
    else:
        document = bea_io_layout.layout_json(LAYOUT)
        file.write_text(json.dumps({**document, 'use': {**document['use'], 'zero_marker': None}}))
    report = run_measure(script, capsys, env, layout_file=file, expect=2)
    assert report == {'ok': False, 'reason': 'layout cannot be read'}


def test_measure_refuses_a_layout_that_names_a_missing_sheet_or_member(script, capsys, env):
    stage(env)
    report = run_measure(script, capsys, env, replace(LAYOUT, use=replace(USE, sheet='Nope')),
                         expect=2)
    assert report == {'ok': False, 'reason': 'Use workbook cannot be read'}
    report = run_measure(script, capsys, env,
                         replace(LAYOUT, use=replace(USE, member='Missing.xlsx')), expect=2)
    assert report == {'ok': False, 'reason': 'Use workbook cannot be read'}
    report = run_measure(script, capsys, env, replace(
        LAYOUT, concordance=replace(CONCORDANCE, sheet='Nope')), expect=2)
    assert report == {'ok': False, 'reason': 'concordance workbook cannot be read'}


def test_measure_refuses_codes_that_cannot_be_selected(script, capsys, env):
    stage(env)
    wrong = '0' * 64
    for options in ({'pin': wrong}, {'run': 'missing_run'}, {'pin': 'abc'}):
        report = run_measure(script, capsys, env, expect=2, **options)
        assert report == {'ok': False, 'reason': 'codes cannot be selected'}


def test_measure_refuses_a_codes_table_that_polars_cannot_read(script, capsys, env):
    stage(env)
    directory = env.data_dir / 'derived/codes' / env.run
    (directory / 'naics_native_nodes.parquet').write_bytes(b'not a parquet file')
    outputs_file = directory / 'outputs.json'
    outputs = json.loads(outputs_file.read_text())
    record = outputs['naics_native_nodes.parquet']
    record.update(sha256=manifest.sha256_file(directory / 'naics_native_nodes.parquet'),
                  size=18)
    outputs_file.write_text(json.dumps(outputs))
    pin = manifest.sha256_file(outputs_file)
    report = run_measure(script, capsys, env, pin=pin, expect=2)
    assert report == {'ok': False, 'reason': 'codes cannot be selected'}


def tree_state(root: Path) -> dict:
    return {path.relative_to(root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in root.rglob('*')}


def test_no_command_writes_under_the_data_root(script, capsys, env):
    stage(env)
    layout_file = write_layout(env)
    before = tree_state(env.data_dir)
    invoke(script, capsys, env, 'inspect')
    invoke(script, capsys, env, 'rows', '--kind', 'concordance', '--sheet', 'NAICS Codes',
           '--start', 0, '--stop', 3)
    invoke(script, capsys, env, 'draft', *draft_concordance_arguments())
    invoke(script, capsys, env, 'draft', *draft_use_arguments())
    run_measure(script, capsys, env, layout_file=layout_file)
    assert tree_state(env.data_dir) == before


def test_main_refuses_bad_arguments_with_one_json_line(script, capsys):
    for argv in ([], ['inspect'], ['measure', '--data-dir', 'x'],
                 ['inspect', '--data-dir', 'x', '--snapshot', 'yesterday'],
                 ['unknown', '--data-dir', 'x', '--snapshot', '2025-06-01']):
        assert script.main(argv) == 2
        captured = capsys.readouterr()
        assert json.loads(captured.out) == {'ok': False, 'reason': 'bad arguments'}
        assert captured.err == ''


def test_main_prints_only_the_exception_type_of_an_unexpected_error(
        script, capsys, home, monkeypatch):
    def broken(options):
        raise RuntimeError('secret 123456789 Main St')

    monkeypatch.setattr(script, 'inspect_files', broken)
    report = invoke(script, capsys, home, 'inspect', expect=2)
    assert report == {'ok': False, 'reason': 'unexpected error: RuntimeError'}
    assert 'secret' not in report.text


def test_the_script_runs_as_a_program_and_stays_offline(home, tmp_path):
    stage(home)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), 'inspect', '--data-dir', str(home.data_dir),
         '--snapshot', '2025-06-01'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ''
    assert len(result.stdout.splitlines()) == 1
    assert sorted(json.loads(result.stdout)['files']) == ['concordance', 'use-detail']
    missing = subprocess.run(
        [sys.executable, str(SCRIPT), 'inspect', '--data-dir', str(tmp_path / 'none'),
         '--snapshot', '2025-06-01'], capture_output=True, text=True)
    assert missing.returncode == 2
    assert json.loads(missing.stdout) == {'ok': False, 'reason': 'raw files cannot be selected'}


def test_importing_the_script_loads_no_environment_reader_or_ipums_client():
    code = ('import importlib.util, sys\n'
            f'spec = importlib.util.spec_from_file_location("p", {str(SCRIPT)!r})\n'
            'module = importlib.util.module_from_spec(spec)\n'
            'spec.loader.exec_module(module)\n'
            'print(sorted(name for name in ("dotenv", "ipumspy") if name in sys.modules))\n')
    result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                            check=True)
    assert result.stdout.strip() == '[]'
