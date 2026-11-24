'''BEA input-output readers: Use and concordance scans, strict readers and line gaps.

Every workbook here is synthetic. Fixture results show software readiness, never benchmarks.
'''

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest
from bea_fixtures import TEST_LAYOUT, RawCell, Stored, use_sheet, write_workbook, write_zip

from embedding_data import bea_io_layout, bea_io_reader

USE = TEST_LAYOUT.use
CONCORDANCE = TEST_LAYOUT.concordance
USE_PROBLEMS = {'header_rows_differ': 0, 'footer_differs': 0, 'cells_right_of_block': 0,
                'duplicate_codes': 0, 'missing_registered_codes': 0,
                'blank_code_inside_block': 0, 'unreadable_cells': 0}
CONCORDANCE_PROBLEMS = {'header_rows_differ': 0, 'repeated_codes': 0, 'unexplained_rows': 0,
                        'blank_naics_cells': 0, 'unreadable_cells': 0}
COMMODITIES = {'1111A0': 'Oilseed farming', '2122A0': 'Iron ore'}
INDUSTRIES = {'1111A0': 'Oilseed farms', '211000': 'Oil and gas extraction',
              'S00102': 'Scrap'}
CELLS = {('1111A0', '1111A0'): 30, ('1111A0', '211000'): -2.5, ('2122A0', '211000'): 7,
         ('2122A0', 'S00102'): Stored('1234.5678901234567')}
# Cells that fastexcel cannot show: both of its reads give None for an error cell and for a
# formula with no cached value.
ERROR = RawCell(' t="e"', '<v>#N/A</v>')
UNCACHED = RawCell('', '<f>SUM(1,2)</f>')
CACHED = RawCell('', '<f>SUM(1,2)</f><v>3</v>')
CACHED_TEXT = RawCell(' t="str"', '<f>TEXT(111110,"0")</f><v>111110</v>')
TRUE, FALSE = RawCell(' t="b"', '<v>1</v>'), RawCell(' t="b"', '<v>0</v>')
UNREADABLE = {'error': ERROR, 'uncached': UNCACHED}


def write_use(tmp_path: Path, sheet: list[list], name: str = 'use.xlsx') -> Path:
    file = tmp_path / name
    write_workbook(file, {USE.sheet: sheet})
    return file


def scan_file(file: Path, layout: bea_io_layout.UseLayout = USE) -> bea_io_reader.UseScan:
    return bea_io_reader.scan_use(
        bea_io_layout.workbook_rows(file, layout.member, layout.sheet), layout,
        bea_io_layout.workbook_floats(file, layout.member, layout.sheet),
        unreadable=bea_io_layout.unreadable_cells(file, layout.member, layout.sheet))


def block_cell(scan: bea_io_reader.UseScan, row: str, column: str) -> dict:
    return scan.cells.row(
        by_predicate=(pl.col('row_code') == row) & (pl.col('column_code') == column),
        named=True)


def stored_row(tmp_path: Path, stored: list[str]) -> tuple[bea_io_reader.UseScan, list[dict]]:
    industries = {f'I{index}': f'Industry {index}' for index in range(len(stored))}
    sheet = use_sheet({'C1': 'Commodity'}, industries,
                      {('C1', code): Stored(text) for code, text in zip(industries, stored)},
                      {}, USE)
    scan = bea_io_reader.read_use(write_use(tmp_path, sheet), USE)
    return scan, [block_cell(scan, 'C1', code) for code in industries]


def test_numeric_cells_read_as_their_stored_number(tmp_path):
    stored = ['0.10000000000000001', '1234.5678901234567', '-0.5', '1E-3',
              '12345678901234567890', '-0']
    # write each as bea_fixtures.Stored(text) in a TEST_LAYOUT block; read_use returns
    # each cell's text and value
    scan, cells = stored_row(tmp_path, stored)
    for text, cell in zip(stored, cells):
        assert Decimal(cell['text']) == Decimal(repr(float(text)))
        assert cell['value'] == float(text)


def test_numeric_cells_keep_the_digits_that_string_mode_rounds(tmp_path):
    expected = {'1234.5678901234567': '1234.5678901234567',
                '12345678901234567890': '12345678901234567000',
                '-1234.5678901234567': '-1234.5678901234567',
                '0.1234567890123456': '0.1234567890123456', '1.0000000001': '1.0000000001',
                '1E-10': '0.0000000001', '99999.99999999999': '99999.99999999999',
                '1234': '1234.0', '-0': '-0.0', '0.10000000000000001': '0.1'}
    scan, cells = stored_row(tmp_path, list(expected))
    assert [cell['text'] for cell in cells] == list(expected.values())
    assert [cell['value'] for cell in cells] == [float(text) for text in expected]
    # The string read alone rounds them (the Task 3 probe): the reader does not use it.
    rows = bea_io_layout.workbook_rows(tmp_path / 'use.xlsx', None, USE.sheet)
    assert rows[USE.first_row][USE.first_column:USE.first_column + 2] == (
        '1234.567890123', '12345678901234567168')


def test_a_numeric_string_cell_is_its_number_and_other_text_is_unknown(tmp_path):
    texts = ['12', '-0.25', '1E-3', ' 12', '1,234', '(D)', '+5', '.5', '5.', '1e3']
    industries = {f'I{index}': 'Industry' for index in range(len(texts))}
    cells = {('C1', code): text for code, text in zip(industries, texts)}
    scan = scan_file(write_use(tmp_path, use_sheet({'C1': 'One'}, industries, cells, {}, USE)))
    assert block_cell(scan, 'C1', 'I0') == {
        'row_code': 'C1', 'column_code': 'I0', 'text': '12.0', 'value': 12.0}
    assert block_cell(scan, 'C1', 'I1')['text'] == '-0.25'
    assert block_cell(scan, 'C1', 'I1')['value'] == -0.25
    assert scan.unknown_texts == {
        ' 12': 1, '(D)': 1, '+5': 1, '.5': 1, '1,234': 1, '1E-3': 1, '1e3': 1, '5.': 1}
    unknown = scan.cells.filter(pl.col('value').is_null())
    assert sorted(unknown['text']) == sorted(scan.unknown_texts)
    assert scan.problems == USE_PROBLEMS
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(tmp_path / 'use.xlsx', USE)


def test_a_number_that_is_not_finite_is_unknown_text(tmp_path):
    huge = '1' + '0' * 400
    sheet = use_sheet({'C1': 'One'}, {'I1': 'A', 'I2': 'B'},
                      {('C1', 'I1'): huge, ('C1', 'I2'): Stored('1E+300')}, {}, USE)
    scan = scan_file(write_use(tmp_path, sheet))
    assert block_cell(scan, 'C1', 'I1')['value'] is None
    assert scan.unknown_texts == {huge: 1}
    assert block_cell(scan, 'C1', 'I2')['value'] == 1e300


def test_an_empty_code_column_cell_ends_the_rows(tmp_path):
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)
    sheet[USE.first_row + 4] = ['']
    scan = scan_file(write_use(tmp_path, sheet))
    assert scan.rows['code'].to_list() == ['1111A0', '2122A0', 'T005', 'V00100']
    assert scan.problems == USE_PROBLEMS


def test_a_row_right_after_the_block_with_block_cells_counts(tmp_path):
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)
    sheet[USE.first_row + 4] = [None, None, None, 9]
    scan = scan_file(write_use(tmp_path, sheet))
    assert scan.problems == {**USE_PROBLEMS, 'blank_code_inside_block': 1,
                             'footer_differs': 2}


def test_scan_use_assigns_roles_and_reads_every_block_cell(tmp_path):
    # cells.height == len(rows) * len(columns); roles of T005, V00100, T001, F01000
    scan = bea_io_reader.read_use(
        write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)), USE)
    assert scan.cells.height == scan.rows.height * scan.columns.height == 20
    assert scan.rows.schema == pl.Schema(
        {'code': pl.String, 'title': pl.String, 'role': pl.String, 'position': pl.Int64})
    assert scan.columns.schema == scan.rows.schema
    assert scan.cells.schema == pl.Schema({'row_code': pl.String, 'column_code': pl.String,
                                           'text': pl.String, 'value': pl.Float64})
    assert scan.rows.rows() == [
        ('1111A0', 'Oilseed farming', 'commodity', 5), ('2122A0', 'Iron ore', 'commodity', 6),
        ('T005', 'Line T005', 'total', 7), ('V00100', 'Line V00100', 'value_added', 8)]
    assert scan.columns.rows() == [
        ('1111A0', 'Oilseed farms', 'industry', 2),
        ('211000', 'Oil and gas extraction', 'industry', 3), ('S00102', 'Scrap', 'industry', 4),
        ('T001', 'Line T001', 'total', 5), ('F01000', 'Line F01000', 'final_demand', 6)]
    assert scan.cells.select('row_code', 'column_code').rows() == [
        (row, column) for row in scan.rows['code'] for column in scan.columns['code']]
    assert block_cell(scan, '1111A0', '211000') == {
        'row_code': '1111A0', 'column_code': '211000', 'text': '-2.5', 'value': -2.5}
    assert block_cell(scan, '1111A0', 'T001')['text'] == '27.5'
    assert block_cell(scan, '2122A0', 'S00102')['value'] == 1234.5678901234567
    assert block_cell(scan, 'T005', 'T001')['value'] == 1269.0678901234567
    assert block_cell(scan, 'V00100', 'F01000') == {
        'row_code': 'V00100', 'column_code': 'F01000', 'text': '', 'value': 0.0}
    assert scan.problems == USE_PROBLEMS
    assert scan.unknown_texts == {}


def test_readers_open_the_registered_member_and_sheet(tmp_path):
    use_file, concordance_file = tmp_path / 'use.xlsx', tmp_path / 'concordance.xlsx'
    write_workbook(use_file, {'Other': [['x']], 'Use 2017': use_sheet(
        COMMODITIES, INDUSTRIES, CELLS, {}, USE)})
    write_workbook(concordance_file, {'Other': [['x']], 'Codes': concordance_sheet(
        [('1111A0', '111110')])})
    archive = tmp_path / 'AllTablesIO.zip'
    write_zip(archive, {'IOUse.xlsx': use_file.read_bytes(),
                        'Concordance.xlsx': concordance_file.read_bytes()})
    use = bea_io_reader.read_use(archive, replace(USE, member='IOUse.xlsx', sheet='Use 2017'))
    assert use.cells.height == 20
    concordance = bea_io_reader.read_concordance(
        archive, replace(CONCORDANCE, member='Concordance.xlsx', sheet='Codes'))
    assert concordance.codes.rows() == [('1111A0', ['111110'])]


def _set_cell(row: int, column: int, value):
    def change(sheet):
        sheet[row][column] = value
    return change


def _append(row: int, value):
    def change(sheet):
        sheet[row].append(value)
    return change


MARKED = replace(USE, zero_marker='...')
# Each defect: the layout, the change to a clean sheet, its problems and its unknown texts.
DEFECTS = {
    'header_row': (USE, _set_cell(1, 0, 'Billions of dollars'), {'header_rows_differ': 1}, {}),
    'footer': (USE, _set_cell(-1, 0, 'Note. Changed.'), {'footer_differs': 1}, {}),
    'cell_right_of_block': (USE, _append(USE.first_row + 1, 5), {'cells_right_of_block': 1},
                            {}),
    'duplicate_code': (USE, _set_cell(USE.first_row + 1, USE.code_column, '1111A0'),
                       {'duplicate_codes': 1}, {}),
    'missing_total': (USE, _set_cell(USE.code_row, USE.first_column + 3, 'T001X'),
                      {'missing_registered_codes': 1}, {}),
    'unknown_text': (USE, _set_cell(USE.first_row, USE.first_column + 2, '(D)'), {},
                     {'(D)': 1}),
    'blank_with_marker': (MARKED, _set_cell(USE.first_row, USE.first_column + 2, None), {},
                          {'': 1}),
}


@pytest.mark.parametrize('defect', ['header_row', 'footer', 'cell_right_of_block',
    'duplicate_code', 'missing_total', 'unknown_text', 'blank_with_marker'])
def test_read_use_refuses(defect, tmp_path):
    layout, change, problems, unknown = DEFECTS[defect]
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, layout)
    change(sheet)
    file = write_use(tmp_path, sheet)
    scan = scan_file(file, layout)
    assert scan.problems == {**USE_PROBLEMS, **problems}
    assert scan.unknown_texts == unknown
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(file, layout)


def _insert(index: int, *rows):
    def change(sheet):
        sheet[index:index] = [list(row) for row in rows]
    return change


SCAN_SHAPES = {
    'header_row_filled': (_append(2, 'Unexpected'), {'header_rows_differ': 1}),
    'header_cell_added': (_append(1, 'extra'), {'header_rows_differ': 1}),
    'footer_row_added': (lambda sheet: sheet.append(['Source: synthetic']),
                         {'footer_differs': 1}),
    'footer_row_missing': (lambda sheet: sheet.pop(), {'footer_differs': 1}),
    'blank_rows_in_footer': (_insert(-1, [], [None, '']), {}),
    'trailing_empty_footer_cells': (_append(-1, ''), {}),
    'code_row_right_of_block': (lambda sheet: sheet[USE.code_row].extend([None, 'F02000X']),
                                {'cells_right_of_block': 1}),
    'title_row_right_of_block': (_append(USE.title_row, 'Extra title'),
                                 {'cells_right_of_block': 1}),
    'last_row_right_of_block': (_append(USE.first_row + 3, 'x'), {'cells_right_of_block': 1}),
    'duplicate_column_code': (_set_cell(USE.code_row, USE.first_column + 1, '1111A0'),
                              {'duplicate_codes': 1}),
    'missing_row_total': (_set_cell(USE.first_row + 2, USE.code_column, 'T005X'),
                          {'missing_registered_codes': 1}),
    'missing_value_added_and_final_demand': (
        lambda sheet: (_set_cell(USE.first_row + 3, USE.code_column, 'V00101')(sheet),
                       _set_cell(USE.code_row, USE.first_column + 4, 'F01001')(sheet)),
        {'missing_registered_codes': 2}),
}


@pytest.mark.parametrize('shape', sorted(SCAN_SHAPES))
def test_scan_use_counts_each_layout_departure(shape, tmp_path):
    change, problems = SCAN_SHAPES[shape]
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)
    change(sheet)
    scan = scan_file(write_use(tmp_path, sheet))
    assert scan.problems == {**USE_PROBLEMS, **problems}


def test_an_empty_code_row_cell_ends_the_columns(tmp_path):
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)
    sheet[USE.code_row].append('F02000')
    scan = scan_file(write_use(tmp_path, sheet))
    assert scan.columns['code'].to_list() == [
        '1111A0', '211000', 'S00102', 'T001', 'F01000', 'F02000']
    assert scan.columns.row(-1) == ('F02000', None, 'industry', 7)
    assert scan.problems == USE_PROBLEMS
    sheet[USE.code_row][USE.first_column + 2] = ''
    scan = scan_file(write_use(tmp_path, sheet, 'gap.xlsx'))
    assert scan.columns['code'].to_list() == ['1111A0', '211000']
    # Right of the block: T001, F01000 and F02000 in the code row, three titles, and the
    # five nonempty cells under S00102, T001 and F01000.
    assert scan.problems == {**USE_PROBLEMS, 'cells_right_of_block': 3 + 3 + 5,
                             'missing_registered_codes': 2}


def test_blank_code_inside_the_block_counts_rows_with_block_cells(tmp_path):
    notes = replace(USE, footer=(('Legend',), (None, 'A note in the title column'),
                                 ('Note. Synthetic cells for the Stage 15 tests.',)))
    clean = scan_file(write_use(
        tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, notes), 'notes.xlsx'), notes)
    assert clean.problems == USE_PROBLEMS
    late = replace(USE, footer=((None, None, '5'), ('X9', None, '1'),
                                (None, None, None, None, None, None, '6'),
                                (None, None, None, None, None, None, None, '8')))
    scan = scan_file(write_use(
        tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, late), 'late.xlsx'), late)
    assert scan.problems == {**USE_PROBLEMS, 'blank_code_inside_block': 2}
    assert scan.rows['code'].to_list() == ['1111A0', '2122A0', 'T005', 'V00100']


def test_blank_cell_is_zero_only_with_an_empty_marker(tmp_path):
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE))
    scan = bea_io_reader.read_use(file, USE)
    assert block_cell(scan, '1111A0', 'S00102') == {
        'row_code': '1111A0', 'column_code': 'S00102', 'text': '', 'value': 0.0}
    blanks = scan.cells.filter(pl.col('text') == '').height
    assert blanks == 10
    scan = scan_file(file, MARKED)
    assert scan.unknown_texts == {'': blanks}
    assert scan.cells.filter(pl.col('text') == '')['value'].null_count() == blanks
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(file, MARKED)


def test_zero_marker_cell_is_zero(tmp_path):
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, MARKED))
    scan = bea_io_reader.read_use(file, MARKED)
    assert block_cell(scan, '1111A0', 'S00102') == {
        'row_code': '1111A0', 'column_code': 'S00102', 'text': '...', 'value': 0.0}
    assert scan.cells.filter(pl.col('text') == '...').height == 10
    assert scan_file(file, USE).unknown_texts == {'...': 10}


def test_scan_use_refuses_reads_that_differ_in_shape(tmp_path):
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE))
    rows = bea_io_layout.workbook_rows(file, None, USE.sheet)
    floats = bea_io_layout.workbook_floats(file, None, USE.sheet)
    assert bea_io_reader.scan_use(rows, USE, floats, unreadable=0).problems == USE_PROBLEMS
    assert bea_io_reader.scan_use(rows, USE, floats, unreadable=2).problems == {
        **USE_PROBLEMS, 'unreadable_cells': 2}
    for changed in (floats[:-1], [*floats, ()], [row[:-1] for row in floats],
                    [*floats[:6], (*floats[6], None), *floats[7:]]):
        with pytest.raises(ValueError, match='differ in shape'):
            bea_io_reader.scan_use(rows, USE, changed, unreadable=0)


def concordance_sheet(entries: list[tuple], layout=CONCORDANCE) -> list[list]:
    sheet = [list(row) for row in layout.header_rows]
    for code, naics in entries:
        row = [None] * (layout.naics_column + 1)
        row[layout.code_column] = code
        row[layout.code_column + 1] = None if code is None else f'Title of {code}'
        row[layout.naics_column] = naics
        sheet.append(row)
    return sheet


def write_concordance(tmp_path: Path, entries: list[tuple], name: str = 'c.xlsx') -> Path:
    file = tmp_path / name
    write_workbook(file, {CONCORDANCE.sheet: concordance_sheet(entries)})
    return file


def scan_concordance_file(file: Path, layout=CONCORDANCE) -> bea_io_reader.ConcordanceScan:
    return bea_io_reader.scan_concordance(
        bea_io_layout.workbook_rows(file, layout.member, layout.sheet), layout,
        unreadable=bea_io_layout.unreadable_cells(file, layout.member, layout.sheet))


def test_concordance_collects_every_listed_code_and_refuses_unexplained_rows(tmp_path):
    # '1111A0': '111110, 111120*' ; continuation row '111191' under continuation=True
    layout = replace(CONCORDANCE, continuation=True)
    file = write_concordance(
        tmp_path, [('1111A0', '111110, 111120*'), (None, '111191'), ('1111B0', '111150')])
    scan = bea_io_reader.read_concordance(file, layout)
    assert scan.codes.row(by_predicate=pl.col('bea_code') == '1111A0',
                          named=True)['naics_published'] == ['111110', '111120*', '111191']
    # the same continuation row under continuation=False raises ValueError
    with pytest.raises(ValueError):
        bea_io_reader.read_concordance(file, replace(layout, continuation=False))


def test_concordance_scan_lists_codes_and_counts_unexplained_rows(tmp_path):
    file = write_concordance(tmp_path, [
        ('1111A0', '111110, 111120*'), (None, None), (None, '111191'), ('1111B0', '111150'),
        (None, 'n.a.')])
    joined = scan_concordance_file(file, replace(CONCORDANCE, continuation=True))
    assert joined.codes.schema == pl.Schema(
        {'bea_code': pl.String, 'naics_published': pl.List(pl.String)})
    assert joined.codes.rows() == [
        ('1111A0', ['111110', '111120*', '111191']), ('1111B0', ['111150'])]
    assert joined.problems == CONCORDANCE_PROBLEMS
    assert joined.unknown_tokens == {}
    alone = scan_concordance_file(file)
    assert alone.codes.rows() == [('1111A0', ['111110', '111120*']), ('1111B0', ['111150'])]
    assert alone.problems == {**CONCORDANCE_PROBLEMS, 'unexplained_rows': 2}


def test_concordance_continuation_needs_an_earlier_detail_row(tmp_path):
    file = write_concordance(tmp_path, [(None, '111191'), ('1111A0', '111110')])
    scan = scan_concordance_file(file, replace(CONCORDANCE, continuation=True))
    assert scan.problems == {**CONCORDANCE_PROBLEMS, 'unexplained_rows': 1}
    assert scan.codes.rows() == [('1111A0', ['111110'])]


@pytest.mark.parametrize('token', ['3361-3363', '31-33', '33611x', 'all', '1111**'])
def test_concordance_refuses_unregistered_token_forms(token, tmp_path):
    file = write_concordance(tmp_path, [('3361MV', f'336111, {token}')])
    scan = scan_concordance_file(file)
    assert scan.unknown_tokens == {token: 1}
    assert scan.codes.rows() == [('3361MV', ['336111'])]
    assert scan.problems == CONCORDANCE_PROBLEMS
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_concordance(file, CONCORDANCE)


TOKEN_CELLS = {
    'two_and_six_digits': ('31, 336111', ['31', '336111'], {}),
    'one_digit': ('3, 31', ['31'], {'3': 1}),
    'seven_digits': ('3361111', [], {'3361111': 1}),
    'marker_on_two_digits': ('31*', ['31*'], {}),
    'marker_first': ('*31', [], {'*31': 1}),
    'marker_twice': ('31**', [], {'31**': 1}),
    'surrounding_spaces': (' 111110 , 31* ', ['111110', '31*'], {}),
    'non_ascii_digits': ('١١١١', [], {'١١١١': 1}),
    'repeated_and_unsorted': ('311111, 111110, 311111', ['111110', '311111'], {}),
    'empty_token': ('111110, ', ['111110'], {'': 1}),
    'two_empty_tokens': (', , 111110', ['111110'], {'': 2}),
    'no_member_inside_a_list': ('111110, n.a.', ['111110'], {'n.a.': 1}),
    'other_separator': ('111110; 111120', [], {'111110; 111120': 1}),
}


@pytest.mark.parametrize('case', sorted(TOKEN_CELLS))
def test_concordance_token_forms(case, tmp_path):
    cell, codes, unknown = TOKEN_CELLS[case]
    scan = scan_concordance_file(write_concordance(tmp_path, [('B1', cell)]))
    assert scan.codes.rows() == [('B1', codes)]
    assert scan.unknown_tokens == unknown


def test_concordance_splits_on_every_registered_separator_and_needs_a_marker(tmp_path):
    file = write_concordance(tmp_path, [('B1', '111110;111120, 31*')])
    split = scan_concordance_file(file, replace(CONCORDANCE, separators=(', ', ';')))
    assert split.codes.rows() == [('B1', ['111110', '111120', '31*'])]
    assert split.unknown_tokens == {}
    unmarked = scan_concordance_file(file, replace(CONCORDANCE, separators=(', ', ';'),
                                                   partial_marker=None))
    assert unmarked.codes.rows() == [('B1', ['111110', '111120'])]
    assert unmarked.unknown_tokens == {'31*': 1}
    other = scan_concordance_file(file, replace(CONCORDANCE, separators=(', ', ';'),
                                                partial_marker='+'))
    assert other.unknown_tokens == {'31*': 1}


def test_concordance_rows_without_a_member(tmp_path):
    file = write_concordance(tmp_path, [
        ('S00101', 'n.a.'), ('S00102', ' n.a. '), ('S00201', None), ('211000', 211111),
        (531000, '531110'), (None, None), ('S00300', '')])
    scan = scan_concordance_file(file)
    assert scan.codes.rows() == [
        ('211000', ['211111']), ('531000', ['531110']), ('S00101', []), ('S00102', []),
        ('S00201', []), ('S00300', [])]
    assert scan.problems == {**CONCORDANCE_PROBLEMS, 'blank_naics_cells': 2}
    assert scan.unknown_tokens == {}
    empty_allowed = scan_concordance_file(file, replace(CONCORDANCE, no_member=('n.a.', '')))
    assert empty_allowed.problems == CONCORDANCE_PROBLEMS
    assert empty_allowed.codes.rows() == scan.codes.rows()
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_concordance(file, CONCORDANCE)
    assert bea_io_reader.read_concordance(
        file, replace(CONCORDANCE, no_member=('n.a.', ''))).codes.height == 6


def test_concordance_counts_repeated_codes_and_changed_headers(tmp_path):
    file = write_concordance(tmp_path, [('1111A0', '111110'), ('1111A0', '111120')])
    scan = scan_concordance_file(file)
    assert scan.problems == {**CONCORDANCE_PROBLEMS, 'repeated_codes': 1}
    sheet = concordance_sheet([('1111A0', '111110')])
    sheet[2][6] = 'Related 2022 NAICS Codes'
    sheet[1].append('Extra header')
    changed = tmp_path / 'changed.xlsx'
    write_workbook(changed, {CONCORDANCE.sheet: sheet})
    scan = scan_concordance_file(changed)
    assert scan.problems == {**CONCORDANCE_PROBLEMS, 'header_rows_differ': 2}
    assert scan.codes.rows() == [('1111A0', ['111110'])]
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_concordance(changed, CONCORDANCE)


def gaps_of(tmp_path: Path, commodities: dict, industries: dict, cells: dict, extra: dict,
            layout=USE, change=None) -> pl.DataFrame:
    sheet = use_sheet(commodities, industries, cells, extra, layout)
    if change is not None:
        change(sheet)
    return bea_io_reader.line_gaps(scan_file(write_use(tmp_path, sheet), layout), layout)


def line(gaps: pl.DataFrame, kind: str, code: str) -> dict:
    return gaps.row(by_predicate=(pl.col('line') == kind) & (pl.col('code') == code),
                    named=True)


def test_line_gaps_use_exact_decimals_and_nonzero_cell_counts(tmp_path):
    # a row of 0.4 + 0.4 + 0 with total 1: cells == 2, gap == '0.2', within bound 1.5
    # a row of 1 + 1 with total 4: gap == '2', bound 1.5, within_bound False
    cells = {('C1', 'I1'): 0.4, ('C1', 'I2'): 0.4, ('C1', 'I3'): 0, ('C2', 'I1'): 1,
             ('C2', 'I2'): 1}
    gaps = gaps_of(tmp_path, {'C1': 'One', 'C2': 'Two'}, {'I1': 'A', 'I2': 'B', 'I3': 'C'},
                   cells, {('C1', 'T001'): 1, ('C2', 'T001'): 4})
    first, second = line(gaps, 'commodity', 'C1'), line(gaps, 'commodity', 'C2')
    assert (first['cells'], first['gap'], first['within_bound']) == (2, '0.2', True)
    assert (second['cells'], second['gap'], second['within_bound']) == (2, '2', False)


def test_line_gaps_cover_both_axes_in_sorted_order(tmp_path):
    cells = {('C1', 'I1'): 0.4, ('C1', 'I2'): 0.4, ('C1', 'I3'): 0, ('C2', 'I1'): 1,
             ('C2', 'I2'): 1}
    gaps = gaps_of(tmp_path, {'C2': 'Two', 'C1': 'One'}, {'I3': 'C', 'I2': 'B', 'I1': 'A'},
                   cells, {('C1', 'T001'): 1, ('C2', 'T001'): 4})
    assert gaps.schema == pl.Schema({'line': pl.String, 'code': pl.String, 'cells': pl.Int64,
                                     'total': pl.String, 'gap': pl.String,
                                     'within_bound': pl.Boolean})
    assert gaps.rows() == [
        ('commodity', 'C1', 2, '1.0', '0.2', True), ('commodity', 'C2', 2, '4.0', '2', False),
        ('industry', 'I1', 2, '1.4', '0', True), ('industry', 'I2', 2, '1.4', '0', True),
        ('industry', 'I3', 0, '0.0', '0', True)]


def test_line_gaps_bound_is_half_of_the_nonzero_cells_plus_one(tmp_path):
    commodities = {code: code for code in ('B1', 'B2', 'B3', 'B4', 'B5', 'B6')}
    cells = {(code, column): 1 for code in ('B1', 'B2', 'B3', 'B4') for column in ('I1', 'I2')}
    cells |= {('B5', 'I1'): Stored('-0'), ('B6', 'I1'): 3}
    extra = {('B1', 'T001'): 3.5, ('B2', 'T001'): 0.5, ('B3', 'T001'): 3.6,
             ('B4', 'T001'): 0.4, ('B5', 'T001'): 0.5, ('B6', 'T001'): 2}
    gaps = gaps_of(tmp_path, commodities, {'I1': 'A', 'I2': 'B'}, cells, extra)
    assert gaps.filter(pl.col('line') == 'commodity').select(
        'code', 'cells', 'gap', 'within_bound').rows() == [
        ('B1', 2, '1.5', True), ('B2', 2, '-1.5', True), ('B3', 2, '1.6', False),
        ('B4', 2, '-1.6', False), ('B5', 0, '0.5', True), ('B6', 1, '-1', True)]


def test_line_gaps_read_the_zero_marker_as_zero(tmp_path):
    gaps = gaps_of(tmp_path, {'Z1': 'One', 'Z2': 'Two'}, {'I1': 'A', 'I2': 'B'},
                   {('Z1', 'I1'): 2}, {('Z1', 'T001'): '...', ('Z2', 'T001'): '...'}, MARKED)
    assert line(gaps, 'commodity', 'Z1') == {
        'line': 'commodity', 'code': 'Z1', 'cells': 1, 'total': '...', 'gap': '-2',
        'within_bound': False}
    assert line(gaps, 'commodity', 'Z2') == {
        'line': 'commodity', 'code': 'Z2', 'cells': 0, 'total': '...', 'gap': '0',
        'within_bound': True}


def test_line_gaps_are_exact_beyond_the_default_decimal_precision(tmp_path):
    gaps = gaps_of(tmp_path, {'E1': 'One'}, {'I1': 'A', 'I2': 'B'},
                   {('E1', 'I1'): Stored('1E+22'), ('E1', 'I2'): Stored('1E-10')},
                   {('E1', 'T001'): Stored('1E+22')})
    assert line(gaps, 'commodity', 'E1')['gap'] == '-0.0000000001'
    assert line(gaps, 'commodity', 'E1')['within_bound'] is True


def test_line_gaps_mark_unreadable_lines_and_never_raise(tmp_path):
    cells = {('U1', 'I1'): '(D)', ('U1', 'I2'): 1, ('U2', 'I1'): 1, ('U3', 'I2'): 2}
    extra = {('U2', 'T001'): 'n.a.', ('U3', 'T001'): 2, ('T005', 'I2'): '(D)'}
    gaps = gaps_of(tmp_path, {'U1': 'One', 'U2': 'Two', 'U3': 'Three'},
                   {'I1': 'A', 'I2': 'B'}, cells, extra)
    assert gaps.rows() == [
        ('commodity', 'U1', 1, '1.0', None, False), ('commodity', 'U2', 1, 'n.a.', None, False),
        ('commodity', 'U3', 1, '2.0', '0', True), ('industry', 'I1', 1, '1.0', None, False),
        ('industry', 'I2', 2, '(D)', None, False)]
    missing = gaps_of(tmp_path, {'U3': 'Three'}, {'I2': 'B'}, {('U3', 'I2'): 2}, {},
                      change=_set_cell(USE.code_row, USE.first_column + 1, 'T001X'))
    # T001X is an industry now, and its U3 cell is the old total.
    assert missing.rows() == [
        ('commodity', 'U3', 2, None, None, False), ('industry', 'I2', 1, '2.0', '0', True),
        ('industry', 'T001X', 1, '2.0', '0', True)]


@pytest.mark.parametrize('kind', sorted(UNREADABLE))
def test_read_use_refuses_an_error_or_uncached_formula_block_cell(kind, tmp_path):
    cells = {**CELLS, ('1111A0', 'S00102'): UNREADABLE[kind]}
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, cells, {}, USE))
    scan = scan_file(file)
    # Both fastexcel reads see an empty cell, which is zero under the marker ''.
    assert block_cell(scan, '1111A0', 'S00102') == {
        'row_code': '1111A0', 'column_code': 'S00102', 'text': '', 'value': 0.0}
    assert scan.problems == {**USE_PROBLEMS, 'unreadable_cells': 1}
    assert scan.unknown_texts == {}
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(file, USE)


def test_read_use_refuses_unreadable_cells_outside_the_block(tmp_path):
    sheet = use_sheet(COMMODITIES, INDUSTRIES, CELLS, {}, USE)
    sheet[0].append(UNCACHED)
    sheet[-1].append(ERROR)
    file = write_use(tmp_path, sheet)
    scan = scan_file(file)
    assert scan.problems == {**USE_PROBLEMS, 'unreadable_cells': 2}
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(file, USE)


def test_read_use_accepts_a_cached_formula_cell(tmp_path):
    cells = {**CELLS, ('1111A0', 'S00102'): CACHED}
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, cells, {}, USE))
    scan = bea_io_reader.read_use(file, USE)
    assert block_cell(scan, '1111A0', 'S00102') == {
        'row_code': '1111A0', 'column_code': 'S00102', 'text': '3.0', 'value': 3.0}


def test_a_boolean_block_cell_is_unknown_text_not_one(tmp_path):
    cells = {**CELLS, ('1111A0', 'S00102'): TRUE, ('2122A0', '1111A0'): FALSE}
    file = write_use(tmp_path, use_sheet(COMMODITIES, INDUSTRIES, cells, {}, USE))
    floats = bea_io_layout.workbook_floats(file, None, USE.sheet)
    assert floats[USE.first_row][USE.first_column + 2] == 1.0
    scan = scan_file(file)
    assert block_cell(scan, '1111A0', 'S00102') == {
        'row_code': '1111A0', 'column_code': 'S00102', 'text': 'true', 'value': None}
    assert block_cell(scan, '2122A0', '1111A0')['value'] is None
    assert scan.unknown_texts == {'false': 1, 'true': 1}
    assert scan.problems == USE_PROBLEMS
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_use(file, USE)


@pytest.mark.parametrize('kind', sorted(UNREADABLE))
@pytest.mark.parametrize('place', ['code', 'naics'])
def test_read_concordance_refuses_unreadable_cells(place, kind, tmp_path):
    # Under these settings an empty code cell continues a row and an empty NAICS cell means
    # no member, so only the count of unreadable cells shows the defect.
    layout = replace(CONCORDANCE, continuation=True, no_member=('n.a.', ''))
    second = (UNREADABLE[kind], '111120') if place == 'code' else ('1111B0', UNREADABLE[kind])
    file = write_concordance(tmp_path, [('1111A0', '111110'), second])
    scan = scan_concordance_file(file, layout)
    assert scan.codes.rows() == (
        [('1111A0', ['111110', '111120'])] if place == 'code'
        else [('1111A0', ['111110']), ('1111B0', [])])
    assert scan.problems == {**CONCORDANCE_PROBLEMS, 'unreadable_cells': 1}
    assert scan.unknown_tokens == {}
    with pytest.raises(ValueError, match='does not match its layout'):
        bea_io_reader.read_concordance(file, layout)


def test_read_concordance_accepts_cached_formula_cells(tmp_path):
    file = write_concordance(tmp_path, [('1111A0', CACHED_TEXT), (CACHED_TEXT, '111120')])
    scan = bea_io_reader.read_concordance(file, CONCORDANCE)
    assert scan.codes.rows() == [('111110', ['111120']), ('1111A0', ['111110'])]
