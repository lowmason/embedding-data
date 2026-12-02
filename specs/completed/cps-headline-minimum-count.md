# CPS headline minimum count

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 29

**Status: COMPLETE (2026-11-30).** The owner approved the recurrence design at `baf5be1` and adopted the descriptive-only disposition under the amended Stage 29 exit. [Owner amendment](cps-descriptive-disposition.md)

## Intent

Determine whether matched-month recurrence supports one headline minimum for strict monthly CPS job-change flows (O30). Report pooled coverage when the rule yields a cutoff. If an authenticated, reproducible result yields no cutoff, return the finding for the owner’s decision on descriptive-only use. O21 receives the adopted scope.

Every Stage 11 group has a median count of 1. Of the 12,770 strict monthly cells,
385 have at least 10 links in the full window. A coverage curve shows how many cells
clear a cutoff. The matched-month analysis supplies the evidence for choosing it.
[Stage 11 support counts](../findings/naics-evaluation-data-stage-11-findings.md#support-n_unweighted-per-cell)

This design addresses the family-specific minimum in R7.3 and its measurement in V9.
R8.4 governs use of all CPS evaluation data. Treat the Stage 11 tables and their
`size_gate_pending` flags as immutable bundle records. O21 owns scoring and any
precision requirements. [Evaluation data specification](../embedding-evaluation-data-spec.md)

## Approaches

| Approach | What it measures | Trade-off |
| --- | --- | --- |
| Recurrence across matched months | How often a directed pair seen in 2025 occurs in the same calendar window in 2026 | Uses the aggregate support counts named in the roadmap. Recurrence includes changes in the labor market and overlap in the CPS panel. |
| Precision of the published forward shares | How often the reported standard error meets a tolerance at each count | Measures estimated sampling uncertainty. It needs a tolerance in share units and a read of the target table. The monthly standard errors come from an approximate household bootstrap. |

The owner chose recurrence on 2026-11-30. It uses the two pinned inputs and matches
the purpose of the ITA minimum-count precedent. The calendar windows, four separate
strict groups, and pooled coverage were part of that proposal. The band constants,
common band boundaries, and application details below are designer proposals.
[ITA decision](../findings/v9-ita-naics-minimum-counts.md) · [CPS estimation design](cps-job-change-flows.md#estimation)

## Inputs and count reconciliation

Read the original Stage 11 bundle under `derived/cps/job-flows/` in the supplied
data root. Use run `stage11_cps_job_flows_20261124_r1` and detached `outputs.json`
SHA-256 `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e`.
Stage 27 established exact replay parity and independently checked the count
distributions. [CPS acceptance finding](../findings/stage-11-cps-job-change-flows.md)

Check `outputs.json` against the detached pin. Check the size and SHA-256 of
`report.json` and `cps_flow_support.parquet` against their inventory entries before
parsing them. Check the report's run ID and contract and the support table's schema.
Restrict the production read to these three files. Treat the data root as read-only.

A **group** is `(product, dimension, policy)`. A **cell** is an ordered pair
`(unit_a, unit_b)` within a group. Keep a pair's direction and any published diagonal.
Use `kind = 'cell'` support rows. The other support rows describe origin denominators
or undefined shares. Each cell has at most one row per period. Its `n_unweighted`
counts positive-weight monthly links or positive-weight ASEC person records.
[Support schema and period counts](../../src/embedding_data/cps_flow_estimation.py)

Sum the cell counts over all periods to reconstruct the pooled count. Keep observed
cells with pooled count zero in the distribution and coverage denominator. Recompute
the ten group distributions and match `report.json`'s `n_unweighted_distribution`
exactly before the recurrence analysis. Compare cell count, minimum and maximum.
Compare nearest-rank percentiles at 10, 25, 50, 75 and 90. Compare counts at the
published thresholds 1, 2, 5, 10, 20, 30, 50 and 100. The report counts each cell
once via `average_total`. [Report definition](../../src/embedding_data/cps_flow_targets.py)

## Matched-month recurrence

Measure recurrence separately for industry and occupation within `monthly_ee:strict`
and `monthly_ue:strict`. This gives four calibration groups. Sensitivity groups and
`asec_retro` enter the pooled coverage calculation only.

Use two windows. The 2025 window starts at `2025-01>2025-02` and ends at
`2025-08>2025-09`. The 2026 window uses the same eight month pairs in 2026. The
November→December 2025 and December 2025→January 2026 pairs contribute to the
published pooled counts. Both sit outside the calibration windows.
[Frozen monthly periods](cps-job-change-flows.md#weights)

Within each calibration group, sum each cell's counts over the eight pairs in each
window. Call these the base count and follow-up count. A missing cell in a window
has count zero there. Every cell with positive base count enters the denominator.
It recurs when its follow-up count is positive. This includes any eligible later
link on the same directed pair. A base cell with an absent follow-up origin or
destination stays in the denominator. The test measures observed recurrence in a
second window, with real changes in flow and category availability included.

## From recurrence to one cutoff

Commit the rule and its tests before the first real measurement. Fix these
constants from the ITA and TRI precedents (**designer proposals**).

| Constant | Value | Meaning |
| --- | --- | --- |
| `LEVEL` | 0.90 | Minimum observed recurrence rate in each band and calibration group |
| `TOP_BAND` | 10 | First count in the initial open-ended band |
| `MIN_BAND_CELLS` | 50 | Minimum number of base cells per band in each calibration group |

1. Tabulate base and recurring cells for each group in the initial bands `1`, `2`,
   …, `9`, and `10+`, including empty bands. A group with fewer than 50 base cells
   in total supplies insufficient evidence for a cutoff.
2. Use common band boundaries for the four groups. From low to high, merge a band
   upward while any group has fewer than 50 base cells in it. Close the band once
   all four groups have at least 50 base cells. If the final open-ended band is
   still too small in any group, merge it into the immediately preceding band.
   The combined band starts at the lower boundary of the preceding band.
3. Compute recurrence within every merged band and group as recurring cells divided
   by base cells. A band qualifies when all four rates reach 90%. Compare using
   integer counts so that exactly 90% qualifies.
4. Select the lowest band boundary such that the band at that boundary and all
   higher bands qualify. This boundary is the common cutoff. A cutoff of 1 is valid.
   If the top band fails or a group supplies insufficient evidence, record a
   measurement with no cutoff. Return the result to the owner, who can adopt the
   descriptive-only disposition under the amended exit.

The merge rule uses base cell counts alone. Common boundaries let every group
provide evidence for the same numeric cutoff. The published pooled counts already
show that strict industry `monthly_ue` has at most 38 cells in the initial `10+`
band in 2025. The top band can therefore require a merge. Keep the initial band
counts in the finding so readers can see which counts share a rate after merging.
[TRI band rule](tri-minimum-counts.md#from-curves-to-a-minimum)

## Apply the cutoff and report coverage

Apply the same numeric cutoff to the published pooled `n_unweighted` of each
strict monthly row. A row clears the count gate at `n_unweighted >= cutoff`.
The rule uses the cell count for both `average_total` and `forward_share` where
published. Use the published shares with their original pooled denominators.

Report the pooled distribution for each of the ten groups. For an adopted cutoff,
report the number and fraction of observed cells at or above the cutoff. Also report
their sum of `n_unweighted` and its fraction of the group's total `n_unweighted`.
Count each cell once. Use null for a fraction with a zero denominator. For
sensitivity groups, label these comparisons descriptive. Apply the headline gate to
the four strict groups.

The matched-window rule calibrates the cutoff on eight month pairs. The published
count pools 18, so the pooled filter is easier to satisfy. For each strict group,
take the pooled cells at or above the cutoff. Count how many fall below it in the
base window and how many fall below it in both windows. Also count how many of
these pooled cells appear in both windows. Use the number of pooled cells at or
above the cutoff as the denominator for these three fractions.

Returning CPS households can contribute in both years. The rates describe repeated
observation in the matched panel. They support a count rule for this bundle. The
Stage 11 limits on coding, guard error, linkage, and sampling still govern estimates.
[CPS methodological limits](../findings/stage-11-cps-job-change-flows.md#methodological-limits)

## Measurement and finding

- Use a focused offline script in `scripts/`, outside the Stage 11 software seal.
  Follow the pinned-read pattern of the prior minimum-count scripts. Take an
  explicit data root, run ID, and detached pin. Emit aggregate results only.
- Use synthetic tests for period selection, directed pairs, support row kinds,
  missing follow-up cells, and distribution reconciliation. Test common band
  merges, equality at the cutoff, and the no-cutoff path. Distinguish authenticity
  and reconciliation failures from a valid measurement that yields no cutoff.
- Apply the repository host check before each real run. Run twice from the same
  committed rule and pinned inputs. Compare the deterministic aggregate outputs.
  Keep run output and timing outside the data root and git. Record wall time and
  peak resident memory with units for each run, as in the Stage 27 finding.
- Write `specs/naics-evaluation-data-stage-29-findings.md`. Record the input pin,
  rule commit, commands, measured costs, distributions, initial and merged bands,
  recurrence counts and rates, cutoff or stopping reason, and coverage. Record
  that design used the published Stage 11 findings and the frozen schema. Reserve
  the deciding curves for execution after the rule commit.
- Link the adopted disposition from R7.3 and V9. Give O21 both selected run pins,
  the scope and interpretation limits, and any adopted cutoff. On the descriptive-only
  path, record the reason, supporting band counts and null cutoff and coverage. The owner
  approved this alternative on 2026-11-30 after both measurements. The recurrence rule
  and its observed results retain their original definitions.

The builder chooses the script name, internal structure, output keys, fixture data,
and exact wording of the R7.3 and V9 links. The [ITA decision record](../findings/v9-ita-naics-minimum-counts.md)
gives the format for the finding. [Host rule](../../CLAUDE.md#conventions)

## Rollout

Plan 27 implemented the rule at `a63f42c`. The Stage 29 finding records both measurements
and the owner’s descriptive-only disposition. [Retired plan](../plans/completed/27-cps-headline-minimum-count.md) · [Decision](../naics-evaluation-data-stage-29-findings.md#1-decision)

> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 29 — on plan
> completion, tick the stage and re-validate later stages against what shipped.
