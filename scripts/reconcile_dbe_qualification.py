'''Independently check the synthetic Arizona DBE sample and measured counts.'''

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import polars as pl
import reconcile_dbe_pilot as prior
from reconcile_bea_io_tables import NumericCell, read_sheet

LAYOUT = 'synthetic-az-utracs-v1'
HEADER = (
    'Firm ID', 'Firm Name', 'Street', 'City', 'State', 'Business Description',
    'DBE Status', 'Certified NAICS', 'NAICS Edition', 'Certifier', 'Certification Title',
)
CHECK = prior._check
OUTCOMES = ('exact', 'broader', 'ambiguous', 'unmapped')


def _hash(text):
    return sha256(text.encode('utf-8')).hexdigest()


def _identifier(value):
    CHECK(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', value), 'artifact identifier')
    return value


def _workbook(data_dir, inputs):
    snapshot_id = _identifier(inputs['snapshot_id'])
    root = data_dir / 'raw/dbe-qualification' / snapshot_id
    receipt = prior._json(prior._authenticate(root / 'snapshot.json', inputs['snapshot_sha256']))
    CHECK(
        (receipt['layout'], receipt['scope'], receipt['snapshot_id'])
        == (LAYOUT, 'synthetic', snapshot_id), 'snapshot identity',
    )
    record = receipt['directory']
    raw = prior._member(root, 'directory.xlsx', record)
    locator = f'dbe-qualification/{snapshot_id}/directory.xlsx'
    manifest = prior._jsonl(data_dir / 'raw/manifest.jsonl')
    CHECK(record['path'] == locator, 'original workbook locator')
    CHECK([entry for entry in manifest if entry['path'] == locator] == [record], 'raw manifest')
    grid = read_sheet(raw, 'Synthetic AZ UTRACS DBE')
    CHECK(tuple(grid[0].get(i) for i in range(len(HEADER))) == HEADER, 'workbook header')
    CHECK(all(set(row) <= set(range(len(HEADER))) for row in grid.values()), 'workbook width')
    CHECK(not any(isinstance(cell, NumericCell) for row in grid.values() for cell in row.values()),
          'workbook requires text cells')
    delivered = max(grid)
    rows = {}
    for index in range(1, delivered + 1):
        cells = grid.get(index, {})
        if cells.get(6) == 'Active DBE':
            rows[f'{snapshot_id}:{index + 1}'] = tuple(
                str(cells.get(column, '')) for column in range(len(HEADER))
            )
    CHECK(
        delivered == receipt['source_rows'] == receipt['expected_rows']
        and len(rows) == receipt['row_count']
        and sum(bool(cells[7].strip()) for cells in rows.values()) == receipt['entry_count'],
        'snapshot counts',
    )
    return delivered, rows


def _entity_key(text):
    return ' '.join(re.findall(r'[^\W_]+', prior._exact(text)))


def _name_tokens(name):
    return set(name.split()) - {'llc', 'inc', 'ltd', 'corp', 'corporation', 'company', 'co', 'the'}


def _groups(rows, link_evidence):
    resolved = {row['row_id']: row['firm_group_id'] for row in link_evidence}
    CHECK(
        len(resolved) == len(link_evidence) and resolved.keys() <= rows.keys(),
        'link evidence scope',
    )
    names = defaultdict(set)
    addresses = defaultdict(set)
    keys = {}
    for row_id, cells in rows.items():
        name = _entity_key(cells[1])
        address = tuple(_entity_key(part) for part in cells[2:5])
        keys[row_id] = name, address
        if name:
            names[name].add(address)
        if name and all(address):
            addresses[address].add(name)
    groups = {}
    for row_id, cells in rows.items():
        name, address = keys[row_id]
        firm_id = cells[0].strip()
        group = None
        if firm_id:
            group = _hash(f'firm-id:{firm_id}')
        elif row_id in resolved:
            group = resolved[row_id]
        elif name and all(address) and len(names[name]) == 1:
            conflicts = addresses[address] - {name}
            if not any(_name_tokens(name) & _name_tokens(other) for other in conflicts):
                group = _hash('directory:' + '|'.join((name, *address)))
        groups[row_id] = group
    return groups


def _selection(snapshot_id, rows, groups):
    units = defaultdict(list)
    blank = 0
    for row_id, cells in rows.items():
        text = prior._exact(cells[5])
        if not text:
            blank += 1
            continue
        group = groups[row_id]
        key = ('confirmed', group, text) if group else ('provisional', row_id, text)
        units[key].append(row_id)

    def key_rank(key):
        payload = json.dumps(
            [20261205, snapshot_id, *key], separators=(',', ':'), ensure_ascii=False,
        )
        return _hash(payload), key

    ranked = sorted(units, key=key_rank)[:200]
    selected = set(ranked)
    sample = {
        'seed': 20261205,
        'cap': 200,
        'algorithm': 'sha256-json-array-v1',
        'eligible_units': len(units),
        'blank_rows': blank,
        'collapsed_rows': len(rows) - blank - len(units),
        'units': [{'key': list(key), 'row_ids': units[key]} for key in ranked],
    }
    return sample, units, {key: value for key, value in units.items() if key in selected}


def _decision_key(decision):
    return decision['outcome'], decision['code'], set(decision['candidates'])


def _frozen_claims(frozen, decisions, item_ids):
    files = {role: prior._pinned_record(record) for role, record in frozen['members'].items()}
    role_rows = {
        role: prior._jsonl(files[role]) for role in ('primary', 'second', 'adjudication')
    }
    primary, second, adjudicated = (
        {entry['item_id']: entry for entry in role_rows[role]}
        for role in ('primary', 'second', 'adjudication')
    )
    CHECK(
        len(primary) == len(role_rows['primary'])
        and len(second) == len(role_rows['second'])
        and len(adjudicated) == len(role_rows['adjudication'])
        and set(primary) == set(item_ids.values())
        and set(second) <= set(primary)
        and all(row['outcome'] in OUTCOMES for row in primary.values()),
        'frozen review coverage',
    )
    disputes = {
        item for item, entry in second.items()
        if _decision_key(primary[item]) != _decision_key(entry)
    }
    CHECK(set(adjudicated) == disputes, 'frozen review coverage')
    misses = {primary[item]['outcome'] for item, row in adjudicated.items()
              if row['outcome'] == 'exact'}
    queue = set()
    by_outcome = {}
    for outcome in OUTCOMES:
        items = [item for item, row in primary.items() if row['outcome'] == outcome]
        items.sort(key=lambda item: (_hash(f'20261205:{outcome}:{item}'), item))
        if outcome != 'exact' and outcome not in misses:
            items = items[:max(20, (len(items) + 9) // 10)]
        queue.update(items)
        by_outcome[outcome] = len(items)
    coverage = {
        'primary': len(primary),
        'second': len(second),
        'disagreements': len(disputes),
        'changes': sum(_decision_key(primary[i]) != _decision_key(row)
                       for i, row in adjudicated.items()),
        'required_by_outcome': by_outcome,
    }
    CHECK(set(second) == queue and coverage == frozen['coverage'], 'frozen review coverage')
    CHECK({**primary, **adjudicated} == decisions, 'frozen review outcomes')
    time = prior._jsonl(files['time'])
    CHECK(time and time == frozen['time'], 'frozen review logistics')
    elapsed = time[0].get('elapsed_seconds')
    CHECK(
        time[0].get('review_mode') == 'synthetic'
        and time[0].get('shared_model_weights') is False
        and type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed >= 0,
        'frozen review logistics',
    )
    return coverage


def _review(data_dir, inputs, rows):
    work = data_dir / 'derived/dbe-qualification/work' / _identifier(inputs['review_id'])
    prepared = prior._json(prior._authenticate(work / 'prepare.json', inputs['prepare_sha256']))
    CHECK(
        (prepared['layout'], prepared['scope'], prepared['snapshot_id'],
         prepared['snapshot_sha256'])
        == (LAYOUT, 'synthetic', inputs['snapshot_id'], inputs['snapshot_sha256']),
        'preparation snapshot',
    )
    files = {name: prior._member(work, name, record) for name, record in
             (prepared['inventory'] | prepared['qualification_inventory']).items()}
    links = prior._jsonl(files['link-evidence.jsonl']) if 'link-evidence.jsonl' in files else []
    groups = _groups(rows, links)
    sample, population, selected = _selection(inputs['snapshot_id'], rows, groups)
    CHECK(prior._json(files['sample.json']) == sample, 'sample differs from original workbook')
    keys = sorted({text for _, _, text in selected}, key=lambda text: (_hash(text), text))
    item_ids = {key: f'dbe-{i:08d}' for i, key in enumerate(keys, 1)}
    assignments = {row_id: text for (*_, text), ids in selected.items() for row_id in ids}
    CHECK(prior._jsonl(files['assignments.jsonl']) == [
        {'row_id': row_id, 'description_key': assignments[row_id],
         'item_id': item_ids[assignments[row_id]]}
        for row_id in rows if row_id in assignments
    ], 'sample blind item projection')
    frozen_dir = work / 'frozen'
    frozen = prior._json(prior._authenticate(frozen_dir / 'review.json', inputs['review_sha256']))
    CHECK(frozen['prepare_sha256'] == inputs['prepare_sha256'], 'frozen review lineage')
    annotations = prior._jsonl(prior._authenticate(
        frozen_dir / 'annotations.jsonl', frozen['annotations_sha256'],
    ))
    decisions = {row['item_id']: row for row in annotations}
    CHECK(len(annotations) == len(decisions) and set(decisions) == set(item_ids.values()),
          'frozen review coverage')
    coverage = _frozen_claims(frozen, decisions, item_ids)
    with files['blind.csv'].open(newline='', encoding='utf-8') as stream:
        packet = {row['item_id']: row['description'] for row in csv.DictReader(stream)}
    CHECK(set(packet) == set(item_ids.values()), 'blind packet coverage')
    masked_empty = sum(not value for value in packet.values())
    return sample, population, selected, item_ids, decisions, coverage, masked_empty


def _copy_status(population, item_ids, reference_text, dispositions):
    identities = defaultdict(set)
    for kind, entity, text in population:
        identities[text].add((kind, entity))
    source_keys = {text: prior._wording_key(text) for text in identities}
    reference_keys = {name: prior._wording_key(text) for name, text in reference_text.items()}
    by_item = {}
    for text, item_id in item_ids.items():
        flags = set()
        key = source_keys[text]
        for name, exact in prior._wording_matches(key, reference_keys):
            flags.add('reference_exact_hit' if exact else 'reference_near_hit')
            status = 'reference_copy' if exact else prior._copy_decision(
                item_id, name, dispositions,
            )
            if status != 'independent':
                flags.add(status)
        for other, exact in prior._wording_matches(key, source_keys):
            if len(identities[text] | identities[other]) <= 1:
                continue
            duplicate = exact or key[2] == source_keys[other][2]
            flags.add('source_duplicate' if duplicate else 'source_near_duplicate')
            locator = 'source:' + _hash(other)
            status = prior._copy_decision(item_id, locator, dispositions)
            if status != 'independent':
                flags.add(status)
        by_item[item_id] = flags
    return by_item


def _certified(row_ids, rows, code, references):
    flags, support = set(), []
    has_naics = False
    for row_id in row_ids:
        cells = rows[row_id]
        native, edition, authority = (cells[7].strip(), cells[8], cells[9].strip())
        if not re.fullmatch(r'[0-9]{2,6}', native):
            if native:
                flags.add('certification_malformed')
            continue
        has_naics = True
        if edition not in {str(year) for year in prior.VINTAGES}:
            flags.add('edition_unresolved')
        elif not authority:
            flags.update(('mapping_unsupported', 'authority_unresolved'))
        else:
            mapped = prior._map_code(native, int(edition), *references)
            if mapped == code:
                support.append((row_id, 1, native, int(edition), authority))
            elif mapped:
                flags.add('certification_conflict')
            else:
                flags.add('mapping_unsupported')
    if not has_naics:
        flags.add('certification_absent')
    if support:
        flags.discard('certification_conflict')
    return support, flags


def _check_units(rows, selected, item_ids, decisions, copy_flags, references, units):
    by_key = {}
    for unit in units:
        group = unit['firm_group_id']
        key = (
            ('confirmed', group, unit['description_key']) if group
            else ('provisional', unit['row_ids'][0], unit['description_key'])
        )
        by_key[key] = unit
    CHECK(len(units) == len(by_key) and set(by_key) == set(selected), 'measured sample membership')
    for (kind, entity, text), row_ids in selected.items():
        unit = by_key[kind, entity, text]
        item_id = item_ids[text]
        decision = decisions[item_id]
        outcome = decision['outcome']
        code = decision['code'] if outcome == 'exact' else None
        CHECK(
            (unit['row_ids'], unit['item_id'], unit['outcome'], unit['code'])
            == (row_ids, item_id, outcome, code), 'measured blind decisions',
        )
        flags = set(copy_flags[item_id])
        if kind == 'provisional':
            flags.add('linkage_provisional')
        support = []
        if outcome == 'exact':
            CHECK(code in references[0], 'canonical exact code')
            support, certification = _certified(row_ids, rows, code, references)
            flags.update(certification)
        observed = [
            (entry['row_id'], entry['ordinal'], entry['native_code'],
             entry['native_edition'], entry['authority'])
            for entry in unit['support']
        ]
        CHECK(observed == support, 'certified pair evidence')
        wording = next((cause for cause in prior.LOSS_ORDER[:3] if cause in flags), 'independent')
        verified = bool(support) and wording == 'independent'
        loss = None
        if code and not verified:
            loss = next((cause for cause in prior.LOSS_ORDER if cause in flags), None)
        CHECK(
            (unit['verified'], unit['copy_status'], unit['primary_failure'], unit['flags'])
            == (verified, wording, loss, sorted(flags)), 'verified pair and loss',
        )


def _aggregates(report, units, delivered, rows, sample, review_coverage, masked_empty):
    texts = Counter(unit['description_key'] for unit in units)
    firms = Counter(unit['firm_group_id'] for unit in units if unit['firm_group_id'])
    outcomes = Counter(unit['outcome'] for unit in units)
    losses = Counter(unit['primary_failure'] for unit in units if unit['primary_failure'])
    codes = [cells[7].strip() for cells in rows.values() if cells[7].strip()]
    checks = {
        'scope': 'synthetic', 'layout': LAYOUT, 'raw_rows': delivered, 'eligible_rows': len(rows),
        'excluded_rows': delivered - len(rows), 'blank_rows': sample['blank_rows'],
        'collapsed_rows': sample['collapsed_rows'], 'eligible_units': sample['eligible_units'],
        'unsampled_units': sample['eligible_units'] - len(units), 'sample_cap': sample['cap'],
        'review_coverage': review_coverage,
        'masked_to_empty': masked_empty,
        'entry_kind_counts': dict(Counter(
            'naics' if re.fullmatch(r'[0-9]{2,6}', code) else 'malformed' for code in codes
        )),
        'flag_counts': dict(Counter(flag for unit in units for flag in unit['flags'])),
        'outcome_counts': {
            label: outcomes[label] for label in ('exact', 'broader', 'ambiguous', 'unmapped')
        },
        'primary_failure_counts': {kind: losses[kind] for kind in prior.LOSS_ORDER},
        'primary_failure_order': list(prior.LOSS_ORDER),
        'distinct_texts': len(texts),
        'repeated_text_keys': sum(count > 1 for count in texts.values()),
        'repeated_text_units': sum(count for count in texts.values() if count > 1),
        'largest_text_group_units': max(texts.values(), default=0),
        'confirmed_firms': len(firms),
        'max_units_per_confirmed_firm': max(firms.values(), default=0),
    }
    confirmed = [unit for unit in units if unit['firm_group_id']]
    for prefix, subset in (('', units), ('confirmed_', confirmed)):
        n = len(subset)
        exact = sum(unit['outcome'] == 'exact' for unit in subset)
        verified = sum(unit['verified'] for unit in subset)
        checks[f'{prefix}denominator'] = n
        checks[f'{prefix}text_only_exact_rate'] = exact / n if n else None
        checks[f'{prefix}verified_pair_yield'] = verified / n if n else None
        if prefix:
            checks.update(confirmed_exact_n=exact, confirmed_verified_n=verified)
        else:
            checks.update(text_only_exact_n=exact, verified_pair_n=verified)
    checks.update(
        provisional_units=len(units) - len(confirmed),
        provisional_exact_n=checks['text_only_exact_n'] - checks['confirmed_exact_n'],
        provisional_verified_n=checks['verified_pair_n'] - checks['confirmed_verified_n'],
    )
    for label, expected in checks.items():
        CHECK(report[label] == expected, f'aggregate {label}')


def reconcile(data_dir: Path, run_id: str, outputs_sha256: str) -> None:
    directory = data_dir / 'derived/dbe-qualification/runs' / _identifier(run_id)
    inventory = prior._json(prior._authenticate(directory / 'outputs.json', outputs_sha256))
    CHECK(set(inventory) == prior.RUN_FILES, 'run inventory')
    files = {name: prior._member(directory, name, record) for name, record in inventory.items()}
    metadata = prior._json(files['inputs.json'])
    CHECK((metadata['run_id'], metadata['layout']) == (run_id, LAYOUT), 'run identity')
    inputs = metadata['inputs']
    delivered, rows = _workbook(data_dir, inputs)
    sample, population, selected, item_ids, decisions, coverage, masked_empty = _review(
        data_dir, inputs, rows,
    )
    reference_receipt = prior._json(prior._pinned_record(inputs['references']))
    CHECK(_identifier(reference_receipt['codes_run']).startswith('fixture-'), 'fixture references')
    leaf_codes, native_codes, links, full, reference_text = prior._references(data_dir, inputs)
    titles = sorted({cells[10] for cells in rows.values()
                     if re.fullmatch(r'[0-9]{2,6}', cells[7].strip()) and cells[10]})
    reference_text.update({f'certified-title:{i}': title for i, title in enumerate(titles)})
    evidence = prior._json(prior._pinned_record(inputs['evidence']))
    dispositions = {record['hit_id']: record['status'] for record in evidence['copy_decisions']}
    flags = _copy_status(population, item_ids, reference_text, dispositions)
    units = prior._jsonl(files['units.jsonl'])
    _check_units(rows, selected, item_ids, decisions, flags,
                 (leaf_codes, native_codes, links, full), units)
    report = prior._json(files['report.json'])
    CHECK(report['cost'] == prior._json(prior._pinned_record(inputs['costs'])), 'cost inputs')
    _aggregates(report, units, delivered, rows, sample, coverage, masked_empty)
    with files['per_code.csv'].open(newline='', encoding='utf-8') as file:
        observed = list(csv.DictReader(file, strict=True))
    CHECK(prior._per_code(units, leaf_codes) == observed, 'per-code coverage')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args()
    try:
        reconcile(args.data_dir, args.run_id, args.outputs_sha256)
    except prior.Mismatch as error:
        print(f'DBE qualification reconciliation differs: {error}', file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, IndexError, csv.Error,
            BadZipFile, ParseError, pl.exceptions.PolarsError):
        print('DBE qualification reconciliation refused: invalid artifact', file=sys.stderr)
        return 2
    print('equal')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
