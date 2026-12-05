import csv
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from test_dbe_qualification_measure import build_run
from test_dbe_qualification_source import firm, invoke

from embedding_data import target_io
from embedding_data.manifest import sha256_file

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/reconcile_dbe_qualification.py'


def independently_reconcile(root, pin):
    return subprocess.run(
        [sys.executable, str(SCRIPT), 'run', '--data-dir', str(root), '--outputs-sha256', pin],
        capture_output=True, text=True, check=False,
    )


def repin_output(run):
    names = ['inputs.json', 'report.json', 'per_code.csv', 'units.jsonl']
    records = target_io.inventory(run, names)
    target_io.write_json(run / 'outputs.json', records)
    return sha256_file(run / 'outputs.json')


def repin_swapped_sample(work, run, descriptions):
    sample_file = work / 'sample.json'
    sample = json.loads(sample_file.read_text())
    selected = {unit['row_ids'][0] for unit in sample['units']}
    number, = set(range(2, 203)) - {int(row.split(':')[1]) for row in selected}
    first = sample['units'][0]
    first['row_ids'] = [f'snapshot:{number}']
    first['key'][2] = descriptions[number - 2].casefold()
    target_io.write_json(sample_file, sample)

    prepare_file = work / 'prepare.json'
    prepared = json.loads(prepare_file.read_text())
    prepared['qualification_inventory']['sample.json'] = target_io.file_record(sample_file)
    target_io.write_json(prepare_file, prepared)
    frozen_file = work / 'frozen/review.json'
    frozen = json.loads(frozen_file.read_text())
    frozen['prepare_sha256'] = sha256_file(prepare_file)
    target_io.write_json(frozen_file, frozen)
    inputs_file = run / 'inputs.json'
    inputs = json.loads(inputs_file.read_text())
    inputs['inputs']['prepare_sha256'] = sha256_file(prepare_file)
    inputs['inputs']['review_sha256'] = sha256_file(frozen_file)
    target_io.write_json(inputs_file, inputs)
    return repin_output(run)


def test_independent_reconcile_detects_consistent_rehash(tmp_path):
    descriptions = [
        f'Synthetic freight {sha256(str(i).encode()).hexdigest()}' for i in range(201)
    ]
    root, work, run, pin = build_run(tmp_path, [firm(text) for text in descriptions])
    result = independently_reconcile(root, pin)
    assert (result.returncode, result.stdout.strip()) == (0, 'equal'), result.stderr
    text_measures = json.loads((run / 'report.json').read_text())
    assert text_measures['eligible_units'] == 201
    assert text_measures['verified_pair_n'] == 200

    table = run / 'per_code.csv'
    original = table.read_text()
    with table.open(newline='') as file:
        rows = list(csv.DictReader(file))
    rows[-1]['verified_units'] = str(int(rows[-1]['verified_units']) - 1)
    with table.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    result = independently_reconcile(root, repin_output(run))
    assert result.returncode == 1
    assert 'per-code' in result.stderr
    table.write_text(original)

    result = independently_reconcile(root, repin_swapped_sample(work, run, descriptions))
    assert result.returncode == 1
    assert 'sample' in result.stderr


def test_reconcile_shared_address_with_unrelated_corporate_names(tmp_path):
    root, _, run, pin = build_run(tmp_path, [
        firm('Ship chilled produce through southwestern states', firm_id=None, name='Atlas Corp'),
        firm('Haul frozen seafood past state borders', firm_id=None, name='Birch Corp'),
    ])
    report = json.loads((run / 'report.json').read_text())
    assert report['confirmed_firms'] == 2
    result = independently_reconcile(root, pin)
    assert (result.returncode, result.stdout.strip()) == (0, 'equal'), result.stderr


def test_verifiers_refuse_rehashed_review_coverage(tmp_path):
    root, work, run, _ = build_run(tmp_path, [firm('Haul chilled fruit through Arizona')])
    frozen = work / 'frozen/review.json'
    review_receipt = json.loads(frozen.read_text())
    review_receipt['coverage']['second'] = 777
    target_io.write_json(frozen, review_receipt)
    inputs = run / 'inputs.json'
    stored = json.loads(inputs.read_text())
    stored['inputs']['review_sha256'] = sha256_file(frozen)
    target_io.write_json(inputs, stored)
    report = run / 'report.json'
    stored_report = json.loads(report.read_text())
    stored_report['review_coverage']['second'] = 777
    target_io.write_json(report, stored_report)
    pin = repin_output(run)
    independent = independently_reconcile(root, pin)
    replay = invoke(root, 'verify', 'run', '--outputs-sha256', pin)
    assert (independent.returncode, replay.returncode) == (1, 2)
    assert 'frozen review coverage' in independent.stderr
    assert 'frozen review coverage' in replay.stderr
