'''Synthetic BEA workbooks and ZIP archives for the Stage 15 tests.

The workbooks are made-up cells, never BEA data. Fixture results show software readiness and
are never benchmarks.
'''

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

import polars as pl

from embedding_data import bea_io_layout, bea_io_raw, bea_io_selection

NAMESPACE = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
RELATIONSHIPS = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOCUMENT_RELATIONSHIPS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


@dataclass(frozen=True)
class Stored:
    '''A numeric cell whose `<v>` text is written verbatim.'''

    text: str


@dataclass(frozen=True)
class RawCell:
    '''A cell written as raw XML: `<c r="..."` + attributes + `>` + body + `</c>`.

    It writes the cells that the other forms cannot: errors (`' t="e"'`, `'<v>#N/A</v>'`),
    Booleans (`' t="b"'`, `'<v>1</v>'`) and formulas with or without a cached `<v>`.
    '''

    attributes: str
    body: str


Cell = str | int | float | Stored | RawCell | None


def column_letters(index: int) -> str:
    '''The spreadsheet column letters of a zero-based index: 0 is A, 25 is Z, 26 is AA.'''
    letters = ''
    number = index + 1
    while number:
        number, remainder = divmod(number - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _cell(reference: str, value: Cell) -> str:
    if value is None:
        return ''
    if isinstance(value, RawCell):
        return f'<c r="{reference}"{value.attributes}>{value.body}</c>'
    if isinstance(value, str):
        return (f'<c r="{reference}" t="inlineStr"><is>'
                f'<t xml:space="preserve">{escape(value)}</t></is></c>')
    if isinstance(value, Stored):
        text = value.text
    elif isinstance(value, float):
        text = repr(value)
    elif isinstance(value, bool):
        raise TypeError('a boolean is not a workbook cell')
    else:
        text = str(value)
    return f'<c r="{reference}"><v>{escape(text)}</v></c>'


def _sheet_xml(rows: list[list[Cell]]) -> str:
    sheet_rows = []
    for number, row in enumerate(rows, 1):
        cells = ''.join(
            _cell(f'{column_letters(index)}{number}', value) for index, value in enumerate(row))
        sheet_rows.append(f'<row r="{number}">{cells}</row>')
    return (f'<worksheet xmlns="{NAMESPACE}"><sheetData>' + ''.join(sheet_rows)
            + '</sheetData></worksheet>')


def write_workbook(file: Path, sheets: dict[str, list[list[Cell]]]) -> None:
    '''Write an XLSX with one worksheet per entry of `sheets`, in order.

    A `str` is an inline string, an `int`, a `float` (its `repr`) and a `Stored` are numeric
    cells, a `RawCell` is its own XML, and `None` is an empty cell.
    '''
    names = list(sheets)
    overrides = ''.join(
        f'<Override PartName="/xl/worksheets/sheet{number}.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for number in range(1, len(names) + 1))
    entries = ''.join(
        f'<sheet name="{escape(name, {chr(34): "&quot;"})}" sheetId="{number}" '
        f'r:id="rId{number}"/>' for number, name in enumerate(names, 1))
    relations = ''.join(
        f'<Relationship Id="rId{number}" Type="{DOCUMENT_RELATIONSHIPS}/worksheet" '
        f'Target="worksheets/sheet{number}.xml"/>' for number in range(1, len(names) + 1))
    with ZipFile(file, 'w', ZIP_DEFLATED) as archive:
        archive.writestr(
            '[Content_Types].xml',
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/'
            'vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            f'{overrides}</Types>')
        archive.writestr(
            '_rels/.rels',
            f'<Relationships xmlns="{RELATIONSHIPS}"><Relationship Id="rId1" '
            f'Type="{DOCUMENT_RELATIONSHIPS}/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')
        archive.writestr(
            'xl/workbook.xml',
            f'<workbook xmlns="{NAMESPACE}" xmlns:r="{DOCUMENT_RELATIONSHIPS}">'
            f'<sheets>{entries}</sheets></workbook>')
        archive.writestr(
            'xl/_rels/workbook.xml.rels',
            f'<Relationships xmlns="{RELATIONSHIPS}">{relations}</Relationships>')
        for number, name in enumerate(names, 1):
            archive.writestr(f'xl/worksheets/sheet{number}.xml', _sheet_xml(sheets[name]))


def write_zip(file: Path, members: dict[str, bytes]) -> None:
    '''Write a ZIP archive that holds each member, in order.'''
    with ZipFile(file, 'w', ZIP_DEFLATED) as archive:
        for name, body in members.items():
            archive.writestr(name, body)


# A small synthetic layout. Its header row 0 and its code column 0 hold text, so fastexcel's
# used range starts at A1 and every index is a sheet position.
TEST_LAYOUT = bea_io_layout.Layout(
    use=bea_io_layout.UseLayout(
        member=None,
        sheet='Use',
        header_rows=(('The use of commodities by industries, synthetic',),
                     ('Millions of dollars, not BEA data',), ()),
        code_row=3,
        title_row=4,
        code_column=0,
        title_column=1,
        first_row=5,
        first_column=2,
        row_roles={'T005': 'total', 'V00100': 'value_added'},
        column_roles={'T001': 'total', 'F01000': 'final_demand'},
        intermediate_total_row='T005',
        intermediate_total_column='T001',
        footer=(('Note. Synthetic cells for the Stage 15 tests.',),),
        zero_marker='',
    ),
    concordance=bea_io_layout.ConcordanceLayout(
        member=None,
        sheet='NAICS Codes',
        header_rows=(('BEA codes and the NAICS concordance, synthetic',), (),
                     ('Sector', 'Summary', 'U.Summary', 'Detail', 'Title', 'Notes',
                      'Related 2017 NAICS Codes')),
        code_column=3,
        naics_column=6,
        first_row=3,
        separators=(', ',),
        partial_marker='*',
        no_member=('n.a.',),
        continuation=False,
    ),
)


def grouped_layout_value(layout=TEST_LAYOUT) -> dict:
    '''A synthetic register with repeated detail codes and two blank-coded totals.'''
    value = bea_io_layout.layout_json(layout)
    use = value['use']
    use['trailing_totals'] = [
        {'position': 7, 'source_code': None, 'title': 'Total final uses', 'code': 'T004',
         'provenance': ['Companion A H5:H6', 'Companion B H5:H6']},
        {'position': 8, 'source_code': None, 'title': 'Total commodity output', 'code': 'T007',
         'provenance': ['Companion A I5:I6', 'Companion B I5:I6']},
    ]
    use['column_roles'].update(T004='total', T007='total')
    value['concordance'].update(
        group_through_column=4, separators=[],
        footer=[['n.a. No published member.'], ['* Shared or partial membership.']])
    return value


def _exact(value: Cell) -> Decimal | None:
    '''The number that a cell holds, or None for text.'''
    if isinstance(value, bool):
        raise TypeError('a boolean is not a workbook cell')
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(repr(value))
    if isinstance(value, Stored):
        return Decimal(repr(float(value.text)))
    return None


def _total(values: list[Cell]) -> Stored:
    numbers = [number for number in map(_exact, values) if number is not None]
    return Stored(format(sum(numbers, Decimal(0)), 'f'))


def use_sheet(commodities: dict[str, str], industries: dict[str, str],
              cells: dict[tuple[str, str], Cell], extra: dict[tuple[str, str], Cell],
              layout: bea_io_layout.UseLayout) -> list[list[Cell]]:
    '''Lay a synthetic Use table out in layout: header rows, the block, a blank row, the footer.

    The block has the commodity rows, then every registered row, and the industry columns,
    then every registered column, each in its given order. An interior cell is `cells`, or
    the zero form (an empty cell for the zero marker `''`, else the marker). The
    intermediate totals are the sums of the numeric interior cells of their line, and the
    corner is the sum of every one. `extra` sets any cell, a total included. Every other
    registered cell is the zero form.
    '''
    row_codes = [*commodities, *layout.row_roles]
    trailing = {item.code: item for item in layout.trailing_totals}
    coded = [*industries, *(code for code in layout.column_roles if code not in trailing)]
    if trailing and layout.first_column + len(coded) != layout.trailing_totals[0].position:
        raise ValueError('the synthetic coded columns must reach the registered trailing totals')
    column_codes = [*coded, *trailing]
    if any(row not in commodities or column not in industries for row, column in cells):
        raise ValueError('cells hold interior cells only')
    if len(layout.header_rows) != layout.first_row - 2:
        raise ValueError('the layout does not place every header row')
    zero = None if layout.zero_marker == '' else layout.zero_marker
    total_row, total_column = layout.intermediate_total_row, layout.intermediate_total_column

    def value(row: str, column: str) -> Cell:
        if (row, column) in extra:
            return extra[row, column]
        if row in commodities and column in industries:
            return cells.get((row, column), zero)
        if row in commodities and column == total_column:
            return _total([cells[key] for key in cells if key[0] == row])
        if row == total_row and column in industries:
            return _total([cells[key] for key in cells if key[1] == column])
        if row == total_row and column == total_column:
            return _total(list(cells.values()))
        return zero

    width = layout.first_column + len(column_codes)
    headers = iter(layout.header_rows)
    sheet: list[list[Cell]] = []
    for index in range(layout.first_row):
        if index == layout.code_row:
            sheet.append([None] * layout.first_column + coded
                         + [item.source_code for item in layout.trailing_totals])
        elif index == layout.title_row:
            sheet.append([None] * layout.first_column
                         + [industries.get(code, f'Line {code}') for code in coded]
                         + [item.title for item in layout.trailing_totals])
        else:
            sheet.append(list(next(headers)))
    for code in row_codes:
        row: list[Cell] = [None] * width
        row[layout.code_column] = code
        row[layout.title_column] = commodities.get(code, f'Line {code}')
        for offset, column in enumerate(column_codes):
            row[layout.first_column + offset] = value(code, column)
        sheet.append(row)
    sheet.append([])
    sheet.extend(list(row) for row in layout.footer)
    return sheet


V12_SNAPSHOT = date(2026, 11, 24)
V12_RUNS = ('v12_first', 'v12_second')
_V12_GROUPED, _V12_SHARED, _V12_SPECIAL = '111111', '111112', 'S00101'


def _v12_naics(codes: bea_io_selection.SelectedCodes) -> tuple[str, str]:
    leaves = set(codes.nodes_2017.filter(pl.col('level') == 'national_industry')['code'])
    split = set(codes.crosswalk.filter(pl.col('link_type') == '1:m')['source_code'])
    member = min(leaves & split)
    prefix = min(code for code in codes.nodes_2017['code']
                 if len(code) == 5 and any(leaf.startswith(code) for leaf in leaves)
                 and not member.startswith(code))
    return member, prefix


def _v12_use(layout: bea_io_layout.UseLayout) -> list[list[Cell]]:
    commodities = {_V12_GROUPED: 'Grouped commodity', _V12_SHARED: 'Shared commodity',
                   _V12_SPECIAL: 'Special commodity'}
    industries = {_V12_GROUPED: 'Grouped industry', _V12_SHARED: 'Shared industry'}
    trailing = {total.code for total in layout.trailing_totals}
    width = layout.trailing_totals[0].position - layout.first_column
    padding = width - len(layout.column_roles.keys() - trailing) - len(industries)
    industries.update((f'X{index:05d}', f'Empty industry {index}') for index in range(padding))

    cells = {
        (_V12_GROUPED, _V12_GROUPED): 4,
        (_V12_GROUPED, _V12_SHARED): 2,
        (_V12_SPECIAL, _V12_GROUPED): 0,
        (_V12_SPECIAL, _V12_SHARED): -1.5,
    }
    extra = {(row, _V12_GROUPED): 1 for row in layout.row_roles
             if row != layout.intermediate_total_row}
    extra.update({(_V12_GROUPED, column): 1 for column in layout.column_roles
                  if column not in trailing and column != layout.intermediate_total_column})
    extra.update({
        (_V12_SPECIAL, layout.intermediate_total_column): 0,
        (_V12_SPECIAL, 'T004'): 7,
        (_V12_SPECIAL, 'T007'): 11,
    })
    sheet = use_sheet(commodities, industries, cells, extra, layout)
    sheet[layout.first_row][layout.code_column] = int(_V12_GROUPED)
    return sheet


def _v12_concordance(
    layout: bea_io_layout.ConcordanceLayout, codes: bea_io_selection.SelectedCodes,
) -> list[list[Cell]]:
    member, prefix = _v12_naics(codes)
    rows: list[list[Cell]] = [list(row) for row in layout.header_rows]
    grouped: list[Cell] = ['11', 'Sector', '111', 'Summary', '1111', 'Underlying summary',
                          int(_V12_GROUPED), 'Grouped detail']
    rows.extend([
        [*grouped, 'GO1', 'First gross output detail', None, prefix, 'Short member'],
        [*grouped, 'GO2', 'Second gross output detail', None,
         member + (layout.partial_marker or ''), 'Shared split member'],
        [*grouped[:6], _V12_SHARED, 'Shared detail', 'GO3', 'Third gross output detail',
         None, int(member), 'Shared split member'],
        [*grouped[:6], _V12_SPECIAL, 'Special detail', 'GO4', 'Fourth gross output detail',
         None, layout.no_member[0], 'Special without a NAICS member'],
    ])
    rows.extend(list(row) for row in layout.footer)
    return rows


def _v12_files(directory: Path, codes: bea_io_selection.SelectedCodes) -> dict[str, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    layout = bea_io_layout.load_layout()
    files = {kind: directory / bea_io_raw.REGISTRY[kind].file_name for kind in bea_io_raw.KINDS}
    use_file = files['use-detail']
    use_sheets = {layout.use.sheet: _v12_use(layout.use)}
    if layout.use.member:
        with TemporaryDirectory(dir=directory) as scratch:
            workbook = Path(scratch) / layout.use.member
            write_workbook(workbook, use_sheets)
            write_zip(use_file, {layout.use.member: workbook.read_bytes()})
    else:
        write_workbook(use_file, use_sheets)
    write_workbook(files['concordance'], {
        layout.concordance.sheet: _v12_concordance(layout.concordance, codes),
    })
    return files


def _v12_codes(data_dir: Path, originals: Path) -> bea_io_selection.SelectedCodes:
    from tri_fixtures import seed_codes_bundle

    run, pin = seed_codes_bundle(data_dir, originals)
    return bea_io_selection.select_codes(data_dir, run, codes_outputs_sha256=pin)


def v12_files(directory: Path) -> dict[str, Path]:
    '''Write the two synthetic originals using NAICS members from a real fixture bundle.'''
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        return _v12_files(directory, _v12_codes(root / 'data', root / 'codes-originals'))


def run_bea_v12(tmp_path: Path, monkeypatch, cli_runner) -> dict:
    '''Run two detached verifications and compare both bundles through the offline CLI.'''
    import httpx
    from target_fixtures import forbid_external_access

    def no_client(*args, **kwargs):
        raise AssertionError('the BEA V12 fixture chain attempted external access')

    forbid_external_access(monkeypatch)
    monkeypatch.setattr(httpx.Client, '__init__', no_client)
    monkeypatch.setattr(httpx.AsyncClient, '__init__', no_client)

    from embedding_data.bea_io_tables import app

    monkeypatch.setattr(bea_io_raw, 'today', lambda: V12_SNAPSHOT)

    data_dir = tmp_path / 'data'
    codes = _v12_codes(data_dir, tmp_path / 'codes-originals')
    snapshot = ('--snapshot', V12_SNAPSHOT.isoformat())

    def invoke(*arguments: str):
        completed = cli_runner.invoke(app, [*arguments, '--data-dir', str(data_dir)])
        assert completed.exit_code == 0, completed.output
        assert completed.stderr == ''
        assert len(completed.stdout.splitlines()) == 1
        return json.loads(completed.stdout)

    for kind, file in _v12_files(tmp_path / 'originals', codes).items():
        imported = invoke('import-file', kind, str(file), *snapshot)
        assert data_dir / imported == bea_io_raw.raw_path(data_dir, kind, V12_SNAPSHOT)

    result = {'data_dir': data_dir}
    for name, run_id in zip(('first', 'second'), V12_RUNS, strict=True):
        built = invoke('build', run_id, *snapshot, '--codes-run', codes.codes_run,
                       '--codes-outputs-sha256', codes.codes_outputs_sha256)
        result[name] = data_dir / built['directory']
        result[name + '_pin'] = built['outputs_sha256']
        result[name + '_verification'] = invoke(
            'verify', run_id, '--outputs-sha256', built['outputs_sha256'])
    result['comparison'] = invoke('compare-runs', *V12_RUNS)
    return result
