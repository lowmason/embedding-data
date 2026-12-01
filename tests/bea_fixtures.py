'''Synthetic BEA workbooks and ZIP archives for the Stage 15 tests.

The workbooks are made-up cells, never BEA data. Fixture results show software readiness and
are never benchmarks.
'''

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from embedding_data import bea_io_layout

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
