'''BEA input-output layout: the model, its JSON record and the workbook rows.'''

import copy
import inspect
import json
import warnings
from pathlib import Path
from zipfile import ZipFile

import pytest
from bea_fixtures import (
    TEST_LAYOUT,
    RawCell,
    Stored,
    grouped_layout_value,
    write_workbook,
    write_zip,
)

from embedding_data import bea_io_layout

def layout_value() -> dict:
    return copy.deepcopy(bea_io_layout.layout_json(TEST_LAYOUT))


def test_constants_name_the_version_the_roles_and_the_production_file():
    assert bea_io_layout.LAYOUT_VERSION == 'bea-io-layout-v1'
    assert bea_io_layout.ROW_ROLES == ('value_added', 'total')
    assert bea_io_layout.COLUMN_ROLES == ('final_demand', 'total')
    assert bea_io_layout.PRODUCTION_FILE == (
        Path(bea_io_layout.__file__).with_name('bea_io_layout.json'))
    default = inspect.signature(bea_io_layout.load_layout).parameters['file'].default
    assert default == bea_io_layout.PRODUCTION_FILE


def test_layout_json_round_trip():
    value = bea_io_layout.layout_json(TEST_LAYOUT)
    assert bea_io_layout.parse_layout(value) == TEST_LAYOUT
    assert json.loads(json.dumps(value)) == value
    assert list(value) == ['version', 'use', 'concordance']
    assert value['version'] == 'bea-io-layout-v1'
    assert value['use']['header_rows'] == [
        ['The use of commodities by industries, synthetic'],
        ['Millions of dollars, not BEA data'], []]
    assert value['use']['row_roles'] == {'T005': 'total', 'V00100': 'value_added'}
    assert value['concordance']['separators'] == [', ']
    assert value['concordance']['continuation'] is False
    parsed = bea_io_layout.parse_layout(value)
    assert parsed.use.header_rows[2] == ()
    assert isinstance(parsed.use.footer, tuple)
    assert isinstance(parsed.concordance.no_member, tuple)


def test_parse_layout_accepts_the_boundary_values():
    value = layout_value()
    value['use'].update(member='IOUse_Before_Redefinitions_PRO_Detail.xlsx', zero_marker='...',
                        code_row=1, title_row=0, first_row=2, header_rows=[],
                        code_column=1, title_column=0, first_column=2)
    value['concordance'].update(partial_marker=None, no_member=['', 'n.a.'],
                                separators=[', ', ';'], continuation=True)
    layout = bea_io_layout.parse_layout(value)
    assert layout.use.member == 'IOUse_Before_Redefinitions_PRO_Detail.xlsx'
    assert layout.use.zero_marker == '...'
    assert layout.concordance.partial_marker is None
    assert layout.concordance.separators == (', ', ';')
    assert layout.concordance.continuation is True
    assert bea_io_layout.parse_layout(bea_io_layout.layout_json(layout)) == layout


def test_registers_grouped_detail_rows_and_resolved_trailing_totals():
    value = grouped_layout_value()
    layout = bea_io_layout.parse_layout(value)
    assert bea_io_layout.layout_json(layout) == value
    assert layout.concordance.group_through_column == 4
    assert layout.concordance.separators == ()
    assert layout.concordance.footer == tuple(tuple(row) for row in value['concordance']['footer'])
    signatures = [(item.position, item.code, item.source_code)
                  for item in layout.use.trailing_totals]
    assert signatures == [(7, 'T004', None), (8, 'T007', None)]


@pytest.mark.parametrize('fields', [
    {'group_through_column': 3}, {'group_through_column': 6}, {'continuation': True},
    {'separators': [',']}, {'footer': []}, {'footer': [[]]},
    {'footer': [[None, None, None, 'Data in detail column']]},
    {'footer': [[None] * 6 + ['111110']]}, {'no_member': ['', 'n.a.']},
])
def test_grouped_registration_requires_one_member_per_row_and_explicit_notes(fields):
    value = grouped_layout_value()
    value['concordance'].update(fields)
    with pytest.raises(ValueError, match='grouped'):
        bea_io_layout.parse_layout(value)


@pytest.mark.parametrize('fields', [
    {'position': 7}, {'position': 9}, {'code': 'T004'}, {'code': 'F01000'},
    {'code': 'T001'}, {'source_code': 'T007'}, {'title': 'Total final uses'},
    {'provenance': []}, {'provenance': ['']}, {'provenance': ['book', 'book']},
])
def test_trailing_total_registration_requires_distinct_positions_titles_codes_and_sources(fields):
    value = grouped_layout_value()
    value['use']['trailing_totals'][1].update(fields)
    with pytest.raises(ValueError, match='trailing total'):
        bea_io_layout.parse_layout(value)


def test_legacy_layouts_without_extensions_still_round_trip():
    value = layout_value()
    value['concordance'].pop('group_through_column', None)
    value['concordance'].pop('footer', None)
    value['use'].pop('trailing_totals', None)
    assert bea_io_layout.parse_layout(value) == TEST_LAYOUT


def _set(part: str, **fields):
    def change(value):
        value[part].update(fields)
    return change


def _drop(part: str, key: str):
    def change(value):
        del value[part][key]
    return change


REFUSALS = {
    'version': (lambda value: value.update(version='bea-io-layout-v2'), 'version'),
    'top_level_keys': (lambda value: value.update(extra=1), 'keys differ'),
    'use_keys': (_drop('use', 'footer'), 'keys differ'),
    'concordance_keys': (_set('concordance', extra=None), 'keys differ'),
    'row_role': (_set('use', row_roles={'T005': 'total', 'V00100': 'final_demand'}),
                 'role is not registered'),
    'column_role': (_set('use', column_roles={'T001': 'total', 'F01000': 'value_added'}),
                    'role is not registered'),
    'total_row_unregistered': (_set('use', intermediate_total_row='T006'),
                               'intermediate total'),
    'total_row_not_a_total': (
        _set('use', row_roles={'T005': 'value_added', 'V00100': 'value_added'}),
        'intermediate total'),
    'total_column_unregistered': (_set('use', intermediate_total_column='T004'),
                                  'intermediate total'),
    'total_column_not_a_total': (
        _set('use', column_roles={'T001': 'final_demand', 'F01000': 'final_demand'}),
        'intermediate total'),
    'code_row_is_title_row': (_set('use', code_row=4), 'rows'),
    'code_row_is_first_row': (_set('use', code_row=5), 'rows'),
    'title_row_is_first_row': (_set('use', title_row=5), 'rows'),
    'code_row_after_first_row': (_set('use', code_row=6), 'rows'),
    'title_row_after_first_row': (_set('use', title_row=7), 'rows'),
    'code_column_is_title_column': (_set('use', code_column=1), 'columns'),
    'code_column_is_first_column': (_set('use', code_column=2), 'columns'),
    'title_column_after_first_column': (_set('use', title_column=3), 'columns'),
    'zero_marker_digit': (_set('use', zero_marker='0'), 'zero marker'),
    'zero_marker_inner_digit': (_set('use', zero_marker='(1)'), 'zero marker'),
    'zero_marker_not_a_string': (_set('use', zero_marker=None), 'wrong type'),
    'concordance_columns': (_set('concordance', naics_column=3), 'columns overlap'),
    'no_separators': (_set('concordance', separators=[]), 'separators'),
    'empty_separator': (_set('concordance', separators=[', ', '']), 'separators'),
    'repeated_separator': (_set('concordance', separators=[', ', ', ']), 'separators'),
    'empty_partial_marker': (_set('concordance', partial_marker=''), 'partial marker'),
    'digit_partial_marker': (_set('concordance', partial_marker='*1'), 'partial marker'),
    'separator_in_partial_marker': (_set('concordance', partial_marker='*, '),
                                    'partial marker'),
    'unstripped_no_member': (_set('concordance', no_member=['n.a. ']), 'no-member'),
    'leading_space_no_member': (_set('concordance', no_member=[' n.a.']), 'no-member'),
    'continuation_not_boolean': (_set('concordance', continuation=0), 'wrong type'),
    'index_boolean': (_set('use', first_column=True), 'wrong type'),
    'index_negative': (_set('concordance', code_column=-1), 'wrong type'),
    'index_text': (_set('use', code_row='3'), 'wrong type'),
    'sheet_empty': (_set('use', sheet=''), 'wrong type'),
    'member_empty': (_set('concordance', member=''), 'wrong type'),
    'header_row_not_a_list': (_set('use', header_rows=[['a'], 'b', []]), 'wrong type'),
    'header_cell_number': (_set('concordance', header_rows=[[1], [], []]), 'wrong type'),
    'roles_not_an_object': (_set('use', row_roles=[['T005', 'total']]), 'wrong type'),
    'separators_not_strings': (_set('concordance', separators=[', ', 1]), 'wrong type'),
}


@pytest.mark.parametrize('case', sorted(REFUSALS))
def test_parse_layout_refuses(case):
    change, message = REFUSALS[case]
    value = layout_value()
    change(value)
    with pytest.raises(ValueError, match=message):
        bea_io_layout.parse_layout(value)


def test_parse_layout_refuses_a_value_that_is_not_an_object():
    with pytest.raises(ValueError, match='keys differ'):
        bea_io_layout.parse_layout([])
    value = layout_value()
    value['use'] = []
    with pytest.raises(ValueError, match='keys differ'):
        bea_io_layout.parse_layout(value)


def test_load_layout_refuses_a_missing_file(tmp_path):
    with pytest.raises(ValueError, match='^production BEA layout is not recorded$'):
        bea_io_layout.load_layout(tmp_path / 'bea_io_layout.json')


def test_production_layout_is_recorded():
    layout = bea_io_layout.load_layout()
    use = layout.use
    assert use.member == 'IOUse_Before_Redefinitions_PRO_2017_Detail.xlsx'
    assert use.sheet == '2017'
    assert use.row_roles[use.intermediate_total_row] == 'total'
    assert use.column_roles[use.intermediate_total_column] == 'total'
    assert (use.intermediate_total_row, use.intermediate_total_column) == ('T005', 'T001')
    assert [(item.source_code, item.code) for item in use.trailing_totals] == [
        (None, 'T004'), (None, 'T007')]
    assert layout.concordance.sheet == 'NAICS Codes'
    assert layout.concordance.group_through_column == layout.concordance.code_column + 1
    assert layout.concordance.separators == ()


def test_load_layout_reads_a_recorded_file(tmp_path):
    file = tmp_path / 'bea_io_layout.json'
    file.write_text(json.dumps(bea_io_layout.layout_json(TEST_LAYOUT)), encoding='utf-8')
    assert bea_io_layout.load_layout(file) == TEST_LAYOUT


def test_trim_drops_only_trailing_empty_cells():
    assert bea_io_layout.trim(('a', None, '', 'b', None, '')) == ('a', None, '', 'b')
    assert bea_io_layout.trim((None, 'a')) == (None, 'a')
    assert bea_io_layout.trim((None, '', None)) == ()
    assert bea_io_layout.trim(()) == ()
    assert bea_io_layout.trim(['a', ' ']) == ('a', ' ')


SHEET = [['Code', 'Title'], ['111CA', 12, None, Stored('1234.5678901234567')]]


def test_workbook_rows_reads_a_zip_member_and_refuses_a_missing_one(tmp_path):
    workbook = tmp_path / 'use.xlsx'
    write_workbook(workbook, {'Other': [['x']], 'Use': SHEET})
    archive = tmp_path / 'AllTablesIO.zip'
    write_zip(archive, {'Readme.txt': b'synthetic', 'IOUse.xlsx': workbook.read_bytes()})
    expected = [('Code', 'Title', None, None), ('111CA', '12', None, '1234.567890123')]
    assert bea_io_layout.workbook_rows(archive, 'IOUse.xlsx', 'Use') == expected
    assert bea_io_layout.workbook_rows(workbook, None, 'Use') == expected
    assert bea_io_layout.workbook_bytes(archive, 'IOUse.xlsx') == workbook.read_bytes()
    assert bea_io_layout.workbook_bytes(workbook, None) == workbook.read_bytes()
    for member in ('iouse.xlsx', 'Use.xlsx', 'IOUse.xlsx/'):
        with pytest.raises(ValueError, match='member'):
            bea_io_layout.workbook_rows(archive, member, 'Use')


def test_workbook_bytes_refuses_a_repeated_member_and_a_file_that_is_not_a_zip(tmp_path):
    archive = tmp_path / 'twice.zip'
    with warnings.catch_warnings(), ZipFile(archive, 'w') as output:
        warnings.simplefilter('ignore')
        output.writestr('IOUse.xlsx', b'first')
        output.writestr('IOUse.xlsx', b'second')
    with pytest.raises(ValueError, match='member'):
        bea_io_layout.workbook_bytes(archive, 'IOUse.xlsx')
    text = tmp_path / 'plain.xlsx'
    text.write_bytes(b'not a ZIP archive')
    with pytest.raises(ValueError, match='ZIP'):
        bea_io_layout.workbook_bytes(text, 'IOUse.xlsx')


def test_workbook_rows_and_floats_refuse_a_missing_sheet_and_unreadable_bytes(tmp_path):
    workbook = tmp_path / 'use.xlsx'
    write_workbook(workbook, {'Use': SHEET})
    garbage = tmp_path / 'garbage.xlsx'
    garbage.write_bytes(b'not a workbook')
    for read in (bea_io_layout.workbook_rows, bea_io_layout.workbook_floats):
        with pytest.raises(ValueError, match='sheet cannot be read'):
            read(workbook, None, 'Missing')
        with pytest.raises(ValueError, match='sheet cannot be read'):
            read(garbage, None, 'Use')


def test_workbook_floats_read_the_exact_double_of_each_numeric_cell(tmp_path):
    workbook = tmp_path / 'use.xlsx'
    write_workbook(workbook, {'Use': SHEET + [['12', Stored('12345678901234567890'), '1E-3']]})
    archive = tmp_path / 'AllTablesIO.zip'
    write_zip(archive, {'IOUse.xlsx': workbook.read_bytes()})
    floats = bea_io_layout.workbook_floats(archive, 'IOUse.xlsx', 'Use')
    assert floats == [(None, None, None, None), (None, 12.0, None, 1234.5678901234567),
                      (12.0, 12345678901234567890.0, 0.001, None)]
    assert floats == bea_io_layout.workbook_floats(workbook, None, 'Use')


ERROR = RawCell(' t="e"', '<v>#N/A</v>')
UNCACHED = RawCell('', '<f>SUM(1,2)</f>')


def test_unreadable_cells_counts_error_and_uncached_formula_cells(tmp_path):
    workbook = tmp_path / 'cells.xlsx'
    write_workbook(workbook, {'Other': [[ERROR, UNCACHED, ERROR]], 'Use': [
        ['Code', ERROR, RawCell(' t="b"', '<v>1</v>'), 5],
        ['x', RawCell(' t="e"', '<v>#DIV/0!</v>'), RawCell(' t="b"', '<v>0</v>'),
         RawCell(' t="str"', '<v>7.5</v>')],
        [UNCACHED, RawCell('', '<f>SUM(1,2)</f><v>3</v>'),
         RawCell(' t="e"', '<f>1/0</f><v>#DIV/0!</v>'), RawCell(' t="e"', '<f>1/0</f>')]]})
    # fastexcel shows none of the five: each reads None in both modes.
    assert bea_io_layout.workbook_rows(workbook, None, 'Use') == [
        ('Code', None, 'true', '5'), ('x', None, 'false', '7.5'), (None, '3', None, None)]
    assert bea_io_layout.unreadable_cells(workbook, None, 'Use') == 5
    assert bea_io_layout.unreadable_cells(workbook, None, 'Other') == 3
    archive = tmp_path / 'AllTablesIO.zip'
    write_zip(archive, {'Readme.txt': b'synthetic', 'IOUse.xlsx': workbook.read_bytes()})
    assert bea_io_layout.unreadable_cells(archive, 'IOUse.xlsx', 'Use') == 5
    clean = tmp_path / 'clean.xlsx'
    write_workbook(clean, {'Use': SHEET})
    assert bea_io_layout.unreadable_cells(clean, None, 'Use') == 0


TRANSITIONAL = ('http://schemas.openxmlformats.org/spreadsheetml/2006/main',
                'http://schemas.openxmlformats.org/officeDocument/2006/relationships')
STRICT = ('http://purl.oclc.org/ooxml/spreadsheetml/main',
          'http://purl.oclc.org/ooxml/officeDocument/relationships')
PACKAGE = 'http://schemas.openxmlformats.org/package/2006/relationships'
SHEET_XML = ('<x:worksheet xmlns:x="{main}"><x:sheetData><x:row r="1">'
             '<x:c r="A1" t="e"><x:v>#N/A</x:v></x:c><x:c r="B1"><x:f>1</x:f></x:c>'
             '<x:c r="C1"><x:v>2</x:v></x:c></x:row></x:sheetData></x:worksheet>')


def raw_workbook(file: Path, *, names=(TRANSITIONAL[0], TRANSITIONAL[1]), sheets=None,
                 relationships=None, parts=None) -> Path:
    '''An XLSX written part by part, with prefixed namespaces, for unreadable_cells.'''
    main, relationship = names
    sheets = sheets if sheets is not None else '<x:sheet name="Use" sheetId="1" r:id="rId7"/>'
    relationships = relationships if relationships is not None else (
        '<Relationship Id="rId7" Type="t" Target="worksheets/sheet1.xml"/>')
    members = {
        'xl/workbook.xml': (f'<x:workbook xmlns:x="{main}" xmlns:r="{relationship}">'
                            f'<x:sheets>{sheets}</x:sheets></x:workbook>').encode(),
        'xl/_rels/workbook.xml.rels': (f'<Relationships xmlns="{PACKAGE}">{relationships}'
                                       '</Relationships>').encode(),
        'xl/worksheets/sheet1.xml': SHEET_XML.format(main=main).encode(),
    }
    members.update(parts or {})
    write_zip(file, {name: body for name, body in members.items() if body is not None})
    return file


def test_unreadable_cells_resolve_targets_and_namespaces(tmp_path):
    assert bea_io_layout.unreadable_cells(raw_workbook(tmp_path / 'a.xlsx'), None, 'Use') == 2
    absolute = raw_workbook(tmp_path / 'b.xlsx', relationships=(
        '<Relationship Id="rId7" Type="t" Target="/xl/worksheets/sheet1.xml"/>'))
    assert bea_io_layout.unreadable_cells(absolute, None, 'Use') == 2
    strict = raw_workbook(tmp_path / 'c.xlsx', names=STRICT)
    assert bea_io_layout.unreadable_cells(strict, None, 'Use') == 2
    other = raw_workbook(tmp_path / 'd.xlsx', sheets=(
        '<x:sheet name="First" sheetId="1" r:id="rId1"/>'
        '<x:sheet name="Use" sheetId="2" r:id="rId7"/>'), relationships=(
        '<Relationship Id="rId1" Type="t" Target="worksheets/empty.xml"/>'
        '<Relationship Id="rId7" Type="t" Target="worksheets/sheet1.xml"/>'), parts={
        'xl/worksheets/empty.xml': f'<worksheet xmlns="{TRANSITIONAL[0]}"/>'.encode()})
    assert bea_io_layout.unreadable_cells(other, None, 'Use') == 2
    assert bea_io_layout.unreadable_cells(other, None, 'First') == 0


STRUCTURE_DEFECTS = {
    'missing_sheet': {'sheets': '<x:sheet name="Other" sheetId="1" r:id="rId7"/>'},
    'repeated_sheet': {'sheets': '<x:sheet name="Use" sheetId="1" r:id="rId7"/>' * 2},
    'sheet_without_relationship_id': {'sheets': '<x:sheet name="Use" sheetId="1" id="rId7"/>'},
    'missing_relationship': {'relationships': (
        '<Relationship Id="rId8" Type="t" Target="worksheets/sheet1.xml"/>')},
    'repeated_relationship': {'relationships': (
        '<Relationship Id="rId7" Type="t" Target="worksheets/sheet1.xml"/>' * 2)},
    'relationship_without_target': {'relationships': '<Relationship Id="rId7" Type="t"/>'},
    'missing_part': {'relationships': (
        '<Relationship Id="rId7" Type="t" Target="worksheets/sheet9.xml"/>')},
    'missing_workbook': {'parts': {'xl/workbook.xml': None}},
    'missing_relationships_part': {'parts': {'xl/_rels/workbook.xml.rels': None}},
    'broken_worksheet': {'parts': {'xl/worksheets/sheet1.xml': b'<x:worksheet'}},
    'broken_workbook': {'parts': {'xl/workbook.xml': b'<workbook><sheets>'}},
}


@pytest.mark.parametrize('defect', sorted(STRUCTURE_DEFECTS))
def test_unreadable_cells_refuses_an_unexpected_workbook_structure(defect, tmp_path):
    file = raw_workbook(tmp_path / 'w.xlsx', **STRUCTURE_DEFECTS[defect])
    with pytest.raises(ValueError, match='workbook'):
        bea_io_layout.unreadable_cells(file, None, 'Use')


def test_unreadable_cells_refuses_a_file_that_is_not_an_xlsx(tmp_path):
    text = tmp_path / 'plain.xlsx'
    text.write_bytes(b'not a workbook')
    with pytest.raises(ValueError, match='XLSX'):
        bea_io_layout.unreadable_cells(text, None, 'Use')
    archive = tmp_path / 'AllTablesIO.zip'
    write_zip(archive, {'IOUse.xlsx': b'not a workbook'})
    with pytest.raises(ValueError, match='XLSX'):
        bea_io_layout.unreadable_cells(archive, 'IOUse.xlsx', 'Use')
    with pytest.raises(ValueError, match='member'):
        bea_io_layout.unreadable_cells(archive, 'Other.xlsx', 'Use')
