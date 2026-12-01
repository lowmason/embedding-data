'''Synthetic, authenticated Stage 9 bundles for the headline count measurement.'''

import importlib.util
import json
import math
import os
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import polars as pl
import pytest
from acs_mapping_fixtures import forbid_external_access

from embedding_data import manifest, target_io
from embedding_data.acs_target_contract import (
    MEASURES,
    PRODUCTS,
    SCHEMA_VERSION,
    SUPPORT_SCHEMA,
)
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


TOTAL, SHARE = MEASURES
STRICT_PRODUCTS = tuple(
    p for p in PRODUCTS if p.evidence_policy == 'strict' and p.view in {'observed', 'canonical'}
)
STAFFING = tuple(p for p in STRICT_PRODUCTS if p.family == 'staffing_pattern')


class FixtureRows:
    def __init__(self):
        self.support = []
        self.targets = {'observed': [], 'canonical': []}
        self.cell_number = 0

    def add_cell(
        self, product, measure, count, *, value=1.0, se=0.1, components=None,
        unit_a='feature:fixture_group:fixture_group_a', unit_a_type='fixture_group',
        point_status='defined',
    ):
        self.cell_number += 1
        metadata = {
            'source': 'acs', 'family': product.family, 'unit_a_type': unit_a_type,
            'unit_a': unit_a, 'unit_b_type': 'fixture_cell',
            'unit_b': f'feature:fixture_cell:fixture_cell_{self.cell_number}',
            'measure': measure, 'sample_set': product.sample_set, 'vintage': product.vintage,
            'universe': f'{product.base_universe}:{product.evidence_policy}',
            'flags': ['size_gate_pending'],
        }
        se_status = 'defined' if se is not None else 'undefined_replicates'
        if point_status == 'nonpositive_denominator':
            se_status = 'undefined_point'
        if components is None:
            components = (count,) + (0,) * (len(product.years) - 1)
        for year, component_count in zip((0, *product.years), (count, *components), strict=True):
            self.support.append(dict(
                metadata, view=product.view, product_id=product.product_id,
                pool_divisor=product.pool_divisor, component_year=year, record_kind='cell',
                n_unweighted=component_count, point_status=point_status, se_status=se_status,
            ))
        if point_status == 'defined' and product.view in self.targets:
            self.targets[product.view].append(dict(
                metadata, n_unweighted=count, value=value, se=se, n_weighted=value,
                se_method='replicate' if se is not None else 'none',
            ))

    def publish(self, root, *, reverse=False):
        rows = {'support': self.support, **self.targets}
        if reverse:
            rows = {name: values[::-1] for name, values in rows.items()}
        return publish_bundle(root, **rows)


def staffing_bands(bands, *, products=STAFFING):
    rows = FixtureRows()
    for product in products:
        for measure in MEASURES:
            for count, total, passes in bands:
                for index in range(total):
                    rows.add_cell(product, measure, count, se=0.1 if index < passes else 0.5)
    return rows


def run_measurement(root, pin, **environment):
    return subprocess.run(
        [sys.executable, str(SCRIPT), '--data-dir', str(root), '--run', RUN_ID,
         '--outputs-sha256', pin],
        check=False, capture_output=True, text=True, env={**os.environ, **environment},
    )


def assert_refusal(command, reason):
    assert command.returncode == 2
    assert command.stdout == ''
    assert command.stderr == f'ACS headline minimum count refused ({reason})\n'


def test_support_distributions_keep_diagnostic_grains(script, tmp_path):
    native = STAFFING[0]
    migration = next(p for p in STRICT_PRODUCTS if p.family == 'migration_flow')
    allocated = next(p for p in PRODUCTS if p.view == 'allocated_county')
    sensitivity = next(p for p in PRODUCTS if p.family == native.family
                       and p.view == native.view and p.evidence_policy == 'sensitivity')
    rows = FixtureRows()
    rows.add_cell(native, SHARE, 3, components=(0, 3))
    rows.add_cell(native, SHARE, 1, components=(1, 0), point_status='nonpositive_denominator')
    rows.add_cell(native, TOTAL, 0, point_status='no_positive_cell_mass')
    rows.support.append(dict(
        rows.support[0], record_kind='denominator_status', n_unweighted=0,
        point_status='nonpositive_denominator', se_status='undefined_point',
        unit_b_type=None, unit_b=None,
    ))
    rows.add_cell(migration, SHARE, 4)
    rows.add_cell(allocated, SHARE, 3)
    rows.add_cell(sensitivity, SHARE, 3)
    _, pin = rows.publish(tmp_path)
    result = script.measure(tmp_path, RUN_ID, pin)

    measures = result['products'][native.product_id]['measures']
    native_share = measures[SHARE]
    assert native_share['pooled_defined'] == {
        'rows': 1, 'n_unweighted_sum': 3, 'n_min': 3, 'n_max': 3,
        'base_bins': [
            {'lower': 1, 'upper_exclusive': 2, 'rows': 0, 'n_unweighted_sum': 0},
            {'lower': 2, 'upper_exclusive': 4, 'rows': 1, 'n_unweighted_sum': 3},
        ],
    }
    assert native_share['annual_components'][0] == {
        'component_year': 2023, 'rows': 2, 'zero_person_rows': 1, 'n_unweighted_sum': 1,
    }
    assert native_share['denominator_status'][0] == {'component_year': 0, 'rows': 1}
    assert native_share['pooled_undefined_cells']['nonpositive_denominator'] == 1
    assert measures[TOTAL]['pooled_undefined_cells']['no_positive_cell_mass'] == 1
    assert measures[TOTAL]['pooled_defined'] == {
        'rows': 0, 'n_unweighted_sum': 0, 'n_min': None, 'n_max': None, 'base_bins': [],
    }
    migration_share = result['products'][migration.product_id]['measures'][SHARE]
    assert migration_share['annual_components'] == [
        {'component_year': 2024, 'rows': 1, 'n_unweighted_sum': 4, 'zero_person_rows': 0},
    ]
    for diagnostic in (allocated, sensitivity):
        measures = result['products'][diagnostic.product_id]['measures']
        assert measures[SHARE]['pooled_defined']['rows'] == 1
        assert diagnostic.product_id not in result['families'][diagnostic.family]['strata']
    assert len(result['products']) == 50
    for family, count in [
        ('staffing_pattern', 4), ('area_mix', 8), ('commuting_flow', 2), ('migration_flow', 2),
    ]:
        strata = result['families'][family]['strata']
        assert len(strata) == count
        assert all(set(product) == set(MEASURES) for product in strata.values())


@pytest.mark.parametrize('case', [
    'support_only', 'target_only', 'duplicate_support', 'different_se_method', 'different_unit_b',
])
def test_calibration_key_refusals(tmp_path, case):
    rows = FixtureRows()
    rows.add_cell(STAFFING[0], SHARE, 3)
    rows.add_cell(STAFFING[0], SHARE, 3, unit_a='feature:fixture_group:fixture_group_b')
    targets = rows.targets['observed']
    match case:
        case 'support_only':
            targets.pop()
        case 'target_only':
            rows.support = [row for row in rows.support if row['unit_a'] != targets[-1]['unit_a']]
        case 'duplicate_support':
            rows.support.append(rows.support[0].copy())
        case 'different_se_method':
            targets.append(dict(targets[0], se=None, se_method='none'))
        case 'different_unit_b':
            targets[-1]['unit_b'] = 'feature:fixture_cell:fixture_cell_extra'
    _, pin = rows.publish(tmp_path)
    assert_refusal(run_measurement(tmp_path, pin), 'calibration_key')


def test_empty_declared_strata_block_a_minimum(tmp_path):
    rows = staffing_bands([(1, 50, 50)], products=STAFFING[:-1])
    _, pin = rows.publish(tmp_path)
    command = run_measurement(tmp_path, pin)
    assert command.returncode == 1
    family = json.loads(command.stdout)['families']['staffing_pattern']
    assert family['status'] == 'insufficient_support'
    assert family['proposed_minimum'] is None
    for stratum in family['strata'][STAFFING[-1].product_id].values():
        assert stratum['base_precision'][0]['rows'] == 0
        assert stratum['merged_precision'] == []
        assert stratum['coverage'] is None


def test_sparse_tail_can_remove_the_minimum(tmp_path):
    rows = staffing_bands([(1, 50, 50), (2, 50, 45), (4, 5, 0)])
    _, pin = rows.publish(tmp_path)
    command = run_measurement(tmp_path, pin)
    assert command.returncode == 1
    family = json.loads(command.stdout)['families']['staffing_pattern']
    assert family['status'] == 'highest_band_fails'
    assert family['proposed_minimum'] is None
    assert family['merged_bands'] == [
        {'lower': 1, 'upper_exclusive': 2, 'band_passes': True},
        {'lower': 2, 'upper_exclusive': None, 'band_passes': False},
    ]
    band = family['strata'][STAFFING[0].product_id][SHARE]['merged_precision'][-1]
    assert (band['rows'], band['precision_passes']) == (55, 45)


@pytest.mark.parametrize(('case', 'reason'), [
    ('report_allocated_count', 'report_count'),
    ('support_product_metadata', 'support_consistency'),
    ('component_year', 'support_consistency'),
    ('zero_person_flag', 'support_consistency'),
    ('zero_defined_count', 'support_consistency'),
    ('missing_support_endpoint', 'support_consistency'),
    ('denominator_endpoint', 'support_consistency'),
    ('denominator_count', 'support_consistency'),
    ('invalid_point_status', 'support_consistency'),
    ('invalid_se_status', 'support_consistency'),
    ('duplicate_component', 'support_consistency'),
    ('target_metadata', 'target_metadata'),
    ('count_mismatch', 'calibration_count'),
    ('se_availability', 'calibration_se'),
    ('zero_point', 'target_fields'),
    ('negative_point', 'target_fields'),
    ('nan_point', 'target_fields'),
    ('infinite_point', 'target_fields'),
    ('negative_se', 'target_fields'),
    ('nan_se', 'target_fields'),
    ('infinite_se', 'target_fields'),
    ('wrong_method', 'target_fields'),
    ('replicate_null', 'target_fields'),
    ('none_defined', 'target_fields'),
    ('missing_target_flag', 'target_fields'),
])
def test_invalid_measurement_inputs(tmp_path, case, reason):
    rows = FixtureRows()
    rows.add_cell(STAFFING[0], SHARE, 3, components=(0, 3))
    allocated = next(p for p in PRODUCTS if p.view == 'allocated_county')
    rows.add_cell(allocated, SHARE, 2)
    pooled, zero = rows.support[:2]
    target = rows.targets['observed'][0]
    match case:
        case 'support_product_metadata':
            pooled['pool_divisor'] = 1
        case 'component_year':
            zero['component_year'] = 2022
        case 'zero_person_flag':
            zero['flags'] = []
        case 'zero_defined_count':
            pooled['n_unweighted'] = 0
        case 'missing_support_endpoint':
            pooled['unit_b'] = None
        case 'denominator_endpoint' | 'denominator_count':
            rows.support.append(dict(
                pooled, record_kind='denominator_status',
                point_status='nonpositive_denominator', se_status='undefined_point',
                unit_b_type=None, unit_b='' if case == 'denominator_endpoint' else None,
                n_unweighted=1 if case == 'denominator_count' else 0,
            ))
        case 'invalid_point_status':
            pooled['point_status'] = 'undefined'
        case 'invalid_se_status':
            pooled['se_status'] = 'undefined_point'
        case 'duplicate_component':
            rows.support.append(zero.copy())
        case 'target_metadata':
            target['vintage'] = 'unregistered'
        case 'count_mismatch':
            target['n_unweighted'] += 1
        case 'se_availability':
            target.update(se=None, se_method='none')
        case 'zero_point':
            target['value'] = 0.0
        case 'negative_point':
            target['value'] = -1.0
        case 'nan_point':
            target['value'] = math.nan
        case 'infinite_point':
            target['value'] = math.inf
        case 'negative_se':
            target['se'] = -1.0
        case 'nan_se':
            target['se'] = math.nan
        case 'infinite_se':
            target['se'] = math.inf
        case 'wrong_method':
            target['se_method'] = 'approximate'
        case 'replicate_null':
            target['se'] = None
        case 'none_defined':
            target['se_method'] = 'none'
        case 'missing_target_flag':
            target['flags'] = []
    directory, pin = rows.publish(tmp_path)
    if case == 'report_allocated_count':
        report = read_json(directory / REPORT)
        record = next(r for r in report['products']
                      if r['product']['product_id'] == allocated.product_id)
        record['target_rows'] += 1
        target_io.write_json(directory / REPORT, report)
        pin = repin(directory)
    assert_refusal(run_measurement(tmp_path, pin), reason)


def test_coverage_counts_typed_groups_once_per_stratum(script, tmp_path):
    rows = FixtureRows()
    for product in STAFFING:
        for measure in MEASURES:
            selected = product == STAFFING[0] and measure == TOTAL
            for count, passes in [(1, 44 if selected else 50), (2, 45 if selected else 50)]:
                for index in range(50):
                    second_type = selected and count == 1 and index == 49
                    rows.add_cell(
                        product, measure, count, se=0.1 if index < passes else 0.5,
                        unit_a='fixture_shared_group_label',
                        unit_a_type='fixture_group_b' if second_type else 'fixture_group_a',
                    )
    _, pin = rows.publish(tmp_path)
    family = script.measure(tmp_path, RUN_ID, pin)['families']['staffing_pattern']
    assert family['proposed_minimum'] == 2
    strata = family['strata'][STAFFING[0].product_id]
    assert strata[TOTAL]['coverage'] == {
        'cells': {'published': 100, 'retained': 50, 'retained_share': 0.5},
        'unweighted_support': {'published': 150, 'retained': 100, 'retained_share': 2 / 3},
        'denominator_groups': {'published': 2, 'retained': 1, 'retained_share': 0.5},
        'count_pass_precision_fail': 5,
        'count_fail_precision_pass': 44,
    }
    assert strata[SHARE]['coverage']['denominator_groups'] == {
        'published': 1, 'retained': 1, 'retained_share': 1.0,
    }


def test_precision_boundaries_and_failure_reasons(script, tmp_path):
    rows = FixtureRows()
    for count, se in enumerate((30.0, math.nextafter(30.0, math.inf), 0.0, None), 1):
        rows.add_cell(STAFFING[0], TOTAL, count, value=100.0, se=se)
    rows.add_cell(STAFFING[0], SHARE, 1, value=1.0, se=0.0)
    _, pin = rows.publish(tmp_path)
    family = script.measure(tmp_path, RUN_ID, pin)['families']['staffing_pattern']
    strata = family['strata'][STAFFING[0].product_id]
    bins = strata[TOTAL]['base_precision']
    fields = (
        'lower', 'upper_exclusive', 'rows', 'precision_passes',
        'undefined_se', 'zero_se', 'rse_above_limit',
    )
    assert [tuple(band[name] for name in fields) for band in bins] == [
        (1, 2, 1, 1, 0, 0, 0), (2, 4, 2, 0, 0, 1, 1), (4, 8, 1, 0, 1, 0, 0),
    ]
    assert strata[SHARE]['base_precision'][0]['zero_se'] == 1


def test_integer_count_bins_and_sums_at_uint64_limit(script, tmp_path):
    largest = 2**64 - 1
    rows = staffing_bands([(largest, 50, 50)])
    _, pin = rows.publish(tmp_path)
    result = script.measure(tmp_path, RUN_ID, pin)
    product_id = STAFFING[0].product_id
    pooled = result['products'][product_id]['measures'][TOTAL]['pooled_defined']
    assert (pooled['n_min'], pooled['n_max'], pooled['n_unweighted_sum']) == (
        largest, largest, largest * 50,
    )
    assert pooled['base_bins'][-1] == {
        'lower': 2**63, 'upper_exclusive': 2**64, 'rows': 50,
        'n_unweighted_sum': largest * 50,
    }
    family = result['families']['staffing_pattern']
    assert family['proposed_minimum'] == 1
    coverage = family['strata'][product_id][TOTAL]['coverage']['unweighted_support']
    assert coverage == {'published': largest * 50, 'retained': largest * 50, 'retained_share': 1.0}


def test_band_construction_and_passing_suffix(script, tmp_path):
    rows = staffing_bands([(1, 25, 25), (2, 25, 25), (4, 50, 44), (8, 50, 50), (16, 5, 5)])
    _, pin = rows.publish(tmp_path)
    family = script.measure(tmp_path, RUN_ID, pin)['families']['staffing_pattern']
    assert family['merged_bands'] == [
        {'lower': 1, 'upper_exclusive': 4, 'band_passes': True},
        {'lower': 4, 'upper_exclusive': 8, 'band_passes': False},
        {'lower': 8, 'upper_exclusive': None, 'band_passes': True},
    ]
    assert family['proposed_minimum'] == 8


def test_all_passing_families_propose_one(tmp_path):
    rows = staffing_bands([(1, 50, 50)], products=STRICT_PRODUCTS)
    _, pin = rows.publish(tmp_path)
    command = run_measurement(tmp_path, pin)
    assert command.returncode == 0
    families = json.loads(command.stdout)['families']
    assert [family['proposed_minimum'] for family in families.values()] == [1, 1, 1, 1]
    for family in families.values():
        for product in family['strata'].values():
            for stratum in product.values():
                for field in ('cells', 'unweighted_support', 'denominator_groups'):
                    assert stratum['coverage'][field]['retained_share'] == 1.0


def snapshot(directory):
    return {file.name: file.read_bytes() for file in directory.iterdir()}


def test_deterministic_offline_aggregate_output(script, tmp_path, monkeypatch):
    rows = staffing_bands([(1, 50, 44), (2, 50, 50)])
    first_root = tmp_path / 'original'
    directory, pin = rows.publish(first_root)
    initial = snapshot(directory)
    first = run_measurement(first_root, pin, POLARS_MAX_THREADS='1', PYTHONHASHSEED='1')
    second = run_measurement(first_root, pin, POLARS_MAX_THREADS='3', PYTHONHASHSEED='2')
    assert first.stdout == second.stdout
    assert first.returncode == second.returncode == 1
    assert first.stderr == second.stderr == ''
    assert first.stdout.count('\n') == 1 and first.stdout.endswith('\n')
    aggregate = json.loads(first.stdout)
    assert first.stdout == json.dumps(aggregate, sort_keys=True, allow_nan=False) + '\n'
    assert set(aggregate) == {'schema_version', 'status', 'inputs', 'rule', 'products', 'families'}
    assert aggregate['schema_version'] == 'acs-headline-minimum-count-v1'
    assert aggregate['status'] == 'no_minimum'
    assert aggregate['rule'] == {
        'max_relative_se': 0.30, 'min_rows_per_stratum': 50,
        'pass_numerator': 9, 'pass_denominator': 10,
    }
    assert aggregate['inputs'] == {
        'run_id': RUN_ID, 'outputs_sha256': pin,
        'files': {
            name: {field: record[field] for field in ('size', 'sha256')}
            for name, record in read_json(directory / OUTPUTS).items()
        },
    }
    for encoded in ('fixture_group_', 'fixture_cell_', '"unit_a"', '"unit_b"', '"value"', '"se"'):
        assert encoded not in first.stdout

    reversed_root = tmp_path / 'reversed'
    _, reversed_pin = rows.publish(reversed_root, reverse=True)
    reversed_command = run_measurement(reversed_root, reversed_pin)
    assert reversed_command.returncode == 1
    reversed_aggregate = json.loads(reversed_command.stdout)
    with monkeypatch.context() as offline:
        forbid_external_access(offline)
        assert script.measure(first_root, RUN_ID, pin) == aggregate
    del aggregate['inputs'], reversed_aggregate['inputs']
    assert reversed_aggregate == aggregate
    assert snapshot(directory) == initial


def test_measurement_rechecks_input_identity_after_scanning(script, tmp_path, monkeypatch):
    rows = FixtureRows()
    rows.add_cell(STAFFING[0], TOTAL, 1)
    directory, pin = rows.publish(tmp_path)
    partitions = script.iter_partitions

    def read_then_replace(bundle):
        yield from partitions(bundle)
        report = directory / REPORT
        replacement = directory / 'replacement'
        replacement.write_bytes(report.read_bytes())
        replacement.replace(report)

    monkeypatch.setattr(script, 'iter_partitions', read_then_replace)
    with pytest.raises(script.Refused, match='^member_identity$'):
        script.measure(tmp_path, RUN_ID, pin)
