'''Measure denominator group coverage in a pinned Stage 9 ACS bundle.'''

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import polars as pl

from embedding_data.acs_target_contract import PRODUCTS, Product
from scripts import measure_acs_headline_minimum_count as stage28

RESULT_SCHEMA_VERSION = 'acs-headline-eligibility-v1'
MEASURE = 'forward_share'
MAX_RELATIVE_SE = 0.30
COVERAGE_NUMERATOR = 9
COVERAGE_DENOMINATOR = 10
PRODUCT_SCOPES = {
    '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79':
        ('staffing_pattern', 'industry_occupation', 'observed'),
    '8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb':
        ('staffing_pattern', 'industry_occupation', 'canonical'),
    '62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48':
        ('area_mix', 'industry', 'observed'),
    'b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330':
        ('area_mix', 'industry', 'canonical'),
    'ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9':
        ('area_mix', 'occupation', 'observed'),
    '03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a':
        ('area_mix', 'occupation', 'canonical'),
}
GROUP_TOTALS = (
    'published_cells', 'published_support', 'retained_support',
    'undefined_se', 'zero_se', 'rse_above_limit',
)


def _selected_products() -> dict[str, Product]:
    registry = {product.product_id: product for product in PRODUCTS}
    selected = {}
    for product_id, scope in PRODUCT_SCOPES.items():
        product = registry.get(product_id)
        if product is None or (
            product.family, product.dimension, product.view, product.base_universe,
            product.evidence_policy, product.years,
        ) != (*scope, 'civilian_employed', 'strict', (2023, 2024)):
            raise stage28.Refused('product_scope')
        selected[product_id] = product
    return selected


def _partition_totals(selected: pl.DataFrame) -> pl.DataFrame:
    se = pl.col('se')
    relative_se = se / pl.col('value')
    qualifies = se.gt(0) & relative_se.le(MAX_RELATIVE_SE)
    groups = selected.group_by(*stage28.STRATUM_KEYS, 'unit_a_type', 'unit_a').agg(
        pl.len().alias('published_cells'),
        stage28._count_sum().alias('published_support'),
        pl.col('n_unweighted').cast(pl.Int128).filter(qualifies).sum().alias('retained_support'),
        qualifies.sum().alias('qualifying_alternatives'),
        se.is_null().sum().alias('undefined_se'),
        se.eq(0).sum().alias('zero_se'),
        relative_se.gt(MAX_RELATIVE_SE).sum().alias('rse_above_limit'),
    )
    return groups.group_by(*stage28.STRATUM_KEYS, 'qualifying_alternatives').agg(
        pl.len().alias('groups'), pl.col(GROUP_TOTALS).sum(),
    )


def _fraction(retained: int, published: int) -> float | None:
    return retained / published if published else None


def _retention(published: int, retained: int) -> dict:
    return {
        'published': published,
        'retained': retained,
        'retained_share': _fraction(retained, published),
    }


@dataclass
class ProductTally:
    histogram: Counter[int] = field(default_factory=Counter)
    counts: Counter[str] = field(default_factory=Counter)

    def summarize(self, product: Product) -> dict:
        histogram = [self.histogram[k] for k in range(max(self.histogram, default=0) + 1)]
        published_groups = sum(histogram)
        retained_groups = published_groups - histogram[0]
        groups_with_two = sum(histogram[2:])
        retained_cells = sum(k * groups for k, groups in self.histogram.items())
        return {
            **asdict(product),
            'years': list(product.years),
            'measure': MEASURE,
            'denominator_groups': _retention(published_groups, retained_groups),
            'histogram': histogram,
            'groups_with_two_or_more': {
                'count': groups_with_two, 'share': _fraction(groups_with_two, published_groups),
            },
            'cells': _retention(self.counts['published_cells'], retained_cells),
            'unweighted_support': _retention(
                self.counts['published_support'], self.counts['retained_support'],
            ),
            'precision': {
                'precision_passes': retained_cells,
                'undefined_se': self.counts['undefined_se'],
                'zero_se': self.counts['zero_se'],
                'rse_above_limit': self.counts['rse_above_limit'],
            },
            'meets_coverage': (
                published_groups > 0
                and COVERAGE_DENOMINATOR * retained_groups >= COVERAGE_NUMERATOR * published_groups
            ),
        }


def _check_report_counts(
    reported: dict[str, int], pooled_counts: Counter[str], target_counts: Counter[str],
) -> None:
    for product in PRODUCTS:
        product_id = product.product_id
        expected = reported[product_id]
        if pooled_counts[product_id] != expected:
            raise stage28.Refused('report_count')
        if product.view in stage28.TARGET_FILES and target_counts[product_id] != expected:
            raise stage28.Refused('report_count')


def measure(data_dir: Path, run_id: str, outputs_sha256: str) -> dict:
    bundle = stage28.open_bundle(data_dir, run_id, outputs_sha256)
    products = _selected_products()
    tallies = {product_id: ProductTally() for product_id in products}
    support_registry, target_registry = stage28._registry_tables()
    target_products = support_registry.filter(
        pl.col('component_year').eq(0) & pl.col('view').is_in(tuple(stage28.TARGET_FILES)),
    ).select(*stage28.PRODUCT_KEYS, 'product_id')
    pooled_counts: Counter[str] = Counter()
    target_counts: Counter[str] = Counter()
    for support, targets in stage28.iter_partitions(bundle):
        stage28._validate_support(support, support_registry)
        pooled = support.filter(stage28._defined_pooled_cell())
        joined = stage28._calibration_rows(pooled, targets, target_registry)
        pooled_counts.update(dict(pooled.group_by('product_id').len().iter_rows()))
        physical_counts = (
            targets.group_by(stage28.PRODUCT_KEYS).len()
            .join(target_products, on=stage28.PRODUCT_KEYS, validate='m:1')
            .select('product_id', 'len')
        )
        target_counts.update(dict(physical_counts.iter_rows()))
        selected = joined.filter(
            pl.col('product_id').is_in(tuple(products)) & pl.col('measure').eq(MEASURE),
        )
        # Each partition contains complete typed groups. The join keys make each
        # row within a group a distinct typed alternative.
        for entry in _partition_totals(selected).iter_rows(named=True):
            tally = tallies[entry['product_id']]
            tally.histogram[entry['qualifying_alternatives']] += entry['groups']
            tally.counts.update({name: entry[name] for name in GROUP_TOTALS})
        del support, targets, pooled, joined, selected
    _check_report_counts(bundle.target_rows, pooled_counts, target_counts)
    stage28.recheck_bundle(bundle)
    return {
        'schema_version': RESULT_SCHEMA_VERSION,
        'inputs': {
            'run_id': run_id,
            'outputs_sha256': outputs_sha256,
            'files': {name: {key: entry[key] for key in ('size', 'sha256')}
                      for name, entry in bundle.files.items()},
        },
        'rule': {
            'max_relative_se': MAX_RELATIVE_SE,
            'coverage_numerator': COVERAGE_NUMERATOR,
            'coverage_denominator': COVERAGE_DENOMINATOR,
        },
        'products': {
            product_id: tallies[product_id].summarize(product)
            for product_id, product in products.items()
        },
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
    except stage28.Refused as error:
        print(f'ACS headline eligibility refused ({error})', file=sys.stderr)
        return 2
    except (OSError, ValueError, pl.exceptions.PolarsError):
        print('ACS headline eligibility refused (read)', file=sys.stderr)
        return 2
    print(encoded)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
