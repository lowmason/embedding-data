'''Authentication stops at the five admitted aggregate files.'''

import json
import os
import shutil
from dataclasses import replace
from pathlib import Path

import polars as pl
import pytest
from geography_flow_fixtures import PRODUCT_ID, repin_evidence, write_evidence

from embedding_data import geography_flow_evidence as evidence
from embedding_data import target_io
from embedding_data.acs_target_contract import STAT_KEY_COLUMNS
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


def test_original_panel_keeps_typed_endpoints_and_below_floor(bundle):
    selection, _ = bundle
    panel = evidence.read_panel(evidence.authenticate_evidence(selection))
    cells = panel.cells.sort('unit_a', 'unit_b')
    assert cells.height == 3
    assert set(cells['product_id']) == {PRODUCT_ID}
    assert set(cells['measure']) == {'forward_share'}
    assert set(cells['universe']) == {'civilian_employed:strict'}
    row = cells.row(0, named=True)
    assert (row['n_unweighted'], row['value'], row['denominator_mass']) == (31, 0.25, 64.0)
    assert (row['cell_weight_sum_exact'], row['cell_mass'], row['n_weighted']) == ('32', 16., 16.)
    assert row['denominator_weight_sum_exact'] == '128'
    assert row['flags'] == ['size_gate_pending']
    assert cells['unit_a'][0] == 'geography:2020:residence_puma:0100001'
    assert cells['unit_b'][0] == 'geography:2020:work_migration_puma:0100001'
    for role, side, states in [('origin', 'a', ['01', '01', '02']),
                               ('destination', 'b', ['01', '02', '01'])]:
        identities = [
            evidence.EndpointKey(*values) for values in cells.select(
                f'unit_{side}_type', f'{role}_state_fips', f'{role}_area_code',
                f'{role}_puma_vintage').iter_rows()
        ]
        kind = 'residence_puma' if side == 'a' else 'work_migration_puma'
        assert identities == [evidence.EndpointKey(kind, state, '00001', 2020) for state in states]
    assert cells['value'].to_list() == [0.25, 0.75, 1.0]
    assert cells['n_unweighted'].to_list() == [31, 32, 40]


TARGETS = 'targets_observed.parquet'
SUPPORT = 'target_support.parquet'
UNITS = 'target_units.parquet'


def edit_rows(path, edit):
    frame = pl.read_parquet(path)
    rows = frame.to_dicts()
    edit(rows)
    pl.DataFrame(rows, schema=frame.schema).write_parquet(path)


@pytest.mark.parametrize(('table', 'edit', 'reason'), [
    (TARGETS, lambda r: r.append(r[0] | {'se_method': 'none', 'se': None}), 'panel_key'),
    (SUPPORT, lambda r: r.append(r[0].copy()), 'panel_key'),
    (TARGETS, lambda r: r.pop(0), 'panel_key'),
    (SUPPORT, lambda r: r.pop(0), 'panel_key'),
    (SUPPORT, lambda r: r[0].update(point_status='undefined'), 'panel_key'),
    (SUPPORT, lambda r: r[0].update(record_kind='denominator_status'), 'panel_key'),
    (SUPPORT, lambda r: r[0].update(product_id='other-product'), 'panel_support'),
    (SUPPORT, lambda r: r[0].update(pool_divisor=1), 'panel_support'),
    (SUPPORT, lambda r: r[0].update(n_unweighted=32), 'panel_support'),
    (TARGETS, lambda r: r[0].update(flags=[]), 'panel_support'),
    (SUPPORT, lambda r: r[0].update(flags=None), 'panel_support'),
    (SUPPORT, lambda r: r[0].update(flags=['extra', 'size_gate_pending']), 'panel_support'),
    (UNITS, lambda r: r[0].update(roles=['workplace']), 'unit_identity'),
    (UNITS, lambda r: r[2].update(roles=['migration']), 'unit_identity'),
    (UNITS, lambda r: r[2].update(roles=['residence', 'workplace']), 'unit_identity'),
    (UNITS, lambda r: r[0].update(puma_vintage=2010), 'unit_identity'),
    (UNITS, lambda r: r[0].update(kind='selected_node'), 'unit_identity'),
    (UNITS, lambda r: r[0].update(area_type='work_migration'), 'unit_identity'),
    (UNITS, lambda r: r[0].update(area_code='00002'), 'unit_identity'),
    (UNITS, lambda r: r[0].update(state_fips='1'), 'unit_identity'),
    (UNITS, lambda r: r.append(r[2].copy()), 'unit_identity'),
    (UNITS, lambda r: r.pop(0), 'unit_identity'),
    (SUPPORT, lambda r: r[0].update(cell_weight_sum_exact='31.999999999999999999999999999999'),
     'denominator_reconciliation'),
    (SUPPORT, lambda r: r[0].update(denominator_weight_sum_exact='130'),
     'denominator_reconciliation'),
    (SUPPORT, lambda r: r[0].update(denominator_mass=63.), 'denominator_reconciliation'),
    (SUPPORT, lambda r: r[0].update(cell_mass=17.), 'denominator_reconciliation'),
    (SUPPORT, lambda r: r[0].update(cell_weight_sum_exact='3.2e1'), 'denominator_reconciliation'),
    (SUPPORT, lambda r: r[0].update(cell_mass=float('nan')), 'denominator_reconciliation'),
    (TARGETS, lambda r: r[0].update(value=None), 'denominator_reconciliation'),
    (TARGETS, lambda r: r[0].update(value=0.26), 'denominator_reconciliation'),
    (TARGETS, lambda r: r[0].update(n_weighted=15.), 'denominator_reconciliation'),
])
def test_reconcile_refusals(bundle, table, edit, reason):
    selection, directory = bundle
    edit_rows(directory / table, edit)
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match=f'^{reason}$'):
        evidence.read_panel(selected)


@pytest.mark.parametrize('edit', [
    lambda r: r.update(schema_version='old'), lambda r: r.update(run_id='fixture-other'),
    lambda r: r['products'][0]['product'].update(vintage='other'),
    lambda r: r['products'][0]['product'].update(pool_divisor=2.0),
    lambda r: r['products'][0]['product'].update(years=[2023, 2024.0]),
    lambda r: r['products'][0]['product'].update(product_id='f' * 64),
    lambda r: r['products'][0].update(target_rows=3),
    lambda r: r['products'].append(r['products'][0]),
    lambda r: r['tables']['target_support'].update(rows=0),
    lambda r: r['tables']['targets_observed']['columns'].reverse(),
    lambda r: r['tables']['target_units']['schema'].update(area_code='Int64'),
])
def test_reconcile_report_refusals(bundle, edit):
    selection, directory = bundle
    path = directory / 'report.json'
    report = json.loads(path.read_text())
    edit(report)
    target_io.write_json(path, report)
    selected = evidence.authenticate_evidence(repin_evidence(selection, update_tables=False))
    with pytest.raises(evidence.FlowRefused, match='^report_identity$'):
        evidence.read_panel(selected)


def test_ordered_parquet_schema_checked_before_projection(bundle):
    selection, directory = bundle
    path = directory / REPLICATES
    frame = pl.read_parquet(path)
    frame.select(reversed(frame.columns)).write_parquet(path)
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^report_identity$'):
        evidence.read_panel(selected)


def test_exact_native_closure_without_decimal_context_rounding(bundle):
    selection, directory = bundle

    def balanced(rows):
        rows[0]['cell_weight_sum_exact'] = '31.999999999999999999999999999999'
        rows[4]['cell_weight_sum_exact'] = '96.000000000000000000000000000001'

    edit_rows(directory / SUPPORT, balanced)
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    assert evidence.read_panel(selected).cells.height == 3


def test_selected_replicates_preserve_duplicate_and_wrong_product(bundle):
    selection, directory = bundle
    edit_rows(directory / REPLICATES,
              lambda rows: rows.extend([rows[0].copy(), rows[0] | {'product_id': 'other'}]))
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    keys = evidence.read_panel(selected).cells.filter(pl.col('n_unweighted') == 31)
    frame = evidence.read_replicates(selected, keys.select(STAT_KEY_COLUMNS))
    assert frame.columns == [*STAT_KEY_COLUMNS, 'product_id', 'replicate', 'estimate',
                             'status', 'reason']
    assert frame.height == 82
    assert frame['replicate'].to_list().count(1) == 3
    assert set(frame['product_id']) == {PRODUCT_ID, 'other'}
    assert set(frame['estimate']) == {0.25}
    assert set(frame['status']) == {'defined'}
    assert set(frame['reason']) == {None}


@pytest.mark.parametrize('flags', [[], ['other'], None, [None, 'size_gate_pending']])
def test_matching_flags_still_require_size_gate_pending(bundle, flags):
    selection, directory = bundle
    for table in (TARGETS, SUPPORT):
        edit_rows(directory / table, lambda rows: rows[0].update(flags=flags))
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^panel_support$'):
        evidence.read_panel(selected)


def test_every_published_cell_has_the_same_exact_origin_denominator(bundle):
    selection, directory = bundle
    edit_rows(directory / SUPPORT, lambda rows: rows[4].update(
        denominator_weight_sum_exact='128.000000000000000000000000000001'))
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^denominator_reconciliation$'):
        evidence.read_panel(selected)


@pytest.mark.parametrize('column', ['source', 'family', 'universe', 'sample_set', 'vintage'])
def test_other_observed_statistics_are_outside_the_panel(bundle, column):
    selection, directory = bundle
    edit_rows(directory / TARGETS, lambda rows: rows.append(rows[0] | {column: 'other'}))
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    assert evidence.read_panel(selected).cells.height == 3


@pytest.mark.parametrize('reader', ['panel', 'replicates'])
def test_reader_rechecks_identity_after_parsing(bundle, monkeypatch, reader):
    selection, directory = bundle
    selected = evidence.authenticate_evidence(selection)
    keys = evidence.read_panel(selected).cells.select(STAT_KEY_COLUMNS)
    original_collect = pl.LazyFrame.collect
    path = directory / 'report.json'
    replaced = False

    def replace_after_read(frame, *args, **kwargs):
        nonlocal replaced
        result = original_collect(frame, *args, **kwargs)
        if not replaced:
            copy = directory / 'replacement'
            shutil.copyfile(path, copy)
            copy.replace(path)
            replaced = True
        return result

    monkeypatch.setattr(pl.LazyFrame, 'collect', replace_after_read)
    with pytest.raises(evidence.FlowRefused, match='^member_identity$'):
        if reader == 'panel':
            evidence.read_panel(selected)
        else:
            evidence.read_replicates(selected, keys)


@pytest.mark.parametrize(('field', 'new_mass', 'value'), [
    ('cell_mass', 8., 0.125), ('denominator_mass', 32., 0.5),
])
def test_consistent_float_publication_still_requires_native_mass(bundle, field, new_mass, value):
    selection, directory = bundle
    edit_rows(directory / SUPPORT, lambda rows: rows[0].update({field: new_mass}))
    updates = {'value': value}
    if field == 'cell_mass':
        updates['n_weighted'] = new_mass
    edit_rows(directory / TARGETS, lambda rows: rows[0].update(updates))
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^denominator_reconciliation$'):
        evidence.read_panel(selected)


def test_empty_score_keys_project_no_replicates(bundle):
    selection, _ = bundle
    selected = evidence.authenticate_evidence(selection)
    empty_keys = evidence.read_panel(selected).cells.select(STAT_KEY_COLUMNS).head(0)
    assert evidence.read_replicates(selected, empty_keys).is_empty()


def test_select_two_scored_keys_preserves_both_replicate_sets(bundle):
    selection, _ = bundle
    selected = evidence.authenticate_evidence(selection)
    panel = evidence.read_panel(selected).cells
    keys = panel.filter(pl.col('n_unweighted').is_in([31, 40])).select(STAT_KEY_COLUMNS)
    assert keys.height == 2 and panel.height == 3
    result = evidence.read_replicates(selected, keys)
    expected = {key: list(range(1, 81)) for key in keys.iter_rows()}
    actual = result.group_by(STAT_KEY_COLUMNS).agg(pl.col('replicate').sort())
    assert {row[:-1]: row[-1] for row in actual.iter_rows()} == expected


def test_four_digit_area_code_refused_with_consistent_unit_ids(bundle):
    selection, directory = bundle
    original = 'geography:2020:residence_puma:0100001'
    shortened = 'geography:2020:residence_puma:010001'

    def change_registry(rows):
        for row in rows:
            if row['unit'] == original:
                row.update(unit=shortened, area_code='0001')

    def change_references(rows):
        for row in rows:
            if row['unit_a'] == original:
                row['unit_a'] = shortened

    edit_rows(directory / UNITS, change_registry)
    for table in (TARGETS, SUPPORT):
        edit_rows(directory / table, change_references)
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^unit_identity$'):
        evidence.read_panel(selected)


def test_zero_cell_mass_refused_despite_exact_origin_closure(bundle):
    selection, directory = bundle

    def transfer_target_mass(rows):
        rows[0].update(n_weighted=0., value=0.)
        rows[2].update(n_weighted=64., value=1.)

    def transfer_support_mass(rows):
        rows[0].update(cell_weight_sum_exact='0', cell_mass=0.)
        rows[4].update(cell_weight_sum_exact='128', cell_mass=64.)

    edit_rows(directory / TARGETS, transfer_target_mass)
    edit_rows(directory / SUPPORT, transfer_support_mass)
    selected = evidence.authenticate_evidence(repin_evidence(selection))
    with pytest.raises(evidence.FlowRefused, match='^denominator_reconciliation$'):
        evidence.read_panel(selected)
