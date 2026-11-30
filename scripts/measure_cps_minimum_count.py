'''Read and reconcile the aggregate support counts from a pinned Stage 11 bundle.'''

import hashlib
import json
import re
from bisect import bisect_left
from dataclasses import dataclass
from pathlib import Path

import polars as pl

REPORT = 'report.json'
SUPPORT = 'cps_flow_support.parquet'
GROUP_KEYS = ['product', 'dimension', 'policy']
CELL_KEYS = [*GROUP_KEYS, 'unit_a', 'unit_b']
PERIOD_KEYS = [*CELL_KEYS, 'period']
CONTRACTS = {'bundle': 'cps-job-flows-v1', 'references': 'cps-job-flows-references-v1',
             'targets': 'targets-v1'}
POLICIES = {'monthly_ee': ('strict', 'sensitivity'), 'monthly_ue': ('strict', 'sensitivity'),
            'asec_retro': ('sensitivity',)}
# The 18 one-month link months that divide the monthly totals. October 2025 is absent.
LINK_MONTHS = (
    '2025-01>2025-02', '2025-02>2025-03', '2025-03>2025-04', '2025-04>2025-05',
    '2025-05>2025-06', '2025-06>2025-07', '2025-07>2025-08', '2025-08>2025-09',
    '2025-11>2025-12', '2025-12>2026-01', '2026-01>2026-02', '2026-02>2026-03',
    '2026-03>2026-04', '2026-04>2026-05', '2026-05>2026-06', '2026-06>2026-07',
    '2026-07>2026-08', '2026-08>2026-09')
ASEC_PERIODS = ('asec-2025', 'asec-2026')
SUPPORT_SCHEMA = {
    'product': pl.String, 'dimension': pl.String, 'policy': pl.String, 'kind': pl.String,
    'unit_a': pl.String, 'unit_b': pl.String, 'period': pl.String,
    'n_unweighted': pl.UInt64, 'mass': pl.Float64, 'reason': pl.String,
    'replicates': pl.List(pl.UInt16),
}
GROUPS = {(product, dimension, policy) for product, policies in POLICIES.items()
          for dimension in ('industry', 'occupation') for policy in policies}


class Refused(ValueError):
    '''The pinned evidence failed a named input or reconciliation check.'''


@dataclass(frozen=True)
class CheckedCounts:
    run_id: str
    outputs_sha256: str
    file_sha256: dict[str, str]
    support: pl.DataFrame
    pooled: pl.DataFrame
    distributions: dict[str, dict]


def _bundle_bytes(root, run_id, name):
    path = root
    for part in ('derived', 'cps', 'job-flows', run_id, name):
        path = path / part
        if path.is_symlink():
            raise Refused('authenticity')
    if not path.is_file():
        raise Refused('authenticity')
    return path.read_bytes()


def _json_object(data, reason):
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        raise Refused(reason) from None
    if not isinstance(value, dict):
        raise Refused(reason)
    return value


def _authenticate(root, run_id, pin):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', run_id) or not re.fullmatch(
            r'[0-9a-f]{64}', pin):
        raise Refused('authenticity')
    payloads = {}
    hashes = {}
    try:
        raw = _bundle_bytes(root, run_id, 'outputs.json')
        if hashlib.sha256(raw).hexdigest() != pin:
            raise Refused('authenticity')
        inventory = _json_object(raw, 'authenticity')
        for name in (REPORT, SUPPORT):
            record = inventory.get(name)
            if not isinstance(record, dict) or type(record.get('size')) is not int:
                raise Refused('authenticity')
            data = _bundle_bytes(root, run_id, name)
            digest = hashlib.sha256(data).hexdigest()
            if digest != record.get('sha256') or len(data) != record['size']:
                raise Refused('authenticity')
            payloads[name] = data
            hashes[name] = digest
    except OSError:
        raise Refused('authenticity') from None
    return payloads, hashes


def _support_cells(data):
    try:
        if list(pl.read_parquet_schema(data).items()) != list(SUPPORT_SCHEMA.items()):
            raise Refused('support_schema')
        cells = (pl.read_parquet(data, columns=[*PERIOD_KEYS, 'kind', 'n_unweighted'])
                 .filter(pl.col('kind') == 'cell').select(*PERIOD_KEYS, 'n_unweighted'))
    except pl.exceptions.PolarsError:
        raise Refused('support_schema') from None
    if any(cells.null_count().row(0)) or cells.select(PERIOD_KEYS).is_duplicated().any():
        raise Refused('support_cells')
    for product, dimension, policy, period in cells.select(*GROUP_KEYS, 'period').unique().rows():
        periods = ASEC_PERIODS if product == 'asec_retro' else LINK_MONTHS
        if (product, dimension, policy) not in GROUPS or period not in periods:
            raise Refused('support_cells')
    return cells


def _distribution(group):
    counts = group['pooled'].sort().to_list()
    cells = len(counts)
    result = {'cells': cells, 'min': counts[0], 'max': counts[-1]}
    for percent in (10, 25, 50, 75, 90):
        rank = (percent * cells + 99) // 100
        result[f'p{percent}'] = counts[rank - 1]
    result['at_least'] = {str(n): cells - bisect_left(counts, n)
                          for n in (1, 2, 5, 10, 20, 30, 50, 100)}
    return result


def load_counts(data_dir: Path, run_id: str, outputs_sha256: str) -> CheckedCounts:
    payloads, hashes = _authenticate(data_dir, run_id, outputs_sha256)
    report = _json_object(payloads[REPORT], 'report_contract')
    if (report.get('run_id') != run_id or report.get('schema_version') != CONTRACTS['bundle']
            or report.get('contracts') != CONTRACTS):
        raise Refused('report_contract')
    support = _support_cells(payloads[SUPPORT])
    # Accumulate in a wider integer so an unrepresentable pooled count cannot wrap to zero.
    try:
        pooled = support.group_by(CELL_KEYS).agg(
            pl.col('n_unweighted').cast(pl.Int128).sum().cast(pl.UInt64).alias('pooled'))
    except pl.exceptions.InvalidOperationError:
        raise Refused('support_cells') from None
    distributions = {':'.join(key): _distribution(group)
                     for key, group in pooled.partition_by(GROUP_KEYS, as_dict=True).items()}
    # JSON representation distinguishes integer leaves from equal-valued floats and booleans.
    if (distributions.keys() != {':'.join(key) for key in GROUPS}
            or json.dumps(distributions, sort_keys=True)
            != json.dumps(report.get('n_unweighted_distribution'), sort_keys=True)):
        raise Refused('distribution_mismatch')
    return CheckedCounts(run_id, outputs_sha256, hashes, support, pooled, distributions)
