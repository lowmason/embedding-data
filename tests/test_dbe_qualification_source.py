import json
import subprocess
import sys

import pytest
from bea_fixtures import Stored, write_workbook
from code_fixtures import write_xlsx

from embedding_data import manifest
from embedding_data.manifest import sha256_file

HEADER = [
    'Firm ID', 'Firm Name', 'Street', 'City', 'State', 'Business Description',
    'DBE Status', 'Certified NAICS', 'NAICS Edition', 'Certifier', 'Certification Title',
]
SHEET = 'Synthetic AZ UTRACS DBE'


def firm(description, *, firm_id='F1', name='Fixture Firm', street='1 Fixture Way',
         code='484230', edition='2022', title=None, status='Active DBE'):
    return [
        firm_id, name, street, 'Fixture City', 'AZ', description, status, code, edition,
        'Fixture Certifier' if code else None, title,
    ]


def intake(tmp_path, rows, *, header=None):
    workbook = tmp_path / 'directory.xlsx'
    write_xlsx(workbook, [header or HEADER, *rows], sheet=SHEET)
    inputs = tmp_path / 'intake.json'
    inputs.write_text(json.dumps({
        'layout': 'synthetic-az-utracs-v1',
        'expected_rows': len(rows),
        'created_at': '2026-12-05T12:00:00Z',
        'directory': {
            'path': str(workbook), 'sha256': sha256_file(workbook),
            'size': workbook.stat().st_size,
        },
        'permissions': [
            {'action': action, 'fields': HEADER, 'status': 'supported',
             'evidence': 'generated locally for the fixture', 'attribution': ''}
            for action in ('acquire', 'retain', 'annotate', 'publish_aggregates',
                           'fit', 'redistribute')
        ],
    }))
    return inputs


def invoke(root, command, run_id, *args):
    return subprocess.run(
        [sys.executable, '-m', 'embedding_data.dbe_qualification', command, run_id,
         '--data-dir', str(root), *map(str, args)],
        capture_output=True, text=True, check=False,
    )


def cli(root, command, run_id, *args):
    result = invoke(root, command, run_id, *args)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip().partition('=')[2]


def test_import_projected_rows(tmp_path):
    from embedding_data.dbe_qualification_source import load_snapshot

    root = tmp_path / 'data'
    text = 'Haul chilled produce\nthroughout the southwest.'
    inputs = intake(tmp_path, [
        firm(text), firm(text, edition='2017'), firm('Other', status='SBC'),
    ])
    pin = cli(root, 'import-snapshot', 'sample', '--intake', inputs)
    snapshot = load_snapshot(root, 'sample', pin)
    assert snapshot.rows[0].description == text
    assert [row.row_id for row in snapshot.rows] == ['sample:2', 'sample:3']
    assert [(entry.native_code, entry.native_edition) for entry in snapshot.entries] == [
        ('484230', 2022), ('484230', 2017),
    ]
    assert snapshot.receipt['source_rows'] == 3
    assert snapshot.receipt['scope'] == 'synthetic'


def test_import_refuses_unapproved_delivered_field(tmp_path):
    root = tmp_path / 'data'
    inputs = intake(tmp_path, [firm('Hauling')])
    payload = json.loads(inputs.read_text())
    payload['permissions'][1]['fields'].remove('Street')
    inputs.write_text(json.dumps(payload))
    result = invoke(root, 'import-snapshot', 'sample', '--intake', inputs)
    assert result.returncode == 2
    assert 'retain permission' in result.stderr
    assert not (root / 'raw/dbe-qualification/sample/snapshot.json').exists()


@pytest.mark.parametrize('header', [HEADER[::-1], [*HEADER[:-1], 'Work Type']])
def test_import_refuses_schema_drift(tmp_path, header):
    root = tmp_path / 'data'
    inputs = intake(tmp_path, [firm('Hauling', title='Fixture title')], header=header)
    result = invoke(root, 'import-snapshot', 'sample', '--intake', inputs)
    assert result.returncode == 2
    assert 'header' in result.stderr
    assert not (root / 'raw/dbe-qualification/sample').exists()


def test_load_refuses_bad_snapshot_pin(tmp_path):
    from embedding_data.dbe_qualification_source import load_snapshot

    root = tmp_path / 'data'
    inputs = intake(tmp_path, [firm('Hauling')])
    cli(root, 'import-snapshot', 'sample', '--intake', inputs)
    (root / 'raw/dbe-qualification/sample/directory.xlsx').unlink()
    with pytest.raises(ValueError, match='snapshot pin mismatch'):
        load_snapshot(root, 'sample', '0' * 64)


def test_import_refuses_production_layout(tmp_path):
    root = tmp_path / 'data'
    inputs = intake(tmp_path, [firm('Hauling')])
    setup = json.loads(inputs.read_text())
    setup['layout'] = 'az-utracs-production'
    inputs.write_text(json.dumps(setup))
    workbook = tmp_path / 'directory.xlsx'
    workbook.unlink()
    result = invoke(root, 'import-snapshot', 'sample', '--intake', inputs)
    assert result.returncode == 2
    assert 'only the synthetic Arizona layout' in result.stderr
    assert not root.exists()


def test_import_refuses_a_numeric_code_cell(tmp_path):
    root = tmp_path / 'data'
    inputs = intake(tmp_path, [firm('Hauling')])
    workbook = tmp_path / 'directory.xlsx'
    cells = firm('Hauling', code=Stored('484230.0'))
    write_workbook(workbook, {SHEET: [HEADER, cells]})
    payload = json.loads(inputs.read_text())
    payload['directory'].update(sha256=sha256_file(workbook), size=workbook.stat().st_size)
    inputs.write_text(json.dumps(payload))
    result = invoke(root, 'import-snapshot', 'sample', '--intake', inputs)
    assert result.returncode == 2
    assert 'text cells' in result.stderr
    assert not (root / 'raw/dbe-qualification/sample').exists()


@pytest.mark.parametrize('error', [OSError, KeyboardInterrupt])
def test_failed_manifest_update_is_retryable(tmp_path, monkeypatch, error):
    from embedding_data.dbe_qualification_source import import_snapshot

    root = tmp_path / 'data'
    first = intake(tmp_path, [firm('Hauling freight')])
    import_snapshot(root, 'existing', first)
    ledger = root / 'raw/dbe-qualification/existing/manifest.jsonl'
    retained = ledger.read_bytes()
    second = intake(tmp_path, [firm('Hauling chilled cargo')])

    def partial_write(staged_ledger, _records):
        with staged_ledger.open('ab') as file:
            file.write(b'partial ledger row')
        raise error('injected append failure')

    with monkeypatch.context() as scoped:
        scoped.setattr(manifest, 'append_entries', partial_write)
        with pytest.raises(error, match='injected append failure'):
            import_snapshot(root, 'retry', second)
    assert ledger.read_bytes() == retained
    assert not (root / 'raw/dbe-qualification/retry').exists()
    assert import_snapshot(root, 'retry', second)


def test_fixture_import_leaves_shared_raw_manifest_alone(tmp_path):
    root = tmp_path / 'data'
    raw = root / 'raw/manifest.jsonl'
    manifest.append_entries(raw, [
        manifest.ManifestEntry(
            'other/previous.csv', '0' * 64, 0, '2026-12-05T12:00:00Z', 'fixture', '1',
        ),
    ])
    original = raw.read_bytes()
    inputs = intake(tmp_path, [firm('Hauling chilled cargo')])
    cli(root, 'import-snapshot', 'sample', '--intake', inputs)
    assert raw.read_bytes() == original
    fixture = root / 'raw/dbe-qualification/sample'
    record = manifest.entry_for(fixture / 'manifest.jsonl', fixture / 'directory.xlsx')
    assert record.path == 'directory.xlsx'
