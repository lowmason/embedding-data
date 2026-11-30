'''Synthetic, authenticated Stage 9 bundles for the headline count measurement.'''

import importlib.util
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import polars as pl
import pytest

from embedding_data import manifest, target_io
from embedding_data.acs_target_contract import PRODUCTS, SCHEMA_VERSION, SUPPORT_SCHEMA
from embedding_data.target_contract import TARGET_SCHEMA

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/measure_acs_headline_minimum_count.py'
RUN_ID = 'fixture_acs_stage9'
OUTPUTS = 'outputs.json'
REPORT = 'report.json'
SUPPORT = 'target_support.parquet'
OBSERVED = 'targets_observed.parquet'
CANONICAL = 'targets_canonical.parquet'
MEMBERS = [REPORT, SUPPORT, OBSERVED, CANONICAL]


@pytest.fixture(scope='module')
def script():
    assert SCRIPT.is_file(), 'measurement script is missing'
    spec = importlib.util.spec_from_file_location(SCRIPT.stem, SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def publish_bundle(root: Path, *, support=(), observed=(), canonical=()) -> tuple[Path, str]:
    directory = root / 'derived/acs/targets' / RUN_ID
    directory.mkdir(parents=True)
    tables = {
        SUPPORT: (support, SUPPORT_SCHEMA),
        OBSERVED: (observed, TARGET_SCHEMA),
        CANONICAL: (canonical, TARGET_SCHEMA),
    }
    for name, (rows, schema) in tables.items():
        pl.DataFrame(rows, schema=schema).write_parquet(directory / name)
    target_rows = Counter(
        row['product_id'] for row in support
        if row.get('component_year') == 0 and row.get('record_kind') == 'cell'
        and row.get('point_status') == 'defined'
    )
    target_io.write_json(directory / REPORT, {
        'run_id': RUN_ID,
        'schema_version': SCHEMA_VERSION,
        'products': [
            {'product': asdict(product), 'target_rows': target_rows[product.product_id]}
            for product in PRODUCTS
        ],
        'tables': {Path(name).stem: target_io.file_record(directory / name) for name in tables},
    })
    return directory, repin(directory)


def repin(directory):
    return write_inventory(directory, target_io.inventory(directory, MEMBERS))


def write_inventory(directory, inventory):
    target_io.write_json(directory / OUTPUTS, inventory)
    return manifest.sha256_file(directory / OUTPUTS)


def read_json(file):
    return json.loads(file.read_text(encoding='utf-8'))


def test_detached_pin_precedes_inventory_parse(script, tmp_path):
    directory, _ = publish_bundle(tmp_path)
    (directory / OUTPUTS).write_text('{', encoding='utf-8')
    with pytest.raises(script.Refused, match='^pin$'):
        script.open_bundle(tmp_path, RUN_ID, '0' * 64)


@pytest.mark.parametrize(('run_id', 'pin'), [
    ('../fixture_acs_stage9', '0' * 64), ('/fixture_acs_stage9', '0' * 64),
    ('.fixture_acs_stage9', '0' * 64), (RUN_ID, 'A' * 64), (RUN_ID, '0' * 63),
])
def test_rejects_unsafe_selection(script, tmp_path, run_id, pin):
    with pytest.raises(script.Refused, match='^pin$'):
        script.open_bundle(tmp_path, run_id, pin)


def test_rejects_symlink_ancestor(script, tmp_path):
    root = tmp_path / 'data'
    _, pin = publish_bundle(root)
    link = tmp_path / 'link'
    link.symlink_to(root, target_is_directory=True)
    with pytest.raises(script.Refused, match='^pin$'):
        script.open_bundle(link, RUN_ID, pin)


def test_rejects_path_traversal_in_root(script, tmp_path):
    _, pin = publish_bundle(tmp_path)
    with pytest.raises(script.Refused, match='^pin$'):
        script.open_bundle(tmp_path / 'derived' / '..', RUN_ID, pin)


def test_member_authentication_precedes_content_reads(script, tmp_path):
    directory, _ = publish_bundle(tmp_path)
    (directory / REPORT).write_text('{', encoding='utf-8')
    pin = repin(directory)
    with (directory / CANONICAL).open('ab') as member:
        member.write(b'x')
    with pytest.raises(script.Refused, match='^member_identity$'):
        script.open_bundle(tmp_path, RUN_ID, pin)


@pytest.mark.parametrize('case', [
    'absent_record', 'bad_record', 'bool_size', 'negative_size', 'bad_digest', 'bool_rows',
])
def test_requires_valid_inventory_records(script, tmp_path, case):
    directory, _ = publish_bundle(tmp_path)
    inventory = read_json(directory / OUTPUTS)
    match case:
        case 'absent_record':
            del inventory[SUPPORT]
        case 'bad_record':
            inventory[SUPPORT] = 'record'
        case 'bool_size':
            inventory[SUPPORT]['size'] = True
        case 'negative_size':
            inventory[SUPPORT]['size'] = -1
        case 'bad_digest':
            inventory[SUPPORT]['sha256'] = 'A' * 64
        case 'bool_rows':
            inventory[SUPPORT]['rows'] = False
    pin = write_inventory(directory, inventory)
    with pytest.raises(script.Refused, match='^inventory$'):
        script.open_bundle(tmp_path, RUN_ID, pin)


def test_authenticated_extra_inventory_entries_are_ignored(script, tmp_path):
    directory, _ = publish_bundle(tmp_path)
    inventory = read_json(directory / OUTPUTS)
    inventory['targets_allocated_area_mix.parquet'] = {'size': 57, 'sha256': 'a' * 64}
    pin = write_inventory(directory, inventory)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    assert (bundle.directory, bundle.run_id, bundle.outputs_sha256) == (directory, RUN_ID, pin)
    assert bundle.files == {name: inventory[name] for name in MEMBERS}
    assert set(bundle.file_stats) == set(MEMBERS) | {OUTPUTS}
    assert bundle.target_rows == {product.product_id: 0 for product in PRODUCTS}


@pytest.mark.parametrize('case', [
    'run_id', 'schema_version', 'missing_product', 'duplicate_product', 'wrong_years',
    'bool_divisor', 'bool_count', 'negative_count', 'table_rows',
])
def test_report_identity_and_roster(script, tmp_path, case):
    directory, _ = publish_bundle(tmp_path)
    file = directory / REPORT
    report = read_json(file)
    products = report['products']
    match case:
        case 'run_id' | 'schema_version':
            report[case] = 'different'
        case 'missing_product':
            products.pop()
        case 'duplicate_product':
            products[-1] = products[0]
        case 'wrong_years':
            products[0]['product']['years'] = [2024]
        case 'bool_divisor':
            next(row for row in products if row['product']['pool_divisor'] == 1
                 )['product']['pool_divisor'] = True
        case 'bool_count':
            products[0]['target_rows'] = False
        case 'negative_count':
            products[0]['target_rows'] = -1
        case 'table_rows':
            report['tables'][Path(SUPPORT).stem]['rows'] = 1
    target_io.write_json(file, report)
    with pytest.raises(script.Refused, match='^report_identity$'):
        script.open_bundle(tmp_path, RUN_ID, repin(directory))


@pytest.mark.parametrize(('name', 'malformation'), [
    (SUPPORT, 'missing_count'), (SUPPORT, 'count_type'), (OBSERVED, 'se_type'),
    (CANONICAL, 'column_order'), (CANONICAL, 'bad_footer'),
])
def test_projected_input_schema(script, tmp_path, name, malformation):
    directory, _ = publish_bundle(tmp_path)
    file = directory / name
    inventory = read_json(directory / OUTPUTS)
    frame = pl.read_parquet(file)
    if malformation == 'bad_footer':
        file.write_bytes(b'not a parquet')
        inventory[name].update(size=file.stat().st_size, sha256=manifest.sha256_file(file))
    else:
        match malformation:
            case 'missing_count':
                frame = frame.drop('n_unweighted')
            case 'count_type':
                frame = frame.cast({'n_unweighted': pl.Int64})
            case 'se_type':
                frame = frame.cast({'se': pl.Float32})
            case 'column_order':
                frame = frame.select(frame.columns[::-1])
        frame.write_parquet(file)
        inventory[name] = target_io.file_record(file)
    pin = write_inventory(directory, inventory)
    with pytest.raises(script.Refused, match='^schema$'):
        script.open_bundle(tmp_path, RUN_ID, pin)


@pytest.mark.parametrize('name', [REPORT, OUTPUTS])
def test_input_identity_recheck(script, tmp_path, name):
    directory, pin = publish_bundle(tmp_path)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    file = directory / name
    replacement = directory / 'replacement'
    replacement.write_bytes(file.read_bytes())
    replacement.replace(file)
    with pytest.raises(script.Refused, match='^member_identity$'):
        script.recheck_bundle(bundle)


@pytest.mark.parametrize('name', MEMBERS)
@pytest.mark.parametrize('case', ['same_size', 'changed_size', 'absent', 'symlink', 'directory'])
def test_member_identity(script, tmp_path, name, case):
    directory, pin = publish_bundle(tmp_path)
    file = directory / name
    match case:
        case 'same_size':
            content = file.read_bytes()
            file.write_bytes(bytes([content[0] ^ 1]) + content[1:])
        case 'changed_size':
            with file.open('ab') as member:
                member.write(b'x')
        case 'absent':
            file.unlink()
        case 'symlink':
            alternate = directory / 'alternate'
            file.rename(alternate)
            file.symlink_to(alternate)
        case 'directory':
            file.unlink()
            file.mkdir()
    with pytest.raises(script.Refused, match='^member_identity$'):
        script.open_bundle(tmp_path, RUN_ID, pin)


def test_partition_ranges_include_either_side(script, tmp_path):
    base = {'view': 'observed', 'family': 'staffing_pattern', 'unit_a_type': 'industry'}
    support = [dict(base, unit_a=key) for key in ('C', 'A', 'C')]
    observed = [{'family': base['family'], 'unit_a_type': base['unit_a_type'], 'unit_a': key}
                for key in ('C', 'B')]
    _, pin = publish_bundle(tmp_path, support=support, observed=observed)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    partitions = list(script.iter_partitions(bundle, row_budget=1))
    assert [(support.height, targets.height) for support, targets in partitions] == [
        (1, 0), (0, 1), (2, 1),
    ]
    assert all(set(targets['view']) <= {'observed'} for _, targets in partitions)


def test_partitions_pack_ranges_with_typed_empty_allocated_targets(script, tmp_path):
    base = {'family': 'area_mix', 'unit_a_type': 'county'}
    support = [
        dict(base, view=view, unit_a=key)
        for view, key in [('canonical', 'C'), ('canonical', 'A'), ('allocated_county', 'A')]
    ]
    canonical = [dict(base, unit_a=key) for key in ('A', 'C')]
    _, pin = publish_bundle(tmp_path, support=support, canonical=canonical)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    [(allocated, empty), (native, targets)] = list(script.iter_partitions(bundle, row_budget=4))
    assert allocated['view'].to_list() == ['allocated_county']
    assert empty.is_empty() and empty.schema == targets.schema
    assert set(native['unit_a']) == set(targets['unit_a']) == {'A', 'C'}
    assert targets['view'].to_list() == ['canonical'] * 2
    assert 'cell_mass' not in native.columns and 'n_weighted' not in targets.columns


@pytest.mark.parametrize('key', [None, '', '   '])
@pytest.mark.parametrize('table', ['support', 'canonical'])
def test_partitions_refuse_null_or_blank_keys(script, tmp_path, table, key):
    rows = [{'view': 'canonical', 'family': 'area_mix', 'unit_a_type': 'county', 'unit_a': key}]
    _, pin = publish_bundle(tmp_path, **{table: rows})
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    with pytest.raises(script.Refused, match='^partition_key$'):
        list(script.iter_partitions(bundle))


def test_partition_census_reconciles_authenticated_row_counts(script, tmp_path):
    directory, _ = publish_bundle(tmp_path)
    file = directory / REPORT
    report = read_json(file)
    report['tables'][Path(OBSERVED).stem]['rows'] = 1
    target_io.write_json(file, report)
    inventory = target_io.inventory(directory, MEMBERS)
    inventory[OBSERVED]['rows'] = 1
    pin = write_inventory(directory, inventory)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    with pytest.raises(script.Refused, match='^partition_count$'):
        list(script.iter_partitions(bundle))
