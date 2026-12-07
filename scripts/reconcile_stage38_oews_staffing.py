'''Independently reconstruct both staffing panels from locally pinned publisher evidence.'''

import argparse
import hashlib
import itertools
import json
import math
import posixpath
import re
import stat
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import polars as pl

IND = ('native_naics', 'native_industry_type', 'native_ownership')
SOC = ('native_soc', 'native_soc_type')
FIELDS = (*IND, *SOC, 'raw_employment', 'raw_rse')
LEVEL = {3: 'subsector', 4: 'industry_group'}
ARCHIVE = 'oesm25in4.zip'
URL = 'https://www.bls.gov/oes/special-requests/' + ARCHIVE
CODE_TABLES = (
    'naics_nodes naics_edges soc_nodes soc_edges naics_native_nodes naics_concordance '
    'filing_rules code_paths filing_rule_labels filing_rule_membership ita_naics_lookup '
    'ita_300a_canonical'
).split()
TABLES = [
    'source_cells',
    *(
        f'{name}_naics{grain}'
        for grain in LEVEL
        for name in ('cell_inventory', 'staffing_targets')
    ),
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path, pin=None):
    body = path.read_bytes()
    if pin is not None:
        require(hashlib.sha256(body).hexdigest() == pin, f'detached pin differs for {path.name}')
    obj = json.loads(body)
    require(isinstance(obj, dict), f'{path.name}: expected JSON object')
    return obj


def checked_path(root, relative):
    parts = relative.split('/')
    require(
        all(p not in ('', '.', '..') and ':' not in p and '\\' not in p for p in parts),
        f'unsafe relative path {relative!r}',
    )
    path = root.joinpath(*parts)
    require(path.resolve() == path.absolute(), f'symlink in {path}')
    return path


def verify_records(directory, records, names, detached):
    require(set(records) == names, 'unexpected inventory names')
    actual = {
        p.relative_to(directory).as_posix()
        for p in directory.rglob('*')
        if p.is_file() or p.is_symlink()
    }
    require(actual == names | {detached}, 'unexpected files on disk')
    for name, record in records.items():
        path = checked_path(directory, name)
        measured = dict(size=path.stat().st_size, sha256=digest(path))
        if name.endswith('.parquet') and (directory.parent.name != 'codes' or 'schema' in record):
            frame = pl.scan_parquet(path)
            schema = frame.collect_schema()
            measured.update(
                columns=schema.names(),
                schema={k: str(v) for k, v in schema.items()},
                rows=frame.select(pl.len()).collect().item(),
            )
        require(measured == record, f'inventory differs for {name}')


def bundle(root, location, run, pin, tables):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run), 'unsafe run id')
    directory = checked_path(root, f'{location}/{run}')
    records = read_json(checked_path(directory, 'outputs.json'), pin)
    verify_records(
        directory,
        records,
        {'inputs.json', 'report.json', *(t + '.parquet' for t in tables)},
        'outputs.json',
    )
    return directory, records


def load_codes(root, run, pin):
    directory, inventory = bundle(root, 'derived/codes', run, pin, CODE_TABLES)
    inputs = read_json(directory / 'inputs.json', inventory['inputs.json']['sha256'])
    report = read_json(directory / 'report.json', inventory['report.json']['sha256'])
    require(
        inputs['run_id'] == run
        and inputs['schema_version'] == report['schema_version'] == 'codes-ita-v1',
        'invalid Stage 4 identity',
    )
    log = manifest_index(root)
    for citation in inputs['raw']:
        name = citation['path']
        path = checked_path(root, 'raw/' + name)
        require(
            [{'through_date': None} | record for record in log[name]] == [citation]
            and digest(path) == citation['sha256']
            and path.stat().st_size == citation['size'],
            f'Stage 4 raw citation {name}',
        )
    source = inputs['source_parquet']
    path = checked_path(root, source['path'])
    require(
        digest(path) == source['sha256'] and path.stat().st_size == source['size'],
        'Stage 4 source summary differs',
    )
    result = {}
    for system, vintage, levels in [('naics', 2022, LEVEL.values()), ('soc', 2018, ['detailed'])]:
        frame = pl.read_parquet(directory / f'{system}_nodes.parquet')
        schema = {
            'node_id': 'String',
            'system': 'String',
            'vintage': 'Int64',
            'level': 'String',
            'code': 'String',
            'title': 'String',
        }
        require(
            list(schema.items()) == [(k, str(v)) for k, v in frame.schema.items()], 'node schema'
        )
        for row in frame.iter_rows(named=True):
            level, code = row['level'], row['code']
            if (row['system'], row['vintage']) != (system, vintage) or level not in levels:
                continue
            key = level, code
            require(
                key not in result and row['node_id'] == f'{system}:{vintage}:{level}:{code}',
                'inconsistent canonical node',
            )
            result[key] = row['node_id']
    return result


def manifest_index(root):
    manifest = defaultdict(list)
    with checked_path(root, 'raw/manifest.jsonl').open() as stream:
        for line in stream:
            item = json.loads(line)
            manifest[item['path']].append(item)
    return manifest


def release(root, pin):
    directory = checked_path(root, 'raw/oews/national-industry/may2025')
    receipt = read_json(checked_path(directory, 'release.json'), pin)
    files = receipt['files']
    layout = read_json(checked_path(directory, 'layout.json'), files['layout.json']['sha256'])
    docs = layout['evidence']
    require(
        layout['legend'] in docs
        and receipt['archive_url'] == URL
        and all(layout[k] == receipt[k] for k in ('release', 'revision')),
        'release identity',
    )
    names = {ARCHIVE, 'layout.json'}
    for entry in docs.values():
        name = 'evidence/' + entry['path']
        require(entry['locator'] and files[name]['sha256'] == entry['sha256'], 'evidence differs')
        names.add(name)
    verify_records(directory, files, names, 'release.json')
    manifest = manifest_index(root)
    acquired = datetime.fromisoformat(receipt['acquired_at'])
    require(acquired.utcoffset() is not None, 'missing release timezone')
    for name in names | {'release.json'}:
        file = directory / name
        relative = file.relative_to(root / 'raw').as_posix()
        expected = dict(
            path=relative,
            sha256=pin if name == 'release.json' else files[name]['sha256'],
            size=file.stat().st_size,
            client='oews_staffing',
            client_version='1',
            retrieved_at=acquired.astimezone(UTC).isoformat(timespec='seconds'),
            source_url=URL if name == ARCHIVE else None,
            collection=None,
            extract_number=None,
            samples=[],
            proxies=[],
            through_date=None,
        )
        require(manifest[relative] == [expected], f'raw manifest differs for {name}')
    return directory / ARCHIVE, layout, receipt


def worksheet_rows(book, sheet, strings):
    with book.open(sheet) as stream:
        for _, element in ET.iterparse(stream, events=('end',)):
            if element.tag.rsplit('}', 1)[-1] != 'row':
                continue
            cells = {}
            for cell in element.findall('{*}c'):
                column = re.fullmatch(r'([A-Z]+)\d+', cell.attrib['r'])[1]
                value = cell.findtext('{*}v')
                kind = cell.get('t')
                if kind == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.findall('.//{*}t'))
                elif kind == 's':
                    value = strings[int(value)]
                elif kind in (None, 'n') and value is not None:
                    # Numeric XLSX values have no significant trailing decimal zeros.
                    value = format(Decimal(value), 'f')
                    if '.' in value:
                        value = value.rstrip('0').rstrip('.')
                cells[column] = value
            yield int(element.attrib['r']), cells
            element.clear()


def workbook_rows(body, member, spec):
    with ZipFile(BytesIO(body)) as book:
        rel = ET.fromstring(book.read('xl/_rels/workbook.xml.rels'))
        targets = {
            r.attrib['Id']: posixpath.normpath(posixpath.join('xl', r.attrib['Target'])).lstrip(
                '/'
            )
            for r in rel
        }
        strings = []
        for r in rel:
            if r.attrib['Type'].endswith('/sharedStrings'):
                doc = ET.fromstring(book.read(targets[r.attrib['Id']]))
                strings = [''.join(t.text or '' for t in item.findall('.//{*}t')) for item in doc]
        doc = ET.fromstring(book.read('xl/workbook.xml'))
        sheets = {
            s.attrib['name']: targets[next(v for k, v in s.attrib.items() if k.endswith('}id'))]
            for s in doc.findall('.//{*}sheet')
        }
        for name, tab in spec['sheets'].items():
            indices = None
            for number, cells in worksheet_rows(book, sheets[name], strings):
                if number == tab['header_row']:
                    indices = {}
                    require(set(tab['columns']) == set(FIELDS), 'missing source fields')
                    for field, label in tab['columns'].items():
                        if label is None and field == 'raw_rse':
                            continue
                        matches = [key for key, value in cells.items() if value == label]
                        require(len(matches) == 1, f'bad column {label}')
                        indices[field] = matches[0]
                elif number > tab['header_row'] and any(v is not None for v in cells.values()):
                    require(indices is not None, 'missing header')
                    yield dict(
                        member=member,
                        sheet=name,
                        excel_row=number,
                        **{f: cells.get(indices.get(f)) for f in FIELDS},
                    )
            require(indices is not None, 'missing header')


def records(path, layout, receipt):
    with ZipFile(path) as archive:
        names = archive.namelist()
        require(
            len(names) == len(set(names))
            and all(not stat.S_ISLNK(i.external_attr >> 16) for i in archive.infolist()),
            'invalid archive directory',
        )
        books = sorted(n for n in names if n.lower().endswith('.xlsx'))
        if 'members' in layout:
            members = layout['members']
            require(
                digest(path) == layout['archive_sha256']
                and books
                == sorted([*members, *layout['excluded_members'], *layout['archive_evidence']]),
                'workbook inventory',
            )
            for member, key in layout['archive_evidence'].items():
                require(
                    hashlib.sha256(archive.read(member)).hexdigest()
                    == layout['evidence'][key]['sha256'],
                    'embedded evidence differs',
                )
            pins = receipt['member_sha256s']
            require(pins == {k: v['sha256'] for k, v in members.items()}, 'workbook receipt')
        else:
            member = layout['member']
            require(books == [member] and receipt['member'] == member, 'workbook identity')
            members, pins = {member: layout}, {member: receipt['member_sha256']}
        for member, spec in members.items():
            body = archive.read(member)
            require(hashlib.sha256(body).hexdigest() == pins[member], 'workbook bytes differ')
            yield from workbook_rows(body, member, spec)


def identity(row, keys):
    return tuple(row[k] for k in keys)


def measure(token, legend, jobs):
    token = '' if token is None else token
    if token in legend:
        require(legend[token] in ('suppressed', 'unavailable'), 'invalid status')
        return None, legend[token]
    require(
        re.fullmatch(r'\+?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?\d+)?', token),
        f'unrecognized measurement {token!r}',
    )
    number = Decimal(token)
    if jobs:
        require(number == int(number) and number <= 2**63 - 1, 'invalid job count')
        return int(number), 'numeric'
    require(math.isfinite(float(number)), 'nonfinite precision')
    return float(number), 'numeric'


def classify(raw, layout, nodes):
    indexes = {}
    for field, keys in [('industries', IND), ('occupations', SOC)]:
        index = {}
        for entry in layout[field]:
            key = identity(entry, keys)
            require(
                key not in index and entry['reason'] and entry['evidence'] in layout['evidence'],
                'invalid native identity',
            )
            if field == 'industries' and entry['disposition'] == 'exact':
                require(
                    entry['nonoverlap'] is True and entry['grain'] in LEVEL, 'overlapping industry'
                )
            index[key] = entry
        indexes[field] = index
    found = set()
    for row in raw:
        industry = indexes['industries'].get(identity(row, IND), {})
        row['grain'] = industry.get('grain')
        for label, entry, level, node_key in [
            ('industry', industry, LEVEL.get(row['grain']), 'naics_node_id'),
            ('soc', indexes['occupations'].get(identity(row, SOC), {}), 'detailed', 'soc_node_id'),
        ]:
            node = nodes.get((level, entry.get('code')))
            fallback = 'unmapped_' + label
            status = entry.get('disposition', fallback)
            reason = entry.get('reason', 'No registered source identity')
            if status == 'exact' and node is None:
                status, reason = fallback, 'Registered identity absent from selected reference'
            row.update(
                {
                    node_key: node,
                    label + '_disposition': status,
                    label + '_reason': reason,
                    label + '_evidence': entry.get('evidence'),
                }
            )
        row['disposition'] = next(
            (row[k] for k in ['industry_disposition', 'soc_disposition'] if row[k] != 'exact'),
            'eligible',
        )
        if row['disposition'] == 'eligible':
            key = identity(row, ('grain', 'naics_node_id', 'soc_node_id'))
            require(key not in found, 'duplicate eligible cell')
            found.add(key)
        row['employment'], row['employment_status'] = measure(
            row['raw_employment'], layout['statuses']['employment'], True
        )
        spec = layout.get('members', {}).get(row['member'], layout)
        if spec['sheets'][row['sheet']]['columns']['raw_rse'] is None:
            require(layout['rse_absence_evidence'] in layout['evidence'], 'missing RSE evidence')
            row['employment_rse_pct'], row['rse_status'] = None, 'unavailable'
        else:
            row['employment_rse_pct'], row['rse_status'] = measure(
                row['raw_rse'], layout['statuses']['rse'], False
            )
        yield row


def scope(layout, nodes, grain, observed):
    reports = []
    for level, field, scope_field, keys in [
        (LEVEL[grain], 'industries', 'industry_scope', IND),
        ('detailed', 'occupations', 'occupation_scope', SOC),
    ]:
        industry = field == 'industries'
        by_code = defaultdict(list)
        for entry in [*layout[field], *layout.get(scope_field, [])]:
            if not industry or entry.get('grain') == grain:
                by_code[entry.get('code')].append(entry)
        report = {}
        for (node_level, code), node in nodes.items():
            if level != node_level:
                continue
            entries = by_code[code]
            statuses = {e['disposition'] for e in entries}
            if 'out_of_scope' in statuses:
                require('exact' not in statuses, 'conflicting scope')
                category = 'out_of_scope'
            elif 'exact' in statuses:
                category = (
                    'eligible' if not industry or node in observed else 'missing_published_group'
                )
            elif not industry:
                category = 'uncertain'
            else:
                category = next(
                    (s for s in ('unresolved_ownership', 'narrow_ownership') if s in statuses),
                    'mapping_loss' if entries else 'missing_published_group',
                )
            report[node] = dict(
                code=code,
                category=category,
                observed_exact_group=node in observed if industry else None,
                registration_gap=None if entries else 'No registered source identity.',
                registrations=[
                    {k: e[k] for k in (*keys, 'disposition', 'reason', 'evidence') if k in e}
                    for e in entries
                ],
            )
        reports.append(report)
    return reports


def mass(rows, decisions, jobs):
    locators = []
    candidates = []
    reason = 'absent_total'
    for row in rows:
        decision = decisions.get(identity(row, (*IND, *SOC)), {})
        comparison = decision.get('comparison', {})
        locators.append(
            dict(
                native_identity={k: row[k] for k in (*IND, *SOC)},
                **{k: row[k] for k in ('member', 'sheet', 'excel_row', 'employment_status')},
                jobs=row['employment'],
                comparison=comparison,
                evidence=decision.get('evidence'),
                reason=decision.get('reason', 'No registered total comparison.'),
            )
        )
        gap = next(
            (d for d in ('universe', 'period', 'ownership') if comparison.get(d) != 'match'), None
        )
        if gap:
            reason = gap + '_' + comparison.get(gap, 'unknown')
        else:
            candidates.append(row)
    total = ratio = difference = None
    if len(candidates) > 1:
        reason = 'ambiguous_total'
    elif candidates:
        total = candidates[0]['employment']
        if total is None:
            reason = candidates[0]['employment_status']
        elif total == 0:
            reason = 'nonpositive_total'
        else:
            reason, ratio, difference = None, jobs / total, jobs - total
    return dict(
        released_jobs=jobs,
        published_total=total,
        mass_ratio=ratio,
        released_minus_total=difference,
        mass_reason=reason,
        total_locators=locators,
    )


def target(industry, soc, jobs):
    return dict(
        source='oews',
        family='oews_soc_staffing',
        unit_a_type='soc_detailed',
        unit_a=soc,
        unit_b_type='industry',
        unit_b='feature:industry:' + industry,
        measure='employment_jobs',
        value=float(jobs),
        se=None,
        se_method='none',
        n_unweighted=None,
        n_weighted=None,
        sample_set='may2025_national_industry',
        vintage='naics2022_soc2018',
        universe='oews_default_national_industry',
        flags=['count_not_published', 'published_aggregate', 'se_not_published'],
    )


def panel(source, layout, nodes, grain):
    native = [r for r in source if r['grain'] == grain]
    industry_scope, soc_scope = scope(
        layout,
        nodes,
        grain,
        {r['naics_node_id'] for r in native if r['industry_disposition'] == 'exact'},
    )
    industries = [k for k, v in industry_scope.items() if v['category'] == 'eligible']
    occupations = [k for k, v in soc_scope.items() if v['category'] != 'out_of_scope']
    released = {
        (r['naics_node_id'], r['soc_node_id']): r for r in native if r['disposition'] == 'eligible'
    }
    grid, targets = [], []
    support = {soc: set() for soc in occupations}
    jobs, counts, precision = Counter(), Counter(), Counter()
    blank = dict.fromkeys(
        (
            *FIELDS,
            'sheet',
            'member',
            'excel_row',
            'disposition',
            'industry_disposition',
            'soc_disposition',
            'industry_reason',
            'soc_reason',
            'industry_evidence',
            'soc_evidence',
            'employment',
            'employment_rse_pct',
        )
    )
    blank.update(grain=grain, employment_status='absent', rse_status='absent')
    for ind, soc in itertools.product(industries, occupations):
        row = dict(
            released.get((ind, soc), blank),
            naics_node_id=ind,
            soc_node_id=soc,
            uncertain_publication_scope=soc_scope[soc]['category'] == 'uncertain',
        )
        row['precision_unavailable'] = row['employment_rse_pct'] is None
        grid.append(row)
        if row['employment_status'] == 'numeric':
            value = row['employment']
            targets.append(target(ind, soc, value))
            support[soc].add(ind)
            counts.update((ind, soc))
            jobs[ind] += value
            jobs[soc] += value
            if not row['precision_unavailable']:
                precision[str(row['employment_rse_pct'])] += 1
    histogram = Counter({'0': 0})
    for a, b in itertools.combinations(support.values(), 2):
        histogram[str(len(a & b))] += 1
    comparisons = {
        identity(e, (*IND, *SOC)): e
        for e in layout.get('total_comparisons', [])
        if e['grain'] == grain
    }
    totals = defaultdict(list)
    for row in source:
        if (
            row['grain'] == grain
            and row['industry_disposition'] == 'exact'
            and row['soc_disposition'] == 'industry_total'
        ):
            totals[row['naics_node_id']].append(row)
        if (
            row['grain'] in (None, grain)
            and row['industry_disposition'] == 'occupation_total'
            and row['soc_disposition'] == 'exact'
        ):
            totals[row['soc_node_id']].append(row)

    def summaries(codes):
        return {
            k: dict(numeric_cells=counts[k], **mass(totals[k], comparisons, jobs[k]))
            for k in codes
        }

    report = dict(
        grain=grain,
        industry_scope=industry_scope,
        soc_scope=soc_scope,
        evidence=layout['evidence'],
        industry_categories=Counter(v['category'] for v in industry_scope.values()),
        occupation_categories=Counter(v['category'] for v in soc_scope.values()),
        canonical_industries=len(industry_scope),
        canonical_occupations=len(soc_scope),
        in_scope_occupations=len(occupations),
        eligible_industries=len(industries),
        source_rows=len(native),
        source_dispositions=Counter(r['disposition'] for r in native),
        unassigned_source_dispositions=Counter(
            r['disposition'] for r in source if r['grain'] is None
        ),
        grid_cells=len(grid),
        employment_status_counts=Counter(r['employment_status'] for r in grid),
        rse_status_counts=Counter(r['rse_status'] for r in grid),
        precision=dict(
            with_rse=precision.total(),
            without_rse=len(targets) - precision.total(),
            rse_pct_frequency=precision,
        ),
        occupations=summaries(occupations),
        industries=summaries(industries),
        pair_count=math.comb(len(occupations), 2),
        pair_support=histogram,
        numerator='Sum of numeric jobs in eligible cells at this published grain.',
        denominator='Positive same-archive total matching universe, period and ownership '
        'for the occupation across industries or the industry across occupations.',
    )
    return grid, targets, report


def table_schema(name):
    source = dict.fromkeys(('member', 'sheet', *FIELDS), pl.String)
    source.update(excel_row=pl.Int64, grain=pl.Int64)
    source.update(
        dict.fromkeys(
            (
                'naics_node_id',
                'soc_node_id',
                'disposition',
                'industry_disposition',
                'soc_disposition',
                'industry_reason',
                'soc_reason',
                'industry_evidence',
                'soc_evidence',
                'employment_status',
                'rse_status',
            ),
            pl.String,
        )
    )
    source.update(employment=pl.Int64, employment_rse_pct=pl.Float64)
    if name == 'source_cells':
        return source
    if name.startswith('cell_inventory'):
        return {
            'naics_node_id': pl.String,
            'soc_node_id': pl.String,
            'uncertain_publication_scope': pl.Boolean,
            **source,
            'precision_unavailable': pl.Boolean,
        }
    schema = dict.fromkeys(target('', '', 0), pl.String)
    schema.update(
        value=pl.Float64,
        se=pl.Float64,
        n_unweighted=pl.UInt64,
        n_weighted=pl.Float64,
        flags=pl.List(pl.String),
    )
    return schema


def different_fields(actual, expected):
    fields = actual.keys() ^ expected.keys()
    fields.update(k for k in actual.keys() & expected.keys() if actual[k] != expected[k])
    if 'raw_rse' in fields and actual.get('rse_status') == expected.get('rse_status') == 'numeric':
        # Excel numeric cells can have several decimal spellings of the same binary64 RSE.
        try:
            left, _ = measure(actual.get('raw_rse'), {}, False)
            right, _ = measure(expected.get('raw_rse'), {}, False)
        except ValueError:
            pass  # A status token or malformed numeric literal remains a discrepancy.
        else:
            if left == right:
                fields.remove('raw_rse')
    return sorted(fields)


def compare_rows(directory, name, expected, keys, mismatches):
    actual = pl.read_parquet(directory / (name + '.parquet'))
    if list(actual.schema.items()) != list(table_schema(name).items()):
        mismatches.append(dict(check=name + '.schema'))
        return
    by_key = {identity(row, keys): row for row in expected}
    seen = set()
    for row in actual.iter_rows(named=True):
        key = identity(row, keys)
        if key in seen or row != by_key.get(key):
            original = by_key.get(key, {})
            fields = different_fields(row, original)
            if key in seen or key not in by_key or fields:
                mismatches.append(dict(check=name, key=key, fields=fields))
                return
        seen.add(key)
    if seen != by_key.keys():
        mismatches.append(dict(check=name, missing_key=next(iter(by_key.keys() - seen))))


def reconcile(data_dir, run_id, outputs_sha256, release_sha256, codes_run, codes_outputs_sha256):
    directory, inventory = bundle(
        data_dir, 'derived/oews/soc-staffing', run_id, outputs_sha256, TABLES
    )
    path, layout, receipt = release(data_dir, release_sha256)
    nodes = load_codes(data_dir, codes_run, codes_outputs_sha256)
    issues = []
    inputs = read_json(directory / 'inputs.json', inventory['inputs.json']['sha256'])
    for key, value in dict(
        run_id=run_id,
        release_sha256=release_sha256,
        codes_run=codes_run,
        codes_outputs_sha256=codes_outputs_sha256,
        schema_version='oews-staffing-v1',
    ).items():
        if inputs.get(key) != value:
            issues.append(dict(check='inputs.' + key, expected=value, actual=inputs.get(key)))
    source = sorted(
        classify(records(path, layout, receipt), layout, nodes),
        key=lambda r: identity(r, ('member', 'sheet', 'excel_row')),
    )
    compare_rows(directory, 'source_cells', source, ('member', 'sheet', 'excel_row'), issues)
    actual = read_json(directory / 'report.json', inventory['report.json']['sha256'])
    grains = actual.get('grains')
    require(isinstance(grains, dict), 'grains: expected JSON object')
    for key, section in grains.items():
        require(isinstance(section, dict), f'grains.{key}: expected JSON object')
    if actual.get('schema_version') != 'oews-staffing-v1' or set(grains) != {
        '3',
        '4',
    }:
        issues.append(dict(check='report.schema'))
    for grain in LEVEL:
        grid, targets, report = panel(source, layout, nodes, grain)
        compare_rows(
            directory,
            f'cell_inventory_naics{grain}',
            grid,
            ('naics_node_id', 'soc_node_id'),
            issues,
        )
        compare_rows(
            directory, f'staffing_targets_naics{grain}', targets, ('unit_a', 'unit_b'), issues
        )
        recorded = grains.get(str(grain), {})
        for key in sorted(report.keys() | recorded.keys()):
            if (
                key not in report
                or key not in recorded
                or json.dumps(report[key], sort_keys=True)
                != json.dumps(recorded[key], sort_keys=True)
            ):
                issues.append(dict(check=f'report.naics{grain}.{key}'))
    return dict(run_id=run_id, equal=not issues, mismatches=issues)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('--data-dir', type=Path, required=True)
    for option in ('outputs-sha256', 'release-sha256', 'codes-run', 'codes-outputs-sha256'):
        parser.add_argument('--' + option, required=True)
    try:
        result = reconcile(**vars(parser.parse_args()))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        InvalidOperation,
        BadZipFile,
        ET.ParseError,
        pl.exceptions.PolarsError,
    ) as error:
        print(json.dumps(dict(error=str(error))), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(not result['equal'])


if __name__ == '__main__':
    sys.exit(main())
