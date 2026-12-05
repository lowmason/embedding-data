'''Read-only authentication of Stage 13 publications and original IPUMS deliveries.'''

import hashlib
import io
import json
import os
import re
import stat
from dataclasses import asdict, dataclass
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from embedding_data import (
    ipums_ddi,
    ita_establishment_bundle,
    ita_target_build,
    manifest,
    target_io,
)
from embedding_data import (
    worker_profile_contract as profiles,
)
from embedding_data.acs_wage_inputs import _finite, _reject_constant, _unique_object, read_json
from embedding_data.cps_flow_inputs import PIN, RUN_ID
from embedding_data.worker_profile_inputs import SAMPLE_IDS

ROOTS = {
    'ita_area': 'derived/targets',
    'ita_establishment': 'derived/osha/establishment-targets',
    'ipums': 'derived/ipums/verification',
    'mapping': 'derived/acs/mapping',
    'acs_r5': 'derived/acs/targets',
    'cps_flows': 'derived/cps/job-flows',
    'acs_profiles': 'derived/acs/worker-profiles',
    'cps_sections': 'derived/cps/cross-sections',
}
APPROVED = {
    'ita_area': (
        'stage6_ita_area_mix_20261014_1000_csv',
        '084292b6835eb09ce27ecc4a3aef03a6f43bfe7b39b815665c29190a431e2473'),
    'ita_establishment': (
        'stage10_ita_establishment_20261116_r1',
        'e19b0d58f61f106c3994aa6fe51f4fb71244188145dd90f8cccaa8dc8a8b09df'),
    'ipums': (
        'stage7_ipums_verification_20261015_r2',
        'db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc'),
    'mapping': (
        'stage8_acs_mapping_20261018_r7',
        '1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4'),
    'acs_r5': (
        'stage9_acs_targets_20261126_r5',
        '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26'),
    'cps_flows': (
        'stage11_cps_job_flows_20261124_r1',
        '0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e'),
    'acs_profiles': (
        'stage12_acs_worker_profiles_20261202_r1',
        '068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3'),
    'cps_sections': (
        'stage12_cps_cross_sections_20261202_r1',
        'f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf'),
}
BUNDLES = {'acs_profiles': 'acs', 'cps_sections': 'cps'}


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _open_regular(name, flags):
    descriptor = os.open(name, flags | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        _require(stat.S_ISREG(os.fstat(descriptor).st_mode), 'expected regular file')
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


class _RegularFile(Path):
    '''Supply a checked opener to historical readers that accept a Path.'''

    def open(self, mode='r', buffering=-1, encoding=None, errors=None, newline=None):
        return io.open(self, mode, buffering, encoding, errors, newline, opener=_open_regular)


def _record(record):
    _require(isinstance(record, dict) and record.keys() == {'id', 'sha256'}
             and isinstance(record['id'], str) and RUN_ID.fullmatch(record['id'])
             and isinstance(record['sha256'], str) and PIN.fullmatch(record['sha256']),
             'invalid run selection')


def load_selection(path: Path) -> dict:
    selection = read_json(_RegularFile(path))
    _require(selection.keys() == {'schema_version', 'runs'}
             and selection['schema_version'] == 'stage13-selection-v1'
             and isinstance(selection['runs'], dict) and selection['runs'].keys() == ROOTS.keys(),
             'invalid Stage 13 selection')
    for record in selection['runs'].values():
        _record(record)
    identities = {k: (r['id'], r['sha256']) for k, r in selection['runs'].items()}
    _require(identities == APPROVED, 'unapproved production selection')
    return selection


def _object(raw):
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object, parse_float=_finite,
                       parse_constant=_reject_constant)
    _require(isinstance(value, dict), 'expected JSON object')
    return value


def _json_member(path, record):
    raw = _RegularFile(path).read_bytes()
    _require(len(raw) == record['size'] and hashlib.sha256(raw).hexdigest() == record['sha256'],
             f'{path.name}: hash or size')
    return _object(raw)


def _file_identity(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _still_selected(path, identity):
    _require(_file_identity(path.lstat()) == identity, f'{path.name}: selected file changed')


def _bytes(path, record):
    with _RegularFile(path).open('rb') as stream:
        stat = os.fstat(stream.fileno())
        identity = _file_identity(stat)
        _require(isinstance(record, dict) and isinstance(record.get('sha256'), str)
                 and PIN.fullmatch(record['sha256']) and type(record.get('size')) is int
                 and stat.st_size == record['size']
                 and hashlib.file_digest(stream, 'sha256').hexdigest() == record['sha256'],
                 f'{path.name}: hash or size')
    _still_selected(path, identity)
    return identity


def _metadata(path):
    with pq.ParquetFile(path) as file:
        schema = pl.Schema(file.schema_arrow)
        return dict(rows=file.metadata.num_rows, columns=list(schema),
                    schema={k: str(v) for k, v in schema.items()})


def _check_table(path, record, identity, expected=None):
    with _RegularFile(path).open('rb') as stream:
        _require(_file_identity(os.fstat(stream.fileno())) == identity, 'selected file changed')
        metadata = _metadata(stream)
    _still_selected(path, identity)
    _require(record.keys() == {'sha256', 'size', *metadata} and type(record['rows']) is int
             and all(record[k] == v for k, v in metadata.items()), 'Parquet metadata')
    if expected is not None:
        _require(metadata['columns'] == list(expected)
                 and metadata['schema'] == {k: str(v) for k, v in expected.items()},
                 'publication schema')


@dataclass(frozen=True)
class PinnedRun:
    data_dir: Path
    key: str
    run_id: str
    pin: str
    records: dict
    members: dict[str, Path]
    inputs: dict
    whole: bool

    def recheck(self) -> None:
        requested = None if self.whole else frozenset(self.members)
        current = open_run(self.data_dir, self.key, {'id': self.run_id, 'sha256': self.pin},
                           members=requested)
        _require(current == self, 'changed pinned run')


def _identity(key, run_id, inputs):
    field = 'target_run_id' if key == 'ita_area' else 'run_id'
    _require(inputs.get(field) == run_id, 'wrong run identity')
    required = {
        'ita_area': ('contracts', ita_target_build.CONTRACTS),
        'ita_establishment': ('contracts', ita_establishment_bundle.CONTRACTS),
        'ipums': ('format_version', 'ipums-verification-v1'),
        'mapping': ('schema_version', 'acs-mapping-v1'),
        'acs_r5': ('schema_version', 'acs-targets-v1'),
    }
    if key in required:
        name, value = required[key]
        _require(inputs.get(name) == value, 'wrong identity contract')
    if key == 'cps_flows':
        _require(inputs.get('contracts', {}).get('bundle') == 'cps-job-flows-v1',
                 'wrong identity contract')
    if key in BUNDLES:
        _require(inputs.get('contract') == profiles.VERSION
                 and inputs.get('bundle') == BUNDLES[key],
                 'wrong identity contract')


def open_run(data_dir: Path, key: str, record: dict, *,
             members: frozenset[str] | None) -> PinnedRun:
    _record(record)
    _require(key in ROOTS, 'unknown run')
    _require((record['id'], record['sha256']) == APPROVED[key], 'unaccepted publication')
    file = target_io.relative_file(data_dir, f'{ROOTS[key]}/{record["id"]}/outputs.json')
    raw = _RegularFile(file).read_bytes()
    _require(hashlib.sha256(raw).hexdigest() == record['sha256'], 'detached inventory pin')
    inventory = _object(raw)
    directory = file.parent
    _require('outputs.json' not in inventory, 'recursive inventory')
    paths = {n: target_io.relative_file(directory, n) for n in inventory}
    requested = set(inventory) if members is None else set(members)
    requested.add('inputs.json')
    _require(requested <= paths.keys(), 'missing selected member')
    whole = members is None or key in BUNDLES
    if whole:
        actual = set()
        for entry in directory.rglob('*'):
            name = entry.relative_to(directory).as_posix()
            target_io.relative_file(directory, name)
            if key in BUNDLES:
                _require(entry.is_file(), 'extra publication entry')
            if entry.is_file() and entry != file:
                actual.add(name)
        _require(actual == paths.keys(), 'extra or missing inventory files')
        requested = set(inventory)
    if key in BUNDLES:
        tables = profiles.tables(BUNDLES[key])
        _require(requested == {'inputs.json', 'report.json', *(n + '.parquet' for n in tables)},
                 'wrong publication members')
    selected = {n: paths[n] for n in sorted(requested)}
    identities = {n: _bytes(path, inventory[n]) for n, path in selected.items()}
    for name, path in selected.items():
        if path.suffix == '.parquet':
            schema = profiles.SCHEMAS[path.stem] if key in BUNDLES else None
            _check_table(path, inventory[name], identities[name], schema)
    inputs = _json_member(selected['inputs.json'], inventory['inputs.json'])
    _identity(key, record['id'], inputs)
    if key in BUNDLES:
        report = _json_member(selected['report.json'], inventory['report.json'])
        _require(report.get('contract') == profiles.VERSION
                 and report.get('bundle') == BUNDLES[key],
                 'wrong report identity')
    for name, path in selected.items():
        _still_selected(path, identities[name])
    return PinnedRun(data_dir, key, record['id'], record['sha256'],
                     {n: inventory[n] for n in selected}, selected, inputs, whole)


def validate_lineage(runs: dict[str, PinnedRun]) -> None:
    '''Bind the historical parent references to the explicitly opened selections.'''
    def check(parent, identity):
        if parent in runs:
            _require(identity['run_id'] == runs[parent].run_id
                     and identity['outputs_sha256'] == runs[parent].pin, 'wrong parent identity')

    try:
        for key, run in runs.items():
            inputs = run.inputs
            if key in ('acs_r5', 'mapping'):
                request = inputs['selected_upstreams']['request']
                check('ipums', dict(run_id=request['ipums_run'],
                                    outputs_sha256=request['ipums_outputs_sha256']))
                check('ipums', inputs['selected_upstreams']['provenance']['ipums'])
            if key == 'acs_r5':
                for name in ('mapping', 'mapping_provenance'):
                    check('mapping', inputs[name])
            if key == 'cps_flows':
                check('ipums', inputs['upstream']['stage7_run'])
                check('mapping', inputs['upstream']['stage8_mapping_run'])
            if key in BUNDLES:
                check('mapping', inputs['mapping_parent'])
                parents = {'ipums': 'ipums', **({'mapping': 'mapping'} if key == 'acs_profiles'
                           else {'acs_staffing': 'acs_r5', 'cps_units': 'cps_flows'})}
                for alias, parent in parents.items():
                    selected = inputs['selection'][alias]
                    _record(selected)
                    check(parent, dict(run_id=selected['id'], outputs_sha256=selected['sha256']))
    except (TypeError, KeyError) as error:
        raise ValueError('missing parent identity') from error


@dataclass(frozen=True)
class PinnedDelivery:
    profile: str
    delivery_id: str
    samples: tuple[str, ...]
    definition: dict
    ddi: dict
    raw_citations: list[dict]
    extract: Path
    xml: Path
    csv_gz: Path | None
    parquet: Path | None
    parquet_record: dict


def open_delivery(data_dir: Path, ipums: PinnedRun, profile: str, *, data_members: bool
                  ) -> PinnedDelivery:
    _require(ipums.key == 'ipums' and ipums.data_dir == data_dir, 'wrong Stage 7 selection')
    ipums.recheck()
    samples_by_profile = {**SAMPLE_IDS, 'acs/five_year': {'us2024c'}, 'acs/vintage': {'us2022a'}}
    _require(profile in samples_by_profile, 'unknown delivery profile')
    record = ipums.inputs['deliveries'][profile]
    name = record['delivery_id']
    collection = 'usa' if profile.startswith('acs/') else 'cps'
    match = re.fullmatch(rf'{collection}_([0-9]+)', name)
    relative = f'derived/{profile}/{name}.parquet'
    selection = ipums.inputs['selection']
    text = selection['text']
    _require(hashlib.sha256(text.encode()).hexdigest() == selection['sha256'], 'selection hash')
    choices = json.loads(text, object_pairs_hook=_unique_object, parse_float=_finite,
                         parse_constant=_reject_constant)
    _require(match and record['parquet'] == relative and choices[profile] == {
        'delivery': name, 'parquet': relative}, 'wrong delivery identity')
    paths = [f'{profile}/{name}/{f}' for f in ('extract.json', f'{name}.xml', f'{name}.csv.gz')]
    citations = record['raw_citations']
    _require(sorted(c['path'] for c in citations) == sorted(paths), 'wrong raw citations')
    raw_manifest = _RegularFile(target_io.relative_file(data_dir, 'raw/manifest.jsonl'))
    files = [target_io.relative_file(raw_manifest.parent, p) for p in paths]
    with raw_manifest.open('rb') as stream:
        for line in stream:
            _object(line)
    for path, file in zip(paths, files, strict=True):
        citation = next(c for c in citations if c['path'] == path)
        entry = manifest.recorded_entry_for(raw_manifest, file)
        _require(json.loads(json.dumps(asdict(entry))) == citation, 'raw manifest citation')
        if file != files[2] or data_members:
            _bytes(file, citation)
    parquet = target_io.relative_file(data_dir, relative)
    if data_members:
        identity = _bytes(parquet, record['parquet_record'])
        _check_table(parquet, record['parquet_record'], identity)
    original = _json_member(files[0], next(c for c in citations if c['path'] == paths[0]))
    definition = ipums_ddi.read_definition(_RegularFile(files[0]))
    with _RegularFile(files[1]).open('rb') as stream:
        ddi = ipums_ddi.read_ddi(stream)
    for path, file in zip(paths[:2], files[:2], strict=True):
        _bytes(file, next(c for c in citations if c['path'] == path))
    samples = tuple(original['samples'])
    _require(tuple(definition['samples']) == samples and definition == record['definition']
             and definition['collection'] == collection
             and ddi == record['ddi'] and set(samples) == samples_by_profile[profile]
             and all(c['samples'] == list(samples) and c['collection'] == collection
                     and c['extract_number'] == int(match[1]) for c in citations),
             'delivery definition, DDI or sample order')
    if data_members:
        _still_selected(parquet, identity)
    return PinnedDelivery(profile, name, samples, definition, ddi, citations, files[0], files[1],
                          files[2] if data_members else None, parquet if data_members else None,
                          record['parquet_record'])
