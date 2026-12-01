'''Read and reconcile the aggregate support counts from a pinned Stage 11 bundle.'''

import argparse
import hashlib
import json
import re
from bisect import bisect_left
from dataclasses import dataclass
from fractions import Fraction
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


LEVEL = 0.90
TOP_BAND = 10
MIN_BAND_CELLS = 50
BASE_PERIODS = LINK_MONTHS[:8]
FOLLOWUP_PERIODS = LINK_MONTHS[10:]
STRICT_GROUPS = sorted(key for key in GROUPS if key[2] == 'strict')


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _band(low, high, counts, *, merged=False):
    groups = {}
    for key in STRICT_GROUPS:
        base, recurring = counts[key]
        groups[':'.join(key)] = {
            'base_cells': base, 'recurring_cells': recurring, 'rate': _ratio(recurring, base)}
    band = {'low': low, 'high': high, 'groups': groups}
    if merged:
        level = Fraction(str(LEVEL))
        band['qualifies'] = all(recurring * level.denominator >= base * level.numerator
                                for base, recurring in counts.values())
    return band


def select_cutoff(cells: pl.DataFrame) -> dict:
    observed = (cells.filter(pl.col('base') > 0)
                .group_by(*GROUP_KEYS, pl.col('base').clip(upper_bound=TOP_BAND).alias('band'))
                .agg(pl.len(), (pl.col('followup') > 0).sum()))
    lookup = {(*group, band): (base, recurring)
              for *group, band, base, recurring in observed.iter_rows()}
    initial = []
    ranges = []
    low = 1
    accumulated = dict.fromkeys(STRICT_GROUPS, 0)
    for n in range(1, TOP_BAND + 1):
        counts = {key: lookup.get((*key, n), (0, 0)) for key in STRICT_GROUPS}
        initial.append(_band(n, None if n == TOP_BAND else n, counts))
        for key, (base, _) in counts.items():
            accumulated[key] += base
        if min(accumulated.values()) >= MIN_BAND_CELLS:
            ranges.append((low, n))
            low = n + 1
            accumulated = dict.fromkeys(STRICT_GROUPS, 0)
    result = {'cutoff': None, 'reason': None, 'initial_bands': initial, 'merged_bands': []}
    if not ranges:
        return dict(result, reason='insufficient_base_cells')
    # Include any undersized tail in the last closed band before testing recurrence.
    ranges[-1] = (ranges[-1][0], TOP_BAND)
    for low, high in ranges:
        counts = {}
        for key in STRICT_GROUPS:
            pairs = [lookup.get((*key, n), (0, 0)) for n in range(low, high + 1)]
            counts[key] = tuple(map(sum, zip(*pairs)))
        result['merged_bands'].append(_band(low, None if high == TOP_BAND else high,
                                            counts, merged=True))
    for band in reversed(result['merged_bands']):
        if not band['qualifies']:
            break
        result['cutoff'] = band['low']
    if result['cutoff'] is None:
        result['reason'] = 'top_band_below_level'
    return result


def _coverage(checked, matched, cutoff):
    coverage = {}
    for group, cells in checked.pooled.partition_by(GROUP_KEYS, as_dict=True).items():
        kept = cells.filter(pl.col('pooled') >= cutoff)
        total = int(cells['pooled'].cast(pl.Int128).sum())
        kept_count = int(kept['pooled'].cast(pl.Int128).sum())
        windows = None
        if group in STRICT_GROUPS:
            selected = kept.join(matched, on=CELL_KEYS, how='inner')
            base, followup = pl.col('base'), pl.col('followup')
            windows = {}
            for name, predicate in {
                'below_base': base < cutoff,
                'below_both': (base < cutoff) & (followup < cutoff),
                'present_both': (base > 0) & (followup > 0),
            }.items():
                count = selected.select(predicate.sum()).item()
                windows[name] = {'cells': count, 'fraction': _ratio(count, kept.height)}
        coverage[':'.join(group)] = {
            'scope': 'headline' if group in STRICT_GROUPS else 'descriptive',
            'total_cells': cells.height, 'kept_cells': kept.height,
            'cell_fraction': _ratio(kept.height, cells.height), 'total_count': total,
            'kept_count': kept_count, 'count_fraction': _ratio(kept_count, total),
            'matched_windows': windows}
    return coverage


def measure(checked: CheckedCounts) -> dict:
    count = pl.col('n_unweighted')
    period = pl.col('period')
    matched = checked.support.filter(pl.col('policy') == 'strict').group_by(CELL_KEYS).agg(
        count.filter(period.is_in(BASE_PERIODS)).sum().alias('base'),
        count.filter(period.is_in(FOLLOWUP_PERIODS)).sum().alias('followup'))
    result = select_cutoff(matched)
    cutoff = result['cutoff']
    return {
        **result, 'status': 'no_cutoff' if cutoff is None else 'cutoff',
        'inputs': {'run_id': checked.run_id, 'outputs_sha256': checked.outputs_sha256,
                   'file_sha256': checked.file_sha256},
        'rule': {'level': LEVEL, 'top_band': TOP_BAND, 'min_band_cells': MIN_BAND_CELLS,
                 'base_periods': list(BASE_PERIODS), 'followup_periods': list(FOLLOWUP_PERIODS)},
        'distributions': checked.distributions,
        'coverage': None if cutoff is None else _coverage(checked, matched, cutoff)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        result = measure(load_counts(args.data_dir, args.run, args.outputs_sha256))
        status = 0 if result['status'] == 'cutoff' else 1
        line = json.dumps(result, sort_keys=True, allow_nan=False)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, Refused) else 'unexpected_error'
        line = json.dumps({'status': 'refused', 'reason': reason}, sort_keys=True, allow_nan=False)
        status = 2
    print(line)
    return status


if __name__ == '__main__':
    raise SystemExit(main())
