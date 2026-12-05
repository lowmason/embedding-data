import csv
import json
import subprocess
import sys

import pytest

from embedding_data import dbe_pilot_source as source
from embedding_data.manifest import sha256_file

FIELDS = (
    'Company Name',
    'Business Description',
    'Street Address',
    'City',
    'State',
    'Commodity Code(s)',
)
ROLE_NAMES = ('directory', 'schema', 'dictionary', 'terms', 'code_namespaces')


def make_intake(tmp_path, rows=(), *, expected=None, header=FIELDS):
    originals = tmp_path / 'originals'
    originals.mkdir()
    files = {
        role: originals / name
        for role, name in zip(
            ROLE_NAMES,
            ('directory.csv', 'schema.json', 'dictionary.pdf', 'terms.pdf', 'codes.json'),
            strict=True,
        )
    }
    with files['directory'].open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)
    files['schema'].write_text(
        json.dumps(
            [
                {'name': name, 'fieldName': field}
                for name, field in zip(
                    FIELDS,
                    (
                        'company_name',
                        'business_description',
                        'street_address',
                        'city',
                        'state',
                        'commodity_codes',
                    ),
                    strict=True,
                )
            ]
        )
    )
    files['dictionary'].write_bytes(b'fixture dictionary')
    files['terms'].write_bytes(b'fixture terms')
    files['code_namespaces'].write_text(
        json.dumps(
            {
                'naics': ['484230', '484110', '72231', '541330'],
                'ny_work': ['050C', '830'],
            }
        )
    )
    payload = {
        'product': 'pfeu-dsx6',
        'scope': 'all_rows',
        'expected_rows': expected if expected is not None else len(rows),
        'artifacts': {
            role: {
                'path': str(path),
                'source_url': f'https://example.org/{path.name}',
                'retrieved_at': '2026-12-05T12:00:00Z',
                'reference_date': None,
                'date_reason': 'fixture',
                'sha256': sha256_file(path),
                'size': path.stat().st_size,
            }
            for role, path in files.items()
        },
        'permissions': [
            {
                'action': action,
                'fields': ['*'],
                'status': 'supported'
                if action in ('acquire', 'retain', 'annotate')
                else 'unresolved',
                'evidence': 'terms fixture',
                'attribution': 'NY Open Data',
            }
            for action in (
                'acquire',
                'retain',
                'annotate',
                'publish_aggregates',
                'fit',
                'redistribute',
            )
        ],
    }
    intake = tmp_path / 'intake.json'
    intake.write_text(json.dumps(payload))
    return intake


def run_cli(*args):
    return subprocess.run(
        [sys.executable, '-m', 'embedding_data.dbe_pilot', *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_import_preserves_multiline_and_mixed_entries(tmp_path):
    intake = make_intake(
        tmp_path,
        [
            (
                'A',
                'Long-distance freight, refrigerated\nPrimary work.',
                '2 Main St',
                'Albany',
                'NY',
                '484230 - Refrigerated freight; 050C - Construction; XYZ - Other',
            ),
            ('B', '', '3 Main St', 'Boston', 'MA', ''),
        ],
    )
    root = tmp_path / 'data'
    result = run_cli('import-snapshot', 'test-snapshot', '--data-dir', root, '--intake', intake)
    assert result.returncode == 0, result.stderr
    pin = result.stdout.strip().removeprefix('snapshot_sha256=')
    snapshot = source.load_snapshot(root, 'test-snapshot', pin)
    assert [row.row_id for row in snapshot.rows] == ['test-snapshot:1', 'test-snapshot:2']
    assert snapshot.rows[0].description == 'Long-distance freight, refrigerated\nPrimary work.'
    assert [(e.kind, e.native_code) for e in snapshot.entries] == [
        ('naics', '484230'),
        ('ny_work', '050C'),
        ('unrecognized', None),
    ]
    assert snapshot.entries[0].native_edition is None
    assert snapshot.receipt['permissions'][3]['status'] == 'unresolved'
    raw = root / 'raw/ny_dbe/test-snapshot/directory.csv'
    assert raw.read_bytes() == (tmp_path / 'originals/directory.csv').read_bytes()
    raw.write_bytes(b'changed')
    with pytest.raises(ValueError, match='snapshot inventory'):
        source.load_snapshot(root, 'test-snapshot', pin)


@pytest.mark.parametrize('defect', ['duplicate', 'drift', 'truncated', 'row_count', 'retain'])
def test_bad_intake_is_unpublished(tmp_path, defect):
    header = {'duplicate': (*FIELDS, FIELDS[0]), 'drift': (*FIELDS[:-1], 'Codes')}.get(
        defect,
        FIELDS,
    )
    intake = make_intake(tmp_path, expected=1 if defect == 'row_count' else None, header=header)
    payload = json.loads(intake.read_text())
    if defect == 'retain':
        payload['permissions'][1]['status'] = 'unresolved'
    if defect == 'truncated':
        record = payload['artifacts']['directory']
        directory = tmp_path / 'originals/directory.csv'
        with directory.open('ab') as stream:
            stream.write(b'"unfinished')
        record.update(sha256=sha256_file(directory), size=directory.stat().st_size)
    intake.write_text(json.dumps(payload))
    root = tmp_path / 'data'
    result = run_cli('import-snapshot', 'snapshot', '--data-dir', root, '--intake', intake)
    assert result.returncode == 2
    assert result.stderr.startswith('DBE pilot import-snapshot refused:')
    assert not (root / 'raw/ny_dbe/snapshot/snapshot.json').exists()


def test_empty_valid_snapshot_is_readable(tmp_path):
    intake = make_intake(tmp_path)
    root = tmp_path / 'data'
    pin = source.import_snapshot(root, 'empty', intake)
    snapshot = source.load_snapshot(root, 'empty', pin)
    assert snapshot.rows == []
    assert snapshot.entries == []
