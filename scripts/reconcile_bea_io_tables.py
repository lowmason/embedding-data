'''Reconcile the pinned BEA bundle from spreadsheet XML and Stage 4 classifications.'''

import argparse
import hashlib
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, localcontext
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

import polars as pl

LAYOUT = {'version': 'bea-io-layout-v1',
 'use': {'member': 'IOUse_Before_Redefinitions_PRO_2017_Detail.xlsx',
         'sheet': '2017',
         'header_rows': [["Use Table, Before Redefinitions, Producers' Value, 2017"],
                         ['[Millions of Dollars]'],
                         ['Bureau of Economic Analysis'],
                         []],
         'code_row': 5,
         'title_row': 4,
         'code_column': 0,
         'title_column': 1,
         'first_row': 6,
         'first_column': 2,
         'row_roles': {'V00100': 'value_added',
                       'V00200': 'value_added',
                       'V00300': 'value_added',
                       'T005': 'total',
                       'T006': 'total',
                       'T008': 'total'},
         'column_roles': {'F01000': 'final_demand',
                          'F02E00': 'final_demand',
                          'F02N00': 'final_demand',
                          'F02R00': 'final_demand',
                          'F02S00': 'final_demand',
                          'F03000': 'final_demand',
                          'F04000': 'final_demand',
                          'F05000': 'final_demand',
                          'F06C00': 'final_demand',
                          'F06E00': 'final_demand',
                          'F06N00': 'final_demand',
                          'F06S00': 'final_demand',
                          'F07C00': 'final_demand',
                          'F07E00': 'final_demand',
                          'F07N00': 'final_demand',
                          'F07S00': 'final_demand',
                          'F10C00': 'final_demand',
                          'F10E00': 'final_demand',
                          'F10N00': 'final_demand',
                          'F10S00': 'final_demand',
                          'T001': 'total',
                          'T004': 'total',
                          'T007': 'total'},
         'intermediate_total_row': 'T005',
         'intermediate_total_column': 'T001',
         'footer': [],
         'zero_marker': '',
         'trailing_totals': [{'position': 425,
                              'source_code': None,
                              'title': 'Total Final Uses (GDP)',
                              'code': 'T004',
                              'provenance': ['IOUse_Before_Redefinitions_PUR_2017_Detail.xlsx, '
                                             'sheet 2017, PJ5:PJ6',
                                             'IOUse_After_Redefinitions_PRO_2017_Detail.xlsx, '
                                             'sheet 2017, PJ5:PJ6']},
                             {'position': 426,
                              'source_code': None,
                              'title': 'Total Commodity Output',
                              'code': 'T007',
                              'provenance': ['IOUse_Before_Redefinitions_PUR_2017_Detail.xlsx, '
                                             'sheet 2017, PK5:PK6',
                                             'IOUse_After_Redefinitions_PRO_2017_Detail.xlsx, '
                                             'sheet 2017, PK5:PK6']}]},
 'concordance': {'member': None,
                 'sheet': 'NAICS Codes',
                 'header_rows': [['BEA Industry and Commodity Codes and NAICS Concordance'],
                                 ['Estimates in the Industry Economic Accounts of the Bureau '
                                  'of Economic Analysis (BEA) may be published at five levels '
                                  'of detail: sector (21 industry groups), summary (71 '
                                  'industry groups), underlying summary (138 industry '
                                  'groups), detail (402 industry groups), and gross output '
                                  'detail (414 industry groups). This table shows the '
                                  'relationship between these five levels of detail as well '
                                  'as how each level relates to the 2017 North American '
                                  'Industry Classification System (NAICS) code structure. '
                                  'Availability of data at each level of detail varies by '
                                  'data product.'],
                                 [],
                                 [],
                                 ['Sector',
                                  'Description',
                                  'Summary',
                                  'Description',
                                  'U. Summary',
                                  'Description',
                                  'Detail',
                                  'Description',
                                  'GO Detail',
                                  'Description',
                                  'Notes',
                                  'Related 2017 NAICS Codes',
                                  'Description']],
                 'code_column': 6,
                 'naics_column': 11,
                 'first_row': 5,
                 'separators': [],
                 'partial_marker': '*',
                 'no_member': ['n.a.'],
                 'continuation': False,
                 'group_through_column': 7,
                 'footer': [['n.a. Not applicable.'],
                            ['Note. An asterisk following a (NAICS) code indicates that the '
                             'NAICS industry is included in more than one I-O industry.'],
                            ['† Construction data published by BEA at the detail level do not '
                             'align with 2017 NAICS industries.  In NAICS, industries are '
                             'classified based on their production processes, whereas BEA '
                             'construction is classified by type of structure.  For example, '
                             'activity by the 2017 NAICS Roofing contractors industry would '
                             'be split among many BEA construction categories because roofs '
                             'are built on many types of structures.'],
                            ['‡ Primary output of the "secondary smelting and alloying of '
                             'aluminum" and "alumina refining and primary aluminum '
                             'production" industries is treated as being identical and is '
                             'reported as "alumina refining and primary aluminum production" '
                             'for both industries.  As a result, "secondary smelting and '
                             'alloying of aluminum" appears as an industry at the detail '
                             'level but not as a commodity.'],
                            ['** Where possible, the output of government enterprises is '
                             'classified into the same commodity as the primary output of a '
                             'comparable private industry.  All output of federal government '
                             'electric utilities; state and local government passenger '
                             'transit; and state and local electric utilities is classified '
                             'in this way, with the result that these government enterprise '
                             'categories appear as industries at the detail level but not as '
                             'commodities.'],
                            ['†† The scrap; used and secondhand goods; noncomparable imports; '
                             'and rest of the world adjustment lines identify special '
                             'commodities which may appear in the commodity dimension of the '
                             'make and use tables but which do not appear in the industry '
                             'dimension.']]}}

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
RUN = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
ZIP_NAME = 'AllTablesIO.zip'
CONCORDANCE = 'BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx'
CODES = 'bea_io_codes'
TOTALS = 'bea_io_totals'
TARGETS = 'bea_io_use_targets'
TABLES = (CODES, TOTALS, TARGETS)
STAGE4 = ('naics_native_nodes', 'naics_concordance', 'naics_nodes')
COMMODITY = 'bea_commodity_2017_detail'
INDUSTRY = 'bea_industry_2017_detail'
BASE_FLAGS = {'count_not_published', 'non_headline', 'published_aggregate', 'se_not_published'}
QUANTILES = ('0', '0.01', '0.05', '0.1', '0.25', '0.5', '0.75', '0.9', '0.95', '0.99', '1')
UNIVERSE = ('BEA benchmark input-output accounts, 2017 detail Use table before redefinitions at '
            'producer prices, retrieved {}. Values are BEA estimates for the whole U.S. economy '
            'in millions of dollars, as published, not counts of records. BEA codes follow NAICS '
            '2017 and often stand for several NAICS industries. BEA publishes no standard errors '
            'or counts.')

S = pl.String
L = pl.List(S)
SCHEMAS = {
    CODES: {'bea_code': S, 'title': S, 'commodity_unit': S, 'industry_unit': S,
            'is_commodity': pl.Boolean, 'is_industry': pl.Boolean, 'naics_2017_published': L,
            'naics_2017_candidates': L, 'naics_2022_candidates': L, 'flags': L},
    TOTALS: {'row_code': S, 'column_code': S, 'row_title': S, 'column_title': S,
             'row_role': S, 'column_role': S, 'value': pl.Float64},
    TARGETS: {'source': S, 'family': S, 'unit_a_type': S, 'unit_a': S, 'unit_b_type': S,
              'unit_b': S, 'measure': S, 'value': pl.Float64, 'se': pl.Float64, 'se_method': S,
              'n_unweighted': pl.UInt64, 'n_weighted': pl.Float64, 'sample_set': S,
              'vintage': S, 'universe': S, 'flags': L},
}


def require(condition):
    if not condition:
        raise ValueError('invalid source or inventory')


def checked_path(root, *parts):
    require(not root.is_symlink())
    path = root
    for part in parts:
        require(part not in ('', '.', '..') and '/' not in part and '\\' not in part)
        path = path / part
        require(not path.is_symlink())
    return path


def verified_file(root, name, record):
    path = checked_path(root, name)
    require(path.stat().st_size == record['size'])
    with path.open('rb') as handle:
        require(hashlib.file_digest(handle, 'sha256').hexdigest() == record['sha256'])
    return path


def pinned_inventory(directory, pin):
    require(isinstance(pin, str) and re.fullmatch('[0-9a-f]{64}', pin))
    payload = checked_path(directory, 'outputs.json').read_bytes()
    require(hashlib.sha256(payload).hexdigest() == pin)
    return json.loads(payload)


class NumericCell(str):
    '''An Excel numeric lexeme, kept verbatim until its column role is known.'''


def read_sheet(source, name):
    '''Resolve the named worksheet and keep only cells with published content.'''
    with ZipFile(source) as book:
        workbook = ET.fromstring(book.read('xl/workbook.xml'))
        ids = [sheet.attrib[REL + 'id'] for sheet in workbook.iter(NS + 'sheet')
               if sheet.get('name') == name]
        require(len(ids) == 1)
        rels = ET.fromstring(book.read('xl/_rels/workbook.xml.rels'))
        targets = [r.attrib['Target'] for r in rels if r.get('Id') == ids[0]
                   and r.get('TargetMode') != 'External'
                   and r.get('Type', '').endswith('/worksheet')]
        require(len(targets) == 1)
        target = PurePosixPath(targets[0])
        require('..' not in target.parts)
        part = str(target).lstrip('/') if target.is_absolute() else 'xl/' + str(target)
        strings = []
        if 'xl/sharedStrings.xml' in book.namelist():
            sst = ET.fromstring(book.read('xl/sharedStrings.xml'))
            strings = [''.join(t.text or '' for t in si.iter(NS + 't'))
                       for si in sst.findall(NS + 'si')]
        rows = defaultdict(dict)
        with book.open(part) as handle:
            for _, cell in ET.iterparse(handle, events=('end',)):
                if cell.tag != NS + 'c':
                    continue
                address = re.fullmatch(r'([A-Z]+)([1-9][0-9]*)', cell.attrib['r'])
                require(address)
                col = 0
                for letter in address[1]:
                    col = 26 * col + ord(letter) - ord('A') + 1
                value = cell.findtext(NS + 'v')
                kind = cell.get('t', 'n')
                if cell.find(NS + 'f') is not None:
                    require(value is not None and value != '')
                if kind == 's':
                    require(value is not None and re.fullmatch('[0-9]+', value))
                    require(int(value) < len(strings))
                    value = strings[int(value)]
                elif kind == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.iter(NS + 't'))
                else:
                    require(kind in ('n', 'str'))
                if value is not None and value != '':
                    row = rows[int(address[2]) - 1]
                    require(col - 1 not in row)
                    row[col - 1] = NumericCell(value) if kind == 'n' else value
                cell.clear()
    return dict(rows)


def amount(cell):
    if cell == '':
        return Decimal(0)
    require(re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?', cell))
    if not isinstance(cell, NumericCell):
        require(re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', cell))
    value = float(cell)
    require(math.isfinite(value))
    return Decimal(repr(value))


def row_values(cells):
    return [cells.get(i) for i in range(max(cells, default=-1) + 1)]


def use_axes(grid):
    layout = LAYOUT['use']
    require([row_values(grid.get(i, {})) for i in range(layout['first_row'])
             if i not in (layout['code_row'], layout['title_row'])] == layout['header_rows'])
    code_cells = grid[layout['code_row']]
    titles = grid[layout['title_row']]
    last = layout['trailing_totals'][-1]['position']
    require(all(max(row) <= last for row in grid.values()))
    trailing = {x['position']: x for x in layout['trailing_totals']}
    columns = {}
    for i in range(layout['first_column'], last + 1):
        code = code_cells.get(i)
        title = titles.get(i)
        if i in trailing:
            require(code is None and title == trailing[i]['title'])
            code = trailing[i]['code']
        require(code and code not in columns)
        columns[code] = (i, title, layout['column_roles'].get(code, 'industry'))
    rows = {}
    i = layout['first_row']
    while (code := grid.get(i, {}).get(layout['code_column'])) is not None:
        title = grid[i].get(layout['title_column'])
        require(code not in rows)
        rows[code] = (i, title, layout['row_roles'].get(code, 'commodity'))
        i += 1
    require([row_values(grid[j]) for j in sorted(grid) if j >= i] == layout['footer'])
    require(layout['row_roles'].keys() <= rows.keys())
    require(layout['column_roles'].keys() <= columns.keys())
    return rows, columns


def groups(grid):
    layout = LAYOUT['concordance']
    start = layout['first_row']
    require([row_values(grid.get(i, {})) for i in range(start)] == layout['header_rows'])
    present = sorted(i for i in grid if i >= start)
    require(present == list(range(start, start + len(present))))
    footer = layout['footer']
    require([row_values(grid[i]) for i in present[-len(footer):]] == footer)
    result = {}
    previous = None
    signature = None
    previous_index = None
    for i in present[:-len(footer)]:
        row = grid[i]
        code = row.get(layout['code_column'])
        require(code)
        identity = tuple(row.get(j) for j in range(layout['group_through_column'] + 1))
        token = row.get(layout['naics_column'], '').strip()
        if code in result:
            require(code == previous and identity == signature and i == previous_index + 1)
            require(result[code] and token not in layout['no_member'])
        else:
            result[code] = set()
        if token not in layout['no_member']:
            require(re.fullmatch(r'[0-9]{2,6}\*?', token))
            require(token.rstrip('*') not in {x.rstrip('*') for x in result[code]})
            result[code].add(token)
        previous, signature, previous_index = code, identity, i
    return result


def classifications(root, citation):
    run = citation['run_id']
    require(RUN.fullmatch(run))
    directory = checked_path(root, 'derived', 'codes', run)
    inventory = pinned_inventory(directory, citation['outputs_sha256'])
    require(inventory == citation['outputs'])
    paths = [verified_file(directory, name + '.parquet', inventory[name + '.parquet'])
             for name in STAGE4]
    native, links, modern = map(pl.read_parquet, paths)
    old = native.filter((pl.col('system') == 'naics') & (pl.col('vintage') == 2017))
    leaves = old.filter(pl.col('level') == 'national_industry').select('code', 'node_id')
    destinations = modern.filter((pl.col('system') == 'naics') & (pl.col('vintage') == 2022)
                                 & (pl.col('level') == 'national_industry'))
    modern_ids = dict(destinations.select('code', 'node_id').iter_rows())
    edges = defaultdict(list)
    for origin, dest, relation in links.filter(
            (pl.col('source_vintage') == 2017) & (pl.col('target_vintage') == 2022)
    ).select('source_code', 'target_code', 'link_type').iter_rows():
        require(relation in ('1:1', '1:m', 'm:1', 'm:m') and dest in modern_ids)
        edges[origin].append((modern_ids[dest], relation))
    return set(old['code']), dict(leaves.iter_rows()), edges


def unit(kind, code):
    return f'feature:{kind}:{code}'


def code_rows(rows, cols, concordance, classification):
    official, leaves, edges = classification
    owners = defaultdict(set)
    for code, tokens in concordance.items():
        for token in tokens:
            owners[token.rstrip('*')].add(code)
    commodities = {c for c, (_, _, role) in rows.items() if role == 'commodity'}
    industries = {c for c, (_, _, role) in cols.items() if role == 'industry'}
    result = []
    for code in sorted(commodities | industries):
        published = sorted(concordance.get(code, ()))
        flags = set()
        if code not in concordance:
            flags.add('not_in_concordance')
        if not published:
            flags.add('no_naics_member')
        origins = set()
        for token in published:
            bare = token.rstrip('*')
            require(bare in official)
            if bare != token:
                flags.add('naics_partial_member')
            if len(owners[bare]) > 1:
                flags.add('naics_shared')
            if len(bare) < 6:
                flags.add('naics_expanded')
            matches = [leaf for leaf in leaves if leaf.startswith(bare)]
            require(len(bare) < 6 or bare in leaves)
            origins.update(matches)
        dests = set()
        relation_flags = {'1:m': 'crosswalk_one_to_many', 'm:1': 'crosswalk_many_to_one',
                          'm:m': 'crosswalk_many_to_many'}
        for leaf in origins:
            if not edges.get(leaf):
                flags.add('naics_2022_unmapped')
            for target, relation in edges.get(leaf, ()):
                dests.add(target)
                if relation != '1:1':
                    flags.add(relation_flags[relation])
        commodity, industry = code in commodities, code in industries
        title = rows[code][1] if commodity else cols[code][1]
        require(title and title.strip())
        result.append((code, title, unit(COMMODITY, code) if commodity else None,
                       unit(INDUSTRY, code) if industry else None, commodity, industry,
                       published, sorted(leaves[c] for c in origins), sorted(dests),
                       sorted(flags)))
    flags = Counter(flag for row in result for flag in row[-1])
    counts = {'flags': dict(flags),
              'naics_2017_candidate_counts': dict(Counter(str(len(row[7])) for row in result)),
              'naics_2022_candidate_counts': dict(Counter(str(len(row[8])) for row in result)),
              'title_differs_by_role': sum(rows[c][1] != cols[c][1]
                                           for c in commodities & industries),
              'concordance_only_codes': len(concordance.keys() - rows.keys() - cols.keys()),
              'no_member_share': flags['no_naics_member'] / len(result) if result else None}
    return result, counts


def distribution(values):
    present = sorted(x for x in values if x is not None)
    size = len(present)
    return {'rows': len(values), 'null_values': len(values) - size,
            'below_zero': sum(x < 0 for x in present), 'above_one': sum(x > 1 for x in present),
            'quantiles': {q: present[max(0, math.ceil(Decimal(q) * size) - 1)] if size else None
                          for q in QUANTILES}}


def fixed(value):
    return format(value.normalize(), 'f')


def gap_report(lines, denominators):
    entries, review = [], []
    maximum = Decimal(0)
    bins = {'commodity': Counter(), 'industry': Counter()}
    # Float64 decimal representations span under 650 places, including subnormals.
    with localcontext() as ctx:
        ctx.prec = 700
        for key in sorted(denominators):
            axis, code = key
            terms = lines[key]
            component = sum(terms, Decimal(0))
            total = denominators[key]
            gap = total - component
            maximum = max(maximum, abs(gap))
            bins[axis][str(math.ceil(abs(gap)))] += 1
            count = sum(term != 0 for term in terms)
            require(abs(gap) * 2 <= len(terms) + 1)
            line = {'line': axis, 'code': code, 'gap': fixed(gap)}
            entries.append(line)
            if abs(gap) * 2 > count + 1:
                review.append(dict(line, cells=count, numeric_cells=len(terms),
                                   component_sum=fixed(component), total=fixed(total)))
        return {'largest_absolute_gap': fixed(maximum), 'counts_by_ceiling': bins,
                'lines': entries, 'outside_nonzero_bound': review}


def use_tables(grid, rows, cols, codes, snapshot):
    missing = {row[0] for row in codes if 'no_naics_member' in row[-1]}
    universe = UNIVERSE.format(snapshot)
    layout = LAYOUT['use']
    total_row = rows[layout['intermediate_total_row']][0]
    total_col = cols[layout['intermediate_total_column']][0]
    denominators = {('commodity', c): amount(grid[i].get(total_col, ''))
                    for c, (i, _, role) in rows.items() if role == 'commodity'}
    denominators.update({('industry', c): amount(grid[total_row].get(i, ''))
                         for c, (i, _, role) in cols.items() if role == 'industry'})
    terms = defaultdict(list)
    targets, totals = [], []
    counts = dict.fromkeys(('nonzero', 'zero', 'blank', 'printed_zero', 'negative', 'diagonal'), 0)
    missing_values = {key: [] for key in ('commodity', 'industry', 'either')}
    shares = {'input_share': [], 'customer_share': []}
    for c, (i, row_title, row_role) in sorted(rows.items()):
        for j, (k, col_title, col_role) in sorted(cols.items()):
            text = grid[i].get(k, '')
            value = amount(text)
            if row_role != 'commodity' or col_role != 'industry':
                if text != '':
                    totals.append((c, j, row_title, col_title, row_role, col_role, float(value)))
                continue
            if text:
                terms['commodity', c].append(value)
                terms['industry', j].append(value)
            if not value:
                counts['zero'] += 1
                counts['printed_zero' if text else 'blank'] += 1
                continue
            counts['nonzero'] += 1
            flags = BASE_FLAGS.copy()
            if c == j:
                counts['diagonal'] += 1
                flags.add('diagonal')
            if value < 0:
                counts['negative'] += 1
                flags.add('negative_value')
            if c in missing:
                flags.add('unit_a_no_naics_member')
                missing_values['commodity'].append(float(value))
            if j in missing:
                flags.add('unit_b_no_naics_member')
                missing_values['industry'].append(float(value))
            if c in missing or j in missing:
                missing_values['either'].append(float(value))
            for measure in ('customer_share', 'input_share', 'use_value_usd_millions'):
                measure_flags = flags.copy()
                number = float(value)
                if measure in shares:
                    key = ('industry', j) if measure == 'input_share' else ('commodity', c)
                    denom = denominators[key]
                    if denom > 0:
                        number /= float(denom)
                        if not 0 <= number <= 1:
                            measure_flags.add('share_outside_unit_interval')
                    else:
                        number = None
                        measure_flags.add('share_denominator_not_positive')
                    shares[measure].append(number)
                targets.append(('bea_io', 'bea_io_use', COMMODITY, unit(COMMODITY, c),
                                INDUSTRY, unit(INDUSTRY, j), measure, number, None, 'none',
                                None, None, 'bea_io_2017_benchmark_detail_use_before_'
                                'redefinitions_producer', 'bea_io=2017_benchmark', universe,
                                sorted(measure_flags)))
    roles = Counter(role for _, _, role in [*rows.values(), *cols.values()])
    report = {'code_counts': {key: roles[key] for key in ('commodity', 'industry', 'final_demand',
                                                           'value_added')},
              'cell_counts': counts,
              'no_naics_member': {key: {'cells': len(v), 'value': math.fsum(v)}
                                  for key, v in missing_values.items()},
              'share_distributions': {key: distribution(v) for key, v in shares.items()},
              'total_gaps': gap_report(terms, denominators)}
    return targets, totals, report


def compare(root, run, pin):
    require(RUN.fullmatch(run))
    directory = checked_path(root, 'derived', 'bea', 'input-output', run)
    inventory = pinned_inventory(directory, pin)
    filenames = {'inputs.json', 'report.json', *(name + '.parquet' for name in TABLES)}
    require(set(inventory) == filenames)
    require({p.name for p in directory.iterdir()} == filenames | {'outputs.json'})
    files = {name: verified_file(directory, name, inventory[name]) for name in filenames}
    inputs = json.loads(files['inputs.json'].read_bytes())
    require(inputs['run_id'] == run and inputs['layout'] == LAYOUT)
    snapshot = inputs['snapshot']
    require(date.fromisoformat(snapshot).isoformat() == snapshot)
    raw_dir = checked_path(root, 'raw', 'bea', 'input-output', snapshot)
    citations = {record['path']: record for record in inputs['raw']}
    expected = {name: f'bea/input-output/{snapshot}/{name}' for name in (ZIP_NAME, CONCORDANCE)}
    require(len(inputs['raw']) == 2 and citations.keys() == set(expected.values()))
    raw = {name: verified_file(raw_dir, name, citations[path]) for name, path in expected.items()}
    classification = classifications(root, inputs['codes'])
    with ZipFile(raw[ZIP_NAME]) as archive:
        member = LAYOUT['use']['member']
        require(archive.namelist().count(member) == 1)
        grid = read_sheet(io.BytesIO(archive.read(member)), LAYOUT['use']['sheet'])
    concordance = groups(read_sheet(raw[CONCORDANCE], LAYOUT['concordance']['sheet']))
    rows, columns = use_axes(grid)
    codes, code_report = code_rows(rows, columns, concordance, classification)
    targets, totals, use_report = use_tables(grid, rows, columns, codes, snapshot)
    report = json.loads(files['report.json'].read_bytes())
    require(isinstance(report, dict))
    reported_counts = {}
    rebuilt_counts = {}
    equalities = {}
    for table, expected_rows in ((CODES, codes), (TOTALS, totals), (TARGETS, targets)):
        reported_counts[table] = report['tables'][table]['rows']
        rebuilt_counts[table] = len(expected_rows)
        filename = table + '.parquet'
        actual = pl.read_parquet(files[filename])
        schema = actual.schema
        record = dict(inventory[filename])
        require(record['rows'] == actual.height and record['columns'] == actual.columns
                and record['schema'] == {col: str(dtype) for col, dtype in schema.items()})
        result = pl.DataFrame(expected_rows, schema=SCHEMAS[table], orient='row')
        equalities[table + '_equal'] = (list(schema.items()) == list(result.schema.items())
                                        and actual.equals(result))
    equalities['table_counts_equal'] = (json.dumps(reported_counts, sort_keys=True)
                                       == json.dumps(rebuilt_counts, sort_keys=True))
    for name, expected_section in (('codes', code_report), ('use', use_report)):
        key = 'code_report_equal' if name == 'codes' else 'use_report_equal'
        equalities[key] = (json.dumps(expected_section, sort_keys=True, allow_nan=False)
                           == json.dumps(report.get(name), sort_keys=True, allow_nan=False))
    return dict(equalities, equal=all(equalities.values()), code_rows=len(codes),
                total_rows=len(totals), target_rows=len(targets),
                review_lines=len(use_report['total_gaps']['outside_nonzero_bound']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', required=True, type=Path)
    parser.add_argument('--run', required=True)
    parser.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args()
    try:
        result = compare(args.data_dir, args.run, args.outputs_sha256)
    except OSError:
        reason = 'filesystem'
    except (ValueError, TypeError, KeyError, IndexError, BadZipFile, ET.ParseError,
            ArithmeticError, pl.exceptions.PolarsError):
        reason = 'validation'
    else:
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0 if result['equal'] else 1
    safe_run = args.run if RUN.fullmatch(args.run) else '-'
    print(f'BEA input-output reconcile failed: {reason}; run {safe_run}; '
          f'path derived/bea/input-output/{safe_run}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
