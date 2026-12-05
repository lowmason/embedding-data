'''Independently reconcile a pinned New York DBE pilot bundle.'''

import argparse
import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from pathlib import Path

import polars as pl

VINTAGES = (2002, 2007, 2012, 2017, 2022)
RUN_FILES = {'inputs.json', 'report.json', 'per_code.csv', 'units.jsonl'}
LOSS_ORDER = (
    'reference_copy',
    'template',
    'copy_unresolved',
    'certification_conflict',
    'mapping_unsupported',
    'edition_unresolved',
    'certification_absent',
)


class Mismatch(ValueError):
    '''An independently recomputed result differs.'''


def _check(condition, label):
    if not condition:
        raise Mismatch(label)


def _sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def _json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def _authenticate(path, pin, size=None):
    if not re.fullmatch(r'[a-f0-9]{64}', pin) or _sha(path) != pin:
        raise ValueError('artifact pin mismatch')
    if size is not None and path.stat().st_size != size:
        raise ValueError('artifact size mismatch')
    return path


def _member(directory, name, record):
    path = directory / name
    if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError('unsafe artifact path')
    return _authenticate(path, record['sha256'], record.get('size'))


def _pinned_record(record):
    return _authenticate(Path(record['path']), record['sha256'], record.get('size'))


def _exact(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def _rows(data_dir, inputs):
    snapshot_id = inputs['snapshot_id']
    root = data_dir / 'raw' / 'ny_dbe' / snapshot_id
    receipt = _json(_authenticate(root / 'snapshot.json', inputs['snapshot_sha256']))
    _check(receipt['snapshot_id'] == snapshot_id, 'snapshot identity')
    manifest = {entry['path']: entry for entry in _jsonl(data_dir / 'raw/manifest.jsonl')}
    files = {}
    for role, entry in receipt['artifacts'].items():
        files[role] = _member(root, entry['name'], entry)
        source_record = entry['manifest']
        _check(manifest[source_record['path']] == source_record, 'raw manifest citation')
    schema = _json(files['schema'])
    columns = {entry['fieldName']: entry['name'] for entry in schema}
    raw = {}
    namespaces = _json(files['code_namespaces'])
    raw_entries = {}
    with files['directory'].open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        name = 'business_description'
        if name not in reader.fieldnames:
            name = columns[name]
        commodity = (
            'commodity_codes'
            if 'commodity_codes' in reader.fieldnames
            else columns['commodity_codes']
        )
        for position, row in enumerate(reader, 1):
            row_id = f'{snapshot_id}:{position}'
            raw[row_id] = _exact(row[name])
            for ordinal, fragment in enumerate(row[commodity].split(';'), 1):
                if not row[commodity].strip():
                    break
                code, sep, title = fragment.strip().partition(' - ')
                naics = bool(
                    sep
                    and title.strip()
                    and code in namespaces['naics']
                    and code not in namespaces['ny_work']
                )
                if naics:
                    raw_entries[(row_id, ordinal)] = code
    _check(len(raw) == receipt['row_count'], 'raw row count')
    return raw, raw_entries


def _review(data_dir, inputs):
    work = data_dir / 'derived/ny_dbe/pilot-work' / inputs['review_id']
    prepared = _json(_authenticate(work / 'prepare.json', inputs['prepare_sha256']))
    files = {
        name: _member(work, name, record) for name, record in prepared['inventory'].items()
    }
    frozen_root = work / 'frozen'
    frozen = _json(_authenticate(frozen_root / 'review.json', inputs['review_sha256']))
    _check(frozen['prepare_sha256'] == inputs['prepare_sha256'], 'review preparation lineage')
    annotation_file = _authenticate(
        frozen_root / 'annotations.jsonl', frozen['annotations_sha256']
    )
    for artifact in frozen['members'].values():
        _pinned_record(artifact)
    return (
        _jsonl(files['linkage.jsonl']),
        _jsonl(files['assignments.jsonl']),
        _jsonl(annotation_file),
        _jsonl(files['entries.jsonl']),
    )


def _references(data_dir, inputs):
    receipt = _json(_pinned_record(inputs['references']))
    codes = data_dir / 'derived/codes' / receipt['codes_run']
    outputs = _json(_authenticate(codes / 'outputs.json', receipt['codes_outputs_sha256']))
    node_name, native_name, link_name = (
        'naics_nodes.parquet',
        'naics_native_nodes.parquet',
        'naics_concordance.parquet',
    )
    nodes = pl.read_parquet(_member(codes, node_name, outputs[node_name]))
    native = pl.read_parquet(_member(codes, native_name, outputs[native_name]))
    relation = pl.read_parquet(_member(codes, link_name, outputs[link_name]))
    _member(codes, 'inputs.json', outputs['inputs.json'])
    current = {
        code: title
        for vintage, code, title in nodes.select(
            'vintage',
            'code',
            'title',
        ).iter_rows()
        if vintage == 2022
    }
    leaf_codes = sorted(code for code in current if re.fullmatch(r'[0-9]{6}', code))
    native_codes = set(native.select('vintage', 'code').iter_rows())
    links = defaultdict(set)
    for year, code, next_code in relation.select(
        'source_vintage',
        'source_code',
        'target_code',
    ).iter_rows():
        links[year, code].add(next_code)
    files = {role: _pinned_record(record) for role, record in receipt['members'].items()}
    full = {}
    if 'mapping_evidence' in files:
        for row in _jsonl(files['mapping_evidence']):
            if row['coverage'] == 'full':
                full[row['source_vintage'], row['source_code'], row['target_code']] = row[
                    'locator'
                ]
    reference_text = {row['reference_id']: row['text'] for row in _jsonl(files['projection'])}
    index = pl.read_excel(files['index'], sheet_name='2022NAICS')
    reference_text.update(
        {
            f'index:{position}': text
            for position, text in enumerate(index['INDEX ITEM DESCRIPTION'], 2)
        }
    )
    reference_text.update({f'canonical-title:{key}': title for key, title in current.items()})
    return leaf_codes, native_codes, links, full, reference_text


def _map_code(code, vintage, leaf_codes, native_codes, links, full):
    if vintage not in VINTAGES or len(code) != 6:
        return None
    if vintage < 2022 and (vintage, code) not in native_codes:
        return None
    for year in VINTAGES:
        if vintage <= year < 2022:
            options = links[year, code]
            if len(options) != 1:
                return None
            destination = min(options)
            if (year, code, destination) not in full:
                return None
            code = destination
    return code if code in leaf_codes else None


def _wording_key(text):
    folded = _exact(text)
    normalized = ''.join(char if char.isalnum() else ' ' for char in folded)
    key = ' '.join(normalized.split())
    grams = (
        frozenset(key[i : i + 3] for i in range(len(key) - 2))
        if len(key) >= 8
        else frozenset()
    )
    return folded, key, grams


def _wording_matches(query, candidates):
    folded, key, grams = query
    for name, (other_folded, other_key, other_grams) in candidates.items():
        if folded == other_folded or key and key == other_key:
            yield name, True
        elif grams and other_grams:
            needed = (
                min(len(grams), len(other_grams)) * 5 >= max(len(grams), len(other_grams)) * 4
            )
            if needed and 5 * len(grams & other_grams) >= 4 * len(grams | other_grams):
                yield name, False


def _wording_outcomes(item_texts, item_firms, references, decisions):
    reference_keys = {name: _wording_key(text) for name, text in references.items()}
    item_keys = {name: _wording_key(text) for name, text in item_texts.items()}
    result = {}
    for item_id, key in item_keys.items():
        proposed = []
        for name, exact in _wording_matches(key, reference_keys):
            proposed.append(
                'reference_copy' if exact else _copy_decision(item_id, name, decisions)
            )
        for other, _ in _wording_matches(key, item_keys):
            if len(item_firms[item_id] | item_firms[other]) > 1:
                proposed.append(_copy_decision(item_id, other, decisions))
        result[item_id] = next(
            (status for status in LOSS_ORDER[:3] if status in proposed), 'independent'
        )
    return result


def _copy_decision(item_id, name, decisions):
    locator = sha256(f'{item_id}:{name}'.encode()).hexdigest()
    status = decisions.get(locator, 'unresolved')
    return 'copy_unresolved' if status == 'unresolved' else status


def _partition(raw, links, assignments, annotation_rows):
    groups = defaultdict(list)
    firm = {}
    item_text = {}
    item_firms = defaultdict(set)
    decisions = {row['item_id']: row for row in annotation_rows}
    _check(len(decisions) == len(annotation_rows), 'annotation uniqueness')
    _check(len(links) == len(assignments) == len(raw), 'projection row count')
    linked = {row['row_id']: row for row in links}
    _check(set(linked) == set(raw), 'linkage completeness')
    seen = set()
    for row in assignments:
        row_id, item_id = row['row_id'], row['item_id']
        key = raw[row_id]
        _check(
            row['description_key'] == key and row_id not in seen,
            'row to description projection',
        )
        seen.add(row_id)
        if not key:
            _check(item_id is None, 'blank review item')
            continue
        _check(item_id in decisions, 'nonblank annotation coverage')
        item_text.setdefault(item_id, key)
        _check(item_text[item_id] == key, 'item text is stable')
        link = linked[row_id]
        confirmed = link['firm_group_id'] if link['status'] == 'confirmed' else None
        firm[row_id] = confirmed
        item_firms[item_id].add(confirmed or row_id)
        groups[confirmed or row_id, key].append(row)
    _check(
        set(item_text) == set(decisions) and len(set(item_text.values())) == len(item_text),
        'unique text decisions',
    )
    return groups, firm, item_text, item_firms, decisions


def _units(data_dir, inputs, units):
    raw, raw_entries = _rows(data_dir, inputs)
    linkage, assignments, annotations, entries = _review(data_dir, inputs)
    groups, firm, item_text, item_firms, decisions = _partition(
        raw,
        linkage,
        assignments,
        annotations,
    )
    leaf_codes, native, links, full, reference_text = _references(data_dir, inputs)
    titles = sorted(
        {
            row['source_title']
            for row in entries
            if row['kind'] == 'naics' and row['source_title']
        }
    )
    reference_text.update({f'certified-title:{i}': title for i, title in enumerate(titles)})
    evidence = _json(_pinned_record(inputs['evidence']))
    _pinned_record(inputs['costs'])
    copy_decisions = {row['hit_id']: row['status'] for row in evidence['copy_decisions']}
    edition_artifacts = evidence.get('certification_artifacts', {})
    for artifact in edition_artifacts.values():
        _pinned_record(artifact)
    edition = {}
    for row in evidence['edition_records']:
        _check(
            row['artifact_role'] in edition_artifacts
            and bool(row['scope'])
            and bool(row['locator']),
            'publisher edition evidence',
        )
        edition[row['row_id'], row['ordinal']] = row
    wording = _wording_outcomes(item_text, item_firms, reference_text, copy_decisions)
    projected = {
        (row['row_id'], row['ordinal']): row for row in entries if row['kind'] == 'naics'
    }
    _check(
        {key: row['native_code'] for key, row in projected.items()} == raw_entries,
        'certification projection parity',
    )
    by_row = defaultdict(list)
    for (row_id, ordinal), row in projected.items():
        by_row[row_id].append((ordinal, row))
    _check(len(units) == len(groups), 'unit coverage')
    for unit in units:
        rows = unit['row_ids']
        group = unit['firm_group_id']
        assigned = groups.pop((group or rows[0], unit['description_key']), None)
        _check(
            assigned is not None and [row['row_id'] for row in assigned] == rows,
            'unit group membership',
        )
        item_id = assigned[0]['item_id']
        decision = decisions[item_id]
        _check(
            item_id == unit['item_id']
            and unit['outcome'] == decision['outcome']
            and firm[rows[0]] == group,
            'unit text and firm decisions',
        )
        code = decision['code'] if decision['outcome'] == 'exact' else None
        _check(unit['code'] == code, 'frozen scalar code')
        supports = set()
        losses = {wording[item_id]} if wording[item_id] != 'independent' else set()
        if code:
            certifications = [
                (row_id, ordinal, entry)
                for row_id in rows
                for ordinal, entry in by_row[row_id]
            ]
            if not certifications:
                losses.add('certification_absent')
            for row_id, ordinal, entry in certifications:
                scope = edition.get((row_id, ordinal), {})
                vintage = scope.get('vintage', entry['native_edition'])
                if vintage is None:
                    losses.add('edition_unresolved')
                    continue
                mapped = _map_code(
                    entry['native_code'], vintage, leaf_codes, native, links, full
                )
                if not entry['authority'] or mapped is None:
                    losses.add('mapping_unsupported')
                elif mapped != code:
                    losses.add('certification_conflict')
                else:
                    supports.add((row_id, ordinal, entry['native_code'], vintage, code))
        recorded = {
            (
                item['row_id'],
                item['ordinal'],
                item['native_code'],
                item['native_edition'],
                item['code'],
            )
            for item in unit['support']
        }
        _check(
            recorded == supports
            and all(
                item['authority']
                and item['assignment_evidence']
                and item['edition_evidence']
                and item['mapping_evidence']
                for item in unit['support']
            ),
            'unit certification evidence',
        )
        _check(unit['copy_status'] == wording[item_id], 'unit wording status')
        _check(
            unit['verified'] == (bool(supports) and wording[item_id] == 'independent'),
            'independent pair eligibility',
        )
        expected_loss = None
        if code and not unit['verified']:
            expected_loss = next((reason for reason in LOSS_ORDER if reason in losses), None)
            _check(expected_loss is not None, 'unexplained exact-unit loss')
        _check(unit['primary_failure'] == expected_loss, 'independent unit loss reason')
    return leaf_codes, len(raw), sum(not text for text in raw.values())


def _per_code(units, leaf_codes):
    by_code = defaultdict(list)
    for unit in units:
        if unit['outcome'] == 'exact':
            by_code[unit['code']].append(unit)
    result = []
    for code in leaf_codes:
        observed = {'code': code}
        for prefix, subset in (
            ('exact', by_code[code]),
            ('verified', [u for u in by_code[code] if u['verified']]),
        ):
            observed[f'{prefix}_units'] = str(len(subset))
            observed[f'{prefix}_texts'] = str(len({u['description_key'] for u in subset}))
            firms = {u['firm_group_id'] for u in subset} - {None}
            observed[f'{prefix}_confirmed_firms'] = str(len(firms))
            observed[f'{prefix}_provisional_units'] = str(
                sum(u['firm_group_id'] is None for u in subset)
            )
        result.append(observed)
    return result


def _counts(report, units, raw_count, blank_count):
    check = {
        'raw_rows': raw_count,
        'blank_rows': blank_count,
        'collapsed_rows': raw_count - blank_count - len(units),
    }
    subsets = {
        '': units,
        'confirmed_': [u for u in units if u['firm_group_id']],
        'provisional_': [u for u in units if not u['firm_group_id']],
    }
    for prefix, subset in subsets.items():
        exact = sum(u['outcome'] == 'exact' for u in subset)
        verified = sum(u['verified'] for u in subset)
        if prefix == 'provisional_':
            check.update(
                provisional_units=len(subset),
                provisional_exact_n=exact,
                provisional_verified_n=verified,
            )
            continue
        check[f'{prefix}denominator'] = len(subset)
        check[f'{prefix}text_only_exact_rate'] = exact / len(subset) if subset else None
        check[f'{prefix}verified_pair_yield'] = verified / len(subset) if subset else None
        if prefix:
            check.update(confirmed_exact_n=exact, confirmed_verified_n=verified)
        else:
            check.update(text_only_exact_n=exact, verified_pair_n=verified)
    actual_losses = Counter(u['primary_failure'] for u in units if u['primary_failure'])
    primary = {reason: actual_losses[reason] for reason in LOSS_ORDER}
    _check(report['primary_failure_counts'] == primary, 'primary failure totals')
    outcomes = Counter(u['outcome'] for u in units)
    _check(
        report['outcome_counts']
        == {
            outcome: outcomes[outcome]
            for outcome in ('exact', 'broader', 'ambiguous', 'unmapped')
        },
        'text outcome totals',
    )
    for name, value in check.items():
        _check(report[name] == value, f'aggregate {name}')


def reconcile(data_dir, run_id, pin):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id):
        raise ValueError('invalid run identifier')
    run = data_dir / 'derived/ny_dbe/pilot' / run_id
    inventory = _json(_authenticate(run / 'outputs.json', pin))
    if set(inventory) != RUN_FILES:
        raise ValueError('run inventory differs')
    files = {name: _member(run, name, record) for name, record in inventory.items()}
    metadata = _json(files['inputs.json'])
    _check(metadata['run_id'] == run_id, 'run identity')
    units = _jsonl(files['units.jsonl'])
    leaf_codes, row_count, blank_count = _units(data_dir, metadata['inputs'], units)
    report = _json(files['report.json'])
    _counts(report, units, row_count, blank_count)
    expected = _per_code(units, leaf_codes)
    with files['per_code.csv'].open(newline='', encoding='utf-8') as stream:
        observed = list(csv.DictReader(stream, strict=True))
    _check(expected == observed, 'per-code coverage')
    _check(
        sum(int(row['exact_units']) for row in observed) == report['text_only_exact_n']
        and sum(int(row['verified_units']) for row in observed) == report['verified_pair_n'],
        'per-code numerator totals',
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args()
    try:
        reconcile(args.data_dir, args.run_id, args.outputs_sha256)
    except Mismatch as error:
        print(f'DBE reconciliation differs: {error}', file=sys.stderr)
        return 1
    except (
        OSError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        csv.Error,
        pl.exceptions.PolarsError,
    ):
        print('DBE reconciliation refused: invalid or unavailable artifact', file=sys.stderr)
        return 2
    print('equal')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
