'''Authentication boundaries for Stage 13 selections.'''

import pytest

from embedding_data import manifest, target_io
from embedding_data import stage13_inputs as inputs

def fixture_run(root, monkeypatch, identity='fixture'):
    directory = root / 'derived/ipums/verification/fixture'
    directory.mkdir(parents=True)
    target_io.write_json(directory / 'inputs.json', {
        'run_id': identity, 'format_version': 'ipums-verification-v1'})
    inventory = target_io.inventory(directory, ['inputs.json'])
    target_io.write_json(directory / 'outputs.json', inventory)
    record = {'id': 'fixture', 'sha256': manifest.sha256_file(directory / 'outputs.json')}
    monkeypatch.setitem(inputs.APPROVED, 'ipums', ('fixture', record['sha256']))
    return directory, record


def test_detached_pin_precedes_parse(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path, monkeypatch)
    (directory / 'outputs.json').write_bytes(b'{')
    monkeypatch.setattr(inputs, '_object', lambda *_: pytest.fail('parsed before pin'))
    with pytest.raises(ValueError, match='pin'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_member_hash_precedes_parquet_metadata(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path, monkeypatch)
    (directory / 'table.parquet').write_bytes(b'bad')
    inventory = inputs.read_json(directory / 'outputs.json')
    inventory['table.parquet'] = {'size': 3, 'sha256': '0' * 64}
    target_io.write_json(directory / 'outputs.json', inventory)
    record['sha256'] = manifest.sha256_file(directory / 'outputs.json')
    monkeypatch.setitem(inputs.APPROVED, 'ipums', ('fixture', record['sha256']))
    monkeypatch.setattr(inputs, '_metadata', lambda *_: pytest.fail('parsed before hash'))
    with pytest.raises(ValueError, match='hash'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_wrong_run_or_parent_rejected(tmp_path, monkeypatch):
    _, record = fixture_run(tmp_path, monkeypatch, 'other')
    with pytest.raises(ValueError, match='identity'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_late_change_refused(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path, monkeypatch)
    run = inputs.open_run(tmp_path, 'ipums', record, members=None)
    (directory / 'inputs.json').write_bytes(b'{}')
    with pytest.raises(ValueError, match='hash'):
        run.recheck()


def test_duplicate_selection(tmp_path):
    path = tmp_path / 'selection.json'
    path.write_text('{"runs":{},"runs":{}}')
    with pytest.raises(ValueError, match='duplicate'):
        inputs.load_selection(path)


def test_symlink_refused(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path, monkeypatch)
    original = directory / 'inputs.json'
    target = tmp_path / 'target'
    original.rename(target)
    original.symlink_to(target)
    with pytest.raises(ValueError):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


def test_stage12_full_bundle_even_with_empty_subset(tmp_path, monkeypatch):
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
    monkeypatch.setitem(inputs.APPROVED, 'acs_profiles', ('fixture', record['sha256']))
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
        record = fixture.cps[alias]
        monkeypatch.setitem(inputs.APPROVED, key, (record['id'], record['sha256']))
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
    original_hash = inputs._bytes
    def guard(path, expected):
        assert path != csv, 'unconsumed CSV body read'
        return original_hash(path, expected)
    monkeypatch.setattr(inputs, '_bytes', guard)
    metadata = inputs.open_delivery(fixture.root, ipums, 'acs/core', data_members=False)
    assert metadata.samples == tuple(data.definition['samples'])
    assert metadata.csv_gz is None and metadata.parquet is None
    data.xml.write_bytes(b'bad')
    with pytest.raises(ValueError, match='hash'):
        inputs.open_delivery(fixture.root, ipums, 'acs/core', data_members=False)


def test_changed_inputs_between_hash_and_parse(tmp_path, monkeypatch):
    directory, record = fixture_run(tmp_path, monkeypatch)
    filename = directory / 'inputs.json'
    original = inputs._bytes
    def change_after_authentication(path, expected):
        identity = original(path, expected)
        if path == filename:
            path.write_bytes(b'{')
        return identity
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
    with pytest.raises(ValueError, match='unapproved production'):
        inputs.load_selection(path)


def test_unapproved_selection_and_run(tmp_path, monkeypatch):
    approved = inputs.APPROVED['ipums']
    _, record = fixture_run(tmp_path, monkeypatch)
    monkeypatch.setitem(inputs.APPROVED, 'ipums', approved)
    path = tmp_path / 'selection.json'
    target_io.write_json(path, {'schema_version': 'stage13-selection-v1',
                                'runs': dict.fromkeys(inputs.ROOTS, record)})
    with pytest.raises(ValueError, match='selection'):
        inputs.load_selection(path)
    with pytest.raises(ValueError, match='unaccepted publication'):
        inputs.open_run(tmp_path, 'ipums', record, members=None)


@pytest.mark.parametrize('source', ['run', 'delivery'])
def test_same_shape_parquet_replacement_refused(tmp_path, monkeypatch, source):
    import polars as pl
    from worker_profile_fixtures import seed_profiles

    fixture = seed_profiles(tmp_path)
    record = fixture.cps['ipums']
    monkeypatch.setitem(inputs.APPROVED, 'ipums', (record['id'], record['sha256']))
    run = inputs.open_run(fixture.root, 'ipums', record, members=frozenset())
    if source == 'run':
        name = 'sample_counts.parquet'
        file = fixture.dirs['ipums'] / name
        def open_source():
            inputs.open_run(fixture.root, 'ipums', record, members=frozenset({name}))
    else:
        file = fixture.root / run.inputs['deliveries']['acs/core']['parquet']
        def open_source():
            inputs.open_delivery(fixture.root, run, 'acs/core', data_members=True)

    changed = tmp_path / 'changed.parquet'
    frame = pl.read_parquet(file)
    frame.write_parquet(changed, compression='uncompressed', statistics=False)
    assert manifest.sha256_file(changed) != manifest.sha256_file(file)
    original = inputs._metadata
    def replace_before_parse(arg):
        changed.replace(file)
        return original(arg)
    monkeypatch.setattr(inputs, '_metadata', replace_before_parse)
    with pytest.raises(ValueError, match='changed'):
        open_source()


@pytest.mark.parametrize('boundary', ['selection', 'inventory', 'member',
                                      'identity_json', 'parquet_reopen'])
def test_fifo_refused_without_waiting(tmp_path, monkeypatch, boundary):
    import os
    import signal

    import polars as pl

    directory, record = fixture_run(tmp_path, monkeypatch)
    member = directory / 'inputs.json'
    def replace_with_fifo(path):
        path.unlink()
        os.mkfifo(path)
    if boundary in ('selection', 'inventory'):
        replace_with_fifo(directory / 'outputs.json')
    elif boundary == 'member':
        replace_with_fifo(member)
    else:
        if boundary == 'parquet_reopen':
            member = directory / 'a.parquet'
            pl.DataFrame({'a': [1]}).write_parquet(member)
            inventory = target_io.inventory(directory, ['inputs.json', member.name])
            target_io.write_json(directory / 'outputs.json', inventory)
            record['sha256'] = manifest.sha256_file(directory / 'outputs.json')
            monkeypatch.setitem(inputs.APPROVED, 'ipums', ('fixture', record['sha256']))
        original = inputs._bytes
        def swap_after_hash(path, expected):
            identity = original(path, expected)
            if path == member:
                replace_with_fifo(path)
            return identity
        monkeypatch.setattr(inputs, '_bytes', swap_after_hash)

    def hung(*_):
        pytest.fail('FIFO open blocked')
    old = signal.signal(signal.SIGALRM, hung)
    signal.setitimer(signal.ITIMER_REAL, 0.25)
    try:
        with pytest.raises(ValueError, match='regular'):
            if boundary == 'selection':
                inputs.load_selection(directory / 'outputs.json')
            else:
                inputs.open_run(tmp_path, 'ipums', record, members=frozenset({member.name}))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)
