# Coverage of a secondary ACS migration panel

## Owner decision

On 2026-11-30 the owner adopted the direct precision screen for a restricted
secondary panel of strict observed 2024 domestic migration flows in Stage 9 r5.
Apply it within each worker universe (`civilian_employed` and
`private_wage_salary`) to each measure (`annual_average_total` and
`forward_share`). A published cell qualifies when its replicate standard error
is positive and `se / value ≤ 0.30` at stored precision. Each retained share
uses its original published denominator.

An origin is covered when at least one destination qualifies. Results describe
only the retained flows within those origins. The count floor of 32 was the
comparison rule. The nationwide migration headline remains deferred under V9,
and scoring requires a separate O20 protocol section.
[Stage 28 headline decision](../naics-evaluation-data-stage-28-findings.md#1-decision) ·
[Evaluation protocol](../evaluation-protocol.md#rules-for-every-family)

## Measured coverage

The direct precision screen retained forward shares for **897 of 1,004**
published origins in the civilian-employed universe and **820 of 1,004** in the
private-wage-and-salary universe. It retained **6.20%** and **6.03%** of their
published origin–destination shares.

Each percentage uses the published total for that universe and measure.
There are 1,004 published origins in each stratum. Each civilian-employed
measure has 31,652 cells and 118,442 contributing records. Each private-wage
measure has 27,027 cells and 92,005 contributing records.

| Universe | Measure | Screen | Origins retained | Cells retained | Unweighted support retained |
| --- | --- | --- | ---: | ---: | ---: |
| Civilian employed | Annual average total | Count ≥32 | 408 (40.64%) | 770 (2.43%) | 35,130 (29.66%) |
| Civilian employed | Annual average total | Direct precision | 718 (71.51%) | 1,720 (5.43%) | 49,734 (41.99%) |
| Civilian employed | Forward share | Count ≥32 | 408 (40.64%) | 770 (2.43%) | 35,130 (29.66%) |
| Civilian employed | Forward share | Direct precision | 897 (89.34%) | 1,964 (6.20%) | 55,825 (47.13%) |
| Private wage and salary | Annual average total | Count ≥32 | 219 (21.81%) | 397 (1.47%) | 17,249 (18.75%) |
| Private wage and salary | Annual average total | Direct precision | 556 (55.38%) | 1,300 (4.81%) | 31,224 (33.94%) |
| Private wage and salary | Forward share | Count ≥32 | 219 (21.81%) | 397 (1.47%) | 17,249 (18.75%) |
| Private wage and salary | Forward share | Direct precision | 820 (81.67%) | 1,630 (6.03%) | 38,199 (41.52%) |

## Comparison fixed before the measurement

Use the published strict observed 2024 migration flows for the civilian-employed
and private-wage-and-salary universes. Compare a count of at least 32 with a
positive replicate standard error no greater than 30% of the published estimate.
Apply each screen independently to both `annual_average_total` and
`forward_share`. A null or zero standard error fails the precision screen.
Use the published estimates and their original denominators throughout.

For each universe and measure, report the number of retained cells, distinct
typed origin PUMAs with at least one retained destination, and the sum of
`n_unweighted` over retained cells. The reference set is every published cell
in that stratum. The universes overlap and the two measures describe the same
moves, so report each stratum separately. These counts measure the reach of
the two rules. The owner chose the eligibility rule after reviewing the results.

## Verification

The comparison and query were committed at `9719156` before the first read.
Two runs returned byte-identical sorted CSV with SHA-256
`add197436e39b8c4e5362d78400a4f2d13d5fb0341446ae4dd31213ecc0c7113`.
They took 2.08 s and 1.87 s including authentication, with maximum resident set
sizes of 707,919,872 and 707,706,880 bytes.

A separate PyArrow read matched all 117,358 published statistics one-to-one
to their defined pooled support rows and checked each count and standard-error
status. Using Python sets to count typed origins reproduced all 36 totals for
the published cells and both screens. The four strata also matched the
published count-floor coverage and cell-level disagreements in the
[Stage 28 coverage table](../naics-evaluation-data-stage-28-findings.md#55-coverage-at-a-floor-of-32).
The replicate standard errors reflect sampling uncertainty conditional on the
published products. Classification uncertainty and the representativeness of the
retained destinations would each require separate evidence.

## Reproduce the comparison

Run from the repository root at comparison commit `9719156`, or on the
adoption branch with the same Stage 28 reader. The command extracts the
measured query from that commit and passes the production data directory as
its sole argument. The locked reader verifies the detached inventory, member
hashes, schemas, run identity and registered product roster.

```bash
set -o pipefail
git show 9719156:specs/findings/acs-migration-secondary-panel.md |
  sed -n '/^```python$/,/^```$/{ /^```/d; p; }' |
  POLARS_MAX_THREADS=2 uv run --offline --locked python - /Users/lowell/Projects/embedding-data/data
```

```python
import sys
from pathlib import Path

import polars as pl

from scripts import measure_acs_headline_minimum_count as stage28

bundle = stage28.open_bundle(
    Path(sys.argv[1]), 'stage9_acs_targets_20261126_r5',
    '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26',
)
published = pl.scan_parquet(bundle.directory / stage28.TARGET_FILES['observed'])
origin = pl.struct('unit_a_type', 'unit_a')
count = pl.col('n_unweighted')
se = pl.col('se')
screens = {
    'published': pl.lit(True),
    'count_32': count >= 32,
    'direct_precision': (se > 0) & (se / pl.col('value') <= stage28.MAX_RELATIVE_SE),
}
results = []
for product in stage28.STRICT_PRODUCTS:
    if product.family != 'migration_flow' or product.view != 'observed':
        continue
    scope = stage28._product_scope(product)
    scope.pop('view')  # The physical target file supplies its view.
    cells = published.filter(**scope).collect(engine='streaming')
    assert cells.height == bundle.target_rows[product.product_id]
    stage28._validate_target_fields(cells)
    for screen, eligible in screens.items():
        coverage = cells.filter(eligible).group_by('measure').agg(
            pl.len().alias('cells'), origin.n_unique().alias('origins'),
            count.sum().alias('unweighted_support'),
        ).with_columns(
            pl.lit(product.base_universe).alias('universe'), pl.lit(screen).alias('screen'),
        )
        results.append(coverage)
stage28.recheck_bundle(bundle)
table = pl.concat(results).sort('universe', 'measure', 'screen')
assert table.height == 12  # Two universes, two measures, three views of coverage.
print(table.write_csv(), end='')
```
