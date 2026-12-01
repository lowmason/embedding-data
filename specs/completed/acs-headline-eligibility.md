# Stage 28 follow-up on ACS headline eligibility

**Status: COMPLETE (2026-12-01).** On 2026-11-30 the owner approved the six-product
scope, screen, group-coverage requirement and both amendments reviewed at
`f85b556`, using evidence recorded at `4d4e6b4`. Plan 29 measured all six
products and independently reproduced the results. On 2026-12-01 the owner
adopted the five passing screens and deferred headline use for the missed
and unmeasured scopes. [Measurement plan](../plans/completed/29-acs-headline-eligibility.md) · [Stage 28 decision](../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage) · [O20 handoff](../plans/completed/28-acs-headline-minimum-count.md#handoff-to-later-stages)

## Which shares to measure

Measure six `forward_share` strata from strict `civilian_employed` products.
R3.6 names civilian employed workers as the headline population. The share
answers “what fraction of this industry's workers are in this occupation?” or
“what fraction of this workplace's eligible workers are in this category?”.
The observed view uses published ACS categories. The canonical view restricts
the population to records with supported classification leaves and has its own
published share denominator. [ACS universes, R3.6](../embedding-evaluation-data-spec.md#r3--acs-microdata-through-ipums-usa) · [Pair directions](../acs-targets.md#family-definitions-and-measures) · [Canonical projections](../acs-targets.md#separate-projections)

| Family and dimension | Denominator group → alternative | Observed product | Canonical product |
| --- | --- | --- | --- |
| Staffing, `industry_occupation` | Industry → occupation | `52407c90` | `8e01bf27` |
| Workplace area mix, `industry` | Workplace PUMA → industry | `62dc8d65` | `b5e02fb1` |
| Workplace area mix, `occupation` | Workplace PUMA → occupation | `ae8af693` | `03c4e852` |

The table abbreviates the six full product IDs in the Stage 28 roster. Match
their full IDs and metadata in the authenticated registry. O20 has yet to
select its scoring products. A result for supported canonical leaves describes
that population only. For example, civilian staffing publishes 418 canonical
shares and 48,345 observed shares. [Full product IDs](../naics-evaluation-data-stage-28-findings.md#1-decision) · [Published cell counts](../naics-evaluation-data-stage-28-findings.md#51-published-support-by-product-and-measure)

**Approaches considered.** Measuring all 24 original staffing and area-mix
strata would also answer questions about employment totals and the
private-wage-and-salary comparison. The six approved strata answer the
composition question in the headline universe and keep both category views
visible. The owner chose to measure coverage before deciding on deferral.
The original count rule failed in the highest band for 8 of 8 staffing strata
and 14 of 16 area-mix strata.
It leaves open how many groups have individually precise shares. The approved
follow-up addresses that question. Sensitivity and population-allocated
products retain their diagnostic role. [Count calibration and its limits](../naics-evaluation-data-stage-28-findings.md#1-decision)

## Cell precision and group coverage

1. **Reference set.** Within each full `(product_id, measure)`, take every
   published, defined pooled cell. Each has a finite positive estimate and
   `n_unweighted ≥ 1`. Preserve its published share and original denominator.
   Leave omitted alternatives missing.
2. **Cell screen.** A cell qualifies when its published replicate standard
   error is positive and `se / value ≤ 0.30` at stored precision. Count a null
   SE, a zero SE and a positive SE above the limit as separate failures. A
   nonfinite numeric value, nonpositive estimate, negative SE, or inconsistent
   SE method is an input error. The 30% limit measures relative sampling
   uncertainty conditional on the product. Classification uncertainty and
   precision of comparisons between alternatives require separate evidence.
   [Stage 28 precision rule](acs-headline-minimum-count.md#precision-of-a-published-row)
3. **Group coverage.** Build the list of distinct `(unit_a_type, unit_a)`
   groups *before* screening. Let `G` be its size and `G1` the number with at
   least one qualifying `(unit_b_type, unit_b)`. Groups with zero qualifying
   alternatives count in `G`. Require **at least 90%** coverage for each
   named stratum, tested as `G > 0` and `10 × G1 ≥ 9 × G`. The owner accepted
   a tolerance of one uncovered published group in ten. Stage 28's earlier 90%
   test counted cells within count bands. An empty stratum has undefined
   coverage and cannot qualify.
4. **What O20 can use.** Report the retained and published counts and fractions
   separately for groups, cells and summed `n_unweighted` (contributing records
   with multiplicity). Report the number of groups with each exact number of
   qualifying alternatives, including zero, and show the fraction with at least
   two. A covered group contributes only its qualifying cells. A comparison
   that needs several alternatives can use only groups with at least that many.
   O20 must justify the resulting breadth for its chosen use.
   The restricted migration panel illustrates the distinction. Its screen
   reached 897 of 1,004 civilian-employed origins but retained only 6.20% of
   their published destination shares. [Measured migration coverage](../findings/acs-migration-secondary-panel.md#measured-coverage)

Apply the 90% requirement independently to each of the six strata. A pass
supports bringing that product's screened shares to the owner for adoption.
A miss calls for explicit headline deferral for that product. A family with
mixed results lists its adopted products and deferred scopes individually.
The owner can defer a passing product if the retained cells do not support the
intended use. A change to the scope or rule requires a new decision before a
new measurement. The finding must identify unmeasured scopes as such.

## Later measurement and verification

Use the explicit production data root `/Users/lowell/Projects/embedding-data/data`
and read `derived/acs/targets/stage9_acs_targets_20261126_r5/` in place.
Authenticate `outputs.json` first with detached SHA-256
`674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`. Check
`report.json`, `target_support.parquet`, `targets_observed.parquet` and
`targets_canonical.parquet` against the authenticated sizes and digests before
parsing each. Reuse the Stage 28 reader's schema, run, product-roster and
end-of-read identity checks. [Member pins and sizes](../naics-evaluation-data-stage-28-findings.md#3-inputs) · [Plan 28 global constraints](../plans/completed/28-acs-headline-minimum-count.md#global-constraints)

Match target rows in each selected stratum to defined, pooled support
(`component_year = 0`, `record_kind = cell`, `point_status = defined`).
Use the target file to supply the view and support to supply the product ID.
Require one-to-one agreement in both directions on Stage 9's `STAT_KEY_COLUMNS`,
matching counts and SE availability. Validate the full registry and published
product totals against the report. Annual components, including zero-person
rows, and denominator-status rows contribute no published cells. Preserve the
bundle and all `size_gate_pending` flags. [Stage 28 reader](../../scripts/measure_acs_headline_minimum_count.py)

After separate run authorization, use a clean checkout with the approved rule,
exact roster, coverage threshold and query committed before the first real
data read for the follow-up. Verify the 66 frozen r5 software files against
`b42a8de`, including `pyproject.toml` and `uv.lock`. Use locked offline
dependencies, bounded reads and aggregate output under R8.1 and R8.4.
Before commits, full tests and full-data commands, run both Plan 28 host
process checks, including the follow-up reader in the second, and wait for a
conflicting job. Time the entire read including authentication with
`/usr/bin/time -l`. Record run/date, rule commit, command, exit status,
result digest, wall time, peak RSS and deviations. Keep timings outside the
deterministic aggregate receipt. An authentication or reconciliation failure
requires investigation before interpreting coverage.

Check the equality boundaries, zero-pass groups, empty strata and
same-named groups in different strata on fixtures. On r5, reconcile published
cells and support to §5.1 of the Stage 28 finding and the four precision
classes to its disjoint base bins in §5.4. Independently reproduce the group
histogram from the published targets. Its frequencies sum to `G`, its nonzero
bins sum to `G1`, and weighting each bin by its alternative count recovers the
qualifying cell count. Only aggregates leave the read. [Published support](../naics-evaluation-data-stage-28-findings.md#51-published-support-by-product-and-measure) · [Precision curves](../naics-evaluation-data-stage-28-findings.md#54-strict-calibration-curves)

## Approved amendments

**Roadmap O29 and Stage 28 exit.** The first sentence is the O29 outcome and
Stage 28 objective. The roadmap records the full exit below.
[Stage 28 roadmap entry](../naics-evaluation-data-roadmap.md#stage-28)

> Record an owner decision on headline use for each of the four ACS families
> in the selected r5 bundle. For each scope, record an adopted count minimum
> with measured coverage, an adopted direct precision screen with measured
> coverage, or an explicit headline deferral with its reason and evidence.
> Identify any restricted secondary use separately. The finding names the
> products, measures, universes, views and periods and reports the observed
> count distributions, wall time and peak memory. Stage 28 closes when all
> four families have owner-approved dispositions in the committed finding
> and R7.3 and V9 link to it.

| Family | Owner disposition under the amended exit |
| --- | --- |
| Staffing pattern | Screen adopted for the observed and supported-canonical products in the six-product roster. Headline deferral for all other staffing scopes. |
| Workplace area mix | Screen adopted for observed industry and observed and supported-canonical occupation in the six-product roster. Headline deferral for supported-canonical industry and all unmeasured workplace scopes. |
| Commuting flow | Adopted `n_unweighted ≥ 32`, strict observed 2023–2024, both worker universes and both measures. |
| Migration flow | Nationwide headline deferred. The adopted direct screen applies only to the restricted secondary panel of strict observed 2024 domestic flows, both worker universes and both measures. |

Record a null count minimum for a direct screen or deferral. Retain measured
coverage for every screen actually tested and label it with its scope and
adoption status. A deferral can meet the exit only by owner decision.
[Commuting and national migration dispositions](../naics-evaluation-data-stage-28-findings.md#1-decision) · [Secondary panel decision](../findings/acs-migration-secondary-panel.md#owner-decision) · [Stage 29 precedent](cps-descriptive-disposition.md#adopted-roadmap-wording)

**Protocol prerequisite.** Rule 5 of the evaluation protocol records the
following exception for the selected r5 ACS targets.
[Rules for every family](../evaluation-protocol.md#rules-for-every-family)

> For the selected Stage 9 r5 ACS targets, an owner-adopted V9 direct precision
> screen with measured coverage also satisfies the count prerequisite for the
> exact products, measures and use named in the decision. A secondary-panel
> decision applies only to that panel. A deferred headline scope remains
> unscored. Scoring within an eligible scope requires its own approved O20
> section, authenticated evidence and the role permitted by R8.4.

This design governs the follow-up scope, coverage and screen. Plan 28's
adoption step brings the measured results back to the owner. The Stage 28
finding records each decision for R7.3 and V9.
O20 owns the scoring assignment and design. AM4 bars ACS workplace area mix
from judging an embedding trained on ITA area mix. [ACS completion rule](acs-headline-minimum-count.md#verification-and-handoff) · [Plan 28 adoption and completion](../plans/completed/28-acs-headline-minimum-count.md#task-3-measure-r5-and-record-the-v9-decision) · [ITA area-mix conditions](../evaluation-protocol.md#conditions-this-repository-keeps-3)
