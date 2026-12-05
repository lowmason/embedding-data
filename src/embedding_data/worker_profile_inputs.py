'''Authenticate the bounded Stage 12 ACS and CPS selections without rebuilding upstreams.'''

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import ParseError

import polars as pl

from embedding_data import (
    acs_mapping_contract,
    acs_target_contract,
    cps_flow_inputs,
    cps_flow_units,
    ipums_ddi,
    manifest,
    target_contract,
    target_io,
    worker_profile_references,
)
from embedding_data.acs_wage_inputs import read_json
from embedding_data.cps_flow_inputs import PIN, RUN_ID
from embedding_data.ipums_acceptance import SAMPLE_SCHEMA
from embedding_data.ipums_verification_run import PARITY_SCHEMA

ROOTS = {
    'codes': 'derived/codes', 'ipums': 'derived/ipums/verification',
    'mapping': 'derived/acs/mapping', 'geography': 'derived/geography',
    'acs_staffing': 'derived/acs/targets', 'cps_units': 'derived/cps/job-flows',
    'earnings': worker_profile_references.SNAPSHOT_ROOT,
}
KEYS = {'acs': ('codes', 'ipums', 'mapping'),
        'cps': ('codes', 'ipums', 'geography', 'acs_staffing', 'cps_units', 'earnings')}
DELIVERIES = {'acs/core': 'usa_00001', 'cps/monthly': 'cps_00001', 'cps/asec': 'cps_00002'}
# The delivered sample IDs are pinned by the Stage 7 finding. Read their order from the
# original definition, whose order the JSON writer in the Stage 7 inventory did not retain.
SAMPLE_IDS = {
    'acs/core': {'us2023a', 'us2024a'},
    'cps/asec': {'cps2025_03s', 'cps2026_03s'},
    'cps/monthly': set("""cps2025_01b cps2025_02s cps2025_03b cps2025_04b cps2025_05s
        cps2025_06s cps2025_07b cps2025_08s cps2025_09s cps2025_11s cps2025_12s
        cps2026_01s cps2026_02b cps2026_03b cps2026_04s cps2026_05s cps2026_06s
        cps2026_07s cps2026_08s cps2026_09s""".split()),
}
# The selected production children must attest the r7 pin from the approved handoff.
MAPPING_PARENT = {
    'run_id': 'stage8_acs_mapping_20261018_r7',
    'outputs_sha256': '1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4',
}
APPROVED_RUNS = {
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
                  '0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e'),
}
SCHEMAS = {
    'codes': {'naics_nodes': cps_flow_inputs.NODE_SCHEMA, 'soc_nodes': cps_flow_inputs.NODE_SCHEMA,
              'code_paths': cps_flow_inputs.PATH_SCHEMA},
    'geography': {'geography_nodes': cps_flow_inputs.NODE_SCHEMA},
    'ipums': {'conversion_parity': PARITY_SCHEMA,
              'sample_counts': {**SAMPLE_SCHEMA, 'delivery_id': pl.String}},
    'mapping': {'acs_code_lookup': acs_mapping_contract.CODE_SCHEMA},
    'acs_staffing': {'targets_observed': target_contract.TARGET_SCHEMA,
                     'target_support': acs_target_contract.SUPPORT_SCHEMA,
                     'replicate_estimates': acs_target_contract.REPLICATE_SCHEMA,
                     'target_units': acs_target_contract.UNIT_SCHEMA},
    'cps_units': {'cps_category_units': cps_flow_units.UNIT_SCHEMA},
}
VERSIONS = {'codes': 'codes-ita-v1', 'geography': 'geography-v1',
            'mapping': 'acs-mapping-v1', 'acs_staffing': 'acs-targets-v1'}


class InputError(ValueError):
    '''A fixed diagnostic safe to publish without row-level evidence.'''

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class Delivery:
    profile: str
    delivery_id: str
    extract: Path
    xml: Path
    csv_gz: Path
    parquet: Path
    parquet_record: dict
    definition: dict
    ddi: dict
    raw_citations: list[dict]
    samples: tuple[str, ...]


@dataclass(frozen=True)
class SelectedInputs:
    data_dir: Path
    bundle: str
    selection: dict
    members: dict[str, Path]
    deliveries: dict[str, Delivery]
    samples: dict[str, tuple[str, ...]]
    provenance: dict

    def verify(self) -> None:
        if select_inputs(self.data_dir, self.bundle, self.selection) != self:
            raise InputError('input_member')


def _pins(data_dir, bundle, selection):
    if (bundle not in KEYS or not isinstance(selection, dict)
            or set(selection) != set(KEYS[bundle])):
        raise InputError('input_selection')
    files = {}
    for key in KEYS[bundle]:
        item = selection[key]
        if (not isinstance(item, dict) or set(item) != {'id', 'sha256'}
                or not isinstance(item['id'], str) or not RUN_ID.fullmatch(item['id'])
                or not isinstance(item['sha256'], str) or not PIN.fullmatch(item['sha256'])):
            raise InputError('input_selection')
        name = 'receipt.json' if key == 'earnings' else 'outputs.json'
        file = target_io.relative_file(data_dir, f'{ROOTS[key]}/{item["id"]}/{name}')
        if not file.is_file() or manifest.sha256_file(file) != item['sha256']:
            raise InputError('input_pin')
        files[key] = file
    return files


def _lineage(matches):
    if not matches:
        raise InputError('input_lineage')


def check_release_selection(selection: dict, *, fixture_sources: bool) -> None:
    '''Bind production data and named production runs to the complete approved selection.'''
    identities = {k: (v['id'], v['sha256']) for k, v in selection.items() if k != 'earnings'}
    claims_release = any(
        run in {APPROVED_RUNS[k][0], APPROVED_RUNS[k][0] + '_replay'}
        or pin == APPROVED_RUNS[k][1]
        for k, (run, pin) in identities.items())
    if claims_release or not fixture_sources:
        _lineage(all(identity == APPROVED_RUNS[k] for k, identity in identities.items()))


def _checked_member(directory, inventory, name, *, short=False):
    file = target_io.relative_file(directory, name)
    actual = target_io.file_record(file)
    expected = {k: actual[k] for k in ('sha256', 'size')} if short else actual
    if inventory[name] != expected:
        raise InputError('input_member')
    return file, actual


def _run(key, file, selection):
    inventory = read_json(file)
    directory = file.parent
    inputs_path, _ = _checked_member(directory, inventory, 'inputs.json')
    inputs = read_json(inputs_path)
    _lineage(inputs['run_id'] == selection['id'])
    if key in VERSIONS:
        _lineage(inputs['schema_version'] == VERSIONS[key])
    if key == 'ipums':
        _lineage(inputs['format_version'] == 'ipums-verification-v1')
    if key == 'cps_units':
        _lineage(inputs['contracts']['bundle'] == 'cps-job-flows-v1')
    members = {key + '_inputs': inputs_path}
    short = key in {'codes', 'geography'}
    if short or key == 'acs_staffing':
        path, _ = _checked_member(directory, inventory, 'report.json')
        members[key + '_report'] = path
        report = read_json(path)
        _lineage(report['schema_version'] == VERSIONS[key])
        if key == 'acs_staffing':
            _lineage(report['run_id'] == selection['id'])
    for name, schema in SCHEMAS[key].items():
        filename = name + '.parquet'
        path, record = _checked_member(directory, inventory, filename, short=short)
        if short:
            table = report['tables'][filename]
            if record['rows'] != table['rows'] or record['schema'] != table['schema']:
                raise InputError('input_member')
        if (record['columns'] != list(schema)
                or record['schema'] != {k: str(v) for k, v in schema.items()}):
            raise InputError('input_member')
        members[name] = path
    return inputs, members


def _delivery(root, profile, record, choice, parity, *, production):
    name = record['delivery_id']
    collection = 'usa' if profile == 'acs/core' else 'cps'
    match = re.fullmatch(rf'{collection}_([0-9]+)', name)
    if not match or (production and name != DELIVERIES[profile]):
        raise InputError('input_member')
    number = int(match[1])
    relative = f'derived/{profile}/{name}.parquet'
    if record['parquet'] != relative or choice != {'delivery': name, 'parquet': relative}:
        raise InputError('input_member')
    parquet = target_io.relative_file(root, relative)
    actual = target_io.file_record(parquet)
    if actual != record['parquet_record']:
        raise InputError('input_member')
    rows = parity.filter(pl.col('extract_key') == profile)
    if rows.rows() != [(profile, name, True, True, actual['rows'], actual['rows'])]:
        raise InputError('input_member')
    directory = f'{profile}/{name}'
    expected = [f'{directory}/extract.json', f'{directory}/{name}.xml',
                f'{directory}/{name}.csv.gz']
    citations = record['raw_citations']
    if sorted(entry['path'] for entry in citations) != sorted(expected):
        raise InputError('input_member')
    verified = target_io.verify_raw(root, citations)
    extract, xml, csv = [target_io.relative_file(root / 'raw', filename) for filename in expected]
    # Stage 7 serialized its parsed definition with sorted keys. Recover order from the
    # original submission and independently require it in every manifested citation.
    definition = ipums_ddi.read_definition(extract)
    ddi = ipums_ddi.read_ddi(xml)
    samples = tuple(definition['samples'])
    if (set(samples) != SAMPLE_IDS[profile] or definition != record['definition']
            or definition['collection'] != collection
            or ddi != record['ddi'] or any(entry['samples'] != list(samples)
            or entry['collection'] != collection or entry['extract_number'] != number
            for entry in verified)):
        raise InputError('input_member')
    return Delivery(profile, name, extract, xml, csv, parquet, actual, definition, ddi,
                    verified, samples)


def _run_identity(record):
    return {'run_id': record['run_id'], 'outputs_sha256': record['outputs_sha256']}


def _identity(selection):
    return {'run_id': selection['id'], 'outputs_sha256': selection['sha256']}


def _receipt(reference_id, pin):
    _lineage(isinstance(reference_id, str) and RUN_ID.fullmatch(reference_id)
             and isinstance(pin, str) and PIN.fullmatch(pin))
    return {'reference_id': reference_id, 'receipt_sha256': pin}


def _cited_receipt(record, family, citation):
    identity = _receipt(record['reference_id'], citation['sha256'])
    path = f'references/{family}/{identity["reference_id"]}/receipt.json'
    _lineage(citation['path'] == path)
    return identity


def _mapping_lineage(record, selection, stage7):
    parents = record['selected_upstreams']
    request, provenance = parents['request'], parents['provenance']
    for key in ('ipums', 'codes', 'geography'):
        requested = {'run_id': request[key + '_run'],
                     'outputs_sha256': request[key + '_outputs_sha256']}
        _lineage(requested == _run_identity(provenance[key]))
        if key in selection:
            _lineage(requested == _identity(selection[key]))
    embedded = provenance['ipums']['inputs']['references']
    citation = _cited_receipt(embedded, 'ipums-verification', embedded['receipt_citation'])
    _lineage(citation == stage7)
    _lineage(request['ipums_references_receipt_sha256']
             == provenance['ipums']['references_receipt_sha256'] == stage7['receipt_sha256'])


def _common_mapping_parent(root, selection, mapping, units):
    parent = _run_identity(mapping['mapping'])
    _lineage(parent == _run_identity(mapping['mapping_provenance'])
             == _run_identity(units['upstream']['stage8_mapping_run']))
    if (selection['acs_staffing']['id'] == 'stage9_acs_targets_20261126_r5'
            or selection['cps_units']['id'] == 'stage11_cps_job_flows_20261124_r1'):
        _lineage(parent == MAPPING_PARENT)
    run_id, pin = parent['run_id'], parent['outputs_sha256']
    _lineage(isinstance(run_id, str) and RUN_ID.fullmatch(run_id)
             and isinstance(pin, str) and PIN.fullmatch(pin))
    inventory = target_io.relative_file(root, f'{ROOTS["mapping"]}/{run_id}/outputs.json')
    _lineage(inventory.is_file() and manifest.sha256_file(inventory) == pin)
    return parent


def _lineage_records(root, bundle, selection, records, deliveries):
    ipums = records['ipums']
    reference = ipums['references']
    stage7 = _cited_receipt(reference, 'ipums-verification', reference['receipt_citation'])
    _lineage(reference['receipt']['reference_id'] == stage7['reference_id'])
    mapping = records['mapping'] if bundle == 'acs' else records['acs_staffing']
    _mapping_lineage(mapping, selection, stage7)
    source = mapping if bundle == 'acs' else mapping['mapping_provenance']
    reference = source['references']
    stage8 = _receipt(reference['reference_id'], reference['receipt_sha256'])
    _lineage(reference['receipt']['reference_id'] == stage8['reference_id'])
    receipts = {'stage7_receipt': stage7, 'stage8_receipt': stage8}
    if bundle == 'acs':
        _lineage(mapping['sources']['acs/core'] == {'profile': 'acs/core',
                 **ipums['deliveries']['acs/core']})
        return receipts, _identity(selection['mapping'])
    units = records['cps_units']
    upstream = units['upstream']
    _lineage(_run_identity(upstream['stage7_run']) == _identity(selection['ipums']))
    _lineage(_run_identity(upstream['codes_run']) == _identity(selection['codes']))
    parent = _common_mapping_parent(root, selection, mapping, units)
    for key, family in [('stage7_receipt', 'ipums-verification'),
                        ('stage8_receipt', 'acs-mapping'),
                        ('cps_receipt', 'cps-job-flows')]:
        record = upstream[key]
        receipt = _cited_receipt(record, family, record['receipt'])
        _lineage(record['receipt_sha256'] == receipt['receipt_sha256'])
        if key in receipts:
            _lineage(receipts[key] == receipt)
        receipts[key] = receipt
    for profile, delivery in deliveries.items():
        child = units['deliveries'][profile.split('/')[1]]
        expected = ipums['deliveries'][profile]
        fields = ('delivery_id', 'parquet', 'parquet_record')
        _lineage(all(child[k] == expected[k] for k in fields))
        _lineage(sorted(child['raw_citations'], key=lambda c: c['path']) == delivery.raw_citations)
        _lineage(child['samples'] == list(delivery.samples))
    return receipts, parent


def select_inputs(data_dir: Path, bundle: str, selection: dict) -> SelectedInputs:
    '''Verify all detached pins first, then only the members used by the selected bundle.'''
    root = Path(data_dir)
    selected = deepcopy(selection)
    try:
        pins = _pins(root, bundle, selected)
        records, members = {}, {}
        for key, file in pins.items():
            if key != 'earnings':
                record, paths = _run(key, file, selected[key])
                records[key] = record
                members.update(paths)
        parity = pl.read_parquet(members['conversion_parity'])
        ipums = records['ipums']
        text = ipums['selection']['text']
        if hashlib.sha256(text.encode()).hexdigest() != ipums['selection']['sha256']:
            raise InputError('input_member')
        choices = json.loads(text)
        production = ipums['run_id'] == 'stage7_ipums_verification_20261015_r2'
        deliveries = {p: _delivery(root, p, ipums['deliveries'][p], choices[p], parity,
                                   production=production)
                      for p in DELIVERIES if p.startswith(bundle + '/')}
        # The fixture builders explicitly manifest their synthetic deliveries. A path or
        # environment variable cannot turn production data into a fixture.
        fixture_sources = all(c['client'] == 'fixture' for d in deliveries.values()
                              for c in d.raw_citations)
        check_release_selection(selected, fixture_sources=fixture_sources)
        receipts, parent = _lineage_records(root, bundle, selected, records, deliveries)
        if bundle == 'acs':
            directory = pins['mapping'].parent
            file, _ = _checked_member(directory, read_json(pins['mapping']),
                                      'acs_core_canonical.parquet')
            schema = acs_mapping_contract.companion_schema(
                dict(pl.read_parquet_schema(deliveries['acs/core'].parquet)))
            if list(pl.read_parquet_schema(file).items()) != list(schema.items()):
                raise InputError('input_member')
            members['acs_core_canonical'] = file
        else:
            earnings = selected['earnings']
            worker_profile_references.verify(root, earnings['id'], earnings['sha256'])
            members['earnings_receipt'] = pins['earnings']
            receipts['earnings'] = _receipt(earnings['id'], earnings['sha256'])
        if any(manifest.sha256_file(file) != selected[key]['sha256']
               for key, file in pins.items()):
            raise InputError('input_pin')
        samples = {p: d.samples for p, d in deliveries.items()}
        provenance = {'selection': selected, 'receipts': receipts, 'mapping_parent': parent,
                      'deliveries': {
            p: {'delivery_id': d.delivery_id, 'parquet': d.parquet.relative_to(root).as_posix(),
                'parquet_record': d.parquet_record, 'raw_citations': d.raw_citations,
                'samples': list(d.samples)} for p, d in deliveries.items()}}
        return SelectedInputs(root, bundle, selected, members, deliveries, samples, provenance)
    except InputError:
        raise
    except (ValueError, KeyError, TypeError, OSError, ParseError, pl.exceptions.PolarsError):
        raise InputError('input_member') from None
