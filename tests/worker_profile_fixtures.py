'''Small Stage 12 inputs in the on-disk formats of the five upstream runs.'''

import gzip
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
import polars as pl
from cps_flow_fixtures import tree_frames

from embedding_data import (
    acs_mapping_contract,
    acs_target_contract,
    cps_flow_units,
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


def _delivery(root, profile, delivery_id):
    directory = root / 'raw' / profile / delivery_id
    directory.mkdir(parents=True)
    samples = SAMPLES[profile]
    collection, number = delivery_id.split('_')
    definition = directory / 'extract.json'
    # Keep original insertion order, as in the submitted definition.
    definition.write_text(json.dumps({'collection': collection, 'dataFormat': 'csv',
                                      'samples': dict.fromkeys(samples, {}),
                                      'variables': {'YEAR': {}}}))
    xml = directory / f'{delivery_id}.xml'
    xml.write_text('<codeBook><dataDscr><var name="YEAR"/></dataDscr></codeBook>')
    csv = directory / f'{delivery_id}.csv.gz'
    years = [int(sample[2:6] if collection == 'usa' else sample[3:7]) for sample in samples]
    rows = ''.join(f'{year}\n' for year in years)
    csv.write_bytes(gzip.compress(('YEAR\n' + rows).encode()))
    entries = [manifest.describe_file(file, root / 'raw', retrieved_at=datetime.now(UTC),
               client='fixture', client_version='fixture', collection=collection,
               extract_number=int(number), samples=samples) for file in (definition, xml, csv)]
    manifest.append_entries(root / 'raw/manifest.jsonl', entries)
    parquet = root / 'derived' / profile / f'{delivery_id}.parquet'
    parquet.parent.mkdir(parents=True)
    pl.DataFrame({'YEAR': years}).write_parquet(parquet)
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


def seed_profiles(tmp_path):
    root = tmp_path / 'data'
    dirs = {k: root / 'derived' / sub / (k + '_fixture') for k, sub in ROOTS.items()}
    naics, soc, paths = tree_frames()
    pins = {'codes': _graph_run(dirs['codes'], 'codes-ita-v1', {
        'naics_nodes': naics, 'soc_nodes': soc, 'code_paths': paths}),
        'geography': _graph_run(dirs['geography'], 'geography-v1', {
            'geography_nodes': pl.DataFrame(schema=naics.schema)})}
    deliveries = {profile: _delivery(root, profile, delivery_id)
                  for profile, delivery_id in [('acs/core', 'usa_1'),
                                               ('cps/monthly', 'cps_4'),
                                               ('cps/asec', 'cps_5')]}
    receipts = {k: _receipt_identity(root / 'raw', registry, k) for k, registry in [
        ('stage7_receipt', 'ipums-verification'), ('stage8_receipt', 'acs-mapping'),
        ('cps_receipt', 'cps-job-flows')]}
    r7 = receipts['stage7_receipt']
    parity = pl.DataFrame([(p, d['delivery_id'], True, True, len(SAMPLES[p]), len(SAMPLES[p]))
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
    pins['ipums'] = _run(dirs['ipums'], ipums, {'conversion_parity': parity})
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
        'acs_core_canonical': pl.DataFrame(schema=acs_mapping_contract.companion_schema(
            {'YEAR': pl.Int64})),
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
