'''Small Stage 12 inputs in the on-disk formats of the five upstream runs.'''

import csv
import gzip
import hashlib
import io
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree as ET

import httpx
import polars as pl
from cps_flow_fixtures import tree_frames

from embedding_data import (
    acs_mapping_contract,
    acs_target_contract,
    cps_flow_units,
    ipums_acceptance,
    ipums_conversion,
    ipums_ddi,
    ipums_verification_run,
    manifest,
    target_contract,
    target_io,
)
from embedding_data.acs_wage_inputs import read_json

# Short passages recorded from each IPUMS page, wrapped in synthetic HTML for a fake transport.
# The live source snapshot is acquired separately with the owner's authorization.
BASE = 'https://cps.ipums.org/'
PAGES = {
    BASE + 'cps/outgoing_rotation_notes.shtml': (
        b'<p>month-in-sample 4 or 8</p><p>Researchers should use the earnings weight EARNWT</p>'
        b'<p>employed persons in outgoing rotation groups age 16 and older</p>'),
    BASE + 'cps/hourly_earnings_topcodes.shtml': (
        b'<p>IPUMS recommends using the lowest topcode value from HOURWAGE2 '
        b'across all months being analyzed</p>'
        b'<p>identified by taking the maximum of HOURWAGE2 values, excluding NIU records</p>'),
    BASE + 'cps-action/variables/hourwage2': (
        b'<h1>HOURWAGE2</h1><p>Hourly wage (rounded)</p><p>999.99 = N.I.U.</p>'
        b'<p>for those workers paid an hourly wage (and coded as "2" in <a>PAIDHOUR</a>)</p>'),
    BASE + 'cps-action/variables/EARNWEEK2': (
        b'<h1>EARNWEEK2</h1><p>Weekly earnings (rounded)</p><p>999999.99 = N.I.U.</p>'
        b'<p>usually earned per week at their current job, before deductions</p>'),
    BASE + 'cps-action/variables/UHRSWORK1': (
        b'<h1>UHRSWORK1</h1><p>Hours usually worked per week at main job</p>'
        b'<p>99 = 99 hours per week or more</p>'
        b'<p>1994-onward basic monthly and ASEC: 999 = NIU '
        b'(Not in universe), 997 = Hours vary</p>'),
}
SAMPLES = {
    'acs/core': ['us2024a', 'us2023a'],
    'cps/monthly': [f'cps2025_{month:02d}{kind}' for month, kind in zip(
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12], 'bsbbssbssss', strict=True)] + [
        f'cps2026_{month:02d}{kind}' for month, kind in enumerate('sbbssssss', start=1)],
    'cps/asec': ['cps2025_03s', 'cps2026_03s'],
}
ROOTS = {'codes': 'codes', 'ipums': 'ipums/verification', 'mapping': 'acs/mapping',
         'geography': 'geography', 'acs_staffing': 'acs/targets', 'cps_units': 'cps/job-flows'}


def acquire_fixture(root, reference_id, overrides=None):
    from embedding_data import worker_profile_references

    requests = []
    pages = {**PAGES, **(overrides or {})}

    def serve(request):
        url = str(request.url)
        requests.append(url)
        return httpx.Response(200, content=pages[url])

    transport = httpx.MockTransport(serve)
    pin = worker_profile_references.acquire(root, reference_id, transport=transport)
    return pin, requests


@dataclass
class ProfileFixture:
    root: Path
    dirs: dict
    acs: dict
    cps: dict

    def repin(self, key, filename):
        directory = self.dirs[key]
        file = directory / 'outputs.json'
        inventory = read_json(file)
        inventory[filename] = target_io.file_record(directory / filename)
        target_io.write_json(file, inventory)
        for selection in (self.acs, self.cps):
            if key in selection:
                selection[key]['sha256'] = manifest.sha256_file(file)


def _delivery(root, profile, delivery_id, cases=None):
    directory = root / 'raw' / profile / delivery_id
    directory.mkdir(parents=True)
    samples = SAMPLES[profile]
    collection, number = delivery_id.split('_')
    definition = directory / 'extract.json'
    xml = directory / f'{delivery_id}.xml'
    csv_gz = directory / f'{delivery_id}.csv.gz'
    parquet = root / 'derived' / profile / f'{delivery_id}.parquet'
    parquet.parent.mkdir(parents=True)
    if cases is None:
        years = [int(sample[2:6] if collection == 'usa' else sample[3:7]) for sample in samples]
        columns = {'YEAR': years}
        if collection == 'usa':
            columns['SAMPLE'] = [year * 100 + 1 for year in years]
        else:
            columns['MONTH'] = [int(sample[8:10]) for sample in samples]
        fields = list(columns)
        xml.write_text('<codeBook><dataDscr>' + ''.join(f'<var name="{name}"/>' for name in fields)
                       + '</dataDscr></codeBook>')
        frame = pl.DataFrame(columns)
        csv_gz.write_bytes(gzip.compress(frame.write_csv().encode()))
        frame.write_parquet(parquet)
    else:
        fields = _aligned_delivery(profile, cases, xml, csv_gz, parquet)
    # Keep original insertion order, as in the submitted definition.
    definition.write_text(json.dumps({'collection': collection, 'dataFormat': 'csv',
                                      'samples': dict.fromkeys(samples, {}),
                                      'variables': dict.fromkeys(fields, {})}))
    entries = [manifest.describe_file(file, root / 'raw', retrieved_at=datetime.now(UTC),
               client='fixture', client_version='fixture', collection=collection,
               extract_number=int(number), samples=samples) for file in (definition, xml, csv_gz)]
    manifest.append_entries(root / 'raw/manifest.jsonl', entries)
    return {'delivery_id': delivery_id, 'parquet': parquet.relative_to(root).as_posix(),
            'parquet_record': target_io.file_record(parquet),
            'raw_citations': json.loads(json.dumps([asdict(entry) for entry in entries])),
            'definition': ipums_ddi.read_definition(definition), 'ddi': ipums_ddi.read_ddi(xml)}


def _run(directory, inputs, tables, *, report=None, short_records=False):
    directory.mkdir(parents=True)
    target_io.write_json(directory / 'inputs.json', {'run_id': directory.name, **inputs})
    for name, frame in tables.items():
        frame.write_parquet(directory / (name + '.parquet'))
    if report is not None:
        target_io.write_json(directory / 'report.json', report)
    records = target_io.inventory(directory, [file.name for file in directory.iterdir()])
    if short_records:
        records = {name: {k: record[k] for k in ('size', 'sha256')}
                   for name, record in records.items()}
    target_io.write_json(directory / 'outputs.json', records)
    return {'id': directory.name, 'sha256': manifest.sha256_file(directory / 'outputs.json')}


def _graph_run(directory, version, frames):
    report = {'schema_version': version, 'tables': {name + '.parquet': {
        'rows': len(frame), 'schema': {k: str(v) for k, v in frame.schema.items()}}
        for name, frame in frames.items()}}
    return _run(directory, {'schema_version': version}, frames, report=report, short_records=True)


def _receipt_identity(raw_root, registry, name):
    path = raw_root / 'references' / registry / name / 'receipt.json'
    path.parent.mkdir(parents=True)
    target_io.write_json(path, {'reference_id': name})
    entry = manifest.describe_file(path, raw_root, retrieved_at=datetime.now(UTC),
                                   client='embedding-data', client_version='fixture')
    manifest.append_entries(raw_root / 'manifest.jsonl', [entry])
    return {'reference_id': name, 'receipt_sha256': entry.sha256,
            'receipt': json.loads(json.dumps(asdict(entry)))}


def _stage7_sample_counts(root, profile, delivery, cases):
    source, product = profile.split('/')
    keys = {'extract_key': profile, 'source': source, 'set_name': product}
    samples = SAMPLES[profile]
    if source == 'acs':
        mapping = {s[2:6] + '01': s for s in samples}
        catalog = {s: s[2:6] + ' ACS' for s in samples}
    else:
        mapping = {s[3:7] + '-' + s[8:10]: s for s in samples}
        catalog = {}
    frame = pl.scan_parquet(root / delivery['parquet'])
    dimensions = ipums_acceptance._dimensions(frame, frame.collect_schema())
    counts = ipums_acceptance._sample_counts(dimensions, keys, source, mapping, catalog)
    table = counts.with_columns(delivery_id=pl.lit(delivery['delivery_id']))
    return cases['sample_counts'](table) if 'sample_counts' in cases else table


def seed_profiles(tmp_path, *, source_cases=None, sample_count_table=None):
    root = tmp_path / 'data'
    dirs = {k: root / 'derived' / sub / (k + '_fixture') for k, sub in ROOTS.items()}
    naics, soc, paths = tree_frames()
    pins = {'codes': _graph_run(dirs['codes'], 'codes-ita-v1', {
        'naics_nodes': naics, 'soc_nodes': soc, 'code_paths': paths}),
        'geography': _graph_run(dirs['geography'], 'geography-v1', {
            'geography_nodes': pl.DataFrame(schema=naics.schema)})}
    deliveries = {}
    for profile, delivery_id in [('acs/core', 'usa_1'), ('cps/monthly', 'cps_4'),
                                 ('cps/asec', 'cps_5')]:
        cases = None if source_cases is None else source_cases.get(profile, {})
        deliveries[profile] = _delivery(root, profile, delivery_id, cases)
    receipts = {k: _receipt_identity(root / 'raw', registry, k) for k, registry in [
        ('stage7_receipt', 'ipums-verification'), ('stage8_receipt', 'acs-mapping'),
        ('cps_receipt', 'cps-job-flows')]}
    r7 = receipts['stage7_receipt']
    parity = pl.DataFrame([(p, d['delivery_id'], True, True, d['parquet_record']['rows'],
                            d['parquet_record']['rows'])
                           for p, d in deliveries.items()],
                          schema=ipums_verification_run.PARITY_SCHEMA, orient='row')
    selection_text = json.dumps({p: {'delivery': d['delivery_id'], 'parquet': d['parquet']}
                                 for p, d in deliveries.items()})
    selection = {'text': selection_text,
                 'sha256': hashlib.sha256(selection_text.encode()).hexdigest()}
    ipums = {'selection': selection, 'format_version': 'ipums-verification-v1',
             'deliveries': deliveries,
             'references': {'reference_id': r7['reference_id'], 'receipt_citation': r7['receipt'],
                            'receipt': {'reference_id': r7['reference_id']}}}
    counts = pl.concat([_stage7_sample_counts(root, p, d, (source_cases or {}).get(p, {}))
                        for p, d in deliveries.items()])
    if sample_count_table is not None:
        counts = sample_count_table(counts)
    pins['ipums'] = _run(dirs['ipums'], ipums, {'conversion_parity': parity,
                                               'sample_counts': counts})
    request = {'ipums_references_receipt_sha256': r7['receipt_sha256']}
    provenance = {}
    for k in ('codes', 'geography', 'ipums'):
        request[k + '_run'] = pins[k]['id']
        request[k + '_outputs_sha256'] = pins[k]['sha256']
        provenance[k] = {'run_id': pins[k]['id'], 'outputs_sha256': pins[k]['sha256']}
    provenance['ipums'].update(inputs=ipums, references_receipt_sha256=r7['receipt_sha256'])
    upstreams = {'request': request, 'provenance': provenance}
    r8 = receipts['stage8_receipt']
    references = {'reference_id': r8['reference_id'], 'receipt_sha256': r8['receipt_sha256'],
                  'receipt': {'reference_id': r8['reference_id']}}
    source = {'acs/core': {'profile': 'acs/core', **deliveries['acs/core']}}
    pins['mapping'] = _run(dirs['mapping'], {
        'schema_version': 'acs-mapping-v1', 'selected_upstreams': upstreams, 'sources': source,
        'references': references}, {
        'acs_core_canonical': _companion(root, source['acs/core'], source_cases),
        'acs_code_lookup': pl.DataFrame(schema=acs_mapping_contract.CODE_SCHEMA)})
    parent = {'run_id': pins['mapping']['id'], 'outputs_sha256': pins['mapping']['sha256']}
    tables = {key: pl.DataFrame(schema=schema) for key, schema in {
        'targets_observed': target_contract.TARGET_SCHEMA, **acs_target_contract.AUXILIARY_SCHEMAS
    }.items()}
    pins['acs_staffing'] = _run(dirs['acs_staffing'], {
        'schema_version': 'acs-targets-v1', 'mapping': parent,
        'mapping_provenance': {**parent, 'references': references},
        'selected_upstreams': upstreams}, tables,
        report={'schema_version': 'acs-targets-v1', 'run_id': dirs['acs_staffing'].name})
    units_upstream = {'codes_run': provenance['codes'], 'stage7_run': provenance['ipums'],
                      'stage8_mapping_run': parent, **receipts}
    cps_deliveries = {}
    for profile in ('cps/asec', 'cps/monthly'):
        d = deliveries[profile]
        cps_deliveries[profile.split('/')[1]] = {k: d[k] for k in [
            'delivery_id', 'parquet', 'parquet_record', 'raw_citations']}
        cps_deliveries[profile.split('/')[1]]['samples'] = SAMPLES[profile]
    pins['cps_units'] = _run(dirs['cps_units'], {
        'contracts': {'bundle': 'cps-job-flows-v1'}, 'deliveries': cps_deliveries,
        'upstream': units_upstream, 'rules': {}}, {
        'cps_category_units': pl.DataFrame(schema=cps_flow_units.UNIT_SCHEMA)})
    pin, _ = acquire_fixture(root, 'earnings_fixture')
    pins['earnings'] = {'id': 'earnings_fixture', 'sha256': pin}
    return ProfileFixture(root, dirs, {k: pins[k] for k in ['codes', 'ipums', 'mapping']},
                          {k: pins[k] for k in ['codes', 'ipums', 'geography', 'acs_staffing',
                                                'cps_units', 'earnings']})


# Released DDI code/label examples. These fixtures contain no source records.
def source_metadata(profile):
    domains = {}
    domains['acs_SEX'] = {
        '1': 'Male', '2': 'Female', '9': 'Missing/blank',
    }
    domains['acs_AGE'] = (
        {f'{n:03d}': str(n) for n in range(1, 90)}
        | {f'{n:03d}': str(n) for n in range(91, 100)}
        | {f'{n:03d}': str(n) for n in range(101, 112)}
        | {f'{n:03d}': str(n) for n in range(113, 115)}
        | {f'{n:03d}': str(n) for n in range(116, 136)}
        | {f'{n:03d}': str(n) for n in range(140, 141)}
        | {
        '000': 'Less than 1 year old', '090': '90 (90+ in 1980 and 1990)',
        '100': '100 (100+ in 1960-1970)', '112': '112 (112+ in the 1980 internal data)',
        '115': '115 (115+ in the 1990 internal data)', '999': 'Missing',
    })
    domains['acs_EDUCD'] = {
        '000': 'N/A or no schooling', '001': 'N/A', '002': 'No schooling completed',
        '010': 'Nursery school to grade 4', '011': 'Nursery school, preschool',
        '012': 'Kindergarten', '013': 'Grade 1, 2, 3, or 4', '014': 'Grade 1', '015': 'Grade 2',
        '016': 'Grade 3', '017': 'Grade 4', '020': 'Grade 5, 6, 7, or 8', '021': 'Grade 5 or 6',
        '022': 'Grade 5', '023': 'Grade 6', '024': 'Grade 7 or 8', '025': 'Grade 7',
        '026': 'Grade 8', '030': 'Grade 9', '040': 'Grade 10', '050': 'Grade 11',
        '060': 'Grade 12', '061': '12th grade, no diploma',
        '062': 'High school graduate or GED', '063': 'Regular high school diploma',
        '064': 'GED or alternative credential', '065': 'Some college, but less than 1 year',
        '070': '1 year of college', '071': '1 or more years of college credit, no degree',
        '080': '2 years of college', '081': "Associate's degree, type not specified",
        '082': "Associate's degree, occupational program",
        '083': "Associate's degree, academic program", '090': '3 years of college',
        '100': '4 years of college', '101': "Bachelor's degree", '110': '5+ years of college',
        '111': '6 years of college (6+ in 1960-1970)', '112': '7 years of college',
        '113': '8+ years of college', '114': "Master's degree",
        '115': "Professional degree beyond a bachelor's degree", '116': 'Doctoral degree',
        '999': 'Missing',
    }
    domains['acs_DEGFIELD'] = {
        '00': 'N/A', '11': 'Agriculture', '13': 'Environment and Natural Resources',
        '14': 'Architecture', '15': 'Area, Ethnic, and Civilization Studies',
        '19': 'Communications', '20': 'Communication Technologies',
        '21': 'Computer and Information Sciences',
        '22': 'Cosmetology Services and Culinary Arts',
        '23': 'Education Administration and Teaching', '24': 'Engineering',
        '25': 'Engineering Technologies', '26': 'Linguistics and Foreign Languages',
        '29': 'Family and Consumer Sciences', '32': 'Law',
        '33': 'English Language, Literature, and Composition',
        '34': 'Liberal Arts and Humanities', '35': 'Library Science',
        '36': 'Biology and Life Sciences', '37': 'Mathematics and Statistics',
        '38': 'Military Technologies',
        '40': 'Interdisciplinary and Multi-Disciplinary Studies (General)',
        '41': 'Physical Fitness, Parks, Recreation, and Leisure',
        '48': 'Philosophy and Religious Studies', '49': 'Theology and Religious Vocations',
        '50': 'Physical Sciences',
        '51': 'Nuclear, Industrial Radiology, and Biological Technologies', '52': 'Psychology',
        '53': 'Criminal Justice and Fire Protection',
        '54': 'Public Affairs, Policy, and Social Work', '55': 'Social Sciences',
        '56': 'Construction Services', '57': 'Electrical and Mechanic Repairs and Technologies',
        '58': 'Precision Production and Industrial Arts',
        '59': 'Transportation Sciences and Technologies', '60': 'Fine Arts',
        '61': 'Medical and Health Sciences and Services', '62': 'Business', '64': 'History',
    }
    domains['acs_EMPSTATD'] = {
        '00': 'N/A', '10': 'At work', '11': 'At work, public emerg',
        '12': 'Has job, not working', '13': 'Armed forces', '14': 'Armed forces--at work',
        '15': 'Armed forces--not at work but with job', '20': 'Unemployed',
        '21': 'Unemp, exper worker', '22': 'Unemp, new worker', '30': 'Not in Labor Force',
        '31': 'NILF, housework', '32': 'NILF, unable to work', '33': 'NILF, school',
        '34': 'NILF, other', '99': 'Unknown/Illegible',
    }
    domains['acs_CLASSWKRD'] = {
        '00': 'N/A', '10': 'Self-employed', '11': 'Employer', '12': 'Working on own account',
        '13': 'Self-employed, not incorporated', '14': 'Self-employed, incorporated',
        '20': 'Works for wages', '21': 'Works on salary (1920)', '22': 'Wage/salary, private',
        '23': 'Wage/salary at non-profit', '24': 'Wage/salary, government',
        '25': 'Federal govt employee', '26': 'Armed forces', '27': 'State govt employee',
        '28': 'Local govt employee', '29': 'Unpaid family worker', '98': 'Illegible',
        '99': 'Unknown',
    }
    domains['acs_WKSWORK2'] = {
        '0': 'N/A', '1': '1-13 weeks', '2': '14-26 weeks', '3': '27-39 weeks',
        '4': '40-47 weeks', '5': '48-49 weeks', '6': '50-52 weeks',
    }
    domains['acs_UHRSWORK'] = (
        {f'{n:02d}': str(n) for n in range(1, 99)}
        | {
        '00': 'N/A', '99': '99 (Topcode)',
    })
    domains['acs_QAGE'] = {
        '0': 'Entered as written', '1': 'Failed edit', '2': 'Illegible', '3': 'Missing',
        '4': 'Allocated', '5': 'Illegible', '6': 'Missing', '7': 'Original entry illegible',
        '8': 'Original entry missing or failed edit',
    }
    domains['acs_QEDUC'] = {
        '0': 'Original entry or Inapplicable (not in universe)', '1': 'Failed edit',
        '2': 'Failed edit/illegible', '3': 'Failed edit/missing', '4': 'Consistency edit',
        '5': 'Consistency edit/allocated, hot deck', '6': 'Failed edit/missing',
        '7': 'Illegible', '8': 'Illegible/missing or failed edit',
    }
    domains['acs_QDEGFIELD'] = {
        '0': 'Not allocated', '4': 'Allocated',
    }
    domains['acs_QCLASSWK'] = {
        '0': 'Original entry or Inapplicable (not in universe)', '1': 'Failed edit',
        '2': 'Illegible', '3': 'Missing', '4': 'Allocated', '5': 'Illegible', '6': 'Missing',
        '7': 'Original entry illegible', '8': 'Original entry missing or failed edit',
    }
    domains['acs_QUHRSWOR'] = {
        '0': 'Not allocated', '3': 'Allocated, direct', '4': 'Allocated',
        '5': 'Allocated, indirect', '9': 'Allocated, direct/indirect',
    }
    domains['acs_QWKSWORK2'] = {
        '0': 'Original entry or Inapplicable (not in universe)', '1': 'Failed edit',
        '2': 'Illegible', '3': 'Missing', '4': 'Allocated, pre-edit',
        '5': 'Allocated, hot deck', '6': 'Missing', '7': 'Original entry illegible',
        '8': 'Original entry missing or failed edit',
    }
    domains['cps_MISH'] = {
        '1': 'One', '2': 'Two', '3': 'Three', '4': 'Four', '5': 'Five', '6': 'Six',
        '7': 'Seven', '8': 'Eight',
    }
    domains['cps_AGE'] = (
        {f'{n:02d}': str(n) for n in range(1, 90)}
        | {f'{n:02d}': str(n) for n in range(91, 99)}
        | {
        '00': 'Under 1 year', '90': '90 (90+, 1988-2002)', '99': '99+',
    })
    domains['cps_SEX'] = {
        '1': 'Male', '2': 'Female', '9': 'NIU',
    }
    domains['cps_QAGE'] = {
        '00': 'No change', '01': 'Blank to value', '02': 'Value to value', '03': 'Allocated',
        '04': 'Value to allocated value', '05': 'Blank to allocated value',
        '06': "Don't know to allocated value", '07': 'Refused to allocated value',
        '08': 'Blank to longitudinal value', '09': "Don't know to longitudinal value",
        '10': 'Refused to longitudinal value',
    }
    domains['cps_QSEX'] = {
        '00': 'No change', '01': 'Blank to value', '02': 'Value to value', '03': 'Allocated',
        '04': "Don't know to value", '05': 'Refused to value', '06': 'Blank to allocated value',
        '07': "Don't know to allocated value", '08': 'Refused to allocated value',
        '09': 'Blank to longitudinal value', '10': "Don't know to longitudinal value",
        '11': 'Refused to longitudinal value', '12': 'Allocated by IPUMS',
    }
    domains['cps_EMPSTAT'] = {
        '00': 'NIU', '01': 'Armed Forces', '10': 'At work',
        '12': 'Has job, not at work last week', '20': 'Unemployed',
        '21': 'Unemployed, experienced worker', '22': 'Unemployed, new worker',
        '30': 'Not in labor force', '31': 'NILF, housework', '32': 'NILF, unable to work',
        '33': 'NILF, school', '34': 'NILF, other', '35': 'NILF, unpaid, lt 15 hours',
        '36': 'NILF, retired',
    }
    domains['cps_UHRSWORK1'] = {
        '000': '0 hours', '997': 'Hours vary', '999': 'NIU/Missing',
    }
    domains['cps_QUHRSWORK1'] = {
        '00': 'Not allocated, NIU, or no change', '04': 'Allocated - no method specified',
        '11': 'Blank to value', '12': "Don't know to value", '13': 'Refused to value',
        '21': 'Blank to longitudinal value', '22': "Don't know to longitudinal value",
        '23': 'Refused to longitudinal value', '41': 'Blank to allocated value',
        '42': "Don't know to allocated value", '43': 'Refused to allocated value',
    }
    domains['cps_QEMPSTAT'] = {
        '0': 'No change or children or armed forces', '1': 'Value to blank',
        '2': 'Blank to value', '3': 'Value to value', '4': 'Allocated',
        '5': 'Blank to allocated value', '6': 'Blank to longitudinal value',
    }
    domains['cps_QIND'] = {
        '0': 'No change or children or armed forces', '1': 'Value to blank',
        '2': 'Blank to value', '3': 'Value to value', '4': 'Allocated',
        '5': 'Value to allocated value', '6': 'Blank to allocated value',
        '7': 'Blank to longitudinal value',
    }
    domains['cps_EDUC'] = {
        '000': 'NIU or no schooling', '001': 'NIU or blank', '002': 'None or preschool',
        '010': 'Grades 1, 2, 3, or 4', '011': 'Grade 1', '012': 'Grade 2', '013': 'Grade 3',
        '014': 'Grade 4', '020': 'Grades 5 or 6', '021': 'Grade 5', '022': 'Grade 6',
        '030': 'Grades 7 or 8', '031': 'Grade 7', '032': 'Grade 8', '040': 'Grade 9',
        '050': 'Grade 10', '060': 'Grade 11', '070': 'Grade 12',
        '071': '12th grade, no diploma', '072': '12th grade, diploma unclear',
        '073': 'High school diploma or equivalent', '080': '1 year of college',
        '081': 'Some college but no degree', '090': '2 years of college',
        '091': "Associate's degree, occupational/vocational program",
        '092': "Associate's degree, academic program", '100': '3 years of college',
        '110': '4 years of college', '111': "Bachelor's degree", '120': '5+ years of college',
        '121': '5 years of college', '122': '6+ years of college', '123': "Master's degree",
        '124': 'Professional school degree', '125': 'Doctorate degree',
        '999': 'Missing/Unknown',
    }
    domains['cps_QEDUC'] = {
        '00': 'No change', '01': 'Allocated', '02': 'Value to blank',
        '03': 'Blank to allocated value', '04': "Don't know to allocated value",
        '05': 'Refused to allocated value', '06': 'Blank to longitudinal value',
        '07': "Don't know to longitudinal value", '08': 'Refused to longitudinal value',
        '09': "Don't know to blank", '10': 'Refused to blank',
    }
    domains['cps_PAIDHOUR'] = {
        '0': 'NIU', '1': 'No', '2': 'Yes', '6': 'Refused', '7': "Don't Know",
    }
    domains['cps_ELIGORG'] = {
        '0': 'Not eligible', '1': 'Eligible',
    }
    domains['cps_QHOURWAG'] = {
        '0': 'No change or children or armed forces', '1': 'Value to blank',
        '2': 'Blank to value', '3': 'Value to value', '4': 'Allocated',
    }
    domains['cps_QPAIDHOU'] = {
        '-1': 'No change / not allocated', '00': 'Value - no change', '01': 'Blank - no change',
        '02': "Don't know - no change", '03': 'Refused - no change',
        '04': 'Allocated - no method specified', '10': 'Value to value', '11': 'Blank to value',
        '12': "Don't know to value", '13': 'Refused to value', '50': 'Value to blank',
        '52': "Don't know to blank", '53': 'Refused to blank',
    }
    domains['cps_STATEFIP'] = {
        '01': 'Alabama', '02': 'Alaska', '04': 'Arizona', '05': 'Arkansas', '06': 'California',
        '08': 'Colorado', '09': 'Connecticut', '10': 'Delaware', '11': 'District of Columbia',
        '12': 'Florida', '13': 'Georgia', '15': 'Hawaii', '16': 'Idaho', '17': 'Illinois',
        '18': 'Indiana', '19': 'Iowa', '20': 'Kansas', '21': 'Kentucky', '22': 'Louisiana',
        '23': 'Maine', '24': 'Maryland', '25': 'Massachusetts', '26': 'Michigan',
        '27': 'Minnesota', '28': 'Mississippi', '29': 'Missouri', '30': 'Montana',
        '31': 'Nebraska', '32': 'Nevada', '33': 'New Hampshire', '34': 'New Jersey',
        '35': 'New Mexico', '36': 'New York', '37': 'North Carolina', '38': 'North Dakota',
        '39': 'Ohio', '40': 'Oklahoma', '41': 'Oregon', '42': 'Pennsylvania',
        '44': 'Rhode Island', '45': 'South Carolina', '46': 'South Dakota', '47': 'Tennessee',
        '48': 'Texas', '49': 'Utah', '50': 'Vermont', '51': 'Virginia', '53': 'Washington',
        '54': 'West Virginia', '55': 'Wisconsin', '56': 'Wyoming',
        '61': 'Maine-New Hampshire-Vermont', '65': 'Montana-Idaho-Wyoming',
        '68': 'Alaska-Hawaii', '69': 'Nebraska-North Dakota-South Dakota',
        '70': 'Maine-Massachusetts-New Hampshire-Rhode Island-Vermont',
        '71': 'Michigan-Wisconsin', '72': 'Minnesota-Iowa',
        '73': 'Nebraska-North Dakota-South Dakota-Kansas', '74': 'Delaware-Virginia',
        '75': 'North Carolina-South Carolina', '76': 'Alabama-Mississippi',
        '77': 'Arkansas-Oklahoma', '78': 'Arizona-New Mexico-Colorado',
        '79': 'Idaho-Wyoming-Utah-Montana-Nevada', '80': 'Alaska-Washington-Hawaii',
        '81': 'New Hampshire-Maine-Vermont-Rhode Island', '83': 'South Carolina-Georgia',
        '84': 'Kentucky-Tennessee', '85': 'Arkansas-Louisiana-Oklahoma',
        '87': 'Iowa-N Dakota-S Dakota-Nebraska-Kansas-Minnesota-Missouri',
        '88': 'Washington-Oregon-Alaska-Hawaii',
        '89': 'Montana-Wyoming-Colorado-New Mexico-Utah-Nevada-Arizona',
        '90': 'Delaware-Maryland-Virginia-West Virginia', '99': 'State not identified',
    }
    domains['cps_MIGSTA1'] = {
        '00': 'NIU', '01': 'Alabama', '02': 'Alaska', '04': 'Arizona', '05': 'Arkansas',
        '06': 'California', '08': 'Colorado', '09': 'Connecticut', '10': 'Delaware',
        '11': 'District of Columbia', '12': 'Florida', '13': 'Georgia', '15': 'Hawaii',
        '16': 'Idaho', '17': 'Illinois', '18': 'Indiana', '19': 'Iowa', '20': 'Kansas',
        '21': 'Kentucky', '22': 'Louisiana', '23': 'Maine', '24': 'Maryland',
        '25': 'Massachusetts', '26': 'Michigan', '27': 'Minnesota', '28': 'Mississippi',
        '29': 'Missouri', '30': 'Montana', '31': 'Nebraska', '32': 'Nevada',
        '33': 'New Hampshire', '34': 'New Jersey', '35': 'New Mexico', '36': 'New York',
        '37': 'North Carolina', '38': 'North Dakota', '39': 'Ohio', '40': 'Oklahoma',
        '41': 'Oregon', '42': 'Pennsylvania', '44': 'Rhode Island', '45': 'South Carolina',
        '46': 'South Dakota', '47': 'Tennessee', '48': 'Texas', '49': 'Utah', '50': 'Vermont',
        '51': 'Virginia', '53': 'Washington', '54': 'West Virginia', '55': 'Wisconsin',
        '56': 'Wyoming', '91': 'Abroad', '99': 'Same house',
    }
    domains['cps_WHYMOVE'] = {
        '00': 'NIU', '01': 'Change in marital status', '02': 'To establish own household',
        '03': 'Other family reason', '04': 'New job or job transfer',
        '05': 'To look for work or lost job', '06': 'For easier commute', '07': 'Retired',
        '08': 'Other job-related reason', '09': 'Wanted to own home, not rent',
        '10': 'Wanted new or better housing', '11': 'Wanted better neighborhood',
        '12': 'For cheaper housing', '13': 'Other housing reason', '14': 'Attend/leave college',
        '15': 'Change of climate', '16': 'Health reasons', '17': 'Other reasons',
        '18': 'Natural disaster', '19': 'Foreclosure or eviction',
        '20': 'Relationship with unmarried partner',
    }
    domains['cps_MIGRATE1'] = {
        '0': 'NIU', '1': 'Same house', '2': 'Different house, place not reported',
        '3': 'Moved within county', '4': 'Moved within state, different county',
        '5': 'Moved between states', '6': 'Abroad', '9': 'Unknown',
    }
    domains['cps_QMIGRAT1'] = {
        '0': 'NIU, or not changed', '1': 'Migration status assigned from householder',
        '2': 'Migration status assigned from spouse',
        '3': 'Migration status allocated from matrix mob',
        '4': 'Migration status assigned from parents',
    }
    domains['cps_QMIGST1B'] = {
        '0': 'NIU or not changed', '1': 'Assigned from householder',
        '2': 'Assigned from spouse', '3': 'Assigned from parents',
        '4': 'Allocated from matrix MIG1', '5': 'Allocated from matrix MIG2',
        '6': 'Allocated from matrix MIG3', '7': 'Allocated from matrix MIG4',
        '8': 'Allocated from matrix MIG5', '9': 'Allocated from matrix MIG6',
    }
    domains['cps_QWHYMOVE'] = {
        '0': 'No change or NIU', '1': 'Assigned from householder', '2': 'Assigned from spouse',
        '3': 'Assigned from parents',
    }
    domains['cps_QMIGRAT1G'] = {
        '0': 'NIU, or not changed.', '1': 'State and below assigned',
        '2': 'County and below assigned', '3': 'MCD and below assigned',
        '4': 'County in New York City', '5': 'Place only',
    }
    sources = {
        'acs/core': {
            'SEX': ('Sex', 0, domains['acs_SEX']),
            'AGE': ('Age', 0, domains['acs_AGE']),
            'EDUCD': ('Educational attainment [detailed version]', 0, domains['acs_EDUCD']),
            'DEGFIELD': ('Field of degree [general version]', 0, domains['acs_DEGFIELD']),
            'DEGFIELD2': ('Field of degree (2) [general version]', 0, domains['acs_DEGFIELD']),
            'EMPSTATD': ('Employment status [detailed version]', 0, domains['acs_EMPSTATD']),
            'CLASSWKRD': ('Class of worker [detailed version]', 0, domains['acs_CLASSWKRD']),
            'WKSWORK2': ('Weeks worked last year, intervalled', 0, domains['acs_WKSWORK2']),
            'UHRSWORK': ('Usual hours worked per week', 0, domains['acs_UHRSWORK']),
            'INCWAGE': ('Wage and salary income', 0, {}),
            'INCWAGE_CPIU_2010': ('Wage and salary income [standardized using CPIU_2010]', 0, {}),
            'QAGE': ('Flag for Age', 0, domains['acs_QAGE']),
            'QSEX': ('Flag for Sex', 0, domains['acs_QAGE']),
            'QEDUC': ('Flag for Educrec, Higrade, Educ99', 0, domains['acs_QEDUC']),
            'QDEGFIELD': (
                'Data quality flag for DEGFIELD and DEGFIELD2', 0, domains['acs_QDEGFIELD']),
            'QCLASSWK': ('Flag for Classwkr', 0, domains['acs_QCLASSWK']),
            'QEMPSTAT': ('Flag for Empstat, Labforce', 0, domains['acs_QCLASSWK']),
            'QIND': ('Flag for Ind, Ind1950', 0, domains['acs_QCLASSWK']),
            'QOCC': (
                'Flag for Occ, Occ1950, SEI, Occscore, Occsoc, Labforce', 0, domains['acs_QAGE']),
            'QUHRSWOR': ('Flag for Uhrswork', 0, domains['acs_QUHRSWOR']),
            'QWKSWORK2': ('Flag for Wkswork2', 0, domains['acs_QWKSWORK2']),
            'QINCWAGE': ('Flag for Incwage, Inctot, Incearn', 0, domains['acs_QCLASSWK']),
        },
        'cps/monthly': {
            'MISH': ('Month in sample, household level', 0, domains['cps_MISH']),
            'EARNWEEK2': ('Weekly earnings (rounded)', 2, {}),
            'HOURWAGE2': ('Hourly wage (rounded)', 2, {}),
            'AGE': ('Age', 0, domains['cps_AGE']),
            'SEX': ('Sex', 0, domains['cps_SEX']),
            'QAGE': ('Data quality flag for AGE', 0, domains['cps_QAGE']),
            'QSEX': ('Data quality flag for SEX', 0, domains['cps_QSEX']),
            'EMPSTAT': ('Employment status', 0, domains['cps_EMPSTAT']),
            'UHRSWORK1': (
                'Hours usually worked per week at main job', 0, domains['cps_UHRSWORK1']),
            'QUHRSWORK1': (
                'Data quality flag for UHRSWORK1 (hours usually worked per week at main job)',
                0, domains['cps_QUHRSWORK1']),
            'QEMPSTAT': ('Data quality flag for EMPSTAT', 0, domains['cps_QEMPSTAT']),
            'QIND': ('Data quality flag for IND', 0, domains['cps_QIND']),
            'QOCC': ('Data quality flag for OCC', 0, domains['cps_QIND']),
            'EDUC': ('Educational attainment recode', 0, domains['cps_EDUC']),
            'QEDUC': ('Data quality flag for EDUC', 0, domains['cps_QEDUC']),
            'QEARNWEE': ('Data quality flag for EARNWEEK', 0, domains['acs_QDEGFIELD']),
            'PAIDHOUR': ('Paid by the hour', 0, domains['cps_PAIDHOUR']),
            'ELIGORG': ('(Earnings) eligibility flag', 0, domains['cps_ELIGORG']),
            'QHOURWAG': ('Data quality flag for HOURWAGE', 0, domains['cps_QHOURWAG']),
            'QPAIDHOU': ('Data quality flag for PAIDHOUR', 0, domains['cps_QPAIDHOU']),
        },
        'cps/asec': {
            'STATEFIP': ('State (FIPS code)', 0, domains['cps_STATEFIP']),
            'AGE': ('Age', 0, domains['cps_AGE']),
            'MIGSTA1': ('State of residence 1 year ago', 0, domains['cps_MIGSTA1']),
            'WHYMOVE': ('Reason for moving', 0, domains['cps_WHYMOVE']),
            'MIGRATE1': ('Migration status, 1 year', 0, domains['cps_MIGRATE1']),
            'QMIGRAT1': ('Data quality flag for MIGRATE1', 0, domains['cps_QMIGRAT1']),
            'QMIGST1B': ('Data quality flag for MIGSTA1', 0, domains['cps_QMIGST1B']),
            'QWHYMOVE': ('Data quality flag for WHYMOVE', 0, domains['cps_QWHYMOVE']),
            'QMIGRAT1G': ('Geography imputation flag for MIGRAT1', 0, domains['cps_QMIGRAT1G']),
        },
    }
    notes = {
        'QDEGFIELD': [
            'Data quality flag for DEGFIELD and DEGFIELD2.',
        ],
        'INCWAGE': [
            'CodesINCWAGE is a 7-digit numeric code reporting each respondent',
            '999999 = N/A\n999998 = Missing',
            'ACS (2003-onward) top code: 99.5th percentile in state',
        ],
        'HOURWAGE2': [
            'Codes999.99 = N.I.U. (Not in Universe).',
            'the topcode in each month is the maximum value of the variable excluding NIU '
            'records.',
        ],
        'EARNWEEK2': [
            'Codes999999.99 = N.I.U.',
            'before deductions, rounded to preserve privacy.',
            'The maximum value of EARNWEEK2 is calculated each month using the weighted '
            'average of the reported earnings of the top 3% of earners.',
        ],
    }
    return {name: {'label': label, 'implied_decimals': exponent, 'categories': codes,
                   'instructions': notes.get(name, [])}
            for name, (label, exponent, codes) in sources[profile].items()}


def _aligned_delivery(profile, cases, xml, csv_gz, parquet):
    '''Convert fixture rows before injecting independently manifested raw discrepancies.'''
    metadata = source_metadata(profile)
    rows = []
    for index, sample in enumerate(SAMPLES[profile]):
        row = {name: 0 for name in metadata}
        row.update(AGE=35, SEX=2)
        if profile == 'acs/core':
            year = int(sample[2:6])
            row.update(YEAR=year, SAMPLE=year * 100 + 1, EMPSTATD=10, CLASSWKRD=22, EDUCD=101,
                       DEGFIELD=11, DEGFIELD2=0, INCWAGE=55000, INCWAGE_CPIU_2010=48567.25,
                       UHRSWORK=99, WKSWORK2=6, PERWT='0.10', REPWTP=1)
            row.update({f'REPWTP{r}': '-0.25' if r == 1 else '0.10' for r in range(1, 81)})
        else:
            row.update(YEAR=int(sample[3:7]), MONTH=int(sample[8:10]), SERIAL=index + 1)
            if profile == 'cps/monthly':
                row.update(EMPSTAT=10, ELIGORG=1, MISH=4, PAIDHOUR=2, EDUC=111, UHRSWORK1=40,
                           EARNWEEK2='500.05', HOURWAGE2='15.42', EARNWT='0.10', WTFINL='2.51',
                           IND=170, OCC=10, CLASSWKR=22, CPSID=index + 100, PERNUM=1)
            else:
                row.update(MIGRATE1=5, STATEFIP=6, MIGSTA1=23, WHYMOVE=4, ASECWT='0.10',
                           REPWTP=1)
                row.update({f'REPWTP{r}': '-0.25' if r == 1 else '0.10' for r in range(1, 161)})
        rows.append(row)
    # Two identical visible records can have distinct literal weights.
    full = {'acs/core': 'PERWT', 'cps/monthly': 'EARNWT', 'cps/asec': 'ASECWT'}[profile]
    rows.insert(1, {**rows[0], full: '0.20'})
    if modify := cases.get('rows'):
        modify(rows)
    for field in rows[0]:
        metadata.setdefault(field, {'label': field, 'categories': {}, 'instructions': [],
                                    'implied_decimals': 0})
    if profile == 'acs/core':
        metadata['SAMPLE']['categories'] = {'202301': '2023 ACS', '202401': '2024 ACS'}
    if modify := cases.get('metadata'):
        modify(metadata)
    root = ET.Element('codeBook')
    section = ET.SubElement(root, 'dataDscr')
    for name, item in metadata.items():
        var = ET.SubElement(section, 'var', name=name, dcml=str(item['implied_decimals']))
        ET.SubElement(var, 'labl').text = item['label']
        for code, label in item['categories'].items():
            category = ET.SubElement(var, 'catgry')
            ET.SubElement(category, 'catValu').text = code
            ET.SubElement(category, 'labl').text = label
        for instruction in item['instructions']:
            ET.SubElement(var, 'notes').text = instruction
    ET.ElementTree(root).write(xml, encoding='utf-8')

    def write_csv():
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        csv_gz.write_bytes(gzip.compress(text.getvalue().encode()))

    write_csv()
    ipums_conversion.convert(csv_gz, parquet, profile.split('/')[0])
    if modify := cases.get('raw_after_conversion'):
        modify(rows)
        write_csv()
    if modify := cases.get('stored'):
        modify(pl.read_parquet(parquet)).write_parquet(parquet)
    return list(rows[0])


def _companion(root, source, cases):
    frame = pl.read_parquet(root / source['parquet'])
    schema = acs_mapping_contract.companion_schema(frame.schema)
    if cases is None:
        return pl.DataFrame(schema=schema)
    frame = frame.with_columns(pl.lit(None, dtype=dtype).alias(name)
                               for name, dtype in schema.items() if name not in frame)
    frame = frame.with_columns(
        source_row=pl.int_range(pl.len(), dtype=pl.UInt64),
        source_parquet_sha256=pl.lit(source['parquet_record']['sha256']),
        acs_profile=pl.lit('acs/core'), acs_release_year=pl.col('YEAR'),
        acs_component_year=pl.col('YEAR'), acs_sample_id=pl.format('us{}a', 'YEAR'))
    if modify := cases.get('acs/core', {}).get('companion'):
        frame = modify(frame)
    return frame

def _stage12_triple(root, profile, number, definition, ddi, rows):
    from cps_flow_fixtures import _record

    source, subset = profile.split('/')
    collection = 'usa' if source == 'acs' else 'cps'
    name = f'{collection}_{number}'
    directory = root / 'raw' / source / subset / name
    directory.mkdir(parents=True)
    samples = SAMPLES[profile]
    definition['samples'] = dict.fromkeys(samples, {})
    (directory / 'extract.json').write_text(json.dumps(definition))
    xml = ET.Element('codeBook', version='2.5')
    info = ET.SubElement(ET.SubElement(xml, 'stdyDscr'), 'stdyInfo')
    for sample in samples:
        ET.SubElement(info, 'notes').text = f'{sample}: {subset}'
    summary = ET.SubElement(info, 'sumDscr')
    for note in ddi['time_notes']:
        ET.SubElement(summary, 'timePrd', date=note['date']).text = note['text']
    data = ET.SubElement(xml, 'dataDscr')
    metadata = {v['name']: v for v in ddi['variables']}
    stages = source_metadata(profile)
    for field in rows[0]:
        if field in stages:
            item = stages[field]
            labels = item['categories'].items()
        else:
            item = metadata.get(field, {})
            labels = [(c['value'], c['label']) for c in item.get('categories', [])]
        var = ET.SubElement(data, 'var', name=field, dcml=str(item.get('implied_decimals', 0)))
        ET.SubElement(var, 'labl').text = item.get('label', field)
        for code, label in labels:
            cat = ET.SubElement(var, 'catgry')
            ET.SubElement(cat, 'catValu').text = code
            ET.SubElement(cat, 'labl').text = label
        for note in item.get('instructions', []):
            ET.SubElement(var, 'notes').text = note
    ET.ElementTree(xml).write(directory / f'{name}.xml', encoding='utf-8')
    csv_gz = directory / f'{name}.csv.gz'
    with gzip.open(csv_gz, 'wt', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for file in directory.iterdir():
        _record(root, file, client='fixture', client_version='1', collection=collection,
                extract_number=number, samples=samples)
    parquet = root / 'derived' / profile / (name + '.parquet')
    parquet.parent.mkdir(parents=True)
    ipums_conversion.convert(csv_gz, parquet, source)
    return dict(delivery=name, parquet=parquet.relative_to(root).as_posix())


def _core_original(root, geography_ddi):
    from acs_target_fixtures import SUPPORTED_PAIR, prepare_target_delivery
    from test_ipums_acceptance import delivery

    definition, ddi, frame, *_ = delivery('acs', 'core')
    ddi, frame = prepare_target_delivery('core', ddi, frame)
    geo = {'STATEFIP', 'PUMA', 'PWSTATE2', 'PWPUMA00', 'MIGPLAC1', 'MIGPUMA1'}
    ddi['variables'] = [v for v in ddi['variables'] if v['name'] not in geo] + [
        v for v in geography_ddi['variables'] if v['name'] in geo]
    # Four private wage/salary positions. Equal point weights and equal replicate weights
    # except for the first replicate, whose education share differs by a known amount.
    rows = frame.collect().to_dicts()
    for index, row in enumerate(rows):
        row.update({f'REPWTP{i}': '2.00' for i in range(1, 81)})
        row.update({field: 0 for field in source_metadata('acs/core') if field.startswith('Q')})
        row.update(IND=SUPPORTED_PAIR['industry']['IND'], INDNAICS='811192',
                   AGE=35, SEX=2, EDUCD=62 if index < 2 else 101, DEGFIELD=11, DEGFIELD2=0,
                   WKSWORK2=6, UHRSWORK=40, INCWAGE=50000,
                   PUMA=100, STATEFIP=1, PERWT='2.00', REPWTP1='6.00' if index == 0 else '2.00',
                   QDEGFIELD=4, REPWTP2=('5.00', '-1.00', '2.00', '2.00')[index],
                   INCWAGE_CPIU_2010=('40000.25', '50000.25', '60000.25', '60000.25')[index])
    # Weight evidence in Stage 7 checks the original decimal exponents.
    for variable in ddi['variables']:
        if variable['name'] == 'PERWT' or variable['name'].startswith('REPWTP'):
            variable['implied_decimals'] = 2
    return _stage12_triple(root, 'acs/core', 31, definition, ddi, rows)


def _cps_originals(root):
    from cps_flow_fixtures import (
        DDI_CATEGORIES,
        DDI_DECIMALS,
        asec_row,
        cps_flow_case,
        monthly_row,
    )
    from test_ipums_acceptance import delivery

    case = cps_flow_case()
    for r in case['monthly']:
        r.update(EARNWT='0.0000', HOURWAGE2='999.99')
    # A separate unlinked member of a control household is singly military. Preserve
    # every original job-flow link, including the sole strictly observed employer change.
    case['monthly'].append(dict(case['monthly'][0], IND='9890', CPSIDV=910000,
                                CPSIDP=910000, PERNUM=2))
    case['asec'][0].update(MIGRATE1=5, MIGSTA1=72, STATEFIP=6, WHYMOVE=4)
    case['asec'][1].update(MIGRATE1=5, MIGSTA1=9, STATEFIP=1, WHYMOVE=0)
    for i, sample in enumerate(SAMPLES['cps/monthly']):
        year, month = int(sample[3:7]), int(sample[8:10])
        for j in range(2):
            person = 400000 + 2 * i + j
            household = 1000 + (i + j) % len(SAMPLES['cps/monthly'])
            case['monthly'].append(monthly_row(
                YEAR=year, MONTH=month, CPSID=household, CPSIDV=person, CPSIDP=person,
                SERIAL=household, PERNUM=j + 1, MISH=4, ELIGORG=1, PAIDHOUR=2, EARNWT='2.0000',
                WTFINL='4.0000', HOURWAGE2=f'{10 + i + j}.00', EARNWEEK2='400.00',
                EDUC=73, QEDUC=0, IND='8780', OCC='0020',
                LNKFW1MWT=None if (year, month) == (2025, 9) else '1.0000'))
    for year in (2025, 2026):
        for j, (dest, reason) in enumerate(((6, 4), (9, 9))):
            person = 900000 + year * 10 + j
            case['asec'].append(asec_row(
                YEAR=year, CPSID=person, CPSIDV=person, CPSIDP=person, ASECWT='4.0000',
                STATEFIP=dest, MIGSTA1=23, MIGRATE1=5, WHYMOVE=reason,
                **{f'REPWTP{r}': '-1.0000' if r == 1 and j == 0 else '4.0000'
                   for r in range(1, 161)}))
    selections = {}
    for number, subset in ((32, 'monthly'), (33, 'asec')):
        rows = case[subset]
        profile = 'cps/' + subset
        definition, ddi, *_ = delivery('cps', subset)
        ddi['variables'] = [
            dict(name=k, label=k, implied_decimals=DDI_DECIMALS.get(k, 0),
                 categories=[dict(value=v, label=label) for v, label in
                             DDI_CATEGORIES[subset].get(k, [])]) for k in rows[0]]
        periods = ' '.join(s[3:7] + '-' + s[8:10] for s in SAMPLES[profile])
        ddi['time_notes'] = [dict(date=periods, text=periods)]
        selections[profile] = _stage12_triple(root, profile, number, definition, ddi, rows)
    return selections


def seed_stage12_chain(tmp_path, monkeypatch, *, guard=None):
    '''Build genuine authenticated upstreams from synthetic deliveries in a fresh local tree.'''
    import acs_mapping_fixtures as mapping
    import cps_flow_fixtures as flows
    import pytest
    import target_fixtures
    import test_acs_ct_population
    import test_ipums_acceptance
    from acs_target_fixtures import prepare_target_delivery
    from test_acs_ct_population import ct_files

    from embedding_data import (
        acs_target_bundle,
        cps_flow_bundle,
        cps_flow_inputs,
        cps_flow_references,
    )

    root, setup = tmp_path / 'data', tmp_path / 'setup'
    with monkeypatch.context() as earnings_patch:
        if guard is not None:
            guard(earnings_patch, allow_mock_transport=True)
        setup.mkdir()
        rp, _ = acquire_fixture(root, 'earnings_fixture')
    if guard is not None:
        # Some upstream helpers import the base guard at call time, others bind
        # the mapping guard at import time. Restore counters after each installer.
        def counted(installer):
            def install(patch):
                installer(patch)
                guard(patch)
            return install

        for module in (target_fixtures, mapping, test_acs_ct_population):
            monkeypatch.setattr(module, 'forbid_external_access',
                                counted(module.forbid_external_access))
        guard(monkeypatch)
    originals = mapping.national_mapping_originals(setup / 'national')
    ct = ct_files.__wrapped__(setup, monkeypatch)
    with pytest.MonkeyPatch.context() as partial:
        partial.setattr(test_ipums_acceptance, 'PROFILES',
                        [('acs', 'vintage'), ('acs', 'five_year')])
        file = mapping._authenticated_deliveries(root, setup, monkeypatch,
                                                prepare_acs=prepare_target_delivery)
    selected = read_json(file)
    vintage = selected['acs/vintage']['delivery']
    geo_ddi = ipums_ddi.read_ddi(root / f'raw/acs/vintage/{vintage}/{vintage}.xml')
    selected.update({'acs/core': _core_original(root, geo_ddi)}, **_cps_originals(root))
    file.write_text(json.dumps(selected))
    dirs = {'codes': mapping._authenticated_codes(root, setup),
            'geography': mapping._authenticated_geography(root, setup, original_overrides={
                k: originals[k] for k in ('states_2025', 'counties_2025', 'cbsa_2023')}),
            'ipums': ipums_verification_run.measure(root, 'fixture_ipums', 'references', file)}

    def pin(key):
        return manifest.sha256_file(dirs[key] / 'outputs.json')

    r7 = root / 'raw/references/ipums-verification/references/receipt.json'
    request = acs_mapping_contract.SelectionRequest(
        dirs['codes'].name, pin('codes'), dirs['geography'].name, pin('geography'),
        dirs['ipums'].name, pin('ipums'), manifest.sha256_file(r7))
    upstream = mapping.FixtureInputs(root, request, read_json(dirs['ipums'] / 'inputs.json')[
        'deliveries'], {k: pin(k) for k in dirs})
    result = mapping.build_v2_fixture_mapping(upstream, 'fixture_r7', monkeypatch, originals, ct)
    dirs['mapping'] = Path(result['directory'])
    result = acs_target_bundle.build(root, 'fixture_r5', dirs['mapping'].name,
                                     expected_mapping_outputs_sha256=pin('mapping'),
                                     request=request)
    dirs['acs_staffing'] = Path(result['directory'])
    for kind, original in flows.reference_originals(setup / 'stage11-originals').items():
        cps_flow_references.import_reference(root, 'flow_refs', kind, original)
    r8 = root / 'raw/references/acs-mapping/fixture_r7_references/receipt.json'
    r11 = root / cps_flow_references.SNAPSHOT_ROOT / 'flow_refs/receipt.json'
    request = cps_flow_inputs.InputRequest(
        stage7_run=dirs['ipums'].name, stage7_outputs_sha256=pin('ipums'),
        stage7_receipt='references', stage7_receipt_sha256=manifest.sha256_file(r7),
        stage8_receipt='fixture_r7_references', stage8_receipt_sha256=manifest.sha256_file(r8),
        stage8_mapping_run=dirs['mapping'].name, stage8_mapping_outputs_sha256=pin('mapping'),
        codes_run=dirs['codes'].name, codes_outputs_sha256=pin('codes'),
        cps_receipt='flow_refs', cps_receipt_sha256=manifest.sha256_file(r11))
    result = cps_flow_bundle.build(root, 'fixture_flow', request)
    dirs['cps_units'] = Path(result['directory'])
    pins = {k: {'id': v.name, 'sha256': pin(k)} for k, v in dirs.items()}
    pins['earnings'] = {'id': 'earnings_fixture', 'sha256': rp}
    return ProfileFixture(root, dirs, {k: pins[k] for k in ('codes', 'ipums', 'mapping')},
                          {k: pins[k] for k in ('codes', 'ipums', 'geography', 'acs_staffing',
                                                'cps_units', 'earnings')})
