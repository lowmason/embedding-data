# Stage 13 remaining core evaluation verification

The production build, detached verification, and independent reconciliation of `stage13_core_verification_20261205_r1` passed on December 5, 2026. The release contains the frozen annual selection, both five-year panels, paired uncertainty, V9 and V12 evidence, the 2022 applicability disposition, and IPUMS citations. These results satisfy the O32 exit criteria. [Stage 13 design](../completed/remaining-core-evaluation-verification.md) · [Plan 34](../plans/completed/34-remaining-core-evaluation-verification.md) · [Roadmap](../naics-evaluation-data-roadmap.md#december-1-stage-entries)

The release is `derived/stage13/core-verification/stage13_core_verification_20261205_r1` under the production data root. The detached SHA-256 of `outputs.json` is `3fef8cf615259611a1aa2c99f1eafde44341bdc06c079ca9f2026224a21deb07`. The read-only verifier returned `status=verified` with the same run ID and pin. The publication contains aggregate data and provenance. The existing evaluation protocol and the use restrictions in R8.1 and R8.4 govern access and scoring. [Evaluation protocol](../evaluation-protocol.md) · [Source requirements](../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)

## V9 decisions and coverage

On December 5, the owner adopted `n_unweighted ≥ 20` for 12 strict native ACS worker-profile shares. The rule covers age bands (`acs_age`), educational attainment (`acs_educd`) and sex (`acs_sex`) in each combination of the civilian-employed and private wage-and-salary populations and the native industry and occupation axes. The owner deferred a numeric gate for the other 168 native scopes and kept shared `sector_major` staffing descriptive. The published `v9_decisions.json` gives each native scope's full key, decision ID, reason, annual run and inventory pin, and the calibration digest. Existing Stage 12 target flags and earlier ITA, Stage 28 ACS and Stage 29 CPS dispositions remain the source evidence. [Stage 12 inputs](stage-12-worker-profiles-cps-cross-sections.md#stage-13-handoff) · [Stage 28 decisions](../naics-evaluation-data-stage-28-findings.md#1-decision) · [Stage 29 decision](../naics-evaluation-data-stage-29-findings.md#1-decision)

The floor retains 26,109 of 38,795 defined points. Across the 12 scopes, at least 97.905% of origins retain one or more endpoints, at least 90.286% retain two or more, and at least 98.681% of pooled cell weight is retained. The largest scope-level p90 relative SE among retained points was 23.435%. The RSE percentile describes uncertainty among retained points. The adopted rule tests cell count.

| Strict population | Native origin | Feature | Defined | Retained | Origins with ≥1 | Origins with ≥2 | Weight retained |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Civilian employed | Industry | Age | 1,542 | 1,530 | 100.00% | 100.00% | 99.99% |
| Civilian employed | Industry | Education | 5,133 | 3,010 | 100.00% | 99.61% | 99.43% |
| Civilian employed | Industry | Sex | 514 | 514 | 100.00% | 100.00% | 100.00% |
| Civilian employed | Occupation | Age | 3,146 | 3,048 | 100.00% | 100.00% | 99.95% |
| Civilian employed | Occupation | Education | 8,342 | 4,449 | 100.00% | 99.24% | 99.06% |
| Civilian employed | Occupation | Sex | 1,050 | 1,025 | 100.00% | 95.24% | 99.99% |
| Private wage and salary | Industry | Age | 1,494 | 1,474 | 100.00% | 99.60% | 99.99% |
| Private wage and salary | Industry | Education | 4,896 | 2,756 | 100.00% | 99.20% | 99.23% |
| Private wage and salary | Industry | Sex | 498 | 498 | 100.00% | 100.00% | 100.00% |
| Private wage and salary | Occupation | Age | 3,136 | 2,864 | 97.90% | 96.38% | 99.85% |
| Private wage and salary | Occupation | Education | 7,994 | 3,947 | 97.90% | 95.43% | 98.68% |
| Private wage and salary | Occupation | Sex | 1,050 | 994 | 99.05% | 90.29% | 99.96% |

| Native domain | Scopes | Adopted | Deferred | Zero SE | Null SE |
| --- | ---: | ---: | ---: | ---: | ---: |
| ACS worker profiles | 112 | 12 | 100 | 16,773 | 45 |
| CPS monthly worker profiles | 48 | 0 | 48 | 2,717 | 794 |
| CPS monthly staffing | 4 | 0 | 4 | 0 | 16 |
| 2025 CPS ASEC migration | 8 | 0 | 8 | 28 | 0 |
| 2026 CPS ASEC migration | 8 | 0 | 8 | 21 | 0 |

`v9_calibration.json` records each scope's pooled and component support, zeros, ties, null reasons, relative SE for positive totals and shares, and absolute quantile SE in the release's units. It includes a count grid at 1, 2, 5, 10, 20, 30, 50, 100 and 200, and records replicate changes in ordered weeks-worked bands. The pooled inventory contains 398,614 defined native points, 107 native support-only keys and 3,470 descriptive shared-staffing side-statistics. It accounts for 49,915,720 replicate rows, with zero SE reconciliation discrepancies. The eight shared staffing scopes cover 878 paired keys, of which 857 have both sources and 21 have ACS only. Each side uses its own survey denominator.

Annual ACS pools 2023 and 2024 with weight divisor 2 and uses 80 signed replicates with variance multiplier `4/80`. Monthly CPS pools 20 observed months through September 2026, with October 2025 absent, and uses divisor 20 and sample variance over 200 common household draws with denominator 199. CPS ASEC keeps the 2025 and 2026 lookbacks separate with divisor 1 and uses 160 signed replicates with multiplier `4/160`. Position and weight counts may recur across measures. Monthly CPS counts person-month positions, and the household procedure estimates uncertainty under the specified bootstrap. [Stage 12 methods](stage-12-worker-profiles-cps-cross-sections.md#population-denominator-and-uncertainty)

## V12 offline contract

Five raw-to-publication fixture paths passed in a credential-stripped process on the exact production candidate. The guard recorded zero network, environment-file and live-client attempts, including Stage 12 upstream fixture setup. The fixtures exercise delivery, conversion, classification, geography where applicable, target estimation and detached manifest verification. The V12 wall time was 718.183 seconds. [V12 contract](../completed/remaining-core-evaluation-verification.md#v12-offline-contract)

| Passing fixture | Original families exercised |
| --- | --- |
| `test_target_contract_v12.py::test_ita_raw_to_target_contract_offline` | Area mix |
| `test_ita_establishment_v12.py::test_ita_establishment_raw_to_target_offline` | Text–code pairs, co-ownership |
| `test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable` | Staffing, area mix, commuting, migration |
| `test_cps_flow_v12.py::test_raw_to_job_flows_is_offline_and_replayable` | Job-change flows |
| `test_worker_profile_bundles.py::test_offline_stage12_chain` | Worker profiles, staffing, migration |

The clean commit was `cd9f966851dc9569fa5ce96703769a84344d60aa` and its tree was `f67a9736571c0fb75dc391fa93a2fe50d73c80bd`. The full offline suite passed 12,481 tests in 1,459.32 seconds at 97% coverage. The integration receipt SHA-256 is `0d2ad85c9079a5bd750188ba060c9581b7dff6e7f7643e912a67128f68589d69`. Behave passed two scenarios and ten steps. The lock check passed with 63 packages. The fixture process used Python 3.14.0 and two Polars threads.

## R3.2 targeted five-year comparison

The selector froze the annual-core shortfall roster before opening the five-year observations. Exactly 19 of 212 annual scopes admitted keys. The applicability ledger records each scope's annual population, rule, compatibility, partition counts and any nonconcrete denominators.

| Annual screen partition | Statistics |
| --- | ---: |
| Admitted | 748,995 |
| Inapplicable annual-total weight interpretation | 8,996,842 |
| No adopted numerical rule | 8,382,438 |
| Within the adopted rule | 116,070 |
| Nonconcrete denominator | 44 |
| **All annual statistics** | **18,244,389** |

Among admitted keys, 85,478 were below an adopted count and 663,517 were outside adopted precision. The independent controls check matched each scope's admit count and verified 4,662 frozen typed endpoint mappings for canonical identity, structure and consistency across uses. The publication retains the original annual estimates, rule evidence, reasons, flags and full candidate sets.

The two estimates use the same delivery `usa_00003` and `us2024c`, with 7,456,212 delivered positions across 2020–2024 and 3,206,859 in its internal 2023–2024 panel. Both use the released point weight and all 80 signed weights on their delivered scale. The recent panel uses `MULTYEAR IN (2023, 2024)`, since delivered `YEAR` is 2024 for the entire file. The paired difference is full minus recent. Its SE uses the 80 within-delivery replicate differences centered on the point difference and multiplied by `4/80` in the variance calculation. The two panels contribute their own eligibility, cells, denominators, counts, weights and component support. Strict rules exclude the relevant industry and endpoint-geography recodes. [R3.2 design](../completed/remaining-core-evaluation-verification.md#r32-targeted-five-year-comparison)

All 748,995 comparison rows have defined panel points, a defined paired difference and a defined paired SE. The publication contains 59,919,600 paired replicate rows. All admitted rows use strict universes. The selected Stage 9 measures are forward shares, and the selected worker-profile measures are shares. The table shows the range of component counts with eligible denominator support. Every recent panel had two such components.

| Family and view | Strict population | Selected, paired point and SE defined | Full components | Same components as recent |
| --- | --- | ---: | ---: | ---: |
| Area mix, canonical | Civilian employed | 180,361 | 3 | 0 |
| Area mix, observed | Civilian employed | 390,786 | 2–3 | 139,271 |
| Commuting, observed | Civilian employed | 38,824 | 3 | 0 |
| Commuting, observed | Private wage and salary | 33,968 | 3 | 0 |
| Migration, observed | Civilian employed | 29,688 | 2–3 | 328 |
| Migration, observed | Private wage and salary | 25,397 | 2–3 | 283 |
| Staffing, canonical | Civilian employed | 339 | 2 | 339 |
| Staffing, observed | Civilian employed | 36,946 | 2 | 36,946 |
| Worker profile, native | Civilian employed | 6,151 | 2–5 | 2,135 |
| Worker profile, native | Private wage and salary | 6,535 | 2–5 | 2,160 |
| **Total** | | **748,995** | | **181,462** |

All staffing comparisons and 181,462 keys overall have the same eligible denominator component years in both panels. Use the recorded component years to identify where the full panel adds support. The release carries separate cell and denominator component years and the count, weight, point and SE for each panel side by side for every selected key. Interpret the results within the frozen annual-core shortfall domain.

The unweighted quantiles below summarize the selected keys within each family.
All values are percentage points. The paired difference is the full share minus the recent share.

| Family | Difference p10 | Difference median | Difference p90 | Absolute difference p90 | Paired SE median | Paired SE p90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Area mix | -0.116 | -0.002 | 0.083 | 0.187 | 0.038 | 0.209 |
| Commuting flow | -0.188 | -0.034 | 0.133 | 0.304 | 0.070 | 0.356 |
| Migration flow | -0.711 | -0.079 | 0.111 | 0.965 | 0.155 | 1.108 |
| Staffing pattern | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| Worker profile | -0.292 | 0.000 | 0.285 | 0.726 | 0.053 | 0.920 |

## R3.3 optional 2022 comparator

The 2022 applicability disposition uses `usa_00002`, sample `us2022a`, with 1,575,420 delivered positions and response year 2022. The original Parquet SHA-256 is `b6ffab7bd974f72b4fbc913f261779f5ce3145a915849bf92e946bb6b649240d` and the Stage 8 companion SHA-256 is `6ee43cfcb420f65b24e16cce35479d905f2de6e85606bda80b88955f857122e1`. It uses the Stage 4 code registry `stage4_v11_20261013_r2` under pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`. The evidence records `PERWT` and all 80 signed replicate weight fields at a one-year divisor of 1. The 2023–2024 core pools two years. A descriptive comparison would combine the change in response period and industry classification. [R3.3 design](../completed/remaining-core-evaluation-verification.md#r33-optional-2022-comparator)

Of 269 observed NAICS 2017 categories, seven covering 18,984 positions have exact reversible detailed 2022 mappings. The other 262 covering 1,556,436 positions have a common 2022 sector. Of all 269 categories, 197 covering 1,240,947 positions have multiple detailed candidates. The remaining 72 have one detailed candidate, including the seven reversible scalar cases. The inventory had zero unmapped or cross-sector categories. It retains the complete candidate paths and distinguishes a shared sector from a detailed scalar. SOC 2018 support consists of 377 detailed categories covering 1,025,104 positions, 151 native categories covering 546,911, and the documented special covering 3,405. The 2022 PUMA vintage is 2020. Applicable residence, workplace and migration PUMA support covers 1,575,420, 1,542,648 and 190,129 positions, respectively.

| Annual family | Applicable 2022 scopes | Inapplicable 2022 scopes | Contributing positions per applicable scope |
| --- | ---: | ---: | ---: |
| Area mix | 36 | 28 | 10,482–1,286,807 |
| Commuting | 8 | 0 | 690,641–1,286,807 |
| Migration | 8 | 4 | 145,798–185,054 |
| Staffing | 4 | 12 | 9,956–15,923 |
| Worker profiles | 56 | 56 | 39,567–1,561,054 |
| **Total** | **112** | **100** | |

Applicable scopes include compatible native endpoints, explicitly supported SOC detail, reversible scalar subsets, and positive county or metro membership. Each row retains its distinct universe, policy, period and measure. The common-sector alternative is recorded for industry frames that require bridging. Missing `QMIGRAT1` makes the four strict annual migration scopes inapplicable. The county and metro diagnostics use positive membership under 2020 population factors, the 2025 county inventory and the July 2023 metro delineation. They count positions without applying crosswalk weights. `vintage_disposition.json` also records the separate suppressed migration endpoint for the 2022 component of `us2024c`. Stage 13 ends the optional comparator at the documented applicability disposition.

## Independent reconciliation

The independent checker exited 0 against the published run and detached output digest. It wrote the 8,763-byte `result.json` under `stage13-controls/audit-20261205-r1` with SHA-256 `2d9ecb5280e6f05bbd8e206ab771474df5e9e21089b6b1d4483f847e1458c429`. All 103 check categories matched, for a total of 1,022,378,177 matches. The discrepancy map and diagnostic examples were empty.

| Check group | Categories | Expected and matched in each category |
| --- | ---: | ---: |
| Comparison and replicate table row counts | 2 | 1 |
| Exact annual selection, copied annual evidence, full and recent panel fields, and paired point and SE | 85 | 748,995 |
| Exact replicate IDs, both panel values and masses, paired differences and status reasons | 16 | 59,919,600 |

The checker regenerated the exact annual roster and independently recomputed the panel memberships, counts, denominators, point estimates and paired signed uncertainty. Exact checks cover discrete values, counts, decimal weights and statuses. Applicable floating fields use the tolerance `abs(expected - observed) ≤ 1e-8 + 1e-12 × abs(expected)`. The internal audit phases took 1.388 seconds for authentication, 653.167 for selection, and 1,438.845 for panels. The internal total was 2,093.497 seconds.

## Provenance, inventory and citations

| Selector key | Accepted run ID | Detached SHA-256 |
| --- | --- | --- |
| `ita_area` | `stage6_ita_area_mix_20261014_1000_csv` | `084292b6835eb09ce27ecc4a3aef03a6f43bfe7b39b815665c29190a431e2473` |
| `ita_establishment` | `stage10_ita_establishment_20261116_r1` | `e19b0d58f61f106c3994aa6fe51f4fb71244188145dd90f8cccaa8dc8a8b09df` |
| `ipums` | `stage7_ipums_verification_20261015_r2` | `db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc` |
| `mapping` | `stage8_acs_mapping_20261018_r7` | `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` |
| `acs_r5` | `stage9_acs_targets_20261126_r5` | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
| `cps_flows` | `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `acs_profiles` | `stage12_acs_worker_profiles_20261202_r1` | `068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3` |
| `cps_sections` | `stage12_cps_cross_sections_20261202_r1` | `f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf` |

The exact selector digest is `daf9bbb165c0bcda07135051c98e9c0e3cf1ba8d9a8dff26b841713058a1c005`. The detached `controls.json` SHA-256 for `stage13-controls/controls-20261205-r1` is `3a19a825778ad141aafc7e5270b9811e92a80b8bd9e39a49c0ca207e1d0d87d7`. Its five member pins and byte counts agree with the copies of the frozen controls in the release. `inputs.json` stores the original UTF-8 selector and controls-manifest text and their digests. `outputs.json` authenticates all other release members and records ordered schemas for the three Parquet tables. The release including its inventory is 1,403,434,274 bytes.

| Member | Bytes | Rows | SHA-256 |
| --- | ---: | ---: | --- |
| `citations.json` | 26,450 | | `8831c1547e8bd0b6c34893a030fb5a4689df10219f5669890e94343362646c2f` |
| `five_year_comparison.parquet` | 75,888,217 | 748,995 | `498962a92205428787add35e64c1f730a754566ca9fea5015f649bb52f5307b1` |
| `five_year_replicates.parquet` | 1,294,594,938 | 59,919,600 | `d948395d1359ae2240a8fcf211dafde8deb67c6afee6cae7f3fb51b549d690f6` |
| `inputs.json` | 2,720 | | `e338e1b7a8e458a8b9c564635a2fc304372b2e636ca8f8de4e0bc0baa3519bec` |
| `outputs.json` | 8,874 | | `3fef8cf615259611a1aa2c99f1eafde44341bdc06c079ca9f2026224a21deb07` |
| `r32_applicability.json` | 405,302 | | `efaf57beaebec563d0ab104a251930f9da3f1783c063228d1b792a2fe3d6131e` |
| `report.json` | 1,696 | | `8e9620e214d3fbd22cababce20e85f4b8ef830bf101de2c3f1530dccc84b5146` |
| `selection.parquet` | 20,003,204 | 748,995 | `f04c15df8496d762ddeb74986d141763d9cf4b13c286e3804e7430489db9efda` |
| `v12.json` | 2,580 | | `d6d8c7d715ad7a33edab0a00e9c676a9d7009b321f45e26a04910669416459d0` |
| `v9_calibration.json` | 11,548,445 | | `68df15d48168d6ad4fb1b0ff1547238079d38379949c6fc080b4636d0e7187c4` |
| `v9_decisions.json` | 153,429 | | `efa97182bf1dc3c1d4976f55d06266c5f241a0dc7494786535d92550e91cec3f` |
| `vintage_disposition.json` | 798,419 | | `6b56c54283a71d88c55e7dfae3eb57e07d3301520955766749caa566eb2bd0b3` |

The [read-level lineage record](stage-13-input-lineage.json) is bound to the accepted output and audit digests. It records 96 authenticated members or evidence bindings, and 145 column projections across 14 phases. For each source it gives the member digest and byte length, the pinned schema when applicable, and the logical columns decoded by each operation. The record distinguishes complete-byte checks, footer checks, and row reads. Its SHA-256 is `762d579fdf8e519eda0a251556b2c5951f0a35afb90a47e655748a632e5cf5b4`. The projections are reconstructed from the exact creator code and the authenticated inventories. The append-only raw manifest is represented by the selected Stage 7 citation entries that the reads checked. A whole-file digest and length for the manifest at run time are unavailable.

The verified citation manifest contains 17 uses, 11 for IPUMS USA 16.0 and six for IPUMS CPS 13.0. Each use names its parent run and detached digest, collection, sample roster, role and delivery XML identity. ACS attribution acknowledges the U.S. Census Bureau. CPS attribution acknowledges the U.S. Census Bureau and U.S. Bureau of Labor Statistics. [IPUMS USA 16.0](https://doi.org/10.18128/D010.V16.0) · [IPUMS CPS 13.0](https://doi.org/10.18128/D030.V13.0) · [README citations](../../README.md#stage-13-core-verification)

| Delivery | Contributing uses | Authenticated XML SHA-256 |
| --- | --- | --- |
| `usa_00001` | ACS Stage 9 annual selection and Stage 12 profiles and selection on `us2023a` and `us2024a`. The migration decision uses `us2024a`. Shared and paired staffing also use the two core ACS samples. | `ce129099372484716d693c106f0cdee92f4d7c7372acd0fbcd68ae1e7c28ad7d` |
| `usa_00003` | Both five-year panels and their mapping use `us2024c`. | `3658e08209eac0bc3432f50985bd99f91b7d6991f72e4c134be6088e4bffaa22` |
| `usa_00002` | The vintage disposition and mapping use `us2022a`. | `0276884128a98e8ffbc7c230fa0666512aae833d644bbaf41dd2a99c301b5001` |
| `cps_00001` | Stage 11 monthly flows and Stage 12 native monthly products, shared staffing and paired staffing use the 20 observed monthly samples listed in the manifest. | `1cda03634b618a3551f1526432e2a60bd7d281e0fff04ba7b2398597110f4970` |
| `cps_00002` | Stage 11 ASEC evidence and Stage 12 native ASEC use `cps2025_03s` and `cps2026_03s`. | `414aff1f8c55e1801796cc71fc68eba1d3ac37c50bf7f730c0f1028c49d219ca` |

## Execution and measured cost

Each operation used a clean checkout and the locked environment. The `uv.lock` SHA-256 is `f57c3280a7c8286711bf6804ca4c02f0a19619c9db52f33941b9c5b996cba8e5`. The owner separately authorized calibration, decision and selector control writes, the build, and the independent audit in a fresh control leaf. Both host conflict commands returned exit 1 with empty output before each launch. The owner confirmed the Stage 9 freeze window was closed for the authorized production operations. [Host rules](../../README.md#stage-12-worker-profiles-and-cps-cross-sections)

| Operation | Host check UTC on December 5 | Wall s | Peak child RSS B | Sampled scratch peak B |
| --- | --- | ---: | ---: | ---: |
| V9 calibration | 13:24:51 | 91.270 | 876,707,840 | 11,548,445 |
| Annual selection and controls | 13:36:06 | 257.742 | 20,241,547,264 | 20,408,506 |
| Production build | 13:46:16 | 2,526.995 | 20,922,630,144 | 24,522,969,088 |
| Detached verification | 14:28:48 | 689.256 | 22,194,061,312 | 0 |
| Independent reconciliation | 14:56:24 | 2,094.330 | 19,397,885,952 | 7,335,182,336 |

The calibration and selector monitors report sampled scratch bytes. The build and verification monitors sampled allocated staging and dedicated native temporary storage together at three-second intervals. The build peaked at 18,422,145,024 bytes of native sort spill and a sampled low of 421,888,000,000 bytes available on the shared volume. The estimator wrote 5,862 intermediate fragments for each comparator table. The producer's internal elapsed time was 2,522.710 seconds. Calibration and build stderr recorded four sandbox CPU feature probe warnings each. The selector, verifier and audit had empty stderr. The audit used the same three-second sampling interval and left its receipt as the only file in its control directory. Its sampled free-space low was 442,368,000,000 bytes.

### Reproduce from the pinned inputs

Run from the clean creator checkout with the locked environment and explicit local root. The variables below name the original paths and evidence. For a fresh rerun use unused physical control paths, a new run ID and the required host and owner checkpoints. The original selection path was private to the execution worktree. Recover its exact bytes from the published `inputs.json` after checking both the detached inventory and that member.

```sh
ROOT=/Users/lowell/Projects/embedding-data/data
SELECTOR="$PWD/.sdd/34-remaining-core-evaluation-verification/approved-inputs.json"
RUN=stage13_core_verification_20261205_r1
CAL="$ROOT/stage13-controls/v9-calibration-20261205-r1"
DECISIONS="$ROOT/stage13-controls/v9-adoption-20261205-r1/v9_decisions.json"
SELECTION="$ROOT/stage13-controls/selection-20261205-r1"
CONTROLS="$ROOT/stage13-controls/controls-20261205-r1"
AUDIT="$ROOT/stage13-controls/audit-20261205-r1"
CAL_PIN=68df15d48168d6ad4fb1b0ff1547238079d38379949c6fc080b4636d0e7187c4
DECISION_PIN=efa97182bf1dc3c1d4976f55d06266c5f241a0dc7494786535d92550e91cec3f
CONTROLS_PIN=3a19a825778ad141aafc7e5270b9811e92a80b8bd9e39a49c0ca207e1d0d87d7
OUTPUT_PIN=3fef8cf615259611a1aa2c99f1eafde44341bdc06c079ca9f2026224a21deb07

pgrep -fl 'embedding_data|embedding-data'
pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'

POLARS_MAX_THREADS=2 uv run --offline --locked python -m embedding_data.stage13 calibrate \
  --data-dir "$ROOT" --selection "$SELECTOR" --control-dir "$CAL"
uv run --offline --locked python -m embedding_data.stage13 select \
  --data-dir "$ROOT" --selection "$SELECTOR" --control-dir "$SELECTION" \
  --calibration "$CAL/v9_calibration.json" --calibration-sha256 "$CAL_PIN" \
  --decisions "$DECISIONS" --decisions-sha256 "$DECISION_PIN"
uv run --offline --locked python -m embedding_data.stage13 build "$RUN" \
  --data-dir "$ROOT" --selection "$SELECTOR" --control-dir "$CONTROLS" \
  --controls-sha256 "$CONTROLS_PIN"
uv run --offline --locked python -m embedding_data.stage13 verify "$RUN" \
  --data-dir "$ROOT" --outputs-sha256 "$OUTPUT_PIN"
uv run --offline --locked python scripts/reconcile_stage13.py "$RUN" \
  --data-dir "$ROOT" --outputs-sha256 "$OUTPUT_PIN" --control-dir "$AUDIT"
```

The recipe below reproduces the selector in a fresh file. Set `PUBLISHED` to the accepted release directory, `OUTPUT_PIN` to its recorded detached digest, and `SELECTOR` to an unused destination in an existing physical directory.

```sh
uv run --offline --locked python - "$PUBLISHED" "$OUTPUT_PIN" "$SELECTOR" <<'PYTHON'
from hashlib import sha256
import json
from pathlib import Path
import sys

publication, pin, output = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
inventory = (publication / "outputs.json").read_bytes()
assert sha256(inventory).hexdigest() == pin
record = json.loads(inventory)["inputs.json"]
payload = (publication / "inputs.json").read_bytes()
assert len(payload) == record["size"] and sha256(payload).hexdigest() == record["sha256"]
inputs = json.loads(payload)
selector = inputs["selector"].encode("utf-8")
assert sha256(selector).hexdigest() == inputs["selector_sha256"]
with output.open("xb") as stream:
    stream.write(selector)
PYTHON
```

The control assembler copies the five authenticated members to a fresh physical directory outside `raw` and `derived` and writes the sorted inventory of exact SHA-256 and byte length. The release's `inputs.json` preserves the manifest text and all five frozen members are in the release.

```sh
uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose
uv run --locked behave
uv lock --check
env -i PATH="$PATH" TMPDIR="$TMPDIR" UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache \
  POLARS_MAX_THREADS=2 PYTHON_DOTENV_DISABLED=1 \
  uv run --offline --locked --no-env-file pytest -q -p no:cacheprovider \
  tests/test_target_contract_v12.py::test_ita_raw_to_target_contract_offline \
  tests/test_ita_establishment_v12.py::test_ita_establishment_raw_to_target_offline \
  tests/test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable \
  tests/test_cps_flow_v12.py::test_raw_to_job_flows_is_offline_and_replayable \
  tests/test_worker_profile_bundles.py::test_offline_stage12_chain
```
