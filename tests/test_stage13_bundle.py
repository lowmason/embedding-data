from pathlib import Path
from types import SimpleNamespace

import pytest

from embedding_data import stage13_citations as citations

def test_shared_staffing_keeps_both_collections():
    runs = {
        key: SimpleNamespace(run_id=key, pin='a' * 64)
        for key in ('ipums', 'mapping', 'acs_r5', 'cps_flows', 'acs_profiles', 'cps_sections')
    }
    deliveries = {}
    for profile in ('acs/core', 'acs/five_year', 'acs/vintage', 'cps/monthly', 'cps/asec'):
        collection = 'usa' if profile.startswith('acs/') else 'cps'
        version, doi = citations.COLLECTIONS[collection]
        xml = Path('/temporary/example.xml')
        deliveries[profile] = SimpleNamespace(
            profile=profile,
            samples=('us2024a',) if collection == 'usa' else ('monthly',),
            definition={'collection': collection},
            ddi={'citation': f'Version {version}. {doi}.'},
            delivery_id='example',
            xml=xml,
            raw_citations=[
                {'path': f'{profile}/example/example.xml', 'sha256': 'b' * 64, 'size': 42}
            ],
        )
    manifest = citations.compile_citations(runs, deliveries)
    shared = [item for item in manifest['uses'] if item['role'] == 'paired_staffing']
    assert [item['profile'] for item in shared] == ['acs/core', 'cps/monthly']
    deliveries['cps/monthly'].ddi['citation'] = 'Version 13.0. 10.18128/D030.V12.0'
    with pytest.raises(ValueError, match='DOI'):
        citations.compile_citations(runs, deliveries)


def test_wrong_pin_precedes_control_parse(tmp_path):
    from embedding_data.stage13_bundle import checked_bytes

    path = tmp_path / 'controls.json'
    path.write_bytes(b'not json')
    with pytest.raises(ValueError, match='pin'):
        checked_bytes(path, '0' * 64)


def test_occupied_run_or_staging_preserves_owner_files(tmp_path):
    from embedding_data.stage13_bundle import new_directory

    final = tmp_path / 'new'
    stage = tmp_path / 'new.part'
    stage.mkdir()
    sentinel = stage / 'owner'
    sentinel.write_bytes(b'owner')
    with pytest.raises(FileExistsError), new_directory(final):
        pytest.fail('occupied staging entered')
    assert sentinel.read_bytes() == b'owner'
    final.mkdir()
    with pytest.raises(ValueError, match='occupied'), new_directory(final):
        pytest.fail('occupied final entered')
    assert sentinel.read_bytes() == b'owner'


def test_ordered_controls_reject_repin_or_reorder(tmp_path):
    import json

    from embedding_data import stage13_bundle as bundle

    inventory = {}
    for name in sorted(bundle.CONTROLS):
        (tmp_path / name).write_bytes(name.encode())
        inventory[name] = bundle.record(name.encode())
    assert set(bundle.control_members(tmp_path, json.dumps(inventory).encode())) == bundle.CONTROLS
    with pytest.raises(ValueError, match='order'):
        bundle.control_members(
            tmp_path, json.dumps(dict(reversed(list(inventory.items())))).encode()
        )
    (tmp_path / 'v9_decisions.json').write_bytes(b'changed')
    with pytest.raises(ValueError, match='pin'):
        bundle.control_members(tmp_path, json.dumps(inventory).encode())


def test_cli_verify_authenticates_before_reading_json(tmp_path):
    from embedding_data import stage13
    from embedding_data import stage13_bundle as bundle

    directory = tmp_path / bundle.ROOT / 'release'
    directory.mkdir(parents=True)
    (directory / 'outputs.json').write_bytes(b'damaged')
    with pytest.raises(ValueError, match='detached pin'):
        stage13.main(
            ['verify', 'release', '--data-dir', str(tmp_path), '--outputs-sha256', '0' * 64]
        )


@pytest.mark.parametrize('zero_last', [False, True])
def test_complete_aggregate_vectors_and_repinned_missing_id(tmp_path, monkeypatch, zero_last):
    import polars as pl
    from test_stage13_acs_panels import test_profile_domain_and_signed_pair

    from embedding_data import stage13_bundle as bundle

    test_profile_domain_and_signed_pair(tmp_path, zero_last, monkeypatch)
    comparisons = pl.read_parquet(tmp_path / 'five_year_comparison.parquet')
    ledger = comparisons.select(*bundle.selection.LEDGER)
    bundle.validate_tables(tmp_path, ledger)
    path = tmp_path / 'five_year_replicates.parquet'
    draws = pl.read_parquet(path)
    assert draws.height == ledger.height * 80
    draws.with_columns(
        pl.when(pl.col('replicate') == 39)
        .then(38)
        .otherwise(pl.col('replicate'))
        .cast(pl.UInt16)
        .alias('replicate')
    ).write_parquet(path)
    with pytest.raises(ValueError, match='replicate key or ID'):
        bundle.validate_tables(tmp_path, ledger)

    draws.write_parquet(path)
    comparisons.with_columns(pl.lit(12345.0).alias('paired_se')).write_parquet(
        tmp_path / 'five_year_comparison.parquet'
    )
    with pytest.raises(ValueError, match='paired uncertainty'):
        bundle.validate_tables(tmp_path, ledger)


@pytest.fixture(scope='module')
def release_chain(tmp_path_factory):
    import json
    from xml.etree import ElementTree as ET

    import acs_target_fixtures
    import polars as pl
    from worker_profile_fixtures import seed_stage12_chain

    from embedding_data import stage13_bundle as bundle
    from embedding_data import worker_profile_bundle

    tmp = tmp_path_factory.mktemp('stage13-integration')
    original_prepare = acs_target_fixtures.prepare_target_delivery
    original_write = ET.ElementTree.write

    def prepare(profile, ddi, frame):
        ddi, frame = original_prepare(profile, ddi, frame)
        if profile in ('five_year', 'vintage'):
            value = 202403 if profile == 'five_year' else 202201
            sample = next(v for v in ddi['variables'] if v['name'] == 'SAMPLE')
            sample['categories'][0]['value'] = str(value)
            frame = frame.with_columns(pl.lit(value).alias('SAMPLE'))
        if profile == 'vintage':
            ddi['variables'] = [v for v in ddi['variables'] if v['name'] != 'QMIGRAT1']
            frame = frame.head(1).drop('QMIGRAT1')
        return ddi, frame

    def write(tree, dest, *args, **kwargs):
        if isinstance(dest, Path) and dest.suffix == '.xml' and tree.find('stdyDscr') is not None:
            collection = 'usa' if 'acs' in dest.parts else 'cps'
            version, doi = citations.COLLECTIONS[collection]
            study = tree.find('stdyDscr')
            use = ET.SubElement(ET.SubElement(study, 'dataAccs'), 'useStmt')
            ET.SubElement(use, 'citReq').text = f'Fixture collection version {version}. {doi}.'
        return original_write(tree, dest, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ET.ElementTree, 'write', write)
        patch.setattr(acs_target_fixtures, 'prepare_target_delivery', prepare)
        case = seed_stage12_chain(tmp, patch)
        root = case.root
        dirs = {
            k: case.dirs[n]
            for k, n in [
                ('ipums', 'ipums'),
                ('mapping', 'mapping'),
                ('acs_r5', 'acs_staffing'),
                ('cps_flows', 'cps_units'),
            ]
        }
        for kind, key in [('acs', 'acs_profiles'), ('cps', 'cps_sections')]:
            release = worker_profile_bundle.build(root, kind, 'release', getattr(case, kind))
            dirs[key] = Path(release['directory'])
        # Stage 13 consumes only inputs.json from these two ITA publications.
        for k, contracts in [
            ('ita_area', bundle.pins.ita_target_build.CONTRACTS),
            ('ita_establishment', bundle.pins.ita_establishment_bundle.CONTRACTS),
        ]:
            directory = root / bundle.pins.ROOTS[k] / 'ita_fixture'
            directory.mkdir(parents=True)
            field = 'target_run_id' if k == 'ita_area' else 'run_id'
            bundle.target_io.write_json(
                directory / 'inputs.json', {field: directory.name, 'contracts': contracts}
            )
            bundle.target_io.write_json(
                directory / 'outputs.json', bundle.target_io.inventory(directory, ['inputs.json'])
            )
            dirs[k] = directory
        selectors = {}
        for key, directory in dirs.items():
            pin = bundle.digest((directory / 'outputs.json').read_bytes())
            selectors[key] = {'id': directory.name, 'sha256': pin}
            patch.setitem(bundle.pins.APPROVED, key, (directory.name, pin))
        selector = tmp / 'selectors.json'
        bundle.target_io.write_json(
            selector, {'schema_version': 'stage13-selection-v1', 'runs': selectors}
        )
        calibration = tmp / 'calibration'
        bundle.calibrate(root, selector, calibration)
        cal_bytes = (calibration / 'v9_calibration.json').read_bytes()
        cal = json.loads(cal_bytes)
        decisions = []
        for scope in cal['scopes']:
            if scope['frame'] == 'native':
                decisions.append(
                    {
                        **{k: scope[k] for k in bundle.selection.SCOPE},
                        **cal['publications'][scope['source']],
                        'decision_id': 'synthetic-owner',
                        'reason': 'fixture deferral',
                        'disposition': 'deferred',
                        'rule': None,
                        'evidence_sha256': bundle.digest(cal_bytes),
                    }
                )
        decision_file = tmp / 'v9_decisions.json'
        bundle.target_io.write_json(
            decision_file,
            {
                'schema': 'stage13-v9-decisions-v1',
                'approval_reference': 'synthetic-owner-adoption',
                'calibration_sha256': bundle.digest(cal_bytes),
                'scopes': decisions,
            },
        )
        controls = tmp / 'controls'
        bundle.select(
            root,
            selector,
            controls,
            calibration=calibration / 'v9_calibration.json',
            calibration_sha256=bundle.digest(cal_bytes),
            decisions=decision_file,
            decisions_sha256=bundle.digest(decision_file.read_bytes()),
        )
        (controls / 'v9_calibration.json').write_bytes(cal_bytes)
        (controls / decision_file.name).write_bytes(decision_file.read_bytes())
        creator = {'commit': 'a' * 40, 'tree': 'b' * 40}
        patch.setattr(bundle, 'checkout', lambda: creator)
        bundle.target_io.write_json(
            controls / 'v12.json',
            {
                'schema': 'stage13-v12-v1',
                'checkout': creator,
                'command': bundle.V12_COMMAND,
                'passes': 5,
                'external_attempts': dict(network=0, environment_file=0, live_client=0),
                'credential_stripped': True,
                'elapsed_seconds': 1,
                'environment': {'python': 'fixture'},
                'family_counts': dict.fromkeys(bundle.FAMILIES, 1),
            },
        )
        manifest = {n: bundle.record((controls / n).read_bytes()) for n in sorted(bundle.CONTROLS)}
        bundle.target_io.write_json(controls / 'controls.json', manifest)
        yield root, selector, controls, bundle.digest((controls / 'controls.json').read_bytes())


def test_fixture_publication_and_verified_citation_lineage(release_chain, capsys):
    import json

    from embedding_data import stage13
    from embedding_data import stage13_bundle as bundle

    root, selector, controls, pin = release_chain
    capsys.readouterr()
    stage13.main(
        [
            'build',
            'bundle',
            '--data-dir',
            str(root),
            '--selection',
            str(selector),
            '--control-dir',
            str(controls),
            '--controls-sha256',
            pin,
        ]
    )
    result = json.loads(capsys.readouterr().out)
    stage13.main(
        ['verify', 'bundle', '--data-dir', str(root), '--outputs-sha256', result['outputs_sha256']]
    )
    assert json.loads(capsys.readouterr().out)['status'] == 'verified'
    directory = root / bundle.ROOT / 'bundle'
    inventory = json.loads((directory / 'outputs.json').read_bytes())
    assert (
        inventory['selection.parquet']['rows']
        == inventory['five_year_comparison.parquet']['rows']
        == 9
    )
    assert inventory['five_year_replicates.parquet']['rows'] == 720
    for record in inventory.values():
        assert not {'SERIAL', 'PERNUM', 'source_row', 'CPSIDP'} & set(record.get('columns', []))
    citation_file = directory / 'citations.json'
    original = json.loads(citation_file.read_bytes())
    for mutation in ('drop', 'doi', 'samples'):
        changed = json.loads(json.dumps(original))
        row = next(r for r in changed['uses'] if r['role'] == 'paired_staffing')
        if mutation == 'drop':
            changed['uses'].remove(row)
        if mutation == 'doi':
            row['doi'] = 'wrong'
        if mutation == 'samples':
            row['samples'].reverse()
        bundle.target_io.write_json(citation_file, changed)
        bundle.target_io.write_json(
            directory / 'outputs.json',
            bundle.target_io.inventory(directory, sorted(bundle.MEMBERS)),
        )
        repin = bundle.digest((directory / 'outputs.json').read_bytes())
        with pytest.raises(ValueError, match='citation lineage'):
            bundle.verify(root, 'bundle', outputs_sha256=repin)


def test_wrong_exact_selection_and_v12_fail_before_observations(
    release_chain, monkeypatch, tmp_path
):
    import json
    import shutil

    import polars as pl

    from embedding_data import stage13_bundle as bundle

    root, selector, source, _ = release_chain
    controls = tmp_path / 'altered'
    shutil.copytree(source, controls)
    monkeypatch.setattr(
        bundle.sources, 'open_five_year', lambda *a: pytest.fail('early observation')
    )
    ledger = pl.read_parquet(controls / 'selection.parquet')
    data = {name: (controls / name).read_bytes() for name in bundle.CONTROLS}
    raw, runs = bundle.selected_runs(root, selector)
    assert bundle.digest(raw)
    receipt = json.loads(data['v12.json'])
    with pytest.raises(ValueError, match='V12'):
        bundle.validate_controls(root, runs, data, {**receipt['checkout'], 'tree': 'f' * 40})
    adopted = json.loads(data['v9_decisions.json'])
    del adopted['approval_reference']
    with pytest.raises(ValueError, match='owner approval reference'):
        bundle.validate_controls(
            root,
            runs,
            {**data, 'v9_decisions.json': json.dumps(adopted).encode()},
            receipt['checkout'],
        )
    bad = pl.concat([ledger, pl.DataFrame([{}], schema=bundle.selection.LEDGER)])
    bad.write_parquet(controls / 'selection.parquet')
    inventory = {n: bundle.record((controls / n).read_bytes()) for n in sorted(bundle.CONTROLS)}
    bundle.target_io.write_json(controls / 'controls.json', inventory)
    with pytest.raises(ValueError, match='wrong exact selection'):
        bundle.build(
            root,
            'wrong',
            selector,
            controls,
            controls_sha256=bundle.digest((controls / 'controls.json').read_bytes()),
        )
    assert not (root / bundle.ROOT / 'wrong').exists()


def test_late_source_drift_does_not_publish(release_chain, monkeypatch):
    from embedding_data import stage13_bundle as bundle

    root, selector, controls, pin = release_chain

    original = bundle.panel_files
    backup = {}

    def drift(data_dir, runs, ledger, metadata, scratch):
        paths = original(data_dir, runs, ledger, metadata, scratch)
        path = runs['ita_area'].members['inputs.json']
        backup[path] = path.read_bytes()
        path.write_bytes(backup[path] + b' ')
        return paths

    monkeypatch.setattr(bundle, 'panel_files', drift)
    try:
        with pytest.raises(ValueError, match='hash or size'):
            bundle.build(root, 'drift', selector, controls, controls_sha256=pin)
    finally:
        for path, raw in backup.items():
            path.write_bytes(raw)
    assert backup
    assert not (root / bundle.ROOT / 'drift').exists()
    assert not (root / bundle.ROOT / 'drift.part').exists()


def test_empty_ledger_uses_no_comparator_observations(tmp_path, monkeypatch):
    import polars as pl

    from embedding_data import stage13_bundle as bundle

    def reject(*args):
        pytest.fail('opened comparator observations for an empty roster')

    monkeypatch.setattr(bundle.sources, 'open_five_year', reject)
    ledger = pl.DataFrame(schema=bundle.selection.LEDGER)
    files = bundle.panel_files(tmp_path, {}, ledger, {'sample_id': 'us2024c'}, tmp_path)
    assert set(files) == {'five_year_comparison', 'five_year_replicates'}
    bundle.validate_tables(tmp_path, ledger)
    assert all(pl.read_parquet(p).is_empty() for p in files.values())


@pytest.mark.parametrize('suffix', ['', '.part'])
def test_build_cli_preserves_occupied_release_names(release_chain, suffix):
    from embedding_data import stage13
    from embedding_data import stage13_bundle as bundle

    root, selector, controls, pin = release_chain
    run_id = 'occupied_stage' if suffix else 'occupied_final'
    directory = root / bundle.ROOT / (run_id + suffix)
    directory.mkdir(parents=True)
    sentinel = directory / 'owner'
    sentinel.write_bytes(b'caller-owned')
    with pytest.raises(ValueError, match='already exists'):
        stage13.main(
            [
                'build',
                run_id,
                '--data-dir',
                str(root),
                '--selection',
                str(selector),
                '--control-dir',
                str(controls),
                '--controls-sha256',
                pin,
            ]
        )
    assert sentinel.read_bytes() == b'caller-owned'


def test_replaced_panel_after_validation_cannot_be_published(release_chain, monkeypatch):
    import polars as pl

    from embedding_data import stage13_bundle as bundle

    root, selector, controls, pin = release_chain
    validate = bundle.validate_tables

    def replace(directory, ledger):
        validate(directory, ledger)
        path = directory / 'five_year_comparison.parquet'
        changed = path.with_suffix('.replacement')
        pl.read_parquet(path).with_columns(pl.lit(12345.0).alias('paired_se')).write_parquet(
            changed
        )
        changed.replace(path)

    monkeypatch.setattr(bundle, 'validate_tables', replace)
    with pytest.raises(ValueError, match='selected file changed'):
        bundle.build(root, 'replaced', selector, controls, controls_sha256=pin)
    assert not (root / bundle.ROOT / 'replaced').exists()
    assert not (root / bundle.ROOT / 'replaced.part').exists()


def test_calibration_rejects_transient_replacement(release_chain, tmp_path, monkeypatch):
    from embedding_data import stage13_bundle as bundle

    root, selector, _, _ = release_chain

    def transient(acs, cps):
        path = acs.members['support.parquet']
        original = path.with_suffix('.saved')
        path.rename(original)
        try:
            path.write_bytes(b'changed during measurement')
        finally:
            original.replace(path)
        return {'untrusted_result': True}

    monkeypatch.setattr(bundle.v9, 'measure_v9', transient)
    final = tmp_path / 'candidate_calibration'
    with pytest.raises(ValueError, match='selected file changed'):
        bundle.calibrate(root, selector, final)
    assert not final.exists()


@pytest.mark.parametrize('filename', ['five_year_comparison', 'five_year_replicates'])
@pytest.mark.parametrize(
    'bad_reason',
    ['', 'fabricated', 'nonpositive_total', 'inapplicable_total_weight_interpretation'],
)
def test_side_reasons_match_estimand_and_status(tmp_path, monkeypatch, filename, bad_reason):
    import polars as pl
    from test_stage13_acs_panels import test_profile_domain_and_signed_pair

    from embedding_data import stage13_bundle as bundle

    test_profile_domain_and_signed_pair(tmp_path, True, monkeypatch)
    comparison = pl.read_parquet(tmp_path / 'five_year_comparison.parquet')
    ledger = comparison.select(*bundle.selection.LEDGER)
    path = tmp_path / (filename + '.parquet')
    table = pl.read_parquet(path)
    records = table.to_dicts()
    item = next(row for row in records if (row['recent']['estimate'] is None) == bool(bad_reason))
    item['recent']['reason'] = bad_reason
    item['paired_reason'] = bundle.paired_reason(item)
    if (
        filename == 'five_year_comparison'
        and item['paired_reason'] is None
        and item['undefined_paired_replicates']
    ):
        item['paired_reason'] = 'undefined_replicate'
    pl.DataFrame(records, schema=table.schema).write_parquet(path)
    with pytest.raises(ValueError, match='reason'):
        bundle.validate_tables(tmp_path, ledger)


@pytest.mark.parametrize(
    ('family', 'measure', 'reason'),
    [
        ('worker_profile', 'share', 'zero_denominator'),
        ('worker_profile', 'quantile_25', 'nonpositive_total'),
        ('worker_profile', 'quantile_50', 'nonpositive_total'),
        ('worker_profile', 'quantile_75', 'nonpositive_total'),
        ('area_mix', 'annual_average_total', 'inapplicable_total_weight_interpretation'),
        ('area_mix', 'forward_share', 'zero_denominator'),
    ],
)
def test_producer_reason_by_estimand(family, measure, reason):
    from embedding_data import stage13_bundle as bundle

    assert bundle.undefined_reason(family, measure) == reason
