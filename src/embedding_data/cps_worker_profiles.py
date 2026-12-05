'''Native monthly earner profiles and staffing on a single pooled CPS household bootstrap.'''

import json
import random
from array import array
from collections import Counter
from contextlib import closing
from decimal import Decimal
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl
import pyarrow.parquet as pq

from embedding_data import worker_profile_estimation as estimation
from embedding_data.acs_worker_profiles import AGE_BINS, _age_bin
from embedding_data.cps_flow_estimation import BOOTSTRAP_B, BOOTSTRAP_SEED, bootstrap_se
from embedding_data.cps_flow_guards import EMPLOYED, MONTHLY_FLAGS, flag_class_expr
from embedding_data.cps_flow_linkage import classify_codes
from embedding_data.cps_flow_units import SPECIALS, UNIT_TYPES, VINTAGES
from embedding_data.worker_profile_inputs import SelectedInputs
from embedding_data.worker_profile_rules import feature_rules, value_status
from embedding_data.worker_profile_sources import aligned_source

PROFILE = 'cps/monthly'
AXES = {'industry': ('IND', 'QIND'), 'occupation': ('OCC', 'QOCC')}
POLICIES = ('sensitivity', 'strict')
QUANTILES = {'HOURWAGE2', 'EARNWEEK2', 'UHRSWORK1'}
PAY = {'HOURWAGE2', 'EARNWEEK2'}
NREP, DIVISOR, SAMPLE_SET, VINTAGE, _ = estimation.DESIGNS['monthly']
PAIR_SCHEMA = {'policy': pl.String, 'unit_a_type': pl.String, 'unit_a': pl.String,
               'unit_b_type': pl.String, 'unit_b': pl.String, 'replicate': pl.UInt16,
               'n_unweighted': pl.UInt64, 'weight_sum_exact': pl.String, 'pool_divisor': pl.UInt8}


def _draw_file(source, work):
    '''Spill each draw before starting the next. Transpose bounded household slices for scans.'''
    households = work / 'households.parquet'
    source.filter(pl.col('CPSID') > 0).select('CPSID').unique().sort('CPSID').sink_parquet(
        households, engine='streaming')
    size = pl.scan_parquet(households).select(pl.len()).collect().item()
    rng = random.Random(BOOTSTRAP_SEED)
    path = work / 'draws.parquet'
    schema = {'CPSID': pl.Int64, **{f'draw_{i}': pl.UInt32 for i in range(1, BOOTSTRAP_B + 1)}}
    # One UInt32 per household in memory, plus a bounded choices chunk. Consecutive choices
    # chunks consume exactly the same Random.random sequence as one call with k=size.
    population = range(size)
    with (work / 'vectors.bin').open('w+b') as spill:
        for _ in range(BOOTSTRAP_B):
            counts = array('I', [0]) * size
            for start in range(0, size, estimation.SOURCE_BATCH):
                batch = min(size - start, estimation.SOURCE_BATCH)
                for index, n in Counter(rng.choices(population, k=batch)).items():
                    counts[index] = n + counts[index]
            counts.tofile(spill)
            del counts
        width = array('I').itemsize
        arrow = pl.DataFrame(schema=schema).to_arrow().schema
        with pq.ParquetWriter(path, arrow, compression='zstd') as writer:
            offset = 0
            for group in pl.scan_parquet(households).collect_batches(
                    chunk_size=estimation.IO_ROWS, engine='streaming'):
                cols = {'CPSID': group['CPSID']}
                for r in range(BOOTSTRAP_B):
                    spill.seek((r * size + offset) * width)
                    values = array('I')
                    values.fromfile(spill, group.height)
                    cols[f'draw_{r + 1}'] = values
                writer.write_table(pl.DataFrame(cols, schema=schema).to_arrow())
                offset += group.height
    return path, size


def _source_file(selected, rules, units, work):
    path = work / 'monthly.parquet'
    with aligned_source(selected, PROFILE, work) as frame:
        schema = frame.collect_schema()
        # Malformed fractional identifiers must not acquire the integer's multiplicities.
        raw = pl.col('CPSID').cast(pl.String) if 'CPSID' in schema else pl.lit(None, pl.String)
        ident = raw.str.replace(r'\.0+$', '').cast(pl.Int64, strict=False)
        flags = []
        for name, rule in rules['flags'].items():
            raw_flag = pl.col(name) if name in schema else pl.lit(None, dtype=pl.Int64)
            if name in MONTHLY_FLAGS:
                status = flag_class_expr('monthly', name, raw_flag.cast(pl.Int64))
            else:
                status = raw_flag.cast(pl.Int64).replace_strict(
                    {int(code): value for code, value in rule['statuses'].items()},
                    default='unavailable', return_dtype=pl.String)
            flags.append(status.alias(name))
        valid_ages = [int(code) for code in rules['fields']['AGE']['categories']
                      if value_status(rules, 'AGE', int(code)) == 'valid']
        frame = frame.with_columns(ident.alias('CPSID'), *flags,
                                   documented_age=pl.col('AGE').is_in(valid_ages))
        columns = ['CPSID', 'period', 'EARNWT', 'WTFINL', 'EMPSTAT', 'ELIGORG', 'MISH', 'PAIDHOUR',
                   'IND', 'OCC', 'documented_age', *rules['flags'],
                   *[f['value_field'] for f in rules['fields'].values()]]
        batches = frame.select(columns).collect_batches(chunk_size=estimation.SOURCE_BATCH,
                                                       engine='streaming', lazy=True)
        writer = None
        try:
            for batch in batches:
                classified = batch.lazy()
                for axis, (field, _) in AXES.items():
                    classified = classify_codes(classified, field, axis, units)
                    lookup = units.filter(unit_type=UNIT_TYPES[axis]).select(
                        pl.col('code').alias(field), pl.col('unit').alias(axis))
                    classified = classified.join(lookup.lazy(), on=field, how='left',
                                                 validate='m:1')
                table = classified.collect().to_arrow()
                if writer is None:
                    writer = pq.ParquetWriter(path, table.schema, compression='zstd')
                writer.write_table(table)
        finally:
            if writer is not None:
                writer.close()
    return pl.scan_parquet(path)


def _caps(source, periods, rules):
    niu = [int(v) for v, reason in rules['fields']['HOURWAGE2']['sentinels'].items()
           if reason == 'not_applicable']
    cents = pl.col('HOURWAGE2_cents')
    caps = dict(source.group_by('period').agg(cents.filter(~cents.is_in(niu)).max()).collect(
        engine='streaming').iter_rows())
    if set(caps) != set(periods) or None in caps.values():
        raise ValueError('missing full-delivery monthly hourly cap')
    return [caps[p] for p in periods]


def _reason(conditions, default):
    expr = pl.lit(default)
    for test, why in reversed(conditions):
        expr = pl.when(test.fill_null(False)).then(why).otherwise(expr)
    return expr


def _population(axis):
    staffing = axis == 'industry_occupation'
    weight = 'WTFINL' if staffing else 'EARNWT'
    civilian = (pl.col('EMPSTAT').is_in(EMPLOYED) & pl.col('documented_age')
                & (pl.col('AGE') >= 16))
    checks = [(~civilian.fill_null(False), pl.lit('outside_civilian_universe'))]
    if not staffing:
        earner = (pl.col('ELIGORG') == 1) & pl.col('MISH').is_in([4, 8])
        checks.append((~earner.fill_null(False), pl.lit('outside_earner_study')))
    checks.append((~(pl.col(weight) > 0).fill_null(False), pl.lit('nonpositive_weight')))
    axes = AXES if staffing else [axis]
    for name in axes:
        klass = pl.col(AXES[name][0] + '_class')
        checks.append((klass == 'not_in_universe', pl.lit('unusable_' + name + '_category')))
    if staffing:
        both_special = (pl.col('IND_class') == 'special') & (pl.col('OCC_class') == 'special')
        checks.append((both_special, pl.lit('two_military_specials')))
    else:
        checks.append((pl.col(AXES[axis][0] + '_class') == 'special', pl.lit('special_military')))
    return _reason(checks, 'eligible_base')


def _check_clusters(source):
    eligible = pl.any_horizontal(_population(axis) == 'eligible_base' for axis in
                                 [*AXES, 'industry_occupation'])
    bad = ~(pl.col('CPSID') > 0).fill_null(False)
    n = source.filter(eligible & bad).select(pl.len()).collect(engine='streaming').item()
    if n:
        raise ValueError(f'invalid household identity: {n}')


def _reference_locators(selected):
    receipt = json.loads(selected.members['earnings_receipt'].read_text())
    return {kind: [item['citation']['path'] + '#' + rule['locator'] for rule in item['rules']]
            for kind, item in receipt['originals'].items()}


def _registry(units, rules, refs, out):
    for unit in units.iter_rows(named=True):
        fields = {k: unit[k] for k in ('unit_type', 'unit', 'label')}
        out.add('units', {**fields, 'kind': 'observed_code',
                          **{'cps_' + k: v for k, v in unit.items() if k not in fields}})
    for field, rule in rules['fields'].items():
        feature = 'cps_' + field.lower()
        quantile = field in QUANTILES
        released = rule['categories']
        categories = ({code: label for code, label in released.items()
                       if value_status(rules, field, int(code)) == 'valid'}
                      if not quantile else {})
        if field == 'AGE':
            categories = {band: band for band in AGE_BINS[1:]}
        evidence = [rule, *[rules['flags'][name] for name in rule['flags']]]
        locators = [e['locator'] for e in evidence] + refs['earner_study'] + refs.get(
            field.lower(), [])
        if field == 'HOURWAGE2':
            locators += [rules['evidence']['PAIDHOUR']['locator'], *refs['hourly_topcodes']]
        out.add('features', dict(source='cps', feature=feature, source_field=field,
                label=rule['label'], value_kind='quantile' if quantile else 'share',
                categories_json=json.dumps(categories),
                released_categories_json=json.dumps(released),
                probabilities=[0.25, 0.5, 0.75] if quantile else [],
                pay_units=rule['units'].replace('cents', 'dollars'),
                reference_period=rule['period'],
                topcode=rule['topcode'], availability='documented', applicable_flags=rule['flags'],
                rule_version=rules['version'], reference_locators=locators,
                instructions=[s for e in evidence for s in e.get('instructions', [])]))
        for code, label in {'distribution': rule['label'], **categories}.items():
            out.add('units', dict(unit_type=feature, unit=f'feature:{feature}:{code}',
                                  kind='profile_feature', label=label))
    for field in rules['unavailable_features']:
        out.add('features', dict(source='cps', feature='cps_' + field.lower(), source_field=field,
                availability='unavailable', value_kind='unavailable', applicable_flags=[],
                probabilities=[], rule_version=rules['version'], categories_json='{}',
                released_categories_json='{}',
                reference_locators=[f'dataDscr/var[@name="{field}"] (absent)'],
                instructions=[]))


def _feature_value(rules, field, ceiling):
    rule = rules['fields'][field]
    raw = pl.col(rule['value_field'])
    domain = rule['categories']
    codes = [*domain, *rule['sentinels']]
    if 'valid_range' in rule:
        lower, upper = rule['valid_range']
        codes.extend(range(lower, upper + 1))
    statuses = {int(code): value_status(rules, field, int(code)) for code in codes}
    status = raw.replace_strict(statuses, default='unavailable' if domain else 'valid',
                                return_dtype=pl.String)
    status = pl.when(raw.is_null()).then(pl.lit('unavailable')).otherwise(status)
    if field == 'HOURWAGE2':
        status = pl.when(~(pl.col('PAIDHOUR') == 2).fill_null(False)).then(
            pl.lit('not_paid_hourly')).otherwise(status)
    value = raw
    if field in PAY:
        if field == 'HOURWAGE2':
            value = raw.clip(upper_bound=ceiling)
        # Integer arithmetic defines all order/tie operations. Decimal dollars preserve the
        # exact cent grid until the common emitter serializes the chosen quantile as Float64.
        value = value.cast(pl.Decimal(24, 0)) * pl.lit(Decimal('0.01'))
    elif field not in QUANTILES:
        codes = {int(c): _age_bin(int(c)) if field == 'AGE' else c for c in domain}
        value = raw.replace_strict(codes, default=None, return_dtype=pl.String)
    return status, value


def _flag_reason(name):
    return pl.concat_str(pl.lit(name + ':'), pl.col(name))


def _members(source, rules, meta, field, ceiling):
    axis, policy = meta['axis'], meta['policy']
    staffing = axis == 'industry_occupation'
    axes = AXES if staffing else [axis]
    base_flags = ['QEMPSTAT', *[AXES[a][1] for a in axes]]
    feature_flags = [] if staffing else rules['fields'][field]['flags']
    special = (pl.col('IND_class') == 'special') | (pl.col('OCC_class') == 'special')
    population = _population(axis)
    checks = [(pl.col('population') != 'eligible_base', pl.col('population'))]
    if policy == 'strict':
        if staffing:
            checks.append((special, pl.lit('special_military')))
        checks.extend((pl.col(f) != 'nonallocation', _flag_reason(f)) for f in base_flags)
    weight = 'WTFINL' if staffing else 'EARNWT'
    status, value = (pl.lit('valid'), pl.col('occupation')) if staffing else _feature_value(
        rules, field, ceiling)
    rows = source.with_columns(population=population, value_status=status, released_value=value,
        component=pl.col('period'), point=pl.col(weight),
        unit_a=pl.col('industry' if staffing else axis)).with_columns(
        base_reason=_reason(checks, 'eligible_base'))
    checks = [(pl.col('base_reason') != 'eligible_base', pl.col('base_reason')),
              (pl.col('value_status') != 'valid', pl.col('value_status'))]
    if policy == 'strict':
        checks.extend((pl.col(f) != 'nonallocation', _flag_reason(f)) for f in feature_flags)
    return rows.with_columns(reason=_reason(checks, 'selected')), [*base_flags, *feature_flags]


def _decision_locators(meta, field, flags, rules, refs, units):
    staff = field is None
    axes = AXES if staff else [meta['axis']]
    ddi = {name: item['locator'] for name, item in (rules['evidence'] | rules['flags']).items()}
    weight = 'dataDscr/var[@name="' + ('WTFINL' if staff else 'EARNWT') + '"]'
    locators = {'nonpositive_weight': {weight},
                'outside_civilian_universe': {ddi['EMPSTAT'], ddi['AGE']},
                'outside_earner_study': {ddi['ELIGORG'], ddi['MISH'], *refs['earner_study']}}
    base = {weight, *locators['outside_civilian_universe']}
    if not staff:
        base.update(locators['outside_earner_study'])
    special = set()
    for axis in axes:
        code = AXES[axis][0]
        axis_refs = {'dataDscr/var[@name="' + code + '"]',
                     'cps_category_units.parquet#' + UNIT_TYPES[axis]}
        locators['unusable_' + axis + '_category'] = axis_refs
        base.update(axis_refs)
        special.update(axis_refs)
        special.update(units.filter(unit_type=UNIT_TYPES[axis],
                                    status='special_military')['list_locator'])
    locators['special_military'] = locators['two_military_specials'] = special
    feature_flags = [] if staff else rules['fields'][field]['flags']
    if meta['policy'] == 'strict':
        base.update(ddi[f] for f in flags if f not in feature_flags)
    locators['eligible_base'] = base
    value = set() if staff else {ddi[field], *refs.get(field.lower(), [])}
    if field == 'HOURWAGE2':
        value.update([ddi['PAIDHOUR'], *refs['hourly_topcodes']])
    locators.update({k: value for k in ('valid', 'unavailable', 'not_paid_hourly',
                                        'common_ceiling_applied')})
    if not staff:
        locators.update({reason: value for reason in rules['fields'][field]['sentinels'].values()})
    locators.update({f: {ddi[f]} for f in flags})
    locators['selected'] = base | value
    if meta['policy'] == 'strict':
        locators['selected'].update(ddi[f] for f in feature_flags)
    return locators


def _diagnose(rows, meta, field, flags, rules, refs, ceiling, units, out):
    selected = pl.col('reason') == 'selected'
    tags = [pl.concat_str(pl.lit('base/'), pl.col('base_reason')),
            pl.concat_str(pl.lit('first_exclusion/'), pl.col('reason'))]
    tags.extend(pl.when(selected & (pl.col(f) != 'nonallocation')).then(
        pl.concat_str(pl.lit('retained_evidence/'), _flag_reason(f))) for f in flags)
    if field == 'HOURWAGE2':
        tags.append(pl.when(selected & (pl.col('HOURWAGE2_cents') > ceiling)).then(
            pl.lit('retained_value/common_ceiling_applied')))
    staff = field is None
    if staff:
        tags.append(pl.when(selected & ((pl.col('IND_class') == 'special') |
                                        (pl.col('OCC_class') == 'special'))).then(
            pl.lit('retained_evidence/special_military')))
    summary = rows.select('component', 'point', pl.concat_list(tags).list.drop_nulls().alias(
        'tag')).explode('tag').group_by('component', 'tag').agg(pl.len(), pl.col('point').sum())
    locators = _decision_locators(meta, field, flags, rules, refs, units)
    summary = summary.collect(engine='streaming')
    family = 'staffing_pattern' if staff else 'worker_profile'
    for period, tag, n, weight in summary.iter_rows():
        kind, reason = tag.split('/', 1)
        evidence = locators[reason.split(':', 1)[0]]
        out.add('diagnostics', {**meta, 'family': family, 'source': 'cps',
                'component': period, 'unit_a': 'all', 'partition_kind': kind,
                'reason': reason, 'n_unweighted': n, 'weight_sum_exact': str(weight),
                'weighted_mass': estimation.scaled_mass(weight, DIVISOR),
                'reference_locators': sorted(evidence)})
    # The earner base precedes feature validity and allocation. Compute the three documented
    # absences once on that base, including a component with no eligible strict respondents.
    if field == 'EDUC':
        base = {p: (n, w) for p, _, n, w in summary.filter(tag='base/eligible_base').iter_rows()}
        periods = summary['component'].unique()
        for absent, period in product(rules['unavailable_features'], periods):
            n, weight = base.get(period, (0, 0))
            evidence = locators['eligible_base'] | {f'dataDscr/var[@name="{absent}"] (absent)'}
            out.add('diagnostics', {**meta, 'feature': 'cps_' + absent.lower(), 'family': family,
                    'source': 'cps', 'component': period, 'unit_a': 'all',
                    'partition_kind': 'coverage', 'reason': 'source_feature_unavailable',
                    'n_unweighted': n, 'weight_sum_exact': str(weight),
                    'weighted_mass': estimation.scaled_mass(weight, DIVISOR),
                    'reference_locators': sorted(evidence)})


def _weighted(rows, draws, work, staffing):
    keep = pl.col('reason') == 'selected' if staffing else pl.col('population') == 'eligible_base'
    value = pl.when(pl.col('reason') == 'selected').then('released_value').alias('value')
    members = rows.filter(keep).select('CPSID', 'unit_a', 'component', 'point', value)
    members = members.sort('CPSID')
    path = work / 'members.parquet'
    members.sink_parquet(path, engine='streaming', row_group_size=estimation.SOURCE_BATCH)
    # The common estimator projects at most eight columns per pass. Both inputs are sorted
    # by household for the streaming merge. No person-by-feature-by-replicate join is stored.
    joined = pl.scan_parquet(path).set_sorted('CPSID').join(
        pl.scan_parquet(draws).set_sorted('CPSID'), on='CPSID', how='inner')
    return joined.with_columns([(pl.col('point') * pl.col(f'draw_{r}')).alias(f'rep_{r}')
                                for r in range(1, NREP + 1)])


def _staff_stat(out, key, meta, design, parts, series):
    unit, endpoint, _ = key
    if len(series) != NREP + 1:
        raise ValueError('incomplete monthly staffing replicate series')
    count = sum(p[0] for p in parts.values())
    denom_count = sum(p[2] for p in parts.values())
    n0, d0, _, _ = series[0]
    pair = {'policy': meta['policy'], 'unit_a_type': UNIT_TYPES['industry'], 'unit_a': unit,
            'unit_b_type': UNIT_TYPES['occupation'], 'unit_b': endpoint, 'n_unweighted': count,
            'pool_divisor': DIVISOR}
    for r, (n, _, _, _) in enumerate(series):
        meta['pairs'].append({**pair, 'replicate': r, 'weight_sum_exact': n})
    special = unit in meta['specials'] or endpoint in meta['specials']
    for measure in ('monthly_average_total', 'forward_share'):
        total = measure == 'monthly_average_total'
        estimates = [float(Decimal(row[0]) / DIVISOR) if total else row[2] for row in series]
        point, reps = estimates[0], estimates[1:]
        undefined = [i for i, v in enumerate(reps, 1) if v is None]
        se = bootstrap_se(reps)
        stat = {k: pair[k] for k in ('unit_a_type', 'unit_a', 'unit_b_type', 'unit_b')}
        stat.update(source='cps', family='staffing_pattern', sample_set=SAMPLE_SET,
                    vintage=VINTAGE, measure=measure,
                    universe=meta['base_universe'] + ':' + meta['policy'])
        flags = ['bootstrap_approximate', 'size_gate_pending']
        if special:
            flags.append('special_military')
        out.add('targets', {**stat, 'value': point, 'se': se, 'se_method': 'bootstrap' if
                            se is not None else 'none', 'n_unweighted': count,
                            'n_weighted': float(Decimal(n0) / DIVISOR), 'flags': flags})
        stat['frame'] = 'native'
        out.add_replicates(stat, ({'replicate': r, 'pool_divisor': DIVISOR,
            'numerator_sum_exact': row[0], 'denominator_sum_exact': row[1], 'estimate': value,
            'status': 'defined' if value is not None else 'undefined',
            'reason': None if value is not None else 'zero_denominator'}
            for r, (row, value) in enumerate(zip(series[1:], reps, strict=True), 1)))
        for period in [*meta['periods'], 'pool']:
            n, mass, dn, denominator = ([count, n0, denom_count, d0] if period == 'pool' else
                                        parts.get(period, [0] * 4))
            out.add('support', {**stat, 'record_kind': 'pool' if period == 'pool' else 'component',
                    'component': period, 'pool_divisor': DIVISOR, 'n_unweighted': n,
                    'denominator_n_unweighted': dn, 'cell_weight_sum_exact': str(mass),
                    'denominator_weight_sum_exact': str(denominator),
                    'cell_mass': estimation.scaled_mass(mass, DIVISOR),
                    'denominator_mass': estimation.scaled_mass(denominator, DIVISOR),
                    'point_status': 'defined',
                    'se_status': 'defined' if se is not None else 'undefined',
                    'se_reason': ','.join(f'{i}:zero_denominator' for i in undefined) or None,
                    'undefined_replicates': undefined})


class _PairWriter:
    def __init__(self, writer):
        self.writer = writer
        self.rows = []

    def append(self, row):
        self.rows.append(row)
        if len(self.rows) >= estimation.IO_ROWS:
            self.flush()

    def flush(self):
        if self.rows:
            self.writer.write_table(pl.DataFrame(self.rows, schema=PAIR_SCHEMA).to_arrow())
            self.rows.clear()


def _validate_registry(units):
    # The Stage 11 classifier recognizes special literals independently of the native registry.
    # Require the corresponding settled monthly evidence before assigning a typed endpoint.
    if units.select('unit_type', 'code').n_unique() != units.height:
        raise ValueError('duplicate selected CPS native unit evidence')
    for row in units.iter_rows(named=True):
        axis = next((a for a, kind in UNIT_TYPES.items() if kind == row['unit_type']), None)
        if (not axis or row['vintage'] != VINTAGES[axis]
                or row['unit'] != f'feature:{row["unit_type"]}:{row["code"]}'):
            raise ValueError('inconsistent selected CPS native unit evidence')
    for axis, code in SPECIALS.items():
        special = units.filter(unit_type=UNIT_TYPES[axis], code=code, status='special_military',
                               evidence_monthly='settled')
        if special.height != 1 or not special['list_locator'][0]:
            raise ValueError('incomplete selected CPS native unit evidence')


def write_monthly(selected: SelectedInputs, scratch: Path) -> dict[str, Path]:
    '''Build native fragments, aggregate design metadata and an exact local pair-mass stream.'''
    scratch.mkdir(parents=True, exist_ok=True)
    rules = feature_rules(PROFILE, selected.deliveries[PROFILE].ddi)
    units = pl.read_parquet(selected.members['cps_category_units'])
    _validate_registry(units)
    refs = _reference_locators(selected)
    periods = sorted(s[3:7] + '-' + s[8:10] for s in selected.samples[PROFILE])
    with TemporaryDirectory(dir=scratch) as tmp, closing(estimation.disk_store(
            Path(tmp) / 'fragments.sqlite')) as db:
        work = Path(tmp)
        out = estimation.Fragments(db, estimation.SCHEMAS)
        _registry(units, rules, refs, out)
        source = _source_file(selected, rules, units, work)
        caps = _caps(source, periods, rules)
        ceiling = min(caps)
        _check_clusters(source)
        draws, households = _draw_file(source, work)
        meta_file = scratch / 'monthly_design.json'
        pair_file = scratch / 'native_pair_masses.parquet'
        schema = pl.DataFrame(schema=PAIR_SCHEMA).to_arrow().schema
        with pq.ParquetWriter(pair_file, schema, compression='zstd') as writer:
            pairs = _PairWriter(writer)
            configs = [*product(AXES, POLICIES, rules['fields']),
                       *(('industry_occupation', policy, None) for policy in POLICIES)]
            for axis, policy, field in configs:
                staff = field is None
                meta = dict(unit_a_type=UNIT_TYPES['industry' if staff else axis], axis=axis,
                            base_universe='civilian_employed' if staff else 'earner_study',
                            policy=policy, feature='staffing' if staff else 'cps_' + field.lower(),
                            kind='quantile' if field in QUANTILES else 'share')
                rows, flags = _members(source, rules, meta, field, ceiling)
                _diagnose(rows, meta, field, flags, rules, refs, ceiling, units, out)
                weighted = _weighted(rows, draws, work, staff)
                extra = {}
                if staff:
                    meta.update(pairs=pairs, periods=periods,
                                specials=set(units.filter(status='special_military')['unit']))
                    extra['emit_stat'] = _staff_stat
                estimation.estimate_into(weighted, design='monthly', scratch=work, out=out,
                                         meta=meta, **extra)
            pairs.flush()
        result = out.finish(scratch)
        meta_file.write_text(json.dumps(dict(
            periods=periods, caps_cents=caps, ceiling_cents=ceiling,
            households=households, seed=BOOTSTRAP_SEED, replicates=NREP, pool_divisor=DIVISOR,
            frame='sorted distinct positive CPSID in full monthly labor-force delivery',
            algorithm='one random.Random stream, choices(range(H), k=H) with replacement',
            se_label='bootstrap_approximate', reference_locators=refs['hourly_topcodes']),
            indent=2) + '\n')
        selected.verify()
        return {**result, 'native_pair_masses': pair_file, 'monthly_design': meta_file}
