'''Reconcile a detached Stage 13 comparison against its selected annual evidence.'''

import argparse
import hashlib
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from math import isfinite
from pathlib import Path
from time import monotonic

import polars as pl
import stage13_independent as independent

from embedding_data import stage13_acs_source as source_inputs
from embedding_data import stage13_inputs as pins
from embedding_data import target_io

def output_schemas():
    '''Ordered physical contracts for all three aggregate tables, including empty publications.'''
    text = pl.String
    number = pl.Float64
    count = pl.UInt64
    years = pl.List(pl.UInt16)
    strings = pl.List(text)
    extra = dict(
        native_coverage_n=count,
        native_coverage_mass=number,
        fractional_support_mass=number,
        denominator_fractional_support_mass=number,
    )
    masses = dict(
        cell_weight_sum_exact=text,
        denominator_weight_sum_exact=text,
        cell_mass=number,
        denominator_mass=number,
    )
    component = pl.Struct(
        dict(
            component_year=pl.UInt16,
            n_unweighted=count,
            cell_weight_sum_exact=text,
            cell_mass=number,
            denominator_n_unweighted=count,
            denominator_weight_sum_exact=text,
            denominator_mass=number,
            **extra,
        )
    )
    panel = pl.Struct(
        dict(
            **extra,
            cell_component_years=years,
            estimate=number,
            se=number,
            reason=text,
            point_status=text,
            se_status=text,
            se_reason=text,
            undefined_replicates=years,
            requested_years=years,
            component_years=years,
            components=pl.List(component),
            flags=strings,
            n_unweighted=count,
            denominator_n_unweighted=count,
            **masses,
        )
    )
    draw = pl.Struct(dict(estimate=number, reason=text, **masses))
    ledger = dict.fromkeys(
        (
            'annual_run_id',
            'annual_sha256',
            'product_id',
            'view',
            'frame',
            *independent.STAT,
            'decision_id',
            'disposition',
            'cell_weight_sum_exact',
            'denominator_weight_sum_exact',
            'point_status',
            'point_reason',
            'se_status',
            'se_reason',
        ),
        text,
    )
    ledger.update(
        pool_divisor=pl.UInt8,
        n_unweighted=count,
        denominator_n_unweighted=count,
        cell_mass=number,
        denominator_mass=number,
        value=number,
        se=number,
        flags=strings,
        reasons=strings,
        unit_a_candidates=strings,
        unit_b_candidates=strings,
    )
    common = dict(sample_id=text, paired_difference=number)
    return {
        'selection.parquet': ledger,
        'five_year_comparison.parquet': dict(
            **ledger,
            **common,
            full=panel,
            recent=panel,
            paired_se=number,
            undefined_paired_replicates=years,
            paired_reason=text,
            no_additional_component_support=pl.Boolean,
        ),
        'five_year_replicates.parquet': dict(
            **dict.fromkeys(independent.KEY, text),
            **common,
            replicate=pl.UInt16,
            full=draw,
            recent=draw,
            paired_reason=text,
        ),
    }


OUTPUT_SCHEMAS = output_schemas()


class Counts:
    def __init__(self):
        self.expected = Counter()
        self.matched = Counter()
        self.failures = Counter()
        self.examples = []

    def discrepancy(self, check, identity):
        self.failures[check] += 1
        if len(self.examples) < 32:
            self.examples.append({'check': check, 'key': identity})

    def check(self, name, identity, ok):
        self.expected[name] += 1
        if ok:
            self.matched[name] += 1
        else:
            self.discrepancy(name, identity)


def equivalent(left, right, field=''):
    if left is None or right is None:
        return left is right
    if field.endswith('_exact'):
        if not isinstance(left, str) or not isinstance(right, str):
            return False
        try:
            return Decimal(left) == Decimal(right)
        except InvalidOperation, TypeError:
            return False
    if type(left) is not type(right):
        return False
    if isinstance(left, float):
        return isfinite(left) and isfinite(right) and abs(left - right) <= 1e-8 + 1e-12 * abs(left)
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            equivalent(v, right[k], k) for k, v in left.items()
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(equivalent(a, b) for a, b in zip(left, right))
    return left == right


def compare_rows(expected, stored, key, counts, name):
    '''Two-sided ordered merge, keeping only the two current records.'''
    counts.expected.setdefault(name, 0)
    counts.matched.setdefault(name, 0)
    expected, stored = iter(expected), iter(stored)
    a, b = next(expected, None), next(stored, None)
    while a is not None or b is not None:
        if b is None or (a is not None and key(a) < key(b)):
            counts.expected[name] += 1
            counts.discrepancy(name + '_missing', key(a))
            a = next(expected, None)
        elif a is None or key(a) > key(b):
            counts.discrepancy(name + '_unexpected', key(b))
            b = next(stored, None)
        else:
            counts.check(name, key(a), equivalent(a, b))
            a, b = next(expected, None), next(stored, None)


MEMBERS = {
    'inputs.json',
    'report.json',
    'citations.json',
    'selection.parquet',
    'r32_applicability.json',
    'vintage_disposition.json',
    'v9_calibration.json',
    'v9_decisions.json',
    'v12.json',
    'five_year_comparison.parquet',
    'five_year_replicates.parquet',
}
CONTROLS = {
    'selection.parquet',
    'r32_applicability.json',
    'v9_calibration.json',
    'v9_decisions.json',
    'v12.json',
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


class Identities(dict):
    '''Retain the first selected identity when later authentication revisits a path.'''

    def __setitem__(self, path, value):
        if path in self and self[path] != value:
            raise ValueError(f'{path.name}: selected file changed')
        super().__setitem__(path, value)


def bind(identities, *paths):
    for path in paths:
        identities[path] = pins._file_identity(path.lstat())


def node_paths(root, mapping, identities):
    upstream = mapping.inputs['selected_upstreams']
    request = upstream['request']
    codes = upstream['provenance']['codes']
    pair = dict(id=request['codes_run'], sha256=request['codes_outputs_sha256'])
    pins._record(pair)
    require(
        (pair['id'], pair['sha256']) == (codes['run_id'], codes['outputs_sha256']),
        'Stage 4 selection',
    )
    directory = target_io.relative_file(root, 'derived/codes/' + pair['id'])
    manifest = target_io.relative_file(directory, 'outputs.json')
    bind(identities, directory, manifest)
    raw = pins._RegularFile(manifest).read_bytes()
    require(digest(raw) == pair['sha256'], 'Stage 4 detached pin')
    inventory = pins._object(raw)
    result = {}
    for system in ('naics', 'soc'):
        table = system + '_nodes'
        name = table + '.parquet'
        path = target_io.relative_file(directory, name)
        bind(identities, path)
        record = codes['tables'][table]
        require(
            all(record[k] == inventory[name][k] for k in ('size', 'sha256')), 'Stage 4 provenance'
        )
        identities[path] = pins._bytes(path, inventory[name])
        pins._check_table(path, record, identities[path])
        result[system] = path
    return result


def authenticate(root, run_id, pin, identities):
    require(pins.RUN_ID.fullmatch(run_id) and pins.PIN.fullmatch(pin), 'release identity')
    directory = target_io.relative_file(root, f'derived/stage13/core-verification/{run_id}')
    manifest = target_io.relative_file(directory, 'outputs.json')
    bind(identities, directory, manifest)
    raw = pins._RegularFile(manifest).read_bytes()
    require(digest(raw) == pin, 'outputs pin')
    inventory = pins._object(raw)
    require(
        inventory.keys() == MEMBERS
        and {p.name for p in directory.iterdir()} == MEMBERS | {'outputs.json'},
        'release roster',
    )
    for name, record in inventory.items():
        path = target_io.relative_file(directory, name)
        identities[path] = pins._bytes(path, record)
        if name in OUTPUT_SCHEMAS:
            try:
                pins._check_table(path, record, identities[path], OUTPUT_SCHEMAS[name])
            except ValueError as exc:
                raise ValueError(f'{name}: {exc}') from exc
    inputs = pins._json_member(directory / 'inputs.json', inventory['inputs.json'])
    require(
        inputs['run_id'] == run_id and inputs['schema'] == 'stage13-inputs-v1', 'input identity'
    )
    for name in ('selector', 'controls'):
        require(digest(inputs[name].encode()) == inputs[name + '_sha256'], name + ' pin')
    controls = pins._object(inputs['controls'].encode())
    require(controls.keys() == CONTROLS, 'control roster')
    for name, record in controls.items():
        require(
            record == {k: inventory[name][k] for k in ('size', 'sha256')}, 'control member pin'
        )
    pairs = pins._object(inputs['selector'].encode())
    require(
        pairs['schema_version'] == 'stage13-selection-v1'
        and pairs['runs'].keys() == pins.ROOTS.keys(),
        'selector roster',
    )
    runs = {}
    for key, pair in pairs['runs'].items():
        names = frozenset()
        if key in pins.BUNDLES:
            names = None
        if key == 'acs_r5':
            names = frozenset(
                n + '.parquet'
                for n in (
                    'target_support',
                    'target_units',
                    'targets_observed',
                    'targets_canonical',
                    'targets_allocated_area_mix',
                )
            )
        pins._record(pair)
        parent = target_io.relative_file(root, pins.ROOTS[key] + '/' + pair['id'])
        consumed = (
            names
            if names is not None
            else {
                *(n + '.parquet' for n in pins.profiles.tables(pins.BUNDLES[key])),
                'report.json',
            }
        )
        bind(
            identities,
            parent,
            *(
                target_io.relative_file(parent, n)
                for n in {'outputs.json', 'inputs.json', *consumed}
            ),
        )
        run = pins.open_run(root, key, pair, members=names)
        source_inputs._unchanged(identities)
        runs[key] = run
    pins.validate_lineage(runs)
    return directory, runs, inventory


def official_decisions(directory, runs, inventory):
    calibration = pins._json_member(
        directory / 'v9_calibration.json', inventory['v9_calibration.json']
    )
    decisions = pins._json_member(directory / 'v9_decisions.json', inventory['v9_decisions.json'])
    calibration_pin = inventory['v9_calibration.json']['sha256']
    require(
        decisions['calibration_sha256'] == calibration_pin
        and decisions['approval_reference'].strip(),
        'decision calibration identity',
    )
    require(
        calibration['schema'] == 'stage13-v9-v1'
        and decisions['schema'] == 'stage13-v9-decisions-v1'
        and set(calibration['reconciliation']) == {'acs', 'cps'}
        and all(not v['discrepancies'] for v in calibration['reconciliation'].values()),
        'V9 calibration or decisions schema',
    )
    scopes = {
        tuple(s[k] for k in independent.SCOPE)
        for s in calibration['scopes']
        if s['frame'] == 'native'
    }
    adopted = set()
    for row in decisions['scopes']:
        identity = tuple(row[k] for k in independent.SCOPE)
        require(
            identity not in adopted and row['evidence_sha256'] == calibration_pin,
            'decision scope identity',
        )
        adopted.add(identity)
        survey = row['source']
        run = runs[{'acs': 'acs_profiles', 'cps': 'cps_sections'}[survey]]
        require(
            calibration['publications'][survey] == {'run_id': run.run_id, 'sha256': run.pin}
            and (row['run_id'], row['sha256']) == (run.run_id, run.pin),
            'decision publication',
        )
        require(
            row['disposition'] in ('adopted', 'descriptive', 'deferred')
            and (row['rule'] is not None) == (row['disposition'] == 'adopted'),
            'decision disposition',
        )
        rule = row['rule']
        if rule is None:
            continue
        if rule['kind'] == 'minimum_count':
            require(
                set(rule) == {'kind', 'minimum'}
                and type(rule['minimum']) is int
                and rule['minimum'] > 0,
                'decision minimum count',
            )
        else:
            require(
                set(rule) == {'kind', 'limit', 'positive_se'}
                and rule['kind'] in ('absolute_se', 'relative_se')
                and type(rule['positive_se']) is bool
                and type(rule['limit']) in (float, int)
                and isfinite(rule['limit'])
                and rule['limit'] >= 0,
                'decision precision',
            )
    require(scopes == adopted, 'decision roster')
    return decisions


def key(row):
    return tuple((v is not None, v) for v in (row[k] for k in independent.KEY))


def roster(directory, runs, metadata, decisions, work, checks):
    registry = independent.endpoint_registry(metadata['registry_paths'])
    fields = independent.KEY
    # NULL product IDs sort before non-null SQLite TEXT keys. Use a disjoint empty ID
    # in the index because every non-null product ID is a SHA-256.
    with closing(sqlite3.connect(work / 'expected.sqlite')) as db:
        db.execute(
            'CREATE TABLE expected ('
            + ', '.join(fields)
            + ', payload, PRIMARY KEY ('
            + ', '.join(fields)
            + ')) WITHOUT ROWID'
        )
        sql = 'INSERT INTO expected VALUES (' + ','.join('?' for _ in range(len(fields) + 1)) + ')'
        for name in ('acs_r5', 'acs_profiles'):
            selected = independent.selected_rows(runs[name], decisions, metadata, registry)
            db.executemany(
                sql,
                (
                    (*[r[k] if r[k] is not None else '' for k in fields], json.dumps(r))
                    for r in selected
                ),
            )
        expected = (
            json.loads(payload)
            for (payload,) in db.execute(
                'SELECT payload FROM expected ORDER BY ' + ', '.join(fields)
            )
        )
        frozen = pl.scan_parquet(directory / 'selection.parquet').sort(fields)
        compare_rows(expected, independent.rows(frozen), key, checks, 'selection')
        return frozen


def compare_panel(expected, actual, row, checks, name):
    for field, value in expected.items():
        checks.check(name + '_' + field, key(row), equivalent(value, actual.get(field), field))
    require(expected.keys() == actual.keys(), 'unexpected panel fields')


def compare_key(row, comparison, replicates, facts, baseline, checks):
    scope = key(row)
    for k, v in row.items():
        checks.check('comparison_annual_' + k, scope, equivalent(v, comparison[k], k))
    checks.check('comparison_sample', scope, comparison['sample_id'] == 'us2024c')
    origins = facts.slot(row)
    panels = []
    for side, years in [('full', range(2020, 2025)), ('recent', range(2023, 2025))]:
        support, series = independent.summarize(
            row, years, origins, baseline, profile=row['product_id'] is None
        )
        compare_panel(support, comparison[side], row, checks, side)
        panels.append((support, series))
    (full, a), (recent, b) = panels
    differences, undefined, se = independent.paired_sdr(
        [r['estimate'] for r in a], [r['estimate'] for r in b]
    )
    reasons = [
        ','.join(
            side + ':' + r['reason'] for side, r in (('full', x), ('recent', y)) if r['reason']
        )
        or None
        for x, y in zip(a, b, strict=True)
    ]
    checks.check('paired_se', scope, equivalent(se, comparison['paired_se']))
    checks.check(
        'paired_difference', scope, equivalent(differences[0], comparison['paired_difference'])
    )
    checks.check(
        'undefined_paired_replicates',
        scope,
        undefined == comparison['undefined_paired_replicates'],
    )
    checks.check(
        'paired_reason',
        scope,
        (reasons[0] or ('undefined_replicate' if undefined else None))
        == comparison['paired_reason'],
    )
    marker = (
        row['universe'].endswith(':strict')
        and full['component_years'] == recent['component_years']
    )
    checks.check(
        'no_additional_component_support',
        scope,
        marker == comparison['no_additional_component_support'],
    )
    for i, rep in enumerate(replicates, 1):
        if rep is None or key(rep) != scope or rep['replicate'] != i:
            checks.check('replicate_roster', (*scope, i), False)
            continue
        checks.check('replicate_roster', (*scope, i), True)
        checks.check('replicate_sample', scope, rep['sample_id'] == 'us2024c')
        for side, series in [('full', a), ('recent', b)]:
            for field, expected in series[i].items():
                checks.check(
                    'replicate_' + side + '_' + field,
                    (*scope, i),
                    equivalent(expected, rep[side][field], field),
                )
        checks.check(
            'replicate_paired_difference',
            (*scope, i),
            equivalent(differences[i], rep['paired_difference']),
        )
        checks.check('replicate_paired_reason', (*scope, i), reasons[i] == rep['paired_reason'])


def check_panels(directory, root, runs, meta, ledger, work, identities, checks):
    from decimal import localcontext
    from itertools import islice

    import stage9_independent_estimates as historical

    groups = ['annual_run_id', 'product_id', 'unit_a_type', 'unit_b_type', 'universe']
    selected = ledger.select(groups).unique().collect()
    comparisons = pl.scan_parquet(directory / 'five_year_comparison.parquet')
    draws = pl.scan_parquet(directory / 'five_year_replicates.parquet')
    n = ledger.select(pl.len()).collect().item()
    checks.check('comparison_count', (), comparisons.select(pl.len()).collect().item() == n)
    checks.check('replicate_count', (), draws.select(pl.len()).collect().item() == 80 * n)
    if not n:
        return
    source, categories = independent.aligned(root, runs, work, identities)
    meta['node_paths'] = node_paths(root, runs['mapping'], identities)
    products = {p['product_id']: p for p in historical.products()}
    for group in selected.iter_rows(named=True):
        pred = pl.all_horizontal(pl.col(k).eq_missing(v) for k, v in group.items())
        subset = ledger.filter(pred).sort(independent.KEY)
        ordered = independent.rows(comparisons.filter(pred).sort(independent.KEY))
        reps = independent.rows(draws.filter(pred).sort(*independent.KEY, 'replicate'))
        origins = subset.select('unit_a').unique().collect()['unit_a'].to_list()
        with tempfile.TemporaryDirectory(dir=work) as scratch, localcontext() as ctx:
            ctx.prec = 70
            local = Path(scratch)
            if group['product_id'] is None:
                facts = independent.profile_facts(source, group, categories, meta, origins, local)
            else:
                facts = independent.native_facts(
                    source, products[group['product_id']], categories, meta, origins, local
                )
            with closing(sqlite3.connect(local / 'lookup.sqlite')) as db:
                baseline = local / 'baseline.parquet'
                index = independent.FactIndex(
                    db,
                    facts,
                    profile=group['product_id'] is None,
                    allocated=group['product_id'] is not None
                    and products[group['product_id']]['view'].startswith('allocated'),
                )
                db.execute(
                    'CREATE TABLE coverage (origin,year,n,mass, '
                    'PRIMARY KEY(origin,year)) WITHOUT ROWID'
                )
                if baseline.exists():
                    db.executemany(
                        'INSERT INTO coverage VALUES (?,?,?,?)',
                        (
                            (r['unit_a'], r['MULTYEAR'], r['n'], str(r['mass']))
                            for r in independent.rows(pl.scan_parquet(baseline))
                        ),
                    )
                for row, cmp in zip(independent.rows(subset), ordered, strict=True):
                    if key(row) != key(cmp):
                        checks.discrepancy('comparison_roster', key(row))
                        continue
                    cov = {
                        y: (n, Decimal(mass))
                        for y, n, mass in db.execute(
                            'SELECT year,n,mass FROM coverage WHERE origin=?', (row['unit_a'],)
                        )
                    }
                    batch = list(islice(reps, 80))
                    batch.extend([None] * (80 - len(batch)))
                    compare_key(row, cmp, batch, index, cov, checks)
                require(next(reps, None) is None, 'extra replicate rows')


def reconcile(root, run_id, pin, control):
    from embedding_data.acs_mapping_io import safe_path

    control = control.parent.resolve(strict=True) / control.name
    safe_path(control)
    control.mkdir()
    start = monotonic()
    checks = Counts()
    identities = Identities()
    elapsed = {}
    try:
        with tempfile.TemporaryDirectory(dir=control) as tmp:
            work = Path(tmp)
            directory, runs, inventory = authenticate(root, run_id, pin, identities)
            decisions = official_decisions(directory, runs, inventory)
            _, _, delivery, _, paths = source_inputs._selection(
                root, runs['ipums'], runs['mapping'], observations=False, identities=identities
            )
            meta = {'ddi': delivery.ddi, 'registry_paths': paths}
            elapsed['authentication'] = monotonic() - start
            tick = monotonic()
            ledger = roster(directory, runs, meta, decisions, work, checks)
            elapsed['selection'] = monotonic() - tick
            source_inputs._unchanged(identities)
            if not checks.failures:
                tick = monotonic()
                check_panels(directory, root, runs, meta, ledger, work, identities, checks)
                elapsed['panels'] = monotonic() - tick
            source_inputs._unchanged(identities)
    except pl.exceptions.PolarsError as exc:
        checks.discrepancy('invalid_table', type(exc).__name__)
    except (
        ValueError,
        KeyError,
        OSError,
        TypeError,
        sqlite3.Error,
    ) as exc:
        checks.discrepancy('invalid_input_or_structure', str(exc)[:300])
    elapsed['total'] = monotonic() - start
    result = dict(
        run_id=run_id,
        outputs_sha256=pin,
        expected=checks.expected,
        matched=checks.matched,
        discrepancies=checks.failures,
        examples=checks.examples,
        elapsed_seconds=elapsed,
    )
    (control / 'result.json').write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n'
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run')
    parser.add_argument('--data-dir', required=True, type=Path)
    parser.add_argument('--outputs-sha256', required=True)
    parser.add_argument('--control-dir', required=True, type=Path)
    args = parser.parse_args()
    result = reconcile(args.data_dir, args.run, args.outputs_sha256, args.control_dir)
    return int(bool(result['discrepancies']))


if __name__ == '__main__':
    raise SystemExit(main())
