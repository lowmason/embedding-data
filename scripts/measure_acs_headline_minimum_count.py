'''Measure headline count floors from a pinned, published Stage 9 ACS bundle.'''

import argparse
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path

import polars as pl

from embedding_data.acs_mapping_inputs import _read_json, require_detached
from embedding_data.acs_mapping_io import safe_path
from embedding_data.acs_target_contract import (
    AUXILIARY_KEYS,
    MEASURES,
    PRODUCTS,
    SCHEMA_VERSION,
    STAT_KEY_COLUMNS,
    SUPPORT_SCHEMA,
    Product,
)
from embedding_data.manifest import sha256_file
from embedding_data.target_contract import TARGET_SCHEMA

OUTPUTS_FILE = 'outputs.json'
REPORT_FILE = 'report.json'
SUPPORT_FILE = 'target_support.parquet'
TARGET_FILES = {
    'observed': 'targets_observed.parquet',
    'canonical': 'targets_canonical.parquet',
}
TABLE_SCHEMAS = {
    SUPPORT_FILE: SUPPORT_SCHEMA,
    **dict.fromkeys(TARGET_FILES.values(), TARGET_SCHEMA),
}
MEMBERS = (REPORT_FILE, *TABLE_SCHEMAS)
PARTITION_KEYS = ['view', 'family', 'unit_a_type', 'unit_a']
SUPPORT_COLUMNS = [
    *STAT_KEY_COLUMNS, 'product_id', 'component_year', 'record_kind', 'pool_divisor',
    'n_unweighted', 'point_status', 'se_status', 'flags',
]
TARGET_COLUMNS = [*STAT_KEY_COLUMNS, 'n_unweighted', 'value', 'se', 'se_method', 'flags']
PROJECTED_TARGET_SCHEMA = {'view': pl.String, **{c: TARGET_SCHEMA[c] for c in TARGET_COLUMNS[1:]}}

RESULT_SCHEMA_VERSION = 'acs-headline-minimum-count-v1'
MAX_RELATIVE_SE = 0.30
MIN_ROWS_PER_STRATUM = 50
PASS_NUMERATOR = 9
PASS_DENOMINATOR = 10
PRECISION_CLASSES = ('precision_passes', 'undefined_se', 'zero_se', 'rse_above_limit')
UNDEFINED_POINTS = ('no_positive_cell_mass', 'nonpositive_denominator')
PRODUCT_KEYS = ['source', 'view', 'family', 'sample_set', 'vintage', 'universe']
SUPPORT_PRODUCT_KEYS = ['product_id', *PRODUCT_KEYS, 'pool_divisor', 'component_year']
SUPPORT_KEYS = AUXILIARY_KEYS['target_support']
STRICT_PRODUCTS = tuple(
    p for p in PRODUCTS if p.evidence_policy == 'strict' and p.view in TARGET_FILES
)
STRATUM_KEYS = ['product_id', 'measure']

type Stratum = tuple[str, str]


class Refused(ValueError):
    '''A fixed diagnostic safe to report without exposing source rows.'''


@dataclass(frozen=True)
class Bundle:
    directory: Path
    run_id: str
    outputs_sha256: str
    files: dict[str, dict]
    target_rows: dict[str, int]
    file_stats: dict[str, os.stat_result]


def _is_digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _is_count(value: object) -> bool:
    return type(value) is int and value >= 0


def _file_stat(path: Path, reason: str) -> os.stat_result:
    try:
        safe_path(path)
        result = path.lstat()
    except (OSError, ValueError):
        raise Refused(reason) from None
    if not stat.S_ISREG(result.st_mode):
        raise Refused(reason)
    return result


def _json_object(path: Path, reason: str) -> dict:
    try:
        return _read_json(path)
    except (OSError, ValueError, RecursionError):
        raise Refused(reason) from None


def _inventory_records(inventory: dict) -> dict[str, dict]:
    records = {}
    for name in MEMBERS:
        entry = inventory.get(name)
        if (not isinstance(entry, dict) or not _is_count(entry.get('size'))
                or not _is_digest(entry.get('sha256'))
                or (name in TABLE_SCHEMAS and not _is_count(entry.get('rows')))):
            raise Refused('inventory')
        records[name] = entry
    return records


def _authenticate_members(directory: Path, records: dict[str, dict]) -> dict[str, os.stat_result]:
    file_stats = {}
    for name, entry in records.items():
        path = directory / name
        file_stats[name] = _file_stat(path, 'member_identity')
        try:
            if file_stats[name].st_size != entry['size'] or sha256_file(path) != entry['sha256']:
                raise Refused('member_identity')
        except OSError:
            raise Refused('member_identity') from None
    return file_stats


def _reported_targets(report: dict, run_id: str, records: dict[str, dict]) -> dict[str, int]:
    if report.get('run_id') != run_id or report.get('schema_version') != SCHEMA_VERSION:
        raise Refused('report_identity')

    products = report.get('products')
    registry = {product.product_id: json.dumps(asdict(product), sort_keys=True)
                for product in PRODUCTS}
    if not isinstance(products, list) or len(products) != len(registry):
        raise Refused('report_identity')
    counts = {}
    for record in products:
        if not isinstance(record, dict) or not isinstance(record.get('product'), dict):
            raise Refused('report_identity')
        product = record['product']
        product_id = product.get('product_id')
        count = record.get('target_rows')
        if (not isinstance(product_id, str) or product_id in counts or not _is_count(count)
                or json.dumps(product, sort_keys=True) != registry.get(product_id)):
            raise Refused('report_identity')
        counts[product_id] = count

    tables = report.get('tables')
    if not isinstance(tables, dict):
        raise Refused('report_identity')
    for name in TABLE_SCHEMAS:
        table = tables.get(Path(name).stem)
        if (not isinstance(table, dict) or not _is_count(table.get('rows'))
                or table['rows'] != records[name]['rows']):
            raise Refused('report_identity')
    return counts


def open_bundle(data_dir: Path, run_id: str, outputs_sha256: str) -> Bundle:
    if (not isinstance(run_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id)
            or not _is_digest(outputs_sha256)):
        raise Refused('pin')
    directory = Path(data_dir) / 'derived/acs/targets' / run_id
    outputs = directory / OUTPUTS_FILE
    file_stats = {OUTPUTS_FILE: _file_stat(outputs, 'pin')}
    try:
        require_detached(outputs, outputs_sha256)
    except (OSError, ValueError):
        raise Refused('pin') from None
    records = _inventory_records(_json_object(outputs, 'inventory'))
    file_stats.update(_authenticate_members(directory, records))

    report = _json_object(directory / REPORT_FILE, 'report_identity')
    target_rows = _reported_targets(report, run_id, records)
    for name, expected in TABLE_SCHEMAS.items():
        try:
            actual = pl.read_parquet_schema(directory / name)
        except (OSError, pl.exceptions.PolarsError):
            raise Refused('schema') from None
        if list(actual.items()) != list(expected.items()):
            raise Refused('schema')

    bundle = Bundle(directory, run_id, outputs_sha256, records, target_rows, file_stats)
    recheck_bundle(bundle)
    return bundle


def _file_identity(info: os.stat_result) -> tuple[int, ...]:
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns


def recheck_bundle(bundle: Bundle) -> None:
    for name, initial in bundle.file_stats.items():
        current = _file_stat(bundle.directory / name, 'member_identity')
        if _file_identity(current) != _file_identity(initial):
            raise Refused('member_identity')


def _partition_census(scan: pl.LazyFrame, expected_rows: int) -> pl.DataFrame:
    census = (
        scan.group_by(PARTITION_KEYS)
        .agg(pl.len().cast(pl.UInt64).alias('rows'))
        .collect(engine='streaming')
    )
    if census['rows'].sum() != expected_rows:
        raise Refused('partition_count')
    blank_key = pl.any_horizontal(
        pl.col(key).str.strip_chars().eq('').fill_null(True) for key in PARTITION_KEYS
    )
    if census.select(blank_key.any()).item():
        raise Refused('partition_key')
    return census


def _key_ranges(groups: pl.DataFrame, row_budget: int) -> Iterator[tuple[str, str]]:
    first = last = None
    rows = 0
    for key, count in groups.select('unit_a', 'rows').iter_rows():
        if first is not None and rows + count > row_budget:
            yield first, last
            first, rows = None, 0
        if first is None:
            first = key
        last = key
        rows += count
    if first is not None:
        yield first, last


def iter_partitions(bundle: Bundle, *, row_budget: int = 500_000
                    ) -> Iterator[tuple[pl.DataFrame, pl.DataFrame]]:
    support = pl.scan_parquet(bundle.directory / SUPPORT_FILE, use_statistics=True).select(
        SUPPORT_COLUMNS
    )
    targets = {
        view: pl.scan_parquet(bundle.directory / name, use_statistics=True)
        .with_columns(pl.lit(view).alias('view'))
        .select(TARGET_COLUMNS)
        for view, name in TARGET_FILES.items()
    }
    census = (
        pl.concat([
            _partition_census(support, bundle.files[SUPPORT_FILE]['rows']),
            *[
                _partition_census(scan, bundle.files[TARGET_FILES[view]]['rows'])
                for view, scan in targets.items()
            ],
        ])
        .group_by(PARTITION_KEYS)
        .agg(pl.col('rows').sum())
        .sort(PARTITION_KEYS)
    )
    empty_targets = pl.DataFrame(schema=PROJECTED_TARGET_SCHEMA)
    prefix = PARTITION_KEYS[:-1]
    for group, counts in census.group_by(prefix, maintain_order=True):
        same_group = pl.all_horizontal(
            pl.col(key).eq(value) for key, value in zip(prefix, group, strict=True)
        )
        target = targets.get(group[0])
        for first, last in _key_ranges(counts, row_budget):
            within_range = same_group & pl.col('unit_a').is_between(pl.lit(first), pl.lit(last))
            yield (
                support.filter(within_range).collect(engine='streaming'),
                empty_targets
                if target is None else target.filter(within_range).collect(engine='streaming'),
            )


def _product_scope(product: Product) -> dict:
    return {
        'source': 'acs',
        'view': product.view,
        'family': product.family,
        'sample_set': product.sample_set,
        'vintage': product.vintage,
        'universe': f'{product.base_universe}:{product.evidence_policy}',
    }


def _registry_tables() -> tuple[pl.DataFrame, pl.DataFrame]:
    support = pl.DataFrame(
        [
            dict(_product_scope(p), product_id=p.product_id, pool_divisor=p.pool_divisor,
                 component_year=year)
            for p in PRODUCTS for year in (0, *p.years)
        ],
        schema={name: SUPPORT_SCHEMA[name] for name in SUPPORT_PRODUCT_KEYS},
    )
    targets = pl.DataFrame([_product_scope(p) for p in PRODUCTS if p.view in TARGET_FILES])
    return support, targets


def _strict_scope() -> pl.Expr:
    return pl.col('view').is_in(tuple(TARGET_FILES)) & pl.col('universe').str.ends_with(':strict')


def _pooled_cell() -> pl.Expr:
    return pl.col('component_year').eq(0) & pl.col('record_kind').eq('cell')


def _defined_pooled_cell() -> pl.Expr:
    return _pooled_cell() & pl.col('point_status').eq('defined')


def _has_endpoints() -> pl.Expr:
    return pl.all_horizontal(pl.col(name).str.strip_chars().ne('')
                             for name in ('unit_b_type', 'unit_b'))


def _size_gate_pending() -> pl.Expr:
    return pl.col('flags').list.contains('size_gate_pending')


def _require_all(frame: pl.DataFrame, valid: pl.Expr, reason: str) -> None:
    if not frame.select(valid.fill_null(False).all()).item():
        raise Refused(reason)


def _require_registered(frame: pl.DataFrame, registry: pl.DataFrame, keys: list[str],
                        reason: str) -> None:
    if frame.select(keys).unique().join(registry, on=keys, how='anti').height:
        raise Refused(reason)


def _validate_support(support: pl.DataFrame, registry: pl.DataFrame) -> None:
    _require_registered(support, registry, SUPPORT_PRODUCT_KEYS, 'support_consistency')
    point = pl.col('point_status')
    se_status = pl.col('se_status')
    count = pl.col('n_unweighted')
    measure = pl.col('measure')
    cell = pl.col('record_kind').eq('cell') & _has_endpoints()
    denominator = (
        pl.col('record_kind').eq('denominator_status')
        & pl.col('unit_b_type').is_null() & pl.col('unit_b').is_null()
        & measure.eq('forward_share') & count.eq(0)
        & point.eq('nonpositive_denominator') & se_status.eq('undefined_point')
    )
    valid = (
        (cell | denominator) & measure.is_in(MEASURES)
        & count.is_not_null() & _size_gate_pending()
        & point.is_in(('defined', *UNDEFINED_POINTS))
        & se_status.is_in(('defined', 'undefined_point', 'undefined_replicates'))
        & point.eq('nonpositive_denominator').eq(se_status.eq('undefined_point'))
        & (point.ne('nonpositive_denominator') | measure.eq('forward_share'))
        & (~_defined_pooled_cell() | count.gt(0))
    )
    _require_all(support, valid, 'support_consistency')
    duplicates = support.group_by(SUPPORT_KEYS).len().filter(pl.col('len').gt(1))
    if duplicates.height:
        if duplicates.filter(_strict_scope() & _pooled_cell()).height:
            raise Refused('calibration_key')
        raise Refused('support_consistency')


def _validate_target_fields(targets: pl.DataFrame) -> None:
    value, se, method = pl.col('value'), pl.col('se'), pl.col('se_method')
    valid_se = (
        (se.is_finite() & se.ge(0) & method.eq('replicate'))
        | (se.is_null() & method.eq('none'))
    )
    _require_all(targets, value.is_finite() & value.gt(0) & valid_se & _size_gate_pending(),
                 'target_fields')


def _calibration_rows(pooled: pl.DataFrame, targets: pl.DataFrame,
                      registry: pl.DataFrame) -> pl.DataFrame:
    _require_registered(targets, registry, PRODUCT_KEYS, 'target_metadata')
    support = pooled.filter(_strict_scope()).select(
        *STAT_KEY_COLUMNS, 'product_id', pl.col('n_unweighted').alias('support_count'),
        'se_status', pl.lit(True).alias('has_support'),
    )
    published = targets.filter(_strict_scope()).with_columns(pl.lit(True).alias('has_target'))
    try:
        joined = support.join(
            published, on=STAT_KEY_COLUMNS, how='full', coalesce=True, validate='1:1',
        )
    except pl.exceptions.ComputeError:
        raise Refused('calibration_key') from None

    _require_all(joined, pl.col('has_support') & pl.col('has_target'), 'calibration_key')
    _validate_target_fields(joined)
    _require_all(joined, pl.col('n_unweighted').eq(pl.col('support_count')), 'calibration_count')
    _require_all(joined, pl.col('se').is_not_null().eq(pl.col('se_status').eq('defined')),
                 'calibration_se')
    return joined


def _base_bin() -> pl.Expr:
    return (63 - pl.col('n_unweighted').bitwise_leading_zeros()).alias('bin')


def _count_sum() -> pl.Expr:
    return pl.col('n_unweighted').cast(pl.Int128).sum().alias('n_unweighted_sum')


@dataclass
class PooledBin:
    rows: int
    n_unweighted_sum: int
    n_min: int
    n_max: int


@dataclass
class Tallies:
    pooled: defaultdict[Stratum, dict[int, PooledBin]] = field(
        default_factory=lambda: defaultdict(dict),
    )
    annual: defaultdict[tuple[str, str, int], Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter),
    )
    denominator_status: Counter[tuple[str, str, int]] = field(default_factory=Counter)
    undefined_points: Counter[tuple[str, str, str]] = field(default_factory=Counter)
    precision: defaultdict[Stratum, dict[int, Counter[str]]] = field(
        default_factory=lambda: defaultdict(dict),
    )
    group_maxima: defaultdict[Stratum, Counter[int]] = field(
        default_factory=lambda: defaultdict(Counter),
    )

    def add_support(self, support: pl.DataFrame, pooled: pl.DataFrame) -> None:
        bins = pooled.with_columns(_base_bin()).group_by(*STRATUM_KEYS, 'bin').agg(
            pl.len().alias('rows'), _count_sum(), pl.col('n_unweighted').min().alias('n_min'),
            pl.col('n_unweighted').max().alias('n_max'),
        )
        for product_id, measure, index, rows, count, n_min, n_max in bins.iter_rows():
            bins_for_stratum = self.pooled[product_id, measure]
            tally = bins_for_stratum.setdefault(index, PooledBin(0, 0, n_min, n_max))
            tally.rows += rows
            tally.n_unweighted_sum += count
            tally.n_min = min(tally.n_min, n_min)
            tally.n_max = max(tally.n_max, n_max)

        diagnostics = support.filter(~_defined_pooled_cell()).group_by(
            *STRATUM_KEYS, 'component_year', 'record_kind', 'point_status',
        ).agg(pl.len(), _count_sum(), pl.col('n_unweighted').eq(0).sum().alias('zero_person_rows'))
        for product_id, measure, year, kind, point, rows, count, zero in diagnostics.iter_rows():
            if kind == 'denominator_status':
                self.denominator_status[product_id, measure, year] += rows
            elif year == 0:
                self.undefined_points[product_id, measure, point] += rows
            else:
                self.annual[product_id, measure, year].update(
                    rows=rows, n_unweighted_sum=count, zero_person_rows=zero,
                )

    def add_precision(self, joined: pl.DataFrame) -> None:
        se = pl.col('se')
        rse = pl.col('relative_se')
        bins = joined.with_columns(
            _base_bin(), (se / pl.col('value')).alias('relative_se'),
        ).group_by(*STRATUM_KEYS, 'bin').agg(
            pl.len().alias('rows'), _count_sum(),
            (se.gt(0) & rse.le(MAX_RELATIVE_SE)).sum().alias('precision_passes'),
            se.is_null().sum().alias('undefined_se'), se.eq(0).sum().alias('zero_se'),
            rse.gt(MAX_RELATIVE_SE).sum().alias('rse_above_limit'),
        )
        for entry in bins.iter_rows(named=True):
            stratum = entry.pop('product_id'), entry.pop('measure')
            index = entry.pop('bin')
            self.precision[stratum].setdefault(index, Counter()).update(entry)

        # A partition contains complete typed denominator groups.
        maxima = (
            joined.group_by(*STRATUM_KEYS, 'unit_a_type', 'unit_a')
            .agg(pl.col('n_unweighted').max())
            .with_columns(_base_bin())
            .group_by(*STRATUM_KEYS, 'bin')
            .len()
        )
        for product_id, measure, index, groups in maxima.iter_rows():
            self.group_maxima[product_id, measure][index] += groups


def _bounds(lower: int, upper: int | None) -> dict:
    return {'lower': 1 << lower, 'upper_exclusive': None if upper is None else 1 << upper}


def _pooled_distribution(bins: dict[int, PooledBin]) -> dict:
    base_bins = []
    for index in range(max(bins, default=-1) + 1):
        tally = bins.get(index)
        base_bins.append(dict(
            _bounds(index, index + 1),
            rows=tally.rows if tally else 0,
            n_unweighted_sum=tally.n_unweighted_sum if tally else 0,
        ))
    return {
        'rows': sum(tally.rows for tally in bins.values()),
        'n_unweighted_sum': sum(tally.n_unweighted_sum for tally in bins.values()),
        'n_min': min((tally.n_min for tally in bins.values()), default=None),
        'n_max': max((tally.n_max for tally in bins.values()), default=None),
        'base_bins': base_bins,
    }


def _summarize_products(tallies: Tallies, reported: dict[str, int]) -> dict:
    products = {}
    for product in PRODUCTS:
        product_id = product.product_id
        measures = {}
        for measure in MEASURES:
            stratum = product_id, measure
            annual_components = []
            for year in product.years:
                annual = tallies.annual[*stratum, year]
                annual_components.append({
                    'component_year': year, 'rows': annual['rows'],
                    'n_unweighted_sum': annual['n_unweighted_sum'],
                    'zero_person_rows': annual['zero_person_rows'],
                })
            measures[measure] = {
                'pooled_defined': _pooled_distribution(tallies.pooled[stratum]),
                'annual_components': annual_components,
                'denominator_status': [
                    {'component_year': year, 'rows': tallies.denominator_status[*stratum, year]}
                    for year in (0, *product.years)
                ],
                'pooled_undefined_cells': {
                    point: tallies.undefined_points[*stratum, point] for point in UNDEFINED_POINTS
                },
            }
        if sum(m['pooled_defined']['rows'] for m in measures.values()) != reported[product_id]:
            raise Refused('report_count')
        products[product_id] = dict(asdict(product), years=list(product.years), measures=measures)
    return products


def _merged_intervals(histograms: dict[Stratum, list[Counter[str]]]) -> list[tuple[int, int]]:
    intervals = []
    start = 0
    rows = [0] * len(histograms)
    for stop, stratum_bins in enumerate(zip(*histograms.values(), strict=True), 1):
        rows = [count + tally['rows'] for count, tally in zip(rows, stratum_bins, strict=True)]
        if min(rows) >= MIN_ROWS_PER_STRATUM:
            intervals.append((start, stop))
            start = stop
            rows = [0] * len(histograms)
    if intervals:
        intervals[-1] = (intervals[-1][0], len(next(iter(histograms.values()))))
    return intervals


def _precision_record(tally: Counter[str], lower: int, upper: int | None) -> dict:
    rows = tally['rows']
    return {
        **_bounds(lower, upper),
        'rows': rows,
        **{field: tally[field] for field in PRECISION_CLASSES},
        'pass_share': tally['precision_passes'] / rows if rows else None,
    }


def _coverage(histogram: list[Counter[str]], maxima: Counter[int], cutoff: int) -> dict:
    retained = sum(histogram[cutoff:], Counter())
    excluded = sum(histogram[:cutoff], Counter())
    retained_groups = sum(groups for index, groups in maxima.items() if index >= cutoff)
    coverage = {}
    for metric, denominator, numerator in (
        ('cells', retained['rows'] + excluded['rows'], retained['rows']),
        ('unweighted_support', retained['n_unweighted_sum'] + excluded['n_unweighted_sum'],
         retained['n_unweighted_sum']),
        ('denominator_groups', maxima.total(), retained_groups),
    ):
        coverage[metric] = {
            'published': denominator, 'retained': numerator,
            'retained_share': numerator / denominator if denominator else None,
        }
    coverage['count_pass_precision_fail'] = retained['rows'] - retained['precision_passes']
    coverage['count_fail_precision_pass'] = excluded['precision_passes']
    return coverage


def _summarize_family(tallies: Tallies, product_ids: list[str]) -> dict:
    keys = [(product_id, measure) for product_id in product_ids for measure in MEASURES]
    width = 1 + max((max(tallies.precision[key], default=-1) for key in keys), default=-1)
    histograms = {key: [tallies.precision[key].get(i, Counter()) for i in range(width)]
                  for key in keys}
    intervals = _merged_intervals(histograms)
    bands = []
    strata = {product_id: {} for product_id in product_ids}
    for (product_id, measure), histogram in histograms.items():
        strata[product_id][measure] = {
            'base_precision': [_precision_record(tally, i, i + 1)
                               for i, tally in enumerate(histogram)],
            'merged_precision': [],
            'coverage': None,
        }
    for lower, stop in intervals:
        upper = stop if stop < width else None
        passes = True
        for (product_id, measure), histogram in histograms.items():
            tally = sum(histogram[lower:stop], Counter())
            strata[product_id][measure]['merged_precision'].append(
                _precision_record(tally, lower, upper)
            )
            passes = passes and tally['precision_passes'] * PASS_DENOMINATOR >= (
                tally['rows'] * PASS_NUMERATOR
            )
        bands.append(dict(_bounds(lower, upper), band_passes=passes))

    cutoff = None
    for (lower, _), band in zip(reversed(intervals), reversed(bands), strict=True):
        if not band['band_passes']:
            break
        cutoff = lower
    if cutoff is None:
        status = 'highest_band_fails' if bands else 'insufficient_support'
        proposed_minimum = None
    else:
        for (product_id, measure), histogram in histograms.items():
            strata[product_id][measure]['coverage'] = _coverage(
                histogram, tallies.group_maxima[product_id, measure], cutoff,
            )
        status = 'proposed'
        proposed_minimum = 1 << cutoff
    return {
        'status': status, 'proposed_minimum': proposed_minimum,
        'merged_bands': bands, 'strata': strata,
    }


def measure(data_dir: Path, run_id: str, outputs_sha256: str) -> dict:
    bundle = open_bundle(data_dir, run_id, outputs_sha256)
    support_registry, target_registry = _registry_tables()
    tallies = Tallies()
    for support, targets in iter_partitions(bundle):
        _validate_support(support, support_registry)
        pooled = support.filter(_defined_pooled_cell())
        tallies.add_support(support, pooled)
        joined = _calibration_rows(pooled, targets, target_registry)
        tallies.add_precision(joined)
        del support, targets, pooled, joined

    products = _summarize_products(tallies, bundle.target_rows)
    family_products = defaultdict(list)
    for product in STRICT_PRODUCTS:
        family_products[product.family].append(product.product_id)
    families = {family: _summarize_family(tallies, ids) for family, ids in family_products.items()}
    all_proposed = all(family['status'] == 'proposed' for family in families.values())
    recheck_bundle(bundle)
    return {
        'schema_version': RESULT_SCHEMA_VERSION,
        'status': 'proposed' if all_proposed else 'no_minimum',
        'inputs': {
            'run_id': run_id, 'outputs_sha256': outputs_sha256,
            'files': {name: {key: entry[key] for key in ('size', 'sha256')}
                      for name, entry in bundle.files.items()},
        },
        'rule': {
            'max_relative_se': MAX_RELATIVE_SE, 'min_rows_per_stratum': MIN_ROWS_PER_STRATUM,
            'pass_numerator': PASS_NUMERATOR, 'pass_denominator': PASS_DENOMINATOR,
        },
        'products': products,
        'families': families,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        result = measure(args.data_dir, args.run, args.outputs_sha256)
        encoded = json.dumps(result, sort_keys=True, allow_nan=False)
    except Refused as error:
        print(f'ACS headline minimum count refused ({error})', file=sys.stderr)
        return 2
    except (OSError, ValueError, pl.exceptions.PolarsError):
        print('ACS headline minimum count refused (read)', file=sys.stderr)
        return 2
    print(encoded)
    return int(result['status'] != 'proposed')


if __name__ == '__main__':
    raise SystemExit(main())
