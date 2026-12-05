'''Offline intake for the assumed, synthetic Arizona DBE export layout.'''

import fcntl
import json
import os
import re
import shutil
import tempfile
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

import fastexcel

from embedding_data import manifest, target_io
from embedding_data.dbe_pilot_source import (
    Entry,
    PilotError,
    Row,
    Snapshot,
    _validate_permissions,
    permitted,
    read_pinned_json,
)

LAYOUT = 'synthetic-az-utracs-v1'
SHEET = 'Synthetic AZ UTRACS DBE'
HEADER = (
    'Firm ID', 'Firm Name', 'Street', 'City', 'State', 'Business Description',
    'DBE Status', 'Certified NAICS', 'NAICS Edition', 'Certifier', 'Certification Title',
)
VINTAGES = {'2002', '2007', '2012', '2017', '2022'}
RAW_ROOT = 'raw/dbe-qualification'


def _check_contract(receipt: dict) -> None:
    if receipt['layout'] != LAYOUT:
        raise PilotError('only the synthetic Arizona layout is supported')
    count = receipt['expected_rows']
    if type(count) is not int or count < 0:
        raise PilotError('synthetic export requires an expected row count')
    permissions = receipt['permissions']
    _validate_permissions(permissions)
    for action in ('acquire', 'retain', 'annotate', 'publish_aggregates', 'fit', 'redistribute'):
        if not permitted(permissions, action, set(HEADER)):
            raise PilotError(f'{action} permission does not cover synthetic fields')


def _read_rows(file: Path) -> list[tuple]:
    try:
        workbook = fastexcel.read_excel(file.read_bytes())
        if workbook.sheet_names != [SHEET]:
            raise PilotError('workbook must contain only the synthetic Arizona sheet')
        table = workbook.load_sheet(
            SHEET, header_row=None, schema_sample_rows=None, dtype_coercion='strict',
        ).to_polars()
        rows = table.rows()
    except fastexcel.FastExcelError as error:
        raise PilotError('synthetic workbook requires readable text cells') from error
    if not rows or rows[0] != HEADER:
        raise PilotError('workbook header differs from the synthetic layout')
    return rows[1:]


def _project(file: Path, receipt: dict) -> Snapshot:
    delivered = _read_rows(file)
    if len(delivered) != receipt['expected_rows']:
        raise PilotError('workbook row count differs from the synthetic receipt')
    rows, entries = [], []
    for number, cells in enumerate(delivered, 2):
        firm_id, name, street, city, state, text, status, code, edition, certifier, title = (
            value or '' for value in cells
        )
        if status != 'Active DBE':
            continue
        locator = f"{receipt['snapshot_id']}:{number}"
        code = code.strip()
        rows.append(Row(locator, text, name, (street, city, state), firm_id.strip() or None, code))
        if code:
            native = code if re.fullmatch(r'[0-9]{2,6}', code) else None
            entries.append(Entry(
                locator, 1, cells[7], 'naics' if native else 'malformed', native,
                title or None, int(edition) if edition in VINTAGES else None,
                certifier.strip() or None, f'{SHEET}:{number}:H–K',
            ))
    return Snapshot(rows, entries, receipt)


def _publish_snapshot(
    stage: Path, final: Path, ledger: Path, record: manifest.ManifestEntry,
) -> None:
    descriptor = os.open(ledger.parent, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=ledger.parent, prefix='.fixture-ledger-') as scratch:
            staged_ledger = Path(scratch) / ledger.name
            if ledger.exists():
                shutil.copyfile(ledger, staged_ledger)
            manifest.append_entries(staged_ledger, [record])
            stage.rename(final)
            try:
                staged_ledger.replace(ledger)
            except OSError:
                final.rename(stage)
                raise
    finally:
        os.close(descriptor)


def import_snapshot(data_dir: Path, snapshot_id: str, intake_file: Path) -> str:
    supplied = json.loads(intake_file.read_text(encoding='utf-8'))
    _check_contract(supplied)
    workbook = supplied['directory']
    final, stage = target_io.stage(data_dir / RAW_ROOT, snapshot_id, data_dir)
    stage.chmod(0o700)
    try:
        local_file = stage / 'directory.xlsx'
        with Path(workbook['path']).open('rb') as source, local_file.open('xb') as copy:
            shutil.copyfileobj(source, copy)
        record = manifest.describe_file(
            local_file, data_dir / 'raw',
            retrieved_at=datetime.fromisoformat(supplied['created_at']),
            client='synthetic-import', client_version=LAYOUT, collection=LAYOUT,
        )
        if (record.sha256, record.size) != (workbook['sha256'], workbook['size']):
            raise PilotError('synthetic workbook differs from the intake pin')
        record = replace(record, path=f'dbe-qualification/{snapshot_id}/directory.xlsx')
        receipt = {
            'scope': 'synthetic',
            'layout': LAYOUT,
            'snapshot_id': snapshot_id,
            'expected_rows': supplied['expected_rows'],
            'source_rows': supplied['expected_rows'],
            'permissions': supplied['permissions'],
            'directory': asdict(record),
        }
        snapshot = _project(local_file, receipt)
        receipt.update(row_count=len(snapshot.rows), entry_count=len(snapshot.entries))
        manifest_path = target_io.relative_file(data_dir, 'raw/manifest.jsonl')
        target_io.write_json(stage / 'snapshot.json', receipt)
        _publish_snapshot(stage, final, manifest_path, record)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return manifest.sha256_file(final / 'snapshot.json')


def load_snapshot(data_dir: Path, snapshot_id: str, snapshot_sha256: str) -> Snapshot:
    directory = target_io.relative_file(data_dir, f'{RAW_ROOT}/{snapshot_id}')
    receipt = read_pinned_json(
        target_io.relative_file(directory, 'snapshot.json'), snapshot_sha256, 'snapshot',
    )
    _check_contract(receipt)
    record = receipt['directory']
    if (receipt['snapshot_id'], receipt['scope'], record['path']) != (
        snapshot_id, 'synthetic', f'dbe-qualification/{snapshot_id}/directory.xlsx',
    ):
        raise PilotError('synthetic snapshot identity differs')
    target_io.verify_raw(data_dir, [record])
    snapshot = _project(directory / 'directory.xlsx', receipt)
    expected_counts = receipt['row_count'], receipt['entry_count']
    if (len(snapshot.rows), len(snapshot.entries)) != expected_counts:
        raise PilotError('synthetic snapshot counts differ')
    return snapshot
