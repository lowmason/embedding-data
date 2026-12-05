'''Align exact Stage 12 source amounts to the authenticated conversion and ACS companion.'''

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import polars as pl

from embedding_data import (
    acs_code_mapping,
    acs_target_weights,
    cps_flow_weights,
    ipums_acceptance,
    ipums_conversion,
    ipums_ddi,
    ipums_parity,
    ipums_weights,
)
from embedding_data.worker_profile_inputs import SAMPLE_IDS, Delivery, SelectedInputs
from embedding_data.worker_profile_rules import feature_rules

WEIGHTS = {
    'acs/core': acs_target_weights.WEIGHT_NAMES,
    'cps/monthly': ('EARNWT', 'WTFINL'),
    'cps/asec': cps_flow_weights.WEIGHTS['asec'],
}
PAY_FIELDS = ('HOURWAGE2', 'EARNWEEK2')
DOLLARS = r'^\+?(?:[0-9]+(?:\.[0-9]{0,2})?|\.[0-9]{1,2})$'


def _positioned(frame):
    return frame.with_row_index('source_row').with_columns(pl.col('source_row').cast(pl.UInt64))


def _rules_and_samples(selected, source):
    samples = tuple(ipums_ddi.read_definition(source.extract)['samples'])
    if (samples != source.samples or samples != selected.samples[source.profile]
            or set(samples) != SAMPLE_IDS[source.profile]
            or any(tuple(c['samples']) != samples for c in source.raw_citations)):
        raise ValueError('selected sample order differs from definition or manifest')
    ddi = ipums_ddi.read_ddi(source.xml)
    if ddi != source.ddi:
        raise ValueError('current DDI differs from original delivery')
    return feature_rules(source.profile, ddi)


def _weights(csv_path, source):
    survey, product = source.profile.split('/')
    diagnostics, _ = ipums_weights.measure_weights(csv_path, source.ddi, survey, product)
    required = set(WEIGHTS[source.profile])
    measured = set(diagnostics['variable'])
    numbered = {n for n in measured if n.startswith('REPWTP') and n[6:].isdigit()}
    metadata = {v['name'] for v in source.ddi['variables']}
    if (not required <= measured & metadata
            or numbered != {n for n in required if n.startswith('REPWTP')}):
        raise ValueError('incomplete weight or numbered replicate evidence')
    used = diagnostics.filter(pl.col('variable').is_in(required))
    full = used.filter(pl.col('family') != 'replicate')
    if used['null_rows'].sum() or full['negative_rows'].sum():
        raise ValueError('missing required weight or negative full person weight')
    exact = _positioned(ipums_weights.scan_numeric_csv(csv_path, diagnostics, survey))
    return exact, diagnostics


def _ordered_weights(converted, stored, names, rows):
    parity = ipums_parity.compare_ordered(converted.select(names), stored.select(names))
    if (not parity['schema_equal'] or not parity['values_equal']
            or parity['expected_rows'] != rows or parity['actual_rows'] != rows):
        raise ValueError('ordered converted weights differ from recorded positions')


def _check_values(frame, rules):
    schema = frame.collect_schema()
    if any(name not in schema for name in rules['evidence'] if not name.startswith('Q')):
        raise ValueError('required DDI feature or applicability field absent from source')
    checks = []
    for name, domain in rules['flags'].items():
        if name in schema:
            values = {*domain.get('categories', {}), *domain['statuses']}
            text = pl.col(name).cast(pl.String)
            checks.append((text.is_not_null() & ~text.is_in(list(values))).any().alias(name))
    if checks and any(frame.select(checks).collect(engine='streaming').row(0)):
        raise ValueError('unknown nonmissing flag value')
    if rules['delivery'] == 'acs/core':
        if not schema['INCWAGE'].is_integer():
            raise ValueError('malformed raw wage')
        raw = pl.col('INCWAGE')
        limits = rules['fields']['INCWAGE_CPIU_2010']['applicability_range']
        wage = pl.col('INCWAGE_CPIU_2010')
        raw_bad, adjusted_bad = frame.select(
            (raw.is_not_null() & ~raw.is_between(*limits)).any(),
            (wage.is_not_null() & ~wage.is_finite()).any()).collect(engine='streaming').row(0)
        if raw_bad:
            raise ValueError('raw wage outside documented seven-digit range')
        if adjusted_bad:
            raise ValueError('malformed adjusted wage')


def _pay_cents(csv_path):
    raw = pl.scan_csv(csv_path, infer_schema=False).select(PAY_FIELDS)
    bad = []
    for name in PAY_FIELDS:
        amount = pl.col(name)
        valid = amount.str.contains(DOLLARS) & amount.cast(pl.Decimal(18, 2),
                                                           strict=False).is_not_null()
        bad.append((amount.is_not_null() & ~valid).any())
    if any(raw.select(bad).collect(engine='streaming').row(0)):
        raise ValueError('malformed raw earnings amount')
    # Multiply the literal dollar text by 100 once, without a Float64 intermediate.
    cents = [(pl.col(f).cast(pl.Decimal(18, 2)) * 100).cast(pl.Int64).alias(f + '_cents')
             for f in PAY_FIELDS]
    return _positioned(raw.select(cents))


def _identify_periods(frame, source: Delivery, sample_counts: Path):
    year = pl.col('YEAR').cast(pl.String)
    if source.profile == 'acs/core':
        mapping = acs_code_mapping.source_sample_mapping(source)
        sample = pl.col('SAMPLE').cast(pl.String).replace_strict(mapping, default=None)
        period = year
        invalid = ((sample != pl.format('us{}a', year)) | (sample != pl.col('acs_sample_id'))
                   | (pl.col('acs_profile') != source.profile)
                   | (pl.col('acs_component_year') != pl.col('YEAR'))
                   | (pl.col('acs_release_year') != pl.col('YEAR'))).fill_null(True)
        if frame.select(invalid.any()).collect(engine='streaming').item():
            raise ValueError('observed ACS sample, year or companion identity disagrees')
    else:
        period = pl.concat_str(year, pl.col('MONTH').cast(pl.String).str.zfill(2), separator='-')
        mapping = {s[3:7] + '-' + s[8:10]: s for s in source.samples}
        sample = period.replace_strict(mapping, default=None)
    frame = frame.with_columns(source=pl.lit(source.profile),
                               source_delivery_id=pl.lit(source.delivery_id),
                               period=period, sample_id=sample)
    _check_sample_counts(frame, source, sample_counts)
    return frame


def _check_sample_counts(frame, source, sample_counts):
    # Stage 7 counts each complete dimension tuple. A set of sample IDs alone loses its
    # period association and can conceal a transfer of records between two valid samples.
    survey, product = source.profile.split('/')
    dims = list(ipums_acceptance.DIMENSIONS)
    dimensions = ipums_acceptance._dimensions(frame, frame.collect_schema())
    counts = dimensions.group_by(*dims, 'sample_id').agg(pl.len().cast(pl.UInt64).alias('rows'))
    labels = (pl.format('{} ACS', 'year') if survey == 'acs' else pl.lit(None, dtype=pl.String))
    actual = counts.with_columns(
        extract_key=pl.lit(source.profile), source=pl.lit(survey), set_name=pl.lit(product),
        delivery_id=pl.lit(source.delivery_id), sample_label=labels,
    ).select(*ipums_acceptance.SAMPLE_SCHEMA, 'delivery_id').sort(dims).collect(engine='streaming')
    observed = actual['sample_id']
    if set(observed) != set(source.samples):
        raise ValueError('observed periods differ from selected sample evidence')
    identity = ((pl.col('extract_key') == source.profile)
                | (pl.col('delivery_id') == source.delivery_id)
                | ((pl.col('source') == survey) & (pl.col('set_name') == product)))
    expected = pl.scan_parquet(sample_counts).filter(identity).sort(dims).collect()
    if not actual.equals(expected):
        raise ValueError('observed sample counts differ from Stage 7 measurements')


@contextmanager
def aligned_source(selected: SelectedInputs, delivery: str,
                   scratch: Path) -> Iterator[pl.LazyFrame]:
    '''Keep the raw scan alive while its caller computes local aggregates.'''
    source = selected.deliveries[delivery]
    selected.verify()
    try:
        rules = _rules_and_samples(selected, source)
        with ipums_conversion.decompressed_csv(source.csv_gz, scratch) as csv_path:
            numeric, diagnostics = _weights(csv_path, source)
            original = pl.scan_parquet(source.parquet)
            survey = delivery.split('/')[0]
            converted = ipums_conversion.scan_delivered_csv(csv_path, survey)
            names = diagnostics['variable'].to_list()
            rows = source.parquet_record['rows']
            _ordered_weights(converted, original, names, rows)
            if survey == 'acs':
                base = pl.scan_parquet(selected.members['acs_core_canonical'])
                acs_target_weights._validate_alignment(source, numeric, base, diagnostics)
                _ordered_weights(original, base, names, rows)
            else:
                cps_flow_weights._check_alignment(source, numeric, diagnostics)
                base = _positioned(original)
            _check_values(base, rules)
            base = _identify_periods(base, source, selected.members['sample_counts'])
            # Joins use unique verified positions, including persons with identical visible data.
            exact = numeric.select('source_row', *WEIGHTS[delivery])
            if delivery == 'cps/monthly':
                exact = exact.join(_pay_cents(csv_path), on='source_row', validate='1:1',
                                   maintain_order='left')
            yield base.drop(WEIGHTS[delivery]).join(exact, on='source_row', validate='1:1',
                                                    maintain_order='left')
    finally:
        selected.verify()
