# ACS headline minimum count

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 28

**Status: COMPLETE (2026-12-01).** The owner approved the count calibration on
2026-11-30, then approved the six-product follow-up and amendments to the
Stage 28 exit and protocol prerequisite. Plan 28 records the final decisions
for all four r5 families. [Stage 28 decision](../naics-evaluation-data-stage-28-findings.md#1-decision) · [Plan 28 handoff](../plans/completed/28-acs-headline-minimum-count.md#handoff-to-later-stages)

## Intent

An ACS estimate with thin sample support can give a noisy target undue influence
in a headline evaluation. The original calibration tested whether the sampling
precision of published Stage 9 estimates supported a minimum contributor count
for each ACS family. A count band that usually meets the chosen precision
criterion supplies evidence for a floor. Coverage shows what the floor costs
in cells, sampled support, and denominator groups. R7.3 and V9 use the owner's
decision on headline use for each scope.
[Source specification](../embedding-evaluation-data-spec.md)
· [Stage 28 roadmap](../naics-evaluation-data-roadmap.md)

## Approaches

- **Calibrate to sampling precision.** Use the replicate standard errors
  already published with the estimates. Preset a relative standard error
  criterion, measure it by count band, and turn the result into a floor on the
  published count. This works for the pooled products and for strict migration's
  single year. It adds two aggregate target files to the roadmap inputs.
- **Set a floor from retained support.** Choose the largest count cutoff that
  retains a preset share of unweighted support in every headline product.
  The two roadmap inputs suffice. The rule quantifies support and cell
  coverage. Its result depends on where the support is concentrated.

The owner chose precision calibration on 2026-11-30. The 30% relative standard
error limit, 90% pass rate, and treatment of missing or zero standard errors
were proposed with that approach. The Census Bureau's ACS quality metrics
use the ratio of standard error to estimate, called the coefficient of
variation. The numeric criteria here are specific to this evaluation.
[Census quality metrics](https://www.census.gov/programs-surveys/acs/methodology/sample-size-and-data-quality/quality-standards-metrics-definitions.html)
· [Stage 19 precision-based precedent](acs-wage-minimum-earners.md)

## Scope and published count

For the count calibration, consider products with `evidence_policy = strict`
and view `observed` or `canonical`. Include both declared universes and
both published measures, `annual_average_total` and `forward_share`.
Each product and measure forms its own calibration stratum, even if it has
zero rows. Any proposed family minimum applies across its calibration strata.
The selected product roster is as follows. [ACS target specification](../acs-targets.md)
· [Stage 9 product registry](../../src/embedding_data/acs_target_contract.py)

| Family | Strict products | Declared period |
| --- | ---: | --- |
| `staffing_pattern` | 4 | 2023–2024 |
| `area_mix` | 8, across industry and occupation | 2023–2024 |
| `commuting_flow` | 2 | 2023–2024 |
| `migration_flow` | 2 | 2024 |

Use the published `n_unweighted`, which counts contributing source records
with their observed multiplicity. For two-year products it sums the annual
counts. The pool divisor applies to the weighted estimate. For 2024-only
migration the published count comes from 2024. The pooled support record
(`component_year = 0`, `record_kind = cell`, `point_status = defined`)
represents a published point estimate for either period.

The annual components describe each published cell's support across years.
Include zero-person component rows in the annual diagnostics and honor
Stage 26's ruling that those rows carry `size_gate_pending`. Keep
denominator-status rows as diagnostics. Use only the defined pooled cell
rows for the count gate and its coverage denominator. Include sensitivity
and population-allocated products in the support distributions for all 50 r5
products. Their evidence and allocation are diagnostic for this decision.
An allocated row's count is positive-factor input support and can include a
source record also counted in another area.
[Stage 26 handoff](../plans/completed/25-acs-targets-sampled-reconciliation.md)
· [ACS support specification](../acs-targets.md#support-and-undefined-estimates)

## Pinned inputs

Read `derived/acs/targets/stage9_acs_targets_20261126_r5/` under the
explicit production data root. The external SHA-256 of `outputs.json` is
`674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`.
Check the detached pin before parsing the inventory. Authenticate each of
these files against its size and SHA-256 in that inventory before reading
its contents. Check the run ID and product roster in the report.
[Stage 9 finding](../findings/naics-evaluation-data-stage-9-findings.md)
· [Stage 26 sampled reconciliation](../findings/stage-26-acs-targets-sampled-reconciliation.md)

| File | Purpose |
| --- | --- |
| `report.json` | Product definitions, expected published row counts, and support summaries |
| `target_support.parquet` | Count distributions, published-cell keys, component support, and coverage |
| `targets_observed.parquet` | Published estimates and standard errors for strict observed products |
| `targets_canonical.parquet` | Published estimates and standard errors for strict canonical products |

Use the table name to attach the view to its published rows. Match those
rows to the defined pooled support on Stage 9's `STAT_KEY_COLUMNS`.
The support row supplies `product_id`. The join is one-to-one within the
calibration scope, including unmatched-row checks in both directions.
The two sources must agree on `n_unweighted` and on whether the replicate
SE is defined. The defined pooled support row totals per product must match
`report.json` across all 50 products. Refuse inconsistent keys, counts,
statuses, or product metadata before reporting a floor.
[Stage 9 statistic key and reconciliation](../../src/embedding_data/acs_target_contract.py)

## Rule

### Precision of a published row

A row meets the criterion when its published replicate standard error `se`
is positive and `se / value ≤ 0.30`. Apply the comparison to the stored
positive estimate and SE, using full precision. Keep undefined and zero SEs
in the band's denominator and count them as failures with distinct reasons.
For example, a single sampled worker can supply the entire numerator and
denominator of a share. Every defined replicate share is then 100%, even
though the source support is thin. Record defined positive SEs above 30%
as a separate reason. Malformed point or SE fields are input errors.
[Stage 9 point estimates and replicate SEs](../acs-targets.md#point-estimates-and-replicate-ses)
· [Census PUMS accuracy guidance](https://www2.census.gov/programs-surveys/acs/tech_docs/pums/accuracy/2024AccuracyPUMS.pdf#page=13)

### Count bands and the family minimum

Use powers-of-two base bins `[1, 2), [2, 4), [4, 8), …` through the
largest observed count in the family. All bounds are integer counts.
A published row in the calibration population has `n_unweighted ≥ 1`.

1. For each family, form count bands shared by all its calibration strata.
   Start at 1 and accumulate consecutive base bins until every stratum
   contributes at least 50 rows, then close the band. Repeat with the
   remaining bins. Merge any final incomplete band into the preceding
   complete band. Write the highest band as open-ended. If the family
   has no complete band, report insufficient support.
2. A band passes when at least 90% of rows meet the precision criterion in
   **each** calibration stratum. Compare exact integer tallies
   (`10 × passes ≥ 9 × rows`). In particular, a large product or a measure
   with more precise values cannot compensate for a stratum below 90%.
3. The family minimum is the lower bound of the lowest passing band for
   which every higher band also passes. A minimum of 1 is valid. If there
   is no complete band or the highest band fails, report that the
   prespecified rule supports no minimum for that family and return
   the decision to the owner before changing the rule.

For a family with an adopted minimum, an eligible published cell meets the
headline count gate when `n_unweighted ≥ minimum`. Read the count from
the published row and the minimum from the Stage 28 decision record. Apply
the floor to the estimates as published, using the original share denominators.
Calibration describes a band's observed sampling precision. Individual rows
can clear the count gate and still miss the precision criterion. Report
that discordance in both directions. The replicate SE measures sampling
uncertainty conditional on the Stage 9 product and its construction.

## Measurement and decision record

For the count calibration, build one offline measurement script with focused
synthetic tests outside the frozen Stage 9 software list. Accept the data root,
selected run ID, and external pin as explicit inputs. Project the required Parquet columns and
use bounded joins and aggregations so the measurement can handle the full
r5 support table. The four authenticated files and inventory are the
measurement inputs. Read them in place and keep all results at the
aggregate level, under R8.1 and R8.4. Preserve the published bundle and
its `size_gate_pending` flags. Record the approved rule in version control
before the first real run. Design reconnaissance covered the schemas,
inventory, product roster, and previously published aggregate row totals.
The proposed criteria precede any inspection of per-cell estimates or
standard errors and any calculation of coverage by cutoff. Plan 28 specifies
the script name, exact aggregate JSON layout, and projection and partitioning
strategy.

Publish the decision in
`specs/naics-evaluation-data-stage-28-findings.md`, following the V9 ITA
decision format. Include these results from the real-data measurement.

- Run and file identities, rule commit, exact command, elapsed wall time,
  and maximum resident set size for the full measurement, including input
  authentication. Keep timing and memory figures separate from the
  deterministic measurement output.
- Count distributions by product and measure for the defined pooled cells
  of all 50 products. Report row totals, unweighted support totals,
  bounds, and counts by base bin. Report annual component counts and
  zero-person rows separately from the published-cell distributions.
- Per-stratum precision curves under the stated base and merged bands,
  including rows, precision passes, and the three failure reasons. Record
  the proposed and adopted minimum for each family, or its specific
  reason for having no minimum under the rule.
- For each headline stratum with a minimum, report published and retained
  cells, summed unweighted support, and denominator groups, with their
  retained shares. Within a product and measure, a denominator group is a
  distinct `(unit_a_type, unit_a)` and is retained if any of its cells
  passes the count gate. Also report the two count-versus-precision
  disagreement counts. Summed row support describes coverage within a
  stratum. Treat it as input support for allocated views and keep
  overlapping universes, views, and measures separate.
- Disclose any deviation and the limits of the decision. The 30% criterion
  measures relative sampling error. The count rule summarizes bands of
  the selected products and can miss an individual cell's imprecision.
  Retained groups can have some cells below the floor.

Only aggregate summaries go in the measurement output and committed
finding. The decision record is the consumer interface for V9. O20 defines
the ACS protocol and evaluation assignment, including who owns scoring
choices. The Stage 9 replay and `compare-runs` are tracked in the
`24-acs-targets-first-build` deferred item.
[V9 decision format](../findings/v9-ita-naics-minimum-counts.md)
· [Deferred ACS replay](../deferred_items.md#24-acs-targets-first-build--2026-11-28)

## Verification and handoff

Cover identity and schema refusals, the distinction between pooled cells
and annual or denominator diagnostics, the strict product selection,
calibration join mismatches, the precision and coverage boundaries,
sparse tail merging, cross-stratum failures, and the no-minimum case with
small synthetic inputs. Verify deterministic aggregate output on the
fixtures. Use the repository's host process check before full-data
measurement and commits. Use the existing offline dependencies and keep
the r5 software pins valid.

The owner adopted a commuting minimum of 32 for both worker universes and both
measures in the strict observed 2023–2024 products. The owner deferred nationwide migration
headline use. Its direct precision screen applies only to the
restricted secondary panel of strict observed 2024 domestic flows, for both
universes and measures.
[Stage 28 decisions](../naics-evaluation-data-stage-28-findings.md#1-decision) · [Secondary-panel decision](../findings/acs-migration-secondary-panel.md#owner-decision)

On 2026-12-01 the owner adopted the direct screen for strict civilian-employed
2023–2024 forward shares in observed and supported-canonical staffing,
observed workplace industry and both views of workplace occupation. The
owner deferred headline use of supported-canonical workplace industry after
563 of 1,004 PUMAs retained a qualifying share, and deferred the remaining
unmeasured staffing and workplace scopes. [Six measured results](../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage) · [Approved follow-up design](acs-headline-eligibility.md)

The roadmap permits an adopted count minimum with measured coverage, an
adopted direct precision screen with measured coverage, or an explicit
headline deferral with its reason and evidence. Record a null count minimum
for a direct screen or deferral and identify restricted secondary use
separately. Stage 28 closes through the plan completion protocol when the
committed finding records owner-approved dispositions for all four families
and R7.3 and V9 link to it. [Stage 28 exit](../naics-evaluation-data-roadmap.md#stage-28)

O20 receives the pinned r5 evidence, eligible products and uses, measured
coverage and deferrals. Scoring requires an approved O20 section,
authenticated evidence and the role permitted by R8.4. AM4 bars ACS workplace
area mix from judging an embedding trained on ITA area mix.
[Protocol prerequisite](../evaluation-protocol.md#rules-for-every-family) · [ITA area-mix conditions](../evaluation-protocol.md#conditions-this-repository-keeps-3)
