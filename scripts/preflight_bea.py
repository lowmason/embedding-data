'''Preflight data checks for the BEA input-output files (open check E1).

Four commands read the two recorded files of one snapshot: the 2017 detail tables (a ZIP
archive of workbooks) and the BEA-NAICS concordance. Each takes `--data-dir` and `--snapshot`
and prints one sorted JSON line.

`inspect` prints, for each file, its path, size and SHA-256. For the ZIP it also prints every
member with its size, and for each workbook (the concordance, or each `.xlsx` member) the sheet
names with their rows and columns. A workbook that cannot be read has `sheets` null.

`rows` prints rows `--start` to `--stop` minus one of one sheet, each cell as fastexcel's
string or null. `--member` names the workbook inside the ZIP.

`draft` prints the `use` or the `concordance` object of a layout (`bea_io_layout`) from the
positions that it is given. It copies the header rows and the footer by the rules of the
scans (`bea_io_layout.trim`), and it lists every row and column code of the Use table with its
title. Uncoded trailing titles and repeated concordance codes expose the corresponding optional
registry fields. The controller supplies companion identifiers and grouping metadata.
`to_fill` names the fields requiring a decision, and `parse_layout` refuses an incomplete draft.

`measure` reads a layout file and prints the E1 measures of the Use table and the
concordance, then `stops`, `asks` and `ok`. A stop is any scan problem (error and uncached
formula cells included), any unknown cell text, any unknown NAICS token form, any NAICS code
that is not a NAICS 2017 node and any line whose total gap is outside the rounding bound. An
ask is a no-member share above 5% of the Use codes or multiple zero forms that include a
nonnumeric, nonblank marker. The report also lists every computable
gap that exceeds the separate nonzero-only rounding screen. The NAICS edition and the
table's existence are document checks that the controller reads from the output.

All four commands read only manifested files (and, for `measure`, the pinned Stage 4
Parquets). They are offline, load no `.env`, construct no HTTP client and write no file. The
exit status is 0 when no stop condition holds, 1 when one does and 2 on a refusal. A refusal
prints `{"ok": false, "reason": ...}` with a fixed reason, never an exception text.
'''

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import fastexcel
import polars as pl

from embedding_data import bea_io_layout, bea_io_raw, bea_io_reader, bea_io_selection, manifest

OUTSIDE_LISTED = 20
SHARE_LIMIT_PERCENT = 5
APPROVED_ZERO_FORMS = frozenset(('', '0.0', '-0.0'))
WORKBOOK_SUFFIX = '.xlsx'
USE_TO_FILL = ('column_roles', 'intermediate_total_column', 'intermediate_total_row',
               'row_roles', 'zero_marker')
CONCORDANCE_TO_FILL = ('continuation', 'no_member', 'partial_marker', 'separators')
DRAFT_POSITIONS = {
    'use-detail': ('code_row', 'title_row', 'code_column', 'title_column', 'first_row',
                   'first_column'),
    'concordance': ('code_column', 'naics_column', 'first_row'),
}
ALL_POSITIONS = ('code_row', 'title_row', 'code_column', 'title_column', 'first_row',
                 'first_column', 'naics_column')
# Valid fillers, used only to check that the positions of a draft can form a layout.
STAND_IN_USE = {
    'member': None, 'sheet': 'S', 'header_rows': [], 'code_row': 0, 'title_row': 1,
    'code_column': 0, 'title_column': 1, 'first_row': 2, 'first_column': 2,
    'row_roles': {'T': 'total'}, 'column_roles': {'T': 'total'},
    'intermediate_total_row': 'T', 'intermediate_total_column': 'T', 'footer': [],
    'zero_marker': '',
}
STAND_IN_CONCORDANCE = {
    'member': None, 'sheet': 'S', 'header_rows': [], 'code_column': 0, 'naics_column': 1,
    'first_row': 0, 'separators': [', '], 'partial_marker': None, 'no_member': [],
    'continuation': False,
}


class Refused(Exception):
    '''An input the script refuses. The message is a fixed reason, never row content.'''


class Parser(argparse.ArgumentParser):
    '''A parser whose errors are refusals, so that bad arguments print one JSON line.'''

    def error(self, message):
        raise Refused('bad arguments')


# Selecting the inputs


def selected_files(data_dir: Path, snapshot: date) -> dict[str, Path]:
    try:
        return bea_io_raw.select_files(data_dir, snapshot)
    except (ValueError, OSError):
        raise Refused('raw files cannot be selected') from None


def selected_codes(options: argparse.Namespace) -> bea_io_selection.SelectedCodes:
    try:
        return bea_io_selection.select_codes(
            options.data_dir, options.codes_run,
            codes_outputs_sha256=options.codes_outputs_sha256)
    except (ValueError, OSError, pl.exceptions.PolarsError):
        raise Refused('codes cannot be selected') from None


def read_layout(file: Path) -> bea_io_layout.Layout:
    try:
        return bea_io_layout.parse_layout(json.loads(Path(file).read_text(encoding='utf-8')))
    except (OSError, ValueError):
        raise Refused('layout cannot be read') from None


def is_archive(kind: str) -> bool:
    return bea_io_raw.REGISTRY[kind].file_name.lower().endswith('.zip')


def check_member(kind: str, member: str | None) -> None:
    '''A ZIP file needs the name of its member, and any other file takes none.'''
    if is_archive(kind) != (member is not None):
        raise Refused('bad arguments')


def read_rows(file: Path, member: str | None, sheet: str) -> list[tuple]:
    try:
        return bea_io_layout.workbook_rows(file, member, sheet)
    except ValueError:
        raise Refused('sheet cannot be read') from None


def relative(file: Path, data_dir: Path) -> str:
    return file.relative_to(data_dir).as_posix()


# inspect


def sheets_of(body: bytes) -> list[dict] | None:
    '''The name and size of each sheet of a workbook, or None when it cannot be read.'''
    try:
        workbook = fastexcel.read_excel(body)
        sheets = []
        for name in workbook.sheet_names:
            sheet = workbook.load_sheet(name, header_row=None)
            sheets.append({'name': name, 'rows': sheet.height, 'columns': sheet.width})
    except fastexcel.FastExcelError:
        return None
    return sheets


def members_of(file: Path) -> list[dict]:
    try:
        with ZipFile(file) as archive:
            members = []
            for info in archive.infolist():
                if info.is_dir():
                    continue
                member = {'name': info.filename, 'size': info.file_size}
                if info.filename.lower().endswith(WORKBOOK_SUFFIX):
                    member['sheets'] = sheets_of(archive.read(info))
                members.append(member)
            return members
    except BadZipFile:
        raise Refused('raw file is not a readable ZIP archive') from None


def inspect_files(options: argparse.Namespace) -> dict:
    files = selected_files(options.data_dir, options.snapshot)
    report = {}
    for kind, file in files.items():
        entry = {'path': relative(file, options.data_dir), 'size': file.stat().st_size,
                 'sha256': manifest.sha256_file(file)}
        if is_archive(kind):
            entry['members'] = members_of(file)
        else:
            entry['sheets'] = sheets_of(file.read_bytes())
        report[kind] = entry
    return {'files': report, 'snapshot': options.snapshot.isoformat()}


# rows


def sheet_rows(options: argparse.Namespace) -> dict:
    if options.start < 0 or options.stop <= options.start:
        raise Refused('bad arguments')
    check_member(options.kind, options.member)
    files = selected_files(options.data_dir, options.snapshot)
    rows = read_rows(files[options.kind], options.member, options.sheet)
    return {
        'kind': options.kind, 'member': options.member, 'sheet': options.sheet,
        'start': options.start, 'stop': min(options.stop, len(rows)), 'height': len(rows),
        'rows': [list(row) for row in rows[options.start:options.stop]],
    }


# draft


def cell(row: tuple | list, index: int):
    return row[index] if index < len(row) else None


def block_end(cells: list, start: int) -> int:
    '''The index of the first empty cell (None or `''`) at or after start.'''
    end = start
    while cell(cells, end) not in (None, ''):
        end += 1
    return end


def check_positions(kind: str, positions: dict, sheet: str, member: str | None) -> None:
    '''Refuse positions that cannot form a layout, by the rules of `parse_layout`.'''
    use = {**STAND_IN_USE, 'member': member, 'sheet': sheet}
    concordance = {**STAND_IN_CONCORDANCE, 'member': member, 'sheet': sheet}
    if kind == 'use-detail':
        use.update(positions)
    else:
        concordance.update(positions)
    try:
        bea_io_layout.parse_layout({'version': bea_io_layout.LAYOUT_VERSION, 'use': use,
                                    'concordance': concordance})
    except ValueError:
        raise Refused('positions cannot form a layout') from None


def draft_use(options: argparse.Namespace, rows: list[tuple]) -> dict:
    first_row, first_column = options.first_row, options.first_column
    code_line = rows[options.code_row] if options.code_row < len(rows) else ()
    title_line = rows[options.title_row] if options.title_row < len(rows) else ()
    end_column = block_end(list(code_line), first_column)
    end_row = block_end([cell(row, options.code_column) for row in rows], first_row)
    use = {
        'member': options.member, 'sheet': options.sheet,
        'header_rows': [list(bea_io_layout.trim(rows[index])) for index in range(first_row)
                        if index not in (options.code_row, options.title_row)],
        'code_row': options.code_row, 'title_row': options.title_row,
        'code_column': options.code_column, 'title_column': options.title_column,
        'first_row': first_row, 'first_column': first_column,
        'row_roles': {}, 'column_roles': {},
        'intermediate_total_row': '', 'intermediate_total_column': '',
        'footer': [list(line) for line in (bea_io_layout.trim(row) for row in rows[end_row:])
                   if line],
        'zero_marker': None,
    }
    to_fill = list(USE_TO_FILL)
    if not any(value not in (None, '') for value in code_line[end_column:]):
        trailing = [{'position': i, 'source_code': None, 'title': title_line[i],
                     'code': '', 'provenance': []}
                    for i in range(end_column, len(title_line)) if title_line[i] not in (None, '')]
        if trailing:
            use['trailing_totals'] = trailing
            to_fill.append('trailing_totals')
    return {
        'kind': options.kind, 'use': use, 'to_fill': sorted(to_fill),
        'row_codes': [[rows[index][options.code_column], cell(rows[index], options.title_column)]
                      for index in range(first_row, end_row)],
        'column_codes': [[code_line[index], cell(title_line, index)]
                         for index in range(first_column, end_column)],
    }


def draft_concordance(options: argparse.Namespace, rows: list[tuple]) -> dict:
    concordance = {
        'member': options.member, 'sheet': options.sheet,
        'header_rows': [list(bea_io_layout.trim(row)) for row in rows[:options.first_row]],
        'code_column': options.code_column, 'naics_column': options.naics_column,
        'first_row': options.first_row, 'separators': [], 'partial_marker': None,
        'no_member': [], 'continuation': False,
    }
    report = {'kind': options.kind, 'concordance': concordance,
              'to_fill': list(CONCORDANCE_TO_FILL)}
    codes = (cell(row, options.code_column) for row in rows[options.first_row:])
    repeated = sorted({code for previous, code in pairwise(codes)
                       if code not in (None, '') and previous == code})
    if repeated:
        footer = bea_io_reader.concordance_footer_start(
            rows, options.first_row, options.code_column, options.naics_column)
        concordance.update(group_through_column=None,
                           footer=[list(bea_io_layout.trim(row)) for row in rows[footer:]])
        report.update(consecutive_repeated_codes=repeated,
                      to_fill=sorted((*CONCORDANCE_TO_FILL, 'group_through_column', 'footer')))
    return report


def draft(options: argparse.Namespace) -> dict:
    wanted = DRAFT_POSITIONS[options.kind]
    given = {name for name in ALL_POSITIONS if getattr(options, name) is not None}
    if given != set(wanted):
        raise Refused('bad arguments')
    check_member(options.kind, options.member)
    check_positions(options.kind, {name: getattr(options, name) for name in wanted},
                    options.sheet, options.member)
    files = selected_files(options.data_dir, options.snapshot)
    rows = read_rows(files[options.kind], options.member, options.sheet)
    if options.first_row >= len(rows):
        raise Refused('first row is below the sheet')
    if options.kind == 'use-detail':
        return draft_use(options, rows)
    return draft_concordance(options, rows)


# measure


def read_use(file: Path, layout: bea_io_layout.UseLayout):
    try:
        return bea_io_reader.scan_use_file(file, layout)
    except ValueError:
        raise Refused('Use workbook cannot be read') from None


def read_concordance(file: Path, layout: bea_io_layout.ConcordanceLayout):
    try:
        rows = bea_io_layout.workbook_rows(file, layout.member, layout.sheet)
        unreadable = bea_io_layout.unreadable_cells(file, layout.member, layout.sheet)
        return rows, bea_io_reader.scan_concordance(rows, layout, unreadable=unreadable)
    except ValueError:
        raise Refused('concordance workbook cannot be read') from None


def published_codes(scan: bea_io_reader.ConcordanceScan) -> dict[str, list[str]]:
    '''The NAICS tokens as published for each detail code, in the scan's sorted code order.'''
    return dict(zip(scan.codes['bea_code'].to_list(), scan.codes['naics_published'].to_list()))


def codes_with_role(frame: pl.DataFrame, role: str) -> list[str]:
    return frame.filter(pl.col('role') == role)['code'].to_list()


def cell_form(text: str | None, value: float | None, zero_marker: str) -> str:
    '''The text form of a block cell. The forms partition the cells.'''
    if value is None:
        return 'unknown'
    if text == '':
        return 'empty'
    if text == zero_marker:
        return 'zero_marker'
    return 'number'


def line_entry(line: dict) -> dict:
    return {'code': line['code'], 'gap': line['gap'], 'cells': line['cells'],
            'total': line['total']}


def axis_gaps(lines: list[dict]) -> dict:
    '''The hard rounding check and all known breaches of the nonzero-only screen.'''
    known = [line for line in lines if line['gap'] is not None]
    ceilings = Counter(str(math.ceil(abs(Decimal(line['gap'])))) for line in known)
    largest = max(known, key=lambda line: abs(Decimal(line['gap'])), default=None)
    outside = [line for line in lines if not line['within_bound']]
    screen = [{'code': line['code'], 'nonzero_cells': line['cells'],
               'numeric_cells': line['numeric_cells'], 'component_sum': line['component_sum'],
               'total': line['total'], 'gap': line['gap']}
              for line in known if not line['within_nonzero_bound']]
    return {
        'largest': None if largest is None else line_entry(largest),
        'by_ceiling': dict(ceilings),
        'unknown': len(lines) - len(known),
        'outside_bound': {'count': len(outside),
                          'first': [line_entry(line) for line in outside[:OUTSIDE_LISTED]]},
        'outside_nonzero_bound': {'count': len(screen), 'lines': screen},
    }


def use_report(layout: bea_io_layout.UseLayout, rows: list[tuple],
               scan: bea_io_reader.UseScan, gaps: pl.DataFrame) -> dict:
    row_role = dict(zip(scan.rows['code'], scan.rows['role']))
    column_role = dict(zip(scan.columns['code'], scan.columns['role']))
    forms, zero_forms, interior = Counter(), Counter(), Counter()
    negative_other = 0
    for row_code, column_code, text, value in scan.cells.iter_rows():
        form = cell_form(text, value, layout.zero_marker)
        forms[form] += 1
        if value == 0:
            zero_forms[text] += 1
        if row_role[row_code] == 'commodity' and column_role[column_code] == 'industry':
            if form == 'number':
                if value == 0:
                    form = 'numeric_zero'
                else:
                    form = 'negative' if value < 0 else 'positive'
            interior[form] += 1
        elif value is not None and value < 0:
            negative_other += 1
    return {
        'sheet': layout.sheet, 'member': layout.member,
        'header_rows': [list(bea_io_layout.trim(rows[index] if index < len(rows) else ()))
                        for index in range(layout.first_row)
                        if index not in (layout.code_row, layout.title_row)],
        'commodity_codes': codes_with_role(scan.rows, 'commodity'),
        'industry_codes': codes_with_role(scan.columns, 'industry'),
        'final_demand_codes': codes_with_role(scan.columns, 'final_demand'),
        'value_added_codes': codes_with_role(scan.rows, 'value_added'),
        'total_row_codes': codes_with_role(scan.rows, 'total'),
        'total_column_codes': codes_with_role(scan.columns, 'total'),
        'cell_forms': {form: forms[form] for form in
                       ('number', 'zero_marker', 'empty', 'unknown')},
        'interior_cell_forms': {form: interior[form] for form in
                                ('positive', 'negative', 'numeric_zero', 'empty', 'zero_marker',
                                 'unknown')},
        'zero_forms': dict(zero_forms),
        'unknown_texts': scan.unknown_texts,
        'negative_cells': interior['negative'],
        'negative_cells_outside_interior': negative_other,
        'gaps': {axis: axis_gaps(gaps.filter(pl.col('line') == axis).to_dicts())
                 for axis in ('commodity', 'industry')},
        'problems': scan.problems,
    }


def use_titles(scan: bea_io_reader.UseScan) -> dict[str, str | None]:
    '''A title for each commodity or industry code. A commodity row's title comes first.'''
    titles: dict[str, str | None] = {}
    for frame, role in ((scan.rows, 'commodity'), (scan.columns, 'industry')):
        for code, title, line_role in frame.select('code', 'title', 'role').iter_rows():
            if line_role == role:
                titles.setdefault(code, title)
    return titles


def concordance_report(layout: bea_io_layout.ConcordanceLayout, rows: list[tuple],
                       scan: bea_io_reader.ConcordanceScan, nodes: set[str],
                       titles: dict[str, str | None]) -> dict:
    marker = layout.partial_marker
    published = published_codes(scan)
    owners: dict[str, set[str]] = defaultdict(set)
    partial = []
    for bea_code, tokens in published.items():
        if marker is not None and any(token.endswith(marker) for token in tokens):
            partial.append(bea_code)
        for token in tokens:
            bare = token[:-len(marker)] if marker is not None and token.endswith(
                marker) else token
            owners[bare].add(bea_code)
    header_rows = [list(bea_io_layout.trim(rows[index] if index < len(rows) else ()))
                   for index in range(layout.first_row)]
    digits = Counter(len(code) for code in owners)
    return {
        'sheet': layout.sheet, 'member': layout.member, 'header_rows': header_rows,
        'naics_column_header': [row[layout.naics_column] for row in header_rows
                                if cell(row, layout.naics_column) not in (None, '')],
        'detail_codes': list(published),
        'naics_codes_by_digits': {str(count): number for count, number in digits.items()},
        'partial_marker_codes': partial,
        'no_member_codes': [[code, titles.get(code)]
                            for code, tokens in published.items() if not tokens],
        'shared_naics': {code: sorted(bea_codes) for code, bea_codes in owners.items()
                         if len(bea_codes) > 1},
        'unknown_tokens': scan.unknown_tokens,
        'not_in_nodes_2017': sorted(code for code in owners if code not in nodes),
        'problems': scan.problems,
    }


def cross_report(use: bea_io_reader.UseScan, concordance: bea_io_reader.ConcordanceScan) -> dict:
    '''The Use table codes against the concordance, and the Settled Default 17 rate.'''
    published = published_codes(concordance)
    interior = set(codes_with_role(use.rows, 'commodity')) | set(
        codes_with_role(use.columns, 'industry'))
    lines = [*use.rows.select('code', 'role').iter_rows(),
             *use.columns.select('code', 'role').iter_rows()]
    registered = {code for code, role in lines if role not in ('commodity', 'industry')}
    without_member = sum(1 for code in interior if not published.get(code))
    return {
        'use_codes_not_in_concordance': sorted(interior - set(published)),
        'registered_codes_not_in_concordance': sorted(registered - set(published)),
        'concordance_codes_not_in_use': sorted(set(published) - interior - registered),
        'use_code_count': len(interior),
        'no_member_use_codes': without_member,
        'no_member_share': without_member / len(interior) if interior else None,
    }


def judge(use: dict, concordance: dict, cross: dict) -> tuple[list[dict], list[dict]]:
    '''The stops, sorted by reason, and the asks, share ask first.'''
    stops = [{'reason': f'{scope}_{name}', 'count': count}
             for scope, report in (('use', use), ('concordance', concordance))
             for name, count in report['problems'].items() if count]
    counts = {
        'line_outside_gap_bound': sum(use['gaps'][axis]['outside_bound']['count']
                                      for axis in use['gaps']),
        'naics_not_in_nodes_2017': len(concordance['not_in_nodes_2017']),
        'unknown_cell_text': sum(use['unknown_texts'].values()),
        'unknown_token_form': sum(concordance['unknown_tokens'].values()),
    }
    stops += [{'reason': reason, 'count': count} for reason, count in counts.items() if count]
    asks = []
    if cross['no_member_use_codes'] * 100 > SHARE_LIMIT_PERCENT * cross['use_code_count']:
        asks.append({'reason': f'no_member_share_above_{SHARE_LIMIT_PERCENT}_percent',
                     'no_member': cross['no_member_use_codes'],
                     'use_codes': cross['use_code_count']})
    zero_forms = use['zero_forms']
    if len(zero_forms) > 1 and zero_forms.keys() - APPROVED_ZERO_FORMS:
        asks.append({'reason': 'several_zero_forms', 'forms': zero_forms})
    return sorted(stops, key=lambda item: item['reason']), asks


def measure(options: argparse.Namespace) -> dict:
    files = selected_files(options.data_dir, options.snapshot)
    layout = read_layout(options.layout)
    nodes = set(selected_codes(options).nodes_2017['code'])
    use_rows, use_scan = read_use(files['use-detail'], layout.use)
    concordance_rows, concordance_scan = read_concordance(files['concordance'],
                                                          layout.concordance)
    gaps = bea_io_reader.line_gaps(use_scan, layout.use)
    use = use_report(layout.use, use_rows, use_scan, gaps)
    concordance = concordance_report(layout.concordance, concordance_rows, concordance_scan,
                                     nodes, use_titles(use_scan))
    cross = cross_report(use_scan, concordance_scan)
    stops, asks = judge(use, concordance, cross)
    return {
        'asks': asks,
        'concordance': concordance,
        'cross': cross,
        'inputs': {
            'codes_outputs_sha256': options.codes_outputs_sha256,
            'codes_run': options.codes_run,
            'files': {kind: {'path': relative(file, options.data_dir),
                             'sha256': manifest.sha256_file(file)}
                      for kind, file in files.items()},
            'layout_sha256': manifest.sha256_file(options.layout),
            'snapshot': options.snapshot.isoformat(),
        },
        'ok': not stops,
        'stops': stops,
        'use': use,
    }


# The command line


def parser() -> argparse.ArgumentParser:
    result = Parser(description=__doc__.splitlines()[0])
    commands = result.add_subparsers(dest='command', required=True)
    for name, summary in (
            ('inspect', 'List the files, ZIP members, sheet names and sheet sizes.'),
            ('rows', 'Print a range of rows of one sheet.'),
            ('draft', 'Print a layout draft from the positions of a sheet.'),
            ('measure', 'Print the E1 measures, the stops and the asks.')):
        command = commands.add_parser(name, help=summary, description=summary)
        command.add_argument('--data-dir', type=Path, required=True)
        command.add_argument('--snapshot', type=date.fromisoformat, required=True)
        if name in ('rows', 'draft'):
            command.add_argument('--kind', choices=bea_io_raw.KINDS, required=True)
            command.add_argument('--member')
            command.add_argument('--sheet', required=True)
        if name == 'rows':
            command.add_argument('--start', type=int, required=True)
            command.add_argument('--stop', type=int, required=True)
        if name == 'draft':
            for position in ALL_POSITIONS:
                command.add_argument(f'--{position.replace("_", "-")}', type=int,
                                     dest=position)
        if name == 'measure':
            command.add_argument('--layout', type=Path, required=True)
            command.add_argument('--codes-run', required=True)
            command.add_argument('--codes-outputs-sha256', required=True)
    return result


def main(argv: list[str] | None = None) -> int:
    '''Print one sorted JSON line. Exit 0 with no stop, 1 with a stop and 2 on a refusal.'''
    try:
        options = parser().parse_args(argv)
        status = 0
        if options.command == 'inspect':
            report = inspect_files(options)
        elif options.command == 'rows':
            report = sheet_rows(options)
        elif options.command == 'draft':
            report = draft(options)
        else:
            report = measure(options)
            status = 0 if report['ok'] else 1
    except Refused as refusal:
        report, status = {'ok': False, 'reason': str(refusal)}, 2
    except Exception as error:
        report = {'ok': False, 'reason': f'unexpected error: {type(error).__name__}'}
        status = 2
    print(json.dumps(report, sort_keys=True))
    return status


if __name__ == '__main__':
    sys.exit(main())
