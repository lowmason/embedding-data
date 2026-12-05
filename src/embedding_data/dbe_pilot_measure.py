'''NAICS evidence, wording checks and verified DBE units.'''

import csv
import json
import math
import re
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from pathlib import Path

import polars as pl

from embedding_data import ita_index_references, manifest, target_io
from embedding_data.dbe_pilot_review import (
    OUTCOMES,
    FrozenReview,
    PreparedReview,
    exact_key,
    load_frozen,
    load_prepared,
)
from embedding_data.dbe_pilot_source import (
    PilotError,
    load_snapshot,
    permitted,
    read_jsonl,
    read_pinned_json,
    write_jsonl,
)

COPY_CUTOFF = 0.80
MIN_TRIGRAM_TEXT = 8
CENSUS_VINTAGES = (2002, 2007, 2012, 2017, 2022)
CODES_RUN = 'stage4_v11_20261013_r2'
CODES_PIN = '15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a'
CODE_FILES = ('naics_nodes.parquet', 'naics_native_nodes.parquet', 'naics_concordance.parquet')
PRIMARY_FAILURES = (
    'reference_copy',
    'template',
    'copy_unresolved',
    'certification_conflict',
    'mapping_unsupported',
    'edition_unresolved',
    'certification_absent',
)


@dataclass(frozen=True)
class References:
    nodes: dict[str, str]
    native: set[tuple[int, str]]
    links: dict[tuple[int, str], set[str]]
    full_links: dict[tuple[int, str, str], str]
    entries: list[dict]
    receipt: dict

    @property
    def leaves(self) -> list[str]:
        return sorted(code for code in self.nodes if re.fullmatch(r'[0-9]{6}', code))


@dataclass(frozen=True)
class CopyHit:
    hit_id: str
    item_id: str
    matched_text: str
    score: float
    kind: str
    exact_reference: bool


@dataclass(frozen=True)
class Unit:
    description_key: str
    item_id: str
    firm_group_id: str | None
    row_ids: list[str]
    outcome: str
    code: str | None
    verified: bool
    support: list[dict]
    copy_status: str
    flags: list[str]
    primary_failure: str | None
    mapping_candidates: list[dict]


def _select_code_tables(data_dir: Path, receipt: dict) -> tuple:
    run_id = receipt['codes_run']
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id):
        raise PilotError('code reference run ID is invalid')
    if run_id == CODES_RUN and receipt['codes_outputs_sha256'] != CODES_PIN:
        raise PilotError('selected Stage 4 detached pin differs')
    directory = target_io.relative_file(data_dir, f'derived/codes/{run_id}')
    inventory = read_pinned_json(
        directory / 'outputs.json', receipt['codes_outputs_sha256'], 'Stage 4 output'
    )
    records = inventory
    inputs = target_io.relative_file(directory, 'inputs.json')
    if manifest.sha256_file(inputs) != records['inputs.json']['sha256']:
        raise PilotError('Stage 4 inputs pin differs')
    metadata = json.loads(inputs.read_text(encoding='utf-8'))
    if metadata['run_id'] != run_id or metadata['schema_version'] != 'codes-ita-v1':
        raise PilotError('Stage 4 code bundle identity or schema differs')
    tables = []
    for name in CODE_FILES:
        path = target_io.relative_file(directory, name)
        expected = records[name]
        actual = {'sha256': manifest.sha256_file(path), 'size': path.stat().st_size}
        if not all(
            key in expected and expected[key] == actual[key] for key in ('sha256', 'size')
        ):
            raise PilotError('pinned NAICS table differs')
        tables.append(pl.read_parquet(path))
    return tuple(tables)


def select_references(
    data_dir: Path, references_file: Path, references_sha256: str
) -> References:
    receipt = read_pinned_json(references_file, references_sha256, 'reference')
    nodes, native_nodes, concordance = _select_code_tables(data_dir, receipt)
    files = {}
    for role, member in receipt['members'].items():
        path = Path(member['path'])
        if (
            manifest.sha256_file(path) != member['sha256']
            or path.stat().st_size != member['size']
            or not member['source_locator']
            or not member['use_scope']
        ):
            raise PilotError('reference member pin or provenance differs')
        files[role] = path
    if not {'manual', 'index', 'projection'} <= files.keys():
        raise PilotError('missing NAICS manual, index, or structured projection')
    canonical = dict(
        nodes.filter(pl.col('vintage') == 2022).select('code', 'title').iter_rows()
    )
    native = set(native_nodes.select('vintage', 'code').iter_rows())
    links = defaultdict(set)
    for vintage, target_vintage, code, target in concordance.select(
        'source_vintage',
        'target_vintage',
        'source_code',
        'target_code',
    ).iter_rows():
        if vintage in CENSUS_VINTAGES[:-1]:
            if target_vintage != CENSUS_VINTAGES[CENSUS_VINTAGES.index(vintage) + 1]:
                raise PilotError('nonadjacent NAICS concordance')
            links[(vintage, code)].add(target)
    full_links = {}
    if 'mapping_evidence' in files:
        for item in read_jsonl(files['mapping_evidence']):
            if item['coverage'] == 'full':
                role = item.get('artifact_role')
                if (
                    role not in files
                    or not role.startswith('concordance_')
                    or not item.get('locator')
                    or not item.get('scope')
                ):
                    raise PilotError('historical mapping lacks pinned concordance evidence')
                key = item['source_vintage'], item['source_code'], item['target_code']
                if key in full_links or links[(key[0], key[1])] != {key[2]}:
                    raise PilotError(
                        'full-coverage evidence differs from official concordance'
                    )
                full_links[key] = f'{role}:{item["locator"]}'
    entries = read_jsonl(files['projection'])
    leaves = {code for code in canonical if re.fullmatch(r'[0-9]{6}', code)}
    definitions = {entry['code'] for entry in entries if entry['kind'] == 'definition'}
    if (
        not leaves
        or not leaves <= definitions
        or len({entry['reference_id'] for entry in entries}) != len(entries)
        or any(
            entry['code'] not in canonical
            or not entry['source_locator']
            or not entry['text'].strip()
            or entry['vintage'] != 2022
            for entry in entries
        )
    ):
        raise PilotError('reference projection lacks canonical coverage or provenance')
    official_index = ita_index_references.REGISTRY['naics_index_2022']
    if receipt['codes_run'] == CODES_RUN:
        ita_index_references.check_pin(files['index'], official_index)
    elif receipt['codes_run'].startswith('fixture-'):
        official_index = replace(
            official_index,
            expected_rows=receipt['fixture_index_rows'],
            expected_cross_references=receipt.get('fixture_index_cross_references', 0),
        )
    else:
        raise PilotError('unregistered Stage 4 reference run')
    index = ita_index_references.parse_index(files['index'], official_index, frozenset(leaves))
    entries.extend(
        {
            'reference_id': f'index:{position}',
            'text': text,
            'kind': 'index',
            'code': code,
            'vintage': 2022,
            'source_locator': f'{official_index.sheet}:{position}',
        }
        for position, (code, text) in enumerate(index.select('code', 'entry').iter_rows(), 2)
    )
    entries.extend(
        {
            'reference_id': f'canonical-title:{code}',
            'text': title,
            'kind': 'title',
            'code': code,
            'vintage': 2022,
            'source_locator': 'Stage 4 NAICS 2022 node',
        }
        for code, title in sorted(canonical.items())
    )
    return References(canonical, native, dict(links), full_links, entries, receipt)


def _copy_key(text: str) -> str:
    return ' '.join(
        ''.join(char if char.isalnum() else ' ' for char in exact_key(text)).split()
    )


def _trigrams(key: str) -> set[str]:
    return (
        {key[pos : pos + 3] for pos in range(len(key) - 2)}
        if len(key) >= MIN_TRIGRAM_TEXT
        else set()
    )


def _jaccard(left: set[str], right: set[str]) -> float:
    return len(left & right) / len(left | right) if left and right else 0.0


def copy_score(left: str, right: str) -> float:
    first, second = _copy_key(left), _copy_key(right)
    if exact_key(left) and exact_key(left) == exact_key(right) or first and first == second:
        return 1.0
    return _jaccard(_trigrams(first), _trigrams(second))


class CopyIndex:
    def __init__(self, texts: dict[str, str]) -> None:
        self.exact = defaultdict(set)
        self.secondary = defaultdict(set)
        self.postings = defaultdict(set)
        self.trigrams = {}
        for name, text in texts.items():
            first, second = exact_key(text), _copy_key(text)
            if first:
                self.exact[first].add(name)
            if second:
                self.secondary[second].add(name)
            grams = _trigrams(second)
            self.trigrams[name] = grams
            for gram in grams:
                self.postings[gram].add(name)

    def matches(self, text: str) -> dict[str, float]:
        primary, secondary = exact_key(text), _copy_key(text)
        matches = {name: 1.0 for name in self.exact[primary] | self.secondary[secondary]}
        grams = _trigrams(secondary)
        candidates = {name for gram in grams for name in self.postings[gram]}
        for name in sorted(candidates - matches.keys()):
            score = _jaccard(grams, self.trigrams[name])
            if score >= COPY_CUTOFF:
                matches[name] = score
        return dict(sorted(matches.items()))


def _wording(prepared: PreparedReview) -> dict[str, str]:
    return {
        row['item_id']: row['description_key']
        for row in prepared.assignments
        if row['item_id']
    }


def _corresponds(prepared: PreparedReview, frozen: FrozenReview) -> None:
    if set(prepared.items) != set(frozen.annotations):
        raise PilotError('frozen review does not cover the prepared items')


def copy_review_queue(
    prepared: PreparedReview, frozen: FrozenReview, references: References
) -> list[CopyHit]:
    _corresponds(prepared, frozen)
    wording = _wording(prepared)
    reference_texts = {entry['reference_id']: entry['text'] for entry in references.entries}
    titles = sorted(
        {
            entry['source_title']
            for entry in prepared.entries
            if entry['kind'] == 'naics' and entry['source_title']
        }
    )
    reference_texts.update({f'certified-title:{i}': title for i, title in enumerate(titles)})
    ref_index = CopyIndex(reference_texts)
    source_index = CopyIndex(wording)
    linkage = {row['row_id']: row for row in prepared.linkage}
    firms = defaultdict(set)
    for assignment in prepared.assignments:
        link = linkage[assignment['row_id']]
        firms[assignment['item_id']].add(link['firm_group_id'] or link['row_id'])
    hits = []
    for item_id, text in sorted(wording.items()):
        for match, score in ref_index.matches(text).items():
            hit_id = _hit_id(item_id, match)
            matched = reference_texts[match]
            direct = exact_key(text) == exact_key(matched) or bool(
                _copy_key(text) and _copy_key(text) == _copy_key(matched),
            )
            shown = re.sub(r'(?<!\d)[0-9]{5,6}(?!\d)', '[code]', matched)
            hits.append(CopyHit(hit_id, item_id, shown, score, 'reference', direct))
        for match, score in source_index.matches(text).items():
            distinct_firms = len(firms[item_id] | firms[match]) > 1
            if distinct_firms:
                hits.append(
                    CopyHit(
                        _hit_id(item_id, match),
                        item_id,
                        prepared.items[match],
                        score,
                        'within_source',
                        False,
                    )
                )
    return hits


def _hit_id(item_id: str, reference_id: str) -> str:
    return sha256(f'{item_id}:{reference_id}'.encode()).hexdigest()


def _copy_flags(hits: list[CopyHit], decisions: list[dict]) -> dict[str, set[str]]:
    by_id = {hit.hit_id: hit for hit in hits}
    by_item = defaultdict(set)
    by_hit = {}
    for record in decisions:
        hit_id = record['hit_id']
        if hit_id in by_hit or hit_id not in by_id or not record['reason'].strip():
            raise PilotError('copy decision has invalid hit or rationale')
        if record['status'] not in ('independent', 'reference_copy', 'template', 'unresolved'):
            raise PilotError('copy decision status is invalid')
        by_hit[hit_id] = record['status']
    for hit in hits:
        status = by_hit.get(hit.hit_id)
        if hit.kind == 'within_source':
            by_item[hit.item_id].add(
                'source_duplicate' if hit.score == 1 else 'source_near_duplicate'
            )
        else:
            by_item[hit.item_id].add(
                'reference_exact_hit' if hit.exact_reference else 'reference_near_hit'
            )
        if hit.exact_reference:
            by_item[hit.item_id].add('reference_copy')
        elif status is None or status == 'unresolved':
            by_item[hit.item_id].add('copy_unresolved')
        elif status != 'independent':
            by_item[hit.item_id].add(status)
    return by_item


def _native_map(
    references: References, vintage: int, code: str
) -> tuple[str | None, list[str]]:
    if vintage not in CENSUS_VINTAGES or not re.fullmatch(r'[0-9]{6}', code):
        return None, []
    if vintage == 2022:
        return (code, ['Stage 4 NAICS 2022 node']) if code in references.nodes else (None, [])
    if (vintage, code) not in references.native:
        return None, []
    evidence = []
    for year in CENSUS_VINTAGES[CENSUS_VINTAGES.index(vintage) : -1]:
        destinations = references.links.get((year, code), set())
        if len(destinations) != 1:
            return None, []
        (target,) = destinations
        locator = references.full_links.get((year, code, target))
        if not locator:
            return None, []
        evidence.append(locator)
        code = target
    return (code, evidence) if code in references.nodes else (None, [])


def _possible_targets(references: References, vintage: int, source_code: str) -> list[str]:
    if vintage not in CENSUS_VINTAGES or not re.fullmatch(r'[0-9]{6}', source_code):
        return []
    candidates = {source_code}
    for year in CENSUS_VINTAGES[CENSUS_VINTAGES.index(vintage) : -1]:
        candidates = {
            target for code in candidates for target in references.links.get((year, code), ())
        }
    return sorted(code for code in candidates if code in references.nodes)


def _edition_records(evidence: dict) -> dict[tuple[str, int], dict]:
    artifacts = evidence.get('certification_artifacts', {})
    by_entry = {}
    for record in evidence['edition_records']:
        key = record['row_id'], record['ordinal']
        role = record.get('artifact_role')
        if role not in artifacts or not record.get('locator') or not record.get('scope'):
            raise PilotError('edition evidence lacks a pinned publisher artifact or scope')
        if key in by_entry or record['vintage'] not in CENSUS_VINTAGES:
            raise PilotError('certification edition evidence is incomplete or repeated')
        by_entry[key] = record
    for artifact in artifacts.values():
        path = Path(artifact['path'])
        if (
            artifact['kind'] not in ('publisher_document', 'publisher_response')
            or not artifact['source_locator']
            or not artifact['retrieved_at']
            or manifest.sha256_file(path) != artifact['sha256']
            or path.stat().st_size != artifact['size']
        ):
            raise PilotError('publisher edition artifact pin or provenance differs')
    return by_entry


def _certification(
    entries: list[dict], exact_code: str, references: References, editions: dict
) -> tuple[list[dict], set[str], list[dict]]:
    support = []
    candidates = []
    flags = set()
    if not any(entry['kind'] == 'naics' for entry in entries):
        flags.add('certification_absent')
    for entry in entries:
        kind = entry['kind']
        if kind != 'naics':
            if kind in ('unrecognized', 'malformed'):
                flags.add(f'certification_{kind}')
            continue
        row_id, ordinal = entry['row_id'], entry['ordinal']
        evidence = editions.get((row_id, ordinal))
        vintage = evidence['vintage'] if evidence else entry['native_edition']
        authority = entry['authority']
        if vintage is None:
            flags.add('edition_unresolved')
        elif not authority:
            flags.update(('mapping_unsupported', 'authority_unresolved'))
        else:
            code, mapping = _native_map(references, vintage, entry['native_code'])
            if code == exact_code:
                support.append(
                    {
                        'row_id': row_id,
                        'ordinal': ordinal,
                        'native_code': entry['native_code'],
                        'native_edition': vintage,
                        'code': code,
                        'authority': authority,
                        'assignment_evidence': entry['evidence'],
                        'edition_evidence': evidence['locator']
                        if evidence
                        else entry['evidence'],
                        'mapping_evidence': mapping,
                    }
                )
            elif code:
                flags.add('certification_conflict')
            else:
                flags.add('mapping_unsupported')
                candidates.append(
                    {
                        'row_id': row_id,
                        'ordinal': ordinal,
                        'native_code': entry['native_code'],
                        'native_edition': vintage,
                        'candidates': _possible_targets(
                            references, vintage, entry['native_code']
                        ),
                    }
                )
    return support, flags, candidates


def verify_units(
    prepared: PreparedReview, frozen: FrozenReview, references: References, evidence_file: Path
) -> list[Unit]:
    _corresponds(prepared, frozen)
    evidence = json.loads(evidence_file.read_text(encoding='utf-8'))
    editions = _edition_records(evidence)
    entries_by_row = defaultdict(list)
    for entry in prepared.entries:
        entries_by_row[entry['row_id']].append(entry)
    known_entries = {
        (entry['row_id'], entry['ordinal'])
        for entry in prepared.entries
        if entry['kind'] == 'naics'
    }
    if not set(editions) <= known_entries:
        raise PilotError('edition evidence references unrecognized certification entries')
    wording_flags = _copy_flags(
        copy_review_queue(prepared, frozen, references), evidence['copy_decisions']
    )
    linkage = {row['row_id']: row for row in prepared.linkage}
    grouped = defaultdict(list)
    for assignment in prepared.assignments:
        row_id = assignment['row_id']
        firm = linkage[row_id]['firm_group_id']
        if assignment['item_id']:
            grouped[(firm or row_id, assignment['description_key'])].append(assignment)
    output = []
    for observations in grouped.values():
        first = observations[0]
        row_ids = [item['row_id'] for item in observations]
        item_id = first['item_id']
        group = linkage[row_ids[0]]['firm_group_id']
        annotation = frozen.annotations[item_id]
        outcome = annotation['outcome']
        code = annotation['code'] if outcome == 'exact' else None
        flags = set(wording_flags[item_id])
        if group is None:
            flags.add('linkage_provisional')
        support, certified_flags, candidates = [], set(), []
        if code is not None:
            if not re.fullmatch(r'[0-9]{6}', code) or code not in references.nodes:
                raise PilotError(
                    'frozen exact decision is outside the pinned canonical universe'
                )
            entries = [entry for row_id in row_ids for entry in entries_by_row[row_id]]
            support, certified_flags, candidates = _certification(
                entries, code, references, editions
            )
            flags.update(certified_flags)
        copy_status = next(
            (reason for reason in PRIMARY_FAILURES[:3] if reason in flags), 'independent'
        )
        verified = bool(support) and copy_status == 'independent'
        primary = next((reason for reason in PRIMARY_FAILURES if reason in flags), None)
        output.append(
            Unit(
                first['description_key'],
                item_id,
                group,
                row_ids,
                outcome,
                code,
                verified,
                support,
                copy_status,
                sorted(flags),
                primary if code and not verified else None,
                candidates,
            )
        )
    return output


PER_CODE_FIELDS = (
    'code',
    'exact_units',
    'verified_units',
    'exact_texts',
    'verified_texts',
    'exact_confirmed_firms',
    'verified_confirmed_firms',
    'exact_provisional_units',
    'verified_provisional_units',
)
RUN_MEMBERS = {'inputs.json', 'report.json', 'per_code.csv', 'units.jsonl'}
COST_FIELDS = {
    'elapsed_seconds',
    'reviewer_hours',
    'adjudicator_hours',
    'compute_seconds',
    'storage_bytes',
    'direct_spend_usd',
}


def _coverage(exact: list[Unit], verified: list[Unit], code: str) -> dict:
    return {
        'code': code,
        'exact_units': len(exact),
        'verified_units': len(verified),
        'exact_texts': len({unit.description_key for unit in exact}),
        'verified_texts': len({unit.description_key for unit in verified}),
        'exact_confirmed_firms': len({u.firm_group_id for u in exact if u.firm_group_id}),
        'verified_confirmed_firms': len(
            {u.firm_group_id for u in verified if u.firm_group_id}
        ),
        'exact_provisional_units': sum(unit.firm_group_id is None for unit in exact),
        'verified_provisional_units': sum(unit.firm_group_id is None for unit in verified),
    }


def _rate(count: int, denominator: int) -> float | None:
    return count / denominator if denominator else None


def summarize(
    units: list[Unit], references: References, diagnostics: dict
) -> tuple[dict, list[dict]]:
    exact_by_code = defaultdict(list)
    verified_by_code = defaultdict(list)
    outcomes = Counter({outcome: 0 for outcome in OUTCOMES})
    flags = Counter()
    losses = Counter({reason: 0 for reason in PRIMARY_FAILURES})
    for unit in units:
        outcomes[unit.outcome] += 1
        flags.update(unit.flags)
        if unit.outcome == 'exact':
            exact_by_code[unit.code].append(unit)
            if unit.verified:
                verified_by_code[unit.code].append(unit)
            else:
                if unit.primary_failure not in PRIMARY_FAILURES:
                    raise PilotError('unverified exact unit lacks a primary reason')
                losses[unit.primary_failure] += 1
        elif unit.verified:
            raise PilotError('verified unit lacks exact text support')
    per_code = [
        _coverage(exact_by_code[code], verified_by_code[code], code)
        for code in references.leaves
    ]
    exact_n = outcomes['exact']
    verified_n = sum(row['verified_units'] for row in per_code)
    exact_provisional = sum(row['exact_provisional_units'] for row in per_code)
    verified_provisional = sum(row['verified_provisional_units'] for row in per_code)
    provisional = sum(unit.firm_group_id is None for unit in units)
    confirmed = len(units) - provisional
    if exact_n != sum(row['exact_units'] for row in per_code):
        raise PilotError('text exact coverage does not close to the canonical universe')
    if exact_n - verified_n != sum(losses.values()):
        raise PilotError('unverified exact units do not close to the loss totals')
    counts = Counter(unit.description_key for unit in units)
    report = {
        **diagnostics,
        'denominator': len(units),
        'text_only_exact_n': exact_n,
        'verified_pair_n': verified_n,
        'text_only_exact_rate': _rate(exact_n, len(units)),
        'verified_pair_yield': _rate(verified_n, len(units)),
        'provisional_units': provisional,
        'provisional_exact_n': exact_provisional,
        'provisional_verified_n': verified_provisional,
        'confirmed_denominator': confirmed,
        'confirmed_exact_n': exact_n - exact_provisional,
        'confirmed_verified_n': verified_n - verified_provisional,
        'confirmed_text_only_exact_rate': _rate(exact_n - exact_provisional, confirmed),
        'confirmed_verified_pair_yield': _rate(verified_n - verified_provisional, confirmed),
        'outcome_counts': dict(outcomes),
        'flag_counts': dict(flags),
        'primary_failure_counts': dict(losses),
        'primary_failure_order': list(PRIMARY_FAILURES),
        'distinct_texts': len(counts),
        'repeated_text_keys': sum(n > 1 for n in counts.values()),
        'repeated_text_units': sum(n for n in counts.values() if n > 1),
        'largest_text_group_units': max(counts.values(), default=0),
        'confirmed_firms': len({u.firm_group_id for u in units if u.firm_group_id}),
        'max_units_per_confirmed_firm': max(
            Counter(u.firm_group_id for u in units if u.firm_group_id).values(),
            default=0,
        ),
    }
    return report, per_code


def _software_record() -> dict:
    project = Path(__file__).resolve().parents[2]
    modules = Path(__file__).parent
    paths = [project / 'uv.lock', project / 'pyproject.toml']
    paths.extend(
        modules / name
        for name in (
            'dbe_pilot.py',
            'dbe_pilot_source.py',
            'dbe_pilot_review.py',
            'dbe_pilot_measure.py',
            'manifest.py',
            'ita_index_references.py',
            'target_io.py',
            'geography_references.py',
        )
    )
    return {
        'python': sys.version,
        'polars': pl.__version__,
        'hashes': {
            path.relative_to(project).as_posix(): manifest.sha256_file(path) for path in paths
        },
    }


def _pinned_member(inputs: dict, role: str) -> tuple[Path, str]:
    record = inputs[role]
    return Path(record['path']), record['sha256']


def _measure_data(data_dir: Path, inputs: dict) -> tuple[list[Unit], dict, list[dict]]:
    snapshot = load_snapshot(data_dir, inputs['snapshot_id'], inputs['snapshot_sha256'])
    review_id = inputs['review_id']
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', review_id):
        raise PilotError('invalid review ID')
    work = target_io.relative_file(data_dir, f'derived/ny_dbe/pilot-work/{review_id}')
    frozen = load_frozen(work, inputs['review_sha256'])
    if frozen.receipt['prepare_sha256'] != inputs['prepare_sha256']:
        raise PilotError('frozen review was prepared from a different inventory')
    prepared = load_prepared(work, inputs['prepare_sha256'])
    expected_rows = [dict(asdict(row), address=list(row.address)) for row in snapshot.rows]
    if (
        prepared.receipt['snapshot_id'] != inputs['snapshot_id']
        or prepared.rows != expected_rows
        or prepared.entries != [asdict(entry) for entry in snapshot.entries]
    ):
        raise PilotError('preparation differs from pinned snapshot')
    references = select_references(data_dir, *_pinned_member(inputs, 'references'))
    evidence, evidence_pin = _pinned_member(inputs, 'evidence')
    read_pinned_json(evidence, evidence_pin, 'copy and edition evidence')
    costs_file, cost_pin = _pinned_member(inputs, 'costs')
    costs = read_pinned_json(costs_file, cost_pin, 'cost input')
    if not COST_FIELDS <= costs.keys() or any(
        type(costs[field]) not in (int, float)
        or not math.isfinite(costs[field])
        or costs[field] < 0
        for field in COST_FIELDS
    ):
        raise PilotError('incomplete or invalid cost inputs')
    units = verify_units(prepared, frozen, references, evidence)
    blanks = sum(not row['description_key'] for row in prepared.assignments)
    diagnostics = {
        'raw_rows': len(snapshot.rows),
        'blank_rows': blanks,
        'collapsed_rows': len(snapshot.rows) - blanks - len(units),
        'entry_kind_counts': dict(Counter(entry.kind for entry in snapshot.entries)),
        'linkage_counts': dict(Counter(row['status'] for row in prepared.linkage)),
        'masked_texts': len(prepared.receipt['masked_items']),
        'masked_to_empty': len(prepared.receipt['empty_items']),
        'review_coverage': frozen.receipt['coverage'],
        'cost': costs,
        'aggregate_publication_permitted': permitted(
            snapshot.receipt['permissions'],
            'publish_aggregates',
            {'per_code', 'report'},
        ),
    }
    summary, per_code = summarize(units, references, diagnostics)
    return units, summary, per_code


def _write_measurement(directory: Path, data_dir: Path, inputs: dict) -> None:
    units, summary, per_code = _measure_data(data_dir, inputs)
    write_jsonl(directory / 'units.jsonl', (asdict(unit) for unit in units))
    target_io.write_json(directory / 'report.json', summary)
    with (directory / 'per_code.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=PER_CODE_FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(per_code)


def measure(data_dir: Path, run_id: str, run_inputs: Path) -> str:
    inputs = json.loads(run_inputs.read_text(encoding='utf-8'))
    metadata = {
        'run_id': run_id,
        'schema': 'ny-dbe-naics-pilot-v1',
        'inputs': inputs,
        'software': _software_record(),
    }
    final, stage = target_io.stage(data_dir / 'derived/ny_dbe/pilot', run_id, data_dir)
    _write_measurement(stage, data_dir, inputs)
    target_io.write_json(stage / 'inputs.json', metadata)
    files = target_io.inventory(stage, sorted(RUN_MEMBERS))
    target_io.write_json(stage / 'outputs.json', files)
    target_io.verify_inventory(stage, files, RUN_MEMBERS)
    stage.rename(final)
    return manifest.sha256_file(final / 'outputs.json')


def verify(data_dir: Path, run_id: str, outputs_sha256: str) -> None:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id):
        raise PilotError('invalid pilot run ID')
    directory = target_io.relative_file(data_dir, f'derived/ny_dbe/pilot/{run_id}')
    records = read_pinned_json(directory / 'outputs.json', outputs_sha256, 'pilot output')
    target_io.verify_inventory(directory, records, RUN_MEMBERS)
    metadata = json.loads((directory / 'inputs.json').read_text(encoding='utf-8'))
    if (
        metadata['run_id'] != run_id
        or metadata['schema'] != 'ny-dbe-naics-pilot-v1'
        or metadata['software'] != _software_record()
    ):
        raise PilotError('run identity or replay software differs')
    with tempfile.TemporaryDirectory(prefix='ny-dbe-replay-') as scratch:
        replay_root = Path(scratch)
        _write_measurement(replay_root, data_dir, metadata['inputs'])
        for name in RUN_MEMBERS - {'inputs.json'}:
            if target_io.file_record(replay_root / name) != records[name]:
                raise PilotError(f'replayed {name} differs')
