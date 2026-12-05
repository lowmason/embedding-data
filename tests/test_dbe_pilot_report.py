import csv
import json
import subprocess
import sys
from pathlib import Path

from test_dbe_pilot_measure import make_references, refs
from test_dbe_pilot_review import decision, review_files
from test_dbe_pilot_source import make_intake, run_cli

from embedding_data import dbe_pilot_measure as measurement
from embedding_data import target_io
from embedding_data.manifest import sha256_file

def cli(command, run_id, root, *args):
    result = run_cli(command, run_id, '--data-dir', root, *args)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip().partition('=')[2]


def reconcile(run_id, root, pin):
    script = Path(__file__).resolve().parents[1] / 'scripts/reconcile_dbe_pilot.py'
    return subprocess.run(
        [
            sys.executable,
            str(script),
            run_id,
            '--data-dir',
            str(root),
            '--outputs-sha256',
            pin,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_local_fixture_chain_and_independent_reconciliation(tmp_path):
    root = tmp_path / 'data'
    description = 'We haul chilled produce between states in insulated lorries'
    additional = 'Our tractors move frozen cargo across the country'
    certified = '484230 - Refrigerated road hauling'
    intake = make_intake(
        tmp_path,
        [
            ('A', description, '1 Main', 'Albany', 'NY', certified),
            ('A', description, '1 Main', 'Albany', 'NY', certified),
            ('B', description, '2 Main', 'Albany', 'NY', certified),
            ('C', description, '', 'Boston', 'MA', certified),
            ('A', additional, '1 Main', 'Albany', 'NY', certified),
            ('A', '', '1 Main', 'Albany', 'NY', ''),
            ('D', 'Trucking activities', '3 Main', 'Albany', 'NY', certified),
        ],
    )
    snap_pin = cli('import-snapshot', 'snapshot', root, '--intake', intake)
    prepared_pin = cli(
        'prepare', 'review', root, '--snapshot-id', 'snapshot', '--snapshot-sha256', snap_pin
    )
    prepared_dir = root / 'derived/ny_dbe/pilot-work/review'
    with (prepared_dir / 'blind.csv').open(newline='') as packet:
        primary = [
            decision(
                item['item_id'],
                'broader' if 'activities' in item['description'] else 'exact',
                code='484' if 'activities' in item['description'] else '484230',
            )
            for item in csv.DictReader(packet)
        ]
    second_packet = tmp_path / 'second-packet.csv'
    annotation_input = review_files(tmp_path, primary, [], [])
    cli(
        'assign-second',
        'review',
        root,
        '--prepare-sha256',
        prepared_pin,
        '--primary',
        tmp_path / 'primary.jsonl',
        '--out',
        second_packet,
    )
    annotation_input = review_files(
        tmp_path,
        primary,
        [dict(d, reviewer_id='second') for d in primary],
        [],
    )
    frozen_pin = cli(
        'freeze',
        'review',
        root,
        '--prepare-sha256',
        prepared_pin,
        '--review-inputs',
        annotation_input,
    )
    references_file, references_pin = make_references(tmp_path, root)
    copy_packet = tmp_path / 'copy-packet.jsonl'
    cli(
        'copy-review',
        'review',
        root,
        '--review-sha256',
        frozen_pin,
        '--references',
        references_file,
        '--references-sha256',
        references_pin,
        '--out',
        copy_packet,
    )
    copies = [json.loads(line) for line in copy_packet.read_text().splitlines()]
    evidence_file = tmp_path / 'evidence.json'
    publisher = tmp_path / 'publisher-edition.txt'
    publisher.write_text('Fixture: the specified four entries use NAICS 2022.\n')
    target_io.write_json(
        evidence_file,
        {
            'copy_decisions': [
                {'hit_id': hit['hit_id'], 'status': 'independent', 'reason': 'shared terms'}
                for hit in copies
            ],
            'certification_artifacts': {
                'edition': {
                    'path': str(publisher),
                    'sha256': sha256_file(publisher),
                    'size': publisher.stat().st_size,
                    'kind': 'publisher_document',
                    'source_locator': 'https://example.org/edition',
                    'retrieved_at': '2026-12-05T12:00:00Z',
                }
            },
            'edition_records': [
                {
                    'row_id': f'snapshot:{n}',
                    'ordinal': 1,
                    'vintage': 2022,
                    'locator': 'paragraph 1',
                    'artifact_role': 'edition',
                    'scope': f'fixture row {n}, ordinal 1',
                }
                for n in (1, 2, 4, 5)
            ],
        },
    )
    costs_file = tmp_path / 'costs.json'
    target_io.write_json(
        costs_file,
        {
            'elapsed_seconds': 200,
            'reviewer_hours': 8.0,
            'adjudicator_hours': 1.0,
            'compute_seconds': 20,
            'storage_bytes': 1024,
            'direct_spend_usd': 0,
        },
    )
    inputs = tmp_path / 'inputs.json'
    target_io.write_json(
        inputs,
        {
            'snapshot_id': 'snapshot',
            'snapshot_sha256': snap_pin,
            'review_id': 'review',
            'prepare_sha256': prepared_pin,
            'review_sha256': frozen_pin,
            'references': {'path': str(references_file), 'sha256': references_pin},
            'evidence': {'path': str(evidence_file), 'sha256': sha256_file(evidence_file)},
            'costs': {'path': str(costs_file), 'sha256': sha256_file(costs_file)},
        },
    )
    original_refs = (tmp_path / 'references.jsonl').read_bytes()
    (tmp_path / 'references.jsonl').write_bytes(b'changed reviewer references')
    refused = run_cli('measure', 'bad-reference', '--data-dir', root, '--run-inputs', inputs)
    assert refused.returncode == 2
    assert 'frozen review member pin mismatch' in refused.stderr
    (tmp_path / 'references.jsonl').write_bytes(original_refs)
    run_id = 'fixture-pilot'
    output_pin = cli('measure', run_id, root, '--run-inputs', inputs)
    run = root / f'derived/ny_dbe/pilot/{run_id}'
    report_file = run / 'report.json'
    summary = json.loads(report_file.read_text())
    with (run / 'per_code.csv').open(newline='') as per_code:
        unused, used = list(csv.DictReader(per_code))
    assert summary['denominator'] == 5
    assert (summary['text_only_exact_n'], summary['verified_pair_n']) == (4, 3)
    assert (summary['confirmed_denominator'], summary['confirmed_verified_n']) == (4, 2)
    assert (used['exact_texts'], used['verified_texts']) == ('2', '2')
    assert (used['exact_confirmed_firms'], used['verified_confirmed_firms']) == ('2', '1')
    assert (used['exact_provisional_units'], used['verified_provisional_units']) == ('1', '1')
    assert unused['exact_units'] == unused['verified_units'] == '0'
    assert summary['aggregate_publication_permitted'] is False
    check = run_cli('verify', run_id, '--data-dir', root, '--outputs-sha256', output_pin)
    assert (check.returncode, check.stdout.strip()) == (0, 'equal')
    independent = reconcile(run_id, root, output_pin)
    assert (independent.returncode, independent.stdout.strip()) == (0, 'equal'), (
        independent.stderr
    )
    invalid_pin = run_cli('verify', run_id, '--data-dir', root, '--outputs-sha256', '0' * 64)
    assert invalid_pin.returncode == 2

    unit_file = run / 'units.jsonl'
    original_units = unit_file.read_bytes()
    original_report = report_file.read_bytes()
    units = [json.loads(line) for line in original_units.splitlines()]
    changed = next(unit for unit in units if unit['primary_failure'] == 'edition_unresolved')
    changed['flags'] = ['certification_absent']
    changed['primary_failure'] = 'certification_absent'
    unit_file.write_text(''.join(json.dumps(unit) + '\n' for unit in units))
    summary['primary_failure_counts']['edition_unresolved'] -= 1
    summary['primary_failure_counts']['certification_absent'] += 1
    target_io.write_json(report_file, summary)
    target_io.write_json(
        run / 'outputs.json',
        target_io.inventory(
            run,
            ['report.json', 'units.jsonl', 'per_code.csv', 'inputs.json'],
        ),
    )
    result = reconcile(run_id, root, sha256_file(run / 'outputs.json'))
    assert result.returncode == 1 and 'loss reason' in result.stderr
    unit_file.write_bytes(original_units)
    report_file.write_bytes(original_report)
    summary = json.loads(original_report)
    summary['verified_pair_n'] = 4
    summary['verified_pair_yield'] = 0.8
    target_io.write_json(report_file, summary)
    target_io.write_json(
        run / 'outputs.json',
        target_io.inventory(
            run,
            ['report.json', 'units.jsonl', 'per_code.csv', 'inputs.json'],
        ),
    )
    rehashed_pin = sha256_file(run / 'outputs.json')
    assert reconcile(run_id, root, rehashed_pin).returncode == 1


def test_empty_denominator_rates_are_undefined():
    empty_summary, per_code = measurement.summarize([], refs(), {})
    assert empty_summary['text_only_exact_rate'] is None
    assert empty_summary['verified_pair_yield'] is None
    assert {row['verified_units'] for row in per_code} == {0}
