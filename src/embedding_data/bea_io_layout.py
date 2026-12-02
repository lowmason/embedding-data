'''The BEA input-output workbook layout: its model, its JSON record and the workbook rows.

The spec's registry constant is the committed JSON file `bea_io_layout.json` beside this
module (Settled Default 1), in `layout_json` form: one object with `version`, `use` and
`concordance`. Row and column indexes are 0-based positions in the sheet as fastexcel reads
it with `header_row=None`. fastexcel returns the sheet's used range, so a leading empty row or
column is not returned and takes no index. `header_rows` holds every row before `first_row`
(for the Use table, other than the code and title rows), with trailing empty cells dropped.

Every cell is read as a string first, and codes stay strings: `workbook_rows`. But fastexcel
0.21.0 in string mode rounds a numeric cell that is not whole to 9 decimal places
(`1234.5678901234567` reads as `1234.567890123`), and prints a whole number as the exact
integer of its double (`12345678901234567890` reads as `12345678901234567168`). The Task 3
probe of 2026-11-23 measured this. So `workbook_floats` reads the same sheet again with
`dtypes='float'`, which returns the exact double of every numeric cell, and the Use reader
takes the value of each number from that read (owner decision on Task 3, option A).

Neither read can see an error cell (`t="e"`, such as `#N/A`) or a formula cell with no cached
value: both give None, the empty cell (Task 3 review, 2026-11-23). So `unreadable_cells`
counts them in the sheet's own XML, and the strict readers refuse a sheet that holds any.
The Use scan also locates them so its preflight cannot count them as blank zero cells.
'''

import io
import json
import posixpath
import re
import xml.etree.ElementTree as ElementTree
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import fastexcel

LAYOUT_VERSION = 'bea-io-layout-v1'
PRODUCTION_FILE = Path(__file__).with_name('bea_io_layout.json')
ROW_ROLES = ('value_added', 'total')
COLUMN_ROLES = ('final_demand', 'total')
DIGIT = re.compile('[0-9]')

Row = tuple[str | None, ...]


@dataclass(frozen=True)
class TrailingTotal:
    '''A blank-coded final Use column whose title and companion sources establish its code.'''

    position: int
    source_code: None
    title: str
    code: str
    provenance: tuple[str, ...]


@dataclass(frozen=True)
class UseLayout:
    '''Where the Use table sits in its sheet, and the codes and roles of its registered lines.'''

    member: str | None
    sheet: str
    header_rows: tuple[Row, ...]
    code_row: int
    title_row: int
    code_column: int
    title_column: int
    first_row: int
    first_column: int
    row_roles: dict[str, str]
    column_roles: dict[str, str]
    intermediate_total_row: str
    intermediate_total_column: str
    footer: tuple[Row, ...]
    zero_marker: str
    trailing_totals: tuple[TrailingTotal, ...] = ()


@dataclass(frozen=True)
class ConcordanceLayout:
    '''Where the concordance sits in its sheet, and the token forms of its NAICS cells.'''

    member: str | None
    sheet: str
    header_rows: tuple[Row, ...]
    code_column: int
    naics_column: int
    first_row: int
    separators: tuple[str, ...]
    partial_marker: str | None
    no_member: tuple[str, ...]
    continuation: bool
    group_through_column: int | None = None
    footer: tuple[Row, ...] = ()


@dataclass(frozen=True)
class Layout:
    use: UseLayout
    concordance: ConcordanceLayout


def _object(value, names: list[str], *, defaults: dict | None = None) -> dict:
    if defaults and isinstance(value, dict):
        value = defaults | value
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError('BEA layout keys differ')
    return value


def _type_error() -> ValueError:
    return ValueError('BEA layout field has the wrong type')


def _index(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _type_error()
    return value


def _string(value) -> str:
    if not isinstance(value, str):
        raise _type_error()
    return value


def _name(value) -> str:
    if _string(value) == '':
        raise _type_error()
    return value


def _member(value) -> str | None:
    return None if value is None else _name(value)


def _strings(value) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise _type_error()
    return tuple(_string(item) for item in value)


def _rows(value) -> tuple[Row, ...]:
    if not isinstance(value, list) or not all(isinstance(row, list) for row in value):
        raise _type_error()
    if not all(cell is None or isinstance(cell, str) for row in value for cell in row):
        raise _type_error()
    return tuple(tuple(row) for row in value)


def _roles(value) -> dict[str, str]:
    if not isinstance(value, dict):
        raise _type_error()
    return {_name(code): _string(role) for code, role in value.items()}


def _boolean(value) -> bool:
    if not isinstance(value, bool):
        raise _type_error()
    return value


def _trailing_totals(value) -> tuple[TrailingTotal, ...]:
    if not isinstance(value, list):
        raise _type_error()
    totals = []
    for item in value:
        item = _object(item, [field.name for field in fields(TrailingTotal)])
        sources = _strings(item['provenance'])
        if (item['source_code'] is not None or not sources or not all(s.strip() for s in sources)
                or len(sources) != len(set(sources))):
            raise ValueError('BEA trailing total requires a blank source code and provenance')
        totals.append(TrailingTotal(position=_index(item['position']), source_code=None,
                                    title=_name(item['title']), code=_name(item['code']),
                                    provenance=sources))
    return tuple(totals)


def _use(value) -> UseLayout:
    value = _object(value, [field.name for field in fields(UseLayout)],
                    defaults={'trailing_totals': []})
    layout = UseLayout(
        member=_member(value['member']),
        sheet=_name(value['sheet']),
        header_rows=_rows(value['header_rows']),
        code_row=_index(value['code_row']),
        title_row=_index(value['title_row']),
        code_column=_index(value['code_column']),
        title_column=_index(value['title_column']),
        first_row=_index(value['first_row']),
        first_column=_index(value['first_column']),
        row_roles=_roles(value['row_roles']),
        column_roles=_roles(value['column_roles']),
        intermediate_total_row=_name(value['intermediate_total_row']),
        intermediate_total_column=_name(value['intermediate_total_column']),
        footer=_rows(value['footer']),
        zero_marker=_string(value['zero_marker']),
        trailing_totals=_trailing_totals(value['trailing_totals']),
    )
    if (any(role not in ROW_ROLES for role in layout.row_roles.values())
            or any(role not in COLUMN_ROLES for role in layout.column_roles.values())):
        raise ValueError('BEA layout role is not registered')
    if (layout.row_roles.get(layout.intermediate_total_row) != 'total'
            or layout.column_roles.get(layout.intermediate_total_column) != 'total'):
        raise ValueError('BEA layout intermediate total is not a registered total')
    if (len({layout.code_row, layout.title_row, layout.first_row}) != 3
            or max(layout.code_row, layout.title_row) >= layout.first_row):
        raise ValueError('BEA layout code and title rows overlap or are not above the block')
    if (layout.code_column == layout.title_column
            or max(layout.code_column, layout.title_column) >= layout.first_column):
        raise ValueError('BEA layout code and title columns overlap or are not left of the block')
    if DIGIT.search(layout.zero_marker):
        raise ValueError('BEA layout zero marker holds a digit')
    totals = layout.trailing_totals
    if totals:
        codes = {item.code for item in totals}
        if (len(totals) != 2 or len(codes) != 2 or len({item.title for item in totals}) != 2
                or totals[0].position <= layout.first_column
                or totals[1].position != totals[0].position + 1
                or layout.intermediate_total_column in codes
                or any(layout.column_roles.get(code) != 'total' for code in codes)):
            raise ValueError('BEA trailing totals must be two distinct consecutive total columns')
    return layout


def _concordance(value) -> ConcordanceLayout:
    value = _object(value, [field.name for field in fields(ConcordanceLayout)],
                    defaults={'group_through_column': None, 'footer': []})
    marker = value['partial_marker']
    group = value['group_through_column']
    layout = ConcordanceLayout(
        member=_member(value['member']),
        sheet=_name(value['sheet']),
        header_rows=_rows(value['header_rows']),
        code_column=_index(value['code_column']),
        naics_column=_index(value['naics_column']),
        first_row=_index(value['first_row']),
        separators=_strings(value['separators']),
        partial_marker=None if marker is None else _string(marker),
        no_member=_strings(value['no_member']),
        continuation=_boolean(value['continuation']),
        group_through_column=None if group is None else _index(group),
        footer=_rows(value['footer']),
    )
    if layout.code_column == layout.naics_column:
        raise ValueError('BEA concordance columns overlap')
    separators = layout.separators
    if (group is None and not separators or '' in separators
            or len(set(separators)) != len(separators)):
        raise ValueError('BEA concordance separators are empty or repeated')
    marker = layout.partial_marker
    if marker is not None and (
            marker == '' or DIGIT.search(marker) or any(item in marker for item in separators)):
        raise ValueError('BEA concordance partial marker is invalid')
    if any(entry != entry.strip() for entry in layout.no_member):
        raise ValueError('BEA concordance no-member text has surrounding whitespace')
    if group is not None:
        if (group != layout.code_column + 1 or group >= layout.naics_column
                or layout.continuation or separators or '' in layout.no_member):
            raise ValueError('BEA grouped concordance needs metadata through the detail title'
                             ' and one explicit member or no-member text per row')
        if not layout.footer or any(
                not row or row != trim(row)
                or any(i < len(row) and row[i] not in (None, '')
                       for i in (layout.code_column, layout.naics_column))
                for row in layout.footer):
            raise ValueError('BEA grouped concordance needs explicit footer notes')
    elif layout.footer:
        raise ValueError('BEA concordance footer requires grouped detail rows')
    return layout


def parse_layout(value: dict) -> Layout:
    '''The layout that value records. Every departure from the record's rules is a ValueError.'''
    value = _object(value, ['version', 'use', 'concordance'])
    if value['version'] != LAYOUT_VERSION:
        raise ValueError(f'BEA layout version is not {LAYOUT_VERSION}')
    return Layout(use=_use(value['use']), concordance=_concordance(value['concordance']))


def layout_json(layout: Layout) -> dict:
    '''The JSON record of layout, with lists for tuples, as `json.loads` reads it back.'''
    use, concordance = asdict(layout.use), asdict(layout.concordance)
    if not layout.use.trailing_totals:
        del use['trailing_totals']
    if layout.concordance.group_through_column is None:
        del concordance['group_through_column'], concordance['footer']
    return json.loads(json.dumps({'version': LAYOUT_VERSION, 'use': use,
                                 'concordance': concordance}))


def load_layout(file: Path = PRODUCTION_FILE) -> Layout:
    if not Path(file).is_file():
        raise ValueError('production BEA layout is not recorded')
    return parse_layout(json.loads(Path(file).read_text(encoding='utf-8')))


def trim(row: tuple[str | None, ...]) -> tuple[str | None, ...]:
    '''row without its trailing empty cells (None and `''`).'''
    end = len(row)
    while end and row[end - 1] in (None, ''):
        end -= 1
    return tuple(row[:end])


def workbook_bytes(file: Path, member: str | None) -> bytes:
    '''The bytes of file, or of the one ZIP member of file with exactly that name.'''
    if member is None:
        return Path(file).read_bytes()
    try:
        with ZipFile(file) as archive:
            matches = [info for info in archive.infolist() if info.filename == member]
            if len(matches) != 1:
                raise ValueError('workbook member is missing or repeated')
            return archive.read(matches[0])
    except BadZipFile:
        raise ValueError('raw file is not a readable ZIP archive') from None


def _sheet(file: Path, member: str | None, sheet: str, dtypes: str) -> list[tuple]:
    body = workbook_bytes(file, member)
    try:
        workbook = fastexcel.read_excel(body)
        return workbook.load_sheet(
            sheet, header_row=None, dtypes=dtypes).to_polars().rows()
    except fastexcel.FastExcelError:
        raise ValueError('workbook sheet cannot be read') from None


def workbook_rows(file: Path, member: str | None,
                  sheet: str) -> list[tuple[str | None, ...]]:
    '''Every row of the sheet, each cell as fastexcel's string: the text of every cell.'''
    return _sheet(file, member, sheet, 'string')


def workbook_floats(file: Path, member: str | None,
                    sheet: str) -> list[tuple[float | None, ...]]:
    '''Every row of the sheet, each cell as fastexcel's float, in `workbook_rows`' positions.

    A numeric cell is its exact double. fastexcel also reads a string cell that spells a
    number (`'12'`, `'1E-3'`) as that number, so the string read decides which cells are
    numbers. Every other cell is None.
    '''
    return _sheet(file, member, sheet, 'float')


def _local(name: str) -> str:
    '''An XML tag or attribute name without its namespace.'''
    return name.rsplit('}', 1)[-1]


def _part(archive: ZipFile, name: str) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(archive.read(name))
    except (KeyError, ElementTree.ParseError):
        raise ValueError('workbook part is missing or unreadable') from None


def _one(items: list, what: str):
    if len(items) != 1:
        raise ValueError(f'workbook {what} is missing or repeated')
    return items[0]


def _worksheet_part(archive: ZipFile, sheet: str) -> str:
    '''The archive name of the worksheet part that the workbook names sheet.'''
    entry = _one([element for element in _part(archive, 'xl/workbook.xml').iter()
                  if _local(element.tag) == 'sheet' and element.get('name') == sheet], 'sheet')
    relation = _one([value for key, value in entry.attrib.items()
                     if key.startswith('{') and _local(key) == 'id'], 'sheet relationship id')
    target = _one([element.get('Target')
                   for element in _part(archive, 'xl/_rels/workbook.xml.rels').iter()
                   if _local(element.tag) == 'Relationship' and element.get('Id') == relation],
                  'sheet relationship')
    if target is None:
        raise ValueError('workbook sheet relationship has no target')
    if target.startswith('/'):
        return target[1:]
    return posixpath.normpath(posixpath.join('xl', target))


def _unreadable_references(body: bytes, sheet: str) -> list[str | None]:
    try:
        with ZipFile(io.BytesIO(body)) as archive:
            worksheet = _part(archive, _worksheet_part(archive, sheet))
    except BadZipFile:
        raise ValueError('workbook is not a readable XLSX archive') from None
    references = []
    for cell in worksheet.iter():
        if _local(cell.tag) != 'c':
            continue
        children = {_local(child.tag): child for child in cell}
        if (cell.get('t') == 'e' or 'f' in children
                and ('v' not in children or children['v'].text is None)):
            references.append(cell.get('r'))
    return references


def unreadable_cells(file: Path, member: str | None, sheet: str) -> int:
    '''Count worksheet errors and formulas with missing or empty cached values in the XML.'''
    return len(_unreadable_references(workbook_bytes(file, member), sheet))


def unreadable_positions(file: Path, member: str | None, sheet: str, *,
                         height: int) -> set[tuple[int, int]]:
    '''Unreadable cells relative to the used range of the ordinary fastexcel string read.'''
    body = workbook_bytes(file, member)
    references = _unreadable_references(body, sheet)
    if not references:
        return set()
    # skip_rows=0 retains physical rows above the used range. absolute_index retains the
    # original worksheet column. A formula outside the returned range still counts as an error.
    full = fastexcel.read_excel(body).load_sheet(sheet, header_row=None, skip_rows=0,
                                                dtypes='string')
    top = full.height - height
    left = full.selected_columns[0].absolute_index if full.selected_columns else 0
    positions = set()
    for reference in references:
        match = re.fullmatch(r'([A-Z]+)([1-9][0-9]*)', reference or '')
        if match is None:
            raise ValueError('unreadable workbook cell has no valid address')
        letters, row = match.groups()
        column = 0
        for letter in letters:
            column = column * 26 + ord(letter) - ord('A') + 1
        positions.add((int(row) - 1 - top, column - 1 - left))
    if len(positions) != len(references):
        raise ValueError('unreadable workbook cells have a repeated address')
    return positions
