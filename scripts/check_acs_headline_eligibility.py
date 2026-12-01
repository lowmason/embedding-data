'''Independently check a headline eligibility receipt against the two native target tables.'''

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from embedding_data.acs_mapping_inputs import _read_json
from embedding_data.acs_target_contract import MEASURES, PRODUCTS, Product
from scripts.measure_acs_headline_minimum_count import (
    TARGET_FILES,
    Bundle,
    Refused,
    open_bundle,
    recheck_bundle,
)

BATCH_SIZE = 65_536
MEASURE = 'forward_share'
RULE = {'max_relative_se': 0.30, 'coverage_numerator': 9, 'coverage_denominator': 10}
SCOPE_COLUMNS = ['source', 'family', 'sample_set', 'vintage', 'universe']
ENDPOINTS = ['unit_a_type', 'unit_a', 'unit_b_type', 'unit_b']
CELL_COLUMNS = [*ENDPOINTS, 'value', 'se', 'se_method', 'n_unweighted', 'flags']
R5_RUN = 'stage9_acs_targets_20261126_r5'
R5_PIN = '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26'

# Stage 28 sections 5.1 and 5.4: cells, support, passes, undefined SE, zero SE, above limit.
REFERENCES = {
    ('staffing_pattern', 'industry_occupation', 'observed'): (
        '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79',
        (48_345, 2_547_252, 11_399, 0, 0, 36_946),
    ),
    ('staffing_pattern', 'industry_occupation', 'canonical'): (
        '8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb',
        (418, 24_641, 79, 0, 0, 339),
    ),
    ('area_mix', 'industry', 'observed'): (
        '62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48',
        (161_478, 1_974_424, 22_207, 0, 0, 139_271),
    ),
    ('area_mix', 'industry', 'canonical'): (
        'b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330',
        (3_704, 22_579, 667, 0, 26, 3_011),
    ),
    ('area_mix', 'occupation', 'observed'): (
        'ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9',
        (276_514, 1_974_424, 24_999, 0, 0, 251_515),
    ),
    ('area_mix', 'occupation', 'canonical'): (
        '03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a',
        (195_955, 1_272_830, 15_594, 0, 0, 180_361),
    ),
}
PRECISION = ('precision_passes', 'undefined_se', 'zero_se', 'rse_above_limit')


class Mismatch(ValueError):
    '''A fixed, aggregate diagnostic for a readable receipt that failed comparison.'''


def _selected_products() -> dict[str, Product]:
    selected = {}
    for product in PRODUCTS:
        scope = (product.family, product.dimension, product.view)
        if (scope in REFERENCES and product.base_universe == 'civilian_employed'
                and product.evidence_policy == 'strict' and product.years == (2023, 2024)):
            if product.product_id != REFERENCES[scope][0]:
                raise Refused('product_scope')
            selected[product.product_id] = product
    if len(selected) != len(REFERENCES):
        raise Refused('product_scope')
    return selected


def _classify(cell: dict) -> str:
    value, se, method = cell['value'], cell['se'], cell['se_method']
    if (value is None or not math.isfinite(value) or value <= 0
            or cell['n_unweighted'] is None or cell['n_unweighted'] < 1
            or 'size_gate_pending' not in (cell['flags'] or ())
            or any(not (cell[key] or '').strip() for key in ENDPOINTS)):
        raise Refused('target_fields')
    if se is None and method == 'none':
        return 'undefined_se'
    if se is None or not math.isfinite(se) or se < 0 or method != 'replicate':
        raise Refused('target_fields')
    if se == 0:
        return 'zero_se'
    if se / value > RULE['max_relative_se']:
        return 'rse_above_limit'
    return 'precision_passes'


def _retention(published: int, retained: int) -> dict:
    return {'published': published, 'retained': retained,
            'retained_share': retained / published if published else None}


type Endpoint = tuple[str, str]


@dataclass
class GroupAlternatives:
    published: set[Endpoint] = field(default_factory=set)
    qualifying: set[Endpoint] = field(default_factory=set)


@dataclass
class TargetCounts:
    alternatives: defaultdict[Endpoint, GroupAlternatives] = field(
        default_factory=lambda: defaultdict(GroupAlternatives),
    )
    precision: Counter[str] = field(default_factory=Counter)
    support: int = 0
    retained_support: int = 0

    def add(self, cell: dict) -> None:
        group = (cell['unit_a_type'], cell['unit_a'])
        alternatives = self.alternatives[group]
        alternative = (cell['unit_b_type'], cell['unit_b'])
        if alternative in alternatives.published:
            raise Refused('duplicate_target')
        alternatives.published.add(alternative)
        outcome = _classify(cell)
        self.precision[outcome] += 1
        self.support += cell['n_unweighted']
        if outcome == 'precision_passes':
            alternatives.qualifying.add(alternative)
            self.retained_support += cell['n_unweighted']

    def summarize(self, product: Product) -> dict:
        sizes = [len(choices.qualifying) for choices in self.alternatives.values()]
        frequencies = Counter(sizes)
        histogram = [frequencies[k] for k in range(max(frequencies, default=0) + 1)]
        groups = len(sizes)
        covered = sum(k > 0 for k in sizes)
        multiple = sum(k >= 2 for k in sizes)
        passes = self.precision['precision_passes']
        if (sum(histogram) != groups or sum(histogram[1:]) != covered
                or sum(histogram[2:]) != multiple
                or sum(k * n for k, n in enumerate(histogram)) != passes):
            raise Refused('histogram_totals')
        return {
            **asdict(product), 'years': list(product.years), 'measure': MEASURE,
            'denominator_groups': _retention(groups, covered),
            'histogram': histogram,
            'groups_with_two_or_more': {'count': multiple, 'share': multiple / groups
                                        if groups else None},
            'cells': _retention(self.precision.total(), passes),
            'unweighted_support': _retention(self.support, self.retained_support),
            'precision': {outcome: self.precision[outcome] for outcome in PRECISION},
            'meets_coverage': groups > 0 and (
                covered * RULE['coverage_denominator'] >= groups * RULE['coverage_numerator']
            ),
        }


def _scan_targets(bundle: Bundle, selected: dict[str, Product]) -> dict:
    counts = {pid: TargetCounts() for pid in selected}
    target_rows: Counter[str] = Counter()
    for view, filename in TARGET_FILES.items():
        native = {
            ('acs', p.family, p.sample_set, p.vintage, f'{p.base_universe}:{p.evidence_policy}'): p
            for p in PRODUCTS if p.view == view
        }
        with pq.ParquetFile(bundle.directory / filename) as parquet:
            if parquet.metadata.num_rows != bundle.files[filename]['rows']:
                raise Refused('target_rows')
            for batch in parquet.iter_batches(
                batch_size=BATCH_SIZE, columns=[*SCOPE_COLUMNS, 'measure', *CELL_COLUMNS],
            ):
                measures = batch.column('measure').unique().to_pylist()
                if any(measure not in MEASURES for measure in measures):
                    raise Refused('target_measure')
                scopes = pa.Table.from_batches([batch.select(SCOPE_COLUMNS)]).group_by(
                    SCOPE_COLUMNS, use_threads=False,
                ).aggregate([([], 'count_all')])
                for row in scopes.to_pylist():
                    key = tuple(row[column] for column in SCOPE_COLUMNS)
                    if key not in native:
                        raise Refused('target_scope')
                    product_id = native[key].product_id
                    target_rows[product_id] += row['count_all']
                    if product_id in selected:
                        mask = pc.field('measure') == MEASURE
                        for column in SCOPE_COLUMNS:
                            mask = mask & (pc.field(column) == row[column])
                        for cell in batch.filter(mask).select(CELL_COLUMNS).to_pylist():
                            counts[product_id].add(cell)
                del batch
        if any(target_rows[p.product_id] != bundle.target_rows[p.product_id]
               for p in native.values()):
            raise Refused('target_rows')
    return {pid: counts[pid].summarize(product) for pid, product in selected.items()}


def _check_published_counts(run_id: str, pin: str, products: dict) -> None:
    if (run_id, pin) != (R5_RUN, R5_PIN):
        return
    for product_id, expected in REFERENCES.values():
        row = products[product_id]
        actual = (row['cells']['published'], row['unweighted_support']['published'],
                  *(row['precision'][field] for field in PRECISION))
        if actual != expected:
            raise Mismatch('published_reference')


def _compare_fields(actual: dict, expected: dict, diagnostic: str) -> None:
    if not isinstance(actual, dict) or actual.keys() != expected.keys():
        raise Mismatch(diagnostic)
    for key, value in expected.items():
        # JSON encodings distinguish Booleans from integer counts even at arbitrary depth.
        if json.dumps(actual[key], sort_keys=True) != json.dumps(value, sort_keys=True):
            raise Mismatch(key)


def check(data_dir: Path, run_id: str, outputs_sha256: str, receipt: dict) -> None:
    try:
        if not isinstance(receipt, dict):
            raise ValueError
        json.dumps(receipt, allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        raise Refused('receipt') from None

    bundle = open_bundle(data_dir, run_id, outputs_sha256)
    products = _scan_targets(bundle, _selected_products())
    recheck_bundle(bundle)
    _check_published_counts(run_id, outputs_sha256, products)
    header = {
        'schema_version': 'acs-headline-eligibility-v1',
        'inputs': {'run_id': run_id, 'outputs_sha256': outputs_sha256,
                   'files': {name: {'size': record['size'], 'sha256': record['sha256']}
                             for name, record in bundle.files.items()}},
        'rule': RULE,
    }
    _compare_fields({k: v for k, v in receipt.items() if k != 'products'}, header, 'receipt_keys')
    rows = receipt.get('products')
    if not isinstance(rows, dict) or rows.keys() != products.keys():
        raise Mismatch('products')
    for pid, expected in products.items():
        _compare_fields(rows[pid], expected, 'product_fields')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--outputs-sha256', required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        try:
            receipt = _read_json(args.receipt)
        except (OSError, ValueError, RecursionError):
            raise Refused('receipt') from None
        check(args.data_dir, args.run, args.outputs_sha256, receipt)
    except Mismatch as error:
        print(f'ACS headline eligibility mismatch ({error})', file=sys.stderr)
        return 1
    except Refused as error:
        print(f'ACS headline eligibility refused ({error})', file=sys.stderr)
        return 2
    except (OSError, ValueError, pa.ArrowException):
        print('ACS headline eligibility refused (read)', file=sys.stderr)
        return 2
    print(json.dumps({'equal': True, 'products': len(REFERENCES)}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
