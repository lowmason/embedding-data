'''Verify and replay pairs from the bounded synthetic Arizona DBE sample.'''

import csv
import json
import math
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

import fastexcel

from embedding_data import dbe_pilot_measure as legacy
from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_qualification_review as qualification_review
from embedding_data import manifest, target_io
from embedding_data.dbe_pilot_source import (
    Entry,
    PilotError,
    Snapshot,
    read_jsonl,
    read_pinned_json,
    write_jsonl,
)
from embedding_data.dbe_qualification_source import LAYOUT, load_snapshot

RUN_ROOT = 'derived/dbe-qualification/runs'


def copy_hits(
    prepared: review.PreparedReview,
    frozen: review.FrozenReview,
    references: legacy.References,
    population: list[dict],
    entries: list[Entry],
) -> list[legacy.CopyHit]:
    titles = [asdict(entry) for entry in entries if entry.kind == 'naics' and entry.source_title]
    titled = replace(prepared, entries=titles)
    candidate_hits = legacy.copy_review_queue(titled, frozen, references)
    hits = [hit for hit in candidate_hits if hit.kind == 'reference']
    comparisons = {item['key']: item for item in population}
    index = legacy.CopyIndex({key: key for key in comparisons})
    for item_id, key in sorted(legacy._wording(prepared).items()):
        identities = {tuple(identity) for identity in comparisons[key]['identities']}
        for matched_key, score in index.matches(key).items():
            matched = comparisons[matched_key]
            if len(identities | {tuple(identity) for identity in matched['identities']}) > 1:
                locator = 'source:' + sha256(matched_key.encode()).hexdigest()
                hits.append(legacy.CopyHit(
                    legacy._hit_id(item_id, locator), item_id, matched['masked'],
                    score, 'within_source', False,
                ))
    return hits


def verify_sample(
    prepared: review.PreparedReview,
    frozen: review.FrozenReview,
    references: legacy.References,
    hits: list[legacy.CopyHit],
    copy_decisions: list[dict],
) -> list[legacy.Unit]:
    wording = legacy._copy_flags(hits, copy_decisions)
    links = {link['row_id']: link['firm_group_id'] for link in prepared.linkage}
    entries = defaultdict(list)
    for entry in prepared.entries:
        entries[entry['row_id']].append(entry)
    groups = defaultdict(list)
    for assignment in prepared.assignments:
        row_id = assignment['row_id']
        groups[links[row_id], links[row_id] or row_id, assignment['description_key']].append(
            assignment,
        )
    result = []
    leaves = set(references.leaves)
    for (group, _, key), assignments in groups.items():
        row_ids = [assignment['row_id'] for assignment in assignments]
        item_id = assignments[0]['item_id']
        decision = frozen.annotations[item_id]
        outcome = decision['outcome']
        code = decision['code'] if outcome == 'exact' else None
        flags = set(wording[item_id])
        if group is None:
            flags.add('linkage_provisional')
        support, candidates = [], []
        if code is not None:
            if code not in leaves:
                raise PilotError('frozen exact decision is outside the pinned canonical universe')
            source = [entry for row_id in row_ids for entry in entries[row_id]]
            support, certification, candidates = legacy._certification(
                source, code, references, {},
            )
            if support:
                certification.discard('certification_conflict')
            flags.update(certification)
        copy_status = next(
            (reason for reason in legacy.PRIMARY_FAILURES[:3] if reason in flags), 'independent',
        )
        verified = bool(support) and copy_status == 'independent'
        primary = next((reason for reason in legacy.PRIMARY_FAILURES if reason in flags), None)
        result.append(legacy.Unit(
            key, item_id, group, row_ids, outcome, code, verified, support, copy_status,
            sorted(flags), primary if code and not verified else None, candidates,
        ))
    return result


def _verified_review(
    data_dir: Path, review_id: str, review_sha256: str,
) -> tuple[Snapshot, review.PreparedReview, review.FrozenReview, qualification_review.Preparation]:
    work = qualification_review.work_directory(data_dir, review_id)
    frozen = review.load_frozen(work, review_sha256)
    prepared = qualification_review.load_prepared(work, frozen.receipt['prepare_sha256'])
    receipt = prepared.receipt
    snapshot = load_snapshot(data_dir, receipt['snapshot_id'], receipt['snapshot_sha256'])
    link_evidence = (
        work / 'link-evidence.jsonl'
        if 'link-evidence.jsonl' in receipt['qualification_inventory'] else None
    )
    projected = qualification_review.project_review(snapshot, link_evidence)
    stored_sample = json.loads((work / 'sample.json').read_text(encoding='utf-8'))
    population = read_jsonl(work / 'population.jsonl')
    if (stored_sample != projected.sample or population != projected.population
            or any(getattr(prepared, key) != getattr(projected, key)
                   for key in ('rows', 'entries', 'linkage', 'assignments', 'items'))):
        raise PilotError('preparation differs from the pinned workbook projection')
    return snapshot, prepared, frozen, projected


def _references(data_dir: Path, file: Path, pin: str) -> legacy.References:
    receipt = read_pinned_json(file, pin, 'reference')
    if not receipt['codes_run'].startswith('fixture-'):
        raise PilotError('qualification requires synthetic classification references')
    return legacy.select_references(data_dir, file, pin)


def copy_queue(
    data_dir: Path, review_id: str, review_sha256: str, references_file: Path,
    references_sha256: str,
) -> list[legacy.CopyHit]:
    snapshot, prepared, frozen, projected = _verified_review(data_dir, review_id, review_sha256)
    references = _references(data_dir, references_file, references_sha256)
    return copy_hits(prepared, frozen, references, projected.population, snapshot.entries)


def _pin(record: dict) -> tuple[Path, str]:
    return Path(record['path']), record['sha256']


def _write_measurement(directory: Path, data_dir: Path, inputs: dict) -> None:
    snapshot, prepared, frozen, projected = _verified_review(
        data_dir, inputs['review_id'], inputs['review_sha256'],
    )
    if any((
        snapshot.receipt['snapshot_id'] != inputs['snapshot_id'],
        prepared.receipt['snapshot_sha256'] != inputs['snapshot_sha256'],
        frozen.receipt['prepare_sha256'] != inputs['prepare_sha256'],
    )):
        raise PilotError('run inputs refer to a different preparation')
    references = _references(data_dir, *_pin(inputs['references']))
    evidence = read_pinned_json(*_pin(inputs['evidence']), 'copy evidence')
    costs = read_pinned_json(*_pin(inputs['costs']), 'costs')
    if set(costs) != legacy.COST_FIELDS or any(
        type(value) not in (int, float) or not math.isfinite(value) or value < 0
        for value in costs.values()
    ):
        raise PilotError('incomplete or invalid cost inputs')
    hits = copy_hits(prepared, frozen, references, projected.population, snapshot.entries)
    units = verify_sample(prepared, frozen, references, hits, evidence['copy_decisions'])
    sample = projected.sample
    diagnostics = {
        'scope': 'synthetic',
        'layout': LAYOUT,
        'raw_rows': snapshot.receipt['source_rows'],
        'eligible_rows': len(snapshot.rows),
        'excluded_rows': snapshot.receipt['source_rows'] - len(snapshot.rows),
        'blank_rows': sample['blank_rows'],
        'collapsed_rows': sample['collapsed_rows'],
        'eligible_units': sample['eligible_units'],
        'unsampled_units': sample['eligible_units'] - len(units),
        'sample_cap': sample['cap'],
        'entry_kind_counts': dict(Counter(entry.kind for entry in snapshot.entries)),
        'masked_to_empty': len(prepared.receipt['empty_items']),
        'review_coverage': frozen.receipt['coverage'],
        'cost': costs,
    }
    report, coverage = legacy.summarize(units, references, diagnostics)
    target_io.write_json(directory / 'report.json', report)
    write_jsonl(directory / 'units.jsonl', (asdict(unit) for unit in units))
    with (directory / 'per_code.csv').open('x', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=legacy.PER_CODE_FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(coverage)


def _software() -> dict:
    software = legacy._software_record()
    software['fastexcel'] = fastexcel.__version__
    package = Path(__file__).resolve().parent
    for filename in (
        'dbe_qualification.py', 'dbe_qualification_source.py',
        'dbe_qualification_review.py', 'dbe_qualification_measure.py',
    ):
        digest = manifest.sha256_file(package / filename)
        software['hashes'][f'src/embedding_data/{filename}'] = digest
    return software


def measure(data_dir: Path, run_id: str, run_inputs: Path) -> str:
    inputs = json.loads(run_inputs.read_text(encoding='utf-8'))
    final, stage = target_io.stage(data_dir / RUN_ROOT, run_id, data_dir)
    stage.chmod(0o700)
    try:
        software = _software()
        _write_measurement(stage, data_dir, inputs)
        if _software() != software:
            raise PilotError('software changed during measurement')
        target_io.write_json(stage / 'inputs.json', {
            'run_id': run_id, 'layout': LAYOUT, 'software': software, 'inputs': inputs,
        })
        members = target_io.inventory(stage, sorted(legacy.RUN_MEMBERS))
        target_io.write_json(stage / 'outputs.json', members)
        target_io.verify_inventory(stage, members, legacy.RUN_MEMBERS)
        stage.rename(final)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return manifest.sha256_file(final / 'outputs.json')


def verify(data_dir: Path, run_id: str, outputs_sha256: str) -> None:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id):
        raise PilotError('invalid run ID')
    directory = target_io.relative_file(data_dir, f'{RUN_ROOT}/{run_id}')
    members = read_pinned_json(directory / 'outputs.json', outputs_sha256, 'output')
    target_io.verify_inventory(directory, members, legacy.RUN_MEMBERS)
    metadata = json.loads((directory / 'inputs.json').read_text(encoding='utf-8'))
    if (metadata['run_id'], metadata['layout'], metadata['software']) != (
        run_id, LAYOUT, _software(),
    ):
        raise PilotError('run identity or replay software differs')
    with tempfile.TemporaryDirectory(prefix='synthetic-dbe-replay-') as scratch:
        replay = Path(scratch)
        _write_measurement(replay, data_dir, metadata['inputs'])
        for name in sorted(legacy.RUN_MEMBERS - {'inputs.json'}):
            if target_io.file_record(replay / name) != members[name]:
                raise PilotError(f'replayed {name} differs')
