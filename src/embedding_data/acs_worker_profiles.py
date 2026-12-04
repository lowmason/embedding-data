'''Native national ACS worker profiles on the two selected annual samples.'''

import json
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import worker_profile_estimation as estimation
from embedding_data.acs_mapping_contract import validate_table
from embedding_data.acs_target_units import observed_unit
from embedding_data.worker_profile_inputs import SelectedInputs
from embedding_data.worker_profile_rules import feature_rules, flag_status, value_status
from embedding_data.worker_profile_sources import aligned_source

QUANTILES = {'INCWAGE_CPIU_2010', 'UHRSWORK', 'WKSWORK2'}
WEEK_BANDS = dict(enumerate(('1-13', '14-26', '27-39', '40-47', '48-49', '50-52'), start=1))
AGE_BINS = ('under_16', '16-24', '25-34', '35-44', '45-54', '55-64', '65+')
AXES = {'industry': ('naics', 'INDNAICS', 'QIND'), 'occupation': ('soc', 'OCCSOC', 'QOCC')}
BASES = ('civilian_employed', 'private_wage_salary')
POLICIES = ('strict', 'sensitivity')
PROFILE = 'acs/core'


def _unit_table(selected, out):
    table = pl.read_parquet(selected.members['acs_code_lookup'])
    validate_table('code', table)
    registry = {axis: [] for axis in AXES}
    special_refs = {axis: set() for axis in AXES}
    for row in table.iter_rows(named=True):
        kind, unit = observed_unit(row['system'], row['code_lookup_id'])
        out.add('units', {'unit_type': kind, 'unit': unit, 'kind': 'observed_code',
                          'label': row['source_token'],
                          **{'code_' + k: v for k, v in row.items()}})
        axis = 'industry' if row['system'] == 'naics' else 'occupation'
        registry[axis].append((row['code_lookup_id'], unit, row['mapping_status']))
        if row['mapping_status'] == 'documented_special':
            record = 'acs_code_lookup.parquet#code_lookup_id=' + row['code_lookup_id']
            special_refs[axis].add(record)
            special_refs[axis].update(row['reference_locators'])
    return registry, special_refs


def _age_bin(age):
    for i, stop in enumerate((16, 25, 35, 45, 55, 65)):
        if age < stop:
            return AGE_BINS[i]
    return AGE_BINS[-1]


def _feature_registry(rules, out):
    for field, item in rules['fields'].items():
        feature = 'acs_' + field.lower()
        kind = 'quantile' if field in QUANTILES else 'share'
        released = item['categories']
        categories = {code: label for code, label in released.items()
                      if value_status(rules, field, int(code)) == 'valid'}
        if field == 'AGE':
            categories = dict(zip(AGE_BINS, ('Under 16', *AGE_BINS[1:]), strict=True))
        if field == 'WKSWORK2':
            categories = WEEK_BANDS
        evidence = [rules['evidence'][field], *[rules['flags'][flag] for flag in item['flags']]]
        if field == 'INCWAGE_CPIU_2010':
            evidence.append(rules['evidence']['INCWAGE'])
        out.add('features', dict(source='acs', feature=feature, source_field=field,
                label=item['label'], value_kind=kind, categories_json=json.dumps(categories),
                released_categories_json=json.dumps(released), probabilities=(
                    [0.25, 0.5, 0.75] if kind == 'quantile' else []),
                pay_units=item['units'], reference_period=item['period'], topcode=item['topcode'],
                availability='documented', applicable_flags=item['flags'],
                rule_version=rules['version'], reference_locators=[e['locator'] for e in evidence],
                instructions=[s for e in evidence for s in e.get('instructions', [])]))
        endpoints = {'distribution': item['label']}
        if kind == 'share':
            endpoints.update(categories)
        for code, label in endpoints.items():
            out.add('units', dict(unit_type=feature, unit=f'feature:{feature}:{code}',
                                  kind='profile_feature', label=label))


def _feature_expressions(rules, field):
    spec = rules['fields'][field]
    raw = pl.col(spec['applicability_field']).cast(pl.Int64)
    source_value = pl.col(field)
    statuses = {int(code): value_status(rules, field, int(code))
                for code in [*spec['categories'], *spec['sentinels']]}
    default = 'unavailable' if spec['categories'] else 'valid'
    status = pl.when(raw.is_null()).then(pl.lit('unavailable')).otherwise(
        raw.replace_strict(statuses, default=default, return_dtype=pl.String))
    if spec['applicability_field'] != field:
        status = pl.when((status == 'valid') & source_value.is_null()).then(
            pl.lit('adjusted_value_unavailable')).otherwise(status)
    if field in QUANTILES:
        value = source_value
    else:
        codes = {int(code): (_age_bin(int(code)) if field == 'AGE' else code)
                 for code in spec['categories']}
        value = raw.replace_strict(codes, default=None, return_dtype=pl.String)
    return status.alias('value_status'), value.alias('released_value')


def _source_file(selected, rules, registry, directory):
    dest = directory / 'aligned.parquet'
    with aligned_source(selected, PROFILE, directory) as frame:
        schema = frame.collect_schema()
        flags = []
        for name, domain in rules['flags'].items():
            statuses = {code: flag_status(rules, name, code) for code in
                        {*domain['statuses'], *domain.get('categories', {})}}
            raw = pl.col(name).cast(pl.String) if name in schema else pl.lit(None, dtype=pl.String)
            flags.append(raw.replace_strict(statuses, default='unavailable',
                                            return_dtype=pl.String).alias(name))
        frame = frame.with_columns(flags)
        keep = ['source_row', 'period', 'PERWT', *[f'REPWTP{r}' for r in range(1, 81)],
                *rules['flags'], *rules['fields'], 'INCWAGE', 'EMPSTATD', 'CLASSWKRD']
        for axis, (_, code, _) in AXES.items():
            key = axis + '_code_lookup_id'
            cols = {key: pl.String, axis + '_unit': pl.String, axis + '_mapping': pl.String}
            lookup = pl.DataFrame(registry[axis], schema=cols, orient='row')
            frame = frame.join(lookup.lazy(), on=key, how='left', validate='m:1')
            keep.extend([code, axis + '_unit', axis + '_mapping'])
        frame.select(keep).sink_parquet(dest, row_group_size=estimation.SOURCE_BATCH,
                                        engine='streaming')
        estimation.observe('full_source', path=dest)
        estimation.observe('before_cleanup')
    return pl.scan_parquet(dest)


def _reason(conditions, default):
    expr = pl.lit(default)
    for condition, reason in reversed(conditions):
        expr = pl.when(condition.fill_null(False)).then(reason).otherwise(expr)
    return expr


def _flag_reason(flag):
    return pl.concat_str(pl.lit(flag + ':'), pl.col(flag))


def _membership(source, rules, axis, base, policy, field):
    _, code, axis_flag = AXES[axis]
    base_flags = ['QEMPSTAT', axis_flag]
    base_tests = [(~pl.col('EMPSTATD').cast(pl.Int64).is_in([10, 12]).fill_null(False),
                   pl.lit('outside_civilian_universe'))]
    if base == 'private_wage_salary':
        base_tests.append((~pl.col('CLASSWKRD').cast(pl.Int64).is_in([22, 23]).fill_null(False),
                           pl.lit('outside_private_universe')))
        base_flags.append('QCLASSWK')
    base_tests.extend([
        (pl.col(axis + '_mapping') == 'documented_special', pl.lit('special_military')),
        (pl.col(axis + '_unit').is_null() | pl.col(code).cast(pl.String).str.strip_chars()
         .fill_null('').eq(''), pl.lit('unusable_' + axis + '_category'))])
    population = _reason(base_tests, 'usable_axis')
    if policy == 'strict':
        base_tests.extend((pl.col(f) != 'nonallocation', _flag_reason(f)) for f in base_flags)
    base_reason = _reason(base_tests, 'eligible_base')
    tests = [(pl.col('base_reason') != 'eligible_base', pl.col('base_reason')),
             (pl.col('value_status') != 'valid', pl.col('value_status'))]
    feature_flags = rules['fields'][field]['flags']
    if policy == 'strict':
        tests.extend((pl.col(f) != 'nonallocation', _flag_reason(f)) for f in feature_flags)
    frame = source.with_columns(*_feature_expressions(rules, field),
                                population=population, base_reason=base_reason,
                                unit_a=pl.col(axis + '_unit'), component=pl.col('period'))
    return frame.with_columns(reason=_reason(tests, 'selected')), [*base_flags, *feature_flags]


def _decision_locators(meta, flags, rules, field, special_refs):
    axis = meta['axis']
    code = AXES[axis][1]
    axis_refs = {f'dataDscr/var[@name="{code}"]',
                 f'acs_core_canonical.parquet#{axis}_code_lookup_id',
                 'acs_code_lookup.parquet#code_lookup_id,mapping_status'}
    locators = {k: item['locator'] for k, item in (rules['evidence'] | rules['flags']).items()}
    base = axis_refs | {locators['EMPSTATD']}
    feature_flags = rules['fields'][field]['flags']
    if meta['base_universe'] == 'private_wage_salary':
        base.add(locators['CLASSWKRD'])
    if meta['policy'] == 'strict':
        base.update(locators[f] for f in flags if f not in feature_flags)
    raw = rules['fields'][field]['applicability_field']
    value_refs = {locators[raw], locators[field]}
    selected = base | value_refs
    if meta['policy'] == 'strict':
        selected.update(locators[f] for f in flags)
    return {
        'eligible_base': base, 'selected': selected,
        'outside_civilian_universe': {locators['EMPSTATD']},
        'outside_private_universe': {locators['CLASSWKRD']},
        'unusable_' + axis + '_category': axis_refs,
        'special_military': axis_refs | special_refs[axis],
        'adjusted_value_unavailable': {locators[field]}, 'valid_zero_wage': value_refs,
        **{status: {locators[raw]} for status in
           {'unavailable', *rules['fields'][field]['sentinels'].values()}},
        **{name: {locators[name]} for name in flags},
    }


def _diagnostics(rows, out, meta, flags, rules, field, special_refs):
    # One aggregate scan per product configuration. These keys have finite DDI domains:
    # two components, the fixed partitions, and the statuses of this feature's flags.
    tags = [pl.concat_str(pl.lit('base/'), pl.col('base_reason')),
            pl.concat_str(pl.lit('first_exclusion/'), pl.col('reason'))]
    for name in flags:
        selected = (pl.col('reason') == 'selected') & (pl.col(name) != 'nonallocation')
        tags.append(pl.when(selected).then(pl.concat_str(pl.lit('retained_evidence/'),
                                                         _flag_reason(name))))
    if field == 'INCWAGE_CPIU_2010':
        tags.append(pl.when((pl.col('reason') == 'selected') & (pl.col('released_value') == 0))
                    .then(pl.lit('retained_value/valid_zero_wage')))
    summary = rows.select('component', 'PERWT', pl.concat_list(tags).list.drop_nulls().alias(
        'tag')).explode('tag').group_by('component', 'tag').agg(pl.len().alias('n'),
                                                                pl.col('PERWT').sum())
    locators = _decision_locators(meta, flags, rules, field, special_refs)
    for component, tag, n, mass in summary.collect(engine='streaming').iter_rows():
        kind, reason = tag.split('/', 1)
        variable = reason.split(':', 1)[0]
        out.add('diagnostics', {**meta, 'source': 'acs', 'family': 'worker_profile',
                'component': component, 'unit_a': 'all', 'partition_kind': kind, 'reason': reason,
                'n_unweighted': n, 'weight_sum_exact': str(mass), 'weighted_mass': float(mass) / 2,
                'reference_locators': sorted(locators[variable])})


def write_acs_profiles(selected: SelectedInputs, scratch: Path, *, positions=None,
                       wage_groups=None) -> dict[str, Path]:
    '''Estimate each ACS feature on its own code-axis, population and evidence denominator.'''
    scratch.mkdir(parents=True, exist_ok=True)
    rules = feature_rules(PROFILE, selected.deliveries[PROFILE].ddi)
    with TemporaryDirectory(dir=scratch) as tmp, estimation.tracked_store(
            Path(tmp) / 'fragments.sqlite') as db:
        out = estimation.Fragments(db, estimation.SCHEMAS, acs_series=True)
        registry, special_refs = _unit_table(selected, out)
        _feature_registry(rules, out)
        source = _source_file(selected, rules, registry, Path(tmp))
        estimation.observe('phase', name='estimate')
        if positions is not None:
            source = source.filter(pl.col('source_row').is_in(sorted(positions)))
        for axis, base, policy, field in product(AXES, BASES, POLICIES, rules['fields']):
            domain = source
            if wage_groups is not None:
                units = [unit for b, a, p, unit in wage_groups
                         if (b, a, p) == (base, axis, policy)]
                if field != 'INCWAGE_CPIU_2010' or not units:
                    continue
                domain = source.filter(pl.col(axis + '_unit').is_in(units))
            rows, flags = _membership(domain, rules, axis, base, policy, field)
            meta = dict(unit_a_type='acs_' + axis + '_category', axis=axis, base_universe=base,
                        policy=policy, feature='acs_' + field.lower(),
                        kind='quantile' if field in QUANTILES else 'share')
            _diagnostics(rows, out, meta, flags, rules, field, special_refs)
            members = rows.filter(pl.col('population') == 'usable_axis').select(
                'unit_a', 'component', pl.when(pl.col('reason') == 'selected').then(
                    pl.col('released_value')).alias('value'), pl.col('PERWT').alias('point'),
                *[pl.col(f'REPWTP{r}').alias(f'rep_{r}') for r in range(1, 81)])
            estimation.estimate_into(members, design='acs', scratch=Path(tmp), out=out, meta=meta)
        selected.verify()
        return out.finish(scratch)
