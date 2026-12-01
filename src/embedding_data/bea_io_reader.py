'''Strict scans of the BEA Use table and the BEA-NAICS concordance, and the Use line gaps.

A scan never raises on data. It counts each departure from the layout as a problem, and it
lists each cell text or NAICS token that it cannot read. Its `unreadable_cells` problem is the
`bea_io_layout.unreadable_cells` count of the sheet: error cells and formula cells with no
cached value, which fastexcel reads as empty. `read_use` and `read_concordance` read a file
and refuse a scan with any problem, unknown text or unknown token.

Use table. Column codes run from `first_column` to the first empty code cell, followed by
any registered blank-coded totals at their exact positions and titles. Row codes run from
`first_row` to the first empty code cell. Every later row is footer. A registered code
takes its registered role, every other
row code is a commodity and every other column code an industry. A block cell is a number
when its string-mode text fully matches `NUMBER`. Its value is then the exact double of the
`dtypes='float'` read (`bea_io_layout` says why), and its text is
`format(Decimal(repr(value)), 'f')`, which the independent reconciler's `repr(float(v))`
equals. A cell is zero when its text equals the zero marker, so an empty cell is zero only
when the marker is `''`. Every other text is unknown.

Concordance. Legacy layouts split a NAICS cell on registered separators. A grouped layout
identifies consecutive detail rows by their metadata through the detail title and records
each distinct member on its own row. Only the registered notes may follow the detail rows.
Each member is 2 to 6 ASCII digits with an optional registered partial marker.

Line gaps compare each commodity row and each industry column with its published
intermediate total in exact decimal arithmetic (Settled Defaults 10 and 13). The context has
the largest precision, so no sum is rounded.
'''

import math
import re
from collections import Counter
from dataclasses import dataclass
from decimal import MAX_PREC, Context, Decimal, localcontext
from pathlib import Path

import polars as pl

from embedding_data.bea_io_layout import (
    ConcordanceLayout,
    UseLayout,
    trim,
    unreadable_cells,
    unreadable_positions,
    workbook_floats,
    workbook_rows,
)

NUMBER = re.compile(r'-?[0-9]+(\.[0-9]+)?')
USE_PROBLEMS = ('header_rows_differ', 'footer_differs', 'cells_right_of_block',
                'duplicate_codes', 'missing_registered_codes', 'blank_code_inside_block',
                'unreadable_cells')
CONCORDANCE_PROBLEMS = ('header_rows_differ', 'repeated_codes', 'unexplained_rows',
                        'blank_naics_cells', 'unreadable_cells')
LINE_SCHEMA = {'code': pl.String, 'title': pl.String, 'role': pl.String, 'position': pl.Int64}
CELL_SCHEMA = {'row_code': pl.String, 'column_code': pl.String, 'text': pl.String,
               'value': pl.Float64}
CODES_SCHEMA = {'bea_code': pl.String, 'naics_published': pl.List(pl.String)}
GAP_SCHEMA = {'line': pl.String, 'code': pl.String, 'cells': pl.Int64, 'total': pl.String,
              'gap': pl.String, 'within_bound': pl.Boolean, 'numeric_cells': pl.Int64,
              'component_sum': pl.String, 'within_nonzero_bound': pl.Boolean}
EXACT = Context(prec=MAX_PREC)


@dataclass(frozen=True)
class UseScan:
    '''The Use block as read: its lines, one row per block cell, and what does not fit.'''

    rows: pl.DataFrame
    columns: pl.DataFrame
    cells: pl.DataFrame
    problems: dict[str, int]
    unknown_texts: dict[str, int]


@dataclass(frozen=True)
class ConcordanceScan:
    '''The NAICS codes that the concordance lists for each detail code, and what does not fit.'''

    codes: pl.DataFrame
    problems: dict[str, int]
    unknown_tokens: dict[str, int]


def _empty(cell) -> bool:
    return cell is None or cell == ''


def _cell(row, index: int):
    return row[index] if index < len(row) else None


def _row(rows: list, index: int) -> tuple:
    return tuple(rows[index]) if index < len(rows) else ()


def _end(cells: list, start: int) -> int:
    '''The index of the first empty cell at or after start.'''
    end = start
    while not _empty(_cell(cells, end)):
        end += 1
    return end


def _differences(actual: list, expected: list) -> int:
    '''The number of positions at which two row lists differ, a missing row included.'''
    return sum(
        1 for index in range(max(len(actual), len(expected)))
        if index >= len(actual) or index >= len(expected) or actual[index] != expected[index])


def _block_cell(text: str | None, number: float | None, zero_marker: str):
    '''The text and value of a block cell. A None value means unknown text.'''
    text = '' if text is None else text
    if NUMBER.fullmatch(text) and number is not None and math.isfinite(number):
        return format(Decimal(repr(number)), 'f'), number
    if text == zero_marker:
        return text, 0.0
    return text, None


def _lines(records: list[tuple]) -> pl.DataFrame:
    return pl.DataFrame(records, schema=LINE_SCHEMA, orient='row')


def _use_columns(code_line: tuple, title_line: tuple, layout: UseLayout
                 ) -> tuple[list[tuple], int, int]:
    '''The identified columns, expected block end and number of trailing signature errors.'''
    coded_end = _end(code_line, layout.first_column)
    end = coded_end
    errors = 0
    if layout.trailing_totals:
        first = layout.trailing_totals[0].position
        errors = int(coded_end != first)
        coded_end = min(coded_end, first)
        end = layout.trailing_totals[-1].position + 1
    columns = [(code, _cell(title_line, i), layout.column_roles.get(code, 'industry'), i)
               for i, code in enumerate(code_line[layout.first_column:coded_end],
                                        start=layout.first_column)]
    for total in layout.trailing_totals:
        source_code = _cell(code_line, total.position) or None
        if source_code != total.source_code or _cell(title_line, total.position) != total.title:
            errors += 1
        else:
            columns.append((total.code, total.title, 'total', total.position))
    return columns, end, errors


def scan_use(rows: list[tuple], layout: UseLayout, floats: list[tuple[float | None, ...]], *,
             unreadable: int | set[tuple[int, int]]) -> UseScan:
    '''Read the Use block of rows.

    floats is the numeric read of the same sheet. Unreadable positions give individual
    unknown cells. A legacy caller with only a count can still flag the sheet as unreadable.
    '''
    if [len(row) for row in rows] != [len(row) for row in floats]:
        raise ValueError('the string and float reads of the sheet differ in shape')
    problems = dict.fromkeys(USE_PROBLEMS, 0)
    if isinstance(unreadable, int):
        problems['unreadable_cells'], unavailable = unreadable, set()
    else:
        problems['unreadable_cells'], unavailable = len(unreadable), unreadable
    headers = [trim(_row(rows, index)) for index in range(layout.first_row)
               if index not in (layout.code_row, layout.title_row)]
    problems['header_rows_differ'] = _differences(headers, list(layout.header_rows))
    code_line, title_line = _row(rows, layout.code_row), _row(rows, layout.title_row)
    column_lines, end_column, trailing_errors = _use_columns(code_line, title_line, layout)
    if layout.trailing_totals:
        problems['trailing_totals_differ'] = trailing_errors
    end_row = _end([_cell(row, layout.code_column) for row in rows], layout.first_row)
    block = range(layout.first_row, end_row)
    columns = [position for _, _, _, position in column_lines]
    footer = [line for line in (trim(row) for row in rows[end_row:]) if line]
    problems['footer_differs'] = _differences(footer, list(layout.footer))
    problems['cells_right_of_block'] = sum(
        not _empty(cell) for index in (layout.code_row, layout.title_row, *block)
        for cell in _row(rows, index)[end_column:])
    problems['blank_code_inside_block'] = sum(
        _empty(_cell(row, layout.code_column))
        and any(not _empty(_cell(row, index)) for index in columns) for row in rows[end_row:])
    row_codes = [rows[index][layout.code_column] for index in block]
    column_codes = [code for code, _, _, _ in column_lines]
    problems['duplicate_codes'] = sum(
        count - 1 for codes in (row_codes, column_codes) for count in Counter(codes).values())
    problems['missing_registered_codes'] = (len(set(layout.row_roles) - set(row_codes))
                                            + len(set(layout.column_roles) - set(column_codes)))
    unknown: Counter = Counter()
    cells = []
    for index, row_code in zip(block, row_codes):
        for column, column_code in zip(columns, column_codes):
            if (index, column) in unavailable:
                text, value = None, None
            else:
                text, value = _block_cell(
                    _cell(rows[index], column), _cell(floats[index], column), layout.zero_marker)
                if value is None:
                    unknown[text] += 1
            cells.append((row_code, column_code, text, value))
    return UseScan(
        rows=_lines([(code, _cell(rows[index], layout.title_column),
                      layout.row_roles.get(code, 'commodity'), index)
                     for index, code in zip(block, row_codes)]),
        columns=_lines(column_lines),
        cells=pl.DataFrame(cells, schema=CELL_SCHEMA, orient='row'),
        problems=problems,
        unknown_texts=dict(sorted(unknown.items())),
    )


def scan_use_file(file: Path, layout: UseLayout) -> tuple[list[tuple], UseScan]:
    '''Read the Use sheet with the same positions for values and unreadable Excel cells.'''
    rows = workbook_rows(file, layout.member, layout.sheet)
    unavailable = unreadable_positions(file, layout.member, layout.sheet, height=len(rows))
    floats = workbook_floats(file, layout.member, layout.sheet)
    return rows, scan_use(rows, layout, floats, unreadable=unavailable)


def read_use(file: Path, layout: UseLayout) -> UseScan:
    '''Read and scan the Use sheet of file. Any problem or unknown text is a ValueError.'''
    _, scan = scan_use_file(file, layout)
    if any(scan.problems.values()) or scan.unknown_texts:
        raise ValueError('BEA Use table does not match its layout')
    return scan


def concordance_footer_start(rows: list[tuple], first_row: int, code_column: int,
                             naics_column: int) -> int:
    '''First row of the trailing run with neither a detail code nor a NAICS cell.'''
    end = len(rows)
    while (end > first_row and _empty(_cell(rows[end - 1], code_column))
           and _empty(_cell(rows[end - 1], naics_column))):
        end -= 1
    return end


def scan_concordance(rows: list[tuple], layout: ConcordanceLayout, *,
                     unreadable: int) -> ConcordanceScan:
    '''Read the NAICS codes that each detail code of rows lists.

    unreadable is the `unreadable_cells` count of the same sheet.
    '''
    problems = dict.fromkeys(CONCORDANCE_PROBLEMS, 0)
    problems['unreadable_cells'] = unreadable
    headers = [trim(_row(rows, index)) for index in range(layout.first_row)]
    problems['header_rows_differ'] = _differences(headers, list(layout.header_rows))
    separator = (re.compile('|'.join(re.escape(item) for item in layout.separators))
                 if layout.separators else None)
    marker = '' if layout.partial_marker is None else f'({re.escape(layout.partial_marker)})?'
    form = re.compile(f'[0-9]{{2,6}}{marker}')
    codes: dict[str, set[str]] = {}
    unknown: Counter = Counter()
    current = None
    group_end = layout.group_through_column
    detail_end = len(rows)
    group_metadata = ()
    group_members: set[str] = set()
    group_has_no_member = False
    if group_end is not None:
        detail_end = concordance_footer_start(rows, layout.first_row, layout.code_column,
                                              layout.naics_column)
        problems.update(group_metadata_differs=0, duplicate_members=0, no_member_in_group=0,
                        footer_differs=_differences([trim(row) for row in rows[detail_end:]],
                                                    list(layout.footer)))
    for row in rows[layout.first_row:detail_end]:
        code, naics = _cell(row, layout.code_column), _cell(row, layout.naics_column)
        text = '' if naics is None else naics
        no_member = text.strip() in layout.no_member
        if not _empty(code):
            same_group = group_end is not None and code == current
            if code in codes and not same_group:
                problems['repeated_codes'] += 1
            if group_end is not None:
                if same_group:
                    problems['group_metadata_differs'] += row[:group_end + 1] != group_metadata
                    problems['no_member_in_group'] += no_member or group_has_no_member
                else:
                    group_metadata = row[:group_end + 1]
                    group_members.clear()
                    group_has_no_member = False
                group_has_no_member |= no_member
            codes.setdefault(code, set())
            current = code
        elif group_end is not None:
            problems['unexplained_rows'] += 1
            current = None
            continue
        elif _empty(naics):
            continue
        elif not layout.continuation or current is None:
            problems['unexplained_rows'] += 1
            continue
        if no_member:
            continue
        if text == '':
            problems['blank_naics_cells'] += 1
            continue
        for item in (separator.split(text) if separator is not None else [text]):
            token = item.strip()
            if form.fullmatch(token):
                if group_end is not None:
                    member = token.removesuffix(layout.partial_marker or '')
                    problems['duplicate_members'] += member in group_members
                    group_members.add(member)
                codes[current].add(token)
            else:
                unknown[token] += 1
    return ConcordanceScan(
        codes=pl.DataFrame({'bea_code': sorted(codes),
                            'naics_published': [sorted(codes[code]) for code in sorted(codes)]},
                           schema=CODES_SCHEMA),
        problems=problems,
        unknown_tokens=dict(sorted(unknown.items())),
    )


def read_concordance(file: Path, layout: ConcordanceLayout) -> ConcordanceScan:
    '''Read and scan the concordance sheet of file. A problem or unknown token is a ValueError.'''
    scan = scan_concordance(workbook_rows(file, layout.member, layout.sheet), layout,
                            unreadable=unreadable_cells(file, layout.member, layout.sheet))
    if any(scan.problems.values()) or scan.unknown_tokens:
        raise ValueError('BEA concordance does not match its layout')
    return scan


def _amount(cell: tuple[str | None, float | None] | None, zero_marker: str) -> Decimal | None:
    '''The exact amount of a scanned cell, or None for an absent cell or unknown text.'''
    if cell is None or cell[1] is None:
        return None
    return Decimal(0) if cell[0] == zero_marker else Decimal(cell[0])


def _gap(line: str, code: str, members: list, total, zero_marker: str) -> tuple:
    amounts = [_amount(member, zero_marker) for member in members]
    nonzero = [amount for amount in amounts if amount is not None and amount != 0]
    numeric_cells = sum(member is not None and member[1] is not None and member[0] != zero_marker
                        for member in members)
    total_amount = _amount(total, zero_marker)
    component_sum = gap = within_nonzero = None
    within = False
    if None not in amounts:
        with localcontext(EXACT):
            summed = sum(nonzero, Decimal(0))
            component_sum = format(summed.normalize(), 'f')
            if total_amount is not None:
                difference = total_amount - summed
                gap = format(difference.normalize(), 'f')
                twice_gap = abs(difference) * 2
                within = twice_gap <= numeric_cells + 1
                within_nonzero = twice_gap <= len(nonzero) + 1
    return (line, code, len(nonzero), None if total is None else total[0], gap, within,
            numeric_cells, component_sum, within_nonzero)


def line_gaps(scan: UseScan, layout: UseLayout) -> pl.DataFrame:
    '''The gap between each line's published total and the sum of its published cells.

    The hard bound is half the numeric interior cell count plus half for the total. Blank
    and nonnumeric zero markers add no rounding allowance. The separate screening bound uses
    the nonzero count (`cells`). Unknown inputs give a null gap and fail the hard check.
    '''
    cells = {(row, column): (text, value)
             for row, column, text, value in scan.cells.iter_rows()}
    commodities = list(dict.fromkeys(scan.rows.filter(pl.col('role') == 'commodity')['code']))
    industries = list(dict.fromkeys(scan.columns.filter(pl.col('role') == 'industry')['code']))
    marker = layout.zero_marker
    gaps = [_gap('commodity', row, [cells.get((row, column)) for column in industries],
                 cells.get((row, layout.intermediate_total_column)), marker)
            for row in commodities]
    gaps += [_gap('industry', column, [cells.get((row, column)) for row in commodities],
                  cells.get((layout.intermediate_total_row, column)), marker)
             for column in industries]
    return pl.DataFrame(gaps, schema=GAP_SCHEMA, orient='row').sort('line', 'code')
