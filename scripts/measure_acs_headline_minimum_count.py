'''Measure headline count floors from a pinned, published Stage 9 ACS bundle.'''

import json
import os
import re
import stat
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import polars as pl

from embedding_data.acs_mapping_inputs import _read_json, require_detached
from embedding_data.acs_mapping_io import safe_path
from embedding_data.acs_target_contract import (
    PRODUCTS,
    SCHEMA_VERSION,
    STAT_KEY_COLUMNS,
    SUPPORT_SCHEMA,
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
