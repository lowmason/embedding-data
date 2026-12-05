'''Firm grouping, description-only review packets, and frozen adjudication.'''

import csv
import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path

from embedding_data import manifest, target_io
from embedding_data.dbe_pilot_source import (
    REQUIRED_FIELDS,
    PilotError,
    Snapshot,
    permitted,
    read_jsonl,
    read_pinned_json,
    write_jsonl,
)

RUBRIC = 'ny-dbe-naics-review-v1'
SEED = 20261205
OUTCOMES = ('exact', 'broader', 'ambiguous', 'unmapped')
PACKET_FIELDS = ('item_id', 'description')
WORK_MEMBERS = {
    'rows.jsonl',
    'entries.jsonl',
    'linkage.jsonl',
    'assignments.jsonl',
    'blind.csv',
}
REVIEW_MEMBERS = {'primary', 'second', 'adjudication', 'references', 'time'}
CODE_TOKEN = re.compile(
    r'(?i)\bNAICS(?:\s+codes?)?\s*[:#-]?\s*[0-9]{2,6}(?!\d)'
    r'(?:\s*[,;/]\s*[0-9]{6}(?!\d|\s+[a-z]))*',
)


@dataclass(frozen=True)
class PreparedReview:
    rows: list[dict]
    entries: list[dict]
    linkage: list[dict]
    assignments: list[dict]
    items: dict[str, str]
    receipt: dict


@dataclass(frozen=True)
class FrozenReview:
    annotations: dict[str, dict]
    receipt: dict


def exact_key(value: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def _group_key(value: str) -> str:
    return ' '.join(re.findall(r'[^\W_]+', exact_key(value)))


def _digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def _name_tokens(name: str) -> set[str]:
    return set(name.split()) - {
        'llc',
        'inc',
        'ltd',
        'corp',
        'corporation',
        'company',
        'co',
        'the',
    }


def _linkage(snapshot: Snapshot, link_evidence: Path | None) -> list[dict]:
    overrides = {}
    row_ids = {row.row_id for row in snapshot.rows}
    if link_evidence is not None:
        for record in read_jsonl(link_evidence):
            row_id = record['row_id']
            if (
                row_id not in row_ids
                or row_id in overrides
                or not record['evidence']
                or not re.fullmatch(r'[\w-]+', record['firm_group_id'])
            ):
                raise PilotError('linkage evidence is incomplete or inconsistent')
            overrides[row_id] = record
    by_name = defaultdict(set)
    by_address = defaultdict(set)
    normalized = {}
    for row in snapshot.rows:
        name = _group_key(row.legal_name)
        address = tuple(_group_key(part) for part in row.address)
        normalized[row.row_id] = name, address
        if name:
            by_name[name].add(address)
        if name and all(address):
            by_address[address].add(name)

    result = []
    for row in snapshot.rows:
        name, address = normalized[row.row_id]
        if row.firm_id:
            group, status, evidence = (
                _digest('firm-id:' + row.firm_id),
                'confirmed',
                'publisher ID',
            )
        elif row.row_id in overrides:
            override = overrides[row.row_id]
            group, status, evidence = (
                override['firm_group_id'],
                'confirmed',
                override['evidence'],
            )
        elif not name or not all(address):
            group, status, evidence = (
                None,
                'unavailable',
                'incomplete name or principal address',
            )
        elif len(by_name[name]) > 1 or any(
            other != name and _name_tokens(other) & _name_tokens(name)
            for other in by_address[address]
        ):
            group, status, evidence = None, 'possible', 'plausible conflicting directory link'
        else:
            group = _digest('directory:' + '|'.join((name, *address)))
            status, evidence = 'confirmed', 'normalized name and principal address'
        result.append(
            {
                'row_id': row.row_id,
                'firm_group_id': group,
                'status': status,
                'evidence': evidence,
            }
        )
    return result


def _mask(text: str, identifiers: set[str]) -> str:
    text = unicodedata.normalize('NFKC', text)
    for name in sorted(identifiers, key=lambda value: (-len(value), value)):
        if name.strip():
            parts = re.split(r'\s+', name.strip())
            pattern = r'(?<!\w)' + r'\s+'.join(map(re.escape, parts)) + r'(?!\w)'
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    text = CODE_TOKEN.sub('', text)
    text = re.sub(r'(?m)^\s*[0-9]{6}\s+[-–:]\s+', '', text)
    if re.fullmatch(r'[\s\d,;:#/-]+', text):
        return ''
    if not any(char.isalpha() for char in text):
        return ''
    return text.strip()


def write_packet(path: Path, items: dict[str, str], queue: list[str]) -> None:
    with path.open('x', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(PACKET_FIELDS)
        writer.writerows((item, items[item]) for item in queue)


def prepare_review(snapshot: Snapshot, work_dir: Path, link_evidence: Path | None) -> str:
    required = set(REQUIRED_FIELDS)
    if field := snapshot.receipt.get('stable_firm_id_field'):
        required.add(field)
    if not permitted(snapshot.receipt['permissions'], 'annotate', required):
        raise PilotError('annotation permission is insufficient')
    linkage = _linkage(snapshot, link_evidence)
    groups = defaultdict(list)
    for row in snapshot.rows:
        key = exact_key(row.description)
        if key:
            groups[key].append(row)
    keys = sorted(groups, key=lambda key: (_digest(key), key))
    by_key = {key: f'dbe-{number:08d}' for number, key in enumerate(keys, 1)}
    items = {}
    masked = []
    empty = []
    for key in keys:
        original = groups[key][0].description
        names = {row.legal_name for row in groups[key]}
        ids = {row.firm_id for row in groups[key] if row.firm_id}
        masked_text = _mask(original, names | ids)
        item_id = by_key[key]
        items[item_id] = masked_text
        if masked_text != original.strip():
            masked.append(item_id)
        if not masked_text:
            empty.append(item_id)
    assignments = []
    for row in snapshot.rows:
        key = exact_key(row.description)
        assignments.append(
            {'row_id': row.row_id, 'description_key': key, 'item_id': by_key.get(key)}
        )
    work_dir.mkdir(parents=True, exist_ok=False, mode=0o700)
    write_jsonl(work_dir / 'rows.jsonl', (asdict(row) for row in snapshot.rows))
    write_jsonl(work_dir / 'entries.jsonl', (asdict(entry) for entry in snapshot.entries))
    write_jsonl(work_dir / 'linkage.jsonl', linkage)
    write_jsonl(work_dir / 'assignments.jsonl', assignments)
    write_packet(work_dir / 'blind.csv', items, list(items))
    receipt = {
        'snapshot_id': snapshot.receipt['snapshot_id'],
        'permissions': snapshot.receipt['permissions'],
        'rubric': RUBRIC,
        'masked_items': masked,
        'empty_items': empty,
        'link_evidence_sha256': manifest.sha256_file(link_evidence) if link_evidence else None,
        'inventory': target_io.inventory(work_dir, sorted(WORK_MEMBERS)),
    }
    target_io.write_json(work_dir / 'prepare.json', receipt)
    return manifest.sha256_file(work_dir / 'prepare.json')


def _authenticate_members(directory: Path, records: dict, names: set[str]) -> None:
    if set(records) != names:
        raise PilotError('review inventory differs')
    for name, recorded in records.items():
        if target_io.file_record(target_io.relative_file(directory, name)) != recorded:
            raise PilotError('review inventory differs')


def load_prepared(work_dir: Path, prepare_sha256: str) -> PreparedReview:
    receipt = read_pinned_json(work_dir / 'prepare.json', prepare_sha256, 'preparation')
    _authenticate_members(work_dir, receipt['inventory'], WORK_MEMBERS)
    with (work_dir / 'blind.csv').open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != PACKET_FIELDS:
            raise PilotError('blind packet columns differ')
        items = {row['item_id']: row['description'] for row in reader}
    return PreparedReview(
        read_jsonl(work_dir / 'rows.jsonl'),
        read_jsonl(work_dir / 'entries.jsonl'),
        read_jsonl(work_dir / 'linkage.jsonl'),
        read_jsonl(work_dir / 'assignments.jsonl'),
        items,
        receipt,
    )


def _decisions(path: Path, allowed: set[str]) -> dict[str, dict]:
    decisions = {}
    for item in read_jsonl(path):
        item_id = item['item_id']
        if item['outcome'] not in OUTCOMES or item_id in decisions or item_id not in allowed:
            raise PilotError('review contains an unknown or repeated decision')
        decisions[item_id] = item
    return decisions


def _required(primary: dict[str, dict], adjudicated: dict[str, dict]) -> list[str]:
    missed = {
        primary[item_id]['outcome']
        for item_id, decision in adjudicated.items()
        if decision['outcome'] == 'exact' and primary[item_id]['outcome'] != 'exact'
    }
    queue = []
    for outcome in OUTCOMES:
        ids = sorted(
            item for item, decision in primary.items() if decision['outcome'] == outcome
        )
        if outcome == 'exact' or outcome in missed:
            queue.extend(ids)
            continue
        limit = min(len(ids), max(20, math.ceil(len(ids) / 10)))
        queue.extend(
            sorted(ids, key=lambda item: (_digest(f'{SEED}:{outcome}:{item}'), item))[:limit]
        )
    return sorted(queue)


def second_queue(
    work_dir: Path, prepare_sha256: str, primary_file: Path, adjudication_file: Path | None
) -> list[str]:
    prepared = load_prepared(work_dir, prepare_sha256)
    ids = set(prepared.items)
    primary = _decisions(primary_file, ids)
    if set(primary) != ids:
        raise PilotError('primary review is incomplete')
    adjudicated = _decisions(adjudication_file, ids) if adjudication_file else {}
    return _required(primary, adjudicated)


def _validate_decision(
    record: dict, role: str, references: dict[str, str], empty: set[str]
) -> None:
    if record['reviewer_id'] != role or not record['reason'].strip():
        raise PilotError('reviewer role or rationale is invalid')
    outcome, code = record['outcome'], record['code']
    if record['item_id'] in empty and outcome != 'unmapped':
        raise PilotError('description without activity wording must be unmapped')
    if outcome in ('exact', 'broader'):
        pattern = r'[0-9]{6}' if outcome == 'exact' else r'[0-9]{2,5}|31-33|44-45|48-49'
        if not isinstance(code, str) or not re.fullmatch(pattern, code):
            raise PilotError('review code does not match the decision level')
        if references.get(record['reference']) != code:
            raise PilotError('review decision lacks a matching pinned reference')
    elif code is not None:
        raise PilotError('ambiguous and unmapped decisions require a null code')
    if not isinstance(record['candidates'], list) or any(
        code not in references.values() for code in record['candidates']
    ):
        raise PilotError('review candidate is outside the reference inventory')


def _review_inputs(path: Path) -> tuple[dict, dict[str, Path]]:
    import json

    payload = json.loads(path.read_text(encoding='utf-8'))
    roles = payload['roles']
    if (
        set(roles) != {'primary', 'second', 'adjudicator'}
        or len(set(roles.values())) != len(roles)
        or not all(roles.values())
    ):
        raise PilotError('review requires independent reviewer roles')
    if payload['rubric'] != RUBRIC or set(payload['members']) != REVIEW_MEMBERS:
        raise PilotError('review input roles or rubric differ')
    files = {}
    for name, member in payload['members'].items():
        file = Path(member['path'])
        if manifest.sha256_file(file) != member['sha256']:
            raise PilotError('review input member pin mismatch')
        files[name] = file
    return payload, files


def _decision_key(record: dict) -> tuple:
    return record['outcome'], record['code'], frozenset(record['candidates'])


def freeze_review(work_dir: Path, prepare_sha256: str, review_inputs: Path) -> str:
    prepared = load_prepared(work_dir, prepare_sha256)
    payload, files = _review_inputs(review_inputs)
    ids = set(prepared.items)
    empty = set(prepared.receipt['empty_items'])
    references = {r['reference_id']: r['code'] for r in read_jsonl(files['references'])}
    primary, second, adjudicated = (
        _decisions(files[role], ids) for role in ('primary', 'second', 'adjudication')
    )
    if set(primary) != ids:
        raise PilotError('primary review is incomplete')
    for label, decisions in zip(
        ('primary', 'second', 'adjudicator'), (primary, second, adjudicated), strict=True
    ):
        for record in decisions.values():
            _validate_decision(record, payload['roles'][label], references, empty)
    disputes = {
        item_id
        for item_id, record in second.items()
        if _decision_key(record) != _decision_key(primary[item_id])
    }
    if set(adjudicated) != disputes:
        raise PilotError('review disagreement needs exactly one blind adjudication')
    required = set(_required(primary, adjudicated))
    if required - set(second):
        raise PilotError('missing second review for required items')
    if set(second) - required:
        raise PilotError('second decisions include items outside the frozen queue')
    resolved = [adjudicated.get(item, primary[item]) for item in sorted(ids)]
    root, stage = target_io.stage(work_dir, 'frozen', work_dir)
    write_jsonl(stage / 'annotations.jsonl', resolved)
    coverage = {
        'primary': len(primary),
        'second': len(second),
        'disagreements': len(disputes),
        'changes': sum(
            _decision_key(primary[item_id]) != _decision_key(record)
            for item_id, record in adjudicated.items()
        ),
        'required_by_outcome': {
            outcome: sum(primary[item]['outcome'] == outcome for item in required)
            for outcome in OUTCOMES
        },
    }
    receipt = {
        'prepare_sha256': prepare_sha256,
        'review_inputs_sha256': manifest.sha256_file(review_inputs),
        'rubric': RUBRIC,
        'seed': SEED,
        'coverage': coverage,
        'roles': payload['roles'],
        'members': payload['members'],
        'time': read_jsonl(files['time']),
        'annotations_sha256': manifest.sha256_file(stage / 'annotations.jsonl'),
    }
    target_io.write_json(stage / 'review.json', receipt)
    stage.rename(root)
    return manifest.sha256_file(root / 'review.json')


def load_frozen(work_dir: Path, review_sha256: str) -> FrozenReview:
    directory = target_io.relative_file(work_dir, 'frozen')
    receipt = read_pinned_json(directory / 'review.json', review_sha256, 'frozen review')
    if receipt['rubric'] != RUBRIC or receipt['seed'] != SEED:
        raise PilotError('frozen rubric or seed differs')
    annotations = target_io.relative_file(directory, 'annotations.jsonl')
    if manifest.sha256_file(annotations) != receipt['annotations_sha256']:
        raise PilotError('frozen annotations pin mismatch')
    for member in receipt['members'].values():
        if manifest.sha256_file(Path(member['path'])) != member['sha256']:
            raise PilotError('frozen review member pin mismatch')
    rows = read_jsonl(annotations)
    by_item = {row['item_id']: row for row in rows}
    if len(by_item) != len(rows) or len(by_item) != receipt['coverage']['primary']:
        raise PilotError('frozen annotation coverage differs')
    return FrozenReview(by_item, receipt)
