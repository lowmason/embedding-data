import csv
import json

from test_dbe_pilot_measure import REFERENCE, make_references, refs
from test_dbe_pilot_review import decision
from test_dbe_qualification_review import prepare, review_files
from test_dbe_qualification_source import cli, firm, invoke

from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_pilot_source, target_io
from embedding_data.dbe_qualification_source import load_snapshot
from embedding_data.manifest import sha256_file

def build_run(tmp_path, rows):
    root, work, snapshot_pin, prepare_pin = prepare(tmp_path, rows)
    with (work / 'blind.csv').open(newline='') as packet:
        primary = [
            decision(item['item_id'], 'exact', code='484230') for item in csv.DictReader(packet)
        ]
    reviewer_inputs = review_files(
        tmp_path, primary, [dict(item, reviewer_id='second') for item in primary], [],
    )
    frozen_pin = cli(root, 'freeze', 'review', '--prepare-sha256', prepare_pin,
                     '--review-inputs', reviewer_inputs)
    references, references_pin = make_references(tmp_path, root)
    queue = tmp_path / 'copy.jsonl'
    cli(root, 'copy-review', 'review', '--review-sha256', frozen_pin,
        '--references', references, '--references-sha256', references_pin, '--out', queue)
    evidence, costs = tmp_path / 'evidence.json', tmp_path / 'costs.json'
    target_io.write_json(evidence, {
        'copy_decisions': [
            {'hit_id': hit['hit_id'], 'status': 'independent', 'reason': 'fixture'}
            for hit in map(json.loads, queue.read_text().splitlines())
        ],
    })
    target_io.write_json(costs, dict.fromkeys((
        'elapsed_seconds', 'reviewer_hours', 'adjudicator_hours', 'compute_seconds',
        'storage_bytes', 'direct_spend_usd',
    ), 0))
    inputs = tmp_path / 'run.json'
    target_io.write_json(inputs, {
        'snapshot_id': 'snapshot',
        'snapshot_sha256': snapshot_pin,
        'review_id': 'review',
        'prepare_sha256': prepare_pin,
        'review_sha256': frozen_pin,
        'references': {'path': str(references), 'sha256': references_pin},
        'evidence': {'path': str(evidence), 'sha256': sha256_file(evidence)},
        'costs': {'path': str(costs), 'sha256': sha256_file(costs)},
    })
    outputs_pin = cli(root, 'measure', 'run', '--run-inputs', inputs)
    return root, work, root / 'derived/dbe-qualification/runs/run', outputs_pin


def test_text_support_and_verified_yield(tmp_path):
    from embedding_data import dbe_qualification_measure as measure

    template = 'Our trailers transport temperature controlled fruit throughout Arizona.'
    shared = 'We carry frozen pallets long distances on regional highways'
    rows = [
        firm('Temperature sensitive tanker freight hauled past state borders'),
        firm(shared, firm_id=None, name='Company P', street=None),
        firm(shared, firm_id=None, name='Company Q', street=None, code=None, edition=None),
        firm('Long distance lorries move medicinal cold storage loads', edition=None),
        firm('Hauling intercity chilled floral cargo with insulated trailers', edition='2017'),
        firm(REFERENCE),
        firm(template),
    ]
    root, work, snapshot_pin, prepare_pin = prepare(tmp_path, rows)
    prepared = review.load_prepared(work, prepare_pin)
    frozen = review.FrozenReview({
        item: {'outcome': 'exact', 'code': '484230'} for item in prepared.items
    }, {})
    population = dbe_pilot_source.read_jsonl(work / 'population.jsonl')
    comparison = template.removesuffix('.') + ' daily.'
    population.append({
        'key': review.exact_key(comparison), 'masked': comparison,
        'identities': [['confirmed', 'extra']],
    })
    snapshot = load_snapshot(root, 'snapshot', snapshot_pin)
    references = refs()
    hits = measure.copy_hits(prepared, frozen, references, population, snapshot.entries)
    decisions = [
        {'hit_id': hit.hit_id, 'status': 'template' if hit.matched_text == comparison
         else 'independent', 'reason': 'fixture'}
        for hit in hits
    ]
    units = measure.verify_sample(prepared, frozen, references, hits, decisions)
    report, coverage = measure.legacy.summarize(units, references, {})
    per_code = {row['code']: row for row in coverage}
    assert (report['denominator'], report['text_only_exact_n'], report['verified_pair_n']) == (
        7, 7, 2,
    )
    assert per_code['484230']['verified_units'] == 2
    assert per_code['484230']['verified_confirmed_firms'] == 1
    assert per_code['484110']['exact_units'] == 0
    assert report['primary_failure_counts']['template'] == 1


def test_complete_historical_mapping_can_verify(tmp_path):
    from embedding_data import dbe_qualification_measure as measure

    _, work, _, prepare_pin = prepare(tmp_path, [
        firm('We haul chilled produce through the southwest', code='484110', edition='2017'),
    ])
    prepared = review.load_prepared(work, prepare_pin)
    item, = prepared.items
    frozen = review.FrozenReview({item: {'outcome': 'exact', 'code': '484230'}}, {})
    pair, = measure.verify_sample(prepared, frozen, refs(), [], [])
    assert pair.verified
    assert pair.support[0]['native_code'] == '484110'
    assert pair.support[0]['mapping_evidence'] == ['census:full']


def test_verify_refuses_altered_bundle(tmp_path):
    root, _, run, pin = build_run(tmp_path, [firm('Chilled produce freight across states')])
    assert invoke(root, 'verify', 'run', '--outputs-sha256', pin).stdout.strip() == 'equal'
    (run / 'report.json').write_text('{}')
    assert invoke(root, 'verify', 'run', '--outputs-sha256', pin).returncode == 2


def test_empty_sample_reports_undefined_rates(tmp_path):
    _, _, run, _ = build_run(tmp_path, [firm('', code=None, edition=None)])
    report = json.loads((run / 'report.json').read_text())
    assert report['denominator'] == 0
    assert report['text_only_exact_rate'] is None
    assert report['verified_pair_yield'] is None
