'''Synthetic, authenticated Stage 9 bundles for denominator group eligibility.'''

import importlib
import json
import math
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from acs_mapping_fixtures import forbid_external_access
from test_measure_acs_headline_minimum_count import (
    OUTPUTS,
    REPORT,
    RUN_ID,
    SHARE,
    TOTAL,
    FixtureRows,
    read_json,
    repin,
    snapshot,
)

from embedding_data import target_io
from embedding_data.acs_target_contract import PRODUCTS

SELECTED_IDS = (
    '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79',
    '8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb',
    '62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48',
    'b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330',
    'ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9',
    '03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a',
)
PRODUCT_BY_ID = {product.product_id: product for product in PRODUCTS}
OBSERVED_STAFFING, CANONICAL_STAFFING = [PRODUCT_BY_ID[pid] for pid in SELECTED_IDS[:2]]
PRIVATE_STAFFING = next(
    p for p in PRODUCTS if p.family == OBSERVED_STAFFING.family
    and p.view == OBSERVED_STAFFING.view and p.evidence_policy == 'strict'
    and p.base_universe == 'private_wage_salary'
)
SENSITIVITY_STAFFING = next(
    p for p in PRODUCTS if p.family == OBSERVED_STAFFING.family
    and p.view == OBSERVED_STAFFING.view and p.evidence_policy == 'sensitivity'
    and p.base_universe == OBSERVED_STAFFING.base_universe
)
ALLOCATED = next(p for p in PRODUCTS if p.view == 'allocated_county')
ABOVE_LIMIT = math.nextafter(0.30, math.inf)


@pytest.fixture
def eligibility(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    return importlib.import_module('scripts.measure_acs_headline_eligibility')


def _argv(root, pin):
    return ['--data-dir', str(root), '--run', RUN_ID, '--outputs-sha256', pin]


def _run(root, pin, **environment):
    return subprocess.run(
        [sys.executable, '-m', 'scripts.measure_acs_headline_eligibility', *_argv(root, pin)],
        check=False, capture_output=True, text=True, env={**os.environ, **environment},
    )


def _assert_refusal(eligibility, root, pin, reason, capsys):
    assert eligibility.main(_argv(root, pin)) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == f'ACS headline eligibility refused ({reason})\n'


def test_coverage_boundaries(eligibility, tmp_path):
    rows = FixtureRows()
    for count, se in [(2, None), (3, 0.0), (5, ABOVE_LIMIT)]:
        rows.add_cell(OBSERVED_STAFFING, SHARE, count, value=1.0, se=se)
    for index in range(8):
        rows.add_cell(OBSERVED_STAFFING, SHARE, 4, se=0.30, unit_a=f'fixture_group_{index}')
    for _ in range(2):
        rows.add_cell(OBSERVED_STAFFING, SHARE, 4, se=0.30, unit_a='fixture_group_two')

    _, pin = rows.publish(tmp_path / 'exact')
    products = eligibility.measure(tmp_path / 'exact', RUN_ID, pin)['products']
    row = products[OBSERVED_STAFFING.product_id]
    assert row['denominator_groups'] == {'published': 10, 'retained': 9, 'retained_share': 0.9}
    assert row['histogram'] == [1, 8, 1]
    assert row['groups_with_two_or_more'] == {'count': 1, 'share': 0.1}
    assert row['cells'] == {'published': 13, 'retained': 10, 'retained_share': 10 / 13}
    assert row['unweighted_support'] == {'published': 50, 'retained': 40, 'retained_share': 0.8}
    assert row['precision'] == dict(
        precision_passes=10, undefined_se=1, zero_se=1, rse_above_limit=1,
    )
    assert row['meets_coverage'] is True

    empty = products[CANONICAL_STAFFING.product_id]
    for name in ('denominator_groups', 'cells', 'unweighted_support'):
        assert empty[name] == {'published': 0, 'retained': 0, 'retained_share': None}
    assert empty['histogram'] == [0]
    assert empty['groups_with_two_or_more'] == {'count': 0, 'share': None}
    assert empty['precision'] == dict(
        precision_passes=0, undefined_se=0, zero_se=0, rse_above_limit=0,
    )
    assert empty['meets_coverage'] is False

    rows.targets['observed'][3]['se'] = ABOVE_LIMIT
    _, changed_pin = rows.publish(tmp_path / 'below')
    command = _run(tmp_path / 'below', changed_pin)
    assert command.returncode == 0
    assert command.stderr == ''
    changed = json.loads(command.stdout)['products'][OBSERVED_STAFFING.product_id]
    assert changed['denominator_groups'] == {'published': 10, 'retained': 8, 'retained_share': 0.8}
    assert changed['histogram'] == [2, 7, 1]
    assert changed['meets_coverage'] is False


def test_typed_groups_and_selected_scope(eligibility, tmp_path):
    rows = FixtureRows()
    label = 'fixture_shared_group_label'
    rows.add_cell(OBSERVED_STAFFING, SHARE, 3, components=(0, 3), unit_a=label)
    rows.add_cell(OBSERVED_STAFFING, SHARE, 1, unit_a=label)
    alternative = rows.targets['observed'][0]['unit_b']
    for cell in (*rows.support[-3:], rows.targets['observed'][-1]):
        cell.update(unit_b=alternative, unit_b_type='fixture_other_cell_type')
    rows.add_cell(
        OBSERVED_STAFFING, SHARE, 2, unit_a=label, unit_a_type='fixture_other_group_type',
        value=0.20, se=0.08,
    )
    largest = 2**64 - 1
    for _ in range(2):
        rows.add_cell(CANONICAL_STAFFING, SHARE, largest, unit_a=label)
    rows.add_cell(OBSERVED_STAFFING, TOTAL, 41, unit_a=label)
    rows.add_cell(OBSERVED_STAFFING, SHARE, 1, point_status='nonpositive_denominator')
    rows.support.append(dict(
        rows.support[0], record_kind='denominator_status', n_unweighted=0,
        point_status='nonpositive_denominator', se_status='undefined_point',
        unit_b_type=None, unit_b=None,
    ))
    for product in (PRIVATE_STAFFING, SENSITIVITY_STAFFING, ALLOCATED):
        rows.add_cell(product, SHARE, 43, unit_a=label)

    _, pin = rows.publish(tmp_path)
    products = eligibility.measure(tmp_path, RUN_ID, pin)['products']
    assert set(products) == set(SELECTED_IDS)
    result_fields = {
        'denominator_groups', 'histogram', 'groups_with_two_or_more', 'cells',
        'unweighted_support', 'precision', 'meets_coverage',
    }
    for product_id, row in products.items():
        product = PRODUCT_BY_ID[product_id]
        metadata = dict(asdict(product), years=list(product.years), measure=SHARE)
        assert {key: row[key] for key in metadata} == metadata
        assert set(row) == metadata.keys() | result_fields
    observed = products[OBSERVED_STAFFING.product_id]
    assert observed['histogram'] == [1, 0, 1]
    assert observed['denominator_groups'] == {'published': 2, 'retained': 1, 'retained_share': 0.5}
    assert observed['cells'] == {'published': 3, 'retained': 2, 'retained_share': 2 / 3}
    assert observed['unweighted_support'] == {
        'published': 6, 'retained': 4, 'retained_share': 2 / 3,
    }
    assert observed['precision']['rse_above_limit'] == 1
    canonical = products[CANONICAL_STAFFING.product_id]
    assert canonical['histogram'] == [0, 0, 1]
    assert canonical['unweighted_support'] == {
        'published': 2 * largest, 'retained': 2 * largest, 'retained_share': 1.0,
    }


@pytest.mark.parametrize(('case', 'reason'), [
    ('target_only', 'calibration_key'),
    ('support_only', 'calibration_key'),
    ('duplicate_target', 'calibration_key'),
    ('duplicate_support', 'calibration_key'),
    ('count_mismatch', 'calibration_count'),
    ('se_availability', 'calibration_se'),
    ('substituted_support_product', 'support_consistency'),
    ('substituted_report_product', 'report_identity'),
    ('unselected_report_count', 'report_count'),
    ('unselected_physical_count', 'report_count'),
])
def test_pinned_reader_refusals(eligibility, tmp_path, capsys, case, reason):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 3)
    rows.add_cell(PRIVATE_STAFFING, TOTAL, 4)
    rows.add_cell(SENSITIVITY_STAFFING, SHARE, 5)
    rows.add_cell(ALLOCATED, TOTAL, 7)
    targets = rows.targets['observed']
    match case:
        case 'target_only':
            rows.support = rows.support[3:]
        case 'support_only':
            # This strict private-worker total is outside the six selected strata.
            targets.pop(1)
        case 'duplicate_target':
            targets.append(targets[0].copy())
        case 'duplicate_support':
            rows.support.append(rows.support[0].copy())
        case 'count_mismatch':
            targets[0]['n_unweighted'] += 1
        case 'se_availability':
            targets[0].update(se=None, se_method='none')
        case 'substituted_support_product':
            rows.support[0]['product_id'] = CANONICAL_STAFFING.product_id
        case 'unselected_physical_count':
            targets[-1]['universe'] = 'private_wage_salary:sensitivity'

    directory, pin = rows.publish(tmp_path)
    if case in ('substituted_report_product', 'unselected_report_count'):
        report = read_json(directory / REPORT)
        product = next(
            r for r in report['products'] if r['product']['product_id'] == ALLOCATED.product_id
        )
        if case == 'unselected_report_count':
            product['target_rows'] += 1
        else:
            product['product']['dimension'] = 'fixture_invalid_dimension'
        target_io.write_json(directory / REPORT, report)
        pin = repin(directory)
    _assert_refusal(eligibility, tmp_path, pin, reason, capsys)


@pytest.mark.parametrize(('field', 'value'), [
    ('value', math.nan),
    ('value', math.inf),
    ('value', 0.0),
    ('value', -1.0),
    ('se', math.nan),
    ('se', math.inf),
    ('se', -0.1),
    ('se_method', 'none'),
    ('se', None),
])
def test_invalid_eligibility_cells(eligibility, tmp_path, capsys, field, value):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 3)
    rows.targets['observed'][0][field] = value
    _, pin = rows.publish(tmp_path)
    _assert_refusal(eligibility, tmp_path, pin, 'target_fields', capsys)


@pytest.mark.parametrize('change', [
    {'family': 'area_mix'}, {'dimension': 'industry'}, {'view': 'canonical'},
    {'base_universe': 'private_wage_salary'}, {'evidence_policy': 'sensitivity'},
    {'years': (2024,)},
])
def test_refuse_changed_selected_registry(eligibility, tmp_path, monkeypatch, capsys, change):
    _, pin = FixtureRows().publish(tmp_path)
    products = tuple(
        replace(p, **change) if p == OBSERVED_STAFFING else p for p in PRODUCTS
    )
    monkeypatch.setattr(eligibility, 'PRODUCTS', products)
    _assert_refusal(eligibility, tmp_path, pin, 'product_scope', capsys)


@pytest.mark.parametrize(('case', 'reason'), [
    ('detached_pin', 'pin'),
    ('changed_member', 'member_identity'),
    ('replaced_member_after_final_partition', 'member_identity'),
])
def test_cli_authentication_and_identity(eligibility, tmp_path, monkeypatch, capsys, case, reason):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 3)
    directory, pin = rows.publish(tmp_path)
    report = directory / REPORT
    if case == 'detached_pin':
        pin = '0' * 64
    elif case == 'changed_member':
        original = report.read_bytes()
        report.write_bytes(original.replace(b'fixture_acs_stage9', b'fixture_acs_stage8'))
        assert report.read_bytes() != original
    else:
        partitions = eligibility.stage28.iter_partitions

        def read_then_replace(bundle):
            yield from partitions(bundle)
            replacement = directory / 'replacement'
            replacement.write_bytes(report.read_bytes())
            replacement.replace(report)

        monkeypatch.setattr(eligibility.stage28, 'iter_partitions', read_then_replace)
    _assert_refusal(eligibility, tmp_path, pin, reason, capsys)


def test_deterministic_eligibility_receipt(eligibility, tmp_path, monkeypatch):
    rows = FixtureRows()
    for product in (OBSERVED_STAFFING, CANONICAL_STAFFING):
        for index in range(4):
            rows.add_cell(product, SHARE, index + 1, unit_a='fixture_group_first', se=0.30)
            rows.add_cell(product, SHARE, index + 2, unit_a='fixture_group_second', se=0.50)
    root = tmp_path / 'original'
    directory, pin = rows.publish(root)
    initial = snapshot(directory)
    first = _run(root, pin, POLARS_MAX_THREADS='1', PYTHONHASHSEED='1')
    second = _run(root, pin, POLARS_MAX_THREADS='2', PYTHONHASHSEED='2')
    assert first.returncode == second.returncode == 0
    assert first.stderr == second.stderr == ''
    assert first.stdout == second.stdout
    receipt = json.loads(first.stdout)
    assert first.stdout == json.dumps(receipt, sort_keys=True, allow_nan=False) + '\n'
    assert set(receipt) == {'schema_version', 'inputs', 'rule', 'products'}
    assert receipt['schema_version'] == 'acs-headline-eligibility-v1'
    assert receipt['rule'] == {
        'max_relative_se': 0.30, 'coverage_numerator': 9, 'coverage_denominator': 10,
    }
    assert receipt['inputs'] == {
        'run_id': RUN_ID, 'outputs_sha256': pin,
        'files': {
            name: {field: record[field] for field in ('size', 'sha256')}
            for name, record in read_json(directory / OUTPUTS).items()
        },
    }
    identifiers = ('fixture_group_', 'fixture_cell_', '"unit_a"', '"unit_b"', '"value"', '"se"')
    for identifier in identifiers:
        assert identifier not in first.stdout

    reversed_root = tmp_path / 'reversed'
    reversed_directory, reversed_pin = rows.publish(reversed_root, reverse=True)
    assert reversed_pin != pin
    reversed_initial = snapshot(reversed_directory)
    reversed_command = _run(reversed_root, reversed_pin)
    assert reversed_command.returncode == 0
    reversed_receipt = json.loads(reversed_command.stdout)
    output_without_inputs = {key: value for key, value in receipt.items() if key != 'inputs'}
    del reversed_receipt['inputs']
    assert reversed_receipt == output_without_inputs

    partitions = eligibility.stage28.iter_partitions

    def small_partitions(bundle):
        return partitions(bundle, row_budget=1)

    forbid_external_access(monkeypatch)
    monkeypatch.setattr(eligibility.stage28, 'iter_partitions', small_partitions)
    assert eligibility.measure(root, RUN_ID, pin) == receipt
    assert snapshot(directory) == initial
    assert snapshot(reversed_directory) == reversed_initial


def test_repeated_histogram_bins_across_partitions(eligibility, tmp_path, monkeypatch):
    industry = PRODUCT_BY_ID[SELECTED_IDS[2]]
    occupation = PRODUCT_BY_ID[SELECTED_IDS[4]]
    rows = FixtureRows()
    for index in range(3):
        label = f'fixture_workplace_{index}'
        rows.add_cell(industry, SHARE, 2, unit_a=label, se=0.30)
        rows.add_cell(occupation, SHARE, 3, unit_a=label, se=ABOVE_LIMIT)
    _, pin = rows.publish(tmp_path)
    partitions = eligibility.stage28.iter_partitions

    def small_partitions(bundle):
        return partitions(bundle, row_budget=1)

    monkeypatch.setattr(eligibility.stage28, 'iter_partitions', small_partitions)
    products = eligibility.measure(tmp_path, RUN_ID, pin)['products']
    passing = products[industry.product_id]
    failing = products[occupation.product_id]
    assert passing['histogram'] == [0, 3]
    assert passing['cells'] == {'published': 3, 'retained': 3, 'retained_share': 1.0}
    assert passing['unweighted_support'] == {'published': 6, 'retained': 6, 'retained_share': 1.0}
    assert failing['histogram'] == [3]
    assert failing['cells'] == {'published': 3, 'retained': 0, 'retained_share': 0.0}
    assert failing['unweighted_support'] == {'published': 9, 'retained': 0, 'retained_share': 0.0}
