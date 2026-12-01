'''Authentication stops at the five admitted aggregate files.'''

import json
import os
import shutil
from dataclasses import replace
from pathlib import Path

import polars as pl
import pytest
from geography_flow_fixtures import write_evidence

from embedding_data import geography_flow_evidence as evidence
from embedding_data import target_io
from embedding_data.manifest import sha256_file

NAMES = {
    'report.json', 'targets_observed.parquet', 'target_support.parquet',
    'target_units.parquet', 'replicate_estimates.parquet',
}
REPLICATES = 'replicate_estimates.parquet'
WRONG_PIN = 'a' * 64


@pytest.fixture
def bundle(tmp_path):
    selection = write_evidence(tmp_path)
    directory = selection.data_root / 'derived/acs/targets' / selection.run_id
    return selection, directory


def record_access(monkeypatch):
    opened = []
    original_open = Path.open

    def tracking_open(path, *args, **kwargs):
        opened.append(path.name)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', tracking_open)
    for name in ('scan_parquet', 'read_parquet', 'read_parquet_schema'):
        monkeypatch.setattr(pl, name, lambda *a, **kw: pytest.fail('Parquet parser invoked'))
    return opened


def test_inventory_precedes_parsers(bundle, monkeypatch):
    selection, _ = bundle
    opened = record_access(monkeypatch)
    monkeypatch.setattr(json, 'loads', lambda *a, **kw: pytest.fail('JSON parser invoked'))
    with pytest.raises(evidence.FlowRefused, match='^detached_pin$'):
        evidence.authenticate_evidence(replace(selection, outputs_sha256=WRONG_PIN))
    assert opened == ['outputs.json']


def test_only_allowlisted_members_open(bundle, monkeypatch):
    selection, directory = bundle
    manifest = directory / 'outputs.json'
    inventory = json.loads(manifest.read_bytes())
    inventory['targets_canonical.parquet'] = inventory['targets_observed.parquet']
    target_io.write_json(manifest, inventory)
    selection = replace(selection, outputs_sha256=sha256_file(manifest))
    opened = record_access(monkeypatch)
    result = evidence.authenticate_evidence(selection)
    assert result.run_id == selection.run_id
    assert set(opened) - {'outputs.json'} == NAMES
    assert set(result.files.records) == set(evidence.REQUIRED_MEMBERS) == NAMES
    assert result.files.paths == {name: directory / name for name in NAMES}


@pytest.mark.parametrize(('change', 'reason'), [
    ('missing', 'member_identity'), ('size', 'member_identity'), ('digest', 'member_identity'),
    ('member_pin', 'member_identity'), ('symlink', 'member_identity'), ('rows', 'inventory'),
    ('duplicate', 'inventory'), ('nonfinite', 'inventory'),
])
def test_member_authentication_refusals(bundle, change, reason):
    selection, directory = bundle
    path = directory / REPLICATES
    manifest = directory / 'outputs.json'
    if change == 'missing':
        path.unlink()
    elif change == 'size':
        path.write_bytes(path.read_bytes() + b'!')
    elif change == 'digest':
        contents = path.read_bytes()
        path.write_bytes(bytes([contents[0] ^ 1]) + contents[1:])
    elif change == 'member_pin':
        selection = replace(selection, member_pins={REPLICATES: WRONG_PIN})
    elif change == 'symlink':
        copy = path.rename(directory / 'copy')
        path.symlink_to(copy)
    elif change == 'rows':
        inventory = json.loads(manifest.read_bytes())
        inventory[REPLICATES]['rows'] = True
        target_io.write_json(manifest, inventory)
    elif change == 'duplicate':
        manifest.write_text('{"extra":1,"extra":2,' + manifest.read_text()[1:])
    elif change == 'nonfinite':
        manifest.write_text('{"extra":NaN,' + manifest.read_text()[1:])
    selection = replace(selection, outputs_sha256=sha256_file(manifest))
    with pytest.raises(evidence.FlowRefused, match=f'^{reason}$') as caught:
        evidence.authenticate_evidence(selection)
    assert caught.value.reason == reason


@pytest.mark.parametrize('name', [REPLICATES, 'outputs.json'])
def test_member_replacement_refuses(bundle, name):
    selection, directory = bundle
    files = evidence.authenticate_evidence(selection).files
    copy = directory / 'copy'
    shutil.copyfile(directory / name, copy)
    copy.replace(directory / name)
    with pytest.raises(evidence.FlowRefused, match='^member_identity$'):
        files.recheck()


@pytest.mark.parametrize('run_id', ['stage9_real', 'fixture-../bad', '/fixture-bad'])
def test_fixture_authority_precedes_filesystem(bundle, monkeypatch, run_id):
    selection, _ = bundle
    monkeypatch.setattr(Path, 'lstat', lambda *a: pytest.fail('Filesystem accessed'))
    monkeypatch.setattr(Path, 'stat', lambda *a, **kw: pytest.fail('Filesystem accessed'))
    with pytest.raises(evidence.FlowRefused, match='^admission_pending$'):
        evidence.authenticate_evidence(replace(selection, run_id=run_id))


def test_nested_prediction_inventory(tmp_path):
    directory = tmp_path.resolve()
    path = directory / 'features.parquet'
    path.write_bytes(b'fixture package bytes')
    record = {'size': path.stat().st_size, 'sha256': sha256_file(path)}
    manifest = directory / 'package.json'
    target_io.write_json(manifest, {'files': {path.name: record}, 'version': 'fixture'})
    files = evidence.authenticate_files(
        directory, manifest.name, sha256_file(manifest), (path.name,), inventory_key='files',
    )
    assert files.manifest['version'] == 'fixture'
    assert files.records == {path.name: record}
    assert files.paths == {path.name: path}
    target_io.write_json(manifest, {'files': {path.name: record, 'extra': record}})
    with pytest.raises(evidence.FlowRefused, match='^inventory$'):
        evidence.authenticate_files(
            directory, manifest.name, sha256_file(manifest), (path.name,), inventory_key='files',
        )


@pytest.mark.parametrize('name', ['../report.json', '/report.json', 'outputs.json'])
def test_invalid_requested_member_refuses(bundle, name):
    selection, directory = bundle
    with pytest.raises(evidence.FlowRefused, match='^inventory$'):
        evidence.authenticate_files(directory, 'outputs.json', selection.outputs_sha256, (name,))


def test_incorrect_inventory_size_with_matching_digest(bundle):
    selection, directory = bundle
    manifest = directory / 'outputs.json'
    inventory = json.loads(manifest.read_bytes())
    inventory[REPLICATES]['size'] += 1
    target_io.write_json(manifest, inventory)
    with pytest.raises(evidence.FlowRefused, match='^member_identity$'):
        evidence.authenticate_evidence(replace(selection, outputs_sha256=sha256_file(manifest)))


def test_duplicate_requested_member_refuses_before_open(bundle, monkeypatch):
    selection, directory = bundle
    opened = record_access(monkeypatch)
    with pytest.raises(evidence.FlowRefused, match='^inventory$'):
        evidence.authenticate_files(
            directory, 'outputs.json', selection.outputs_sha256, (REPLICATES, REPLICATES),
        )
    assert opened == []


def test_all_members_authenticated_before_member_parsing(bundle, monkeypatch):
    selection, directory = bundle
    last_member = directory / evidence.REQUIRED_MEMBERS[-1]
    with last_member.open('r+b') as handle:
        handle.write(b'!')
    manifest_text = (directory / 'outputs.json').read_text()
    original_loads = json.loads
    parsed = []

    def manifest_only(document, *args, **kwargs):
        if document not in (manifest_text, manifest_text.encode()):
            pytest.fail('Member JSON parsed before final member authentication')
        parsed.append('outputs.json')
        return original_loads(document, *args, **kwargs)

    monkeypatch.setattr(json, 'loads', manifest_only)
    record_access(monkeypatch)
    with pytest.raises(evidence.FlowRefused, match='^member_identity$'):
        evidence.authenticate_evidence(selection)
    assert parsed == ['outputs.json']


def test_in_place_member_change_refuses_on_recheck(bundle):
    selection, directory = bundle
    files = evidence.authenticate_evidence(selection).files
    path = directory / REPLICATES
    before = path.stat()
    with path.open('r+b') as handle:
        handle.write(b'!')
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
    after = path.stat()
    assert (after.st_ino, after.st_size) == (before.st_ino, before.st_size)
    assert after.st_mtime_ns > before.st_mtime_ns
    with pytest.raises(evidence.FlowRefused, match='^member_identity$'):
        files.recheck()


def test_missing_parquet_row_count_refuses(bundle):
    selection, directory = bundle
    manifest = directory / 'outputs.json'
    inventory = json.loads(manifest.read_bytes())
    del inventory[REPLICATES]['rows']
    target_io.write_json(manifest, inventory)
    with pytest.raises(evidence.FlowRefused, match='^inventory$'):
        evidence.authenticate_evidence(replace(selection, outputs_sha256=sha256_file(manifest)))
