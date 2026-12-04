'''Offline, source-position reconciliation of the two Stage 12 publications.'''

import argparse
import gzip
import hashlib
import json
import math
import re
import shutil
import sqlite3
import zlib
from collections import Counter
from contextlib import closing
from decimal import Decimal, localcontext
from html.parser import HTMLParser
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import polars as pl
import stage12_independent_estimates as science
import stage12_independent_parquet as replica_io

ROOTS = {'codes': 'derived/codes', 'ipums': 'derived/ipums/verification',
         'mapping': 'derived/acs/mapping', 'geography': 'derived/geography',
         'acs_staffing': 'derived/acs/targets', 'cps_units': 'derived/cps/job-flows',
         'earnings': 'raw/references/stage12-cps-earnings',
         'acs': 'derived/acs/worker-profiles', 'cps': 'derived/cps/cross-sections'}
MEMBERS = {'codes': ('naics_nodes', 'soc_nodes', 'code_paths'),
           'ipums': ('sample_counts', 'weight_diagnostics', 'conversion_parity'),
           'geography': ('geography_nodes',), 'mapping': ('acs_core_canonical', 'acs_code_lookup'),
           'acs_staffing': ('target_support', 'replicate_estimates', 'targets_observed',
                            'target_units'), 'cps_units': ('cps_category_units',)}
KEYS = {'acs': ('codes', 'ipums', 'mapping'),
        'cps': ('codes', 'ipums', 'geography', 'acs_staffing', 'cps_units', 'earnings')}
OUTPUTS = ('targets', 'support', 'replicates', 'diagnostics', 'features', 'units')
BATCH = 8192
POLICIES = ('strict', 'sensitivity')


# Detached upstream identities adopted in the Stage 4/5/7/8/9/11 findings.
RELEASES = {
    'codes': ('stage4_v11_20261013_r2',
              '15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a'),
    'ipums': ('stage7_ipums_verification_20261015_r2',
              'db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc'),
    'mapping': ('stage8_acs_mapping_20261018_r7',
                '1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4'),
    'geography': ('stage5_geography_20261014',
                  '5584b122d45a3617e731f7179d53e9625eb67fd15515d0cd7a5dab366132290d'),
    'acs_staffing': ('stage9_acs_targets_20261126_r5',
                     '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26'),
    'cps_units': ('stage11_cps_job_flows_20261124_r1',
                  '0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e')}
SAMPLES = {'acs/core': {'us2023a', 'us2024a'}, 'cps/asec': {'cps2025_03s', 'cps2026_03s'},
           'cps/monthly': set("""cps2025_01b cps2025_02s cps2025_03b cps2025_04b cps2025_05s
               cps2025_06s cps2025_07b cps2025_08s cps2025_09s cps2025_11s cps2025_12s
               cps2026_01s cps2026_02b cps2026_03b cps2026_04s cps2026_05s cps2026_06s
               cps2026_07s cps2026_08s cps2026_09s""".split())}
# Documentary anchors for the independently applied eligibility, pay, and hours rules.
# The receipt selects original bytes; it does not get to define the meaning of a named rule.
REFERENCE_RULES = {
    'earner_study': ('cps/outgoing_rotation_notes.shtml', {
        'outgoing_months': 'month-in-sample 4 or 8',
        'earner_weight': 'Researchers should use the earnings weight EARNWT',
        'positive_weight_universe': 'employed persons in outgoing rotation groups '
                                    'age 16 and older',
    }),
    'hourly_topcodes': ('cps/hourly_earnings_topcodes.shtml', {
        'common_ceiling': 'IPUMS recommends using the lowest topcode value from HOURWAGE2 '
                          'across all months being analyzed',
        'monthly_cap': 'identified by taking the maximum of HOURWAGE2 values, '
                       'excluding NIU records',
    }),
    'hourwage2': ('cps-action/variables/hourwage2', {
        'hourly_rounded': 'Hourly wage (rounded)', 'hourly_niu': '999.99 = N.I.U.',
        'paid_hourly': 'for those workers paid an hourly wage (and coded as "2" in PAIDHOUR)',
    }),
    'earnweek2': ('cps-action/variables/EARNWEEK2', {
        'weekly_rounded': 'Weekly earnings (rounded)', 'weekly_niu': '999999.99 = N.I.U.',
        'weekly_reference': 'usually earned per week at their current job, before deductions',
    }),
    'uhrswork1': ('cps-action/variables/UHRSWORK1', {
        'usual_main_job_hours': 'Hours usually worked per week at main job',
        'maximum_hours_band': '99 = 99 hours per week or more',
        'hours_vary_or_niu': '1994-onward basic monthly and ASEC: 999 = NIU '
                             '(Not in universe), 997 = Hours vary',
    }),
}


class DocumentText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.words = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        self.hidden += int(tag in ('script', 'style', 'head'))
        if tag in ('br', 'p', 'div', 'li', 'td', 'th', 'h1', 'h2', 'h3'):
            self.words.append(' ')

    def handle_endtag(self, tag):
        self.hidden -= int(tag in ('script', 'style', 'head'))

    def handle_data(self, text):
        if not self.hidden:
            self.words.append(text)


class Invalid(ValueError):
    '''A fixed aggregate-level reason safe for the result file.'''


def require(ok, reason='input_evidence'):
    if not ok:
        raise Invalid(reason)


def identifier(name):
    require(isinstance(name, str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', name),
            'unsafe_path')
    return name


def path(base, name):
    require(isinstance(name, str) and all(p not in ('', '.', '..') for p in name.split('/')),
            'unsafe_path')
    target = base / name
    require(not any(p.is_symlink() for p in [target, *target.parents]), 'unsafe_path')
    return target


def read(file):
    return json.loads(file.read_bytes())


def digest(file):
    with file.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pin(file, expected, reason):
    require(isinstance(expected, str) and re.fullmatch(r'[0-9a-f]{64}', expected)
            and digest(file) == expected, reason)


def member(directory, name, record, *, acs_replicates=False):
    file = path(directory, name)
    pin(file, record['sha256'], 'member_identity')
    require(file.stat().st_size == record['size'], 'member_identity')
    if 'columns' in record:
        if acs_replicates:
            schema, rows = replica_io.identity(file)
        else:
            schema = pl.read_parquet_schema(file)
            rows = pl.scan_parquet(file).select(pl.len()).collect().item()
        require(list(schema) == record['columns'] and
                {k: str(v) for k, v in schema.items()} == record['schema'] and
                rows == record['rows'],
                'member_identity')
    return file


def manifest(root):
    records = {}
    for line in path(root, 'raw/manifest.jsonl').read_text().splitlines():
        entry = json.loads(line)
        require(entry['path'] not in records)
        records[entry['path']] = entry
    return records


def affirms(text, phrase):
    normalized = ' '.join(phrase.lower().split())
    found = list(re.finditer(r'(?<!\w)' + re.escape(normalized) + r'(?!\w)', text))
    negated = re.compile(r'\b(?:not|never|no longer)(?: (?:use|apply|accept|the))* $')
    return bool(found) and all(not negated.search(text[:m.start()]) for m in found)


def earnings_receipt(root, file, item, raw):
    reason = 'earnings_evidence'
    receipt = read(file)
    relative = file.relative_to(root / 'raw').as_posix()
    registered = raw.get(relative)
    require(registered and registered['sha256'] == item['sha256'] and
            registered['size'] == file.stat().st_size and registered['client'] == 'embedding-data'
            and registered['source_url'] is None and not registered['proxies'], reason)
    require(not file.parent.with_name(file.parent.name + '.part').exists() and
            not (file.parent / '.registration.json').exists(), reason)
    require(receipt['reference_id'] == item['id'] and
            receipt['version'] == 'stage12-cps-earnings-v1' and
            set(receipt['originals']) == REFERENCE_RULES.keys(), reason)
    for kind, (url, evidence) in REFERENCE_RULES.items():
        entry = receipt['originals'][kind]
        citation = entry['citation']
        name = file.parent.relative_to(root / 'raw').as_posix() + '/' + kind + '.html'
        require(citation == raw.get(name) and citation['path'] == name and
                citation['source_url'] == 'https://cps.ipums.org/' + url and
                citation['client'] == 'httpx' and not citation['proxies'], reason)
        original = member(root / 'raw', name, citation)
        claimed = entry['rules']
        require(len(claimed) == len(evidence) and
                {r['rule']: r['locator'] for r in claimed} == evidence, reason)
        doc = DocumentText()
        doc.feed(original.read_text())
        doc.close()
        text = ' '.join(''.join(doc.words).lower().split())
        require(all(affirms(text, locator) for locator in evidence.values()), reason)
    return dict(reference_id=item['id'], receipt_sha256=item['sha256'])


def read_inputs(root, survey, selection):
    require(set(selection) == set(KEYS[survey]), 'input_selection')
    files, records, inventories = {}, {}, {}
    for key, item in selection.items():
        require(set(item) == {'id', 'sha256'}, 'input_selection')
        directory = path(root, ROOTS[key] + '/' + identifier(item['id']))
        file = path(directory, 'receipt.json' if key == 'earnings' else 'outputs.json')
        pin(file, item['sha256'], 'input_pin')
        inventories[key] = file
    raw = manifest(root)
    receipts = {}
    for key, file in inventories.items():
        if key == 'earnings':
            receipts[key] = earnings_receipt(root, file, selection[key], raw)
            continue
        inventory = read(file)
        records[key] = read(member(file.parent, 'inputs.json', inventory['inputs.json']))
        require(records[key]['run_id'] == selection[key]['id'])
        for name in MEMBERS[key]:
            child = name + '.parquet'
            files[name] = member(file.parent, child, inventory[child])
        if key == 'acs_staffing':
            files['r5_report'] = member(file.parent, 'report.json', inventory['report.json'])
    source = records['ipums']
    reference = source['references']['receipt_citation']
    require(reference == raw[reference['path']])
    member(root / 'raw', reference['path'], reference)
    def receipt(key, family, ref, sha):
        name = f'references/{family}/{identifier(ref)}/receipt.json'
        entry = raw[name]
        require(entry['sha256'] == sha)
        require(read(member(root / 'raw', name, entry))['reference_id'] == ref)
        receipts[key] = dict(reference_id=ref, receipt_sha256=sha)

    receipt('stage7_receipt', 'ipums-verification', source['references']['reference_id'],
            reference['sha256'])
    stage8 = (records['mapping'] if survey == 'acs' else
              records['acs_staffing']['mapping_provenance'])['references']
    receipt('stage8_receipt', 'acs-mapping', stage8['reference_id'], stage8['receipt_sha256'])
    requested = records['mapping' if survey == 'acs' else 'acs_staffing']['selected_upstreams']
    for key in ('codes', 'ipums', 'geography'):
        if key in selection:
            require(requested['request'][key + '_run'] == selection[key]['id'] and
                    requested['request'][key + '_outputs_sha256'] == selection[key]['sha256'])
    if survey == 'cps':
        r5, r11 = records['acs_staffing'], records['cps_units']['upstream']
        for key, parent in [('ipums', 'stage7_run'), ('codes', 'codes_run')]:
            require(r11[parent]['run_id'] == selection[key]['id'] and
                    r11[parent]['outputs_sha256'] == selection[key]['sha256'])
        ref = r11['cps_receipt']
        receipt('cps_receipt', 'cps-job-flows', ref['reference_id'], ref['receipt_sha256'])
        mapping = r5['mapping']
        parent = r11['stage8_mapping_run']
        require(all(mapping[k] == parent[k] for k in ('run_id', 'outputs_sha256')))
        pin(path(root, ROOTS['mapping'] + '/' + identifier(parent['run_id']) + '/outputs.json'),
            parent['outputs_sha256'], 'input_pin')
    deliveries = {k: v for k, v in source['deliveries'].items() if k.startswith(survey + '/')
                  and k in ('acs/core', 'cps/monthly', 'cps/asec')}
    require(set(deliveries) == ({'acs/core'} if survey == 'acs' else {'cps/monthly', 'cps/asec'}))
    for key, d in deliveries.items():
        name = identifier(d['delivery_id'])
        expected = {f'{key}/{name}/{filename}' for filename in
                    ('extract.json', name + '.xml', name + '.csv.gz')}
        require({r['path'] for r in d['raw_citations']} == expected)
        for r in d['raw_citations']:
            # Stage 7 serialized a null through_date for deliveries predating that field.
            require(({'through_date': None} | raw[r['path']]) == r)
            member(root / 'raw', r['path'], r)
        require(d['parquet'] == f'derived/{key}/{name}.parquet')
        member(root, d['parquet'], d['parquet_record'])
        sample_file = path(root, f'raw/{key}/{name}/extract.json')
        samples = list(read(sample_file)['samples'])
        require(set(samples) == SAMPLES[key] and len(samples) == len(SAMPLES[key]))
        require(all(r['samples'] == samples for r in d['raw_citations']))
        d['samples'] = samples
        if survey == 'acs':
            parent_source = records['mapping']['sources'][key]
        else:
            parent_source = records['cps_units']['deliveries'][key.split('/')[1]]
        identity_fields = ('delivery_id', 'parquet', 'parquet_record')
        require(all(parent_source[k] == d[k] for k in identity_fields))
    upstreams = {k: (item['id'], item['sha256']) for k, item in selection.items()
                 if k in RELEASES}
    real_data = any(r['client'] != 'fixture' for d in deliveries.values()
                    for r in d['raw_citations'])
    named = any(name.startswith(RELEASES[k][0]) or sha == RELEASES[k][1]
                for k, (name, sha) in upstreams.items())
    if real_data or named:
        require(all(v == RELEASES[k] for k, v in upstreams.items()), 'input_selection')
    files['receipts'] = receipts
    files['mapping_parent'] = (dict(run_id=selection['mapping']['id'],
                                    outputs_sha256=selection['mapping']['sha256'])
                               if survey == 'acs' else
                               {k: parent[k] for k in ('run_id', 'outputs_sha256')})
    return files, deliveries


def batches(frame):
    return (b for b in frame.collect_batches(chunk_size=BATCH, engine='streaming',
                                              maintain_order=True, lazy=True) if b.height)


def aligned(*frames):
    streams = [batches(f) for f in frames]
    pending = [next(s, None) for s in streams]
    while all(b is not None for b in pending):
        n = min(b.height for b in pending)
        yield [b.head(n) for b in pending]
        pending = [b.slice(n) if n < b.height else next(s, None)
                   for b, s in zip(pending, streams, strict=True)]
    require(all(b is None for b in pending), 'source_alignment')


def ddi_text(element):
    if element is None:
        return None
    return ''.join(element.itertext()).strip() or None


def domains(xml, frozen):
    fields = {}
    for var in ElementTree.parse(xml).findall('.//{*}dataDscr/{*}var'):
        name = var.attrib['name']
        require(name not in fields)
        categories = {}
        for category in var.findall('{*}catgry'):
            code = ddi_text(category.find('{*}catValu'))
            require(code is not None and code not in categories)
            categories[code] = ddi_text(category.find('{*}labl'))
        fields[name] = categories
    require(fields == {v['name']: {c['value']: c['label'] for c in v['categories']}
                       for v in frozen['variables']})
    return fields


def prepare(root, profile, delivery, files, scratch):
    name = delivery['delivery_id']
    originals = path(root, f'raw/{profile}/{name}')
    ddi = domains(originals / (name + '.xml'), delivery['ddi'])
    converted = pl.scan_parquet(root / delivery['parquet'])
    schema = converted.collect_schema()
    monthly = profile == 'cps/monthly'
    acs = profile == 'acs/core'
    source = 'acs' if acs else 'cps'
    weights = (['EARNWT', 'WTFINL'] if monthly else
               ['PERWT' if acs else 'ASECWT', *[f'REPWTP{i}' for i in
                                                range(1, 81 if acs else 161)]])
    summary = pl.read_parquet(files['weight_diagnostics']).filter(extract_key=profile)
    scales = dict(summary.select('variable', 'scale').iter_rows())
    require(all(k in ddi and k in scales for k in weights))
    require({k for k in schema if re.fullmatch(r'REPWTP\d+', k)} == set(weights[1:])
            if not monthly else True)
    csv = scratch / (source + '-' + name + '.csv')
    with gzip.open(originals / (name + '.csv.gz'), 'rb') as src, csv.open('xb') as dst:
        shutil.copyfileobj(src, dst, length=4 * 1024 * 1024)
    lexical = pl.scan_csv(csv, infer_schema=False)
    require(list(lexical.collect_schema()) == list(schema), 'source_alignment')
    normalized = [pl.col(k).str.zfill(4) if not acs and k in ('IND', 'OCC', 'INDLY', 'OCCLY')
                  else pl.col(k).cast(t) for k, t in schema.items()]
    frames = [lexical, converted]
    if acs:
        frames.append(pl.scan_parquet(files['acs_core_canonical']).select(
            *schema, 'source_row', 'source_parquet_sha256', 'acs_sample_id', 'acs_component_year',
            'acs_profile', 'acs_release_year', 'industry_code_lookup_id',
            'occupation_code_lookup_id'))
    parts = scratch / name
    parts.mkdir()
    applicable = ({'QMIGRAT1', 'QMIGST1B', 'QMIGRAT1G', 'QWHYMOVE'} if not monthly and not acs
                  else {f for flags in science.FEATURES[source].values() for f in flags}
                  | {'QEMPSTAT', 'QIND', 'QOCC'} | ({'QCLASSWK'} if acs else set()))
    flags = applicable & ddi.keys() & schema.keys()
    numeric = set(science.RAW_FIELDS) & set(schema)
    if monthly:
        numeric -= {'IND', 'OCC', 'HOURWAGE2', 'EARNWEEK2'}
    numeric -= {'INCWAGE_CPIU_2010'}
    expressions = [pl.col(k).cast(pl.Int64) for k in sorted(numeric | flags)]
    expressions.extend(pl.col(k).cast(pl.Decimal(38, scales[k])) for k in weights)
    missing_flags = science.FLAGS - flags
    expressions.extend(pl.lit(None, pl.Int64).alias(k) for k in sorted(missing_flags))
    if monthly:
        expressions += [pl.col(k).str.zfill(4) for k in ('IND', 'OCC')]
        expressions += [(pl.col(k).cast(pl.Decimal(20, 2)) * 100).cast(pl.Int64).alias(k)
                        for k in ('EARNWEEK2', 'HOURWAGE2')]
    if acs:
        literal = pl.col('INCWAGE_CPIU_2010')
        scale = lexical.select(literal.str.extract(r'\.([0-9]+)$', 1).str.len_chars()
                               .max().fill_null(0)).collect(engine='streaming').item()
        require(scale <= 38, 'source_literal')
        expressions += [pl.col(k).str.strip_chars(' ') for k in ('INDNAICS', 'OCCSOC')]
        expressions += [pl.col(k).str.strip_chars(' ').str.zfill(4) for k in ('IND', 'OCC')]
        expressions.append(literal.cast(pl.Decimal(38, scale)))
    amount_format = r'^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$'
    checks = []
    for k in weights:
        v = pl.col(k)
        require(0 <= scales[k] <= 38)
        valid = v.str.contains(amount_format) & (v.str.split('.').list.get(1, null_on_oob=True)
                                                 .str.len_chars().fill_null(0) <= scales[k])
        if not k.startswith('REPWTP'):
            valid &= v.cast(pl.Decimal(38, scales[k])) >= 0
        checks.append(~valid.fill_null(False))
    for k in ('EARNWEEK2', 'HOURWAGE2') if monthly else ():
        checks.append(pl.col(k).is_not_null() & ~pl.col(k).str.contains(
            r'^\+?(?:[0-9]+(?:\.[0-9]{0,2})?|\.[0-9]{1,2})$'))
    if acs:
        checks.append(pl.col('INCWAGE_CPIU_2010').is_not_null() &
                      ~pl.col('INCWAGE_CPIU_2010').str.contains(
                          amount_format))
    for k in flags:
        allowed = [int(c) for c in ddi[k]]
        checks.append(pl.col(k).is_not_null() & ~pl.col(k).cast(pl.Int64).is_in(allowed))
    if acs:
        sample_ids = {}
        for sample in delivery['samples']:
            code, = [int(k) for k, label in ddi['SAMPLE'].items()
                     if label == sample[2:6] + ' ACS']
            sample_ids[code] = sample
    offset = 0
    sample_counts = Counter()
    for number, group in enumerate(aligned(*frames)):
        raw, original, *companion = group
        require(raw.select(normalized).equals(original), 'source_alignment')
        require(not raw.select(pl.any_horizontal(checks).any()).item(), 'source_literal')
        table = raw.select(expressions).with_row_index('position', offset=offset)
        if acs:
            c = companion[0]
            require(c.select(list(schema)).equals(original) and c['source_row'].equals(
                table['position'].cast(pl.UInt64)), 'source_alignment')
            require(c.select(pl.all_horizontal(
                pl.col('source_parquet_sha256') == delivery['parquet_record']['sha256'],
                pl.col('SAMPLE').cast(pl.Int64).replace_strict(sample_ids) ==
                pl.col('acs_sample_id'), pl.col('acs_profile') == profile,
                pl.col('acs_component_year') == pl.col('YEAR'),
                pl.col('acs_release_year') == pl.col('YEAR'),
                pl.col('acs_sample_id') == pl.format('us{}a', 'YEAR')).fill_null(False).all()
            ).item(), 'source_alignment')
            table = table.hstack(c.select('industry_code_lookup_id', 'occupation_code_lookup_id'))
            counts = c.group_by('acs_sample_id').len().iter_rows()
        else:
            months = {s[3:7] + '-' + s[8:10]: s for s in delivery['samples']}
            periods = table.select(pl.concat_str(pl.col('YEAR'), pl.col('MONTH').cast(pl.String)
                                                 .str.zfill(2), separator='-').alias('period'))
            counts = [(months[p], n) for p, n in periods.group_by('period').len().iter_rows()]
        sample_counts.update(dict(counts))
        table.write_parquet(parts / f'{number:07}.parquet')
        offset += table.height
    csv.unlink()
    expected = pl.read_parquet(files['sample_counts']).filter(extract_key=profile)
    require(dict(expected.group_by('sample_id').agg(pl.col('rows').sum()).iter_rows()) ==
            sample_counts and set(sample_counts) == set(delivery['samples'])
            and offset == delivery['parquet_record']['rows'], 'source_alignment')
    return pl.scan_parquet(parts / '*.parquet'), ddi


STAT = ['source', 'family', 'unit_a_type', 'unit_a', 'unit_b_type', 'unit_b', 'measure',
        'sample_set', 'vintage', 'universe']
DIAGNOSTIC = ['source', 'family', 'component', 'axis', 'base_universe', 'policy', 'feature',
              'unit_a', 'partition_kind', 'reason']
ORDER = {'targets': [*STAT[:7], 'se_method', *STAT[7:]],
         'support': ['frame', *STAT, 'record_kind', 'component'],
         'replicates': ['frame', *STAT, 'replicate'], 'diagnostics': DIAGNOSTIC,
         'staffing_comparison': ['policy', 'unit_a_type', 'unit_a', 'unit_b_type', 'unit_b'],
         'features': ['source', 'feature'], 'units': ['unit_type', 'unit']}
KEY = {**ORDER, 'replicates': ['frame', *STAT], 'targets': STAT}


def category(table, row):
    if table == 'staffing_comparison':
        return table
    family = row['family']
    name = ('migration' if family == 'migration_flow' else 'profile' if family == 'worker_profile'
            else 'shared_staffing' if row.get('frame') == 'sector_major' or
            row.get('feature') == 'sector_major' else 'native_staffing')
    return name + '_' + table


def relevant(table, r):
    return (table not in ('units', 'features') and (table != 'diagnostics' or
            r['family'] == 'migration_flow' or r['feature'] == 'sector_major'))


def public_key(table, r):
    return science.compact([r[k] for k in KEY[table]])


def missing_key(table, row):
    if table in ('targets', 'support', 'replicates'):
        return science.compact([row.get('frame', 'native'), *[row[k] for k in STAT]])
    return table + ':' + public_key(table, row)


class Book:
    '''Disk-backed expected aggregate keys. Store one compressed-width vector per statistic.'''

    def __init__(self, db, components):
        self.db = db
        self.components = components
        self.expected = Counter()
        self.compared = Counter()
        self.reasons = Counter()
        self.fields = Counter()
        self.maxima = {}
        self.populations = {}

        self.missing_rows = 0
        self.extra = 0
        self.pending = []
        self.rep_key = None
        db.execute('PRAGMA cache_size=-8192')
        db.execute('PRAGMA temp_store=FILE')
        db.execute('PRAGMA cache_spill=ON')
        db.execute('PRAGMA mmap_size=0')
        db.execute('CREATE TABLE expected (tab,k,category,identity,payload,'
                   'PRIMARY KEY(tab,k)) WITHOUT ROWID')
        db.execute('CREATE TABLE missing (identity PRIMARY KEY) WITHOUT ROWID')

    def population(self, table, row, side, count):
        if table not in ('targets', 'support', 'replicates'):
            return
        fields = dict(table=table, source=row['source'], frame=row.get('frame', 'native'),
                      family=row['family'], sample_set=row['sample_set'], universe=row['universe'])
        key = tuple(fields.values())
        summary = self.populations.setdefault(key, dict(**fields, expected=0, compared=0))
        summary[side] += count

    def put(self, table, row, payload):
        key = public_key(table, row)
        cat = category(table, row)
        encoded = science.compact(payload)
        if table == 'replicates':
            raw = encoded.encode()
            require(0 < len(payload) <= 200 and len(raw) <= 1 << 20, 'replicate_vector')
            encoded = zlib.compress(raw, level=1)
        self.db.execute('INSERT INTO expected VALUES (?,?,?,?,?)', (
            table, key, cat, missing_key(table, row), encoded))
        count = len(payload) if table == 'replicates' else 1
        self.expected[cat] += count
        self.population(table, row, 'expected', count)

    def flush(self):
        if self.pending:
            self.put('replicates', self.rep_key, self.pending)
            self.pending = []
            self.rep_key = None

    def add(self, table, row):
        if table == 'profile_census':
            # Empty expected payload validates just membership, count and coverage outside
            # the prescribed numerical sample. Counts here describe a supported statistic.
            n = row['n_unweighted']
            for c in [*self.components, 'pool']:
                r = dict(row, record_kind='pool' if c == 'pool' else 'component', component=c)
                self.put('support', r, {'n_unweighted': n} if c == 'pool' else {})
            if not row['defined']:
                return
            self.put('targets', row, {'n_unweighted': n})
            self.put('replicates', row, [{'replicate': i} for i in range(
                1, 81 if row['source'] == 'acs' else 201)])
            return
        payload = {k: v for k, v in row.items() if k not in KEY[table]}
        if table == 'replicates':
            if self.rep_key is None:
                self.rep_key = row
            if row['replicate'] == 1 and self.pending:
                self.flush()
                self.rep_key = row
            require(len(self.pending) < 200, 'replicate_vector')
            self.pending.append(payload)
        else:
            self.flush()
            self.put(table, row, payload)

    def record_missing(self, identity, n):
        self.db.execute('INSERT OR IGNORE INTO missing VALUES (?)', (identity,))
        self.missing_rows += n

    def fields_equal(self, expected, actual, measure):
        for field, value in expected.items():
            found = actual[field]
            if value is None or found is None:
                equal = value is found
            elif field.endswith('_exact'):
                left, right = Decimal(value), Decimal(found)
                equal = left == right and isinstance(found, str)
                if left.is_finite() and right.is_finite():
                    discrepancy = abs(left - right)
                    self.maxima[field] = str(max(Decimal(self.maxima.get(field, 0)), discrepancy))
            elif isinstance(value, float):
                quantile = measure.startswith('quantile') and field in ('value', 'estimate')
                approximate = (field in ('se', 'delta_pp') or field.endswith(('_se', '_share'))
                               or (measure in ('forward_share', 'share') and
                                   field in ('value', 'estimate')))
                diff = abs(found - value)
                finite = math.isfinite(diff)
                self.maxima[field] = max(self.maxima.get(field, 0), diff if finite else 0)
                equal = finite and (diff <= 1e-8 + 1e-12 * abs(value) if approximate
                                    and not quantile else found == value)
            else:
                equal = type(value) is type(found) and value == found
                if type(value) is int and type(found) is int:
                    self.maxima[field] = max(self.maxima.get(field, 0), abs(found - value))
            if not equal:
                self.fields[field] += 1
                self.reasons['field_mismatch'] += 1

    def compare_group(self, table, key, group):
        row = self.db.execute('SELECT category,identity,payload FROM expected WHERE tab=? AND k=?',
                              (table, key)).fetchone()
        if row is None:
            for _ in group:
                self.extra += 1
            return
        cat, identity, payload = row
        self.db.execute('DELETE FROM expected WHERE tab=? AND k=?', (table, key))
        expected = json.loads(zlib.decompress(payload) if table == 'replicates' else payload)
        if table == 'replicates':
            actual_count = 0
            seen = set()
            for actual in group:
                i = actual['replicate']
                if i < 1 or i > len(expected) or i in seen:
                    self.extra += 1
                    continue
                seen.add(i)
                self.fields_equal(expected[i - 1], actual, actual['measure'])
                actual_count += 1
            if len(seen) != len(expected):
                self.record_missing(identity, len(expected) - len(seen))
            self.compared[cat] += actual_count
            self.population(table, actual, 'compared', actual_count)
        else:
            first = next(group)
            self.fields_equal(expected, first, first.get('measure', ''))
            self.compared[cat] += 1
            self.population(table, first, 'compared', 1)
            for _ in group:
                self.extra += 1

    def compare(self, directory, table, *, bounded_acs=False, allow_legacy=False):
        file = directory / (table + '.parquet')
        previous = None
        proof = {}
        if table == 'replicates' and bounded_acs:
            groups = replica_io.windows(file, proof, strict=not allow_legacy)
            frames = (part for group in groups for part in group.iter_slices(BATCH))
        else:
            frames = batches(pl.scan_parquet(file))

        def actual():
            nonlocal previous
            for batch in frames:
                keys = batch.select(ORDER[table])
                if (not keys.equals(keys.sort(ORDER[table])) or keys.n_unique() != keys.height
                        or (previous is not None and keys.row(0) <= previous)):
                    self.reasons['table_order'] += 1
                previous = keys.row(-1)
                if table not in ('units', 'features'):
                    for r in batch.iter_rows(named=True):
                        if relevant(table, r):
                            yield r
        for key, group in groupby(actual(), lambda r: public_key(table, r)):
            self.compare_group(table, key, group)
        return proof

    def result(self):
        remaining = self.db.execute('SELECT tab,identity,payload FROM expected')
        for table, identity, payload in remaining:
            self.record_missing(identity, len(json.loads(zlib.decompress(payload)))
                                if table == 'replicates' else 1)
        missing = self.db.execute('SELECT COUNT(*) FROM missing').fetchone()[0]
        if missing:
            self.reasons['missing_key'] = missing
        if self.extra:
            self.reasons['extra_key'] = self.extra
        return dict(status='unequal' if self.reasons else 'equal', compared=dict(self.compared),
                    expected=dict(self.expected), missing_keys=missing,
                    missing_rows=self.missing_rows,
                    extra_rows=self.extra, reasons=dict(self.reasons),
                    field_mismatches=self.fields,
                    maximum_absolute_discrepancies=self.maxima,
                    population_coverage=[self.populations[k] for k in sorted(self.populations)])


def audit_outputs(directory, survey, expected):
    file = path(directory, 'outputs.json')
    pin(file, expected, 'output_pin')
    tables = [*OUTPUTS, *(['staffing_comparison'] if survey == 'cps' else [])]
    names = {'inputs.json', 'report.json', *(n + '.parquet' for n in tables)}
    inventory = read(file)
    require(set(inventory) == names and {p.name for p in directory.iterdir()} == names |
            {'outputs.json'}, 'member_set')
    for name in names:
        member(directory, name, inventory[name],
               acs_replicates=survey == 'acs' and name == 'replicates.parquet')
    return tables


def acs_pilot_estimates(data_dir, selection, scratch, *, positions=None, wage_groups=None,
                        prepared=None):
    '''Yield independent public-shaped statistic rows for one prescribed ACS pilot domain.

    Positions are zero-based across the original core CSV. A wage group is
    (base_universe, axis, policy, typed_unit_id). The caller owns scratch.
    '''
    require((positions is None) != (wage_groups is None), 'pilot_scope')
    root = Path(data_dir)
    files, deliveries = read_inputs(root, 'acs', selection)
    with TemporaryDirectory(dir=scratch) as temp, localcontext() as ctx:
        ctx.prec = 100
        work = Path(temp)
        d = deliveries['acs/core']
        source, ddi = prepare(root, 'acs/core', d, files, work)
        if prepared is not None:
            prepared(work / d['delivery_id'])
        if positions is not None:
            size = d['parquet_record']['rows']
            require(all(type(i) is int and 0 <= i < size for i in positions),
                    'pilot_scope')
            source = source.filter(pl.col('position').is_in(list(positions)))
        frame, meta = science.design('acs', files, source, ddi, d['samples'], work)
        yield from science.profiles(frame, meta, work, [], all_units=True, wage_groups=wage_groups)


def reconcile(survey, run, root, selection, expected, work):
    directory = path(root, ROOTS[survey] + '/' + identifier(run))
    # Authenticate the detached identity before consulting any member. In particular, fix
    # the source-derived profile sample before reading any published statistic or support.
    pin(path(directory, 'outputs.json'), expected, 'output_pin')
    files, deliveries = read_inputs(root, survey, selection)
    profile = 'acs/core' if survey == 'acs' else 'cps/monthly'
    delivery = deliveries[profile]
    source, ddi = prepare(root, profile, delivery, files, work)
    frame, meta = science.design(survey, files, source, ddi, delivery['samples'], work)
    coverage, one_sided = [], []
    with closing(sqlite3.connect(work / 'expected.sqlite')) as db, localcontext() as ctx:
        ctx.prec = 100
        book = Book(db, meta['components'])
        if survey == 'cps':
            for year in (2025, 2026):
                for base in ('interstate_movers', 'job_related_interstate_movers'):
                    for policy in POLICIES:
                        for table in ('targets', 'support', 'replicates'):
                            book.population(table, dict(source='cps', family='migration_flow',
                                sample_set=f'asec-{year}', universe=base + ':' + policy),
                                'expected', 0)
        for entry in science.profiles(frame, meta, work, coverage):
            book.add(*entry)
        if survey == 'cps':
            for entry in science.staffing(frame, meta, files, work, one_sided):
                book.add(*entry)
            asec, domains = prepare(root, 'cps/asec', deliveries['cps/asec'], files, work)
            for entry in science.migration(asec, domains, files, work):
                book.add(*entry)
        book.flush()
        tables = audit_outputs(directory, survey, expected)
        child = read(directory / 'inputs.json')
        require(child['selection'] == selection and child['run_id'] == run and
                child['bundle'] == survey and child['contract'] == 'worker-profiles-v1'
                and child['receipts'] == files['receipts']
                and child['mapping_parent'] == files['mapping_parent']
                and set(child['deliveries']) == set(deliveries),
                'output_inputs')
        for profile, d in deliveries.items():
            actual = child['deliveries'][profile]
            require(all(actual[k] == d[k] for k in ('delivery_id', 'parquet', 'parquet_record',
                    'samples')) and sorted(actual['raw_citations'], key=lambda r: r['path']) ==
                    sorted(d['raw_citations'], key=lambda r: r['path']), 'output_inputs')
        for name in tables:
            book.compare(directory, name, bounded_acs=survey == 'acs', allow_legacy=True)
        if survey == 'cps':
            report = read(directory / 'report.json')
            design = dict(caps_cents=[meta['caps'][c] for c in meta['components']],
                          ceiling_cents=meta['ceiling'], periods=meta['components'],
                          replicates=200, households=meta['households'], seed=science.SEED,
                          pool_divisor=20)
            book.fields_equal(design, report['monthly_design'], '')
            actual = report['staffing_design']['one_sided']
            expected_sides = {(r['source'], r['policy']): r for r in one_sided}
            if len(actual) != len(expected_sides):
                book.reasons['one_sided_coverage'] += 1
            for a in actual:
                key = (a['source'], a['policy'])
                if key not in expected_sides:
                    book.reasons['one_sided_coverage'] += 1
                else:
                    book.fields_equal(expected_sides.pop(key), a, '')
            if expected_sides:
                book.reasons['one_sided_coverage'] += 1
        result = book.result()
    # The audit can run for hours. Re-open the original pins and every member used in
    # the calculation before publishing a result about these bytes.
    read_inputs(root, survey, selection)
    audit_outputs(directory, survey, expected)
    return dict(**result, bundle=survey, run_id=run, outputs_sha256=expected,
                profile_strata=coverage,
                uncovered_strata=[r['stratum'] for r in coverage if not r['eligible_units']],
                selection_rule='O31-profile-v1: fewest and most positions, typed ties ascending, '
                               'then least compact UTF-8 JSON SHA-256 among remaining units',
                seed=20261123 if survey == 'cps' else None, one_sided=one_sided)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('survey', choices=['acs', 'cps'])
    parser.add_argument('run')
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--outputs-sha256', required=True)
    parser.add_argument('--control-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        control = args.control_dir.absolute()
        root = args.data_dir.absolute()
        protected = [root.resolve() / 'raw', *(root.resolve() / r for r in ROOTS.values())]
        require('..' not in control.parts and not any(p.is_symlink() for p in
                [control, *control.parents]) and not any(control.is_relative_to(p) or
                p.is_relative_to(control) for p in protected), 'unsafe_control')
        control.mkdir(mode=0o700, exist_ok=False)
    except (Invalid, OSError):
        return 1
    try:
        with TemporaryDirectory(dir=control) as work:
            result = reconcile(args.survey, args.run, root, read(args.selection),
                               args.outputs_sha256,
                               Path(work))
    except Invalid as exc:
        result = dict(status='invalid', reasons={str(exc): 1})
    except (KeyError, ValueError, TypeError, ArithmeticError, OSError, RuntimeError, StopIteration,
            sqlite3.Error, ElementTree.ParseError, pl.exceptions.PolarsError):
        result = dict(status='invalid', reasons={'input_or_output_evidence': 1})
    (control / 'result.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    return 0 if result['status'] == 'equal' else 1


if __name__ == '__main__':
    raise SystemExit(main())
