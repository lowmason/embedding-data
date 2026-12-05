import csv
import json

from test_dbe_pilot_review import decision
from test_dbe_pilot_review import review_files as legacy_review_files
from test_dbe_qualification_source import cli, firm, intake, invoke

from embedding_data.manifest import sha256_file

def review_files(tmp_path, primary, second, adjudication):
    inputs = legacy_review_files(tmp_path, primary, second, adjudication)
    receipt = json.loads(inputs.read_text())
    time = tmp_path / 'time.jsonl'
    time.write_text(json.dumps({
        'review_mode': 'synthetic',
        'shared_model_weights': False,
        'elapsed_seconds': 3600,
    }) + '\n')
    receipt['members']['time']['sha256'] = sha256_file(time)
    inputs.write_text(json.dumps(receipt))
    return inputs

def prepare(tmp_path, rows):
    root = tmp_path / 'data'
    inputs = intake(tmp_path, rows)
    snapshot_pin = cli(root, 'import-snapshot', 'snapshot', '--intake', inputs)
    prepare_pin = cli(root, 'prepare', 'review', '--snapshot-id', 'snapshot',
                      '--snapshot-sha256', snapshot_pin)
    work = root / 'derived/dbe-qualification/work/review'
    return root, work, snapshot_pin, prepare_pin


def test_sample_cap_and_blind_projection(tmp_path):
    text = 'Fixture Firm and Named Affiliate haul refrigerated food. NAICS 484230.'
    rows = [firm(text), firm(text), firm(text, firm_id='F2', name='Named Affiliate')]
    rows += [
        firm(f'Haul refrigerated cargo on route {i}', firm_id=f'firm-{i}')
        for i in range(205)
    ]
    root, work, snapshot_pin, _ = prepare(tmp_path, rows)
    cli(root, 'prepare', 'repeat', '--snapshot-id', 'snapshot',
        '--snapshot-sha256', snapshot_pin)
    sample = json.loads((work / 'sample.json').read_text())
    repeated = json.loads((work.parent / 'repeat/sample.json').read_text())
    assert sample == repeated
    assert sample['eligible_units'] == 207
    assert sample['collapsed_rows'] == 1
    assert len(sample['units']) == 200
    with (work / 'blind.csv').open(newline='') as file:
        packet = csv.DictReader(file)
        rows = list(packet)
    assert packet.fieldnames == ['item_id', 'description']
    assert len(rows) == len({unit['key'][2] for unit in sample['units']})
    assert any('haul refrigerated food' in row['description'] for row in rows)
    for row in rows:
        assert 'Fixture Firm' not in row['description']
        assert 'Named Affiliate' not in row['description']
        assert '484230' not in row['description']


def test_freeze_requires_expanded_second_pass(tmp_path):
    root, work, _, pin = prepare(tmp_path, [
        firm(f'Refrigerated trucking service zone {i}') for i in range(25)
    ])
    with (work / 'blind.csv').open(newline='') as file:
        primary = [decision(item['item_id']) for item in csv.DictReader(file)]
    review_files(tmp_path, primary, [], [])
    packet = tmp_path / 'second.csv'
    cli(root, 'assign-second', 'review', '--prepare-sha256', pin,
        '--primary', tmp_path / 'primary.jsonl', '--out', packet)
    with packet.open(newline='') as file:
        ids = [row['item_id'] for row in csv.DictReader(file)]
    assert len(ids) == 20
    missed = ids[0]
    second = [decision(item_id, role='second') for item_id in ids[1:]]
    second.append(decision(missed, 'exact', 'second', '484230'))
    inputs = review_files(
        tmp_path, primary, second, [decision(missed, 'exact', 'adjudicator', '484230')],
    )
    result = invoke(root, 'freeze', 'review', '--prepare-sha256', pin, '--review-inputs', inputs)
    assert result.returncode == 2
    assert 'missing second review' in result.stderr
    assert not (work / 'frozen').exists()


def test_freeze_refuses_changed_sample(tmp_path):
    root, work, _, pin = prepare(tmp_path, [firm('Haul refrigerated food')])
    (work / 'sample.json').write_text('{}')
    result = invoke(root, 'assign-second', 'review', '--prepare-sha256', pin,
                    '--primary', tmp_path / 'absent', '--out', tmp_path / 'second.csv')
    assert result.returncode == 2
    assert 'sample.json' in result.stderr


def test_blind_packet_masks_normalized_firm_name(tmp_path):
    name = 'Ａｔｌａｓ Corp'
    _, work, _, _ = prepare(tmp_path, [firm(f'{name} transports chilled fruits', name=name)])
    with (work / 'blind.csv').open(newline='') as file:
        item, = csv.DictReader(file)
    assert item['description'] == 'transports chilled fruits'


def test_freeze_refuses_if_snapshot_is_missing(tmp_path):
    root, work, _, pin = prepare(tmp_path, [firm('Haul refrigerated food')])
    with (work / 'blind.csv').open(newline='') as file:
        primary = [decision(item['item_id']) for item in csv.DictReader(file)]
    inputs = review_files(
        tmp_path, primary, [dict(row, reviewer_id='second') for row in primary], [],
    )
    (root / 'raw/dbe-qualification/snapshot/directory.xlsx').unlink()
    result = invoke(root, 'freeze', 'review', '--prepare-sha256', pin, '--review-inputs', inputs)
    assert result.returncode == 2
    assert not (work / 'frozen').exists()


def test_freeze_requires_fixture_review_logistics(tmp_path):
    root, work, _, pin = prepare(tmp_path, [firm('Haul refrigerated food')])
    with (work / 'blind.csv').open(newline='') as file:
        primary = [decision(item['item_id']) for item in csv.DictReader(file)]
    inputs = legacy_review_files(
        tmp_path, primary, [dict(row, reviewer_id='second') for row in primary], [],
    )
    result = invoke(root, 'freeze', 'review', '--prepare-sha256', pin, '--review-inputs', inputs)
    assert result.returncode == 2
    assert 'review logistics' in result.stderr
    assert not (work / 'frozen').exists()
