# Stage 13 remaining core evaluation verification

**Status: COMPLETE (2026-12-05).** The owner approved the targeted comparator design on December 4, 2026. The publication, independent reconciliation and lineage are recorded in the [Stage 13 finding](../findings/stage-13-remaining-core-evaluation-verification.md).
[Stage 13 and O32](../naics-evaluation-data-roadmap.md#december-1-stage-entries)

## Intent and approaches

Close the original eight-family offline contract, record the eligibility
dispositions still open after Stages 28 and 29, measure targeted five-year ACS
comparisons, decide where the optional 2022 comparator applies, and publish
IPUMS citations with the aggregate evidence. [Source requirements](../embedding-evaluation-data-spec.md)

| Approach | Scope and trade-off |
| --- | --- |
| Targeted comparison, selected by the owner | Measure the five-year sample where the annual core falls short. Record the applicability of the optional 2022 comparison. Production effort follows an observed support or reliability gap. |
| Build both comparators | Also measure a descriptive 2022 panel on a declared common classification frame. This adds a second production calculation whose interpretation depends on coverage and on changes between periods. |

Use a Stage 13 evidence publication with its own run ID, pinned inputs and
detached inventory. Preserve historical publications and their pins. Keep
protocol openings and scoring outside this stage. Apply R8.1 and R8.4 to all
reads and outputs. The person-level ACS wage analysis follows its separate
protocol. [Evaluation protocol](../evaluation-protocol.md)

## Inputs and authentication

| Evidence | Accepted selection |
| --- | --- |
| ACS worker profiles | `data/derived/acs/worker-profiles/stage12_acs_worker_profiles_20261202_r1` · `068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3` |
| CPS profiles, staffing and ASEC mobility | `data/derived/cps/cross-sections/stage12_cps_cross_sections_20261202_r1` · `f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf` |
| Earlier core evidence | Selected Stage 6 ITA area mix and Stage 10 ITA establishment evidence, Stage 9 ACS r5 targets and Stage 11 CPS job-change flows. Read the existing V9 decisions for those products. |
| ACS comparator inputs | Stage 7 verified `usa_00003` (`us2024c`) and `usa_00002` (`us2022a`), with the selected Stage 8 r7 mapping and pinned native registries. |

Take the pins for earlier runs from their acceptance records. Verify each
detached `outputs.json` before parsing it. Check the inventory's hashes and
byte sizes for the two Stage 12 publications in full, and authenticate the
earlier manifests and consumed members before use. Record the pins, applicable
schemas and exact projections. Select source-specific periods and map endpoints
using the pinned typed registries. [Stage 12 handoff](../findings/stage-12-worker-profiles-cps-cross-sections.md#stage-13-handoff)
· [Stage 7 verification](../findings/stage-7-ipums-extract-verification.md)
· [Stage 8 acceptance](../findings/stage-8-acs-codes-area-allocation.md)
· [Stage 6 acceptance](../findings/stage-6-ita-area-mix-build.md)
· [Stage 10 acceptance](../findings/stage-10-ita-establishment-targets.md)
· [Stage 28 ACS decisions and inputs](../naics-evaluation-data-stage-28-findings.md)
· [Stage 29 CPS decisions and inputs](../naics-evaluation-data-stage-29-findings.md)

## V9 eligibility and uncertainty

Carry forward the existing ITA decisions and the exact Stage 28 and 29
dispositions. Calibrate the Stage 12 native ACS and monthly CPS profiles,
native monthly CPS staffing, and each annual CPS ASEC all-mover and job-related
population. Keep the shared staffing comparison descriptive. A decision record
identifies source, family, estimand, policy, universe, frame, vintage and period.
Use the existing V9 adoption procedure for a count minimum, a measured
precision screen where the owner authorizes one, or a reasoned deferral.
[R7.3 and V9](../embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs)
· [ITA V9 decisions](../findings/v9-ita-naics-minimum-counts.md)
· [Shared staffing design](worker-profiles-cps-cross-sections.md#cps-staffing-check)

Join targets to native pooled support using the full statistic key with frame.
The target projection drops `se_method` from its key for this join and adds
`frame=native`. Support adds record kind and component. Replicates add
replicate ID. Use `(unit_type, unit)` for registry endpoints and
`(source, feature)` for features. Check key uniqueness and target coverage.
Keep support-only cells and null-SE reasons. Component rows carry pooled status
fields, so measure their support using their own counts and exact weights.
[Table keys](../../src/embedding_data/worker_profile_estimation.py)
· [Bundle contract](../../src/embedding_data/worker_profile_contract.py)

Report cell and denominator counts, exact selected weights, zero and undefined
support, and the distribution of support across components and the pool. Count
one distribution denominator across categorical endpoints or quantiles. Report
estimates, reliability and coverage for strict and sensitivity separately.
Keep the 2023 and 2024 ACS components, the 20 observed monthly CPS components
with October 2025 absent, and the 2025 and 2026 ASEC lookbacks. Treat repeated
CPS person-month positions as positions, and retain household bootstrap
uncertainty.

Recompute uncertainty on the complete series, retaining signed survey weights
and undefined replicate IDs. Use `4/80` times squared deviations from the
point for ACS and `4/160` for ASEC. Use sample variance across the common CPS
household draws with denominator 199. Apply the documented weight divisors to
pooled weight and mass. Pair shared staffing by policy and typed sector and
major-group endpoints, then use each survey's own `sector_major` support and
series. Preserve the single-sided source denominator and count this frame
separately from native staffing. [Uncertainty and staffing evidence](../findings/stage-12-worker-profiles-cps-cross-sections.md#population-denominator-and-uncertainty)

Relate support to replicate precision and retained groups, cells and mass.
Show coverage as count thresholds vary, including groups with zero, one,
or at least two retained endpoints where that margin applies.
For positive totals and shares, report relative SE alongside absolute SE.
Report absolute uncertainty in meaningful feature units for quantiles and
replicate band changes for worked weeks. Keep zero, tied and null estimates
visible. Treat component recurrence as a diagnostic. Candidate decisions
specify which endpoints and denominators they govern, show their coverage and
record the owner decision before any eligibility label is adopted. Original
Stage 12 flags remain part of the pinned evidence.

## R3.2 targeted five-year comparison

Screen the Stage 9 r5 ACS staffing, area mix, commuting and migration
products and the Stage 12 ACS worker profiles. After V9 adjudication and
before calculating five-year estimates, freeze the candidate keys and
reasons from the annual-core evidence. A cell qualifies when a substantively
available estimand has zero eligible denominator support, or when the cell
fails an adopted count or precision rule. A missing SE qualifies when the
adopted precision rule requires a defined SE. The estimand, policy and
endpoint frame must also be reproducible in `us2024c`. Record the
disposition of each product scope, including deferred or descriptive scopes
with no applicable numerical rule. Retain every qualified cell in the
selection ledger and run the measurement for the entire frozen selection.

For each admitted cell, estimate the same quantity on all five `MULTYEAR`
components and on `MULTYEAR IN (2023, 2024)` from that delivery. Display both
panels side by side with their point estimate, uncertainty, counts,
denominators, support flags and source periods. Show the separate annual
2023–2024 result as the selection evidence. Retain either or both undefined
sides with reasons. If the selection is empty or all comparisons are
undefined, record the measured coverage and reasons in the finding.

Keep delivered five-year person weights and all 80 signed replicate weights
on their released scale for both panels. Shares and quantiles use their
matched panel domains. An annual-average total requires a documented
comparable weight interpretation, otherwise record the reason it is
inapplicable. For each admissible difference, use corresponding signed
replicates from the same delivery so the calculation reflects the shared
records. For strict panels exclude records with source industry recoding
or source geography recoding for any endpoint the estimand uses, in addition
to its existing flag rules. Keep the recoded evidence in sensitivity under
the registered eligibility rules. Report the actual eligible components by
panel, policy and cell. Label any strict panel with equal component support
to its 2023–2024 counterpart as having no additional component support.
The requested period label alone cannot establish increased support.
[R3.2](../embedding-evaluation-data-spec.md#r3--acs-microdata-through-ipums-usa)
· [Stage 7 weighting evidence](../findings/stage-7-ipums-extract-verification.md)
· [Census PUMS accuracy and documentation](https://www.census.gov/programs-surveys/acs/microdata/documentation/2024.html)

## R3.3 optional 2022 comparator

Record an applicability decision using the pinned 2022 delivery and mapping
evidence. Identify outcomes and endpoint frames with comparable units under
2017 and 2022 NAICS. Where a common group exists only through mapped
candidates, retain the full candidate set and count ambiguous and unmapped
groups and support. Document comparability of SOC, PUMA, universe, period
and weights. The 2022 response period differs from the 2023–2024 core. A
descriptive comparison would reflect both the period and the classification
change. Record applicable and inapplicable scopes with reasons. This stage
ends the optional comparator work at that disposition. [R3.3](../embedding-evaluation-data-spec.md#r3--acs-microdata-through-ipums-usa)
· [R5 classification rules](../embedding-evaluation-data-spec.md#r5--industry-and-occupation-codes)

## V12 offline contract

Run the five existing raw-to-target fixture paths in one reproducible offline
check. Enforce the external-access guard from fixture setup through
verification. Clear credentials and record zero network, environment-file and
live-client access, including Stage 12 upstream setup. Allow the explicit
mock transport used to prepare fixture references, and intercept external
connections throughout. Use fixture inputs and temporary output paths.
Record the exact command, tree,
runtime and results by family. Verify manifests through public interfaces.

| Fixture | Original V12 families |
| --- | --- |
| `test_target_contract_v12.py::test_ita_raw_to_target_contract_offline` | ITA area mix |
| `test_ita_establishment_v12.py::test_ita_establishment_raw_to_target_offline` | Text–code pairs, co-ownership |
| `test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable` | Staffing, area mix, commuting, migration |
| `test_cps_flow_v12.py::test_raw_to_job_flows_is_offline_and_replayable` | Job-change flows |
| `test_worker_profile_bundles.py::test_offline_stage12_chain` | Worker profiles, CPS staffing, ASEC migration |

The fixture acceptance covers raw delivery, Parquet conversion, code parsing,
geography allocation where applicable, target estimation and manifest
verification. Report real-data findings under their production pins.
[V12 requirement](../embedding-evaluation-data-spec.md#verification)

## R8.2 citation manifests

Use the citation text and versions in the authenticated delivery DDI for
IPUMS USA 16.0 (DOI `10.18128/D010.V16.0`) and CPS 13.0
(DOI `10.18128/D030.V13.0`). Include the underlying Census Bureau and
Bureau of Labor Statistics acknowledgments as applicable. Add README
citations. Publish a Stage 13 machine-readable citation manifest that
records each consumed IPUMS aggregate publication's run ID, detached
inventory pin, source collection and contributing samples. Include both
collections where an output uses the ACS–CPS comparison. List the manifest
and all new comparator outputs in the Stage 13 detached inventory.
[IPUMS USA citation](https://usa.ipums.org/usa/cite.shtml)
· [IPUMS CPS version record](https://www.ipums.org/projects/ipums-cps/d030.V13.0)

## Acceptance and execution

The Stage 13 finding records the accepted V9 decisions by estimand, the
eight-family V12 result, each matched five-year result or applicability reason,
the 2022 disposition, the citation manifest and its pin, and the measured
costs. An independent calculation checks the comparator selection, both
panels' denominators and points, and paired uncertainty on the selected
scope. Record exact commands and lineage, and make the new publication
verifiable from its detached inventory. Follow the repository test and
host checks before a production operation. Obtain the owner's production
go-ahead for each write and use fresh run and control directories.
[Repository rules](../../CLAUDE.md#task-checks-and-integration)
· [Host checks](../../README.md#stage-12-worker-profiles-and-cps-cross-sections)

After design approval, use writing-plans to stage the fixture work, eligibility
measurements, comparator selection and execution, citation manifests, and
acceptance. Reuse the existing estimator and bundle contracts where they
preserve the specified semantics.
