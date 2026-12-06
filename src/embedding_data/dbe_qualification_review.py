'''Freeze a reproducible sample and prepare Stage 34-compatible blind review.'''

import json
import math
import re
import shutil
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from embedding_data import dbe_pilot_review as review
from embedding_data import manifest, target_io
from embedding_data.dbe_pilot_source import (
    PilotError,
    Snapshot,
    read_jsonl,
    read_pinned_json,
    write_jsonl,
)
from embedding_data.dbe_qualification_source import LAYOUT, load_snapshot

CAP = 200
SEED = 20261205
WORK_ROOT = 'derived/dbe-qualification/work'
EXTRA_MEMBERS = {'sample.json', 'population.jsonl'}


@dataclass(frozen=True)
class Preparation:
    sample: dict
    population: list[dict]
    rows: list[dict]
    entries: list[dict]
    linkage: list[dict]
    assignments: list[dict]
    items: dict[str, str]


def work_directory(data_dir: Path, review_id: str) -> Path:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', review_id):
        raise PilotError('invalid review ID')
    return target_io.relative_file(data_dir, f'{WORK_ROOT}/{review_id}')


def _rank(snapshot_id: str, key: tuple) -> tuple:
    value = json.dumps([SEED, snapshot_id, *key], ensure_ascii=False, separators=(',', ':'))
    return sha256(value.encode()).hexdigest(), key


def project_review(snapshot: Snapshot, link_evidence: Path | None) -> Preparation:
    snapshot_id = snapshot.receipt['snapshot_id']
    links = {link['row_id']: link for link in review._linkage(snapshot, link_evidence)}
    by_text = defaultdict(list)
    units = defaultdict(list)
    keys_by_row = {}
    for row in snapshot.rows:
        text_key = review.exact_key(row.description)
        if not text_key:
            continue
        group = links[row.row_id]['firm_group_id']
        kind, identity = ('confirmed', group) if group else ('provisional', row.row_id)
        unit_key = kind, identity, text_key
        units[unit_key].append(row.row_id)
        by_text[text_key].append(row)
        keys_by_row[row.row_id] = text_key
    selected = sorted(units, key=lambda key: _rank(snapshot_id, key))[:CAP]
    sample = {
        'seed': SEED,
        'cap': CAP,
        'algorithm': 'sha256-json-array-v1',
        'eligible_units': len(units),
        'blank_rows': len(snapshot.rows) - len(keys_by_row),
        'collapsed_rows': len(keys_by_row) - len(units),
        'units': [{'key': list(key), 'row_ids': units[key]} for key in selected],
    }
    population = []
    for key, rows in sorted(by_text.items()):
        identifiers = {
            unicodedata.normalize('NFKC', value)
            for row in rows for value in (row.legal_name, row.firm_id, row.address[0])
            if value
        }
        identities = {
            (('confirmed', group) if (group := links[row.row_id]['firm_group_id'])
             else ('provisional', row.row_id))
            for row in rows
        }
        population.append({
            'key': key,
            'masked': review._mask(rows[0].description, identifiers),
            'identities': [list(identity) for identity in sorted(identities)],
        })
    masked = {item['key']: item['masked'] for item in population}
    sample_texts = sorted(
        {key[2] for key in selected},
        key=lambda key: (sha256(key.encode()).hexdigest(), key),
    )
    item_ids = {key: f'dbe-{number:08d}' for number, key in enumerate(sample_texts, 1)}
    sampled_rows = {row_id for key in selected for row_id in units[key]}
    ordered_rows = [row for row in snapshot.rows if row.row_id in sampled_rows]
    return Preparation(
        sample,
        population,
        [dict(asdict(row), address=list(row.address)) for row in ordered_rows],
        [asdict(entry) for entry in snapshot.entries if entry.row_id in sampled_rows],
        [links[row.row_id] for row in ordered_rows],
        [
            {'row_id': row.row_id, 'description_key': keys_by_row[row.row_id],
             'item_id': item_ids[keys_by_row[row.row_id]]}
            for row in ordered_rows
        ],
        {item_id: masked[key] for key, item_id in item_ids.items()},
    )


def prepare_review(
    snapshot: Snapshot, snapshot_sha256: str, work_dir: Path, link_evidence: Path | None,
) -> str:
    if snapshot.receipt.get('scope') != 'synthetic':
        raise PilotError('review requires a synthetic Arizona snapshot')
    final, stage = target_io.stage(work_dir.parent, work_dir.name, work_dir.parent)
    stage.chmod(0o700)
    try:
        extras = set(EXTRA_MEMBERS)
        pinned_links = None
        if link_evidence is not None:
            pinned_links = stage / 'link-evidence.jsonl'
            shutil.copyfile(link_evidence, pinned_links)
            extras.add(pinned_links.name)
        prepared = project_review(snapshot, pinned_links)
        target_io.write_json(stage / 'sample.json', prepared.sample)
        write_jsonl(stage / 'population.jsonl', prepared.population)
        for role in ('rows', 'entries', 'linkage', 'assignments'):
            write_jsonl(stage / f'{role}.jsonl', getattr(prepared, role))
        review.write_packet(stage / 'blind.csv', prepared.items, list(prepared.items))
        receipt = {
            'layout': LAYOUT,
            'scope': 'synthetic',
            'snapshot_id': snapshot.receipt['snapshot_id'],
            'snapshot_sha256': snapshot_sha256,
            'rubric': review.RUBRIC,
            'empty_items': [item for item, text in prepared.items.items() if not text],
            'inventory': target_io.inventory(stage, sorted(review.WORK_MEMBERS)),
            'qualification_inventory': target_io.inventory(stage, sorted(extras)),
        }
        target_io.write_json(stage / 'prepare.json', receipt)
        stage.rename(final)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return manifest.sha256_file(final / 'prepare.json')


def load_bound_preparation(
    data_dir: Path, work_dir: Path, prepare_sha256: str,
) -> tuple[Snapshot, review.PreparedReview]:
    receipt = read_pinned_json(work_dir / 'prepare.json', prepare_sha256, 'preparation')
    if (receipt['layout'], receipt['scope']) != (LAYOUT, 'synthetic'):
        raise PilotError('preparation is outside the synthetic scope')
    extras = receipt['qualification_inventory']
    if set(extras) not in (EXTRA_MEMBERS, EXTRA_MEMBERS | {'link-evidence.jsonl'}):
        raise PilotError('qualification inventory differs')
    for name, record in extras.items():
        if target_io.file_record(target_io.relative_file(work_dir, name)) != record:
            raise PilotError(f'{name} differs from the preparation pin')
    snapshot = load_snapshot(data_dir, receipt['snapshot_id'], receipt['snapshot_sha256'])
    return snapshot, review.load_prepared(work_dir, prepare_sha256)


def _check_review_logistics(time: list[dict]) -> None:
    if not time:
        raise PilotError('missing synthetic review logistics')
    details = time[0]
    elapsed = details.get('elapsed_seconds')
    if (details.get('review_mode') != 'synthetic'
            or details.get('shared_model_weights') is not False
            or type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0):
        raise PilotError('invalid synthetic review logistics')


def freeze_review(work_dir: Path, prepare_sha256: str, review_inputs: Path) -> str:
    _, files = review._review_inputs(review_inputs)
    _check_review_logistics(read_jsonl(files['time']))
    return review.freeze_review(work_dir, prepare_sha256, review_inputs)


def verify_frozen(prepared: review.PreparedReview, frozen: review.FrozenReview) -> None:
    members = frozen.receipt['members']
    role_files = [Path(members[role]['path']) for role in ('primary', 'second', 'adjudication')]
    primary, second, adjudicated = (
        review._decisions(file, set(prepared.items)) for file in role_files
    )
    disputes = {
        item for item in second if item in primary
        and review._decision_key(primary[item]) != review._decision_key(second[item])
    }
    if set(primary) != set(prepared.items) or set(adjudicated) != disputes:
        raise PilotError('frozen review coverage differs from reviewer decisions')
    required = set(review._required(primary, adjudicated))
    coverage = {
        'primary': len(primary),
        'second': len(second),
        'disagreements': len(disputes),
        'changes': sum(
            review._decision_key(primary[item]) != review._decision_key(result)
            for item, result in adjudicated.items()
        ),
        'required_by_outcome': {
            outcome: sum(primary[item]['outcome'] == outcome for item in required)
            for outcome in review.OUTCOMES
        },
    }
    resolved = {item: adjudicated.get(item, first) for item, first in primary.items()}
    if set(second) != required or coverage != frozen.receipt['coverage']:
        raise PilotError('frozen review coverage differs from reviewer decisions')
    if resolved != frozen.annotations:
        raise PilotError('frozen outcomes differ from reviewer decisions')
    time = read_jsonl(Path(members['time']['path']))
    _check_review_logistics(time)
    if time != frozen.receipt['time']:
        raise PilotError('frozen review logistics differ from pinned ledger')
