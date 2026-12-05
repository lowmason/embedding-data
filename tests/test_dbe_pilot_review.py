import csv
import json
from pathlib import Path

import pytest

from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_pilot_source as source
from embedding_data.manifest import sha256_file

def snapshot(rows):
    return source.Snapshot(
        rows,
        [],
        {
            'snapshot_id': 'fixture',
            'permissions': [{'action': 'annotate', 'fields': ['*'], 'status': 'supported'}],
        },
    )


def row(number, text, firm='Fixture Haulers LLC', address='1 First St'):
    return source.Row(f'fixture:{number}', text, firm, (address, 'Albany', 'NY'), None, '')


def decision(item_id, outcome='broader', role='primary', code='484'):
    return {
        'item_id': item_id,
        'reviewer_id': role,
        'outcome': outcome,
        'code': code,
        'candidates': [],
        'reference': f'census:{code}' if code else '',
        'reason': 'fixture decision',
    }


def review_files(tmp_path, primary, second, adjudication, *, second_role='second'):
    roles = {'primary': 'primary', 'second': second_role, 'adjudicator': 'adjudicator'}
    members = {}
    files = {
        'primary': primary,
        'second': second,
        'adjudication': adjudication,
        'references': [
            {'reference_id': 'census:484', 'code': '484', 'locator': 'fixture'},
            {'reference_id': 'census:484230', 'code': '484230', 'locator': 'fixture'},
            {'reference_id': 'census:484110', 'code': '484110', 'locator': 'fixture'},
        ],
        'time': [{'reviewer_id': 'primary', 'hours': 1.0}],
    }
    for name, rows in files.items():
        path = tmp_path / f'{name}.jsonl'
        path.unlink(missing_ok=True)
        source.write_jsonl(path, rows)
        members[name] = {'path': str(path), 'sha256': sha256_file(path)}
    path = tmp_path / 'review-inputs.json'
    path.write_text(json.dumps({'roles': roles, 'rubric': review.RUBRIC, 'members': members}))
    return path


def test_blind_projection_redacts_identifiers_without_erasing_activity(tmp_path):
    text = 'Fixture Haulers LLC hauls 123456 pounds of freight. NAICS 484230'
    work = tmp_path / 'work'
    pin = review.prepare_review(
        snapshot(
            [
                row(1, text),
                row(2, text.upper(), firm='Other Firm'),
                row(3, 'NAICS 484230', address='2 Second St'),
                row(4, '   '),
            ]
        ),
        work,
        None,
    )
    prepared = review.load_prepared(work, pin)
    with (work / 'blind.csv').open(newline='') as stream:
        blind = csv.DictReader(stream)
        packet = list(blind)
        assert blind.fieldnames == ['item_id', 'description']
    reviewer_text = next(
        item['description'] for item in packet if 'pounds' in item['description']
    )
    assert 'Fixture Haulers LLC' not in reviewer_text
    assert 'NAICS 484230' not in reviewer_text
    assert '123456 pounds' in reviewer_text
    assert len(packet) == 2
    assert prepared.assignments[0]['item_id'] == prepared.assignments[1]['item_id']
    assert prepared.linkage[0]['status'] == 'possible'
    empty_id = next(item['item_id'] for item in packet if not item['description'].strip())
    primary = [decision(item['item_id'], 'unmapped', code=None) for item in packet]
    refs = review_files(
        tmp_path, primary, [dict(d, reviewer_id='second') for d in primary], []
    )
    frozen_pin = review.freeze_review(work, pin, refs)
    assert review.load_frozen(work, frozen_pin).annotations[empty_id]['outcome'] == 'unmapped'


def test_confirmed_miss_expands_second_queue_and_blocks_incomplete_freeze(tmp_path):
    work = tmp_path / 'work'
    pin = review.prepare_review(
        snapshot([row(n, f'Trucking service {n}') for n in range(1, 26)]), work, None
    )
    prepared = review.load_prepared(work, pin)
    primary = [decision(item_id) for item_id in prepared.items]
    review_files(tmp_path, primary, [], [])
    primary_path = tmp_path / 'primary.jsonl'
    initial = set(review.second_queue(work, pin, primary_path, None))
    missed = min(initial)
    adjudicated = decision(missed, 'exact', 'adjudicator', '484230')
    second = [
        decision(item_id, role='second') for item_id in sorted(initial) if item_id != missed
    ]
    second.append(decision(missed, 'exact', 'second', '484230'))
    inputs = review_files(tmp_path, primary, second, [adjudicated])
    expanded = set(
        review.second_queue(work, pin, primary_path, tmp_path / 'adjudication.jsonl')
    )
    assert initial < expanded
    assert len(initial) == 20
    assert len(expanded) == 25
    with pytest.raises(ValueError, match='missing second review'):
        review.freeze_review(work, pin, inputs)
    second.extend(decision(item_id, role='second') for item_id in sorted(expanded - initial))
    inputs = review_files(tmp_path, primary, second, [adjudicated])
    final = review.load_frozen(work, review.freeze_review(work, pin, inputs))
    assert final.annotations[missed]['code'] == '484230'
    assert final.receipt['coverage']['second'] == 25


def test_unresolved_disagreement_and_reviewer_independence(tmp_path: Path):
    work = tmp_path / 'work'
    pin = review.prepare_review(snapshot([row(1, 'Freight trucking')]), work, None)
    (item_id,) = review.load_prepared(work, pin).items
    primary = [decision(item_id, 'exact', code='484230')]
    second = [decision(item_id, 'exact', 'second', '484110')]
    unresolved = [decision(item_id, 'ambiguous', 'adjudicator', None)]
    inputs = review_files(tmp_path, primary, second, unresolved, second_role='primary')
    with pytest.raises(ValueError, match='independent'):
        review.freeze_review(work, pin, inputs)
    inputs = review_files(tmp_path, primary, second, unresolved)
    final = review.load_frozen(work, review.freeze_review(work, pin, inputs))
    assert final.annotations[item_id]['outcome'] == 'ambiguous'
    assert final.annotations[item_id]['code'] is None


def test_embedded_code_lists_and_leading_codes_are_masked(tmp_path):
    work = tmp_path / 'work'
    prepared = snapshot(
        [
            row(1, 'NAICS 484230, 484110. Hauls 123456 pounds of food.'),
            row(2, '484230 - Refrigerated hauling across states.'),
        ]
    )
    pin = review.prepare_review(prepared, work, None)
    text = ' '.join(review.load_prepared(work, pin).items.values())
    assert '484230' not in text and '484110' not in text
    assert '123456 pounds' in text
    assert 'Refrigerated hauling' in text


def test_partial_annotation_permission_blocks_linkage_and_certification(tmp_path):
    work = tmp_path / 'work'
    prepared = snapshot([row(1, 'Hauls freight')])
    prepared.receipt['permissions'] = [
        {'action': 'annotate', 'fields': ['business_description'], 'status': 'supported'},
        {
            'action': 'annotate',
            'fields': ['company_name', 'commodity_codes'],
            'status': 'unresolved',
        },
    ]
    with pytest.raises(ValueError, match='annotation permission is insufficient'):
        review.prepare_review(prepared, work, None)
    assert not work.exists()
