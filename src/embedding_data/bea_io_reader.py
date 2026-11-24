'''Strict scans of the BEA Use table and the BEA-NAICS concordance, and the Use line gaps.

A scan never raises on data. It counts each departure from the layout as a problem, and it
lists each cell text or NAICS token that it cannot read. Its `unreadable_cells` problem is the
`bea_io_layout.unreadable_cells` count of the sheet: error cells and formula cells with no
cached value, which fastexcel reads as empty. `read_use` and `read_concordance` read a file
and refuse a scan with any problem, unknown text or unknown token.

Use table. Column codes are the code-row cells from `first_column` to the first empty cell
(None or `''`), and row codes are the code-column cells from `first_row` to the first empty
cell. Every later row is footer. A registered code takes its registered role, every other
row code is a commodity and every other column code an industry. A block cell is a number
when its string-mode text fully matches `NUMBER`. Its value is then the exact double of the
`dtypes='float'` read (`bea_io_layout` says why), and its text is
`format(Decimal(repr(value)), 'f')`, which the independent reconciler's `repr(float(v))`
equals. A cell is zero when its text equals the zero marker, so an empty cell is zero only
when the marker is `''`. Every other text is unknown.

Concordance. A NAICS cell splits on the registered separators. Each token, stripped, must be
2 to 6 ASCII digits, with or without the registered partial marker at its end (Settled
Default 16).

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
              'gap': pl.String, 'within_bound': pl.Boolean}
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


def scan_use(rows: list[tuple], layout: UseLayout, floats: list[tuple[float | None, ...]], *,
             unreadable: int) -> UseScan:
    '''Read the Use block of rows.

    floats is the `workbook_floats` read and unreadable the `unreadable_cells` count of the
    same sheet.
    '''
    if [len(row) for row in rows] != [len(row) for row in floats]:
        raise ValueError('the string and float reads of the sheet differ in shape')
    problems = dict.fromkeys(USE_PROBLEMS, 0)
    problems['unreadable_cells'] = unreadable
    headers = [trim(_row(rows, index)) for index in range(layout.first_row)
               if index not in (layout.code_row, layout.title_row)]
    problems['header_rows_differ'] = _differences(headers, list(layout.header_rows))
    code_line, title_line = _row(rows, layout.code_row), _row(rows, layout.title_row)
    end_column = _end(code_line, layout.first_column)
    end_row = _end([_cell(row, layout.code_column) for row in rows], layout.first_row)
    columns, block = range(layout.first_column, end_column), range(layout.first_row, end_row)
    footer = [line for line in (trim(row) for row in rows[end_row:]) if line]
    problems['footer_differs'] = _differences(footer, list(layout.footer))
    problems['cells_right_of_block'] = sum(
        not _empty(cell) for index in (layout.code_row, layout.title_row, *block)
        for cell in _row(rows, index)[end_column:])
    problems['blank_code_inside_block'] = sum(
        _empty(_cell(row, layout.code_column))
        and any(not _empty(_cell(row, index)) for index in columns) for row in rows[end_row:])
    row_codes = [rows[index][layout.code_column] for index in block]
    column_codes = [code_line[index] for index in columns]
    problems['duplicate_codes'] = sum(
        count - 1 for codes in (row_codes, column_codes) for count in Counter(codes).values())
    problems['missing_registered_codes'] = (len(set(layout.row_roles) - set(row_codes))
                                            + len(set(layout.column_roles) - set(column_codes)))
    unknown: Counter = Counter()
    cells = []
    for index, row_code in zip(block, row_codes):
        for column, column_code in zip(columns, column_codes):
            text, value = _block_cell(
                _cell(rows[index], column), _cell(floats[index], column), layout.zero_marker)
            if value is None:
                unknown[text] += 1
            cells.append((row_code, column_code, text, value))
    return UseScan(
        rows=_lines([(code, _cell(rows[index], layout.title_column),
                      layout.row_roles.get(code, 'commodity'), index)
                     for index, code in zip(block, row_codes)]),
        columns=_lines([(code, _cell(title_line, index),
                         layout.column_roles.get(code, 'industry'), index)
                        for index, code in zip(columns, column_codes)]),
        cells=pl.DataFrame(cells, schema=CELL_SCHEMA, orient='row'),
        problems=problems,
        unknown_texts=dict(sorted(unknown.items())),
    )


def read_use(file: Path, layout: UseLayout) -> UseScan:
    '''Read and scan the Use sheet of file. Any problem or unknown text is a ValueError.'''
    scan = scan_use(workbook_rows(file, layout.member, layout.sheet), layout,
                    workbook_floats(file, layout.member, layout.sheet),
                    unreadable=unreadable_cells(file, layout.member, layout.sheet))
    if any(scan.problems.values()) or scan.unknown_texts:
        raise ValueError('BEA Use table does not match its layout')
    return scan


def scan_concordance(rows: list[tuple], layout: ConcordanceLayout, *,
                     unreadable: int) -> ConcordanceScan:
    '''Read the NAICS codes that each detail code of rows lists.

    unreadable is the `unreadable_cells` count of the same sheet.
    '''
    problems = dict.fromkeys(CONCORDANCE_PROBLEMS, 0)
    problems['unreadable_cells'] = unreadable
    headers = [trim(_row(rows, index)) for index in range(layout.first_row)]
    problems['header_rows_differ'] = _differences(headers, list(layout.header_rows))
    separator = re.compile('|'.join(re.escape(item) for item in layout.separators))
    marker = '' if layout.partial_marker is None else f'({re.escape(layout.partial_marker)})?'
    form = re.compile(f'[0-9]{{2,6}}{marker}')
    codes: dict[str, set[str]] = {}
    unknown: Counter = Counter()
    current = None
    for row in rows[layout.first_row:]:
        code, naics = _cell(row, layout.code_column), _cell(row, layout.naics_column)
        if not _empty(code):
            if code in codes:
                problems['repeated_codes'] += 1
            codes.setdefault(code, set())
            current = code
        elif _empty(naics):
            continue
        elif not layout.continuation or current is None:
            problems['unexplained_rows'] += 1
            continue
        text = '' if naics is None else naics
        if text.strip() in layout.no_member:
            continue
        if text == '':
            problems['blank_naics_cells'] += 1
            continue
        for token in (item.strip() for item in separator.split(text)):
            if form.fullmatch(token):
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


def _amount(cell: tuple[str, float | None] | None, zero_marker: str) -> Decimal | None:
    '''The exact amount of a scanned cell, or None for an absent cell or unknown text.'''
    if cell is None or cell[1] is None:
        return None
    return Decimal(0) if cell[0] == zero_marker else Decimal(cell[0])


def _gap(line: str, code: str, members: list, total, zero_marker: str) -> tuple:
    amounts = [_amount(member, zero_marker) for member in members]
    nonzero = [amount for amount in amounts if amount is not None and amount != 0]
    total_amount = _amount(total, zero_marker)
    gap, within = None, False
    if total_amount is not None and None not in amounts:
        with localcontext(EXACT):
            difference = total_amount - sum(nonzero, Decimal(0))
            gap = format(difference.normalize(), 'f')
            within = abs(difference) * 2 <= len(nonzero) + 1
    return line, code, len(nonzero), None if total is None else total[0], gap, within


def line_gaps(scan: UseScan, layout: UseLayout) -> pl.DataFrame:
    '''The gap between each line's published total and the sum of its published cells.

    k is the number of nonzero cells summed, and a line is within the bound when
    `|gap| <= 0.5 × (k + 1)`. A line whose total is absent or unknown text, or that holds an
    unknown cell, has a null gap and is not within the bound. Never raises on data.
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
