'''Authenticate and align the selected Stage 13 five-year ACS comparator.'''

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import polars as pl

from embedding_data import (
    acs_mapping_companions,
    ipums_acceptance,
    ipums_conversion,
    ipums_weights,
    target_io,
)
from embedding_data import stage13_inputs as pins
from embedding_data.acs_geography_factors import FactorTables
from embedding_data.acs_mapping_contract import ANNOTATION_SCHEMA, SourceInput
from embedding_data.acs_target_rules import FLAG_VALUES, UNIVERSE_CODES
from embedding_data.acs_target_weights import WEIGHT_NAMES, _validate_alignment
from embedding_data.stage13_inputs import PinnedRun
from embedding_data.worker_profile_rules import DOMAIN_DIGESTS
from embedding_data.worker_profile_sources import _ordered_weights, _positioned

PROFILE = 'acs/five_year'
REGISTRIES = ('acs_code_lookup', 'acs_area_lookup', 'puma_county_factors')
COMPANION = 'acs_five_year_canonical.parquet'
COUNTS = 'sample_counts.parquet'
COMPONENTS = tuple(range(2020, 2025))
SAMPLE_LABEL = '2020-2024, ACS 5-year'


def _remember(identities, *paths):
    if identities is not None:
        for path in paths:
            identities[path] = pins._file_identity(path.lstat())


def _unchanged(identities):
    for path, identity in identities.items():
        pins._still_selected(path, identity)


def _members(root, run, key, names, identities):
    if run.key != key or run.data_dir != root:
        raise ValueError(f'wrong selected {key} run')
    if identities is not None:
        directory = target_io.relative_file(root, f'{pins.ROOTS[key]}/{run.run_id}')
        _remember(identities, *(target_io.relative_file(directory, name)
                               for name in ('outputs.json', 'inputs.json', *names)))
    return pins.open_run(root, key, dict(id=run.run_id, sha256=run.pin),
                         members=frozenset(names))


def _county_reference(root, upstream, identities):
    request, geo = upstream['request'], upstream['provenance']['geography']
    run_id, pin = geo['run_id'], geo['outputs_sha256']
    pins._record(dict(id=run_id, sha256=pin))
    if (run_id, pin) != (request['geography_run'], request['geography_outputs_sha256']):
        raise ValueError('Stage 8 geography lineage differs')
    inventory = target_io.relative_file(root, f'derived/geography/{run_id}/outputs.json')
    _remember(identities, inventory)
    raw = pins._RegularFile(inventory).read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('Stage 5 detached inventory pin')
    name = 'county_reference.parquet'
    record = pins._object(raw)[name]
    provenance = geo['tables']['county_reference']
    if any(record[k] != provenance[k] for k in ('sha256', 'size')):
        raise ValueError('Stage 5 county reference provenance differs')
    path = target_io.relative_file(inventory.parent, name)
    identity = pins._bytes(path, record)
    if identities is not None:
        identities[path] = identity
    pins._check_table(path, provenance, identity)
    return path


def _selection(root, ipums, mapping, *, observations, identities=None):
    ipums = _members(root, ipums, 'ipums', [COUNTS], identities)
    names = [f'{key}.parquet' for key in REGISTRIES]
    if observations:
        names.extend([COMPANION, 'puma_msa_factors.parquet', 'puma_msa_coverage.parquet'])
    mapping = _members(root, mapping, 'mapping', names, identities)
    pins.validate_lineage({'mapping': mapping, 'ipums': ipums})
    parent = ipums.inputs['deliveries'][PROFILE]
    if identities is not None:
        _remember(identities, target_io.relative_file(root, parent['parquet']),
                  target_io.relative_file(root, 'raw/manifest.jsonl'),
                  *(target_io.relative_file(root / 'raw', c['path'])
                    for c in parent['raw_citations']))
    delivery = pins.open_delivery(root, ipums, PROFILE, data_members=observations)
    if mapping.inputs['sources'][PROFILE] != {
        'profile': PROFILE, **{key: parent[key] for key in (
            'delivery_id', 'parquet', 'parquet_record', 'raw_citations', 'definition', 'ddi')}
    }:
        raise ValueError('Stage 8 five-year delivery lineage differs')
    paths = {key: mapping.members[f'{key}.parquet'] for key in REGISTRIES}
    paths['county_reference'] = _county_reference(
        root, mapping.inputs['selected_upstreams'], identities)
    counts = pl.read_parquet(ipums.members[COUNTS]).filter(pl.col('extract_key') == PROFILE)
    expected = [('acs', 'five_year', 2024, None, '202403', y, 'us2024c', SAMPLE_LABEL)
                for y in COMPONENTS]
    dimensions = ['source', 'set_name', *ipums_acceptance.DIMENSIONS, 'sample_id', 'sample_label']
    if (counts.sort('multyear').select(dimensions).rows() != expected
            or any(n is None or n <= 0 for n in counts['rows'])
            or counts['rows'].sum() != delivery.parquet_record['rows']):
        raise ValueError('Stage 7 five-year sample/component counts')
    categories = [c for v in delivery.ddi['variables'] if v['name'] == 'SAMPLE'
                  for c in v['categories']]
    if ([c['label'] for c in categories if c['value'].lstrip('0') == '202403'] != [SAMPLE_LABEL]
            or sum(c['label'] == SAMPLE_LABEL for c in categories) != 1):
        raise ValueError('five-year DDI sample identity')
    return ipums, mapping, delivery, counts, paths


def five_year_metadata(ipums: PinnedRun, mapping: PinnedRun, data_dir: Path) -> dict:
    '''Read comparator metadata and aggregate registries before opening observations.'''
    _, _, delivery, counts, paths = _selection(data_dir, ipums, mapping, observations=False)
    return dict(sample_id='us2024c', component_years=COMPONENTS, registry_paths=paths,
                ddi=delivery.ddi, raw_citations=delivery.raw_citations,
                delivery_id=delivery.delivery_id, parquet_sha256=delivery.parquet_record['sha256'],
                schema=delivery.parquet_record['schema'], sample_counts=counts.to_dicts())


def _weights(csv, ddi):
    diagnostics, _ = ipums_weights.measure_weights(csv, ddi, 'acs', 'five_year')
    measured = set(diagnostics['variable'])
    numbered = {v for v in measured if v.startswith('REPWTP') and v[6:].isdigit()}
    variables = {v['name'] for v in ddi['variables']}
    required = diagnostics.filter(pl.col('variable').is_in(WEIGHT_NAMES))
    if (numbered != set(WEIGHT_NAMES[1:]) or not set(WEIGHT_NAMES) <= measured & variables
            or required['null_rows'].sum()
            or required.filter(pl.col('variable') == 'PERWT')['negative_rows'].sum()):
        raise ValueError('missing or invalid five-year point/replicate weights')
    exact = _positioned(ipums_weights.scan_numeric_csv(csv, diagnostics, 'acs'))
    return exact, diagnostics


@contextmanager
def open_five_year(data_dir: Path, ipums: PinnedRun, mapping: PinnedRun, scratch: Path
                  ) -> Iterator[pl.LazyFrame]:
    '''Yield positionally aligned observations while private decompression scratch exists.'''
    identities = {}
    ipums, mapping, delivery, counts, paths = _selection(
        data_dir, ipums, mapping, observations=True, identities=identities)
    source = SourceInput(PROFILE, delivery.delivery_id, delivery.parquet, delivery.parquet_record,
                         delivery.raw_citations, delivery.definition, delivery.ddi)
    original = pl.scan_parquet(source.parquet)
    dimensions = list(ipums_acceptance.DIMENSIONS)
    observed = ipums_acceptance._dimensions(original, original.collect_schema()).group_by(
        dimensions).agg(pl.len().cast(pl.UInt64).alias('rows')).sort('multyear').collect()
    if not observed.equals(counts.sort('multyear').select(*dimensions, 'rows')):
        raise ValueError('original five-year sample/component counts differ')
    factors = FactorTables(pl.read_parquet(paths['puma_county_factors']),
                           pl.read_parquet(mapping.members['puma_msa_factors.parquet']),
                           pl.read_parquet(mapping.members['puma_msa_coverage.parquet']), {})
    companion = mapping.members[COMPANION]
    acs_mapping_companions.validate_companion(
        source, companion, pl.read_parquet(paths['acs_code_lookup']),
        pl.read_parquet(paths['acs_area_lookup']), factors)
    base = pl.scan_parquet(companion)
    with ipums_conversion.decompressed_csv(delivery.csv_gz, scratch) as csv:
        _remember(identities, csv)
        exact, diagnostics = _weights(csv, delivery.ddi)
        _validate_alignment(source, exact, base, diagnostics)
        converted = ipums_conversion.scan_delivered_csv(csv, 'acs')
        _ordered_weights(converted, original, diagnostics['variable'].to_list(),
                         source.parquet_record['rows'])
        wanted = {*ANNOTATION_SCHEMA, *FLAG_VALUES, *UNIVERSE_CODES, *DOMAIN_DIGESTS['acs/core'],
                  'YEAR', 'SAMPLE', 'MULTYEAR', 'STATEFIP', 'PWSTATE2', 'MIGPLAC1',
                  'INDNAICS', 'OCCSOC'}
        # Both ordered streams have already matched the original's ordinals and row count.
        annotations_and_values = base.select(n for n in base.collect_schema() if n in wanted)
        frame = pl.concat([annotations_and_values, exact.select(WEIGHT_NAMES)],
                          how='horizontal')
        frame = frame.with_columns(pl.lit(source.delivery_id).alias('source_delivery_id'))
        _unchanged(identities)
        try:
            yield frame
        finally:
            _unchanged(identities)
