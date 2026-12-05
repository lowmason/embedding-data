'''NAICS evidence, wording checks and verified DBE units.'''

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import polars as pl

from embedding_data import manifest, target_io
from embedding_data.dbe_pilot_review import FrozenReview, PreparedReview, exact_key
from embedding_data.dbe_pilot_source import PilotError, read_jsonl, read_pinned_json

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
            if item['coverage'] == 'full' and item['locator']:
                key = item['source_vintage'], item['source_code'], item['target_code']
                if key in full_links or links[(key[0], key[1])] != {key[2]}:
                    raise PilotError(
                        'full-coverage evidence differs from official concordance'
                    )
                full_links[key] = item['locator']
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
    entries.extend(
        {'reference_id': f'canonical-title:{code}', 'text': title}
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
    by_entry = {}
    for record in evidence['edition_records']:
        key = record['row_id'], record['ordinal']
        if (
            key in by_entry
            or not record['locator']
            or record['vintage'] not in CENSUS_VINTAGES
        ):
            raise PilotError('certification edition evidence is incomplete or repeated')
        by_entry[key] = record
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
