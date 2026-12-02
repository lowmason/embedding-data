'''Selection bounds, source lineage and the offline earnings receipt.'''

import json
from copy import deepcopy

import polars as pl
import pytest
from worker_profile_fixtures import PAGES, ProfileFixture, acquire_fixture, seed_profiles

from embedding_data import manifest, target_io
from embedding_data import worker_profile_inputs as inputs
from embedding_data import worker_profile_references as references
from embedding_data.acs_wage_inputs import read_json

@pytest.fixture
def fixture(tmp_path) -> ProfileFixture:
    return seed_profiles(tmp_path)


def test_pin_precedes_member_read(fixture):
    selection = deepcopy(fixture.cps)
    selection['earnings']['sha256'] = '0' * 64
    (fixture.dirs['codes'] / 'inputs.json').write_bytes(b'{')
    with pytest.raises(inputs.InputError) as error:
        inputs.select_inputs(fixture.root, 'cps', selection)
    assert error.value.reason == 'input_pin'


@pytest.mark.parametrize(('key', 'fields'), [
    ('acs_staffing', ('mapping', 'run_id')),
    ('acs_staffing', ('mapping_provenance', 'outputs_sha256')),
    ('acs_staffing', ('selected_upstreams', 'request', 'geography_run')),
    ('cps_units', ('upstream', 'stage7_run', 'outputs_sha256')),
    ('cps_units', ('upstream', 'stage8_mapping_run', 'run_id')),
    ('cps_units', ('upstream', 'stage8_receipt', 'receipt_sha256')),
    ('mapping', ('selected_upstreams', 'provenance', 'codes', 'outputs_sha256')),
])
def test_repinned_child_refuses_another_parent(fixture, key, fields):
    file = fixture.dirs[key] / 'inputs.json'
    record = read_json(file)
    cursor = record
    for field in fields[:-1]:
        cursor = cursor[field]
    cursor[fields[-1]] = 'e' * 64
    target_io.write_json(file, record)
    fixture.repin(key, file.name)
    bundle = 'acs' if key == 'mapping' else 'cps'
    with pytest.raises(inputs.InputError) as error:
        inputs.select_inputs(fixture.root, bundle, getattr(fixture, bundle))
    assert error.value.reason == 'input_lineage'


def test_selected_scope_and_samples(fixture, monkeypatch):
    def forbid_client(*args, **kwargs):
        pytest.fail('offline selection tried to construct a public-page client')

    monkeypatch.setattr(references.cps_flow_references, 'make_client', forbid_client)
    acs_selection = fixture.acs
    assert 'acs_staffing' not in acs_selection
    assert not (fixture.root / 'derived/acs/worker-profiles').exists()
    sibling = fixture.dirs['acs_staffing'] / 'eligibility_diagnostics.parquet'
    sibling.unlink()
    for bundle in ('acs', 'cps'):
        selected = inputs.select_inputs(fixture.root, bundle, getattr(fixture, bundle))
        selected.verify()
        assert selected.provenance['selection'] == getattr(fixture, bundle)
        for profile, delivery in selected.deliveries.items():
            assert selected.samples[profile] == tuple(read_json(delivery.extract)['samples'])
            assert delivery.csv_gz.is_file() and delivery.xml.is_file()
            assert delivery.parquet.is_file()
        assert {'code_paths', 'soc_nodes', 'naics_nodes'} <= selected.members.keys()
        if bundle == 'cps':
            assert len(selected.samples['cps/monthly']) == 20
            assert {'targets_observed', 'target_units', 'target_support',
                    'replicate_estimates', 'acs_staffing_report', 'cps_category_units',
                    'geography_nodes'} <= selected.members.keys()
        else:
            assert {'acs_code_lookup', 'acs_core_canonical'} <= selected.members.keys()


@pytest.mark.parametrize('damage', ['xml', 'parquet', 'size', 'order', 'parity', 'definition'])
def test_damaged_input_refuses(fixture, damage):
    selected = inputs.select_inputs(fixture.root, 'acs', fixture.acs)
    delivery = selected.deliveries['acs/core']
    if damage == 'xml':
        with delivery.xml.open('ab') as output:
            output.write(b' ')
    elif damage == 'parquet':
        delivery.parquet.unlink()
    elif damage in {'size', 'order'}:
        file = fixture.dirs['mapping'] / 'outputs.json'
        inventory = read_json(file)
        record = inventory['acs_code_lookup.parquet']
        if damage == 'size':
            record['size'] += 1
        else:
            record['columns'].reverse()
        target_io.write_json(file, inventory)
        fixture.acs['mapping']['sha256'] = manifest.sha256_file(file)
    elif damage == 'definition':
        file = fixture.dirs['ipums'] / 'inputs.json'
        record = read_json(file)
        record['deliveries']['acs/core']['definition']['samples'].clear()
        target_io.write_json(file, record)
        fixture.repin('ipums', file.name)
    else:
        file = fixture.dirs['ipums'] / 'conversion_parity.parquet'
        pl.read_parquet(file).with_columns(values_equal=pl.lit(False)).write_parquet(file)
        fixture.repin('ipums', file.name)
    with pytest.raises(inputs.InputError) as error:
        if damage in {'xml', 'parquet'}:
            selected.verify()
        else:
            inputs.select_inputs(fixture.root, 'acs', fixture.acs)
    assert error.value.reason == 'input_member'


@pytest.mark.parametrize('change', ['extra', 'missing', 'escape', 'bad_pin', 'symlink'])
def test_unsafe_or_misshapen_selection(fixture, change):
    selection = deepcopy(fixture.acs)
    if change == 'extra':
        selection['acs_staffing'] = fixture.cps['acs_staffing']
    elif change == 'missing':
        selection.pop('codes')
    elif change == 'escape':
        selection['codes']['id'] = '../other'
    elif change == 'bad_pin':
        selection['codes']['sha256'] = 'x' * 64
    else:
        directory = fixture.dirs['codes']
        alias = directory.with_name('alias')
        alias.symlink_to(directory)
        selection['codes']['id'] = alias.name
    with pytest.raises(inputs.InputError):
        inputs.select_inputs(fixture.root, 'acs', selection)


def test_acquire_and_verify_earnings(tmp_path):
    pin, requests = acquire_fixture(tmp_path, 'snapshot')
    assert requests == list(PAGES)
    receipt = references.verify(tmp_path, 'snapshot', pin)
    assert set(receipt['originals']) == set(references.REGISTRY)
    for kind, original in receipt['originals'].items():
        assert original['rules'] and all(rule['locator'] for rule in original['rules'])
        citation = original['citation']
        file = tmp_path / 'raw' / citation['path']
        assert (citation['sha256'], citation['size']) == (
            manifest.sha256_file(file), file.stat().st_size)
        assert citation['source_url'] in PAGES and citation['retrieved_at']
        assert file.read_bytes() == PAGES[citation['source_url']]
    assert acquire_fixture(tmp_path, 'snapshot') == (pin, [])
    file.write_bytes(b'changed')
    with pytest.raises(ValueError):
        references.verify(tmp_path, 'snapshot', pin)


@pytest.mark.parametrize('url', list(PAGES))
def test_documentary_discrepancy_leaves_incomplete_snapshot(tmp_path, url):
    with pytest.raises(ValueError):
        acquire_fixture(tmp_path, 'snapshot', {url: b'<title>HOURWAGE2</title>'})
    parent = tmp_path / references.SNAPSHOT_ROOT
    assert (parent / 'snapshot.part').is_dir()
    assert not (parent / 'snapshot').exists()
    with pytest.raises(ValueError):
        references.verify(tmp_path, 'snapshot', '0' * 64)


def test_incomplete_receipt_refuses_even_with_its_pin(tmp_path):
    acquire_fixture(tmp_path, 'snapshot')
    file = tmp_path / references.SNAPSHOT_ROOT / 'snapshot' / 'receipt.json'
    receipt = read_json(file)
    receipt['originals'].pop('hourwage2')
    target_io.write_json(file, receipt)
    # Re-sign the fixture's receipt in BOTH places so the semantic completeness check is tested.
    log = tmp_path / 'raw/manifest.jsonl'
    entries = [json.loads(line) for line in log.read_text().splitlines()]
    for entry in entries:
        if entry['path'] == file.relative_to(log.parent).as_posix():
            entry.update(target_io.file_record(file))
    log.write_text(''.join(json.dumps(entry) + '\n' for entry in entries))
    with pytest.raises(ValueError, match='receipt contents'):
        references.verify(tmp_path, 'snapshot', manifest.sha256_file(file))



def test_undelivered_month_refuses_even_when_manifest_and_definition_agree(fixture):
    from embedding_data import ipums_ddi

    file = fixture.dirs['ipums'] / 'inputs.json'
    inputs_record = read_json(file)
    delivery = inputs_record['deliveries']['cps/monthly']
    raw = fixture.root / 'raw'
    manifest_file = raw / 'manifest.jsonl'
    records = [json.loads(line) for line in manifest_file.read_text().splitlines()]
    for entry in delivery['raw_citations']:
        entry['samples'][0] = 'cps2025_10b'
        if entry['path'].endswith('extract.json'):
            definition_file = raw / entry['path']
            definition = read_json(definition_file)
            definition['samples'] = dict.fromkeys(entry['samples'], {})
            definition_file.write_text(json.dumps(definition))
            entry.update(target_io.file_record(definition_file))
            delivery['definition'] = ipums_ddi.read_definition(definition_file)
        next(record for record in records if record['path'] == entry['path']).update(entry)
    manifest_file.write_text(''.join(json.dumps(record) + '\n' for record in records))
    target_io.write_json(file, inputs_record)
    fixture.repin('ipums', file.name)
    with pytest.raises(inputs.InputError) as error:
        inputs.select_inputs(fixture.root, 'cps', fixture.cps)
    assert error.value.reason == 'input_member'


def test_wrong_hourly_niu_cannot_match_suffix_of_weekly_niu(tmp_path):
    url = 'https://cps.ipums.org/cps-action/variables/hourwage2'
    wrong = PAGES[url].replace(b'999.99', b'999999.99')
    with pytest.raises(ValueError, match='interpretation'):
        acquire_fixture(tmp_path, 'snapshot', {url: wrong})


@pytest.mark.parametrize('change', ['different_children', 'tampered_parent', 'production_child'])
def test_cps_requires_the_authenticated_common_mapping_parent(fixture, change):
    selected = inputs.select_inputs(fixture.root, 'cps', fixture.cps)
    parent = fixture.dirs['mapping']
    assert selected.provenance['mapping_parent'] == {
        'run_id': parent.name, 'outputs_sha256': manifest.sha256_file(parent / 'outputs.json')}
    if change == 'tampered_parent':
        (parent / 'outputs.json').write_text('{}')
    elif change == 'different_children':
        file = fixture.dirs['cps_units'] / 'inputs.json'
        record = read_json(file)
        record['upstream']['stage8_mapping_run']['outputs_sha256'] = 'a' * 64
        target_io.write_json(file, record)
        fixture.repin('cps_units', file.name)
    else:
        key = 'cps_units'
        directory = fixture.dirs[key]
        production = directory.with_name('stage11_cps_job_flows_20261124_r1')
        directory.rename(production)
        fixture.cps[key]['id'] = production.name
        fixture.dirs[key] = production
        file = production / 'inputs.json'
        record = read_json(file)
        record['run_id'] = production.name
        target_io.write_json(file, record)
        fixture.repin(key, file.name)
    with pytest.raises(inputs.InputError) as error:
        inputs.select_inputs(fixture.root, 'cps', fixture.cps)
    assert error.value.reason == 'input_lineage'
