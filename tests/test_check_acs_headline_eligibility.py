'''Exercise the independent checker with synthetic authenticated target files.'''

import importlib
import json
import math
import subprocess
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from test_measure_acs_headline_eligibility import (
    CANONICAL_STAFFING,
    OBSERVED_STAFFING,
    PRIVATE_STAFFING,
    PRODUCT_BY_ID,
    SELECTED_IDS,
    SENSITIVITY_STAFFING,
)
from test_measure_acs_headline_minimum_count import (
    OBSERVED,
    OUTPUTS,
    RUN_ID,
    SHARE,
    TOTAL,
    FixtureRows,
)

from embedding_data.acs_target_contract import PRODUCTS

R5_RUN = 'stage9_acs_targets_20261126_r5'
R5_PIN = '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26'
R5_COUNTS = (
    (48345, 2547252, 11399, 0, 0, 36946),
    (418, 24641, 79, 0, 0, 339),
    (161478, 1974424, 22207, 0, 0, 139271),
    (3704, 22579, 667, 0, 26, 3011),
    (276514, 1974424, 24999, 0, 0, 251515),
    (195955, 1272830, 15594, 0, 0, 180361),
)


@pytest.fixture
def checker(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    return importlib.import_module('scripts.check_acs_headline_eligibility')


def sample_rows():
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 2, unit_a='fixture_uncovered', se=0.1, value=0.20)
    for group, alternatives in enumerate((1, 1, 2, 4)):
        for k in range(alternatives):
            rows.add_cell(
                OBSERVED_STAFFING, SHARE, 3, unit_a=f'fixture_group_{group // 2}',
                unit_a_type=f'fixture_type_{group % 2}', value=0.5, se=0.15,
            )
            # Identical alternative labels with distinct endpoint types are distinct choices.
            for row in (*rows.support[-3:], rows.targets['observed'][-1]):
                row.update(unit_b='fixture_alternative', unit_b_type=f'fixture_alt_type_{k}')
    for count, se in ((5, None), (7, 0.0)):
        rows.add_cell(
            OBSERVED_STAFFING, SHARE, count, unit_a='fixture_group_0',
            unit_a_type='fixture_type_0', se=se,
        )
    for i in range(10):
        rows.add_cell(
            CANONICAL_STAFFING, SHARE, 2**64 - 1, unit_a=f'fixture_group_{i}',
            se=math.nextafter(0.30, math.inf) if i == 9 else 0.30,
        )
    for product, measure in ((PRIVATE_STAFFING, SHARE), (SENSITIVITY_STAFFING, SHARE),
                             (OBSERVED_STAFFING, TOTAL)):
        rows.add_cell(product, measure, 17)
    return rows


def measure(root, pin):
    primary = importlib.import_module('scripts.measure_acs_headline_eligibility')
    return primary.measure(root, RUN_ID, pin)


@pytest.fixture
def sample(checker, tmp_path):
    directory, pin = sample_rows().publish(tmp_path)
    return directory, pin, measure(tmp_path, pin)


def argv(root, pin, receipt_path):
    return ['--data-dir', str(root), '--run', RUN_ID, '--outputs-sha256', pin,
            '--receipt', str(receipt_path)]


def write_receipt(root, receipt):
    path = root / 'receipt.json'
    path.write_text(json.dumps(receipt), encoding='utf-8')
    return path


def receipt_inputs(directory, pin):
    inventory = json.loads((directory / OUTPUTS).read_text())
    return {
        'run_id': RUN_ID, 'outputs_sha256': pin,
        'files': {name: {'size': record['size'], 'sha256': record['sha256']}
                  for name, record in inventory.items()},
    }


def test_target_batches_and_physical_views(checker, tmp_path, monkeypatch):
    monkeypatch.setattr(checker, 'BATCH_SIZE', 2)
    rows = sample_rows()
    for reverse in (False, True):
        root = tmp_path / str(reverse)
        _, pin = rows.publish(root, reverse=reverse)
        receipt = measure(root, pin)
        observed = receipt['products'][OBSERVED_STAFFING.product_id]
        assert observed['histogram'] == [1, 2, 1, 0, 1]
        assert observed['cells'] == {'published': 11, 'retained': 8, 'retained_share': 8 / 11}
        assert observed['unweighted_support']['retained'] == 24
        assert observed['precision'] == dict(
            precision_passes=8, undefined_se=1, zero_se=1, rse_above_limit=1,
        )
        assert observed['meets_coverage'] is False
        canonical = receipt['products'][CANONICAL_STAFFING.product_id]
        assert canonical['histogram'] == [1, 9]
        assert canonical['unweighted_support']['retained'] == 9 * (2**64 - 1)
        assert canonical['meets_coverage'] is True
        assert checker.check(root, RUN_ID, pin, receipt) is None
        process = subprocess.run(
            [sys.executable, '-m', 'scripts.check_acs_headline_eligibility',
             *argv(root, pin, write_receipt(root, receipt))],
            capture_output=True, text=True, check=False,
        )
        assert process.returncode == 0
        assert json.loads(process.stdout) == {'equal': True, 'products': 6}
        assert process.stderr == ''


def test_control_rejects_redistributed_alternatives(checker, sample, tmp_path, capsys):
    _, pin, receipt = sample
    row = receipt['products'][OBSERVED_STAFFING.product_id]
    assert row['histogram'] == [1, 2, 1, 0, 1]
    row['histogram'] = [1, 2, 0, 2]
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, receipt))) == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility mismatch (histogram)\n'


@pytest.mark.parametrize('change', [
    'pin', 'file_size', 'rule', 'schema_version', 'omitted_empty', 'extra_private_field',
    'metadata', 'measure', 'support', 'cells', 'groups', 'multiple', 'precision', 'fraction',
    'coverage', 'bool_as_count', 'number_as_bool', 'empty_fraction',
])
def test_complete_receipt_comparison(checker, sample, tmp_path, change, capsys):
    _, pin, receipt = sample
    products = receipt['products']
    row = products[OBSERVED_STAFFING.product_id]
    empty = products[SELECTED_IDS[-1]]
    match change:
        case 'pin':
            receipt['inputs']['outputs_sha256'] = '0' * 64
        case 'file_size':
            receipt['inputs']['files'][OBSERVED]['size'] += 1
        case 'rule':
            receipt['rule']['max_relative_se'] = 0.31
        case 'schema_version':
            receipt['schema_version'] += 'changed'
        case 'omitted_empty':
            del products[SELECTED_IDS[-1]]
        case 'extra_private_field':
            row['fixture_private_name'] = 'fixture_private_value'
        case 'metadata':
            row['years'].reverse()
        case 'measure':
            row['measure'] = TOTAL
        case 'support':
            row['unweighted_support']['retained'] += 1
        case 'cells':
            row['cells']['published'] += 1
        case 'groups':
            row['denominator_groups']['retained'] += 1
        case 'multiple':
            row['groups_with_two_or_more']['count'] += 1
        case 'precision':
            row['precision']['zero_se'] += 1
        case 'fraction':
            row['groups_with_two_or_more']['share'] = 0.0
        case 'coverage':
            row['meets_coverage'] = True
        case 'bool_as_count':
            row['precision']['zero_se'] = True
        case 'number_as_bool':
            row['meets_coverage'] = 0
        case 'empty_fraction':
            empty['unweighted_support']['retained_share'] = 0.0
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, receipt))) == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'mismatch' in captured.err and 'fixture_' not in captured.err


@pytest.mark.parametrize('payload', [
    None, b'{', b'[]', b'\xff', b'{"a": 0, "a": 1}', b'{"a": NaN}', b'{"a": 1e999}',
])
def test_malformed_receipts(checker, tmp_path, capsys, payload):
    _, pin = FixtureRows().publish(tmp_path)
    path = tmp_path / 'receipt.json'
    if payload is not None:
        path.write_bytes(payload)
    assert checker.main(argv(tmp_path, pin, path)) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (receipt)\n'


@pytest.mark.parametrize('change', ['detached_pin', 'changed_file', 'replaced_after_scan'])
def test_file_identity(checker, sample, tmp_path, monkeypatch, capsys, change):
    directory, pin, receipt = sample
    file = directory / OBSERVED
    if change == 'detached_pin':
        pin = 'f' * 64
    elif change == 'changed_file':
        with file.open('ab') as stream:
            stream.write(b'fixture_change')
    else:
        scan = checker._scan_targets

        def scan_and_replace(*args):
            result = scan(*args)
            backup = file.with_suffix('.new')
            backup.write_bytes(file.read_bytes())
            backup.replace(file)
            return result

        monkeypatch.setattr(checker, '_scan_targets', scan_and_replace)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, receipt))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'refused' in captured.err and 'fixture_' not in captured.err


@pytest.mark.parametrize(('field', 'bad_value'), [
    ('value', None), ('value', math.nan), ('value', math.inf), ('value', 0.0),
    ('value', -1.0), ('se', math.nan), ('se', math.inf), ('se', -0.1),
    ('se_method', 'none'), ('se', None), ('n_unweighted', 0), ('n_unweighted', None),
    ('unit_a', ' '), ('unit_b_type', None), ('flags', []),
])
def test_invalid_selected_cells(checker, tmp_path, capsys, field, bad_value):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 2)
    rows.targets['observed'][0][field] = bad_value
    _, pin = rows.publish(tmp_path)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, {}))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (target_fields)\n'


@pytest.mark.parametrize(('change', 'reason'), [
    ('duplicate_pass', 'duplicate_target'), ('missing_target', 'target_rows'),
])
def test_native_target_counts(checker, tmp_path, capsys, change, reason):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 1)
    rows.add_cell(OBSERVED_STAFFING, SHARE, 1)
    if change == 'duplicate_pass':
        rows.targets['observed'][1] = rows.targets['observed'][0].copy()
    else:
        rows.targets['observed'].pop()
    _, pin = rows.publish(tmp_path)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, {}))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == f'ACS headline eligibility refused ({reason})\n'


def test_misfiled_target(checker, tmp_path, capsys):
    rows = FixtureRows()
    rows.add_cell(CANONICAL_STAFFING, SHARE, 2)
    rows.targets['observed'].append(rows.targets['canonical'].pop())
    _, pin = rows.publish(tmp_path)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, {}))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (target_scope)\n'


def test_changed_selected_registry(checker, tmp_path, monkeypatch, capsys):
    _, pin = FixtureRows().publish(tmp_path)
    altered = tuple(replace(p, years=(2024,)) if p == OBSERVED_STAFFING else p for p in PRODUCTS)
    monkeypatch.setattr(checker, 'PRODUCTS', altered)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, {}))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (product_scope)\n'


@pytest.mark.parametrize('index', range(6))
def test_published_reference(checker, index):
    products = {}
    for pid, (cells, support, passes, undefined, zero, above) in zip(
        SELECTED_IDS, R5_COUNTS, strict=True,
    ):
        products[pid] = {
            'cells': {'published': cells},
            'unweighted_support': {'published': support},
            'precision': dict(precision_passes=passes, undefined_se=undefined,
                              zero_se=zero, rse_above_limit=above),
        }
    checker._check_published_counts(R5_RUN, R5_PIN, products)
    changed = deepcopy(products)
    fields = [('cells', 'published'), ('unweighted_support', 'published'),
              ('precision', 'precision_passes'), ('precision', 'zero_se'),
              ('precision', 'undefined_se'), ('precision', 'rse_above_limit')]
    outer, inner = fields[index]
    changed[SELECTED_IDS[index]][outer][inner] += 1
    with pytest.raises(checker.Mismatch, match='published_reference'):
        checker._check_published_counts(R5_RUN, R5_PIN, changed)
    checker._check_published_counts(RUN_ID, R5_PIN, changed)
    checker._check_published_counts(R5_RUN, '0' * 64, changed)

def test_reference_applies_to_matched_bundle(checker, sample, tmp_path, monkeypatch, capsys):
    _, pin, receipt = sample
    monkeypatch.setattr(checker, 'R5_RUN', RUN_ID)
    monkeypatch.setattr(checker, 'R5_PIN', pin)
    assert checker.main(argv(tmp_path, pin, write_receipt(tmp_path, receipt))) == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility mismatch (published_reference)\n'


@pytest.mark.parametrize(('first_se', 'second_se'), [
    (0.4, 0.4), (0.1, 0.4), (0.4, 0.1),
])
def test_duplicate_typed_alternative_across_batches(
    checker, tmp_path, monkeypatch, capsys, first_se, second_se,
):
    rows = FixtureRows()
    rows.add_cell(OBSERVED_STAFFING, SHARE, 2, unit_a='fixture_repeat', se=first_se)
    rows.add_cell(OBSERVED_STAFFING, SHARE, 7, unit_a='fixture_other')
    rows.add_cell(OBSERVED_STAFFING, SHARE, 2, unit_a='fixture_repeat', se=second_se)
    original = tmp_path / 'original'
    _, original_pin = rows.publish(original)
    receipt = measure(original, original_pin)

    first, _, second = rows.targets['observed']
    second.update(unit_b_type=first['unit_b_type'], unit_b=first['unit_b'])
    altered = tmp_path / 'altered'
    directory, pin = rows.publish(altered)
    receipt['inputs'] = receipt_inputs(directory, pin)
    monkeypatch.setattr(checker, 'BATCH_SIZE', 1)
    assert checker.main(argv(altered, pin, write_receipt(altered, receipt))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (duplicate_target)\n'


@pytest.mark.parametrize('bad_measure', ['unknown', None])
@pytest.mark.parametrize('measure_name', [TOTAL, SHARE])
@pytest.mark.parametrize('product', [OBSERVED_STAFFING, CANONICAL_STAFFING, PRIVATE_STAFFING],
                         ids=['observed', 'canonical', 'private'])
def test_refuse_invalid_native_measure(
    checker, tmp_path, capsys, product, measure_name, bad_measure,
):
    rows = FixtureRows()
    rows.add_cell(product, measure_name, 3)
    original = tmp_path / 'original'
    _, original_pin = rows.publish(original)
    receipt = measure(original, original_pin)

    rows.targets[product.view][0]['measure'] = bad_measure
    altered = tmp_path / 'altered'
    directory, pin = rows.publish(altered)
    receipt['inputs'] = receipt_inputs(directory, pin)
    assert checker.main(argv(altered, pin, write_receipt(altered, receipt))) == 2
    captured = capsys.readouterr()
    assert captured.out == ''
    assert captured.err == 'ACS headline eligibility refused (target_measure)\n'


def test_workplace_strata_and_one_record_boundary(checker, tmp_path):
    # Each entry gives the group, unweighted support, point and SE of a published share.
    cells = (
        [('A', 1, 0.5, 0.15), ('B', 11, 1.0, 0.4)],
        [('A', 3, 1.0, 0.1), ('A', 4, 1.0, 0.2), ('A', 8, 1.0, 0.4)],
        [('A', 2, 1.0, 0.1), ('B', 7, 1.0, 0.2), ('C', 3, 1.0, None)],
        [('A', 8, 1.0, 0.1), ('A', 9, 1.0, 0.1), ('A', 10, 1.0, 0.2), ('B', 4, 1.0, 0.3)],
    )
    expected = (
        ('industry', 'observed', [1, 1], 1, 1),
        ('industry', 'canonical', [0, 0, 1], 2, 7),
        ('occupation', 'observed', [1, 2], 2, 9),
        ('occupation', 'canonical', [0, 1, 0, 1], 4, 31),
    )
    workplace_ids = SELECTED_IDS[2:]
    rows = FixtureRows()
    for product_id, shares in zip(workplace_ids, cells, strict=True):
        for group, count, value, se in shares:
            rows.add_cell(
                PRODUCT_BY_ID[product_id], SHARE, count, unit_a=group, value=value, se=se,
            )
    _, pin = rows.publish(tmp_path)
    receipt = measure(tmp_path, pin)
    for product_id, (dimension, view, histogram, n_cells, support) in zip(
        workplace_ids, expected, strict=True,
    ):
        row = receipt['products'][product_id]
        assert (row['family'], row['dimension'], row['view']) == ('area_mix', dimension, view)
        assert row['histogram'] == histogram
        assert row['cells']['retained'] == n_cells
        assert row['unweighted_support']['retained'] == support
    assert checker.check(tmp_path, RUN_ID, pin, receipt) is None
