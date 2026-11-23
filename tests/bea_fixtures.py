'''Synthetic BEA workbooks and ZIP archives for the Stage 15 tests.

The workbooks are made-up cells, never BEA data. Fixture results show software readiness and
are never benchmarks.
'''

from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

NAMESPACE = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
RELATIONSHIPS = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOCUMENT_RELATIONSHIPS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


@dataclass(frozen=True)
class Stored:
    '''A numeric cell whose `<v>` text is written verbatim.'''

    text: str


Cell = str | int | float | Stored | None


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
    cells, and `None` is an empty cell.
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
