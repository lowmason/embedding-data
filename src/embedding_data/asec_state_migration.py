'''Annual March ASEC interstate mover totals and origin-conditional forward shares.'''

import json
from collections import defaultdict
from contextlib import closing
from decimal import Decimal, localcontext
from itertools import batched, groupby, product
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
import pyarrow.parquet as pq

from embedding_data import worker_profile_estimation as estimation
from embedding_data.cps_flow_estimation import ASEC_R, replicate_se
from embedding_data.geography_parsers import SCOPE
from embedding_data.geography_tables import identifier
from embedding_data.worker_profile_inputs import SelectedInputs
from embedding_data.worker_profile_rules import feature_rules, flag_status
from embedding_data.worker_profile_sources import aligned_source

PROFILE = 'cps/asec'
ALL, JOB = 'interstate_movers', 'job_related_interstate_movers'
CONFIGS = tuple(product((ALL, JOB), ('strict', 'sensitivity')))
FRAGMENTS = ('targets', 'units', 'support', 'replicates', 'diagnostics')
FLAGS = ('QMIGRAT1', 'QMIGST1B', 'QMIGRAT1G', 'QWHYMOVE')
MINOR_REFERENCE = 'specs/worker-profiles-cps-cross-sections.md#asec-interstate-migration'
MEMBER_SCHEMA = {'source_row': pl.UInt64, 'year': pl.Int64, 'origin': pl.Int64,
                 'dest': pl.Int64, 'mask': pl.UInt8}


def state_registry(selected, rules):
    '''Check each released state meaning against its selected, fully typed 2025 node.'''
    nodes = (pl.scan_parquet(selected.members['geography_nodes']).filter(level='state')
             .head(len(SCOPE) + 1).collect())
    if nodes.height != len(SCOPE) or set(nodes['code']) != SCOPE:
        raise ValueError('invalid declared state frame')
    states = {}
    for row in nodes.iter_rows(named=True):
        code = row['code']
        if (row['system'] != 'geography' or row['vintage'] != 2025
                or row['node_id'] != identifier('state', code)):
            raise ValueError('invalid typed state node')
        for field in ('MIGSTA1', 'STATEFIP'):
            if row['title'] != rules['fields'][field]['categories'][code]:
                raise ValueError('state title disagrees with ' + field)
        states[int(code)] = row
    return states


def validate_migration_endpoints(targets, states):
    '''Check both ordered endpoints of every migration target against the verified frame.'''
    ids = [row['node_id'] for row in states.values()]
    invalid = ((pl.col('unit_a_type') != 'state') | (pl.col('unit_b_type') != 'state')
               | ~pl.col('unit_a').is_in(ids) | ~pl.col('unit_b').is_in(ids)
               | (pl.col('unit_a') == pl.col('unit_b')))
    if targets.select(invalid.fill_null(True).any()).collect(engine='streaming').item():
        raise ValueError('invalid migration endpoint')


def _base_reason(row, states, rules, ages):
    age, movement = row['AGE'], row['MIGRATE1']
    if age not in ages or age < rules['migration']['minimum_age']:
        return 'age_ineligible'
    if movement != rules['migration']['interstate']:
        code = 'unavailable' if movement is None else str(movement)
        if movement is not None and code not in rules['fields']['MIGRATE1']['categories']:
            code = 'undocumented'
        return 'movement:' + code
    for field, side in [('MIGSTA1', 'origin'), ('STATEFIP', 'destination')]:
        code = row[field]
        if code not in states:
            reason = rules['fields'][field]['sentinels'].get(str(code), 'out_of_frame')
            return side + ':' + ('unavailable' if code is None else reason)
    if row['MIGSTA1'] == row['STATEFIP']:
        return 'same_state'
    if row['ASECWT'] <= 0:
        return 'nonpositive_weight'
    return 'eligible'


def _flag_reason(rules, field, value):
    status = flag_status(rules, field, value)
    return field + ':' + (f'{int(value)}:{status}' if value is not None else status)


def _membership(row, rules, base_reason, reasons, record):
    '''Report the exhaustive first decision and overlapping evidence; return membership bits.'''
    reason_code = row['WHYMOVE']
    known_reason = reason_code in reasons
    job = reason_code in rules['migration']['job_reasons']
    status = {}
    if base_reason == 'eligible':
        applicable = FLAGS if known_reason else FLAGS[:-1]
        status = {f: _flag_reason(rules, f, row[f]) for f in applicable}
        status['QSTATEFIP'] = 'QSTATEFIP:unavailable'
    mask = 0
    for i, (population, policy) in enumerate(CONFIGS):
        def add(kind, why):
            record(population, policy, kind, why)

        decision = base_reason
        if decision == 'eligible' and population == JOB and not job:
            decision = 'non_job_reason' if known_reason else 'missing_reason'
        if decision == 'eligible':
            for evidence in status.values():
                add('applicable_evidence', evidence)
            if policy == 'strict':
                checks = [*rules['migration']['strict_flags']]
                if population == JOB:
                    checks.append(rules['migration']['strict_job_flag'])
                for flag in checks:
                    allowed = (rules['migration']['strict_geo_statuses'] if flag == 'QMIGRAT1G'
                               else ['nonallocation'])
                    if status[flag].rsplit(':', 1)[-1] not in allowed:
                        decision = status[flag]
                        break
        if decision == 'eligible':
            decision = 'selected'
            mask |= 1 << i
            for evidence in status.values():
                add('retained_evidence', evidence)
            add('primary_reason', f'{reason_code:02}' if known_reason else 'missing_reason')
            if row['AGE'] < 18:
                add('age_interpretation', 'minor_household_reason')
        add('first_exclusion', decision)
    return mask


def _evidence(rules, geography):
    field = {name: item['locator'] for name, item in (rules['fields'] | rules['flags']).items()}
    point = 'dataDscr/var[@name="ASECWT"]'
    base = [field[f] for f in ('AGE', 'MIGRATE1', 'MIGSTA1', 'STATEFIP')] + [point, geography]
    return field | {'age_ineligible': [field['AGE']], 'movement': [field['MIGRATE1']],
                    'origin': [field['MIGSTA1'], geography],
                    'destination': [field['STATEFIP'], geography],
                    'same_state': [field['MIGSTA1'], field['STATEFIP'], geography],
                    'nonpositive_weight': [point], 'selected': base,
                    'missing_reason': [field['WHYMOVE']], 'non_job_reason': [field['WHYMOVE']],
                    'minor_household_reason': [field['AGE'], field['WHYMOVE'], MINOR_REFERENCE]}


def _point_members(source, path, rules, states, geography, out):
    # The disk file contains only eligible positions and their four fixed memberships.
    schema = source.collect_schema()
    fields = ('source_row', 'YEAR', 'AGE', 'MIGRATE1', 'MIGSTA1', 'STATEFIP', 'WHYMOVE', 'ASECWT')
    rows = source.select(*fields, *[pl.col(f) if f in schema else pl.lit(None).alias(f)
                                    for f in FLAGS])
    ages = {int(c) for c in rules['fields']['AGE']['categories']}
    reasons = {int(c) for c in rules['fields']['WHYMOVE']['categories']
               if str(int(c)) not in rules['fields']['WHYMOVE']['sentinels']}
    diagnostics = defaultdict(lambda: [0, 0])
    members = pl.DataFrame(schema=MEMBER_SCHEMA).to_arrow().schema
    with pq.ParquetWriter(path, members, compression='zstd') as writer:
        batches = rows.collect_batches(chunk_size=estimation.SOURCE_BATCH, engine='streaming',
                                       lazy=True)
        for batch in batches:
            included = []
            for row in batch.iter_rows(named=True):
                def record(population, policy, kind, reason):
                    key = (row['YEAR'], population, policy, kind, reason)
                    entry = diagnostics[key]
                    entry[0] += 1
                    entry[1] += row['ASECWT']

                base = _base_reason(row, states, rules, ages)
                mask = _membership(row, rules, base, reasons, record)
                if mask:
                    included.append((row['source_row'], row['YEAR'], row['MIGSTA1'],
                                     row['STATEFIP'], mask))
            if included:
                frame = pl.DataFrame(included, schema=MEMBER_SCHEMA, orient='row')
                writer.write_table(frame.to_arrow())
    # Distinguish an empty accepted population or listed reason from unreported evidence.
    for year, config in product((2025, 2026), CONFIGS):
        selected = diagnostics[year, *config, 'first_exclusion', 'selected']
        period = f'march_1_{year-1}_to_{year}_interview'
        diagnostics[year, *config, 'reference_period', period] = selected
        for reason in rules['migration']['job_reasons']:
            diagnostics.setdefault((year, *config, 'primary_reason', f'{reason:02}'), [0, 0])
    evidence = _evidence(rules, geography)
    for (year, population, policy, kind, reason), (n, mass) in diagnostics.items():
        ref = evidence['WHYMOVE'] if kind == 'primary_reason' else (
            evidence['selected'] if kind == 'reference_period' else
            evidence[reason.split(':', 1)[0]]
        )
        refs = {ref} if isinstance(ref, str) else set(ref)
        refs.add('dataDscr/var[@name="ASECWT"]')
        if kind != 'first_exclusion' or reason == 'selected':
            refs.update(evidence['selected'])
            if population == JOB or kind == 'primary_reason':
                refs.add(evidence['WHYMOVE'])
            if policy == 'strict' and kind != 'applicable_evidence':
                refs.update(evidence[f] for f in rules['migration']['strict_flags'])
                if population == JOB:
                    refs.add(evidence['QWHYMOVE'])
        out.add('diagnostics', dict(source='cps', family='migration_flow', component=str(year),
                axis='origin_destination', base_universe=population, policy=policy,
                feature='migration', unit_a='all', partition_kind=kind, reason=reason,
                n_unweighted=n, weight_sum_exact=str(mass), weighted_mass=float(mass),
                reference_locators=sorted(refs)))


def _mass_block(source, members, ids, db):
    weights = ['ASECWT' if i == 0 else f'REPWTP{i}' for i in ids]
    joined = members.join(source.select('source_row', *weights).set_sorted('source_row'),
                          on='source_row', how='inner')
    rows = joined.select('year', 'origin', 'dest', 'mask', *weights)
    # Cardinality is bounded by two years, four memberships and the 51 x 50 directed pairs.
    cells = defaultdict(lambda: [0] * (1 + len(weights)))
    for frame in rows.collect_batches(chunk_size=estimation.SOURCE_BATCH, engine='streaming',
                                      lazy=True):
        for year, origin, dest, mask, *mass in frame.iter_rows():
            for config in range(len(CONFIGS)):
                if mask & (1 << config):
                    cell = cells[year, config, origin, dest]
                    cell[0] += 1
                    for i, value in enumerate(mass, 1):
                        cell[i] += value
    origins = defaultdict(lambda: [0] * (1 + len(weights)))
    for key, cell in cells.items():
        denom = origins[key[:3]]
        for i, value in enumerate(cell):
            denom[i] += value
    for key, cell in cells.items():
        denom = origins[key[:3]]
        db.execute('INSERT INTO mass VALUES (?,?,?,?,?,?,?,?,?)', (
            *key, ids[0], cell[0], denom[0], json.dumps([str(v) for v in cell[1:]]),
            json.dumps([str(v) for v in denom[1:]])))


def _emit(out, states, key, n, origin_n, series):
    year, config, origin, dest = key
    population, policy = CONFIGS[config]
    (cell, denom), *replicates = series
    stat = dict(source='cps', family='migration_flow', unit_a_type='state', unit_b_type='state',
                unit_a=states[origin]['node_id'], unit_b=states[dest]['node_id'],
                sample_set=f'asec-{year}', vintage='geography-2025',
                universe=f'{population}:{policy}')
    for measure in ('annual_total', 'forward_share'):
        total = measure == 'annual_total'
        point = float(cell if total else cell / denom)
        estimates = [(float(a) if total else (float(a / b) if b else None)) for a, b in replicates]
        se = replicate_se(point, estimates)
        stat['measure'] = measure
        out.add('targets', {**stat, 'value': point, 'n_unweighted': n, 'n_weighted': float(cell),
                            'se_method': 'replicate' if se is not None else 'none', 'se': se,
                            'flags': ['size_gate_pending']})
        undefined = [i for i, v in enumerate(estimates, 1) if v is None]
        support = {**stat, 'frame': 'native', 'pool_divisor': 1, 'n_unweighted': n,
                   'denominator_n_unweighted': origin_n, 'cell_weight_sum_exact': str(cell),
                   'denominator_weight_sum_exact': str(denom), 'cell_mass': float(cell),
                   'denominator_mass': float(denom), 'point_status': 'defined',
                   'se_status': 'defined' if se is not None else 'undefined',
                   'se_reason': ','.join(f'{i}:zero_denominator' for i in undefined) or None,
                   'undefined_replicates': undefined}
        for kind, component in [('pool', 'pool'), ('component', str(year))]:
            out.add('support', {**support, 'component': component, 'record_kind': kind})
        out.add_replicates({**stat, 'frame': 'native'}, (
            dict(replicate=i, pool_divisor=1, numerator_sum_exact=str(a),
                 denominator_sum_exact=str(b), estimate=e, status='defined' if e is not None else
                 'undefined', reason=None if e is not None else 'zero_denominator')
            for i, ((a, b), e) in enumerate(zip(replicates, estimates, strict=True), 1)))


def write_migration(selected: SelectedInputs, scratch: Path) -> dict[str, Path]:
    '''Emit 2025 and 2026 flows from prior March 1 residence to interview state separately.'''
    scratch.mkdir(parents=True, exist_ok=True)
    rules = feature_rules(PROFILE, selected.deliveries[PROFILE].ddi)
    states = state_registry(selected, rules)
    geography = selected.members['geography_nodes'].relative_to(selected.data_dir).as_posix()
    if not 1 <= estimation.SOURCE_BATCH <= 16_384 or not 1 <= estimation.REPLICATE_BLOCK <= 8:
        raise ValueError('invalid migration resource bounds')
    with TemporaryDirectory(dir=scratch) as temporary, localcontext() as context:
        # Decimal128 source precision plus a UInt64 row count fits 58 significant digits.
        context.prec = 64
        work = Path(temporary)
        with closing(estimation.disk_store(work / 'mass.sqlite')) as db:
            out = estimation.Fragments(db, FRAGMENTS)
            for row in states.values():
                out.add('units', dict(unit_type='state', unit=row['node_id'], kind='state',
                        label=row['title'], code_source_token=row['code'],
                        code_native_vintage=row['vintage'],
                        code_system='geography', code_native_node_id=row['node_id'],
                        code_reference_locators=[geography, rules['fields']['MIGSTA1']['locator'],
                                                 rules['fields']['STATEFIP']['locator']]))
            db.execute('CREATE TABLE mass (year, config, origin, dest, first_id, n, origin_n, '
                       'cell, denom, PRIMARY KEY(year,config,origin,dest,first_id)) WITHOUT ROWID')
            members = work / 'members.parquet'
            with aligned_source(selected, PROFILE, work) as source:
                _point_members(source, members, rules, states, geography, out)
                scan = pl.scan_parquet(members).set_sorted('source_row')
                for ids in batched(range(ASEC_R + 1), estimation.REPLICATE_BLOCK):
                    _mass_block(source, scan, ids, db)
            cursor = db.execute('SELECT * FROM mass ORDER BY year,config,origin,dest,first_id')
            for key, blocks in groupby(cursor, itemgetter(0, 1, 2, 3)):
                series = []
                for *_, first_id, n, origin_n, cell, denom in blocks:
                    if first_id != len(series):
                        raise ValueError('incomplete ASEC replicate series')
                    numerators = map(Decimal, json.loads(cell))
                    denominators = map(Decimal, json.loads(denom))
                    series.extend(zip(numerators, denominators, strict=True))
                _emit(out, states, key, n, origin_n, series)
            paths = out.finish(scratch)
        validate_migration_endpoints(pl.scan_parquet(paths['targets']), states)
        return paths
