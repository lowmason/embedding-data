'''Authentication boundaries for Stage 13 selections.'''

import pytest

from embedding_data import manifest, target_io
from embedding_data import stage13_inputs as inputs

def fixture_run(root, identity='fixture'):
    directory = root / 'derived/ipums/verification/fixture'
    directory.mkdir(parents=True)
    target_io.write_json(directory / 'inputs.json', {
        'run_id': identity, 'format_version': 'ipums-verification-v1'})
    inventory = target_io.inventory(directory, ['inputs.json'])
    target_io.write_json(directory / 'outputs.json', inventory)
    return directory, {'id': 'fixture', 'sha256': manifest.sha256_file(directory / 'outputs.json')}


def test_detached_pin_precedes_parse(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path)
    (directory / 'outputs.json').write_bytes(b'{')
    monkeypatch.setattr(inputs, '_object', lambda *_: pytest.fail('parsed before pin'))
    with pytest.raises(ValueError, match='pin'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_member_hash_precedes_parquet_metadata(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path)
    (directory / 'table.parquet').write_bytes(b'bad')
    inventory = inputs.read_json(directory / 'outputs.json')
    inventory['table.parquet'] = {'size': 3, 'sha256': '0' * 64}
    target_io.write_json(directory / 'outputs.json', inventory)
    record['sha256'] = manifest.sha256_file(directory / 'outputs.json')
    monkeypatch.setattr(inputs, '_metadata', lambda *_: pytest.fail('parsed before hash'))
    with pytest.raises(ValueError, match='hash'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_wrong_run_or_parent_rejected(tmp_path):
    _, record = fixture_run(tmp_path, 'other')
    with pytest.raises(ValueError, match='identity'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_late_change_refused(tmp_path):
    directory, record = fixture_run(tmp_path)
    run = inputs.open_run(tmp_path, 'ipums', record, members=None)
    (directory / 'inputs.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='hash'):
        run.recheck()


def test_duplicate_selection(tmp_path):
    path = tmp_path / 'selection.json'
    path.write_text('{"runs":{},"runs":{}}')
    with pytest.raises(ValueError, match='duplicate'):
        inputs.load_selection(path)


def test_symlink_refused(tmp_path):
    directory, record = fixture_run(tmp_path)
    original = directory / 'inputs.json'
    target = tmp_path / 'target'
    original.rename(target)
    original.symlink_to(target)
    with pytest.raises(ValueError):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_stage12_full_bundle_even_with_empty_subset(tmp_path):
    import polars as pl

    from embedding_data import worker_profile_contract as profiles

    directory = tmp_path / 'derived/acs/worker-profiles/fixture'
    directory.mkdir(parents=True)
    identity = {'contract': profiles.VERSION, 'bundle': 'acs'}
    target_io.write_json(directory / 'inputs.json', dict(run_id='fixture', **identity))
    target_io.write_json(directory / 'report.json', identity)
    for table in profiles.tables('acs'):
        pl.DataFrame(schema=profiles.SCHEMAS[table]).write_parquet(directory / f'{table}.parquet')
    records = target_io.inventory(directory, [p.name for p in directory.iterdir()])
    target_io.write_json(directory / 'outputs.json', records)
    record = dict(id='fixture', sha256=manifest.sha256_file(directory / 'outputs.json'))
    run = inputs.open_run(tmp_path, 'acs_profiles', record, members=frozenset())
    assert set(run.members) == set(records)
    extra = directory / 'empty'
    extra.mkdir()
    with pytest.raises(ValueError, match='extra'):
        run.recheck()
    extra.rmdir()
    (directory / 'extra.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='extra'):
        run.recheck()


def test_explicit_parent_link_and_delivery_modes(tmp_path, monkeypatch):
    from worker_profile_fixtures import seed_profiles

    fixture = seed_profiles(tmp_path)
    def opened(key, alias):
        return inputs.open_run(fixture.root, key, fixture.cps[alias], members=frozenset())

    ipums = opened('ipums', 'ipums')
    child = opened('acs_r5', 'acs_staffing')
    runs = {'acs_r5': child, 'ipums': ipums}
    inputs.validate_lineage(runs)
    child.inputs['selected_upstreams']['request']['ipums_run'] = 'different'
    with pytest.raises(ValueError, match='parent identity'):
        inputs.validate_lineage(runs)

    data = inputs.open_delivery(fixture.root, ipums, 'acs/core', data_members=True)
    assert data.csv_gz.is_file() and data.parquet.is_file()
    csv = data.csv_gz
    original_hash = manifest.sha256_file
    def guard(path):
        assert path != csv, 'unconsumed CSV body read'
        return original_hash(path)
    monkeypatch.setattr(manifest, 'sha256_file', guard)
    metadata = inputs.open_delivery(fixture.root, ipums, 'acs/core', data_members=False)
    assert metadata.samples == tuple(data.definition['samples'])
    assert metadata.csv_gz is None and metadata.parquet is None
    data.xml.write_bytes(b'bad')
    with pytest.raises(ValueError, match='hash'):
        inputs.open_delivery(fixture.root, ipums, 'acs/core', data_members=False)


def test_changed_inputs_between_hash_and_parse(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path)
    filename = directory / 'inputs.json'
    original = inputs._bytes
    def change_after_authentication(path, expected):
        original(path, expected)
        if path == filename:
            path.write_bytes(b'{')
    monkeypatch.setattr(inputs, '_bytes', change_after_authentication)
    with pytest.raises(ValueError, match='hash'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_selection_pins(tmp_path):
    path = tmp_path / 'selection.json'
    runs = {k: dict(id=v[0], sha256=v[1]) for k, v in inputs.APPROVED.items()}
    selection = {'schema_version': 'stage13-selection-v1', 'runs': runs}
    target_io.write_json(path, selection)
    assert inputs.load_selection(path) == selection
    runs['acs_profiles']['sha256'] = 'f' * 64
    target_io.write_json(path, selection)
    with pytest.raises(ValueError, match='mixed production'):
        inputs.load_selection(path)
