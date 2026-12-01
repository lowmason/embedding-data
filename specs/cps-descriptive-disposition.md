# Draft decision on headline use of CPS job-change flows

**Status as of 2026-11-30.** The owner requested this draft. O30 and Stage 29 are open.
The proposed decision limits the selected Stage 11 bundle to descriptive reporting. It
applies to the original `stage11_cps_job_flows_20261124_r1` and its verified replay
`stage11_cps_job_flows_20261124_r1_replay`. Stage 29 measured the original twice. Stage 27
separately verified both runs and matched all six tables in schema, values and row order.
[Selected runs and detached pins](findings/stage-11-cps-job-change-flows.md#selected-runs) ·
[Stage 29 measurements](naics-evaluation-data-stage-29-findings.md#4-runs)

## Reason for descriptive use

The approved rule required at least 50 base cells per group in each merged band. A
floor qualified when at least 90% of base cells in every strict group reappeared in
matched months in every band at or above that floor. In the highest merged band
(`3+`), recurrence was 88.29% for industry and 88.24% for occupation in `monthly_ee`,
and 83.17% and 82.52% respectively in `monthly_ue`. Both measurements returned
`no_cutoff` with reason `top_band_below_level`. The four strict monthly groups supplied
the calibration. The six sensitivity groups cover industry and occupation in `monthly_ee`,
`monthly_ue` and `asec_retro`. All ten groups would remain unscored.
[Merged bands](naics-evaluation-data-stage-29-findings.md#merged-bands) ·
[Scope and coverage](naics-evaluation-data-stage-29-findings.md#7-coverage-and-interpretation)

## Proposed roadmap wording

The current O30 outcome and Stage 29 exit require a numeric minimum. [Current roadmap](naics-evaluation-data-roadmap.md#stages)

**O30 outcome.** A recorded decision on headline use of the selected CPS job-change
flows, based on their observed unweighted counts and the approved recurrence rule.

**Stage 29 objective.** Determine whether the selected Stage 11 bundle supports a
headline minimum for strict monthly flows.

**Stage 29 exit.** The finding records the observed count distributions, recurrence
by group, wall time and peak memory. For an adopted cutoff, it gives the minimum and
the resulting pooled coverage. For a reproducible `no_cutoff` on authenticated inputs,
the owner may adopt descriptive-only use for the bundle. The finding then records the
stop reason and supporting band counts, with `cutoff` and `coverage` both null.

## Adoption and later scoring

On adoption, amend O30 and Stage 29, record the dated owner decision in the Stage 29
finding, and add the following wording in both R7.3 and V9. [Source specification](embedding-evaluation-data-spec.md#verification)

> The matched-month recurrence rule yielded no headline minimum for the selected
> Stage 11 CPS job-change flows. This bundle supports descriptive reporting only.
> [CPS headline-use decision](naics-evaluation-data-stage-29-findings.md#1-decision)

Record the amendment in Plan 27's no-cutoff path, hand the bundle, pins and descriptive
scope to O21, and retire the plan under the amended exit. All published targets retain
`size_gate_pending`. A future scored
panel requires a separate owner decision reopening headline use, evidence for an
eligibility rule, and an approved O21 protocol section. For forward shares, O21 could
specify a tolerable error in percentage points before testing coverage. The monthly
bootstrap can understate sampling uncertainty. Recurrence measures whether a flow
reappears. [Plan 27 decision and handoff](plans/27-cps-headline-minimum-count.md#task-3-reproduce-the-real-data-result-and-record-the-decision) ·
[Protocol prerequisites](evaluation-protocol.md#rules-for-every-family) ·
[CPS design alternatives](cps-headline-minimum-count.md#approaches) ·
[Sampling limits](completed/cps-job-change-flows.md#methodological-limits)
