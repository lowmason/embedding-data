# O21 CPS job-change flow protocol design

**Status — complete, 2026-12-01.** The owner approved the design (“Approve the O21
design”). [Section 8 of the shared protocol](../evaluation-protocol.md#cps-job-change-flows)
now applies the adopted Stage 29 descriptive-only decision to the two pinned runs.
Section 8 follows the BEA section added in Stage 30.
[Track G, O21](../naics-evaluation-data-roadmap.md#ranked-list--track-g) ·
[Stage 29 decision](../naics-evaluation-data-stage-29-findings.md#1-decision)

## Intent and approaches

Give readers one place in the shared protocol to find which CPS aggregates they can
describe, which estimates and limitations to report, and what would have to happen
before a scored use. O21 covers job-change flows under R7.2. The conditions serve
reports on the CPS flows themselves and keep this evidence outside embedder development
and evaluation. [Source specification, R7 and R8](../embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs)

| Approach | Trade-off |
| --- | --- |
| **Approved — one concise CPS section, with provenance in this design and the findings** | Evidence, assignment and conditions have one authoritative home after approval. Readers can follow links for the calibration and replay details. |
| Document the section and all supporting analysis together in the shared protocol | Readers have one file to open. Run history and recurrence results would repeat the findings and increase the scope of concurrent edits. |

## Evidence

The Stage 29 disposition covers the selected Stage 11 original and its verified replay.
Stage 29 measured the original twice. Both measurements returned `no_cutoff` with
reason `top_band_below_level` and `cutoff` and `coverage` both null. Stage 27 authenticated
both runs separately, matched all six tables in schema, values and row order, and passed
all 12 independent checks on the replay. Those checks establish reproducibility for the
pinned inputs. [Stage 29 measurements](../naics-evaluation-data-stage-29-findings.md#4-runs) · [Stage 27 acceptance](../findings/stage-11-cps-job-change-flows.md#verified-equality-and-provenance)

Use one run per report from `derived/cps/job-flows/<RUN_ID>/` under the designated data
root. The proposal defaults to the original because Stage 29 used it. The verified
replay can stand in under its own pin. These are two realizations of the same evidence.
[Selected runs and pins](../findings/stage-11-cps-job-change-flows.md#selected-runs)

| Run ID | Detached `outputs.json` SHA-256 |
| --- | --- |
| `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `stage11_cps_job_flows_20261124_r1_replay` | `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe` |

| Product | Directed population | Policies in each of industry and occupation |
| --- | --- | --- |
| `monthly_ee` | Adjacent-month employed-to-employed links with a reported change under the dimension’s guard. Same-category moves remain in scope. | `strict`, `sensitivity` |
| `monthly_ue` | Adjacent-month unemployed-to-employed links from the last-job category to the destination category. Same-category flows remain in scope. | `strict`, `sensitivity` |
| `asec_retro` | Last year’s longest-job category to the current-job category for currently employed respondents with a category difference. | `sensitivity` |

All ten groups are descriptive. Strict monthly rows use mapped ends and documented
nonallocation. Sensitivity admits additional evidence under the Stage 11 policy. This
includes specials `9890` and `9840` where eligible, with empty candidate sets and
`special_military`. The meaning of ASEC 2026 `9890` remains unresolved. The registry
identifies Census industry 2022 and Census occupation 2018 units. Present any NAICS or
SOC candidates as mapping evidence and keep the directed estimates at the published
Census-category grain. [Product and policy definitions](cps-job-change-flows.md#products) · [Unit identity](cps-job-change-flows.md#unit-identity) · [Specials](../findings/stage-11-cps-job-change-flows.md#methodological-limits)

## Assignment

The proposed assignment is a standing read for source-side aggregate descriptions once
the approved section is in force. A reader may describe CPS flow estimates,
counts, uncertainty, sensitivity and pooled diagnostics. This role applies to the named
runs only. R8.4 bars use of the tables and quantities derived from them for training,
curriculum construction, hard-negative mining and model selection. The Stage 29 ruling
also bars embedder-vs-CPS scores in every form, including secondary scores, benchmark
comparisons and artifact rankings. The protocol assigns CPS to no selector, judge,
consuming embedder specification or evaluation split. [Stage 29 owner amendment](cps-descriptive-disposition.md#adoption-and-later-scoring) · [R8.4 and disclosure](../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)

## Conditions this repository keeps

1. **Authenticate before parsing.** Compare `outputs.json` with the detached pin for
   the selected run. Use that inventory to check byte size and SHA-256 of `report.json`
   before parsing it. Check the run ID and the recorded contracts (`cps-job-flows-v1`,
   `targets-v1`) in that report. It also supplies pooled diagnostics and distributions.
   Check byte size and SHA-256 before parsing any selected aggregate table:
   `cps_job_flows.parquet` for estimates, `cps_category_units.parquet` for labels, or
   `cps_flow_support.parquet` for support and denominators. Stop on any missing member
   or mismatch. This read uses digest verification. Full Stage 11 verification
   recomputes from source inputs. Raw CPS, `cps_linked_pairs.parquet` and replicate
   rows are outside this aggregate read. A different run or additional bundle member
   requires an approved change to the evidence entry. [Frozen bundle contract](cps-job-change-flows.md#bundle) · [Subset authentication precedent](../naics-evaluation-data-stage-29-findings.md#3-inputs)
2. **Keep the published measures and their denominators.** Identify the product,
   dimension, policy, period coverage and direction. A published `average_total`
   divides weighted cell mass by 18 adjacent-month pairs spanning January 2025 to
   September 2026, or by two ASEC years (2025 and 2026). `forward_share` divides the
   published `average_total` by the published weighted average total for eligible
   flows from that origin under the same product, dimension and policy. Preserve that
   denominator in subsets. Interpret shares as conditional destination shares among
   eligible flows. Leave absent cells and undefined shares missing. The September to
   November 2025 two-month link contributes only to diagnostics. The eight matched
   month pairs per year in Stage 29 define the recurrence check. [Stage 11 estimates](cps-job-change-flows.md#estimation) · [Monthly windows](../naics-evaluation-data-stage-29-findings.md#7-coverage-and-interpretation)
3. **Report support, uncertainty and coverage limits.** Label each report
   descriptive-only. Name its run, pin and IPUMS CPS source. Include each reported
   estimate’s `n_unweighted` (positive-weight links for monthly, positive-weight
   person records for ASEC) and its SE and method. Preserve null SEs,
   `size_gate_pending` and all applicable flags. Disclose the scope of any subset.
   Monthly bootstrap SEs omit strata and
   primary sampling units and can be too small. Guard and dependent-interviewing errors,
   missing movements into or out of the labor force, and same-employer industry
   transfers limit monthly interpretation. ASEC is an unguarded category-difference
   proxy carrying `unguarded_upper_bound`, subject to coding noise and missed
   same-category changes. All SEs are conditional on mapping and linkage. Keep pooled
   funnels pooled (`period=all`, null policy). Period support describes contributions
   to the published aggregates. The per-period funnel item remains deferred.
   Share only aggregates under R8.1 and cite IPUMS CPS under R8.2. [Stage 11 limitations](cps-job-change-flows.md#methodological-limits) · [First-build funnels](../findings/naics-evaluation-data-stage-11-findings.md#funnels-links-or-persons-by-product-and-reason) · [Deferred funnels](../deferred_items.md#23-cps-job-change-flows--2026-11-24)
4. **Keep the scoring gate closed.** Record Stage 29’s null cutoff and coverage as
   such. Recurrence measures reappearance in matched windows. Evidence of reliability
   for scoring still requires a separate assessment. Any future scored use, including
   a secondary panel, requires a separate owner decision reopening use, evidence for
   an eligibility rule within the exact proposed scope, and an approved protocol
   amendment assigning the specific role under R8.4 before any scored read. The current
   proposal supplies none of those approvals. [Stage 29 interpretation](../naics-evaluation-data-stage-29-findings.md#7-coverage-and-interpretation)

## Protocol edits applied on approval

- Add one family section, **CPS job-change flows**, to the shared protocol with the
  Evidence, Assignment and Conditions above. Add a stable `cps-job-change-flows` anchor.
  Assign the section number when applying the edit. Coordinate with the O20 ACS and
  Stage 30 BEA edits and preserve existing incoming links. [O20 organization](../evaluation-protocol-acs-targets.md#rule-2-organization) · [Stage 30](../naics-evaluation-data-roadmap.md#stages)
- Add this scoped clause to Rule 5: “For the selected Stage 11 CPS job-change flow
  bundle and verified replay, the owner-adopted V9 descriptive-only disposition
  satisfies the prerequisite for a descriptive section. The disposition confers no
  scoring eligibility.” Keep Rules 1–4 in force. Move the existing CPS disposition
  from “Families with no section” into the new section and retain the restriction for
  other CPS families. Update the protocol scope and provenance links. [Shared protocol](../evaluation-protocol.md#rules-for-every-family)
- Add pointers to the CPS section in the source spec’s evaluation-protocol roster,
  the README and Claude instructions’ CPS read guidance, and the roadmap’s O21
  record. R7.3 and V9 continue to cite the Stage 29 decision. Apply the approval as
  a documentation edit. The implementation scope ends with protocol text and pointers.

## Acceptance checks

- The two run IDs and detached pins match the Stage 27 and Stage 29 handoffs. The
  product roster lists four strict monthly and six sensitivity groups, all unscored.
- A reader can identify the exact aggregate inputs and authenticate one run without
  using source microdata. A reader can reproduce the meaning of the two measures
  from the section, including the published denominator and uncertainty limits.
- The shared protocol allows a descriptive CPS section under Rule 5, keeps all
  scoring gated, and points to the existing per-period funnel deferral. Its family
  roster and all new pointers resolve. The application diff contains Markdown only.

Design inputs were the committed findings and contracts. The design made no fresh
measurement on either bundle.
