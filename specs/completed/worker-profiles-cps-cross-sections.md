# Stage 12 worker profiles and CPS cross-sections

**Status: COMPLETE (2026-12-04)** — implemented by [Plan 33](../plans/completed/33-worker-profiles-cps-cross-sections.md). Both releases passed independent reconciliation. [Stage 12 finding](../findings/stage-12-worker-profiles-cps-cross-sections.md)

**Approved on 2026-12-01.** The owner selected the shared-level staffing
approach and approved the full design ("Yes").

## Intent and scope

Deliver the first verified worker profiles by industry and by occupation for
ACS and CPS, a CPS cross-check of the observed ACS staffing pattern, and CPS
ASEC flows between states with a job-related subset. The outputs give Stage 13
the estimates, support and evidence it needs for eligibility decisions and
cross-family verification. This is outcome O31. [Roadmap](../naics-evaluation-data-roadmap.md#december-1-stage-entries)

Apply R3 to ACS profiles, R4.4–R4.6 and R4.10–R4.12 to the CPS products, and
R5–R8 to classification, geography, output and evidence. K7–K9 define the
estimands and uncertainty methods. The profile and staffing outputs are
national. Migration uses state endpoints. Stage 12 publishes aggregate evidence
with `size_gate_pending`. Stage 13 owns the remaining V9 decisions, five-year and
vintage comparisons, and the full eight-family V12 contract. Scoring requires an
approved evaluation-protocol entry. The ACS person-level wage file serves its
separate evaluation protocol. [Source spec](../embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs) · [Methodology](../evaluation-targets-methodology.md#k7--resident-survey-estimators)

## Approaches and decision

| Staffing approach | Scope and trade-off |
| --- | --- |
| Compare equivalent native categories | Preserve finer detail where equivalence can be demonstrated. Coverage depends on which category boundaries coincide across the two surveys. |
| Compare at shared NAICS and SOC levels | Reaggregate observed weighted counts into compatible groups, then estimate each survey's shares and show coverage. This trades within-group detail for potentially broader coverage. |

The owner approved the shared-level approach. Use NAICS 2022 sectors and SOC
2018 major groups as the first declared comparison frame. These broad groups
allow both surveys' categories to contribute where their full candidate sets
resolve to one group. The native profiles and CPS staffing estimates preserve
the original categories and their mappings.

Publish one ACS profile bundle and one CPS cross-section bundle, each with an
independent run ID and detached pin. The shared-level staffing check uses the
existing ACS aggregates, so ACS profile construction and verification can be
scheduled independently. A single Stage 12 bundle would give the stage one pin
at the cost of coupling runs with different sources, verification and memory
needs.

## Selected evidence

| Use | Pinned inputs |
| --- | --- |
| ACS core profiles | Stage 7 `usa_00001` for 2023 and 2024 and Stage 8 mapping `stage8_acs_mapping_20261018_r7`; use the raw delivery position to join features and exact person/replicate weights to companion annotations. |
| ACS staffing side | Stage 9 `stage9_acs_targets_20261126_r5`; authenticate its observed staffing totals, support, replicates, report and unit registry. Select pooled core `civilian_employed` in strict and sensitivity, with the product IDs verified from the report. |
| CPS monthly profiles and staffing | Stage 7 `cps_00001`, covering January 2025 through September 2026 with October 2025 absent. Use Stage 11's original bundle `stage11_cps_job_flows_20261124_r1` for `cps_category_units.parquet` and the corresponding classifications and flag rules. |
| CPS state migration | Stage 7 `cps_00002` with the 2025 and 2026 ASEC samples, and Stage 5 `stage5_geography_20261014` for the 50-state and DC endpoint frame. |
| Shared staffing frame | The selected Stage 4 `stage4_v11_20261013_r2` NAICS/SOC nodes and paths used by those ACS and CPS registries. |

Use the run IDs and detached pins in the handoffs and measured findings. Every
run explicitly selects these inputs, authenticates each detached inventory before
trusting its member records, and checks hashes and sizes of the members it reads.
For microdata, bind the delivery XML, CSV and Parquet to the Stage 7 record and
validate exact weight and feature alignment to the raw source positions. Keep
the selected sample IDs and their order in the run record. Authenticate the
ACS r5 aggregates for the comparison as a read of existing evidence.
[Stage 7 verification](../findings/stage-7-ipums-extract-verification.md#selected-runs-software-and-preservation) ·
[ACS r5 pin](../plans/completed/24-acs-targets-first-build.md#handoff-to-later-stages) ·
[Stage 11 and upstream pins](../findings/stage-11-cps-job-change-flows.md#selected-runs) ·
[Geography reference](../findings/stage-5-geography-reference-build.md)

Put Stage 12 adapters and estimators in new modules. Reuse the pinned helpers
for delivery selection, row alignment, category validation, weight parsing,
household draws and output validation. Preserve the software identities of
selected upstream verifiers, including lockfile and installed dependencies.
Freeze the feature and migration rule versions and the delivered DDI evidence
for each code, flag domain and sentinel used. Authenticate the CPS earnings
documentation in a scoped reference receipt or a checked-in public rule table
with source snapshots. Any necessary public reference acquisition uses its own
authorized command. Builds and verification run offline.

## Worker profiles

### Universes and feature membership

Build separate native industry and occupation profiles using the respective
Stage 8 and Stage 11 unit registries. For ACS use the Stage 9 civilian-employed
current-job and private wage-and-salary comparison universes. For CPS use
civilian-employed respondents age 16 or older with `ELIGORG=1`, `MISH` 4 or 8,
and positive `EARNWT`. Both surveys describe records with usable category and
feature values, with a distinct eligible denominator for each feature. The CPS
hourly profile additionally requires `PAIDHOUR=2` and a usable hourly wage.
Hours, age, sex and education in the CPS profile describe the same eligible
earner-study population with the relevant valid feature. [ACS universes](../acs-targets.md#universes) · [IPUMS earner study](https://cps.ipums.org/cps/outgoing_rotation_notes.shtml)

Apply the source's adopted strict evidence policy to `QEMPSTAT` and the `QIND`
or `QOCC` flag for the profile's code axis. Require `QCLASSWK` for the ACS
private universe.
A flag or unusable code on the other axis does not affect a one-axis profile.
Require affirmative nonallocation evidence from each applicable feature flag
in strict. Sensitivity includes applicable records with assigned, edited,
carried-forward or unavailable evidence and reports their inclusion reasons.
Use the DDI to separate unavailable and not-in-universe values. A missing
flag means unavailable evidence. Report the loss of each feature's support by
source, period, code axis and policy, including features without enough evidence
for a strict result. Military specials stay diagnostic.

| Feature | ACS core | CPS monthly earner study |
| --- | --- | --- |
| Education and sex shares | Released `EDUCD` and `SEX` categories | Released `EDUC` and `SEX` categories |
| Age shares | Valid `AGE`, grouped as 16–24, 25–34, 35–44, 45–54, 55–64, 65+, and under 16 if present in the adopted worker universe | Same bins from CPS `AGE`, starting at 16 |
| Field-of-degree shares | Separate `DEGFIELD` and `DEGFIELD2` distributions among respondents with a valid field in the respective slot. Report each slot's coverage. Apply `QDEGFIELD` to both as documented in the delivery. | Source feature unavailable |
| Wage quantiles | `INCWAGE_CPIU_2010`, for the prior 12 months. Check applicability and sentinel codes on `INCWAGE` first. Include valid zero wages and count them separately. | Rounded `EARNWEEK2` and `HOURWAGE2`, separate nominal-dollar quantiles. Check each item's universe and remove its NIU sentinel. |
| Usual-hours quantiles | Usual weekly hours from `UHRSWORK` | Usual main-job weekly hours from `UHRSWORK1`, with “Hours vary” recorded separately |
| Worked-weeks quantiles | `WKSWORK2` as the six ordered published bands. The value is a band index and the registry carries its week interval. | Source feature unavailable |

Use the feature encodings above and quantiles at 0.25, 0.50 and 0.75. Use
source-specific feature IDs and keep released labels, pay units, periods and
topcode information in the registry. For the hourly wage profile, strict
requires affirmative evidence for both wage and hourly-pay status.
Preserve the ACS source's released annual wage and hours edits. ACS annual
income and CPS current pay answer different questions. The CPS weekly series
uses its released rounded values. For hourly pay, obtain each month's topcode
from its highest non-NIU `HOURWAGE2` in the full authenticated delivery before
subgroup filters. Require an identified cap for every analyzed month and record
the monthly maxima and their minimum as exact cents. Apply that minimum as
the hourly ceiling for every month and report how much support it changes.
[IPUMS hourly topcodes](https://cps.ipums.org/cps/hourly_earnings_topcodes.shtml) ·
[Hourly pay](https://cps.ipums.org/cps-action/variables/hourwage2) ·
[Weekly earnings](https://cps.ipums.org/cps-action/variables/EARNWEEK2)

### Estimation and support

Pool ACS `PERWT` and each of the 80 numbered replicates with divisor 2.
Pool monthly CPS `EARNWT` for profiles and `WTFINL` for staffing with divisor
20. These divisors apply to weighted support and totals. Ratios and quantiles
are invariant to this common scaling. An unweighted count is the number of
contributing person-year or person-month positions, including repeated
respondents where applicable. Record support by delivery component.

Estimate a category share as its weighted count divided by eligible feature
weight within the code group. A quantile uses the first ordered value whose
cumulative mass reaches the requested fraction of positive total mass. Sum
mass at tied values exactly before searching, including for each replicate.
In a signed ACS replicate, retain every signed weight and apply this same
first-crossing rule when total mass is positive. The resulting curve can
decrease. Report the number of groups and replicates with a decreasing step,
and how many groups would lose their SE under a rule requiring every replicate
curve to be monotone. A nonpositive replicate total means an undefined quantile.

Compute ACS SEs as the square root of `4/80` times the sum of squared
replicate deviations from the point estimate. For all CPS monthly measures,
take the sorted distinct positive `CPSID` households across the pooled
labor-force delivery as the sampling frame. Each of 200 bootstrap replicates
draws as many households as the frame contains, with replacement, using the
Stage 11 seed and algorithm. Use the sample standard deviation across the
replicate estimates. Reuse the same household multiplicities across endpoints
and products. Label monthly SEs `bootstrap_approximate` and record the frame
and seed. Count any eligible record with unavailable or invalid cluster
identity and fail the monthly build if one exists.

Recompute each entire estimator with its replicate weights or bootstrap
multiplicities on fixed membership. Retain signed finite replicate shares,
as in Stage 9. An undefined point has a support reason and produces no target
row. A defined point with any undefined replicate retains its support with
null SE, `se_method=none` and the replicate IDs and reasons. Use the entire
declared replicate series for a defined SE. [K9](../evaluation-targets-methodology.md#k9--uncertainty-support-and-reliability-gate) · [Stage 9 support](../acs-targets.md#support-and-undefined-estimates) · [Stage 11 bootstrap](cps-job-change-flows.md#standard-errors)

## CPS staffing check

1. Build native CPS industry × occupation monthly average employment totals
   and industry-conditional occupation shares. Use current-job
   civilian-employed persons age 16 or older with usable codes on both axes
   and positive `WTFINL`. Apply Stage 11's current-field employment and
   classification evidence for strict, with the same substantive base in
   sensitivity. As in Stage 11, retain documented military code specials in
   native sensitivity only, flagged `special_military`, when the row meets the
   civilian-employment rule and the other endpoint is usable. Include their
   mass in the native sensitivity denominator and report it as a loss in the
   shared rollup. Use all selected months, including September 2026.
2. Use the native ACS r5 totals and their replicate numerators. For each native
   category in each survey, traverse the pinned paths from its full nonempty
   candidate set. Assign its entire mass to a sector or major group only if
   every candidate resolves to that one node. A category spanning several
   nodes, a special, or an unavailable mapping contributes to a separately
   counted exclusion. Keep native-unit and mapping evidence in the registry.
3. For each survey and evidence policy, sum all admitted pair masses on the
   declared shared frame and recompute each sector's denominator across that
   frame. Apply the same rollup to each ACS replicate and CPS bootstrap draw.
   Report retained and pre-rollup eligible weighted mass and record counts
   overall and by loss reason. Give a sector breakdown where the industry is
   assignable, plus the total with unassignable industry. Document remaining
   differences in age, source coverage, codes and evidence rules.
4. Compare the two shares where both surveys have defined supported cells.
   Give the two point estimates and SEs, denominators, support, and CPS minus
   ACS in percentage points. Report the number and mass of cells with
   evidence from one source only. Leave an absent source cell missing. Keep
   every admitted destination in the share denominator even when its pair has
   evidence from just one source. The comparison is descriptive across survey
   periods and uses neither an agreement threshold nor an embedder score.

## ASEC interstate migration

Publish 2025 and 2026 separately. Each estimate describes a move from state of
residence on March 1 of the prior year (`MIGSTA1`) to residence at interview
(`STATEFIP`). Include persons age 1 or older with `MIGRATE1=5`, distinct valid
endpoints in the pinned 50-state and DC frame, and positive `ASECWT`. The
primary population covers eligible interstate
movers across employment statuses. A job-related move is a record whose
primary reason `WHYMOVE` is 04, 05, 06 or 08. These include moves to look for
work or after losing work, and responses for minors can reflect a household
adult's reason. Missing reason affects subset membership and its diagnostics.
[R4.10–R4.11](../embedding-evaluation-data-spec.md#r4--cps-microdata-through-ipums-cps) ·
[IPUMS migration status](https://cps.ipums.org/cps-action/variables/MIGRATE1) ·
[IPUMS move reason](https://cps.ipums.org/cps-action/variables/WHYMOVE)

Report strict and sensitivity for the full flow and job-related subset.
After checking substantive applicability, strict requires `QMIGRAT1=0`,
`QMIGST1B=0` and `QMIGRAT1G` in `{0,2,3,4,5}`. Interpret the zero values in
the applicable universe, because the DDI labels also cover NIU. `QMIGRAT1G=1`
indicates prior state assignment, while values 2–5 describe substate changes
and remain visible in diagnostics. Strict job-related flows additionally
require `QWHYMOVE=0`. The delivery has no quality flag for the current household
state. Sensitivity retains assigned and unavailable-evidence records after
the same substantive checks.

Estimate weighted totals and origin-conditional forward shares for each
population. The denominator for a job-related share is the sum of eligible
job-related moves out of that origin. Use all 160 numbered person replicates
with factor `4/160`, retaining signed weights. Annual products use divisor 1
and keep the survey year and the one-year lookback visible. Report excluded
movement types, endpoint failures, missing reason and each quality-flag class,
plus weighted counts of the four job-related reasons by year and policy.

## Outputs and acceptance

- Each immutable bundle publishes sorted `targets-v1` Parquet rows, a typed
  unit and feature registry, support and replicate estimates, eligibility
  diagnostics, `inputs.json`, `report.json` and a detached-pin inventory.
  Profile rows use `feature:<type>:<value>` in `unit_b`. Quantile measures
  identify the probability, and their support describes the entire eligible
  feature distribution. The CPS bundle adds the paired staffing comparison.
  Keep raw records and identifiers inside the local build workspace.
- Provide explicit offline build and verify entry points with a data root, run
  ID and required upstream pins. Build into staging and publish after validation.
  Refuse occupied output names. Verify detached output identity, schemas, sorted
  unique keys, inputs, membership, counts, weights, estimates and uncertainty.
  Reuse the existing contract and atomic publication patterns. [Target contract](../../src/embedding_data/target_contract.py)
- Extend the offline fixture chain to exercise every Stage 12 product through
  the normal entry points. Cover different code sets resolving to one group,
  unassignable and one-sided staffing cells, pay cap/sentinel/feature separation,
  tied and signed quantiles, household repeats, state and reason exclusions, and
  a recomputed estimate under every replicate type. Keep the fixture offline
  and credential-free. Prove input/pin and unsupported geographies fail closed.
- Require a verified real-data run for each bundle. Independently reconstruct
  representative profile statistics and the full shared-frame staffing and
  state migration tables, including totals, shares and replicate or bootstrap
  SEs, from the authenticated inputs. Report the sampling or enumeration design,
  exact coverage and any discrepancy resolution. Show each product's counts,
  denominator coverage, exclusions and SE availability separately, and record
  wall time, peak memory and bundle size. Give Stage 13 the run pins,
  comparability limits and support distributions in the finding and plan handoff.
- Follow the repository's host rule and owner checkpoints before production
  writes. For full-data ACS use the Stage 9 guard's process check, 24 GiB
  footprint limit and disk floors. The plan chooses bounded batch sizes and
  proves the profile estimator fits before a full run. [Host rule](../../CLAUDE.md#conventions) ·
  [ACS production handoff](../plans/completed/24-acs-targets-first-build.md#handoff-to-later-stages)

## Rollout

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 12 — on plan
completion, tick the stage and re-validate later stages against what shipped.

Use `writing-plans` in a fresh session against this approved design. The plan
chooses module names, fixture layout, batching, and a bounded first measurement
before the verified production builds.
