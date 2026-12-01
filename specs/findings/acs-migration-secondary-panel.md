# Coverage of a secondary ACS migration panel

On 2026-11-30 the owner approved designing a secondary panel for domestic
migration whose results describe only the origins it covers. A nationwide
migration headline stays deferred. The owner approved comparing two existing
eligibility rules on the pinned Stage 9 aggregates before choosing a panel rule.
The [Stage 28 finding](../naics-evaluation-data-stage-28-findings.md#1-decision)
records the count proposal and the four product-by-measure strata.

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
the two rules. Adopting a migration rule for O20 is a subsequent decision.

## Reproduce the comparison

Run the Python block below from the Stage 28 checkout or a descendant, using
the repository's locked environment. Pass the production data directory as
the sole argument. The Stage 28 reader verifies the detached inventory,
member hashes, schemas, run identity and registered product roster.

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
