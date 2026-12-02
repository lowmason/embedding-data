# V9 (CPS job-change flows) Stage 29 headline minimum count

Measured on 2026-11-30 with the owner-approved matched-month recurrence rule.
[Stage 29 design](completed/cps-headline-minimum-count.md)

## 1. Decision

**No headline minimum was established for strict monthly CPS job-change flows.**
Both runs returned `no_cutoff` with reason `top_band_below_level`. All three
merged bands failed. In the final band, `3+`, strict industry and occupation
`monthly_ee` recurred in 196 of 222 (88.29%) and 345 of 391 (88.24%) base
cells, respectively. Strict industry and occupation `monthly_ue` recurred in
84 of 101 (83.17%) and 85 of 103 (82.52%). Each rate fell below 90%.

**Owner decision, 2026-11-30.** The selected original and its verified replay support
descriptive reporting only. This covers all ten groups, including the four strict
monthly groups above and the six industry and occupation sensitivity groups for
`monthly_ee`, `monthly_ue` and `asec_retro`. Every group is unscored. The measured
`cutoff` and `coverage` are both null. This decision closes O30 and Stage 29 under
the amended exit and records the CPS disposition in R7.3 and V9. A scored panel would
require a separate owner decision reopening headline use, evidence for an eligibility
rule and an approved O21 protocol section. [Owner amendment](completed/cps-descriptive-disposition.md) · [Selected runs and detached pins](findings/stage-11-cps-job-change-flows.md#selected-runs) · [Roadmap stamp](naics-evaluation-data-roadmap.md#stages)

## 2. Rule and constants

The four calibration groups are the strict industry and occupation groups of
`monthly_ee` and `monthly_ue`. Each window has eight consecutive adjacent-month
pairs, from January→February through August→September. The base window is 2025
and the follow-up is 2026. A cell is an ordered pair within a group, including
any published diagonal. Count each cell with positive base-window support in
the denominator. It recurs if the same directed cell has positive follow-up
support, with zero support assigned to absent cells.

| Constant | Value | Meaning |
| --- | --- | --- |
| `LEVEL` | 0.90 | Each group must reach this rate in a qualifying band |
| `TOP_BAND` | 10 | First base count in the initial open-ended band |
| `MIN_BAND_CELLS` | 50 | Each group must supply at least this many base cells per merged band |

The rule merges undersized bands upward using common boundaries. An undersized
final band merges into its predecessor. Exactly 90% qualifies. A common cutoff
would be the lowest band boundary whose band and all higher bands qualify.
The script and tests were committed before the first real run. Both runs used
rule commit `a63f42cab4f7c7b55fa2e5156e38fd695bf555d4`. Design approval is recorded
at `baf5be1`. Execution started at plan approval commit `7f2ef85`.
[Band rule](completed/cps-headline-minimum-count.md#from-recurrence-to-one-cutoff)

## 3. Inputs

Both runs read three files in place from the original Stage 11 run
`stage11_cps_job_flows_20261124_r1` under `derived/cps/job-flows/`. The script
checked the detached inventory pin and verified the report and support file
sizes and SHA-256 digests before parsing. It validated the report identity and
contract and the support schema.

| Checked file | SHA-256 |
| --- | --- |
| `outputs.json` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `report.json` | `30874400eec68390421d17dfdcfc7ebca94cb9c51905c071efb87309e00956bf` |
| `cps_flow_support.parquet` | `e20cb667e2227e45155a8c11614239a4696433008511142acd101013224133bd` |

## 4. Runs

Both runs used the same locked environment and this command from the execution
worktree after the repository host checks. Each emitted one aggregate JSON line.
The two JSON outputs and the two exit-status files were byte-identical by `cmp`.
The run files were written outside the data root and git.

```bash
/usr/bin/time -l uv run --offline --locked python scripts/measure_cps_minimum_count.py \
  --data-dir /Users/lowell/Projects/embedding-data/data \
  --run stage11_cps_job_flows_20261124_r1 \
  --outputs-sha256 0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e
```

| Run | Exit | Wall time (s) | Maximum resident set size (bytes) | JSON SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 1 | 1 | 0.35 | 138,690,560 | `901cf8db7897d3e8b691e5cf90ab464b690a260fc8e7892d574cf943cf1e7ce3` |
| 2 | 1 | 0.11 | 142,655,488 | `901cf8db7897d3e8b691e5cf90ab464b690a260fc8e7892d574cf943cf1e7ce3` |

## 5. Count distributions

All ten pooled `n_unweighted` distributions reconciled exactly to the Stage 11
report. Each observed directed pair contributes one cell per group. Its pooled
count sums support rows of kind `cell` across all periods. Monthly support counts
positive-weight links, and ASEC support counts positive-weight person records.
Percentiles are nearest rank. The threshold columns count cells at or above
the indicated count. [First-build support distributions](findings/naics-evaluation-data-stage-11-findings.md#support-n_unweighted-per-cell)

| Product | Dimension | Policy | Cells | Min | Max | P10 | P25 | P50 | P75 | P90 | ≥1 | ≥2 | ≥5 | ≥10 | ≥20 | ≥30 | ≥50 | ≥100 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `monthly_ee` | industry | strict | 3,279 | 1 | 372 | 1 | 1 | 1 | 2 | 4 | 3,279 | 915 | 241 | 107 | 46 | 27 | 9 | 4 |
| `monthly_ee` | industry | sensitivity | 3,413 | 1 | 372 | 1 | 1 | 1 | 2 | 4 | 3,413 | 956 | 253 | 108 | 46 | 27 | 9 | 4 |
| `monthly_ee` | occupation | strict | 5,492 | 1 | 227 | 1 | 1 | 1 | 2 | 4 | 5,492 | 1,439 | 422 | 198 | 92 | 56 | 34 | 13 |
| `monthly_ee` | occupation | sensitivity | 5,878 | 1 | 228 | 1 | 1 | 1 | 2 | 3 | 5,878 | 1,503 | 429 | 201 | 94 | 56 | 34 | 13 |
| `monthly_ue` | industry | strict | 1,785 | 1 | 372 | 1 | 1 | 1 | 1 | 3 | 1,785 | 405 | 105 | 38 | 18 | 10 | 5 | 3 |
| `monthly_ue` | industry | sensitivity | 2,353 | 1 | 402 | 1 | 1 | 1 | 1 | 3 | 2,353 | 563 | 132 | 48 | 20 | 11 | 5 | 3 |
| `monthly_ue` | occupation | strict | 2,214 | 1 | 80 | 1 | 1 | 1 | 1 | 3 | 2,214 | 441 | 106 | 42 | 21 | 10 | 3 | 0 |
| `monthly_ue` | occupation | sensitivity | 3,030 | 1 | 84 | 1 | 1 | 1 | 1 | 2 | 3,030 | 572 | 128 | 43 | 24 | 13 | 4 | 0 |
| `asec_retro` | industry | sensitivity | 9,651 | 1 | 114 | 1 | 1 | 1 | 2 | 4 | 9,651 | 3,515 | 852 | 295 | 90 | 38 | 17 | 1 |
| `asec_retro` | occupation | sensitivity | 6,609 | 1 | 92 | 1 | 1 | 1 | 2 | 4 | 6,609 | 2,186 | 570 | 189 | 58 | 27 | 5 | 0 |

## 6. Matched-month recurrence

Each result shows recurring cells divided by positive-count base cells, with
the rate rounded to two decimals. A zero denominator yields an undefined rate.
All four columns show strict groups.

### Initial bands

| Base count | EE industry | EE occupation | UE industry | UE occupation |
| --- | ---: | ---: | ---: | ---: |
| 1 | 295 / 1,401 (21.06%) | 398 / 2,299 (17.31%) | 124 / 809 (15.33%) | 125 / 1,005 (12.44%) |
| 2 | 109 / 207 (52.66%) | 171 / 328 (52.13%) | 40 / 92 (43.48%) | 63 / 128 (49.22%) |
| 3 | 64 / 80 (80.00%) | 97 / 130 (74.62%) | 25 / 35 (71.43%) | 25 / 38 (65.79%) |
| 4 | 21 / 27 (77.78%) | 51 / 57 (89.47%) | 19 / 22 (86.36%) | 16 / 17 (94.12%) |
| 5 | 22 / 25 (88.00%) | 31 / 34 (91.18%) | 6 / 9 (66.67%) | 8 / 11 (72.73%) |
| 6 | 15 / 15 (100.00%) | 22 / 24 (91.67%) | 7 / 7 (100.00%) | 7 / 8 (87.50%) |
| 7 | 11 / 11 (100.00%) | 24 / 26 (92.31%) | 3 / 4 (75.00%) | 2 / 2 (100.00%) |
| 8 | 11 / 12 (91.67%) | 21 / 21 (100.00%) | 5 / 5 (100.00%) | 4 / 4 (100.00%) |
| 9 | 6 / 6 (100.00%) | 14 / 14 (100.00%) | 0 / 0 (undefined) | 4 / 4 (100.00%) |
| 10+ | 46 / 46 (100.00%) | 85 / 85 (100.00%) | 19 / 19 (100.00%) | 19 / 19 (100.00%) |

### Merged bands

| Base count | EE industry | EE occupation | UE industry | UE occupation | Qualifies |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 295 / 1,401 (21.06%) | 398 / 2,299 (17.31%) | 124 / 809 (15.33%) | 125 / 1,005 (12.44%) | No |
| 2 | 109 / 207 (52.66%) | 171 / 328 (52.13%) | 40 / 92 (43.48%) | 63 / 128 (49.22%) | No |
| 3+ | 196 / 222 (88.29%) | 345 / 391 (88.24%) | 84 / 101 (83.17%) | 85 / 103 (82.52%) | No |

Both `1` and `2` met the minimum base-cell count in all four groups and
kept their original boundaries. Count 3 merged with 4, which gave all four
groups at least 50 base cells. The remaining `5+` band held only 44 industry
and 48 occupation base cells in strict `monthly_ue`, so it merged back into
`3–4` to form the final `3+` band. The initial `10+` band had 100% observed
recurrence in each group and had fewer than 50 base cells in three groups.

## 7. Coverage and interpretation

Both outputs record `cutoff` and `coverage` as null. Coverage at an adopted
cutoff and the corresponding matched-window diagnostics therefore have no
values. Any coverage for the six sensitivity groups would be descriptive.
The proposed gate would apply to published pooled `n_unweighted` for
`average_total` and `forward_share` where published, with shares retaining
their original pooled denominators. Every target still carries
`size_gate_pending`. [Coverage design](completed/cps-headline-minimum-count.md#apply-the-cutoff-and-report-coverage)

The calibration counts eight month pairs per year. The published monthly
count pools 18 pairs, including November→December 2025 and December
2025→January 2026. That pooled filter is easier to satisfy at the same
numeric count. Returning CPS households can contribute in both years, so
the rates describe repeated observation in overlapping panels. Changes
in observed flows and category availability both affect recurrence. A
base cell whose origin or destination is unavailable in the follow-up
still counts in its denominator. [Recurrence design](completed/cps-headline-minimum-count.md#matched-month-recurrence)

Stage 11's coding, guard, linkage and sampling limits apply. Category
candidate sets express mapping uncertainty. Dependent interviewing and the
employer guard can miss real changes or report false ones. Industry flows
omit transfers between establishments of the same employer. The adjacent-month
linkage weights apply here to the labor-force extract, which misses movements
into and out of the labor force. Rotation-group and month-in-sample effects
are unmodeled. Monthly household-bootstrap standard errors omit strata and
primary sampling units and can be too small. The recurrence curves measure
presence in both windows. Accuracy and sampling precision require separate
evidence. R8.4 bars CPS evaluation data from embedder training, curriculum,
hard-negative mining and model selection. [Stage 11 methodological limits](completed/cps-job-change-flows.md#methodological-limits) · [Replay and acceptance limits](findings/stage-11-cps-job-change-flows.md#methodological-limits)

## 8. Design-time disclosure

Design used the published Stage 11 findings and the frozen support schema.
The published pooled counts showed that strict industry `monthly_ue` could
have at most 38 base-window cells in the initial `10+` band. The deciding
matched-month curves were first read after the rule commit. [Stage 11 first-build finding](findings/naics-evaluation-data-stage-11-findings.md) · [Stage 11 replay and acceptance finding](findings/stage-11-cps-job-change-flows.md)
