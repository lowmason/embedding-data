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


# Independent release identities from the approved handoff, including the genuine Stage 11
# replay built from exactly the same r7, Stage 7 and code parents as the original.
APPROVED = {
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


@pytest.mark.parametrize('key', list(APPROVED))
def test_production_selection_binds_each_approved_id_and_pin(key):
    bundle = 'acs' if key == 'mapping' else 'cps'
    selected = {k: {'id': APPROVED[k][0], 'sha256': APPROVED[k][1]}
                for k in inputs.KEYS[bundle] if k != 'earnings'}
    if bundle == 'cps':
        selected['earnings'] = {'id': 'public_snapshot', 'sha256': 'c' * 64}
    inputs.check_release_selection(selected, fixture_sources=False)
    for field in ('id', 'sha256'):
        changed = deepcopy(selected)
        changed[key][field] = 'a' * 64
        with pytest.raises(inputs.InputError) as error:
            inputs.check_release_selection(changed, fixture_sources=False)
        assert error.value.reason == 'input_lineage'
    if key == 'cps_units':
        selected[key] = {
            'id': 'stage11_cps_job_flows_20261124_r1_replay',
            'sha256': 'ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe'}
        with pytest.raises(inputs.InputError) as error:
            inputs.check_release_selection(selected, fixture_sources=False)
        assert error.value.reason == 'input_lineage'


@pytest.mark.parametrize('boundary', ['rename', 'manifest', 'partial_manifest'])
def test_reference_registration_retries_without_dangling_entries(tmp_path, monkeypatch, boundary):
    from pathlib import Path

    parent = tmp_path / references.SNAPSHOT_ROOT
    final = parent / 'snapshot'
    manifest_file = tmp_path / 'raw/manifest.jsonl'
    with monkeypatch.context() as patch:
        if boundary == 'rename':
            original_rename = Path.rename

            def interrupted(path, destination):
                if destination == final:
                    raise OSError('interrupted commit')
                return original_rename(path, destination)

            patch.setattr(Path, 'rename', interrupted)
        else:
            original_append = manifest.append_entries

            def interrupted(log, entries):
                if boundary == 'partial_manifest':
                    original_append(log, list(entries)[:2])
                raise OSError('interrupted commit')

            patch.setattr(manifest, 'append_entries', interrupted)
        with pytest.raises(OSError, match='interrupted commit'):
            acquire_fixture(tmp_path, 'snapshot')
    original_log = manifest_file.read_bytes() if manifest_file.exists() else b''
    for entry in manifest.read_manifest(manifest_file):
        assert manifest.entry_for(manifest_file, manifest_file.parent / entry.path) == entry
    pending = final if final.is_dir() else parent / 'snapshot.part'
    pin = manifest.sha256_file(pending / 'receipt.json')
    with pytest.raises((KeyError, ValueError)):
        references.verify(tmp_path, 'snapshot', pin)
    assert acquire_fixture(tmp_path, 'snapshot') == (pin, [])
    assert len(manifest.read_manifest(manifest_file)) == 6
    assert manifest_file.read_bytes().startswith(original_log)
    assert references.verify(tmp_path, 'snapshot', pin)['reference_id'] == 'snapshot'


@pytest.mark.parametrize(('page', 'positive', 'negative'), [
    ('earner_study', b'use the earnings weight EARNWT', b'do not use the earnings weight EARNWT'),
    ('earner_study', b'month-in-sample 4 or 8', b'no longer month-in-sample 4 or 8'),
    ('hourly_topcodes', b'lowest topcode value', b'never use the lowest topcode value'),
    ('hourwage2', b'paid an hourly wage', b'not paid an hourly wage'),
    ('hourwage2', b'999.99 = N.I.U.', b'no longer 999.99 = N.I.U.'),
    ('earnweek2', b'per week at their current job', b'not per week at their current job'),
    ('earnweek2', b'999999.99 = N.I.U.', b'never use 999999.99 = N.I.U.'),
    ('uhrswork1', b'999 = NIU', b'no longer 999 = NIU'),
])
def test_reversed_guidance_retains_incomplete_snapshot(tmp_path, page, positive, negative):
    url = references.REGISTRY[page].url
    body = PAGES[url].replace(positive, negative)
    assert body != PAGES[url]
    with pytest.raises(ValueError, match='interpretation'):
        acquire_fixture(tmp_path, 'snapshot', {url: body})
    directory = tmp_path / references.SNAPSHOT_ROOT
    assert (directory / 'snapshot.part' / (page + '.html')).read_bytes() == body
    assert not (directory / 'snapshot').exists()
    assert not manifest.read_manifest(tmp_path / 'raw/manifest.jsonl')


def test_late_transport_failure_preserves_earlier_originals(tmp_path):
    import httpx

    last = list(PAGES)[-1]

    def serve(request):
        if str(request.url) == last:
            raise httpx.ReadError('fixture connection lost', request=request)
        return httpx.Response(200, content=PAGES[str(request.url)])

    with pytest.raises(httpx.ReadError, match='connection lost'):
        references.acquire(tmp_path, 'snapshot', transport=httpx.MockTransport(serve))
    root = tmp_path / references.SNAPSHOT_ROOT
    partial = root / 'snapshot.part'
    assert partial.is_dir()
    for kind, page in references.REGISTRY.items():
        if page.url != last:
            assert (partial / (kind + '.html')).read_bytes() == PAGES[page.url]
    assert not (partial / 'receipt.json').exists()
    assert not (root / 'snapshot').exists()
    assert not manifest.read_manifest(tmp_path / 'raw/manifest.jsonl')


def test_shared_parent_does_not_qualify_the_stage11_replay(fixture):
    # A second, independently pinned Stage 11 run can legitimately attest the same mapping.
    # Its registry still cannot take the original's place.
    key = 'cps_units'
    original = fixture.dirs[key]
    replay = original.with_name('stage11_cps_job_flows_20261124_r1_replay')
    original.rename(replay)
    fixture.dirs[key] = replay
    fixture.cps[key]['id'] = replay.name
    record = read_json(replay / 'inputs.json')
    assert record['upstream']['stage8_mapping_run'] == read_json(
        fixture.dirs['acs_staffing'] / 'inputs.json')['mapping']
    record['run_id'] = replay.name
    target_io.write_json(replay / 'inputs.json', record)
    fixture.repin(key, 'inputs.json')
    with pytest.raises(inputs.InputError) as error:
        inputs.select_inputs(fixture.root, 'cps', fixture.cps)
    assert error.value.reason == 'input_lineage'


def test_production_children_must_attest_approved_mapping_even_when_they_agree(fixture):
    r5 = read_json(fixture.dirs['acs_staffing'] / 'inputs.json')
    units = read_json(fixture.dirs['cps_units'] / 'inputs.json')
    assert r5['mapping'] == units['upstream']['stage8_mapping_run']
    release = {k: {'id': name, 'sha256': pin} for k, (name, pin) in APPROVED.items()}
    with pytest.raises(inputs.InputError) as error:
        inputs._common_mapping_parent(fixture.root, release, r5, units)
    assert error.value.reason == 'input_lineage'


def test_pending_reference_bytes_cannot_be_registered_after_a_change(tmp_path, monkeypatch):
    def interrupted(log, entries):
        raise OSError('interrupted manifest append')

    with monkeypatch.context() as patch:
        patch.setattr(manifest, 'append_entries', interrupted)
        with pytest.raises(OSError, match='interrupted manifest'):
            acquire_fixture(tmp_path, 'snapshot')
    final = tmp_path / references.SNAPSHOT_ROOT / 'snapshot'
    with (final / 'earner_study.html').open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(ValueError, match='provenance differs'):
        acquire_fixture(tmp_path, 'snapshot')
    assert not manifest.read_manifest(tmp_path / 'raw/manifest.jsonl')


@pytest.mark.parametrize('damage', ['first_line', 'later_line', 'before_newline',
                                    'foreign_tail', 'changed_prefix'])
def test_reference_registration_recovers_only_its_own_torn_line(tmp_path, monkeypatch, damage):
    from dataclasses import asdict
    from datetime import UTC, datetime

    raw = tmp_path / 'raw'
    raw.mkdir()
    original = raw / 'prior-original.txt'
    original.write_bytes(b'preexisting original')
    entry = manifest.describe_file(original, raw, retrieved_at=datetime.now(UTC),
                                   client='fixture', client_version='1')
    log = raw / 'manifest.jsonl'
    manifest.append_entries(log, [entry])
    baseline = log.read_bytes()
    appended = []

    def interrupted(file, entries):
        lines = [(json.dumps(asdict(e)) + '\n').encode() for e in entries]
        appended.extend(lines)
        before = 0 if damage == 'first_line' else 2
        cut = -1 if damage == 'before_newline' else len(lines[before]) // 2
        with file.open('ab') as output:
            output.write(b''.join(lines[:before]) + lines[before][:cut])
        raise OSError('interrupted inside manifest row')

    with monkeypatch.context() as patch:
        patch.setattr(manifest, 'append_entries', interrupted)
        with pytest.raises(OSError, match='inside manifest row'):
            acquire_fixture(tmp_path, 'snapshot')
    final = tmp_path / references.SNAPSHOT_ROOT / 'snapshot'
    pin = manifest.sha256_file(final / 'receipt.json')
    torn = log.read_bytes()
    assert torn.startswith(baseline) and not torn.endswith(b'\n')
    if damage in ('foreign_tail', 'changed_prefix'):
        if damage == 'foreign_tail':
            with log.open('ab') as output:
                output.write(b'unrelated-write')
        else:
            changed = baseline.replace(b'", "sha256"', b'",\t"sha256"', 1)
            assert changed != baseline and len(changed) == len(baseline)
            log.write_bytes(changed + torn[len(baseline):])
        untouched = log.read_bytes()
        with pytest.raises(ValueError, match='manifest.*differs'):
            acquire_fixture(tmp_path, 'snapshot')
        assert log.read_bytes() == untouched
        assert (final / references.REGISTRATION).exists()
    else:
        assert acquire_fixture(tmp_path, 'snapshot') == (pin, [])
        assert log.read_bytes() == baseline + b''.join(appended)
        assert manifest.entry_for(log, original) == entry
        assert references.verify(tmp_path, 'snapshot', pin)['reference_id'] == 'snapshot'
