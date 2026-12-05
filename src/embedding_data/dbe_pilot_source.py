'''Pinned local intake for the New York DBE directory.'''

import csv
import json
import re
import shutil
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path

from embedding_data import manifest, target_io

PRODUCT = 'pfeu-dsx6'
LAYOUT = 'ny-dbe-commodity-v1'
ARTIFACTS = {
    'directory': 'directory.csv',
    'schema': 'schema.json',
    'dictionary': 'dictionary.pdf',
    'terms': 'terms.pdf',
    'code_namespaces': 'codes.json',
}
REQUIRED_FIELDS = (
    'company_name',
    'business_description',
    'street_address',
    'city',
    'state',
    'commodity_codes',
)
PERMISSION_ACTIONS = frozenset(
    ('acquire', 'retain', 'annotate', 'publish_aggregates', 'fit', 'redistribute'),
)
STATUS = frozenset(('supported', 'prohibited', 'unresolved'))
PARTNERS = 'NYSUCP certifying partners'


class PilotError(ValueError):
    '''A refusal whose reason contains no individual data.'''


@dataclass(frozen=True)
class Row:
    row_id: str
    description: str
    legal_name: str
    address: tuple[str, str, str]
    firm_id: str | None
    commodity: str


@dataclass(frozen=True)
class Entry:
    row_id: str
    ordinal: int
    raw_entry: str
    kind: str
    native_code: str | None
    source_title: str | None
    native_edition: int | None
    authority: str | None
    evidence: str | None


@dataclass(frozen=True)
class Snapshot:
    rows: list[Row]
    entries: list[Entry]
    receipt: dict


def read_pinned_json(path: Path, pin: str, role: str) -> dict:
    if not re.fullmatch(r'[a-f0-9]{64}', pin) or manifest.sha256_file(path) != pin:
        raise PilotError(f'{role} pin mismatch')
    result = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(result, dict):
        raise PilotError(f'{role} must be an object')
    return result


def write_jsonl(path: Path, rows) -> None:
    with path.open('x', encoding='utf-8') as stream:
        for row in rows:
            stream.write(
                json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n'
            )


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream]


def permitted(permissions: list[dict], action: str, fields: set[str]) -> bool:
    allowed = set()
    for record in permissions:
        if record['action'] != action:
            continue
        scope = set(record['fields'])
        if record['status'] == 'supported':
            allowed.update(fields if '*' in scope else scope)
        elif '*' in scope or fields & scope:
            return False
    return fields <= allowed


def _validate_permissions(permissions: list[dict]) -> None:
    if {record['action'] for record in permissions} != PERMISSION_ACTIONS:
        raise PilotError('permission matrix does not cover all actions')
    for record in permissions:
        if (
            record['status'] not in STATUS
            or not isinstance(record['fields'], list)
            or not record['fields']
            or not all(isinstance(field, str) and field for field in record['fields'])
            or not record['evidence']
            or 'attribution' not in record
        ):
            raise PilotError('permission record is incomplete')


def _read_column_map(path: Path, stable_id_field: str | None) -> dict[str, str]:
    columns = json.loads(path.read_text(encoding='utf-8'))
    fields = {item['fieldName']: item['name'] for item in columns}
    if len(fields) != len(columns) or len(set(fields.values())) != len(fields):
        raise PilotError('source schema has duplicate fields')
    if not set(REQUIRED_FIELDS) <= fields.keys() or (
        stable_id_field and stable_id_field not in fields
    ):
        raise PilotError('source schema differs from consolidated layout')
    return fields


def _entries(row: Row, namespaces: dict) -> list[Entry]:
    result = []
    for ordinal, fragment in enumerate(row.commodity.split(';'), 1):
        if not row.commodity.strip():
            break
        code, delimiter, title = fragment.strip().partition(' - ')
        title = title.strip()
        kind, native_code, evidence = 'malformed', None, None
        if delimiter and code and title:
            is_naics = code in namespaces['naics']
            is_work = code in namespaces['ny_work']
            kind = {(True, False): 'naics', (False, True): 'ny_work'}.get(
                (is_naics, is_work),
                'unrecognized',
            )
            if kind != 'unrecognized':
                native_code, evidence = code, 'codes.json+schema.json'
        result.append(
            Entry(
                row.row_id,
                ordinal,
                fragment,
                kind,
                native_code,
                title or None,
                None,
                PARTNERS if kind == 'naics' else None,
                evidence,
            )
        )
    return result


def _parse_paths(directory: Path, receipt: dict) -> Snapshot:
    stable_id_field = receipt.get('stable_firm_id_field')
    fields = _read_column_map(directory / 'schema.json', stable_id_field)
    permission_fields = set(fields)
    for action in ('acquire', 'retain'):
        if not permitted(receipt['permissions'], action, permission_fields):
            raise PilotError(f'{action} permission is insufficient')
    raw_namespaces = json.loads((directory / 'codes.json').read_text(encoding='utf-8'))
    namespaces = {kind: set(raw_namespaces[kind]) for kind in ('naics', 'ny_work')}
    rows = []
    entries = []
    with (directory / 'directory.csv').open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if len(header) != len(set(header)) or set(header) not in (
            set(fields),
            set(fields.values()),
        ):
            raise PilotError('directory header differs from pinned schema')
        labels = (
            fields if set(header) == set(fields.values()) else {name: name for name in fields}
        )
        for number, values in enumerate(reader, 1):
            if len(values) != len(header):
                raise PilotError('directory row has wrong field count')
            record = dict(zip(header, values, strict=True))
            row = Row(
                f"{receipt['snapshot_id']}:{number}",
                record[labels['business_description']],
                record[labels['company_name']],
                tuple(record[labels[name]] for name in ('street_address', 'city', 'state')),
                (record[labels[stable_id_field]].strip() or None) if stable_id_field else None,
                record[labels['commodity_codes']],
            )
            rows.append(row)
            entries.extend(_entries(row, namespaces))
    expected = receipt.get('expected_rows')
    if expected is not None and len(rows) != expected:
        raise PilotError('directory row count differs from pinned revision')
    if 'row_count' in receipt and len(rows) != receipt['row_count']:
        raise PilotError('directory row count differs from snapshot')
    return Snapshot(rows, entries, receipt)


def _check_intake(receipt: dict) -> None:
    if receipt['product'] != PRODUCT or receipt['scope'] != 'all_rows':
        raise PilotError('directory product or scope differs')
    expected = receipt.get('expected_rows')
    if expected is None and not receipt.get('row_count_reason'):
        raise PilotError('unknown expected row count requires a reason')
    if expected is not None and (type(expected) is not int or expected < 0):
        raise PilotError('expected row count is invalid')
    if receipt.get('stable_firm_id_field') and not receipt.get('stable_firm_id_evidence'):
        raise PilotError('stable firm ID requires publisher evidence')
    if not ARTIFACTS.keys() <= receipt['artifacts'].keys():
        raise PilotError('snapshot intake lacks required artifact roles')
    _validate_permissions(receipt['permissions'])


def import_snapshot(data_dir: Path, snapshot_id: str, intake_file: Path) -> str:
    supplied = json.loads(intake_file.read_text(encoding='utf-8'))
    _check_intake(supplied)
    schema_record = supplied['artifacts']['schema']
    schema = Path(schema_record['path'])
    if manifest.sha256_file(schema) != schema_record['sha256']:
        raise PilotError('source schema differs from intake pin')
    fields = set(_read_column_map(schema, supplied.get('stable_firm_id_field')))
    for action in ('acquire', 'retain'):
        if not permitted(supplied['permissions'], action, fields):
            raise PilotError(f'{action} permission is insufficient')
    final, stage = target_io.stage(data_dir / 'raw/ny_dbe', snapshot_id, data_dir)
    records = {}
    manifest_entries = []
    for role, record in sorted(supplied['artifacts'].items()):
        if not re.fullmatch(r'[a-z][a-z0-9_]*', role):
            raise PilotError('invalid artifact role')
        filename = ARTIFACTS.get(role, role + '.original')
        fetched = datetime.fromisoformat(record['retrieved_at'])
        if not record['source_url'].startswith('https://'):
            raise PilotError('artifact locator must be HTTPS')
        if not record.get('reference_date') and not record.get('date_reason'):
            raise PilotError('artifact date gap lacks a reason')
        original = Path(record['path'])
        with original.open('rb') as data, (stage / filename).open('xb') as copy:
            shutil.copyfileobj(data, copy)
        entry = manifest.describe_file(
            stage / filename,
            data_dir / 'raw',
            retrieved_at=fetched,
            client='manual-import',
            client_version=LAYOUT,
            source_url=record['source_url'],
            collection=PRODUCT,
        )
        if entry.sha256 != record['sha256'] or entry.size != record['size']:
            raise PilotError('original bytes differ from intake pin')
        entry = replace(entry, path=f'ny_dbe/{snapshot_id}/{filename}')
        manifest_entries.append(entry)
        records[role] = {key: value for key, value in record.items() if key != 'path'}
        records[role].update(name=filename, manifest=asdict(entry))
    receipt = {**supplied, 'snapshot_id': snapshot_id, 'layout': LAYOUT, 'artifacts': records}
    snapshot = _parse_paths(stage, receipt)
    receipt['row_count'] = len(snapshot.rows)
    receipt['entry_count'] = len(snapshot.entries)
    manifest_path = data_dir / 'raw/manifest.jsonl'
    manifest.check_appendable(manifest_path, manifest_entries)
    stage.rename(final)
    manifest.append_entries(manifest_path, manifest_entries)
    target_io.write_json(final / 'snapshot.json', receipt)
    return manifest.sha256_file(final / 'snapshot.json')


def load_snapshot(data_dir: Path, snapshot_id: str, snapshot_sha256: str) -> Snapshot:
    directory = target_io.relative_file(data_dir, f'raw/ny_dbe/{snapshot_id}')
    receipt = read_pinned_json(
        target_io.relative_file(directory, 'snapshot.json'), snapshot_sha256, 'snapshot'
    )
    _check_intake(receipt)
    if receipt['snapshot_id'] != snapshot_id or receipt['layout'] != LAYOUT:
        raise PilotError('snapshot identity or layout differs')
    try:
        observed = target_io.verify_raw(
            data_dir, [r['manifest'] for r in receipt['artifacts'].values()]
        )
        for role, record in receipt['artifacts'].items():
            name = ARTIFACTS.get(role, role + '.original')
            if (
                record['name'] != name
                or record['manifest']['path'] != f'ny_dbe/{snapshot_id}/{name}'
            ):
                raise PilotError('snapshot role path differs')
        if len(observed) != len(receipt['artifacts']):
            raise PilotError('snapshot inventory differs')
    except (ValueError, OSError, KeyError) as error:
        raise PilotError('snapshot inventory differs') from error
    snapshot = _parse_paths(directory, receipt)
    if len(snapshot.entries) != receipt['entry_count']:
        raise PilotError('snapshot entry count differs')
    return snapshot
