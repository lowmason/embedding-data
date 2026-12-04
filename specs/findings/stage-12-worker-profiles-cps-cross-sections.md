# Stage 12 worker profiles and CPS cross-sections

By December 4, 2026, both O31 aggregate bundles passed a full offline replay and a separately implemented source reconciliation. Stage 13 can use their support, uncertainty and diagnostics to assess eligibility. Every target carries `size_gate_pending`. A source comparison or a successful reconciliation supplies no scoring threshold.

| Bundle and directory under `data/` | Accepted run | Detached SHA-256 of `outputs.json` | Files | Published bytes |
| --- | --- | --- | --- | --- |
| `derived/acs/worker-profiles` | `stage12_acs_worker_profiles_20261202_r1` | `068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3` | 9 | 196,066,596 |
| `derived/cps/cross-sections` | `stage12_cps_cross_sections_20261202_r1` | `f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf` | 10 | 286,357,584 |

Each run directory is the named parent plus the run ID. The ACS bundle contains national profiles of civilian-employed workers and the private wage-and-salary subset. The CPS bundle contains national earner-study profiles, staffing and descriptive cross-survey comparisons, and annual directed state-to-state migration flows. They are separate inputs. CPS staffing reads the Stage 9 ACS r5 aggregates directly.

The [Stage 13 handoff](#stage-13-handoff) gives the downstream interfaces, reproducible selections and remaining gates.

## Population, denominator and uncertainty

The ACS core delivery `usa_00001` contains 1,598,838 person-year records in 2023 and 1,608,021 in 2024 (3,206,859 total). The native axis supplies the industry or occupation universe independently. Strict profiles require applicable unallocated employment, axis and feature evidence, with class-of-worker evidence for the private universe. Sensitivity retains assigned evidence under the same substantive rules. Each category share uses the weight of records eligible for its own feature as denominator. For a distribution, combine mass at tied values and take the first crossing at 25%, 50% and 75% of positive mass. Pool ACS `PERWT` and each numbered replicate with divisor 2. Replicate SE is the square root of `(4/80) × Σ(rep − point)²`.

Education, sex, age and first/second fields of degree use released category shares. The wage variable is inflation-adjusted annual income over the prior 12 months. It preserves released edits and valid zeroes. Age uses the groups 16–24, 25–34, 35–44, 45–54, 55–64 and 65+, with under-16 retained if eligible in ACS. Usual weekly hours and the six ordered worked-weeks bands use quantiles. The weeks value is an interval index. Its endpoints are in `features.parquet`. The applicable feature flags and the two degree-slot denominators differ. A missing second field does not remove a first-field observation.

The monthly CPS delivery `cps_00001` contains 922,115 person-month records. The profile population is civilian employed, age 16+, eligible for the earner study (`ELIGORG=1`, `MISH` 4 or 8) with positive `EARNWT`. Monthly staffing covers civilian-employed workers across rotations and uses `WTFINL`. Monthly weights have divisor 20. For both products a fixed sorted frame of 165,896 distinct positive household identifiers underlies 200 draws of frame size with replacement, with the same multiplicities across periods, groups and products (`random.Random(20261123).choices`). Published SEs for these draws are bootstrap approximations, computed as the sample standard deviation of the 200 replicate estimates (denominator 199). Monthly CPS reports separate nominal rounded weekly and hourly earnings, age, education, sex and main-job usual hours. Hourly pay requires hourly-paid status and a usable wage. Hours that vary are reported separately. Degree slots and worked weeks are unavailable for both axes and policies.

ASEC delivery `cps_00002` contains 276,854 person records. Use `ASECWT`, divisor 1 and all 160 numbered replicate weights, separately for each March year. The unnumbered replicate helper is excluded. Each origin's forward-share denominator is its weighted total in that population, year and policy. The job-related subset uses its own origin totals. Signed weights enter the survey-replicate SE with factor `4/160`.

Unweighted support counts contributing positions. A record can contribute to more than one axis, policy, feature or population. Within one configuration, first-exclusion counts partition the source, while retained-evidence flags can overlap. Pooled and component rows are alternative views. Do not add across those dimensions.

## Worker profile support and loss

The tables use one denominator per represented native category. For categorical features count the denominator once across endpoints. For the three quantiles use their common median-statistic denominator. Count zero-support represented categories in the distribution. The p50 and p90 are nearest ranks of unweighted counts across represented categories. A component can have zero records in a pooled category.

In the strict CPS hourly-pay pool the median industry category had 24 records (p90 158), and the median occupation category had 13 (p90 96). Three of 258 industries and 18 of 525 occupations had zero support. Sensitivity medians rose to 143 and 68 with no zero categories. In the strict ACS civilian occupation profile for the second degree field, the median was 58 (p90 534) with seven of 525 categories empty. Sensitivity gave 73 (p90 654) and five empty. These differences directly affect Stage 13 feature-level eligibility.

Counts below distinguish the source population, the eligible base and the feature-specific retained population. Exact weights are available as decimal strings in the pinned support and diagnostics tables. Dividing raw weights by two or twenty gives the corresponding pooled contribution.

<details>
<summary>ACS pooled native category support by universe, axis, policy and feature</summary>

| Universe | Axis | Policy | Feature | Base n | Selected n | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| civilian_employed | industry | sensitivity | age | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | sensitivity | degfield | 3,179,388 | 1,293,908 | 257 | 0 | 27 | 1,288 | 12,771 | 143,904 |
| civilian_employed | industry | sensitivity | degfield2 | 3,179,388 | 152,873 | 257 | 0 | 2 | 142 | 1,514 | 15,336 |
| civilian_employed | industry | sensitivity | educd | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | sensitivity | incwage_cpiu_2010 | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | sensitivity | sex | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | sensitivity | uhrswork | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | sensitivity | wkswork2 | 3,179,388 | 3,179,388 | 257 | 0 | 181 | 3,752 | 27,552 | 209,203 |
| civilian_employed | industry | strict | age | 2,598,840 | 2,588,965 | 257 | 0 | 148 | 3,078 | 22,436 | 176,134 |
| civilian_employed | industry | strict | degfield | 2,598,840 | 1,030,772 | 257 | 0 | 21 | 1,048 | 10,077 | 118,594 |
| civilian_employed | industry | strict | degfield2 | 2,598,840 | 125,650 | 257 | 0 | 2 | 111 | 1,251 | 12,817 |
| civilian_employed | industry | strict | educd | 2,598,840 | 2,575,157 | 257 | 0 | 149 | 3,072 | 22,316 | 175,956 |
| civilian_employed | industry | strict | incwage_cpiu_2010 | 2,598,840 | 2,364,816 | 257 | 0 | 133 | 2,887 | 20,548 | 163,484 |
| civilian_employed | industry | strict | sex | 2,598,840 | 2,598,703 | 257 | 0 | 149 | 3,087 | 22,517 | 176,619 |
| civilian_employed | industry | strict | uhrswork | 2,598,840 | 2,526,219 | 257 | 0 | 145 | 3,044 | 21,944 | 171,889 |
| civilian_employed | industry | strict | wkswork2 | 2,598,840 | 2,543,120 | 257 | 0 | 145 | 3,052 | 22,164 | 172,783 |
| civilian_employed | occupation | sensitivity | age | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | sensitivity | degfield | 3,179,388 | 1,293,908 | 525 | 0 | 6 | 662 | 6,238 | 62,647 |
| civilian_employed | occupation | sensitivity | degfield2 | 3,179,388 | 152,873 | 525 | 5 | 0 | 73 | 654 | 7,405 |
| civilian_employed | occupation | sensitivity | educd | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | sensitivity | incwage_cpiu_2010 | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | sensitivity | sex | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | sensitivity | uhrswork | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | sensitivity | wkswork2 | 3,179,388 | 3,179,388 | 525 | 0 | 159 | 2,106 | 16,617 | 97,429 |
| civilian_employed | occupation | strict | age | 2,571,716 | 2,562,103 | 525 | 0 | 131 | 1,690 | 13,191 | 81,703 |
| civilian_employed | occupation | strict | degfield | 2,571,716 | 1,026,364 | 525 | 0 | 5 | 492 | 4,934 | 51,602 |
| civilian_employed | occupation | strict | degfield2 | 2,571,716 | 125,238 | 525 | 7 | 0 | 58 | 534 | 6,210 |
| civilian_employed | occupation | strict | educd | 2,571,716 | 2,548,611 | 525 | 0 | 125 | 1,689 | 12,966 | 81,675 |
| civilian_employed | occupation | strict | incwage_cpiu_2010 | 2,571,716 | 2,346,431 | 525 | 0 | 116 | 1,539 | 11,766 | 76,528 |
| civilian_employed | occupation | strict | sex | 2,571,716 | 2,571,577 | 525 | 0 | 132 | 1,700 | 13,240 | 81,959 |
| civilian_employed | occupation | strict | uhrswork | 2,571,716 | 2,503,160 | 525 | 0 | 130 | 1,656 | 12,745 | 80,322 |
| civilian_employed | occupation | strict | wkswork2 | 2,571,716 | 2,518,417 | 525 | 0 | 128 | 1,663 | 12,837 | 81,027 |
| private_wage_salary | industry | sensitivity | age | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | sensitivity | degfield | 2,346,499 | 885,347 | 249 | 0 | 25 | 931 | 10,067 | 76,173 |
| private_wage_salary | industry | sensitivity | degfield2 | 2,346,499 | 104,577 | 249 | 0 | 1 | 99 | 1,169 | 8,492 |
| private_wage_salary | industry | sensitivity | educd | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | sensitivity | incwage_cpiu_2010 | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | sensitivity | sex | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | sensitivity | uhrswork | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | sensitivity | wkswork2 | 2,346,499 | 2,346,499 | 249 | 0 | 122 | 3,301 | 22,940 | 148,856 |
| private_wage_salary | industry | strict | age | 1,874,328 | 1,866,926 | 249 | 0 | 92 | 2,667 | 17,550 | 114,549 |
| private_wage_salary | industry | strict | degfield | 1,874,328 | 694,889 | 249 | 0 | 18 | 704 | 7,801 | 59,304 |
| private_wage_salary | industry | strict | degfield2 | 1,874,328 | 84,892 | 249 | 1 | 0 | 79 | 943 | 6,755 |
| private_wage_salary | industry | strict | educd | 1,874,328 | 1,856,019 | 249 | 0 | 88 | 2,662 | 17,420 | 113,317 |
| private_wage_salary | industry | strict | incwage_cpiu_2010 | 1,874,328 | 1,699,325 | 249 | 0 | 77 | 2,461 | 16,212 | 104,182 |
| private_wage_salary | industry | strict | sex | 1,874,328 | 1,874,231 | 249 | 0 | 93 | 2,676 | 17,614 | 115,275 |
| private_wage_salary | industry | strict | uhrswork | 1,874,328 | 1,829,730 | 249 | 0 | 90 | 2,635 | 17,132 | 111,816 |
| private_wage_salary | industry | strict | wkswork2 | 1,874,328 | 1,839,375 | 249 | 0 | 92 | 2,647 | 17,189 | 112,416 |
| private_wage_salary | occupation | sensitivity | age | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | sensitivity | degfield | 2,346,499 | 885,347 | 525 | 0 | 1 | 381 | 4,490 | 42,768 |
| private_wage_salary | occupation | sensitivity | degfield2 | 2,346,499 | 104,577 | 525 | 13 | 0 | 41 | 435 | 5,195 |
| private_wage_salary | occupation | sensitivity | educd | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | sensitivity | incwage_cpiu_2010 | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | sensitivity | sex | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | sensitivity | uhrswork | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | sensitivity | wkswork2 | 2,346,499 | 2,346,499 | 525 | 0 | 10 | 1,478 | 11,587 | 65,259 |
| private_wage_salary | occupation | strict | age | 1,853,714 | 1,846,488 | 525 | 0 | 6 | 1,139 | 9,546 | 54,063 |
| private_wage_salary | occupation | strict | degfield | 1,853,714 | 691,680 | 525 | 0 | 1 | 284 | 3,526 | 35,345 |
| private_wage_salary | occupation | strict | degfield2 | 1,853,714 | 84,575 | 525 | 18 | 0 | 30 | 342 | 4,346 |
| private_wage_salary | occupation | strict | educd | 1,853,714 | 1,835,925 | 525 | 0 | 6 | 1,138 | 9,451 | 54,062 |
| private_wage_salary | occupation | strict | incwage_cpiu_2010 | 1,853,714 | 1,685,302 | 525 | 0 | 5 | 1,069 | 8,560 | 50,973 |
| private_wage_salary | occupation | strict | sex | 1,853,714 | 1,853,616 | 525 | 0 | 6 | 1,142 | 9,645 | 54,224 |
| private_wage_salary | occupation | strict | uhrswork | 1,853,714 | 1,812,200 | 525 | 0 | 6 | 1,122 | 9,316 | 53,450 |
| private_wage_salary | occupation | strict | wkswork2 | 1,853,714 | 1,820,699 | 525 | 0 | 6 | 1,125 | 9,392 | 53,789 |

</details>

<details>
<summary>CPS pooled native category support by universe, axis, policy and feature</summary>

| Universe | Axis | Policy | Feature | Base n | Selected n | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| earner_study | industry | sensitivity | age | 195,803 | 195,803 | 258 | 0 | 5 | 241 | 1,680 | 13,197 |
| earner_study | industry | sensitivity | earnweek2 | 195,803 | 195,803 | 258 | 0 | 5 | 241 | 1,680 | 13,197 |
| earner_study | industry | sensitivity | educ | 195,803 | 195,803 | 258 | 0 | 5 | 241 | 1,680 | 13,197 |
| earner_study | industry | sensitivity | hourwage2 | 195,803 | 108,628 | 258 | 0 | 5 | 143 | 941 | 8,966 |
| earner_study | industry | sensitivity | sex | 195,803 | 195,803 | 258 | 0 | 5 | 241 | 1,680 | 13,197 |
| earner_study | industry | sensitivity | uhrswork1 | 195,803 | 187,468 | 258 | 0 | 5 | 233 | 1,579 | 12,771 |
| earner_study | industry | strict | age | 189,815 | 185,636 | 258 | 0 | 5 | 228 | 1,591 | 12,662 |
| earner_study | industry | strict | earnweek2 | 189,815 | 134,540 | 258 | 0 | 4 | 164 | 1,135 | 9,458 |
| earner_study | industry | strict | educ | 189,815 | 187,365 | 258 | 0 | 5 | 231 | 1,597 | 12,813 |
| earner_study | industry | strict | hourwage2 | 189,815 | 19,473 | 258 | 3 | 0 | 24 | 158 | 1,414 |
| earner_study | industry | strict | sex | 189,815 | 189,652 | 258 | 0 | 5 | 233 | 1,626 | 12,910 |
| earner_study | industry | strict | uhrswork1 | 189,815 | 180,587 | 258 | 0 | 5 | 223 | 1,522 | 12,454 |
| earner_study | occupation | sensitivity | age | 195,803 | 195,803 | 525 | 0 | 5 | 125 | 1,026 | 5,584 |
| earner_study | occupation | sensitivity | earnweek2 | 195,803 | 195,803 | 525 | 0 | 5 | 125 | 1,026 | 5,584 |
| earner_study | occupation | sensitivity | educ | 195,803 | 195,803 | 525 | 0 | 5 | 125 | 1,026 | 5,584 |
| earner_study | occupation | sensitivity | hourwage2 | 195,803 | 108,628 | 525 | 0 | 1 | 68 | 528 | 3,302 |
| earner_study | occupation | sensitivity | sex | 195,803 | 195,803 | 525 | 0 | 5 | 125 | 1,026 | 5,584 |
| earner_study | occupation | sensitivity | uhrswork1 | 195,803 | 187,468 | 525 | 0 | 4 | 118 | 977 | 5,401 |
| earner_study | occupation | strict | age | 188,433 | 184,413 | 525 | 0 | 5 | 118 | 972 | 5,287 |
| earner_study | occupation | strict | earnweek2 | 188,433 | 134,126 | 525 | 0 | 4 | 88 | 676 | 3,911 |
| earner_study | occupation | strict | educ | 188,433 | 186,111 | 525 | 0 | 5 | 117 | 975 | 5,344 |
| earner_study | occupation | strict | hourwage2 | 188,433 | 19,444 | 525 | 18 | 0 | 13 | 96 | 725 |
| earner_study | occupation | strict | sex | 188,433 | 188,276 | 525 | 0 | 5 | 119 | 990 | 5,394 |
| earner_study | occupation | strict | uhrswork1 | 188,433 | 179,338 | 525 | 0 | 3 | 112 | 930 | 5,201 |

</details>

Pooled products also preserve the component support from which they were built. The appendix reports the full per-component distribution by feature, axis and policy. For ACS its units are annual person records, and for CPS they are monthly person records.

<details>
<summary>ACS eligible base and strict employment, class and axis losses by component</summary>

| Year | Universe | Axis | Policy | Eligible base | Outside civilian | Outside private | Employment allocated | Class allocated | Axis allocated |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | civilian_employed | industry | sensitivity | 1,584,841 | 13,997 | 0 | 0 | 0 | 0 |
| 2023 | civilian_employed | industry | strict | 1,298,877 | 13,997 | 0 | 171,373 | 0 | 114,591 |
| 2023 | civilian_employed | occupation | sensitivity | 1,584,841 | 13,997 | 0 | 0 | 0 | 0 |
| 2023 | civilian_employed | occupation | strict | 1,284,753 | 13,997 | 0 | 171,373 | 0 | 128,715 |
| 2023 | private_wage_salary | industry | sensitivity | 1,171,341 | 13,997 | 413,500 | 0 | 0 | 0 |
| 2023 | private_wage_salary | industry | strict | 937,994 | 13,997 | 413,500 | 129,168 | 16,284 | 87,895 |
| 2023 | private_wage_salary | occupation | sensitivity | 1,171,341 | 13,997 | 413,500 | 0 | 0 | 0 |
| 2023 | private_wage_salary | occupation | strict | 927,455 | 13,997 | 413,500 | 129,168 | 16,542 | 98,176 |
| 2024 | civilian_employed | industry | sensitivity | 1,594,547 | 13,474 | 0 | 0 | 0 | 0 |
| 2024 | civilian_employed | industry | strict | 1,299,963 | 13,474 | 0 | 174,739 | 0 | 119,845 |
| 2024 | civilian_employed | occupation | sensitivity | 1,594,547 | 13,474 | 0 | 0 | 0 | 0 |
| 2024 | civilian_employed | occupation | strict | 1,286,963 | 13,474 | 0 | 174,739 | 0 | 132,845 |
| 2024 | private_wage_salary | industry | sensitivity | 1,175,158 | 13,474 | 419,389 | 0 | 0 | 0 |
| 2024 | private_wage_salary | industry | strict | 936,334 | 13,474 | 419,389 | 131,256 | 16,436 | 91,132 |
| 2024 | private_wage_salary | occupation | sensitivity | 1,175,158 | 13,474 | 419,389 | 0 | 0 | 0 |
| 2024 | private_wage_salary | occupation | strict | 926,259 | 13,474 | 419,389 | 131,256 | 16,889 | 100,754 |

</details>

<details>
<summary>ACS first feature losses and valid zero wages, pooled across the two years</summary>

| Universe | Axis | Policy | Feature | First feature exclusion counts and retained valid zero wages |
| --- | --- | --- | --- | --- |
| civilian_employed | industry | sensitivity | degfield | not_applicable 1,885,480 |
| civilian_employed | industry | sensitivity | degfield2 | not_applicable 3,026,515 |
| civilian_employed | industry | sensitivity | incwage_cpiu_2010 | valid_zero_wage 171,773 |
| civilian_employed | industry | strict | age | QAGE:allocated 9,875 |
| civilian_employed | industry | strict | degfield | QDEGFIELD:allocated 81,765, not_applicable 1,486,303 |
| civilian_employed | industry | strict | degfield2 | QDEGFIELD:allocated 9,928, not_applicable 2,463,262 |
| civilian_employed | industry | strict | educd | QEDUC:edited 23,683 |
| civilian_employed | industry | strict | incwage_cpiu_2010 | QINCWAGE:allocated 234,024, valid_zero_wage 134,275 |
| civilian_employed | industry | strict | sex | QSEX:allocated 137 |
| civilian_employed | industry | strict | uhrswork | QUHRSWOR:allocated 72,621 |
| civilian_employed | industry | strict | wkswork2 | QWKSWORK2:allocated 55,720 |
| civilian_employed | occupation | sensitivity | degfield | not_applicable 1,885,480 |
| civilian_employed | occupation | sensitivity | degfield2 | not_applicable 3,026,515 |
| civilian_employed | occupation | sensitivity | incwage_cpiu_2010 | valid_zero_wage 171,773 |
| civilian_employed | occupation | strict | age | QAGE:allocated 9,613 |
| civilian_employed | occupation | strict | degfield | QDEGFIELD:allocated 79,185, not_applicable 1,466,167 |
| civilian_employed | occupation | strict | degfield2 | QDEGFIELD:allocated 9,717, not_applicable 2,436,761 |
| civilian_employed | occupation | strict | educd | QEDUC:edited 23,105 |
| civilian_employed | occupation | strict | incwage_cpiu_2010 | QINCWAGE:allocated 225,285, valid_zero_wage 133,698 |
| civilian_employed | occupation | strict | sex | QSEX:allocated 139 |
| civilian_employed | occupation | strict | uhrswork | QUHRSWOR:allocated 68,556 |
| civilian_employed | occupation | strict | wkswork2 | QWKSWORK2:allocated 53,299 |
| private_wage_salary | industry | sensitivity | degfield | not_applicable 1,461,152 |
| private_wage_salary | industry | sensitivity | degfield2 | not_applicable 2,241,922 |
| private_wage_salary | industry | strict | age | QAGE:allocated 7,402 |
| private_wage_salary | industry | strict | degfield | QDEGFIELD:allocated 54,580, not_applicable 1,124,859 |
| private_wage_salary | industry | strict | degfield2 | QDEGFIELD:allocated 6,627, not_applicable 1,782,809 |
| private_wage_salary | industry | strict | educd | QEDUC:edited 18,309 |
| private_wage_salary | industry | strict | incwage_cpiu_2010 | QINCWAGE:allocated 175,003 |
| private_wage_salary | industry | strict | sex | QSEX:allocated 97 |
| private_wage_salary | industry | strict | uhrswork | QUHRSWOR:allocated 44,598 |
| private_wage_salary | industry | strict | wkswork2 | QWKSWORK2:allocated 34,953 |
| private_wage_salary | occupation | sensitivity | degfield | not_applicable 1,461,152 |
| private_wage_salary | occupation | sensitivity | degfield2 | not_applicable 2,241,922 |
| private_wage_salary | occupation | strict | age | QAGE:allocated 7,226 |
| private_wage_salary | occupation | strict | degfield | QDEGFIELD:allocated 52,845, not_applicable 1,109,189 |
| private_wage_salary | occupation | strict | degfield2 | QDEGFIELD:allocated 6,488, not_applicable 1,762,651 |
| private_wage_salary | occupation | strict | educd | QEDUC:edited 17,789 |
| private_wage_salary | occupation | strict | incwage_cpiu_2010 | QINCWAGE:allocated 168,412 |
| private_wage_salary | occupation | strict | sex | QSEX:allocated 98 |
| private_wage_salary | occupation | strict | uhrswork | QUHRSWOR:allocated 41,514 |
| private_wage_salary | occupation | strict | wkswork2 | QWKSWORK2:allocated 33,015 |

</details>

<details>
<summary>CPS national profile base, feature losses and clipped hourly observations</summary>

| Axis / policy | Stage or feature | Counts across 20 months |
| --- | --- | --- |
| industry/strict | base | QEMPSTAT:allocated 1,095, QIND:allocated 2,444, QIND:edited 438, QIND:longitudinal 2,011, eligible_base 189,815, outside_civilian_universe 38,269, outside_earner_study 688,043 |
| industry/strict | cps_age | QAGE:allocated 438, QAGE:longitudinal 3,741, selected 185,636 |
| industry/strict | cps_sex | QSEX:allocated 13, QSEX:edited 105, QSEX:longitudinal 45, selected 189,652 |
| industry/strict | cps_educ | QEDUC:allocated 501, QEDUC:longitudinal 1,949, selected 187,365 |
| industry/strict | cps_earnweek2 | QEARNWEE:allocated 55,275, selected 134,540 |
| industry/strict | cps_hourwage2 | QHOURWAG:allocated 35,996, QPAIDHOU:edited 64, QPAIDHOU:unavailable 49,526, common_ceiling_applied 979, not_paid_hourly 84,756, selected 19,473 |
| industry/strict | cps_uhrswork1 | QUHRSWORK1:allocated 722, QUHRSWORK1:edited 7, QUHRSWORK1:longitudinal 542, hours_vary 7,957, selected 180,587 |
| industry/sensitivity | base | eligible_base 195,803, outside_civilian_universe 38,269, outside_earner_study 688,043 |
| industry/sensitivity | cps_age | selected 195,803 |
| industry/sensitivity | cps_sex | selected 195,803 |
| industry/sensitivity | cps_educ | selected 195,803 |
| industry/sensitivity | cps_earnweek2 | selected 195,803 |
| industry/sensitivity | cps_hourwage2 | common_ceiling_applied 3,232, not_paid_hourly 87,175, selected 108,628 |
| industry/sensitivity | cps_uhrswork1 | hours_vary 8,335, selected 187,468 |
| occupation/strict | base | QEMPSTAT:allocated 1,095, QOCC:allocated 3,290, QOCC:edited 974, QOCC:longitudinal 2,011, eligible_base 188,433, outside_civilian_universe 38,269, outside_earner_study 688,043 |
| occupation/strict | cps_age | QAGE:allocated 419, QAGE:longitudinal 3,601, selected 184,413 |
| occupation/strict | cps_sex | QSEX:allocated 14, QSEX:edited 104, QSEX:longitudinal 39, selected 188,276 |
| occupation/strict | cps_educ | QEDUC:allocated 480, QEDUC:longitudinal 1,842, selected 186,111 |
| occupation/strict | cps_earnweek2 | QEARNWEE:allocated 54,307, selected 134,126 |
| occupation/strict | cps_hourwage2 | QHOURWAG:allocated 35,416, QPAIDHOU:edited 63, QPAIDHOU:unavailable 49,469, common_ceiling_applied 974, not_paid_hourly 84,041, selected 19,444 |
| occupation/strict | cps_uhrswork1 | QUHRSWORK1:allocated 667, QUHRSWORK1:edited 5, QUHRSWORK1:longitudinal 510, hours_vary 7,913, selected 179,338 |
| occupation/sensitivity | base | eligible_base 195,803, outside_civilian_universe 38,269, outside_earner_study 688,043 |
| occupation/sensitivity | cps_age | selected 195,803 |
| occupation/sensitivity | cps_sex | selected 195,803 |
| occupation/sensitivity | cps_educ | selected 195,803 |
| occupation/sensitivity | cps_earnweek2 | selected 195,803 |
| occupation/sensitivity | cps_hourwage2 | common_ceiling_applied 3,232, not_paid_hourly 87,175, selected 108,628 |
| occupation/sensitivity | cps_uhrswork1 | hours_vary 8,335, selected 187,468 |

</details>

Hourly clipping uses the lowest monthly maximum of non-NIU `HOURWAGE2` across the whole delivered source before subgroup filters. The common ceiling is 6,764 cents ($67.64). In the industry profiles it changed 979 of 19,473 strict and 3,232 of 108,628 sensitivity hourly observations. Occupation profiles clipped 974 strict and 3,232 sensitivity observations. Axes overlap. The released weekly series retains its own rounding. The monthly maxima below are cents, in delivery order. October 2025 has no sample.

| Month | Full-delivery hourly cap (¢) | Delivered n | Clipped industry strict / sensitivity | Clipped occupation strict / sensitivity |
| --- | --- | --- | --- | --- |
| 2025-01 | 7,030 | 48,398 | 50 / 176 | 51 / 176 |
| 2025-02 | 7,342 | 47,937 | 59 / 176 | 59 / 176 |
| 2025-03 | 7,373 | 46,469 | 63 / 171 | 63 / 171 |
| 2025-04 | 7,268 | 47,202 | 55 / 169 | 55 / 169 |
| 2025-05 | 7,493 | 46,614 | 51 / 168 | 50 / 168 |
| 2025-06 | 7,309 | 46,692 | 48 / 168 | 46 / 168 |
| 2025-07 | 7,398 | 46,613 | 41 / 160 | 41 / 160 |
| 2025-08 | 7,241 | 48,585 | 59 / 169 | 59 / 169 |
| 2025-09 | 7,006 | 48,338 | 54 / 190 | 54 / 190 |
| 2025-11 | 7,220 | 44,788 | 54 / 165 | 55 / 165 |
| 2025-12 | 7,630 | 44,630 | 51 / 174 | 51 / 174 |
| 2026-01 | 7,552 | 44,347 | 53 / 160 | 53 / 160 |
| 2026-02 | 7,323 | 45,445 | 59 / 169 | 58 / 169 |
| 2026-03 | 7,626 | 43,791 | 62 / 163 | 62 / 163 |
| 2026-04 | 6,764 | 45,416 | 0 / 0 | 0 / 0 |
| 2026-05 | 7,135 | 45,967 | 47 / 163 | 47 / 163 |
| 2026-06 | 7,187 | 45,349 | 42 / 174 | 41 / 174 |
| 2026-07 | 7,587 | 44,957 | 40 / 181 | 39 / 181 |
| 2026-08 | 7,659 | 45,483 | 42 / 163 | 41 / 163 |
| 2026-09 | 7,322 | 45,094 | 49 / 173 | 49 / 173 |

### Undefined SEs and signed quantiles

ACS support has 250,705 pooled availability keys. Of 250,661 defined points, 250,660 have SEs. For one sensitivity private industry second-degree share, a replicate denominator was zero. A further 44 zero-denominator second-field support keys have undefined points. These placeholders remain in support. The CPS profile has 42,061 defined points; 731 have null SEs (651 nonpositive replicate totals and 80 zero replicate denominators). It also has 63 support keys with undefined points from nonpositive totals. Native monthly staffing has 16 null SEs from zero denominators among 100,616 defined points. All 5,276 ASEC flow points and all 3,470 supported side-specific shared staffing statistics have defined SEs.

| ACS universe | Axis | Policy | Availability keys | Defined points | Defined SE | Undefined point | Defined point, null SE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| civilian_employed | industry | sensitivity | 24,078 | 24,078 | 24,078 | 0 | 0 |
| civilian_employed | industry | strict | 23,036 | 23,036 | 23,036 | 0 | 0 |
| civilian_employed | occupation | sensitivity | 42,877 | 42,872 | 42,872 | 5 | 0 |
| civilian_employed | occupation | strict | 39,754 | 39,747 | 39,747 | 7 | 0 |
| private_wage_salary | industry | sensitivity | 22,639 | 22,639 | 22,638 | 0 | 1 |
| private_wage_salary | industry | strict | 21,557 | 21,556 | 21,556 | 1 | 0 |
| private_wage_salary | occupation | sensitivity | 39,954 | 39,941 | 39,941 | 13 | 0 |
| private_wage_salary | occupation | strict | 36,810 | 36,792 | 36,792 | 18 | 0 |

Signed ACS replicate cumulative mass can decrease. The estimator still takes the first crossing when total mass is positive. A nonpositive total makes the quantile undefined, and any undefined replicate makes its SE undefined. The counts below describe distinct configurations of native unit, feature, policy, axis and universe. The three quantiles share a distribution. A monotonicity-only check would discard usable uncertainty. CPS recorded zero falling curves and zero such lost-SE groups on all 12 measured axis/policy/pay-or-hours configurations.

| ACS feature | Distribution groups | Groups with decreasing step | Group-replicates with decreasing step | Groups losing SE under monotone-only rule |
| --- | --- | --- | --- | --- |
| acs_incwage_cpiu_2010 | 3,112 | 131 | 393 | 131 |
| acs_uhrswork | 3,112 | 14 | 78 | 14 |
| acs_wkswork2 | 3,112 | 0 | 0 | 0 |



<details>
<summary>CPS pooled native profile uncertainty by axis, policy and feature</summary>

| Native axis | Policy | Feature | Defined SE | Null SE, nonpositive total | Null SE, zero denominator | Undefined point, nonpositive total |
| --- | --- | --- | --- | --- | --- | --- |
| cps_industry_category | sensitivity | cps_age | 1533 | 0 | 5 | 0 |
| cps_industry_category | sensitivity | cps_earnweek2 | 771 | 3 | 0 | 0 |
| cps_industry_category | sensitivity | cps_educ | 3094 | 0 | 5 | 0 |
| cps_industry_category | sensitivity | cps_hourwage2 | 768 | 6 | 0 | 0 |
| cps_industry_category | sensitivity | cps_sex | 514 | 0 | 2 | 0 |
| cps_industry_category | sensitivity | cps_uhrswork1 | 771 | 3 | 0 | 0 |
| cps_industry_category | strict | cps_age | 1532 | 0 | 5 | 0 |
| cps_industry_category | strict | cps_earnweek2 | 771 | 3 | 0 | 0 |
| cps_industry_category | strict | cps_educ | 3055 | 0 | 5 | 0 |
| cps_industry_category | strict | cps_hourwage2 | 666 | 99 | 0 | 9 |
| cps_industry_category | strict | cps_sex | 514 | 0 | 2 | 0 |
| cps_industry_category | strict | cps_uhrswork1 | 771 | 3 | 0 | 0 |
| cps_occupation_category | sensitivity | cps_age | 3061 | 0 | 9 | 0 |
| cps_occupation_category | sensitivity | cps_earnweek2 | 1566 | 9 | 0 | 0 |
| cps_occupation_category | sensitivity | cps_educ | 4834 | 0 | 9 | 0 |
| cps_occupation_category | sensitivity | cps_hourwage2 | 1518 | 57 | 0 | 0 |
| cps_occupation_category | sensitivity | cps_sex | 1031 | 0 | 5 | 0 |
| cps_occupation_category | sensitivity | cps_uhrswork1 | 1560 | 15 | 0 | 0 |
| cps_occupation_category | strict | cps_age | 3039 | 0 | 12 | 0 |
| cps_occupation_category | strict | cps_earnweek2 | 1545 | 30 | 0 | 0 |
| cps_occupation_category | strict | cps_educ | 4714 | 0 | 14 | 0 |
| cps_occupation_category | strict | cps_hourwage2 | 1113 | 408 | 0 | 54 |
| cps_occupation_category | strict | cps_sex | 1029 | 0 | 7 | 0 |
| cps_occupation_category | strict | cps_uhrswork1 | 1560 | 15 | 0 | 0 |

</details>

## National staffing comparison

Native monthly staffing has one monthly average total and one industry-conditional forward share for each supported industry/occupation pair. The pool contains 24,006 strict and 26,302 sensitivity pairs. Median pair support is five person-months in both policies. P90 is 45 and 43, respectively. In each survey the shared rollup requires every candidate path of a native unit to reach the same NAICS 2022 sector or SOC 2018 major group. Ambiguous units and military specials have explicit loss categories. All 20 sectors and the unassignable-industry scope conserved records and weighted mass. Observed rollup exclusions were zero on both sides and policies.

| Policy | Source | Pre-rollup n | Retained n | Pre/retained weighted employment | Supported cells | Both present | Source only | Source-only n | Source-only weighted employment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| strict | acs | 2,547,252 | 2,547,252 | 132146687 | 439 | 424 | 15 | 110 | 5420.5 |
| strict | cps | 843,381 | 843,381 | 155595626.93396 | 424 | 424 | 0 | 0 | 0.0 |
| sensitivity | acs | 3,179,388 | 3,179,388 | 165891938 | 439 | 433 | 6 | 25 | 1438.5 |
| sensitivity | cps | 883,846 | 883,846 | 163926360.79366 | 433 | 433 | 0 | 0 | 0.0 |

Each sector's denominator includes every admitted destination in that survey. A missing side stays null and its counterpart retains its own mass. The comparison publishes `100 × (CPS share − ACS share)` percentage points for paired cells. The 878 policy × sector × major-group rows support a descriptive comparison. Period, age, population and native evidence rules differ. ACS pools 2023–24 current civilian employment, including group quarters, with no separate age cutoff. CPS averages 20 months in 2025–26, age 16+, civilian noninstitutional population. CPS Census industry/occupation codes and flags differ from the ACS mapping and allocation rules. A cross-period difference can reflect any of these differences. Stage 12 sets no numerical agreement threshold.



<details>
<summary>Staffing retained positions and weighted employment by sector (pre-rollup equals retained)</summary>

| NAICS 2022 sector / scope | ACS strict | ACS sensitivity | CPS strict | CPS sensitivity |
| --- | --- | --- | --- | --- |
| 11 | 36,469 / 1495241 | 45,576 / 1906944 | 15,626 / 2173562.415785 | 16,219 / 2281963.97376 |
| 21 | 10,133 / 500635 | 12,595 / 624822.5 | 4,551 / 532420.086865 | 4,755 / 555895.02628 |
| 22 | 24,420 / 1189674 | 29,825 / 1470079 | 8,790 / 1518034.97409 | 9,178 / 1591694.53471 |
| 23 | 164,499 / 9189975.5 | 206,805 / 11470264.5 | 62,433 / 11517489.28929 | 64,956 / 12044697.656365 |
| 31-33 | 255,872 / 12895432 | 317,699 / 16173835.5 | 75,771 / 14382581.33334 | 79,142 / 15085485.40266 |
| 42 | 50,624 / 2626859 | 63,193 / 3289872 | 15,567 / 2839584.927605 | 16,182 / 2967664.88217 |
| 44-45 | 254,435 / 13592384.5 | 329,437 / 17619802.5 | 84,862 / 15704058.560385 | 89,699 / 16713034.46776 |
| 48-49 | 115,805 / 6629813.5 | 147,715 / 8439811 | 42,130 / 8340169.559175 | 44,107 / 8776636.74636 |
| 51 | 48,517 / 2436299.5 | 60,013 / 3053991.5 | 14,103 / 2752498.099675 | 14,701 / 2873259.746725 |
| 52 | 125,994 / 6438531.5 | 153,240 / 7930835.5 | 40,143 / 7659640.806175 | 41,833 / 8018034.545885 |
| 53 | 46,072 / 2432723 | 56,592 / 2989997 | 16,749 / 3095901.680285 | 17,434 / 3243350.59943 |
| 54 | 230,435 / 11498646.5 | 278,730 / 14079476 | 72,816 / 13883699.207865 | 75,871 / 14528455.05691 |
| 55 | 2,880 / 144339 | 3,498 / 177577 | 785 / 147859.578245 | 817 / 154709.049425 |
| 56 | 96,125 / 5546236.5 | 123,022 / 7050225.5 | 34,635 / 6722171.27501 | 37,930 / 7351598.15023 |
| 61 | 272,217 / 12820953.5 | 331,697 / 15801343.5 | 76,983 / 13652095.090385 | 80,109 / 14295134.27633 |
| 62 | 363,611 / 18888335 | 448,167 / 23428256 | 121,757 / 22369597.55564 | 128,022 / 23673305.09272 |
| 71 | 55,668 / 2834592.5 | 71,212 / 3655692.5 | 17,864 / 3304223.28135 | 18,606 / 3460440.090995 |
| 72 | 142,383 / 8412172 | 190,311 / 11039639.5 | 51,804 / 10106588.03548 | 54,155 / 10621389.25684 |
| 81 | 121,817 / 6281478 | 152,996 / 7921258.5 | 40,786 / 7420390.14466 | 42,674 / 7789655.42976 |
| 92 | 129,276 / 6292365.5 | 157,065 / 7768214.5 | 45,226 / 7473061.032655 | 47,456 / 7899956.808345 |
| unassignable_industry | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

</details>



<details>
<summary>CPS native staffing pair support by month and policy</summary>

| Policy | Period | Pooled pairs | Pairs with zero component support | Minimum n | p50 n | p90 n | Maximum n | Selected person-month records |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sensitivity | 2025-01 | 26302 | 17003 | 0 | 0 | 3 | 1051 | 46362 |
| sensitivity | 2025-02 | 26302 | 16939 | 0 | 0 | 3 | 1086 | 45894 |
| sensitivity | 2025-03 | 26302 | 17202 | 0 | 0 | 2 | 1019 | 44561 |
| sensitivity | 2025-04 | 26302 | 17136 | 0 | 0 | 2 | 1049 | 45425 |
| sensitivity | 2025-05 | 26302 | 17262 | 0 | 0 | 2 | 1040 | 44786 |
| sensitivity | 2025-06 | 26302 | 17135 | 0 | 0 | 2 | 924 | 44663 |
| sensitivity | 2025-07 | 26302 | 17018 | 0 | 0 | 2 | 845 | 44481 |
| sensitivity | 2025-08 | 26302 | 16944 | 0 | 0 | 3 | 948 | 46417 |
| sensitivity | 2025-09 | 26302 | 17009 | 0 | 0 | 3 | 1011 | 46320 |
| sensitivity | 2025-11 | 26302 | 17354 | 0 | 0 | 2 | 921 | 42948 |
| sensitivity | 2025-12 | 26302 | 17191 | 0 | 0 | 2 | 928 | 42842 |
| sensitivity | 2026-01 | 26302 | 17415 | 0 | 0 | 2 | 911 | 42373 |
| sensitivity | 2026-02 | 26302 | 17288 | 0 | 0 | 2 | 919 | 43402 |
| sensitivity | 2026-03 | 26302 | 17451 | 0 | 0 | 2 | 890 | 41978 |
| sensitivity | 2026-04 | 26302 | 17262 | 0 | 0 | 2 | 882 | 43713 |
| sensitivity | 2026-05 | 26302 | 17172 | 0 | 0 | 2 | 934 | 44249 |
| sensitivity | 2026-06 | 26302 | 17255 | 0 | 0 | 2 | 840 | 43434 |
| sensitivity | 2026-07 | 26302 | 17279 | 0 | 0 | 2 | 771 | 43018 |
| sensitivity | 2026-08 | 26302 | 17350 | 0 | 0 | 2 | 856 | 43605 |
| sensitivity | 2026-09 | 26302 | 17356 | 0 | 0 | 2 | 929 | 43375 |
| sensitivity | pool | 26302 | 0 | 1 | 5 | 43 | 18754 | 883846 |
| strict | 2025-01 | 24006 | 14997 | 0 | 0 | 3 | 1022 | 44229 |
| strict | 2025-02 | 24006 | 14936 | 0 | 0 | 3 | 1052 | 43833 |
| strict | 2025-03 | 24006 | 15185 | 0 | 0 | 3 | 993 | 42688 |
| strict | 2025-04 | 24006 | 15120 | 0 | 0 | 3 | 1022 | 43300 |
| strict | 2025-05 | 24006 | 15217 | 0 | 0 | 3 | 1015 | 42741 |
| strict | 2025-06 | 24006 | 15093 | 0 | 0 | 3 | 897 | 42706 |
| strict | 2025-07 | 24006 | 15037 | 0 | 0 | 3 | 822 | 42457 |
| strict | 2025-08 | 24006 | 14927 | 0 | 0 | 3 | 924 | 44285 |
| strict | 2025-09 | 24006 | 15004 | 0 | 0 | 3 | 988 | 44209 |
| strict | 2025-11 | 24006 | 15369 | 0 | 0 | 3 | 900 | 40938 |
| strict | 2025-12 | 24006 | 15249 | 0 | 0 | 2 | 908 | 40722 |
| strict | 2026-01 | 24006 | 15363 | 0 | 0 | 3 | 892 | 40480 |
| strict | 2026-02 | 24006 | 15280 | 0 | 0 | 3 | 908 | 41448 |
| strict | 2026-03 | 24006 | 15421 | 0 | 0 | 2 | 870 | 40220 |
| strict | 2026-04 | 24006 | 15236 | 0 | 0 | 3 | 871 | 41779 |
| strict | 2026-05 | 24006 | 15175 | 0 | 0 | 3 | 906 | 42248 |
| strict | 2026-06 | 24006 | 15243 | 0 | 0 | 3 | 815 | 41378 |
| strict | 2026-07 | 24006 | 15255 | 0 | 0 | 2 | 750 | 41019 |
| strict | 2026-08 | 24006 | 15332 | 0 | 0 | 3 | 830 | 41439 |
| strict | 2026-09 | 24006 | 15325 | 0 | 0 | 3 | 906 | 41262 |
| strict | pool | 24006 | 0 | 1 | 5 | 45 | 18291 | 843381 |

</details>

## Annual ASEC interstate migration

The frame is the 50 states and DC. An eligible move crosses a state boundary from the previous March 1 to the current interview (2024–25 or 2025–26), for people age one and above. The reported reason is the primary reason for the move. These populations include people across employment statuses, and a minor’s reason can reflect the household adult’s move. Strict checks the documented movement and prior-state flag domains. Substate changes in `QMIGRAT1G` values 2–5 are retained. Value 1 denotes a prior-state assignment. Strict job-related moves also require unallocated `QWHYMOVE`. The delivery has no current household state quality flag. Sensitivity retains assigned or unavailable evidence after substantive eligibility checks.

| Year | Population | Policy | Full year n | Selected n | Weighted movers | Directed pairs | Under 18 | Missing reason among selected |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025 | interstate_movers | sensitivity | 142,125 | 1,709 | 4314619.69 | 471 | 350 | 0 |
| 2025 | interstate_movers | strict | 142,125 | 1,204 | 3075088.31 | 437 | 245 | 0 |
| 2025 | job_related_interstate_movers | sensitivity | 142,125 | 606 | 1529875.28 | 237 | 129 | 0 |
| 2025 | job_related_interstate_movers | strict | 142,125 | 492 | 1271042.03 | 220 | 98 | 0 |
| 2026 | interstate_movers | sensitivity | 134,729 | 1,541 | 4007759.3 | 450 | 296 | 0 |
| 2026 | interstate_movers | strict | 134,729 | 1,009 | 2760587.94 | 412 | 172 | 0 |
| 2026 | job_related_interstate_movers | sensitivity | 134,729 | 583 | 1598760.5 | 219 | 118 | 0 |
| 2026 | job_related_interstate_movers | strict | 134,729 | 394 | 1142244.86 | 192 | 68 | 0 |

The four job-related reason codes are 04 new job or transfer, 05 looking for work or lost job, 06 closer to work or easier commute, and 08 other job-related reason. The table gives unweighted records / exact weighted persons for each published job-related subset.

| Year | Policy | 04 | 05 | 06 | 08 |
| --- | --- | --- | --- | --- | --- |
| 2025 | sensitivity | 511 / 1314636.74 | 38 / 104383.83 | 33 / 76009.3 | 24 / 34845.41 |
| 2025 | strict | 418 / 1095390.45 | 34 / 93150.26 | 20 / 53925.97 | 20 / 28575.35 |
| 2026 | sensitivity | 445 / 1225371.29 | 46 / 129176.01 | 75 / 190816.32 | 17 / 53396.88 |
| 2026 | strict | 316 / 926336.76 | 29 / 89977.47 | 34 / 78390.22 | 15 / 47540.41 |

<details>
<summary>ASEC first exclusions per year, population and policy</summary>

| Year / population / policy | First exclusion count |
| --- | --- |
| 2025/interstate_movers/strict | QMIGRAT1:1:allocated 133, QMIGRAT1:2:allocated 26, QMIGRAT1:3:allocated 261, QMIGRAT1:4:allocated 1, QMIGST1B:1:allocated 8, QMIGST1B:2:allocated 11, QMIGST1B:3:allocated 3, QMIGST1B:4:allocated 26, QMIGST1B:6:allocated 30, QMIGST1B:7:allocated 3, QMIGST1B:9:allocated 3, age_ineligible 1,240, movement:1 130,311, movement:3 6,184, movement:4 2,173, movement:6 508 |
| 2025/interstate_movers/sensitivity | age_ineligible 1,240, movement:1 130,311, movement:3 6,184, movement:4 2,173, movement:6 508 |
| 2025/job_related_interstate_movers/strict | QMIGRAT1:1:allocated 31, QMIGRAT1:2:allocated 8, QMIGRAT1:3:allocated 54, QMIGST1B:1:allocated 4, QMIGST1B:2:allocated 5, QMIGST1B:3:allocated 1, QMIGST1B:4:allocated 6, QMIGST1B:6:allocated 3, QMIGST1B:7:allocated 1, QMIGST1B:9:allocated 1, age_ineligible 1,240, movement:1 130,311, movement:3 6,184, movement:4 2,173, movement:6 508, non_job_reason 1,103 |
| 2025/job_related_interstate_movers/sensitivity | age_ineligible 1,240, movement:1 130,311, movement:3 6,184, movement:4 2,173, movement:6 508, non_job_reason 1,103 |
| 2026/interstate_movers/strict | QMIGRAT1:1:allocated 173, QMIGRAT1:2:allocated 38, QMIGRAT1:3:allocated 256, QMIGRAT1:4:allocated 5, QMIGST1B:1:allocated 8, QMIGST1B:2:allocated 10, QMIGST1B:4:allocated 8, QMIGST1B:6:allocated 29, QMIGST1B:7:allocated 2, QMIGST1B:9:allocated 3, age_ineligible 1,068, movement:1 125,465, movement:3 4,579, movement:4 1,735, movement:6 341 |
| 2026/interstate_movers/sensitivity | age_ineligible 1,068, movement:1 125,465, movement:3 4,579, movement:4 1,735, movement:6 341 |
| 2026/job_related_interstate_movers/strict | QMIGRAT1:1:allocated 59, QMIGRAT1:2:allocated 11, QMIGRAT1:3:allocated 92, QMIGRAT1:4:allocated 1, QMIGST1B:1:allocated 5, QMIGST1B:2:allocated 6, QMIGST1B:4:allocated 3, QMIGST1B:6:allocated 11, QMIGST1B:9:allocated 1, age_ineligible 1,068, movement:1 125,465, movement:3 4,579, movement:4 1,735, movement:6 341, non_job_reason 958 |
| 2026/job_related_interstate_movers/sensitivity | age_ineligible 1,068, movement:1 125,465, movement:3 4,579, movement:4 1,735, movement:6 341, non_job_reason 958 |

</details>

There are 406 published configuration–state margins across 51 state/DC entities. In 2025 sensitivity, for example, 126 selected movers left California (342,744 weighted persons) and 57 arrived (234,193.84). For Texas the corresponding margins were 185 departures (424,874.56) and 102 arrivals (457,898.39). Individual movement-reason weights are national. The state-pair table resolves the all-mover and job-related populations. For an origin or destination margin sum annual-total cells on that side within year/population/policy. Each direction recovers its national total. The 160 replicate values must be summed by replicate ID before computing any margin SE.

## Independent reconciliation

Each verified release passed a source implementation independent of the production estimator. It authenticates inventories before reading members, fixes its profile sample from source counts before consulting estimates, uses the smallest and largest supported unit by eligible count with typed identity breaking ties, then the remaining unit with least SHA-256 of compact UTF-8 JSON `["O31-profile-v1", stratum, unit]` when available. For sampled profiles it compares every statistic, the numerical support within each component and the pool, null reasons and complete replicate vectors. For unsampled profiles the source-derived census checks each component support key. It compares unweighted counts on pooled support and defined target rows, and checks the expected replicate IDs for those targets. It also checks the zero-support placeholders. Unit–stratum entries can repeat a native unit across different strata.

For ACS, 64/64 strata were covered, 192/24,852 positive-support unit–stratum entries sampled and 1,888/250,661 points recalculated with 80 replicates each. The stratum inventory included 44 undefined unit entries. Every one of 12 population-by-table counts matched. The full census matched 250,661 targets, 752,115 support rows and 20,052,880 replicates. All 14 field maxima were zero.

For CPS, all 24 supported strata were covered, sampling 72/9,375 positive-support entries and 316/42,061 statistics with 200 replicates each. Twelve additional planned strata consist of degree slot 1, degree slot 2 and worked weeks, unavailable on both native axes in both policies. Every one of 44 population-by-table counts matched, including both ASEC years, populations and policies. Staffing and migration received full source recomputation. Shared one-sided cells and absent expected or published keys were checked in both directions.

| CPS independent category | Source expected | Published compared |
| --- | --- | --- |
| migration_diagnostics | 482 | 482 |
| migration_replicates | 844,160 | 844,160 |
| migration_support | 10,552 | 10,552 |
| migration_targets | 5,276 | 5,276 |
| native_staffing_replicates | 20,123,200 | 20,123,200 |
| native_staffing_support | 2,112,936 | 2,112,936 |
| native_staffing_targets | 100,616 | 100,616 |
| profile_replicates | 8,412,200 | 8,412,200 |
| profile_support | 884,604 | 884,604 |
| profile_targets | 42,061 | 42,061 |
| shared_staffing_diagnostics | 264 | 264 |
| shared_staffing_replicates | 483,280 | 483,280 |
| shared_staffing_support | 3,470 | 3,470 |
| staffing_comparison | 878 | 878 |

Both audits returned `equal`. Missing keys, missing rows, extra rows, field mismatches and unresolved reasons were zero. For CPS the only nonzero maximum absolute discrepancies were SE (7.275957614183426e-12), CPS staffing total SE (1.4551915228366852e-11), and CPS staffing share SE (3.469446951953614e-18). All met the specified derived-float tolerance `abs(a-b) ≤ 1e-8 + 1e-12 × abs(expected)`. Exact counts, integer cents, exact weight sums, quantile support values, keys and statuses matched under their strict comparisons. Ordinary replay also compared the schema and ordered values of every published table and the entire report in each release.

## Provenance and reproducibility

The production checkout was clean at `384db5a29811192ee2eb25372f41a6aa3c86daaf` (tree `720ec9ae1b1fb4deed49739b8e38e28c5c2d81fc`). The approved design and Plan 33 came from `42ee6b526eb473d73333c15b16407184fae2a373`. Producer plus guard and independent-script digest was `b0586329d63903d62b1d7e528d42957f4d5e93683458271c1a202e361034d76f`. Both bundle contracts are `worker-profiles-v1` and the rules are `worker-profile-rules-v1`. The clean candidate's full offline suite passed 12,264 cases in 1,590.57 seconds (97% coverage). Receipt SHA-256 `a6400f841fd5794b1ac56eb72332a327e2fc078b2dd9434cc40ffa11c82ea37c` binds the production tree. Reproduction uses that checkout, its locked Python environment and the authorized local data root. The published `inputs.json` records Python, dependency versions, source/code hashes, source deliveries, samples, raw citations, selections, receipts, rules and the mapping parent.

The sole historical software exception, Stage 8 decision D5, admits the Stage 5 geography creator's `src/embedding_data/cli.py` SHA-256 `68778e16b7cc051745c1e34d3dee6a9fc044fd12b1f78103773984503e9f9742` only for the exact geography run and detached pin below. The current CLI SHA-256 `32a86b3d07bf112fabc1edb01fd10a966e840c185642e55d00f35dfd435220b3` must match the selected Stage 7 and executing Stage 8 inventories. The historical creator is never executed to consume the geography tables. All other source, software and dependency checks retain their original strictness. [Historical rule](../plans/completed/8-acs-codes-area-allocation.md#decisions)

| Selection key | Bundle | ID | Detached SHA-256 |
| --- | --- | --- | --- |
| `codes` | ACS/CPS | `stage4_v11_20261013_r2` | `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a` |
| `ipums` | ACS/CPS | `stage7_ipums_verification_20261015_r2` | `db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc` |
| `mapping` | ACS | `stage8_acs_mapping_20261018_r7` | `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` |
| `acs_staffing` | CPS | `stage9_acs_targets_20261126_r5` | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
| `cps_units` | CPS | `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `earnings` | CPS | `stage12_cps_earnings_20261202_r1` | `99d85fd06acfe0b4ed231611a5c7eae9fde4b7541f1f7e3148291edad0d43448` |
| `geography` | CPS | `stage5_geography_20261014` | `5584b122d45a3617e731f7179d53e9625eb67fd15515d0cd7a5dab366132290d` |

The CPS staffing r5 and original Stage 11 unit registry both trace to the selected Stage 8 r7. The earnings pin authenticates the acquired receipt covering five registered IPUMS pages (earner study, hourly topcodes, HOURWAGE2, EARNWEEK2 and UHRSWORK1). It identifies a reference snapshot. The two output pins above identify the releases.

| Receipt | ID | SHA-256 |
| --- | --- | --- |
| cps_receipt | `stage11_cps_references_20261124_r1` | `89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d` |
| earnings | `stage12_cps_earnings_20261202_r1` | `99d85fd06acfe0b4ed231611a5c7eae9fde4b7541f1f7e3148291edad0d43448` |
| stage7_receipt | `stage7_ipums_references_20261015_r2` | `3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c` |
| stage8_receipt | `stage8_acs_references_20261018_r4` | `052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5` |

Ordered ACS sample IDs are `us2023a, us2024a`. The separate ASEC IDs are `cps2025_03s, cps2026_03s`. Monthly IDs in delivered order are

`cps2025_01b, cps2025_02s, cps2025_03b, cps2025_04b, cps2025_05s, cps2025_06s, cps2025_07b, cps2025_08s, cps2025_09s, cps2025_11s, cps2025_12s, cps2026_01s, cps2026_02b, cps2026_03b, cps2026_04s, cps2026_05s, cps2026_06s, cps2026_07s, cps2026_08s, cps2026_09s`.

### Published members and scientific controls

Bytes below include the inventory itself. Inventory hashes cover each member other than `outputs.json`, whose digest is the independently checked detached pin. Published inventory entries also fix ordered schemas and row counts.

| Member | ACS rows | ACS bytes | CPS rows | CPS bytes |
| --- | --- | --- | --- | --- |
| diagnostics.parquet | 29,296 | 126,807 | 22,620 | 442,999 |
| features.parquet | 8 | 12,935 | 9 | 13,033 |
| inputs.json | — | 26,660 | — | 37,573 |
| outputs.json | — | 10,109 | — | 11,879 |
| replicates.parquet | 20,052,880 | 182,710,694 | 29,862,840 | 262,057,456 |
| report.json | — | 573,965 | — | 3,012,893 |
| staffing_comparison.parquet | — | — | 878 | 92,746 |
| support.parquet | 752,115 | 6,757,638 | 3,011,562 | 17,014,919 |
| targets.parquet | 250,661 | 5,624,296 | 147,953 | 3,293,009 |
| units.parquet | 1,196 | 223,492 | 1,760 | 381,077 |

The original controls parent was `data/derived/stage12-controls/stage12_o31_20261202_r1`. The supervisor writes ACS scientific payloads to `response.json` and resource dispositions to `result.json`. The standalone CPS reconciler writes the scientific result to `cps-audit/result.json`. The normal CPS build and verification report their identity on stdout. These hashes permit independent authentication of the historical evidence.

| Operation | Supervisor result / CPS timing stderr SHA-256 | Scientific response or direct output SHA-256 |
| --- | --- | --- |
| ACS build | `8be82834c7ad62865bd5254f35d365693618cb6ddb0ebbf49dc8b704235f21e8` | `37758a6133132860797866502ebeca5cfc0cc7e44de477351875a72e33b31260` |
| ACS verify | `ae481216b777e4a9e48bb25fb08c9d4fb19c225fa6da375f5578b3bba3267502` | `5ce89ea0482d8144c66bfe56e8de52d273e9384a05af407a138be8df12deeb81` |
| ACS reconcile | `c9496b362a42e445a6fc9acd81865e023821565ab4abeab5fe4f9ad18ad9e93a` | `b263df9fb7b4d392f7e2b2386a3c0c9ce8f173e6978ca886a390763d2e1591e0` |
| CPS build | `16b1cac2648ffa4e5871d18edcd78423a3b543e357cc7cd7428fa9dce28c27ad` | `cc9b478a111a71253013d8952b47d2cac7668f96ae7b2ece1e5c22ea11bff883` |
| CPS verify | `3f6740565c36f4d616e805427b756baa3b0afcc59dabb80e093a7c1e9fd449de` | `3c63fd36ea5195c186147ca707280e006fe173f15564d65bb796eec72ff4929a` |
| CPS reconcile | `b853cee7c365527ba615aac5287b530081a776f39f142c24addea70cab9ac3ec` | `7b1bfaeef533575fb7c40738c86143680247cf0503c18447c4b42fb50dce620b` |

### Resource evidence and admission history

One production process ran at a time. Each production operation had its own host check, owner go-ahead and confirmation of a closed Stage 9 freeze. The initial public acquisition and creation of the controls parent were separately authorized. ACS launch used a 24 GiB process footprint ceiling, 50/20 GiB soft/hard disk floors, and a 350 GiB full-build launch floor. The guard measured disk and footprint during execution. CPS used the normal timed CLI. MacOS time reports memory and wall time, while the CPS host preflights provide launch headroom. Continuous CPS disk minima were not measured.

| Operation | Wall s | Peak RSS B | Peak footprint B | Launch free B | Low free B | Peak workspace B |
| --- | --- | --- | --- | --- | --- | --- |
| ACS build | 4,395.62 | 11,611,930,624 | 12,247,837,280 | 428,852,375,552 | 424,976,142,336 | 2,351,620,096 |
| ACS replay | 4,538.72 | 10,895,736,832 | 11,708,262,456 | 427,115,417,600 | 424,626,098,176 | 2,352,680,960 |
| ACS reconciliation | 379.39 | 4,118,380,544 | 3,047,919,264 | 426,879,668,224 | 424,932,622,336 | 2,084,806,656 |
| CPS build | 1,809.70 | 3,555,753,984 | 2,513,310,736 | 426,980,823,040 | unmeasured | unmeasured |
| CPS replay | 1,693.99 | 3,673,653,248 | 2,539,197,744 | 424,113,037,312 | unmeasured | unmeasured |
| CPS reconciliation | 352.25 | 1,915,322,368 | 1,564,200,752 | 454,078,033,920 | unmeasured | unmeasured |

The first two pilots stopped before a numerical result or capacity projection. R1 exposed historical delivery citations in which an absent optional `through_date` represented the same value as Stage 7's canonical null. The remaining fields matched across all nine ACS/CPS delivery rows. R2 exposed 1,365 empty optional category labels (1,000 OCC and 365 IND) in the ACS DDI. The corrected reader compares each variable’s category-code and label dictionary with the frozen DDI, treating empty optional labels as null. A separate R3 metadata preflight verified that the schema and DDI agreed on variable order across all three deliveries (147 ACS core variables, 43 CPS monthly and 209 CPS ASEC). These compatibility corrections were fixture-tested against deliberate mutations. R3 completed both prescribed numerical comparisons. Its projected peak footprint of 75,467,321,360 bytes exceeded the 24 GiB ceiling. Its independent-reconciliation disk projection left 44.37 GiB free at launch capacity and 33.46 GiB at the measured low, both below the 50 GiB reserve. The guard did not retain its final instantaneous free-space reading. The strategy was revised to bound replicate I/O and independently compare small row windows under the original thresholds.

R4 used 50,000 deterministic positions per ACS year and the two complete high-support wage groups. It matched 128,331 slice targets, 388,275 support rows and 10,266,480 replicates, and 6/18/480 in the two complete groups. All assigned capacities were exercised (16,384 source rows, 8 merge readers and 8,192 report rows). Physical peak was 11,953,777,872 bytes. Projected peak was 18,744,818,848 bytes and the maximum combined shared-device disk budget was 55,933,281,047 bytes. Only R4 admitted the full build. The run explicitly selected `--pilot-control .../acs-pilot-r4`.

| Pilot | Run | Commit | Wall s | Peak RSS B | Peak footprint B | Supervisor result SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `stage12_acs_pilot_20261202_r1` | `5adf1a9e1c25` | 743.46 | 8,534,802,432 | 11,575,683,680 | `0d06c84386befec30733433528c52f88a2fc8230a61157debf969c83aa10ed9f` |
| 2 | `stage12_acs_pilot_20261202_r2` | `eb19c4e8a169` | 723.20 | 10,510,073,856 | 11,808,533,640 | `4f4349568a6dbd060ab32e614cd052c6d7e3338f99e7c1c5fb4426083c2ce26a` |
| 3 | `stage12_acs_pilot_20261202_r3` | `2a0eab2afbbd` | 3,054.36 | 10,591,846,400 | 11,883,621,728 | `09662073f1bf8d53529b14438dc675e2f992c9f57fac25f608e89b74c358b055` |
| 4 | `stage12_acs_pilot_20261202_r4` | `384db5a29811` | 2,959.66 | 12,180,488,192 | 11,953,777,872 | `db4787f9c883c2764d77c322d53ab45b802dacd9dd75a02b1c60134b6afa4ca9` |

## Stage 13 handoff

Use the two accepted run directories and detached inventory pins at the top of this finding. The two publications contain 482,424,180 bytes combined. Read `outputs.json` under its detached SHA-256, then check member hashes and sizes before analysis. The `targets.parquet` key follows `targets-v1` and identifies family, source, units, statistic, sample set, vintage and universe/policy. The bundle-specific schema and natural keys are in [the contract](../../src/embedding_data/worker_profile_contract.py). `units.parquet` and `features.parquet` carry typed native IDs, labels, classification paths, endpoints, units and periods. Join on complete typed keys. Stage 13 can use these files as follows.

| Stage 13 decision | Evidence and interpretation |
| --- | --- |
| Remaining V9 size and reliability | Use `support.parquet` to inspect raw record count, exact weight, denominator, component and pooled support, plus excluded or undefined cells. Analyze strict and sensitivity separately. Independent observations may be fewer than monthly person-positions. Decide and document the V9 gate by family and estimand. Any later scoring requires its own approved protocol entry. |
| Uncertainty and sensitivity | Read `replicates.parquet` by full statistic key, frame and replicate ID. Preserve the survey's signed replicate or common household design. Use all 80, 160 or 200 values as applicable, with the documented divisor. Retain null-SE reasons and keep support-only cells visible. |
| Vintages and five-year comparison | Preserve the 2023/24 ACS two-year pool, the 20 observed CPS months with October 2025 missing, and the two annual ASEC lookbacks. These products do not supply a five-year ACS estimate or a vintage concordance. Carry the pinned native registries and source-specific periods forward. |
| Shared staffing | Use `staffing_comparison.parquet` for the policy × NAICS 2022 sector × SOC 2018 major-group paired differences. Match `frame=sector_major` support/replicates by survey. Keep single-sided observations in that survey's denominator. Native staffing uses `frame=native`. Avoid counts that sum both frames. |
| Cross-family V12, protocol and permitted uses | Stage 13 owns the eight-family coverage/eligibility check. This stage changed no scoring protocol. R8.1 permits aggregate release and keeps IPUMS person records on the build host. Under R8.4 these targets are evaluation evidence. Exclude them from training, curriculum, hard-negative mining and embedder selection. The separately pinned ACS wage microdata protocol has its own rules. |

The following recording recipe reproduces the exact selector bytes from a verified publication without an ignored launch file. The existing owner-approved controls parent can be reused. Each guarded ACS operation and each independent reconciliation creates its own previously unused physical child directory. Ordinary CPS verification uses private system temporary storage and separate stdout and stderr logs. Use fresh run IDs for a changed build and preserve the original run directories. The ACS guard checks the clean production commit and software digest, so the executable checkout for an exact identity replay is the clean commit given above. The historical data root is `/Users/lowell/Projects/embedding-data/data`. The project [host rule](../../README.md) applies to each operation that writes scratch or controls.

```python
# For each published directory, verify its externally recorded pin first.
from hashlib import sha256
from pathlib import Path
import json

def write_selector(directory: Path, pin: str, target: Path) -> None:
    inventory = (directory / "outputs.json").read_bytes()
    assert sha256(inventory).hexdigest() == pin
    inputs = (directory / "inputs.json").read_bytes()
    assert sha256(inputs).hexdigest() == json.loads(inventory)["inputs.json"]["sha256"]
    selection = json.loads(inputs)["selection"]
    with target.open("xb") as dst:
        dst.write((json.dumps(selection, sort_keys=True, indent=2) + "\n").encode("utf-8"))
```

The reconstructed ACS selector is 433 bytes, SHA-256 `8ec7f27d72369b24c8f6590c2e398dc6a8f1488d1ea056d07198470307cd0137`. The CPS selector is 878 bytes, SHA-256 `e7419f1c2009fd61eb501f7c90de1e1a576569545a2aa240aca862a2530ab1cf`. In the commands below, `ACS_SEL` and `CPS_SEL` are those files. `CONTROL` is the owner-approved physical controls parent outside the raw and output roots. The original Plan 33 parent above is valid. Set `ATTEMPT` to a fresh suffix for the child directories and logs shown below, and `LOG_DIR` to the existing local log directory. Run each operation in its own host window. The original ACS full build selected the admitted R4 pilot control. Replay of an existing publication uses its detached pin.

```sh
PY="$PWD/.venv/bin/python"
ROOT=/Users/lowell/Projects/embedding-data/data
ACS_RUN=stage12_acs_worker_profiles_20261202_r1
CPS_RUN=stage12_cps_cross_sections_20261202_r1
ACS_PIN=068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3
CPS_PIN=f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf

"$PY" scripts/stage12_guard.py verify acs "$ACS_RUN" --data-dir "$ROOT" --selection "$ACS_SEL" --outputs-sha256 "$ACS_PIN" --control-dir "$CONTROL/acs-verify-$ATTEMPT"
"$PY" scripts/stage12_guard.py reconcile acs "$ACS_RUN" --data-dir "$ROOT" --selection "$ACS_SEL" --outputs-sha256 "$ACS_PIN" --control-dir "$CONTROL/acs-audit-$ATTEMPT"
/usr/bin/time -l "$PY" -m embedding_data.worker_profiles cps verify "$CPS_RUN" --data-dir "$ROOT" --selection "$CPS_SEL" --outputs-sha256 "$CPS_PIN" > "$LOG_DIR/cps-verify-$ATTEMPT.stdout" 2> "$LOG_DIR/cps-verify-$ATTEMPT.stderr"
/usr/bin/time -l "$PY" scripts/reconcile_stage12.py cps "$CPS_RUN" --data-dir "$ROOT" --selection "$CPS_SEL" --outputs-sha256 "$CPS_PIN" --control-dir "$CONTROL/cps-audit-$ATTEMPT"
```

For a fresh authorized production execution the normal CPS builder is `python -m embedding_data.worker_profiles cps build RUN --data-dir ROOT --selection CPS_SEL`. The source and scratch paths for new builds must satisfy the [project host rule](../../README.md). The ACS sequence uses `scripts/stage12_guard.py pilot acs PILOT_RUN`, then `scripts/stage12_guard.py build acs RUN` with `--data-dir`, `--selection`, a fresh `--control-dir` for each, and explicit `--pilot-control` for the build if the accepted pilot uses a different name. The registered earnings reference was acquired through `python -m embedding_data.worker_profile_references acquire stage12_cps_earnings_20261202_r1 --data-dir ROOT`. A pinned replay uses the already acquired reference.

## Component support appendix

The following native distributions let a Stage 13 reader compare annual and monthly support without revisiting person records. The statistics come from the pinned `support.parquet` and `diagnostics.parquet`. Within a category/feature, select one common distribution denominator per component. Pool separately for the pooled view. Exact selected mass is raw weight before the survey divisor. Base loss by feature and component is `eligible base n − selected n`. The diagnostic first-exclusion reason partitions that loss. Allocation/retained-evidence categories can overlap and must be read as flags.

<details>
<summary>ACS civilian_employed, native industry by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | sensitivity | age | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | sensitivity | degfield | 1,584,841 | 640,642 | 63725708 | 257 | 0 | 17 | 649 | 6,058 | 71,470 |
| 2023 | sensitivity | degfield2 | 1,584,841 | 75,624 | 7288116 | 257 | 0 | 1 | 72 | 736 | 7,593 |
| 2023 | sensitivity | educd | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | sensitivity | incwage_cpiu_2010 | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | sensitivity | sex | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | sensitivity | uhrswork | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | sensitivity | wkswork2 | 1,584,841 | 1,584,841 | 164398761 | 257 | 0 | 92 | 1,919 | 13,736 | 103,841 |
| 2023 | strict | age | 1,298,877 | 1,293,781 | 133512591 | 257 | 0 | 71 | 1,570 | 11,168 | 87,777 |
| 2023 | strict | degfield | 1,298,877 | 512,173 | 50269699 | 257 | 0 | 13 | 533 | 4,877 | 59,104 |
| 2023 | strict | degfield2 | 1,298,877 | 62,422 | 5924338 | 257 | 1 | 0 | 57 | 625 | 6,346 |
| 2023 | strict | educd | 1,298,877 | 1,287,642 | 132955582 | 257 | 0 | 72 | 1,566 | 11,088 | 87,726 |
| 2023 | strict | incwage_cpiu_2010 | 1,298,877 | 1,179,387 | 118720455 | 257 | 0 | 63 | 1,447 | 10,198 | 81,263 |
| 2023 | strict | sex | 1,298,877 | 1,298,800 | 134269934 | 257 | 0 | 72 | 1,573 | 11,199 | 88,025 |
| 2023 | strict | uhrswork | 1,298,877 | 1,262,084 | 130310267 | 257 | 0 | 70 | 1,550 | 10,914 | 85,664 |
| 2023 | strict | wkswork2 | 1,298,877 | 1,270,425 | 131285412 | 257 | 0 | 70 | 1,551 | 10,956 | 86,126 |
| 2024 | sensitivity | age | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | sensitivity | degfield | 1,594,547 | 653,266 | 65886612 | 257 | 0 | 10 | 641 | 6,428 | 72,434 |
| 2024 | sensitivity | degfield2 | 1,594,547 | 77,249 | 7527016 | 257 | 1 | 0 | 71 | 768 | 7,743 |
| 2024 | sensitivity | educd | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | sensitivity | incwage_cpiu_2010 | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | sensitivity | sex | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | sensitivity | uhrswork | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | sensitivity | wkswork2 | 1,594,547 | 1,594,547 | 167385115 | 257 | 0 | 81 | 1,888 | 14,079 | 105,362 |
| 2024 | strict | age | 1,299,963 | 1,295,184 | 134981732 | 257 | 0 | 63 | 1,536 | 11,268 | 88,357 |
| 2024 | strict | degfield | 1,299,963 | 518,599 | 51545691 | 257 | 0 | 8 | 521 | 5,188 | 59,490 |
| 2024 | strict | degfield2 | 1,299,963 | 63,228 | 6049534 | 257 | 1 | 0 | 56 | 625 | 6,471 |
| 2024 | strict | educd | 1,299,963 | 1,287,515 | 134273876 | 257 | 0 | 63 | 1,537 | 11,144 | 88,230 |
| 2024 | strict | incwage_cpiu_2010 | 1,299,963 | 1,185,429 | 120674208 | 257 | 0 | 55 | 1,434 | 10,387 | 82,221 |
| 2024 | strict | sex | 1,299,963 | 1,299,903 | 135716850 | 257 | 0 | 63 | 1,539 | 11,318 | 88,594 |
| 2024 | strict | uhrswork | 1,299,963 | 1,264,135 | 131782217 | 257 | 0 | 60 | 1,515 | 11,030 | 86,225 |
| 2024 | strict | wkswork2 | 1,299,963 | 1,272,695 | 132812147 | 257 | 0 | 61 | 1,521 | 11,055 | 86,657 |

</details>

<details>
<summary>ACS civilian_employed, native occupation by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | sensitivity | age | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | sensitivity | degfield | 1,584,841 | 640,642 | 63725708 | 525 | 0 | 2 | 322 | 3,021 | 31,149 |
| 2023 | sensitivity | degfield2 | 1,584,841 | 75,624 | 7288116 | 525 | 17 | 0 | 35 | 310 | 3,680 |
| 2023 | sensitivity | educd | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | sensitivity | incwage_cpiu_2010 | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | sensitivity | sex | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | sensitivity | uhrswork | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | sensitivity | wkswork2 | 1,584,841 | 1,584,841 | 164398761 | 525 | 0 | 77 | 1,061 | 8,275 | 48,390 |
| 2023 | strict | age | 1,284,753 | 1,279,763 | 131918133 | 525 | 0 | 62 | 848 | 6,632 | 40,747 |
| 2023 | strict | degfield | 1,284,753 | 509,709 | 50003922 | 525 | 0 | 2 | 245 | 2,379 | 25,716 |
| 2023 | strict | degfield2 | 1,284,753 | 62,178 | 5900784 | 525 | 20 | 0 | 29 | 250 | 3,088 |
| 2023 | strict | educd | 1,284,753 | 1,273,817 | 131394290 | 525 | 0 | 59 | 846 | 6,567 | 40,768 |
| 2023 | strict | incwage_cpiu_2010 | 1,284,753 | 1,169,745 | 117691473 | 525 | 0 | 57 | 768 | 5,926 | 38,075 |
| 2023 | strict | sex | 1,284,753 | 1,284,673 | 132662606 | 525 | 0 | 62 | 855 | 6,667 | 40,885 |
| 2023 | strict | uhrswork | 1,284,753 | 1,250,121 | 128959453 | 525 | 0 | 62 | 836 | 6,379 | 40,034 |
| 2023 | strict | wkswork2 | 1,284,753 | 1,257,636 | 129845888 | 525 | 0 | 61 | 838 | 6,420 | 40,422 |
| 2024 | sensitivity | age | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | sensitivity | degfield | 1,594,547 | 653,266 | 65886612 | 525 | 0 | 4 | 337 | 3,172 | 31,498 |
| 2024 | sensitivity | degfield2 | 1,594,547 | 77,249 | 7527016 | 525 | 16 | 0 | 36 | 342 | 3,725 |
| 2024 | sensitivity | educd | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | sensitivity | incwage_cpiu_2010 | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | sensitivity | sex | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | sensitivity | uhrswork | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | sensitivity | wkswork2 | 1,594,547 | 1,594,547 | 167385115 | 525 | 0 | 82 | 1,066 | 8,345 | 49,039 |
| 2024 | strict | age | 1,286,963 | 1,282,340 | 133498206 | 525 | 0 | 67 | 834 | 6,571 | 40,956 |
| 2024 | strict | degfield | 1,286,963 | 516,655 | 51317316 | 525 | 0 | 3 | 245 | 2,535 | 25,886 |
| 2024 | strict | degfield2 | 1,286,963 | 63,060 | 6030728 | 525 | 22 | 0 | 30 | 269 | 3,122 |
| 2024 | strict | educd | 1,286,963 | 1,274,794 | 132807457 | 525 | 0 | 66 | 823 | 6,537 | 40,907 |
| 2024 | strict | incwage_cpiu_2010 | 1,286,963 | 1,176,686 | 119711394 | 525 | 0 | 57 | 759 | 5,879 | 38,453 |
| 2024 | strict | sex | 1,286,963 | 1,286,904 | 134210845 | 525 | 0 | 67 | 836 | 6,601 | 41,074 |
| 2024 | strict | uhrswork | 1,286,963 | 1,253,039 | 130501465 | 525 | 0 | 64 | 809 | 6,386 | 40,288 |
| 2024 | strict | wkswork2 | 1,286,963 | 1,260,781 | 131444099 | 525 | 0 | 63 | 808 | 6,446 | 40,605 |

</details>

<details>
<summary>ACS private_wage_salary, native industry by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | sensitivity | age | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | sensitivity | degfield | 1,171,341 | 438,544 | 44425999 | 249 | 0 | 15 | 463 | 4,888 | 37,344 |
| 2023 | sensitivity | degfield2 | 1,171,341 | 51,838 | 5095147 | 249 | 1 | 0 | 51 | 556 | 4,131 |
| 2023 | sensitivity | educd | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | sensitivity | incwage_cpiu_2010 | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | sensitivity | sex | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | sensitivity | uhrswork | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | sensitivity | wkswork2 | 1,171,341 | 1,171,341 | 123987121 | 249 | 0 | 64 | 1,664 | 11,325 | 74,703 |
| 2023 | strict | age | 937,994 | 934,157 | 98687633 | 249 | 0 | 45 | 1,353 | 8,793 | 57,086 |
| 2023 | strict | degfield | 937,994 | 345,168 | 34550956 | 249 | 0 | 11 | 364 | 3,868 | 29,181 |
| 2023 | strict | degfield2 | 937,994 | 42,259 | 4090366 | 249 | 2 | 0 | 40 | 446 | 3,322 |
| 2023 | strict | educd | 937,994 | 929,262 | 98230151 | 249 | 0 | 46 | 1,349 | 8,764 | 56,529 |
| 2023 | strict | incwage_cpiu_2010 | 937,994 | 848,390 | 87126083 | 249 | 0 | 40 | 1,250 | 8,003 | 51,484 |
| 2023 | strict | sex | 937,994 | 937,941 | 99277896 | 249 | 0 | 46 | 1,356 | 8,827 | 57,472 |
| 2023 | strict | uhrswork | 937,994 | 915,318 | 96780879 | 249 | 0 | 46 | 1,336 | 8,661 | 55,710 |
| 2023 | strict | wkswork2 | 937,994 | 919,934 | 97347110 | 249 | 0 | 46 | 1,341 | 8,691 | 56,001 |
| 2024 | sensitivity | age | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | sensitivity | degfield | 1,175,158 | 446,803 | 45990627 | 249 | 0 | 10 | 472 | 5,179 | 38,829 |
| 2024 | sensitivity | degfield2 | 1,175,158 | 52,739 | 5237934 | 249 | 2 | 0 | 52 | 580 | 4,361 |
| 2024 | sensitivity | educd | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | sensitivity | incwage_cpiu_2010 | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | sensitivity | sex | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | sensitivity | uhrswork | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | sensitivity | wkswork2 | 1,175,158 | 1,175,158 | 125997774 | 249 | 0 | 58 | 1,620 | 11,615 | 74,153 |
| 2024 | strict | age | 936,334 | 932,769 | 99624614 | 249 | 0 | 47 | 1,320 | 8,907 | 57,463 |
| 2024 | strict | degfield | 936,334 | 349,721 | 35514586 | 249 | 0 | 5 | 360 | 4,014 | 30,123 |
| 2024 | strict | degfield2 | 936,334 | 42,633 | 4167445 | 249 | 2 | 0 | 40 | 493 | 3,433 |
| 2024 | strict | educd | 936,334 | 926,757 | 99048954 | 249 | 0 | 42 | 1,316 | 8,884 | 56,788 |
| 2024 | strict | incwage_cpiu_2010 | 936,334 | 850,935 | 88458789 | 249 | 0 | 37 | 1,226 | 8,291 | 52,698 |
| 2024 | strict | sex | 936,334 | 936,290 | 100190139 | 249 | 0 | 47 | 1,323 | 8,934 | 57,803 |
| 2024 | strict | uhrswork | 936,334 | 914,412 | 97703098 | 249 | 0 | 44 | 1,300 | 8,748 | 56,106 |
| 2024 | strict | wkswork2 | 936,334 | 919,441 | 98330395 | 249 | 0 | 46 | 1,313 | 8,782 | 56,415 |

</details>

<details>
<summary>ACS private_wage_salary, native occupation by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 | sensitivity | age | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | sensitivity | degfield | 1,171,341 | 438,544 | 44425999 | 525 | 0 | 1 | 193 | 2,074 | 21,338 |
| 2023 | sensitivity | degfield2 | 1,171,341 | 51,838 | 5095147 | 525 | 32 | 0 | 20 | 214 | 2,594 |
| 2023 | sensitivity | educd | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | sensitivity | incwage_cpiu_2010 | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | sensitivity | sex | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | sensitivity | uhrswork | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | sensitivity | wkswork2 | 1,171,341 | 1,171,341 | 123987121 | 525 | 0 | 4 | 745 | 5,861 | 32,390 |
| 2023 | strict | age | 927,455 | 923,691 | 97484383 | 525 | 0 | 3 | 572 | 4,803 | 26,962 |
| 2023 | strict | degfield | 927,455 | 343,460 | 34372965 | 525 | 0 | 1 | 137 | 1,609 | 17,702 |
| 2023 | strict | degfield2 | 927,455 | 42,077 | 4073597 | 525 | 37 | 0 | 15 | 168 | 2,163 |
| 2023 | strict | educd | 927,455 | 918,975 | 97059232 | 525 | 0 | 3 | 569 | 4,777 | 26,973 |
| 2023 | strict | incwage_cpiu_2010 | 927,455 | 841,184 | 86351727 | 525 | 0 | 2 | 523 | 4,260 | 25,358 |
| 2023 | strict | sex | 927,455 | 927,400 | 98067179 | 525 | 0 | 3 | 574 | 4,850 | 27,043 |
| 2023 | strict | uhrswork | 927,455 | 906,354 | 95756098 | 525 | 0 | 3 | 562 | 4,685 | 26,649 |
| 2023 | strict | wkswork2 | 927,455 | 910,410 | 96261368 | 525 | 0 | 3 | 565 | 4,734 | 26,829 |
| 2024 | sensitivity | age | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | sensitivity | degfield | 1,175,158 | 446,803 | 45990627 | 525 | 1 | 0 | 189 | 2,293 | 21,430 |
| 2024 | sensitivity | degfield2 | 1,175,158 | 52,739 | 5237934 | 525 | 31 | 0 | 21 | 223 | 2,601 |
| 2024 | sensitivity | educd | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | sensitivity | incwage_cpiu_2010 | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | sensitivity | sex | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | sensitivity | uhrswork | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | sensitivity | wkswork2 | 1,175,158 | 1,175,158 | 125997774 | 525 | 0 | 6 | 754 | 6,082 | 32,869 |
| 2024 | strict | age | 926,259 | 922,797 | 98470538 | 525 | 0 | 3 | 574 | 4,793 | 27,101 |
| 2024 | strict | degfield | 926,259 | 348,220 | 35343148 | 525 | 1 | 0 | 143 | 1,774 | 17,643 |
| 2024 | strict | degfield2 | 926,259 | 42,498 | 4151773 | 525 | 43 | 0 | 15 | 174 | 2,183 |
| 2024 | strict | educd | 926,259 | 916,950 | 97915646 | 525 | 0 | 3 | 573 | 4,789 | 27,089 |
| 2024 | strict | incwage_cpiu_2010 | 926,259 | 844,118 | 87703630 | 525 | 0 | 3 | 536 | 4,410 | 25,615 |
| 2024 | strict | sex | 926,259 | 926,216 | 99018985 | 525 | 0 | 3 | 574 | 4,818 | 27,181 |
| 2024 | strict | uhrswork | 926,259 | 905,846 | 96703232 | 525 | 0 | 3 | 566 | 4,750 | 26,801 |
| 2024 | strict | wkswork2 | 926,259 | 910,289 | 97272031 | 525 | 0 | 3 | 564 | 4,759 | 26,960 |

</details>

<details>
<summary>CPS earner_study, native industry by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-01 | sensitivity | age | 10,500 | 10,500 | 145970693.7463 | 258 | 6 | 0 | 14 | 94 | 740 |
| 2025-01 | sensitivity | earnweek2 | 10,500 | 10,500 | 145970693.7463 | 258 | 6 | 0 | 14 | 94 | 740 |
| 2025-01 | sensitivity | educ | 10,500 | 10,500 | 145970693.7463 | 258 | 6 | 0 | 14 | 94 | 740 |
| 2025-01 | sensitivity | hourwage2 | 10,500 | 5,874 | 81332688.3002 | 258 | 16 | 0 | 7 | 53 | 451 |
| 2025-01 | sensitivity | sex | 10,500 | 10,500 | 145970693.7463 | 258 | 6 | 0 | 14 | 94 | 740 |
| 2025-01 | sensitivity | uhrswork1 | 10,500 | 9,986 | 139217824.7243 | 258 | 6 | 0 | 13 | 91 | 707 |
| 2025-01 | strict | age | 10,192 | 9,974 | 137773375.4689 | 258 | 6 | 0 | 13 | 90 | 712 |
| 2025-01 | strict | earnweek2 | 10,192 | 7,053 | 97036142.2313 | 258 | 11 | 0 | 9 | 61 | 544 |
| 2025-01 | strict | educ | 10,192 | 10,080 | 139388795.5673 | 258 | 6 | 0 | 13 | 90 | 727 |
| 2025-01 | strict | hourwage2 | 10,192 | 930 | 12895252.2717 | 258 | 94 | 0 | 1 | 10 | 78 |
| 2025-01 | strict | sex | 10,192 | 10,185 | 140971628.9819 | 258 | 6 | 0 | 13 | 90 | 730 |
| 2025-01 | strict | uhrswork1 | 10,192 | 9,634 | 133554114.3554 | 258 | 6 | 0 | 12 | 85 | 700 |
| 2025-02 | sensitivity | age | 10,257 | 10,257 | 146041919.2059 | 258 | 5 | 0 | 14 | 93 | 735 |
| 2025-02 | sensitivity | earnweek2 | 10,257 | 10,257 | 146041919.2059 | 258 | 5 | 0 | 14 | 93 | 735 |
| 2025-02 | sensitivity | educ | 10,257 | 10,257 | 146041919.2059 | 258 | 5 | 0 | 14 | 93 | 735 |
| 2025-02 | sensitivity | hourwage2 | 10,257 | 5,813 | 82401724.7218 | 258 | 16 | 0 | 8 | 51 | 486 |
| 2025-02 | sensitivity | sex | 10,257 | 10,257 | 146041919.2059 | 258 | 5 | 0 | 14 | 93 | 735 |
| 2025-02 | sensitivity | uhrswork1 | 10,257 | 9,820 | 140114793.8864 | 258 | 5 | 0 | 13 | 88 | 714 |
| 2025-02 | strict | age | 9,958 | 9,733 | 138318277.5982 | 258 | 5 | 0 | 13 | 87 | 703 |
| 2025-02 | strict | earnweek2 | 9,958 | 7,328 | 103337686.4137 | 258 | 11 | 0 | 10 | 66 | 537 |
| 2025-02 | strict | educ | 9,958 | 9,869 | 140222427.5334 | 258 | 5 | 0 | 13 | 89 | 715 |
| 2025-02 | strict | hourwage2 | 9,958 | 1,074 | 15744352.0499 | 258 | 82 | 0 | 1 | 10 | 86 |
| 2025-02 | strict | sex | 9,958 | 9,949 | 141266594.8633 | 258 | 5 | 0 | 13 | 90 | 722 |
| 2025-02 | strict | uhrswork1 | 9,958 | 9,470 | 134741281.9129 | 258 | 6 | 0 | 12 | 86 | 696 |
| 2025-03 | sensitivity | age | 9,964 | 9,964 | 146762380.6128 | 258 | 3 | 0 | 13 | 91 | 678 |
| 2025-03 | sensitivity | earnweek2 | 9,964 | 9,964 | 146762380.6128 | 258 | 3 | 0 | 13 | 91 | 678 |
| 2025-03 | sensitivity | educ | 9,964 | 9,964 | 146762380.6128 | 258 | 3 | 0 | 13 | 91 | 678 |
| 2025-03 | sensitivity | hourwage2 | 9,964 | 5,608 | 82172338.4757 | 258 | 14 | 0 | 7 | 51 | 459 |
| 2025-03 | sensitivity | sex | 9,964 | 9,964 | 146762380.6128 | 258 | 3 | 0 | 13 | 91 | 678 |
| 2025-03 | sensitivity | uhrswork1 | 9,964 | 9,535 | 140706915.3167 | 258 | 3 | 0 | 12 | 89 | 661 |
| 2025-03 | strict | age | 9,651 | 9,442 | 138194213.5638 | 258 | 3 | 0 | 13 | 87 | 648 |
| 2025-03 | strict | earnweek2 | 9,651 | 7,336 | 106620417.1325 | 258 | 9 | 0 | 10 | 67 | 519 |
| 2025-03 | strict | educ | 9,651 | 9,513 | 139461120.508 | 258 | 3 | 0 | 13 | 86 | 653 |
| 2025-03 | strict | hourwage2 | 9,651 | 1,141 | 16681724.6046 | 258 | 87 | 0 | 1 | 10 | 81 |
| 2025-03 | strict | sex | 9,651 | 9,638 | 141144098.8927 | 258 | 3 | 0 | 13 | 88 | 660 |
| 2025-03 | strict | uhrswork1 | 9,651 | 9,197 | 135108210.336 | 258 | 3 | 0 | 12 | 85 | 644 |
| 2025-04 | sensitivity | age | 10,005 | 10,005 | 147141560.9967 | 258 | 4 | 0 | 14 | 89 | 646 |
| 2025-04 | sensitivity | earnweek2 | 10,005 | 10,005 | 147141560.9967 | 258 | 4 | 0 | 14 | 89 | 646 |
| 2025-04 | sensitivity | educ | 10,005 | 10,005 | 147141560.9967 | 258 | 4 | 0 | 14 | 89 | 646 |
| 2025-04 | sensitivity | hourwage2 | 10,005 | 5,477 | 79823595.2537 | 258 | 16 | 0 | 8 | 46 | 456 |
| 2025-04 | sensitivity | sex | 10,005 | 10,005 | 147141560.9967 | 258 | 4 | 0 | 14 | 89 | 646 |
| 2025-04 | sensitivity | uhrswork1 | 10,005 | 9,626 | 141829456.5804 | 258 | 5 | 0 | 14 | 87 | 634 |
| 2025-04 | strict | age | 9,665 | 9,443 | 138251583.8051 | 258 | 4 | 0 | 13 | 84 | 617 |
| 2025-04 | strict | earnweek2 | 9,665 | 6,822 | 99919805.9153 | 258 | 8 | 0 | 10 | 61 | 467 |
| 2025-04 | strict | educ | 9,665 | 9,523 | 139128555.7606 | 258 | 4 | 0 | 13 | 84 | 624 |
| 2025-04 | strict | hourwage2 | 9,665 | 1,011 | 14856809.5018 | 258 | 82 | 0 | 1 | 9 | 80 |
| 2025-04 | strict | sex | 9,665 | 9,662 | 141387303.9528 | 258 | 4 | 0 | 13 | 85 | 629 |
| 2025-04 | strict | uhrswork1 | 9,665 | 9,243 | 135537337.5529 | 258 | 5 | 0 | 13 | 82 | 616 |
| 2025-05 | sensitivity | age | 9,784 | 9,784 | 146504636.0167 | 258 | 8 | 0 | 13 | 86 | 692 |
| 2025-05 | sensitivity | earnweek2 | 9,784 | 9,784 | 146504636.0167 | 258 | 8 | 0 | 13 | 86 | 692 |
| 2025-05 | sensitivity | educ | 9,784 | 9,784 | 146504636.0167 | 258 | 8 | 0 | 13 | 86 | 692 |
| 2025-05 | sensitivity | hourwage2 | 9,784 | 5,505 | 83476328.1163 | 258 | 22 | 0 | 8 | 50 | 475 |
| 2025-05 | sensitivity | sex | 9,784 | 9,784 | 146504636.0167 | 258 | 8 | 0 | 13 | 86 | 692 |
| 2025-05 | sensitivity | uhrswork1 | 9,784 | 9,403 | 140868228.1842 | 258 | 8 | 0 | 13 | 82 | 676 |
| 2025-05 | strict | age | 9,452 | 9,229 | 137889129.1041 | 258 | 8 | 0 | 12 | 81 | 659 |
| 2025-05 | strict | earnweek2 | 9,452 | 6,702 | 99839569.9797 | 258 | 10 | 0 | 9 | 58 | 496 |
| 2025-05 | strict | educ | 9,452 | 9,347 | 139595702.6994 | 258 | 8 | 0 | 13 | 82 | 670 |
| 2025-05 | strict | hourwage2 | 9,452 | 1,000 | 15310764.3725 | 258 | 88 | 0 | 1 | 10 | 71 |
| 2025-05 | strict | sex | 9,452 | 9,452 | 141264301.0521 | 258 | 8 | 0 | 13 | 82 | 674 |
| 2025-05 | strict | uhrswork1 | 9,452 | 9,018 | 134598526.0806 | 258 | 9 | 0 | 13 | 80 | 657 |
| 2025-06 | sensitivity | age | 9,916 | 9,916 | 147001633.2676 | 258 | 8 | 0 | 13 | 85 | 698 |
| 2025-06 | sensitivity | earnweek2 | 9,916 | 9,916 | 147001633.2676 | 258 | 8 | 0 | 13 | 85 | 698 |
| 2025-06 | sensitivity | educ | 9,916 | 9,916 | 147001633.2676 | 258 | 8 | 0 | 13 | 85 | 698 |
| 2025-06 | sensitivity | hourwage2 | 9,916 | 5,440 | 80357384.6338 | 258 | 22 | 0 | 7 | 48 | 439 |
| 2025-06 | sensitivity | sex | 9,916 | 9,916 | 147001633.2676 | 258 | 8 | 0 | 13 | 85 | 698 |
| 2025-06 | sensitivity | uhrswork1 | 9,916 | 9,487 | 140747220.2372 | 258 | 8 | 0 | 12 | 81 | 671 |
| 2025-06 | strict | age | 9,659 | 9,440 | 139509239.604 | 258 | 9 | 0 | 12 | 81 | 681 |
| 2025-06 | strict | earnweek2 | 9,659 | 6,724 | 99526664.5504 | 258 | 14 | 0 | 9 | 58 | 488 |
| 2025-06 | strict | educ | 9,659 | 9,537 | 141057866.3875 | 258 | 9 | 0 | 12 | 82 | 682 |
| 2025-06 | strict | hourwage2 | 9,659 | 931 | 14114019.2842 | 258 | 93 | 0 | 1 | 9 | 70 |
| 2025-06 | strict | sex | 9,659 | 9,655 | 142714227.8388 | 258 | 9 | 0 | 12 | 82 | 689 |
| 2025-06 | strict | uhrswork1 | 9,659 | 9,164 | 135679884.9169 | 258 | 9 | 0 | 12 | 78 | 660 |
| 2025-07 | sensitivity | age | 9,610 | 9,610 | 147298395.1237 | 258 | 6 | 0 | 13 | 89 | 627 |
| 2025-07 | sensitivity | earnweek2 | 9,610 | 9,610 | 147298395.1237 | 258 | 6 | 0 | 13 | 89 | 627 |
| 2025-07 | sensitivity | educ | 9,610 | 9,610 | 147298395.1237 | 258 | 6 | 0 | 13 | 89 | 627 |
| 2025-07 | sensitivity | hourwage2 | 9,610 | 5,309 | 81418746.384 | 258 | 18 | 0 | 7 | 48 | 473 |
| 2025-07 | sensitivity | sex | 9,610 | 9,610 | 147298395.1237 | 258 | 6 | 0 | 13 | 89 | 627 |
| 2025-07 | sensitivity | uhrswork1 | 9,610 | 9,152 | 141097421.8433 | 258 | 8 | 0 | 12 | 84 | 597 |
| 2025-07 | strict | age | 9,308 | 9,113 | 138914055.4813 | 258 | 6 | 0 | 12 | 85 | 594 |
| 2025-07 | strict | earnweek2 | 9,308 | 6,345 | 96740211.7397 | 258 | 16 | 0 | 9 | 59 | 425 |
| 2025-07 | strict | educ | 9,308 | 9,180 | 139805171.7376 | 258 | 6 | 0 | 13 | 85 | 592 |
| 2025-07 | strict | hourwage2 | 9,308 | 851 | 13222088.9304 | 258 | 95 | 0 | 1 | 7 | 67 |
| 2025-07 | strict | sex | 9,308 | 9,301 | 142044908.2456 | 258 | 6 | 0 | 13 | 88 | 603 |
| 2025-07 | strict | uhrswork1 | 9,308 | 8,814 | 135199788.9934 | 258 | 8 | 0 | 12 | 82 | 573 |
| 2025-08 | sensitivity | age | 10,005 | 10,005 | 146233840.4902 | 258 | 8 | 0 | 13 | 92 | 630 |
| 2025-08 | sensitivity | earnweek2 | 10,005 | 10,005 | 146233840.4902 | 258 | 8 | 0 | 13 | 92 | 630 |
| 2025-08 | sensitivity | educ | 10,005 | 10,005 | 146233840.4902 | 258 | 8 | 0 | 13 | 92 | 630 |
| 2025-08 | sensitivity | hourwage2 | 10,005 | 5,593 | 81828240.5062 | 258 | 20 | 0 | 8 | 54 | 456 |
| 2025-08 | sensitivity | sex | 10,005 | 10,005 | 146233840.4902 | 258 | 8 | 0 | 13 | 92 | 630 |
| 2025-08 | sensitivity | uhrswork1 | 10,005 | 9,550 | 140024605.2793 | 258 | 9 | 0 | 13 | 86 | 597 |
| 2025-08 | strict | age | 9,712 | 9,495 | 138282303.2293 | 258 | 9 | 0 | 13 | 85 | 592 |
| 2025-08 | strict | earnweek2 | 9,712 | 6,820 | 98609797.9869 | 258 | 11 | 0 | 10 | 61 | 456 |
| 2025-08 | strict | educ | 9,712 | 9,571 | 139344381.7715 | 258 | 9 | 0 | 13 | 86 | 610 |
| 2025-08 | strict | hourwage2 | 9,712 | 1,010 | 14866391.4421 | 258 | 93 | 0 | 1 | 9 | 74 |
| 2025-08 | strict | sex | 9,712 | 9,698 | 141290895.9405 | 258 | 9 | 0 | 13 | 86 | 616 |
| 2025-08 | strict | uhrswork1 | 9,712 | 9,203 | 134408788.6318 | 258 | 10 | 0 | 13 | 82 | 583 |
| 2025-09 | sensitivity | age | 10,093 | 10,093 | 146915526.9903 | 258 | 9 | 0 | 13 | 93 | 708 |
| 2025-09 | sensitivity | earnweek2 | 10,093 | 10,093 | 146915526.9903 | 258 | 9 | 0 | 13 | 93 | 708 |
| 2025-09 | sensitivity | educ | 10,093 | 10,093 | 146915526.9903 | 258 | 9 | 0 | 13 | 93 | 708 |
| 2025-09 | sensitivity | hourwage2 | 10,093 | 5,579 | 80655959.0356 | 258 | 17 | 0 | 8 | 48 | 473 |
| 2025-09 | sensitivity | sex | 10,093 | 10,093 | 146915526.9903 | 258 | 9 | 0 | 13 | 93 | 708 |
| 2025-09 | sensitivity | uhrswork1 | 10,093 | 9,667 | 141212564.0895 | 258 | 10 | 0 | 13 | 91 | 695 |
| 2025-09 | strict | age | 9,780 | 9,564 | 138710563.6594 | 258 | 9 | 0 | 12 | 87 | 685 |
| 2025-09 | strict | earnweek2 | 9,780 | 6,797 | 97265787.5765 | 258 | 14 | 0 | 9 | 59 | 517 |
| 2025-09 | strict | educ | 9,780 | 9,621 | 139528092.6567 | 258 | 9 | 0 | 12 | 90 | 686 |
| 2025-09 | strict | hourwage2 | 9,780 | 893 | 13743164.3311 | 258 | 90 | 0 | 1 | 8 | 65 |
| 2025-09 | strict | sex | 9,780 | 9,773 | 141593973.9181 | 258 | 9 | 0 | 13 | 90 | 693 |
| 2025-09 | strict | uhrswork1 | 9,780 | 9,307 | 135366521.4814 | 258 | 10 | 0 | 12 | 87 | 677 |
| 2025-11 | sensitivity | age | 9,745 | 9,745 | 146613551.1035 | 258 | 9 | 0 | 13 | 86 | 686 |
| 2025-11 | sensitivity | earnweek2 | 9,745 | 9,745 | 146613551.1035 | 258 | 9 | 0 | 13 | 86 | 686 |
| 2025-11 | sensitivity | educ | 9,745 | 9,745 | 146613551.1035 | 258 | 9 | 0 | 13 | 86 | 686 |
| 2025-11 | sensitivity | hourwage2 | 9,745 | 5,479 | 81982841.2355 | 258 | 19 | 0 | 7 | 46 | 464 |
| 2025-11 | sensitivity | sex | 9,745 | 9,745 | 146613551.1035 | 258 | 9 | 0 | 13 | 86 | 686 |
| 2025-11 | sensitivity | uhrswork1 | 9,745 | 9,338 | 141317098.6011 | 258 | 9 | 0 | 13 | 83 | 661 |
| 2025-11 | strict | age | 9,432 | 9,207 | 137772794.3291 | 258 | 9 | 0 | 12 | 81 | 658 |
| 2025-11 | strict | earnweek2 | 9,432 | 6,510 | 96635967.5706 | 258 | 15 | 0 | 9 | 59 | 471 |
| 2025-11 | strict | educ | 9,432 | 9,330 | 139539745.9752 | 258 | 10 | 0 | 13 | 83 | 667 |
| 2025-11 | strict | hourwage2 | 9,432 | 948 | 14337666.8927 | 258 | 92 | 0 | 1 | 8 | 73 |
| 2025-11 | strict | sex | 9,432 | 9,427 | 141190442.5498 | 258 | 9 | 0 | 13 | 83 | 672 |
| 2025-11 | strict | uhrswork1 | 9,432 | 8,971 | 134975241.1996 | 258 | 9 | 0 | 13 | 80 | 644 |
| 2025-12 | sensitivity | age | 9,660 | 9,660 | 147070413.1872 | 258 | 7 | 0 | 13 | 90 | 689 |
| 2025-12 | sensitivity | earnweek2 | 9,660 | 9,660 | 147070413.1872 | 258 | 7 | 0 | 13 | 90 | 689 |
| 2025-12 | sensitivity | educ | 9,660 | 9,660 | 147070413.1872 | 258 | 7 | 0 | 13 | 90 | 689 |
| 2025-12 | sensitivity | hourwage2 | 9,660 | 5,403 | 82247314.678 | 258 | 21 | 0 | 7 | 46 | 432 |
| 2025-12 | sensitivity | sex | 9,660 | 9,660 | 147070413.1872 | 258 | 7 | 0 | 13 | 90 | 689 |
| 2025-12 | sensitivity | uhrswork1 | 9,660 | 9,205 | 140618607.6676 | 258 | 7 | 0 | 13 | 89 | 668 |
| 2025-12 | strict | age | 9,345 | 9,125 | 138453233.1426 | 258 | 8 | 0 | 12 | 87 | 661 |
| 2025-12 | strict | earnweek2 | 9,345 | 6,358 | 95561018.916 | 258 | 16 | 0 | 9 | 56 | 485 |
| 2025-12 | strict | educ | 9,345 | 9,211 | 139798234.7413 | 258 | 8 | 0 | 12 | 88 | 664 |
| 2025-12 | strict | hourwage2 | 9,345 | 883 | 13666372.8506 | 258 | 86 | 0 | 1 | 9 | 60 |
| 2025-12 | strict | sex | 9,345 | 9,340 | 141803977.5702 | 258 | 8 | 0 | 12 | 88 | 673 |
| 2025-12 | strict | uhrswork1 | 9,345 | 8,809 | 134068676.8351 | 258 | 8 | 0 | 12 | 84 | 648 |
| 2026-01 | sensitivity | age | 9,197 | 9,197 | 145343693.5861 | 258 | 9 | 0 | 12 | 87 | 643 |
| 2026-01 | sensitivity | earnweek2 | 9,197 | 9,197 | 145343693.5861 | 258 | 9 | 0 | 12 | 87 | 643 |
| 2026-01 | sensitivity | educ | 9,197 | 9,197 | 145343693.5861 | 258 | 9 | 0 | 12 | 87 | 643 |
| 2026-01 | sensitivity | hourwage2 | 9,197 | 5,131 | 81374086.6873 | 258 | 19 | 0 | 6 | 43 | 407 |
| 2026-01 | sensitivity | sex | 9,197 | 9,197 | 145343693.5861 | 258 | 9 | 0 | 12 | 87 | 643 |
| 2026-01 | sensitivity | uhrswork1 | 9,197 | 8,813 | 139601288.867 | 258 | 9 | 0 | 12 | 81 | 619 |
| 2026-01 | strict | age | 8,959 | 8,768 | 138350349.925 | 258 | 9 | 0 | 11 | 82 | 612 |
| 2026-01 | strict | earnweek2 | 8,959 | 6,317 | 98656679.8544 | 258 | 13 | 0 | 9 | 58 | 462 |
| 2026-01 | strict | educ | 8,959 | 8,885 | 140118665.4784 | 258 | 9 | 0 | 11 | 83 | 627 |
| 2026-01 | strict | hourwage2 | 8,959 | 949 | 15065594.8588 | 258 | 87 | 0 | 1 | 9 | 71 |
| 2026-01 | strict | sex | 8,959 | 8,948 | 141187442.5336 | 258 | 9 | 0 | 12 | 85 | 629 |
| 2026-01 | strict | uhrswork1 | 8,959 | 8,522 | 134731791.4571 | 258 | 9 | 0 | 11 | 79 | 606 |
| 2026-02 | sensitivity | age | 9,641 | 9,641 | 145633933.1647 | 258 | 8 | 0 | 13 | 88 | 680 |
| 2026-02 | sensitivity | earnweek2 | 9,641 | 9,641 | 145633933.1647 | 258 | 8 | 0 | 13 | 88 | 680 |
| 2026-02 | sensitivity | educ | 9,641 | 9,641 | 145633933.1647 | 258 | 8 | 0 | 13 | 88 | 680 |
| 2026-02 | sensitivity | hourwage2 | 9,641 | 5,364 | 81283505.8287 | 258 | 20 | 0 | 7 | 45 | 440 |
| 2026-02 | sensitivity | sex | 9,641 | 9,641 | 145633933.1647 | 258 | 8 | 0 | 13 | 88 | 680 |
| 2026-02 | sensitivity | uhrswork1 | 9,641 | 9,208 | 139080144.5348 | 258 | 9 | 0 | 13 | 85 | 660 |
| 2026-02 | strict | age | 9,362 | 9,147 | 137877140.8924 | 258 | 8 | 0 | 12 | 82 | 655 |
| 2026-02 | strict | earnweek2 | 9,362 | 6,883 | 104054734.5215 | 258 | 12 | 0 | 9 | 62 | 496 |
| 2026-02 | strict | educ | 9,362 | 9,240 | 139427514.2591 | 258 | 8 | 0 | 13 | 82 | 659 |
| 2026-02 | strict | hourwage2 | 9,362 | 1,033 | 15414499.8416 | 258 | 82 | 0 | 1 | 10 | 66 |
| 2026-02 | strict | sex | 9,362 | 9,348 | 140920203.0169 | 258 | 8 | 0 | 13 | 84 | 665 |
| 2026-02 | strict | uhrswork1 | 9,362 | 8,890 | 133940919.5431 | 258 | 9 | 0 | 12 | 80 | 644 |
| 2026-03 | sensitivity | age | 9,495 | 9,495 | 146566013.2106 | 258 | 6 | 0 | 12 | 84 | 685 |
| 2026-03 | sensitivity | earnweek2 | 9,495 | 9,495 | 146566013.2106 | 258 | 6 | 0 | 12 | 84 | 685 |
| 2026-03 | sensitivity | educ | 9,495 | 9,495 | 146566013.2106 | 258 | 6 | 0 | 12 | 84 | 685 |
| 2026-03 | sensitivity | hourwage2 | 9,495 | 5,221 | 79823508.6795 | 258 | 17 | 0 | 7 | 43 | 434 |
| 2026-03 | sensitivity | sex | 9,495 | 9,495 | 146566013.2106 | 258 | 6 | 0 | 12 | 84 | 685 |
| 2026-03 | sensitivity | uhrswork1 | 9,495 | 9,120 | 141236144.085 | 258 | 6 | 0 | 11 | 83 | 663 |
| 2026-03 | strict | age | 9,262 | 9,054 | 138975506.4392 | 258 | 6 | 0 | 12 | 81 | 649 |
| 2026-03 | strict | earnweek2 | 9,262 | 6,982 | 107180759.8182 | 258 | 7 | 0 | 8 | 64 | 519 |
| 2026-03 | strict | educ | 9,262 | 9,102 | 139872706.2339 | 258 | 6 | 0 | 11 | 82 | 663 |
| 2026-03 | strict | hourwage2 | 9,262 | 1,171 | 18184361.3599 | 258 | 79 | 0 | 2 | 10 | 89 |
| 2026-03 | strict | sex | 9,262 | 9,252 | 142082668.6922 | 258 | 6 | 0 | 12 | 83 | 669 |
| 2026-03 | strict | uhrswork1 | 9,262 | 8,854 | 136316478.2183 | 258 | 6 | 0 | 11 | 82 | 648 |
| 2026-04 | sensitivity | age | 9,631 | 9,631 | 146440734.069 | 258 | 6 | 0 | 12 | 89 | 611 |
| 2026-04 | sensitivity | earnweek2 | 9,631 | 9,631 | 146440734.069 | 258 | 6 | 0 | 12 | 89 | 611 |
| 2026-04 | sensitivity | educ | 9,631 | 9,631 | 146440734.069 | 258 | 6 | 0 | 12 | 89 | 611 |
| 2026-04 | sensitivity | hourwage2 | 9,631 | 5,205 | 79311371.5718 | 258 | 23 | 0 | 7 | 45 | 457 |
| 2026-04 | sensitivity | sex | 9,631 | 9,631 | 146440734.069 | 258 | 6 | 0 | 12 | 89 | 611 |
| 2026-04 | sensitivity | uhrswork1 | 9,631 | 9,253 | 140979352.7157 | 258 | 8 | 0 | 11 | 84 | 591 |
| 2026-04 | strict | age | 9,307 | 9,123 | 138118269.7186 | 258 | 6 | 0 | 11 | 83 | 594 |
| 2026-04 | strict | earnweek2 | 9,307 | 6,677 | 101179475.3744 | 258 | 13 | 0 | 8 | 65 | 428 |
| 2026-04 | strict | educ | 9,307 | 9,192 | 139010786.2333 | 258 | 6 | 0 | 11 | 83 | 597 |
| 2026-04 | strict | hourwage2 | 9,307 | 1,012 | 15244150.9085 | 258 | 78 | 0 | 1 | 9 | 73 |
| 2026-04 | strict | sex | 9,307 | 9,304 | 140881036.1485 | 258 | 6 | 0 | 12 | 83 | 602 |
| 2026-04 | strict | uhrswork1 | 9,307 | 8,886 | 134638552.7681 | 258 | 8 | 0 | 11 | 81 | 580 |
| 2026-05 | sensitivity | age | 9,885 | 9,885 | 146326226.044 | 258 | 10 | 0 | 13 | 91 | 675 |
| 2026-05 | sensitivity | earnweek2 | 9,885 | 9,885 | 146326226.044 | 258 | 10 | 0 | 13 | 91 | 675 |
| 2026-05 | sensitivity | educ | 9,885 | 9,885 | 146326226.044 | 258 | 10 | 0 | 13 | 91 | 675 |
| 2026-05 | sensitivity | hourwage2 | 9,885 | 5,377 | 79762832.6459 | 258 | 22 | 0 | 7 | 45 | 461 |
| 2026-05 | sensitivity | sex | 9,885 | 9,885 | 146326226.044 | 258 | 10 | 0 | 13 | 91 | 675 |
| 2026-05 | sensitivity | uhrswork1 | 9,885 | 9,504 | 141014845.6944 | 258 | 10 | 0 | 13 | 89 | 652 |
| 2026-05 | strict | age | 9,605 | 9,383 | 138433196.4236 | 258 | 10 | 0 | 13 | 85 | 654 |
| 2026-05 | strict | earnweek2 | 9,605 | 6,800 | 100087758.6967 | 258 | 14 | 0 | 9 | 63 | 469 |
| 2026-05 | strict | educ | 9,605 | 9,493 | 140202684.8006 | 258 | 11 | 0 | 13 | 86 | 660 |
| 2026-05 | strict | hourwage2 | 9,605 | 997 | 14768749.7831 | 258 | 88 | 0 | 1 | 8 | 76 |
| 2026-05 | strict | sex | 9,605 | 9,591 | 141680359.9679 | 258 | 10 | 0 | 13 | 86 | 662 |
| 2026-05 | strict | uhrswork1 | 9,605 | 9,194 | 136147329.0665 | 258 | 10 | 0 | 13 | 83 | 639 |
| 2026-06 | sensitivity | age | 9,566 | 9,566 | 146261889.8857 | 258 | 7 | 0 | 12 | 91 | 607 |
| 2026-06 | sensitivity | earnweek2 | 9,566 | 9,566 | 146261889.8857 | 258 | 7 | 0 | 12 | 91 | 607 |
| 2026-06 | sensitivity | educ | 9,566 | 9,566 | 146261889.8857 | 258 | 7 | 0 | 12 | 91 | 607 |
| 2026-06 | sensitivity | hourwage2 | 9,566 | 5,273 | 80526130.6681 | 258 | 12 | 0 | 7 | 45 | 433 |
| 2026-06 | sensitivity | sex | 9,566 | 9,566 | 146261889.8857 | 258 | 7 | 0 | 12 | 91 | 607 |
| 2026-06 | sensitivity | uhrswork1 | 9,566 | 9,203 | 141193919.5813 | 258 | 7 | 0 | 12 | 88 | 585 |
| 2026-06 | strict | age | 9,250 | 9,037 | 137756790.3367 | 258 | 8 | 0 | 12 | 84 | 582 |
| 2026-06 | strict | earnweek2 | 9,250 | 6,500 | 98978247.3966 | 258 | 9 | 0 | 8 | 58 | 430 |
| 2026-06 | strict | educ | 9,250 | 9,131 | 139064217.6455 | 258 | 7 | 0 | 12 | 87 | 592 |
| 2026-06 | strict | hourwage2 | 9,250 | 917 | 14417273.5666 | 258 | 101 | 0 | 1 | 9 | 80 |
| 2026-06 | strict | sex | 9,250 | 9,241 | 140699991.8922 | 258 | 7 | 0 | 12 | 87 | 595 |
| 2026-06 | strict | uhrswork1 | 9,250 | 8,865 | 135459041.461 | 258 | 7 | 0 | 11 | 86 | 572 |
| 2026-07 | sensitivity | age | 9,455 | 9,455 | 146246604.5642 | 258 | 7 | 0 | 14 | 82 | 610 |
| 2026-07 | sensitivity | earnweek2 | 9,455 | 9,455 | 146246604.5642 | 258 | 7 | 0 | 14 | 82 | 610 |
| 2026-07 | sensitivity | educ | 9,455 | 9,455 | 146246604.5642 | 258 | 7 | 0 | 14 | 82 | 610 |
| 2026-07 | sensitivity | hourwage2 | 9,455 | 5,288 | 81999695.7055 | 258 | 17 | 0 | 8 | 41 | 453 |
| 2026-07 | sensitivity | sex | 9,455 | 9,455 | 146246604.5642 | 258 | 7 | 0 | 14 | 82 | 610 |
| 2026-07 | sensitivity | uhrswork1 | 9,455 | 9,027 | 139575627.5031 | 258 | 7 | 0 | 13 | 77 | 575 |
| 2026-07 | strict | age | 9,147 | 8,965 | 138152102.4724 | 258 | 7 | 0 | 13 | 79 | 586 |
| 2026-07 | strict | earnweek2 | 9,147 | 6,447 | 98310003.2334 | 258 | 13 | 0 | 9 | 59 | 408 |
| 2026-07 | strict | educ | 9,147 | 9,036 | 139017300.191 | 258 | 7 | 0 | 13 | 79 | 583 |
| 2026-07 | strict | hourwage2 | 9,147 | 887 | 13921748.0604 | 258 | 86 | 0 | 1 | 7 | 72 |
| 2026-07 | strict | sex | 9,147 | 9,142 | 140730645.9952 | 258 | 7 | 0 | 13 | 79 | 597 |
| 2026-07 | strict | uhrswork1 | 9,147 | 8,679 | 133485599.2107 | 258 | 7 | 0 | 12 | 74 | 561 |
| 2026-08 | sensitivity | age | 9,739 | 9,739 | 146070653.1343 | 258 | 6 | 0 | 13 | 91 | 630 |
| 2026-08 | sensitivity | earnweek2 | 9,739 | 9,739 | 146070653.1343 | 258 | 6 | 0 | 13 | 91 | 630 |
| 2026-08 | sensitivity | educ | 9,739 | 9,739 | 146070653.1343 | 258 | 6 | 0 | 13 | 91 | 630 |
| 2026-08 | sensitivity | hourwage2 | 9,739 | 5,387 | 81389151.2101 | 258 | 14 | 0 | 8 | 47 | 431 |
| 2026-08 | sensitivity | sex | 9,739 | 9,739 | 146070653.1343 | 258 | 6 | 0 | 13 | 91 | 630 |
| 2026-08 | sensitivity | uhrswork1 | 9,739 | 9,324 | 140379754.0213 | 258 | 6 | 0 | 12 | 86 | 610 |
| 2026-08 | strict | age | 9,414 | 9,233 | 138037469.6088 | 258 | 8 | 0 | 12 | 81 | 604 |
| 2026-08 | strict | earnweek2 | 9,414 | 6,575 | 98371587.8589 | 258 | 8 | 0 | 8 | 58 | 437 |
| 2026-08 | strict | educ | 9,414 | 9,266 | 138554806.4691 | 258 | 7 | 0 | 12 | 82 | 607 |
| 2026-08 | strict | hourwage2 | 9,414 | 932 | 14704571.7657 | 258 | 88 | 0 | 1 | 8 | 69 |
| 2026-08 | strict | sex | 9,414 | 9,402 | 140780173.485 | 258 | 7 | 0 | 12 | 85 | 611 |
| 2026-08 | strict | uhrswork1 | 9,414 | 8,949 | 134503153.8925 | 258 | 7 | 0 | 12 | 79 | 589 |
| 2026-09 | sensitivity | age | 9,655 | 9,655 | 146900271.8043 | 258 | 10 | 0 | 13 | 85 | 672 |
| 2026-09 | sensitivity | earnweek2 | 9,655 | 9,655 | 146900271.8043 | 258 | 10 | 0 | 13 | 85 | 672 |
| 2026-09 | sensitivity | educ | 9,655 | 9,655 | 146900271.8043 | 258 | 10 | 0 | 13 | 85 | 672 |
| 2026-09 | sensitivity | hourwage2 | 9,655 | 5,302 | 81229692.5643 | 258 | 22 | 0 | 7 | 46 | 387 |
| 2026-09 | sensitivity | sex | 9,655 | 9,655 | 146900271.8043 | 258 | 10 | 0 | 13 | 85 | 672 |
| 2026-09 | sensitivity | uhrswork1 | 9,655 | 9,247 | 140799211.2305 | 258 | 11 | 0 | 12 | 81 | 656 |
| 2026-09 | strict | age | 9,355 | 9,161 | 138733278.9098 | 258 | 11 | 0 | 12 | 79 | 645 |
| 2026-09 | strict | earnweek2 | 9,355 | 6,564 | 98575224.5003 | 258 | 18 | 0 | 9 | 59 | 476 |
| 2026-09 | strict | educ | 9,355 | 9,238 | 140055866.7109 | 258 | 11 | 0 | 13 | 80 | 647 |
| 2026-09 | strict | hourwage2 | 9,355 | 903 | 13834387.4019 | 258 | 92 | 0 | 1 | 9 | 71 |
| 2026-09 | strict | sex | 9,355 | 9,344 | 141679842.2962 | 258 | 11 | 0 | 13 | 80 | 652 |
| 2026-09 | strict | uhrswork1 | 9,355 | 8,918 | 135291872.7341 | 258 | 12 | 0 | 12 | 76 | 634 |

</details>

<details>
<summary>CPS earner_study, native occupation by component</summary>

| Component | Policy | Feature | Base n | Selected n | Exact selected weight | Units | Zero | Min | p50 | p90 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-01 | sensitivity | age | 10,500 | 10,500 | 145970693.7463 | 525 | 47 | 0 | 7 | 53 | 301 |
| 2025-01 | sensitivity | earnweek2 | 10,500 | 10,500 | 145970693.7463 | 525 | 47 | 0 | 7 | 53 | 301 |
| 2025-01 | sensitivity | educ | 10,500 | 10,500 | 145970693.7463 | 525 | 47 | 0 | 7 | 53 | 301 |
| 2025-01 | sensitivity | hourwage2 | 10,500 | 5,874 | 81332688.3002 | 525 | 87 | 0 | 3 | 26 | 222 |
| 2025-01 | sensitivity | sex | 10,500 | 10,500 | 145970693.7463 | 525 | 47 | 0 | 7 | 53 | 301 |
| 2025-01 | sensitivity | uhrswork1 | 10,500 | 9,986 | 139217824.7243 | 525 | 51 | 0 | 7 | 50 | 291 |
| 2025-01 | strict | age | 10,109 | 9,902 | 136820119.397 | 525 | 51 | 0 | 6 | 52 | 283 |
| 2025-01 | strict | earnweek2 | 10,109 | 7,032 | 96780513.7724 | 525 | 70 | 0 | 5 | 36 | 211 |
| 2025-01 | strict | educ | 10,109 | 10,005 | 138400986.1772 | 525 | 50 | 0 | 6 | 50 | 287 |
| 2025-01 | strict | hourwage2 | 10,109 | 928 | 12854295.519 | 525 | 276 | 0 | 0 | 5 | 48 |
| 2025-01 | strict | sex | 10,109 | 10,103 | 139861379.7007 | 525 | 50 | 0 | 6 | 52 | 290 |
| 2025-01 | strict | uhrswork1 | 10,109 | 9,566 | 132695572.9133 | 525 | 53 | 0 | 6 | 49 | 280 |
| 2025-02 | sensitivity | age | 10,257 | 10,257 | 146041919.2059 | 525 | 38 | 0 | 6 | 54 | 324 |
| 2025-02 | sensitivity | earnweek2 | 10,257 | 10,257 | 146041919.2059 | 525 | 38 | 0 | 6 | 54 | 324 |
| 2025-02 | sensitivity | educ | 10,257 | 10,257 | 146041919.2059 | 525 | 38 | 0 | 6 | 54 | 324 |
| 2025-02 | sensitivity | hourwage2 | 10,257 | 5,813 | 82401724.7218 | 525 | 84 | 0 | 4 | 26 | 182 |
| 2025-02 | sensitivity | sex | 10,257 | 10,257 | 146041919.2059 | 525 | 38 | 0 | 6 | 54 | 324 |
| 2025-02 | sensitivity | uhrswork1 | 10,257 | 9,820 | 140114793.8864 | 525 | 39 | 0 | 6 | 51 | 319 |
| 2025-02 | strict | age | 9,885 | 9,667 | 137198909.7787 | 525 | 43 | 0 | 6 | 50 | 302 |
| 2025-02 | strict | earnweek2 | 9,885 | 7,301 | 102984189.5558 | 525 | 60 | 0 | 4 | 36 | 229 |
| 2025-02 | strict | educ | 9,885 | 9,803 | 139152033.5944 | 525 | 41 | 0 | 6 | 51 | 309 |
| 2025-02 | strict | hourwage2 | 9,885 | 1,070 | 15706197.1658 | 525 | 242 | 0 | 1 | 5 | 34 |
| 2025-02 | strict | sex | 9,885 | 9,876 | 140054070.8954 | 525 | 39 | 0 | 6 | 51 | 311 |
| 2025-02 | strict | uhrswork1 | 9,885 | 9,396 | 133509892.9451 | 525 | 41 | 0 | 6 | 48 | 304 |
| 2025-03 | sensitivity | age | 9,964 | 9,964 | 146762380.6128 | 525 | 35 | 0 | 6 | 51 | 274 |
| 2025-03 | sensitivity | earnweek2 | 9,964 | 9,964 | 146762380.6128 | 525 | 35 | 0 | 6 | 51 | 274 |
| 2025-03 | sensitivity | educ | 9,964 | 9,964 | 146762380.6128 | 525 | 35 | 0 | 6 | 51 | 274 |
| 2025-03 | sensitivity | hourwage2 | 9,964 | 5,608 | 82172338.4757 | 525 | 78 | 0 | 3 | 27 | 171 |
| 2025-03 | sensitivity | sex | 9,964 | 9,964 | 146762380.6128 | 525 | 35 | 0 | 6 | 51 | 274 |
| 2025-03 | sensitivity | uhrswork1 | 9,964 | 9,535 | 140706915.3167 | 525 | 39 | 0 | 6 | 49 | 267 |
| 2025-03 | strict | age | 9,574 | 9,374 | 137206058.8079 | 525 | 39 | 0 | 6 | 46 | 256 |
| 2025-03 | strict | earnweek2 | 9,574 | 7,317 | 106348108.3612 | 525 | 53 | 0 | 5 | 37 | 205 |
| 2025-03 | strict | educ | 9,574 | 9,447 | 138568147.2205 | 525 | 37 | 0 | 6 | 47 | 261 |
| 2025-03 | strict | hourwage2 | 9,574 | 1,140 | 16692017.7472 | 525 | 228 | 0 | 1 | 6 | 42 |
| 2025-03 | strict | sex | 9,574 | 9,561 | 140058586.0308 | 525 | 36 | 0 | 6 | 47 | 262 |
| 2025-03 | strict | uhrswork1 | 9,574 | 9,125 | 134002984.003 | 525 | 39 | 0 | 6 | 47 | 256 |
| 2025-04 | sensitivity | age | 10,005 | 10,005 | 147141560.9967 | 525 | 43 | 0 | 6 | 52 | 264 |
| 2025-04 | sensitivity | earnweek2 | 10,005 | 10,005 | 147141560.9967 | 525 | 43 | 0 | 6 | 52 | 264 |
| 2025-04 | sensitivity | educ | 10,005 | 10,005 | 147141560.9967 | 525 | 43 | 0 | 6 | 52 | 264 |
| 2025-04 | sensitivity | hourwage2 | 10,005 | 5,477 | 79823595.2537 | 525 | 90 | 0 | 3 | 26 | 185 |
| 2025-04 | sensitivity | sex | 10,005 | 10,005 | 147141560.9967 | 525 | 43 | 0 | 6 | 52 | 264 |
| 2025-04 | sensitivity | uhrswork1 | 10,005 | 9,626 | 141829456.5804 | 525 | 46 | 0 | 6 | 50 | 249 |
| 2025-04 | strict | age | 9,599 | 9,388 | 137420779.4191 | 525 | 49 | 0 | 6 | 49 | 255 |
| 2025-04 | strict | earnweek2 | 9,599 | 6,807 | 99636155.4164 | 525 | 70 | 0 | 4 | 35 | 185 |
| 2025-04 | strict | educ | 9,599 | 9,470 | 138349440.9316 | 525 | 49 | 0 | 6 | 50 | 256 |
| 2025-04 | strict | hourwage2 | 9,599 | 1,013 | 14859081.2783 | 525 | 249 | 0 | 1 | 6 | 46 |
| 2025-04 | strict | sex | 9,599 | 9,596 | 140381999.3897 | 525 | 48 | 0 | 6 | 50 | 259 |
| 2025-04 | strict | uhrswork1 | 9,599 | 9,187 | 134688224.1724 | 525 | 52 | 0 | 6 | 48 | 243 |
| 2025-05 | sensitivity | age | 9,784 | 9,784 | 146504636.0167 | 525 | 46 | 0 | 6 | 51 | 278 |
| 2025-05 | sensitivity | earnweek2 | 9,784 | 9,784 | 146504636.0167 | 525 | 46 | 0 | 6 | 51 | 278 |
| 2025-05 | sensitivity | educ | 9,784 | 9,784 | 146504636.0167 | 525 | 46 | 0 | 6 | 51 | 278 |
| 2025-05 | sensitivity | hourwage2 | 9,784 | 5,505 | 83476328.1163 | 525 | 84 | 0 | 3 | 24 | 165 |
| 2025-05 | sensitivity | sex | 9,784 | 9,784 | 146504636.0167 | 525 | 46 | 0 | 6 | 51 | 278 |
| 2025-05 | sensitivity | uhrswork1 | 9,784 | 9,403 | 140868228.1842 | 525 | 50 | 0 | 6 | 49 | 264 |
| 2025-05 | strict | age | 9,392 | 9,174 | 137005761.7969 | 525 | 50 | 0 | 6 | 49 | 267 |
| 2025-05 | strict | earnweek2 | 9,392 | 6,683 | 99466798.1125 | 525 | 66 | 0 | 4 | 34 | 193 |
| 2025-05 | strict | educ | 9,392 | 9,288 | 138665418.9938 | 525 | 50 | 0 | 6 | 50 | 265 |
| 2025-05 | strict | hourwage2 | 9,392 | 997 | 15256324.6651 | 525 | 255 | 0 | 1 | 5 | 32 |
| 2025-05 | strict | sex | 9,392 | 9,392 | 140317148.8113 | 525 | 50 | 0 | 6 | 50 | 270 |
| 2025-05 | strict | uhrswork1 | 9,392 | 8,964 | 133789035.1377 | 525 | 54 | 0 | 5 | 47 | 257 |
| 2025-06 | sensitivity | age | 9,916 | 9,916 | 147001633.2676 | 525 | 28 | 0 | 7 | 50 | 276 |
| 2025-06 | sensitivity | earnweek2 | 9,916 | 9,916 | 147001633.2676 | 525 | 28 | 0 | 7 | 50 | 276 |
| 2025-06 | sensitivity | educ | 9,916 | 9,916 | 147001633.2676 | 525 | 28 | 0 | 7 | 50 | 276 |
| 2025-06 | sensitivity | hourwage2 | 9,916 | 5,440 | 80357384.6338 | 525 | 83 | 0 | 4 | 26 | 161 |
| 2025-06 | sensitivity | sex | 9,916 | 9,916 | 147001633.2676 | 525 | 28 | 0 | 7 | 50 | 276 |
| 2025-06 | sensitivity | uhrswork1 | 9,916 | 9,487 | 140747220.2372 | 525 | 31 | 0 | 6 | 48 | 267 |
| 2025-06 | strict | age | 9,594 | 9,380 | 138460224.9243 | 525 | 31 | 0 | 6 | 47 | 270 |
| 2025-06 | strict | earnweek2 | 9,594 | 6,697 | 99094959.5346 | 525 | 60 | 0 | 4 | 34 | 201 |
| 2025-06 | strict | educ | 9,594 | 9,477 | 140015753.2555 | 525 | 30 | 0 | 6 | 47 | 268 |
| 2025-06 | strict | hourwage2 | 9,594 | 929 | 14111437.0626 | 525 | 249 | 0 | 1 | 5 | 35 |
| 2025-06 | strict | sex | 9,594 | 9,590 | 141587374.587 | 525 | 30 | 0 | 6 | 49 | 271 |
| 2025-06 | strict | uhrswork1 | 9,594 | 9,102 | 134598752.3347 | 525 | 34 | 0 | 6 | 46 | 261 |
| 2025-07 | sensitivity | age | 9,610 | 9,610 | 147298395.1237 | 525 | 53 | 0 | 6 | 50 | 237 |
| 2025-07 | sensitivity | earnweek2 | 9,610 | 9,610 | 147298395.1237 | 525 | 53 | 0 | 6 | 50 | 237 |
| 2025-07 | sensitivity | educ | 9,610 | 9,610 | 147298395.1237 | 525 | 53 | 0 | 6 | 50 | 237 |
| 2025-07 | sensitivity | hourwage2 | 9,610 | 5,309 | 81418746.384 | 525 | 99 | 0 | 3 | 25 | 164 |
| 2025-07 | sensitivity | sex | 9,610 | 9,610 | 147298395.1237 | 525 | 53 | 0 | 6 | 50 | 237 |
| 2025-07 | sensitivity | uhrswork1 | 9,610 | 9,152 | 141097421.8433 | 525 | 55 | 0 | 6 | 48 | 226 |
| 2025-07 | strict | age | 9,252 | 9,068 | 138036056.2652 | 525 | 55 | 0 | 6 | 48 | 222 |
| 2025-07 | strict | earnweek2 | 9,252 | 6,335 | 96551152.9662 | 525 | 76 | 0 | 4 | 34 | 164 |
| 2025-07 | strict | educ | 9,252 | 9,133 | 138989569.6887 | 525 | 54 | 0 | 6 | 50 | 227 |
| 2025-07 | strict | hourwage2 | 9,252 | 849 | 13192519.6535 | 525 | 264 | 0 | 0 | 4 | 30 |
| 2025-07 | strict | sex | 9,252 | 9,244 | 141003927.3237 | 525 | 54 | 0 | 6 | 50 | 227 |
| 2025-07 | strict | uhrswork1 | 9,252 | 8,765 | 134304402.1361 | 525 | 59 | 0 | 5 | 46 | 216 |
| 2025-08 | sensitivity | age | 10,005 | 10,005 | 146233840.4902 | 525 | 45 | 0 | 6 | 50 | 311 |
| 2025-08 | sensitivity | earnweek2 | 10,005 | 10,005 | 146233840.4902 | 525 | 45 | 0 | 6 | 50 | 311 |
| 2025-08 | sensitivity | educ | 10,005 | 10,005 | 146233840.4902 | 525 | 45 | 0 | 6 | 50 | 311 |
| 2025-08 | sensitivity | hourwage2 | 10,005 | 5,593 | 81828240.5062 | 525 | 89 | 0 | 4 | 25 | 169 |
| 2025-08 | sensitivity | sex | 10,005 | 10,005 | 146233840.4902 | 525 | 45 | 0 | 6 | 50 | 311 |
| 2025-08 | sensitivity | uhrswork1 | 10,005 | 9,550 | 140024605.2793 | 525 | 48 | 0 | 6 | 48 | 301 |
| 2025-08 | strict | age | 9,656 | 9,447 | 137634717.1271 | 525 | 47 | 0 | 6 | 48 | 283 |
| 2025-08 | strict | earnweek2 | 9,656 | 6,805 | 98367333.5605 | 525 | 65 | 0 | 5 | 36 | 204 |
| 2025-08 | strict | educ | 9,656 | 9,515 | 138590044.9281 | 525 | 47 | 0 | 6 | 48 | 286 |
| 2025-08 | strict | hourwage2 | 9,656 | 1,010 | 14867738.9418 | 525 | 242 | 0 | 1 | 5 | 48 |
| 2025-08 | strict | sex | 9,656 | 9,642 | 140520000.4457 | 525 | 46 | 0 | 6 | 50 | 290 |
| 2025-08 | strict | uhrswork1 | 9,656 | 9,156 | 133798530.6701 | 525 | 51 | 0 | 6 | 46 | 279 |
| 2025-09 | sensitivity | age | 10,093 | 10,093 | 146915526.9903 | 525 | 47 | 0 | 7 | 53 | 271 |
| 2025-09 | sensitivity | earnweek2 | 10,093 | 10,093 | 146915526.9903 | 525 | 47 | 0 | 7 | 53 | 271 |
| 2025-09 | sensitivity | educ | 10,093 | 10,093 | 146915526.9903 | 525 | 47 | 0 | 7 | 53 | 271 |
| 2025-09 | sensitivity | hourwage2 | 10,093 | 5,579 | 80655959.0356 | 525 | 86 | 0 | 4 | 27 | 170 |
| 2025-09 | sensitivity | sex | 10,093 | 10,093 | 146915526.9903 | 525 | 47 | 0 | 7 | 53 | 271 |
| 2025-09 | sensitivity | uhrswork1 | 10,093 | 9,667 | 141212564.0895 | 525 | 47 | 0 | 7 | 50 | 264 |
| 2025-09 | strict | age | 9,736 | 9,525 | 138369287.6311 | 525 | 51 | 0 | 6 | 51 | 258 |
| 2025-09 | strict | earnweek2 | 9,736 | 6,786 | 97222789.5506 | 525 | 67 | 0 | 5 | 35 | 202 |
| 2025-09 | strict | educ | 9,736 | 9,586 | 139348076.07 | 525 | 50 | 0 | 6 | 51 | 259 |
| 2025-09 | strict | hourwage2 | 9,736 | 896 | 13794772.8019 | 525 | 255 | 0 | 1 | 5 | 36 |
| 2025-09 | strict | sex | 9,736 | 9,729 | 141278731.8108 | 525 | 50 | 0 | 7 | 52 | 262 |
| 2025-09 | strict | uhrswork1 | 9,736 | 9,268 | 135082070.2842 | 525 | 50 | 0 | 6 | 48 | 255 |
| 2025-11 | sensitivity | age | 9,745 | 9,745 | 146613551.1035 | 525 | 44 | 0 | 6 | 51 | 279 |
| 2025-11 | sensitivity | earnweek2 | 9,745 | 9,745 | 146613551.1035 | 525 | 44 | 0 | 6 | 51 | 279 |
| 2025-11 | sensitivity | educ | 9,745 | 9,745 | 146613551.1035 | 525 | 44 | 0 | 6 | 51 | 279 |
| 2025-11 | sensitivity | hourwage2 | 9,745 | 5,479 | 81982841.2355 | 525 | 98 | 0 | 3 | 26 | 147 |
| 2025-11 | sensitivity | sex | 9,745 | 9,745 | 146613551.1035 | 525 | 44 | 0 | 6 | 51 | 279 |
| 2025-11 | sensitivity | uhrswork1 | 9,745 | 9,338 | 141317098.6011 | 525 | 47 | 0 | 6 | 48 | 268 |
| 2025-11 | strict | age | 9,352 | 9,134 | 136788185.9537 | 525 | 51 | 0 | 6 | 48 | 262 |
| 2025-11 | strict | earnweek2 | 9,352 | 6,490 | 96426882.728 | 525 | 73 | 0 | 4 | 33 | 202 |
| 2025-11 | strict | educ | 9,352 | 9,262 | 138612908.055 | 525 | 48 | 0 | 6 | 49 | 265 |
| 2025-11 | strict | hourwage2 | 9,352 | 950 | 14367834.1098 | 525 | 269 | 0 | 0 | 5 | 29 |
| 2025-11 | strict | sex | 9,352 | 9,347 | 140132850.1 | 525 | 47 | 0 | 6 | 49 | 268 |
| 2025-11 | strict | uhrswork1 | 9,352 | 8,900 | 134103320.1634 | 525 | 50 | 0 | 5 | 47 | 254 |
| 2025-12 | sensitivity | age | 9,660 | 9,660 | 147070413.1872 | 525 | 45 | 0 | 6 | 49 | 311 |
| 2025-12 | sensitivity | earnweek2 | 9,660 | 9,660 | 147070413.1872 | 525 | 45 | 0 | 6 | 49 | 311 |
| 2025-12 | sensitivity | educ | 9,660 | 9,660 | 147070413.1872 | 525 | 45 | 0 | 6 | 49 | 311 |
| 2025-12 | sensitivity | hourwage2 | 9,660 | 5,403 | 82247314.678 | 525 | 91 | 0 | 3 | 26 | 169 |
| 2025-12 | sensitivity | sex | 9,660 | 9,660 | 147070413.1872 | 525 | 45 | 0 | 6 | 49 | 311 |
| 2025-12 | sensitivity | uhrswork1 | 9,660 | 9,205 | 140618607.6676 | 525 | 46 | 0 | 6 | 47 | 297 |
| 2025-12 | strict | age | 9,257 | 9,040 | 136885710.7681 | 525 | 50 | 0 | 5 | 47 | 290 |
| 2025-12 | strict | earnweek2 | 9,257 | 6,330 | 95145017.6381 | 525 | 77 | 0 | 4 | 34 | 209 |
| 2025-12 | strict | educ | 9,257 | 9,125 | 138175039.5132 | 525 | 49 | 0 | 5 | 47 | 297 |
| 2025-12 | strict | hourwage2 | 9,257 | 880 | 13618769.1307 | 525 | 282 | 0 | 0 | 5 | 25 |
| 2025-12 | strict | sex | 9,257 | 9,252 | 140135792.1271 | 525 | 49 | 0 | 6 | 48 | 301 |
| 2025-12 | strict | uhrswork1 | 9,257 | 8,729 | 132588957.9394 | 525 | 50 | 0 | 5 | 45 | 286 |
| 2026-01 | sensitivity | age | 9,197 | 9,197 | 145343693.5861 | 525 | 44 | 0 | 6 | 47 | 256 |
| 2026-01 | sensitivity | earnweek2 | 9,197 | 9,197 | 145343693.5861 | 525 | 44 | 0 | 6 | 47 | 256 |
| 2026-01 | sensitivity | educ | 9,197 | 9,197 | 145343693.5861 | 525 | 44 | 0 | 6 | 47 | 256 |
| 2026-01 | sensitivity | hourwage2 | 9,197 | 5,131 | 81374086.6873 | 525 | 89 | 0 | 3 | 23 | 176 |
| 2026-01 | sensitivity | sex | 9,197 | 9,197 | 145343693.5861 | 525 | 44 | 0 | 6 | 47 | 256 |
| 2026-01 | sensitivity | uhrswork1 | 9,197 | 8,813 | 139601288.867 | 525 | 50 | 0 | 5 | 44 | 249 |
| 2026-01 | strict | age | 8,889 | 8,706 | 137420086.924 | 525 | 44 | 0 | 5 | 46 | 244 |
| 2026-01 | strict | earnweek2 | 8,889 | 6,284 | 98322882.8033 | 525 | 71 | 0 | 4 | 32 | 177 |
| 2026-01 | strict | educ | 8,889 | 8,821 | 139069860.6186 | 525 | 44 | 0 | 6 | 46 | 253 |
| 2026-01 | strict | hourwage2 | 8,889 | 945 | 15030920.6353 | 525 | 269 | 0 | 0 | 5 | 36 |
| 2026-01 | strict | sex | 8,889 | 8,879 | 140064799.7148 | 525 | 44 | 0 | 6 | 47 | 253 |
| 2026-01 | strict | uhrswork1 | 8,889 | 8,464 | 133770597.049 | 525 | 50 | 0 | 5 | 42 | 244 |
| 2026-02 | sensitivity | age | 9,641 | 9,641 | 145633933.1647 | 525 | 33 | 0 | 7 | 50 | 256 |
| 2026-02 | sensitivity | earnweek2 | 9,641 | 9,641 | 145633933.1647 | 525 | 33 | 0 | 7 | 50 | 256 |
| 2026-02 | sensitivity | educ | 9,641 | 9,641 | 145633933.1647 | 525 | 33 | 0 | 7 | 50 | 256 |
| 2026-02 | sensitivity | hourwage2 | 9,641 | 5,364 | 81283505.8287 | 525 | 92 | 0 | 3 | 24 | 156 |
| 2026-02 | sensitivity | sex | 9,641 | 9,641 | 145633933.1647 | 525 | 33 | 0 | 7 | 50 | 256 |
| 2026-02 | sensitivity | uhrswork1 | 9,641 | 9,208 | 139080144.5348 | 525 | 35 | 0 | 6 | 46 | 248 |
| 2026-02 | strict | age | 9,270 | 9,066 | 136596897.7639 | 525 | 38 | 0 | 6 | 47 | 243 |
| 2026-02 | strict | earnweek2 | 9,270 | 6,851 | 103550435.6924 | 525 | 59 | 0 | 5 | 36 | 183 |
| 2026-02 | strict | educ | 9,270 | 9,157 | 138118628.5515 | 525 | 38 | 0 | 6 | 48 | 248 |
| 2026-02 | strict | hourwage2 | 9,270 | 1,031 | 15359564.5658 | 525 | 265 | 0 | 0 | 5 | 35 |
| 2026-02 | strict | sex | 9,270 | 9,257 | 139506968.8104 | 525 | 37 | 0 | 6 | 49 | 247 |
| 2026-02 | strict | uhrswork1 | 9,270 | 8,797 | 132546917.0083 | 525 | 40 | 0 | 6 | 44 | 240 |
| 2026-03 | sensitivity | age | 9,495 | 9,495 | 146566013.2106 | 525 | 42 | 0 | 6 | 46 | 280 |
| 2026-03 | sensitivity | earnweek2 | 9,495 | 9,495 | 146566013.2106 | 525 | 42 | 0 | 6 | 46 | 280 |
| 2026-03 | sensitivity | educ | 9,495 | 9,495 | 146566013.2106 | 525 | 42 | 0 | 6 | 46 | 280 |
| 2026-03 | sensitivity | hourwage2 | 9,495 | 5,221 | 79823508.6795 | 525 | 91 | 0 | 3 | 24 | 163 |
| 2026-03 | sensitivity | sex | 9,495 | 9,495 | 146566013.2106 | 525 | 42 | 0 | 6 | 46 | 280 |
| 2026-03 | sensitivity | uhrswork1 | 9,495 | 9,120 | 141236144.085 | 525 | 42 | 0 | 6 | 45 | 276 |
| 2026-03 | strict | age | 9,173 | 8,981 | 137932965.1901 | 525 | 42 | 0 | 6 | 43 | 264 |
| 2026-03 | strict | earnweek2 | 9,173 | 6,954 | 106749409.274 | 525 | 60 | 0 | 5 | 32 | 203 |
| 2026-03 | strict | educ | 9,173 | 9,024 | 138718228.2259 | 525 | 43 | 0 | 6 | 44 | 262 |
| 2026-03 | strict | hourwage2 | 9,173 | 1,171 | 18214833.9728 | 525 | 223 | 0 | 1 | 6 | 43 |
| 2026-03 | strict | sex | 9,173 | 9,163 | 140730594.4055 | 525 | 42 | 0 | 6 | 45 | 268 |
| 2026-03 | strict | uhrswork1 | 9,173 | 8,776 | 135149373.2438 | 525 | 43 | 0 | 6 | 44 | 264 |
| 2026-04 | sensitivity | age | 9,631 | 9,631 | 146440734.069 | 525 | 40 | 0 | 6 | 50 | 301 |
| 2026-04 | sensitivity | earnweek2 | 9,631 | 9,631 | 146440734.069 | 525 | 40 | 0 | 6 | 50 | 301 |
| 2026-04 | sensitivity | educ | 9,631 | 9,631 | 146440734.069 | 525 | 40 | 0 | 6 | 50 | 301 |
| 2026-04 | sensitivity | hourwage2 | 9,631 | 5,205 | 79311371.5718 | 525 | 87 | 0 | 3 | 24 | 165 |
| 2026-04 | sensitivity | sex | 9,631 | 9,631 | 146440734.069 | 525 | 40 | 0 | 6 | 50 | 301 |
| 2026-04 | sensitivity | uhrswork1 | 9,631 | 9,253 | 140979352.7157 | 525 | 43 | 0 | 6 | 48 | 296 |
| 2026-04 | strict | age | 9,216 | 9,040 | 136657813.7586 | 525 | 45 | 0 | 5 | 49 | 285 |
| 2026-04 | strict | earnweek2 | 9,216 | 6,655 | 100706693.089 | 525 | 61 | 0 | 4 | 36 | 207 |
| 2026-04 | strict | educ | 9,216 | 9,105 | 137468569.1902 | 525 | 45 | 0 | 5 | 47 | 288 |
| 2026-04 | strict | hourwage2 | 9,216 | 1,012 | 15249268.2237 | 525 | 258 | 0 | 1 | 5 | 39 |
| 2026-04 | strict | sex | 9,216 | 9,214 | 139274685.0371 | 525 | 44 | 0 | 6 | 49 | 291 |
| 2026-04 | strict | uhrswork1 | 9,216 | 8,803 | 133185196.6825 | 525 | 50 | 0 | 5 | 48 | 284 |
| 2026-05 | sensitivity | age | 9,885 | 9,885 | 146326226.044 | 525 | 36 | 0 | 6 | 50 | 261 |
| 2026-05 | sensitivity | earnweek2 | 9,885 | 9,885 | 146326226.044 | 525 | 36 | 0 | 6 | 50 | 261 |
| 2026-05 | sensitivity | educ | 9,885 | 9,885 | 146326226.044 | 525 | 36 | 0 | 6 | 50 | 261 |
| 2026-05 | sensitivity | hourwage2 | 9,885 | 5,377 | 79762832.6459 | 525 | 93 | 0 | 3 | 26 | 168 |
| 2026-05 | sensitivity | sex | 9,885 | 9,885 | 146326226.044 | 525 | 36 | 0 | 6 | 50 | 261 |
| 2026-05 | sensitivity | uhrswork1 | 9,885 | 9,504 | 141014845.6944 | 525 | 39 | 0 | 6 | 48 | 254 |
| 2026-05 | strict | age | 9,544 | 9,332 | 137700794.5949 | 525 | 40 | 0 | 6 | 47 | 250 |
| 2026-05 | strict | earnweek2 | 9,544 | 6,782 | 99716896.1699 | 525 | 61 | 0 | 4 | 34 | 184 |
| 2026-05 | strict | educ | 9,544 | 9,439 | 139481342.8305 | 525 | 40 | 0 | 6 | 47 | 257 |
| 2026-05 | strict | hourwage2 | 9,544 | 997 | 14737161.0104 | 525 | 262 | 0 | 1 | 5 | 31 |
| 2026-05 | strict | sex | 9,544 | 9,531 | 140872607.601 | 525 | 39 | 0 | 6 | 49 | 256 |
| 2026-05 | strict | uhrswork1 | 9,544 | 9,142 | 135437891.4525 | 525 | 42 | 0 | 6 | 45 | 251 |
| 2026-06 | sensitivity | age | 9,566 | 9,566 | 146261889.8857 | 525 | 37 | 0 | 6 | 52 | 287 |
| 2026-06 | sensitivity | earnweek2 | 9,566 | 9,566 | 146261889.8857 | 525 | 37 | 0 | 6 | 52 | 287 |
| 2026-06 | sensitivity | educ | 9,566 | 9,566 | 146261889.8857 | 525 | 37 | 0 | 6 | 52 | 287 |
| 2026-06 | sensitivity | hourwage2 | 9,566 | 5,273 | 80526130.6681 | 525 | 79 | 0 | 3 | 23 | 156 |
| 2026-06 | sensitivity | sex | 9,566 | 9,566 | 146261889.8857 | 525 | 37 | 0 | 6 | 52 | 287 |
| 2026-06 | sensitivity | uhrswork1 | 9,566 | 9,203 | 141193919.5813 | 525 | 39 | 0 | 5 | 49 | 283 |
| 2026-06 | strict | age | 9,200 | 8,998 | 137167929.8307 | 525 | 39 | 0 | 5 | 48 | 276 |
| 2026-06 | strict | earnweek2 | 9,200 | 6,487 | 98856728.6319 | 525 | 66 | 0 | 4 | 36 | 201 |
| 2026-06 | strict | educ | 9,200 | 9,086 | 138415551.357 | 525 | 39 | 0 | 5 | 49 | 277 |
| 2026-06 | strict | hourwage2 | 9,200 | 916 | 14402109.3153 | 525 | 267 | 0 | 0 | 5 | 33 |
| 2026-06 | strict | sex | 9,200 | 9,191 | 139985434.0777 | 525 | 39 | 0 | 5 | 49 | 281 |
| 2026-06 | strict | uhrswork1 | 9,200 | 8,815 | 134753983.9084 | 525 | 41 | 0 | 5 | 47 | 276 |
| 2026-07 | sensitivity | age | 9,455 | 9,455 | 146246604.5642 | 525 | 41 | 0 | 6 | 48 | 249 |
| 2026-07 | sensitivity | earnweek2 | 9,455 | 9,455 | 146246604.5642 | 525 | 41 | 0 | 6 | 48 | 249 |
| 2026-07 | sensitivity | educ | 9,455 | 9,455 | 146246604.5642 | 525 | 41 | 0 | 6 | 48 | 249 |
| 2026-07 | sensitivity | hourwage2 | 9,455 | 5,288 | 81999695.7055 | 525 | 95 | 0 | 3 | 25 | 159 |
| 2026-07 | sensitivity | sex | 9,455 | 9,455 | 146246604.5642 | 525 | 41 | 0 | 6 | 48 | 249 |
| 2026-07 | sensitivity | uhrswork1 | 9,455 | 9,027 | 139575627.5031 | 525 | 42 | 0 | 6 | 47 | 237 |
| 2026-07 | strict | age | 9,087 | 8,908 | 137192561.8849 | 525 | 46 | 0 | 6 | 46 | 245 |
| 2026-07 | strict | earnweek2 | 9,087 | 6,430 | 98063424.9589 | 525 | 66 | 0 | 4 | 34 | 177 |
| 2026-07 | strict | educ | 9,087 | 8,979 | 138109321.7973 | 525 | 44 | 0 | 6 | 46 | 243 |
| 2026-07 | strict | hourwage2 | 9,087 | 883 | 13836863.9923 | 525 | 274 | 0 | 0 | 5 | 40 |
| 2026-07 | strict | sex | 9,087 | 9,082 | 139753447.2823 | 525 | 44 | 0 | 6 | 46 | 247 |
| 2026-07 | strict | uhrswork1 | 9,087 | 8,626 | 132571216.9947 | 525 | 45 | 0 | 6 | 46 | 236 |
| 2026-08 | sensitivity | age | 9,739 | 9,739 | 146070653.1343 | 525 | 44 | 0 | 6 | 52 | 278 |
| 2026-08 | sensitivity | earnweek2 | 9,739 | 9,739 | 146070653.1343 | 525 | 44 | 0 | 6 | 52 | 278 |
| 2026-08 | sensitivity | educ | 9,739 | 9,739 | 146070653.1343 | 525 | 44 | 0 | 6 | 52 | 278 |
| 2026-08 | sensitivity | hourwage2 | 9,739 | 5,387 | 81389151.2101 | 525 | 86 | 0 | 3 | 26 | 182 |
| 2026-08 | sensitivity | sex | 9,739 | 9,739 | 146070653.1343 | 525 | 44 | 0 | 6 | 52 | 278 |
| 2026-08 | sensitivity | uhrswork1 | 9,739 | 9,324 | 140379754.0213 | 525 | 47 | 0 | 6 | 50 | 270 |
| 2026-08 | strict | age | 9,353 | 9,174 | 137216611.4996 | 525 | 47 | 0 | 5 | 48 | 265 |
| 2026-08 | strict | earnweek2 | 9,353 | 6,569 | 98214046.0223 | 525 | 60 | 0 | 4 | 35 | 190 |
| 2026-08 | strict | educ | 9,353 | 9,207 | 137721019.6727 | 525 | 46 | 0 | 5 | 49 | 264 |
| 2026-08 | strict | hourwage2 | 9,353 | 928 | 14639707.9065 | 525 | 269 | 0 | 0 | 6 | 36 |
| 2026-08 | strict | sex | 9,353 | 9,341 | 139949502.0926 | 525 | 46 | 0 | 5 | 50 | 267 |
| 2026-08 | strict | uhrswork1 | 9,353 | 8,893 | 133723735.6657 | 525 | 49 | 0 | 5 | 48 | 255 |
| 2026-09 | sensitivity | age | 9,655 | 9,655 | 146900271.8043 | 525 | 40 | 0 | 6 | 48 | 290 |
| 2026-09 | sensitivity | earnweek2 | 9,655 | 9,655 | 146900271.8043 | 525 | 40 | 0 | 6 | 48 | 290 |
| 2026-09 | sensitivity | educ | 9,655 | 9,655 | 146900271.8043 | 525 | 40 | 0 | 6 | 48 | 290 |
| 2026-09 | sensitivity | hourwage2 | 9,655 | 5,302 | 81229692.5643 | 525 | 81 | 0 | 3 | 24 | 181 |
| 2026-09 | sensitivity | sex | 9,655 | 9,655 | 146900271.8043 | 525 | 40 | 0 | 6 | 48 | 290 |
| 2026-09 | sensitivity | uhrswork1 | 9,655 | 9,247 | 140799211.2305 | 525 | 41 | 0 | 6 | 48 | 282 |
| 2026-09 | strict | age | 9,295 | 9,109 | 137892150.7993 | 525 | 42 | 0 | 6 | 45 | 274 |
| 2026-09 | strict | earnweek2 | 9,295 | 6,531 | 98123654.5471 | 525 | 72 | 0 | 4 | 32 | 205 |
| 2026-09 | strict | educ | 9,295 | 9,182 | 139164081.0501 | 525 | 42 | 0 | 6 | 46 | 280 |
| 2026-09 | strict | hourwage2 | 9,295 | 899 | 13787487.9279 | 525 | 259 | 0 | 1 | 4 | 35 |
| 2026-09 | strict | sex | 9,295 | 9,286 | 140836580.3556 | 525 | 42 | 0 | 6 | 46 | 281 |
| 2026-09 | strict | uhrswork1 | 9,295 | 8,864 | 134486568.6977 | 525 | 43 | 0 | 6 | 45 | 273 |

</details>

### State margins

These are annual weighted mover counts by prior and current state. A dash means no supported margin in that direction. The all-mover columns include the job-related subset. National WHYMOVE counts and exact mass for the four job-related codes are reported above. Typed state suffixes follow the pinned 2025 state/DC geography registry. Per-state reason-specific flows beyond the all/job-related split are outside the published product.

<details>
<summary>ASEC 2025 weighted movers by state, direction, policy and population</summary>

| State FIPS | All strict, out / in | All sensitivity, out / in | Job-related strict, out / in | Job-related sensitivity, out / in |
| --- | --- | --- | --- | --- |
| 01 | 27232.91 / 50878.21 | 36021.91 / 50878.21 | 23523.7 / 9631.31 | 23523.7 / 9631.31 |
| 02 | 29822.36 / 13790.46 | 41783.48 / 16259.28 | 29822.36 / 8399.12 | 29822.36 / 9079.25 |
| 04 | 73955.01 / 51297.92 | 84982.11 / 51297.92 | 36663.82 / 18620.8 | 37116.48 / 18620.8 |
| 05 | 46901.11 / 33071 | 57969.51 / 59458.99 | 4023.42 / 12014.67 | 4023.42 / 13026.26 |
| 06 | 246459.31 / 195097.03 | 342744 / 234193.84 | 118344.15 / 65001.2 | 128499.48 / 100144.01 |
| 08 | 56498.85 / 47924.23 | 60669.01 / 121389.3 | 15017.91 / 31126.08 | 17392.4 / 50151.72 |
| 09 | 7027.7 / 20875.69 | 20316.33 / 45279.63 | 5036.47 / 8087.09 | 5036.47 / 8087.09 |
| 10 | 6460.34 / 12607.52 | 8881.53 / 20365.35 | 1790.31 / 975.43 | 1790.31 / 1484.26 |
| 11 | 21425.14 / 16773.17 | 61675.29 / 21295.86 | 3808.75 / 10367.82 | 3808.75 / 14270.36 |
| 12 | 295749.69 / 222341.58 | 407180.65 / 341232.95 | 80182.26 / 74297.4 | 107787.48 / 105864.39 |
| 13 | 92512.49 / 89615.53 | 145114.21 / 115875.69 | 43647.86 / 22580.26 | 59247.03 / 22580.26 |
| 15 | 6343.56 / 18713.72 | 8553.22 / 20568.19 | 3415.12 / 9542.02 | 4442.52 / 9542.02 |
| 16 | 12552.22 / 40715.78 | 15954.2 / 56058.33 | 4284.74 / 13297.75 | 4284.74 / 13297.75 |
| 17 | 124900.46 / 143698.06 | 190328.08 / 185597.44 | 30450.02 / 58493.28 | 77194.42 / 64700.48 |
| 18 | 52368.09 / 30614.86 | 84829.93 / 30614.86 | 25393.38 / 15610.13 | 25393.38 / 15610.13 |
| 19 | 25581.49 / 42244.13 | 45797.63 / 49596.09 | 13131.5 / 5206.31 | 13131.5 / 5206.31 |
| 20 | 28648.7 / 49349.33 | 29683.52 / 65111.55 | 8816.32 / 7599.72 | 8816.32 / 7599.72 |
| 21 | 20568.04 / 71684.22 | 32121.38 / 95382.76 | 12800.69 / 17471.5 | 12800.69 / 17471.5 |
| 22 | 20490.47 / 13041.22 | 25774.91 / 16594.9 | 8781 / 7068.62 | 8781 / 8910.07 |
| 23 | 5803.02 / 28473.41 | 5803.02 / 52602.49 | — / 20186.96 | — / 22146.84 |
| 24 | 50765.25 / 78395.42 | 69666.17 / 151671.79 | 20984.2 / 35102.93 | 23622.13 / 35102.93 |
| 25 | 67900.96 / 33917.71 | 88707.81 / 72680.43 | 39995.59 / 5635.96 | 41922.97 / 5635.96 |
| 26 | 77668.06 / 55827.43 | 93484.01 / 60093.01 | 7448.37 / 25488.58 | 11414.46 / 25488.58 |
| 27 | 71862.84 / 56309.31 | 100033.34 / 60262.8 | 43816.03 / 26248.3 | 44957.69 / 26248.3 |
| 28 | 24935.64 / 14315.72 | 24935.64 / 16681.9 | 24935.64 / — | 24935.64 / — |
| 29 | 143194.35 / 43779.98 | 157381.52 / 54425.85 | 62242.4 / 3256.2 | 62242.4 / 3256.2 |
| 30 | 20744.18 / 12735.76 | 33689.85 / 16023.17 | 768.18 / 7920.58 | 768.18 / 10476.53 |
| 31 | 4069.37 / 7807.52 | 4069.37 / 11830.23 | 2412.81 / 4086.23 | 2412.81 / 4086.23 |
| 32 | 7828.73 / 68334.5 | 7828.73 / 81541.41 | 2131.53 / 23684.45 | 2131.53 / 23684.45 |
| 33 | — / 15421.69 | 461.17 / 17498.48 | — / 2820.57 | — / 4514.93 |
| 34 | 86414.76 / 37944.47 | 142301.16 / 66666.52 | 40952.81 / 18117.42 | 71675.86 / 18117.42 |
| 35 | 8744.17 / 16319.89 | 10704.05 / 23581.62 | 8744.17 / 6133.56 | 10704.05 / 6133.56 |
| 36 | 213867.48 / 128612.31 | 269134.19 / 191769.9 | 85964.88 / 52104.99 | 92989.14 / 85946.46 |
| 37 | 128369.11 / 78094.78 | 133097.17 / 124565.61 | 49440.05 / 16853.76 | 50745.37 / 20905.96 |
| 38 | 10077.42 / 15135.87 | 12633.37 / 19835.84 | 8213.58 / 8290 | 10769.53 / 10823.61 |
| 39 | 89905.59 / 112810.18 | 89905.59 / 183249.6 | 43492.77 / 55795.36 | 43492.77 / 55795.36 |
| 40 | 18215.05 / 44078.3 | 56204.27 / 88680.6 | 309.6 / 9494.6 | 17526.15 / 14168.02 |
| 41 | 59109.98 / 36491.57 | 80320.72 / 53349.18 | 14909.51 / 6175.52 | 14909.51 / 13398.87 |
| 42 | 108252.03 / 119732.5 | 186110.67 / 147867.67 | 39266.2 / 29906.58 | 56439.6 / 29906.58 |
| 44 | 3145.05 / 29617.14 | 23639.56 / 32926.9 | 3145.05 / 22160.32 | 3145.05 / 23554.41 |
| 45 | 18781.42 / 48839.85 | 47894.3 / 81774.51 | 3099.07 / 29143.13 | 3099.07 / 43874.25 |
| 46 | 20925.27 / 14045.15 | 29953.95 / 15186.81 | 1231.79 / 2919.92 | 1231.79 / 4061.58 |
| 47 | 113582.98 / 179991.02 | 149750.65 / 223991.44 | 59500.07 / 90960.24 | 59500.07 / 90960.24 |
| 48 | 275930.02 / 313453.58 | 424874.56 / 457898.39 | 138587.97 / 186111.07 | 160896.94 / 242408.72 |
| 49 | 40112.87 / 33804.48 | 64487.85 / 59455.01 | 22635.85 / 13762.6 | 23255.32 / 18573.89 |
| 50 | 5317.4 / 3598.57 | 10716.32 / 5654.66 | 539.18 / 1148.22 | 539.18 / 1148.22 |
| 51 | 66237.09 / 150267.07 | 95387.07 / 179267.08 | 23089.78 / 91412 | 23546.23 / 111798.13 |
| 53 | 79161.73 / 73316.63 | 127653.92 / 90331.51 | 26449.15 / 45003.98 | 70307.37 / 45003.98 |
| 54 | — / 15042.53 | — / 17684.78 | — / 8863.76 | — / 8863.76 |
| 55 | 53275.6 / 37152.73 | 58727.2 / 48901.68 | 27802.02 / 23365.51 | 27802.02 / 23365.51 |
| 56 | 5392.95 / 7087.58 | 14681.59 / 9617.68 | — / 3498.22 | — / 5148.11 |

</details>

<details>
<summary>ASEC 2026 weighted movers by state, direction, policy and population</summary>

| State FIPS | All strict, out / in | All sensitivity, out / in | Job-related strict, out / in | Job-related sensitivity, out / in |
| --- | --- | --- | --- | --- |
| 01 | 46682.11 / 33563.77 | 78006.77 / 52136.4 | 23293.21 / 13060.92 | 47842.57 / 24736.81 |
| 02 | 22519.46 / 7797.01 | 30993.83 / 13490.41 | 18901.69 / 4626.32 | 27376.06 / 5402.58 |
| 04 | 87024.37 / 72001.87 | 150471.15 / 105519.72 | 21465.34 / 17124.55 | 37663.59 / 25816.88 |
| 05 | 40089.3 / 26945.55 | 45032.67 / 44866.35 | 22346.99 / 15211.08 | 22346.99 / 21825.76 |
| 06 | 168686.37 / 160458.83 | 310893.26 / 193496.48 | 62974.59 / 94779.47 | 119693.78 / 114073.81 |
| 08 | 76175.08 / 69736.01 | 112224.18 / 93731.94 | 32758.09 / 14301.98 | 48843.24 / 16972.74 |
| 09 | 36566.8 / 14091.38 | 50644.23 / 18410.34 | — / 14091.38 | — / 14091.38 |
| 10 | 2038.32 / 16612.74 | 6830.09 / 26175.94 | — / 5774.95 | — / 13493.06 |
| 11 | 48511.58 / 29702.94 | 60109.08 / 37193.18 | 28433.01 / 17409.29 | 28433.01 / 24453.91 |
| 12 | 256291.59 / 212889.21 | 331611.95 / 286660.24 | 110263.42 / 61169.36 | 139515.86 / 61169.36 |
| 13 | 58661.48 / 104974.05 | 100177.54 / 214370.4 | 23901.98 / 39687.39 | 44087.1 / 98062.67 |
| 15 | 13875.88 / 5317.99 | 28159.11 / 5317.99 | 10080.68 / 1791.28 | 13348.05 / 1791.28 |
| 16 | 20830.18 / 41465.85 | 43958.21 / 47587 | 15834 / 6157.54 | 36461.96 / 8612.53 |
| 17 | 107207.02 / 94335.9 | 158695.58 / 94335.9 | 30544.14 / 39136 | 45115.93 / 39136 |
| 18 | 73790.71 / 121412.75 | 105056.66 / 178376.72 | 32244.09 / 70043.98 | 38719.16 / 105128.06 |
| 19 | 8715.67 / 19624.19 | 19410.87 / 25374.7 | 8232.26 / 3562.93 | 10414.96 / 3562.93 |
| 20 | 16205.93 / 24278.87 | 16205.93 / 41898.59 | 890.63 / 4420.46 | 890.63 / 12048.04 |
| 21 | 63521.37 / 25874.77 | 103297.42 / 50965.87 | 44709.26 / 19313.06 | 78551.94 / 19313.06 |
| 22 | 37604.63 / 25354.89 | 41399.58 / 54460.97 | 16923.18 / 15723.36 | 16923.18 / 15723.36 |
| 23 | 7789.85 / 10954.08 | 7789.85 / 15026.53 | — / — | — / — |
| 24 | 78562.41 / 117866.44 | 120087.48 / 126616.13 | 34474.11 / 47040.22 | 34474.11 / 47040.22 |
| 25 | 72099.78 / 31969.69 | 83329.42 / 52685.03 | 32008.54 / 4772.67 | 34924.18 / 17059.52 |
| 26 | 46987.55 / 37544.86 | 53349.88 / 45805.85 | 29858.45 / 16914.47 | 29858.45 / 19574.88 |
| 27 | 30366.45 / 37258.6 | 43485.73 / 40186.78 | 23210.8 / 4655.5 | 31551.02 / 7583.68 |
| 28 | 3186.28 / 15685.14 | 28277.38 / 29651.58 | 3186.28 / 1182.35 | 3186.28 / 11643.58 |
| 29 | 63651.86 / 27034.11 | 75830.41 / 46769.54 | 43504.87 / 10786.62 | 44513.17 / 10786.62 |
| 30 | 5808.82 / 22264.07 | 5808.82 / 43667.99 | 2404.08 / 2445.04 | 2404.08 / 5259.79 |
| 31 | 19165.98 / 1193.7 | 27619.37 / 9970.48 | 451.38 / — | 871.62 / 8776.78 |
| 32 | 8537.57 / 25796.28 | 17133.33 / 46916.81 | 1457.8 / 4905.15 | 1457.8 / 15714.82 |
| 33 | 44591.27 / 9295.9 | 60028.16 / 11777.48 | 4772.67 / 2682.92 | 4772.67 / 4261.47 |
| 34 | 61724.89 / 110042.39 | 89600.71 / 157310.57 | 6742.1 / 20355.12 | 23564.22 / 22257.17 |
| 35 | 57546.81 / 18851.22 | 75952.12 / 25013.37 | 39221.04 / 4840.58 | 39877.7 / 4840.58 |
| 36 | 127505.72 / 141955.96 | 166090.47 / 194949.83 | 37825.17 / 59879.41 | 37825.17 / 72615.49 |
| 37 | 96559.73 / 49489.03 | 147484.29 / 138589.53 | 29602.52 / 14901.78 | 29602.52 / 52877.79 |
| 38 | 39476.89 / 7801.27 | 45595.39 / 9323.3 | 20147.34 / 3155.1 | 23075.52 / 4677.13 |
| 39 | 118303.99 / 101433.5 | 193720.51 / 138306.91 | 28052.15 / 34470.35 | 55839.53 / 48792.99 |
| 40 | 10056.63 / 57479.52 | 32804.56 / 80697.6 | 6166.79 / 11801.54 | 17212.44 / 18980.78 |
| 41 | 26682.28 / 43635.03 | 33863.32 / 57846.25 | 12474.44 / 10121.33 | 17607.04 / 14599.27 |
| 42 | 94909.82 / 94248.48 | 117805.24 / 110244.84 | 26028.45 / 59226.51 | 28899.55 / 67214.03 |
| 44 | 3742.06 / 10023.75 | 3742.06 / 10023.75 | 3742.06 / 2433.53 | 3742.06 / 2433.53 |
| 45 | 43598.47 / 74935.61 | 67573.61 / 124460.52 | 39647.1 / 35382.22 | 61339.09 / 70959.58 |
| 46 | 5152.2 / 5645.47 | 14758.03 / 12862.67 | 1376.78 / 4459.43 | 2241.38 / 6642.13 |
| 47 | 60876.75 / 82205.64 | 76477.07 / 119972.46 | 17719 / 44821.08 | 33319.32 / 72838.35 |
| 48 | 174412.25 / 249163.18 | 226565.3 / 303094.52 | 47543.47 / 153725.17 | 54594.06 / 174817.25 |
| 49 | 30055.54 / 36623.59 | 68327.96 / 68541.07 | 17159.2 / 11583.24 | 51057.49 / 22991.28 |
| 50 | 11050.89 / 7134.49 | 17621.04 / 8031.24 | 11050.89 / — | 11050.89 / — |
| 51 | 108006.68 / 68937.93 | 151293.08 / 136116.3 | 58232.97 / 20001.8 | 92920.21 / 20001.8 |
| 53 | 79206.98 / 90198.18 | 96796.09 / 159924.96 | 52270.95 / 68815.42 | 61976.59 / 118414.68 |
| 54 | 5829.95 / 22532.36 | 5829.95 / 26440 | 555.82 / 10518.92 | 555.82 / 10518.92 |
| 55 | 36028.1 / 39465.3 | 47476.88 / 61511.4 | 7561.08 / 18495.61 | 7561.08 / 18495.61 |
| 56 | 4115.64 / 5484.6 | 12463.68 / 11054.87 | — / 486.48 | 657.43 / 676.56 |

</details>

## CPS process log appendix

The five nonempty logs preserve their original UTF-8 bytes, including leading spaces and one final LF each. The independent audit wrote its scientific result to the control directory and its stdout was zero bytes (SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`). The [scientific control hashes](#published-members-and-scientific-controls) authenticate the other five logs. Each heading is the original filename.

<details>
<summary>Original CPS build, verification and reconciliation process logs</summary>

#### task-10-cps-build.stdout

```text
{"directory": "/Users/lowell/Projects/embedding-data/data/derived/cps/cross-sections/stage12_cps_cross_sections_20261202_r1", "outputs_sha256": "f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf", "run_id": "stage12_cps_cross_sections_20261202_r1"}
```

#### task-10-cps-build.stderr

```text
     1809.70 real      1958.28 user       397.95 sys
          3555753984  maximum resident set size
                   0  average shared memory size
                   0  average unshared data size
                   0  average unshared stack size
             5644348  page reclaims
                 813  page faults
                   0  swaps
                   0  block input operations
                   0  block output operations
                   0  messages sent
                   0  messages received
                   0  signals received
                3080  voluntary context switches
            19550375  involuntary context switches
      35701316465434  instructions retired
       8550962622424  cycles elapsed
          2513310736  peak memory footprint
```

#### task-10-cps-verify.stdout

```text
{"outputs_sha256": "f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf", "run_id": "stage12_cps_cross_sections_20261202_r1", "status": "verified"}
```

#### task-10-cps-verify.stderr

```text
     1693.99 real      1867.19 user       415.53 sys
          3673653248  maximum resident set size
                   0  average shared memory size
                   0  average unshared data size
                   0  average unshared stack size
             5645571  page reclaims
                3287  page faults
                   0  swaps
                   0  block input operations
                   0  block output operations
                   0  messages sent
                   0  messages received
                   0  signals received
                3443  voluntary context switches
            19944110  involuntary context switches
      35854339933329  instructions retired
       8687367985872  cycles elapsed
          2539197744  peak memory footprint
```

#### task-10-cps-audit.stdout

```text
```

#### task-10-cps-audit.stderr

```text
      352.25 real       382.37 user        60.67 sys
          1915322368  maximum resident set size
                   0  average shared memory size
                   0  average unshared data size
                   0  average unshared stack size
             1853378  page reclaims
                1825  page faults
                   0  swaps
                   0  block input operations
                   0  block output operations
                   0  messages sent
                   0  messages received
                   0  signals received
                 784  voluntary context switches
             4063629  involuntary context switches
       7709177199519  instructions retired
       1759501715198  cycles elapsed
          1564200752  peak memory footprint
```

</details>

The following extraction reads the raw Markdown bytes, including the final LF inside each nonempty block. It prints each recovered filename, length and SHA-256 for comparison with the recorded hashes.

```python
from hashlib import sha256
from pathlib import Path
import re

finding = Path("specs/findings/stage-12-worker-profiles-cps-cross-sections.md")
blocks = re.compile(
    rb"^#### (task-10-cps-(?:build|verify|audit)\.(?:stdout|stderr))\n\n"
    rb"```text\n(.*?)^```$", re.MULTILINE | re.DOTALL
)
logs = dict(blocks.findall(finding.read_bytes()))
assert len(logs) == 6
for filename, payload in logs.items():
    print(filename.decode(), len(payload), sha256(payload).hexdigest())
```
