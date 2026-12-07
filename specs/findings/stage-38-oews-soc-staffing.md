# Stage 38 OEWS SOC staffing qualification

## Release and revision evidence

The candidate under R1.1 is the U.S. Bureau of Labor Statistics (BLS) May 2025
**National industry-specific and by ownership** product. BLS released the May 2025
estimates on May 15, 2026 (USDL-26-0725). The tables index and industry index
both show May 15, 2026 as their last modified date. The approved download
locator is `oesm25in4.zip`. The delivered bytes are pinned below. The public-domain policy covers the released BLS
tables and asks users to credit the Bureau of Labor Statistics.
[BLS release index](https://www.bls.gov/oes/tables.htm) ·
[BLS archive locator](https://www.bls.gov/oes/special-requests/oesm25in4.zip) ·
[BLS May 2025 industry index](https://www.bls.gov/oes/2025/may/oessrci.htm) ·
[Archived BLS news release](https://www.bls.gov/news.release/archives/ocwage_05152026.htm) ·
[BLS public-domain policy](https://www.bls.gov/bls/linksite.htm)

The December 6, 2026 documentation review found two entries for May 2025 OEWS
regional news releases in the BLS errata listing. On June 24, 2026, BLS removed
incorrect sample sizes and response rates from some local releases (listed June
25). On July 13, 2026, BLS corrected the year in the opening sentence of the
Richmond release. The BLS errata and OEWS notices checked listed no correction
to the May 2025 national industry-specific and by ownership archive. This
finding records the scope of the public notices checked. The archive digest identifies the specific delivery used here.
[BLS errata](https://www.bls.gov/errata/) ·
[OEWS notices](https://www.bls.gov/oes/notices/) ·
[BLS data correction policy](https://www.bls.gov/opub/hom/oews/presentation.htm#data-correction)

## Population and method

The estimates describe full- and part-time wage and salary jobs in the national
OEWS universe. The survey excludes the self-employed, owners and partners of
unincorporated firms, and unpaid family workers. It excludes private households
(NAICS 814) and most agriculture. Logging (113310), crop support (1151), and
animal production support (1152) are in the survey universe. The technical
notes limit federal coverage to the U.S. Postal Service and federal executive
branch. State and local government are also in scope. For occupational
classification, BLS uses the 2018 SOC framework and excludes military-specific
occupations (major group 55).
[May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) ·
[BLS OEWS concepts](https://www.bls.gov/opub/hom/oews/concepts.htm)

The model-based estimates (MB3) pool survey panels from November 2022, May and
November 2023, May and November 2024, and May 2025. BLS models the staffing of
unobserved establishments with data from similar respondents. The Quarterly
Census of Employment and Wages (QCEW) supplies the sampling frame and employment
controls. The establishment population employment control averages the May 2025
and November 2024 QCEW counts. Compare reference sources with this shared lineage
in view. In particular, a QCEW-based employment comparison shares an input to
OEWS, and adjacent annual OEWS vintages share survey panels.
[May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)

## Field authority and use

BLS is the source of the released estimates and their meaning. The project rules
below govern how those values may be represented and used.
[May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) ·
[BLS MB3 uncertainty documentation](https://www.bls.gov/opub/hom/oews/presentation.htm) ·
[Evaluation data specification](../embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs)

| Field family | Authority and availability | Stage 38 use |
| --- | --- | --- |
| Native industry and row type | The BLS industry index documents the national reporting categories and levels. The native fields are NAICS, NAICS_TITLE and I_GROUP. | Preserve native identity and reporting level. Require exact NAICS 2022 identity at the chosen grain. |
| Native occupation and row type | BLS documents the 2018 SOC basis. OCC_CODE, OCC_TITLE and O_GROUP identify the published categories. | Preserve native identifiers and types. Only exact detailed SOC 2018 occupations qualify. Retain broader and special rows for diagnostics. |
| Ownership identifiers and types | BLS documents ownership estimates for all industries combined and for schools and hospitals. The industry index lists default and ownership-specific entries for some groups, including elementary and secondary schools. OWN_CODE and the cross-ownership member identify the published scope. | Use the default published national industry scope, including combined ownership where BLS defines it. Exclude ownership breakouts and ownership-only aggregates. Withhold and document groups with only narrower scope or unresolved scope. |
| Employment | BLS publishes modeled employment estimates for jobs. TOT_EMP is the rounded employment estimate in jobs. | Preserve each eligible numeric estimate as published, including any released zero. Apply `targets-published-v1` under R7.5. |
| Employment percent RSE | BLS documents employment RSE as a measure of MB3 model error. EMP_PRSE is the published percent field. | Retain the published percentage and its method separately. Profile RSE availability and distribution. Using cell RSE to quantify uncertainty of a profile or its similarity requires evidence on dependence across cells. |
| Totals | BLS publishes aggregate estimates. The all-occupations total uses OCC_CODE 00-0000 and O_GROUP total. | Use totals for coverage or reconciliation only after matching the universe, ownership and reporting scope. Document the effect of rounding and unpublished detail before interpreting any difference. |
| Legend and statuses | The publisher's release legend and native cell types determine suppression and unavailability. The ** token marks unavailable employment. The legend leaves blank employment and RSE cells unexplained. | Keep separate employment and RSE statuses. Distinguish numeric zero, suppression, unavailability and absent rows in the companion inventory. Stop on unknown tokens or duplicate eligible cells. |
| R7.1 and R7.3 uncertainty and counts | The documentation supplies percent employment RSE as MB3 model-error evidence. It establishes no published absolute target SE or per-cell weighted or unweighted sample count. The delivered headers contain none of these three fields. | Record unavailable `se`, `n_unweighted` and `n_weighted` as null with flags under R7.5. Set `se_method` to `none`. The employment estimate remains the point value. Preserve the method and units of the separate RSE field. |

The project reserves the exact OEWS cells and their derivatives for evaluation
qualification under R8.4. Training, curriculum construction, hard-negative
mining, tuning and model selection are excluded uses. Before admitting a
candidate or reference to judging, document its source and processing lineage
and check exposure to the judging cells and derivatives. Record shared
upstream inputs when considering independence. A later family-specific
protocol will set the evaluation population, common support, normalization,
similarity, candidate and reference identities, and scoring. The proposed
claim concerns similarity of occupations' national job distributions across
industries. Work content, substitutability, local staffing, forecasting and
the workplace-PUMA panel are outside this pilot.
[Stage 38 design](../completed/stage-38-oews-soc-staffing.md) ·
[R8.4](../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)

## Candidate taxonomy reference

Use the accepted Stage 4 run `stage4_v11_20261013_r2`, with detached
`outputs.json` SHA-256
`15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`.
Authenticate the inventory and the recorded hashes for `naics_nodes.parquet`
and `soc_nodes.parquet` before using those tables. Select the NAICS 2022 and SOC
2018 nodes at the required levels.
[Accepted Stage 4 reference finding](v11-ita-naics-mapping.md)

For each native industry, establish the release's NAICS vintage, documented
reporting level, meaning of any padding, included activities and default
ownership coverage from BLS release evidence. For each native occupation,
establish the release's SOC vintage, reported type and published coverage of
the occupation, including any OEWS-specific combinations or partial categories.
Use the release index, technical notes, release-specific definitions and
authorized workbook legend together with the taxonomy nodes. A matching code
or label alone does not establish equivalent scope. Record totals, special
combinations, partial groups, unmapped codes and identity collisions with
their evidence. Leave unresolved identities out of the eligible panel.
[May 2025 industry index](https://www.bls.gov/oes/2025/may/oessrci.htm) ·
[May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) ·
[May 2025 OEWS documentation](https://www.bls.gov/oes/oes_doc.htm)

## Delivered archive and registered scope

BLS served 31,514,940 bytes at 2026-12-07 03:11:55 UTC. Transfer took
0.835 seconds. The original ZIP SHA-256 is
`3ef0e42fab1b42a7dac8a3a9b3e7024f5d7a07eff308bff5fc91808061ec08e1`.
The May 2025 product was released May 15, 2026. The ZIP supplies no separate
revision number. Each selected workbook has one registered data tab with
column names in row 1. The layout pins the original evidence files and the
two members independently. [May 2025 BLS archive](https://www.bls.gov/oes/special-requests/oesm25in4.zip) ·
[Registered layout](../../src/embedding_data/oews_staffing_may2025.json)

| Member within `oesm25in4/` | Worksheet | SHA-256 |
|---|---|---|
| `nat3d_M2025_dl.xlsx` | `nat3d_M2025_dl` | `2ff31601098f3f9827738f14a293ac5fd93f2e9ef960138ef9078e8a5f799e64` |
| `nat4d_M2025_dl.xlsx` | `Nat4d_M2025_dl` | `d9d2528dd98f565dcaa471ecc7bbedbc2da3db2a7b7de81a8fcf103f2ee1b77c` |
| `file_descriptions.xlsx` | `File descriptions` | `056f054ef94fc4ee71198ae09e3f33dcf418f08f1b7043b74e5c9aff0673bc64` |

The publisher identifies the two selected workbooks as national
cross-ownership tables. Separate workbooks contain the school and hospital
ownership breakouts, national ownership totals, sectors, and selected
five- and six-digit industries. The two selected data tabs contain no
cross-industry occupation denominator. A same-member all-occupations
row can serve as the industry denominator when its period, universe,
industry and ownership match. Published totals include unpublished detail
and employment is rounded to tens. [BLS field and file descriptions](https://www.bls.gov/oes/special-requests/oesm25in4.zip)

The registration covers 82 exact subsectors and 224 exact industry groups
within their default OEWS national ownership scope. Most have OWN_CODE 5.
Schools and hospitals use 235, the applicable gambling and accommodation
groups use 57, and the Postal Service uses 1. BLS assigns most government
establishments by ownership. Its special government designations have no
exact canonical NAICS counterpart. The three-digit forestry and agricultural
support estimates cover only part of their subsectors. At four digits, BLS
also publishes selected combinations and repeats some entire subsectors.
The registration withholds all of these identities at incompatible grains.
[BLS industry index](https://www.bls.gov/oes/2025/may/oessrci.htm) ·
[May 2025 survey methods, pp. 2–3](https://www.bls.gov/oes/methods_25.pdf)

Among the 830 native identities marked detailed, 818 match standard detailed
SOC 2018 occupations under the publisher's reporting rules. Twelve are
broad occupations republished at the finest available level or
OEWS-specific combinations. Military-specific occupations fall outside
the survey. Other canonical detailed occupations without a positively
registered source identity retain uncertain publishing scope. These are
registration counts across native codes, before any employment-cell or
pair-support profile. [May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm) ·
[May 2025 survey methods, pp. 2–3 and 41](https://www.bls.gov/oes/methods_25.pdf)

Both selected workbooks define employment and percent employment RSE in
their Field Descriptions tab, rows 22–23. The notes at rows 44–48 define
`**` as an unavailable employment estimate. Both data tabs show the same
marker in the employment and corresponding RSE fields at L8:M8. The
legend gives no cause specific to suppression. The single asterisk
belongs to wages. The decoder preserves raw tokens, accepts numeric zero
and requires separate evidence for any new nonnumeric employment or RSE
marker. No blank-cell convention for these two fields is registered.
[BLS workbook field descriptions and data tabs](https://www.bls.gov/oes/special-requests/oesm25in4.zip)

## Candidate target field mapping

Each candidate row describes the published number of jobs for one detailed
occupation in one eligible national industry at the selected grain. The
measured checks exercise this mapping at both grains.

| Target field | Value and interpretation |
|---|---|
| `source`, `family` | `oews`, `oews_soc_staffing` |
| `unit_a_type`, `unit_a` | `soc_detailed`, canonical SOC 2018 detailed node ID |
| `unit_b_type`, `unit_b` | `industry`, prefix `feature:industry:` followed by the full canonical NAICS 2022 node ID, including its level |
| `measure`, `value` | `employment_jobs`, published numeric employment in jobs, including a published zero |
| `se`, `se_method` | Null, `none` |
| `n_unweighted`, `n_weighted` | Both null because the aggregate supplies no observation counts |
| `sample_set`, `vintage` | `may2025_national_industry`, `naics2022_soc2018` |
| `universe` | `oews_default_national_industry` |
| `flags` | `count_not_published`, `published_aggregate`, `se_not_published` |

The companion inventory keys each combination by grain, NAICS node ID and SOC
node ID. Observed cells carry native identities, workbook member, sheet, Excel row, raw tokens,
decoded employment and employment RSE with separate statuses. Absent cells have
null source fields. The precision field retains the published employment RSE
in percent as cell-level MB3 model-error evidence. The inventory flags unavailable
precision and uncertain SOC publishing scope independently. Every in-scope SOC
contributes to pair support, including those with zero numeric cells.

Mass diagnostics use the sum of released jobs at the chosen grain. Each
comparison requires same-archive evidence covering universe, period and
ownership. Reported differences are arithmetic differences between published,
rounded estimates and released sums. Incomplete cell coverage can also
contribute to those differences. The occupation report pairs each comparable
total with the occupation's numeric industry count for assessment by size.
The separate industry report compares released occupation cells with industry
totals. These coverage diagnostics supply no profile or pairwise error interval.

The layout's `total_comparisons` list registers each proposed denominator. Each entry names the target grain (3 or 4), native
NAICS, industry type, ownership, SOC and SOC type, and carries a reason and
an evidence key into the pinned layout evidence. Its `comparison` object
records `match`, `mismatch` or `unknown` separately for `universe`, `period`
and `ownership`. This registration applies to one full native identity at
one grain. Missing entries or dimensions leave the ratio unknown. The same
rule applies to occupation totals and industry totals.

## Verified raw import

The May 2025 snapshot was imported at code commit
`3e4ef7755810f41476743b2ed22f9e096c00fad5` from the original BLS ZIP acquired
at `2026-12-07T03:11:55+00:00`. It is registered under
`data/raw/oews/national-industry/may2025/`. The detached SHA-256 of
`release.json` is
`3fe4b7fd284b26b794fcfd7d7be7fb59f5fd6268979a6799809369847c99ad4f`.
Offline verification using that pin authenticated the receipt, both selected
workbooks and every other file and manifest entry in the snapshot.

The reviewed clean tree `36aea2df533d0f7b24717b9163bbe5f3642011f7` passed
12,844 offline tests with 95% coverage. The integration receipt is
`f185b6dd7b61cd43166288adf7c00bd65e1fbeabc370f8b4474c2c1330a50882.json`
in the Git common directory's integration gate. Behave passed two scenarios
and the dependency lock check passed. Both pre-import process checks had
zero matches.

The BLS transfer took 0.834634 seconds for 31,514,940 archive bytes.
The timed raw import recorded 1.80 seconds of wall time. The macOS
`time -l` wrapper reported restricted access to `kern.clockrate` after the
importer printed its completed receipt path, so peak RSS was unavailable.
The verified snapshot was left in place and the import was not repeated.

## Measured runs and independent reconciliation

The first measured build and separately approved replay used commit
`500bfd326696828808327fd470deaded8b0b574e` and the verified raw layout and
Stage 4 inputs recorded above. The clean build tree `d86873be010f9227158cb771f18262256b5eb9de` passed
12,871 offline tests with 95% coverage under integration receipt
`87776859336053e6c6e9a55170193d6869d1d50d9a6cf26b2ed29d2aeaafb1a8.json`.
Behave and the lock check passed. Both bundles passed detached verification,
and `compare-runs` reported equal with no differences. The exact commands
appear below.

| Run | Detached `outputs.json` SHA-256 |
| --- | --- |
| `stage38_may2025_20261207_r1` | `4bf4195c9cfcd63fde25d382e06ef19c586b6ba320f3680cc1a2820adc176b9a` |
| `stage38_may2025_20261207_r1_replay` | `c53fbedbd8278ab1eef4f94804b17fbcb8a3736aef5273a906774f46252636d4` |

| Operation | Wall seconds | Maximum RSS (bytes) | Result |
| --- | ---: | ---: | --- |
| First build | 4.13 | 915,521,536 | Published |
| First detached verification | 3.26 | 1,102,888,960 | Verified |
| Replay build | 4.09 | 898,138,112 | Published |
| Replay detached verification | 3.05 | 1,090,617,344 | Verified |
| Bundle comparison | 0.26 | 384,417,792 | Equal |
| Initial independent reconciliation | 12.37 | 702,316,544 | Raw RSE spelling mismatches |
| Corrected independent reconciliation | 13.54 | 723,501,056 | Exit 0, zero mismatches |

The independent checker reported a `raw_rse` mismatch for one displayed
key in each of `source_cells`, `cell_inventory_naics3`, and
`cell_inventory_naics4`. The row comparison stops at the first difference
for each affected table. A read-only check located the cells in the pinned
XLSX members and compared their stored numeric XML text with the published
bundle's string field.

| Workbook grain | Sheet row | XML `EMP_PRSE` cell | XML numeric text | Bundle `raw_rse` |
| --- | ---: | --- | --- | --- |
| Three digits | 7 | M7 | `40.799999999999997` | `40.8` |
| Three digits | 417 | M417 | `16.399999999999999` | `16.4` |
| Four digits | 44 | M44 | `19.399999999999999` | `19.4` |

In these examples the two strings parse to the same floating-point value and
the reported mismatch names only `raw_rse`. The production reader converts
numeric cells to strings through fastexcel. The independent reader formats
the XML values through Decimal and preserves the extra digits shown above.
The displayed examples locate the initial reported differences.

The owner approved comparing `raw_rse` by exact parsed float equality when
both rows carry numeric RSE status. The checker still compares status
markers and all other fields exactly, including the decoded RSE field.
Commit `e3ef731dbf465ac0c2144a8a8a7b478afdf3e82f` implements that rule in
the independent checker, outside the production software identity. The
correction passed 123 focused tests. The read-only independent rerun
reconstructed the main bundle's source rows, inventories, targets and
coverage report from the authenticated archive and Stage 4 nodes. It
returned `equal: true` and an empty mismatch list. Both existing bundles'
inventories and all listed hashes and sizes were verified before and after
the rerun.

| Artifact | Rows per run | First run bytes | Replay bytes |
| --- | ---: | ---: | ---: |
| `source_cells.parquet` | 122,060 | 1,315,204 | 1,315,204 |
| `cell_inventory_naics3.parquet` | 69,536 | 338,311 | 338,311 |
| `cell_inventory_naics4.parquet` | 189,952 | 668,638 | 668,638 |
| `staffing_targets_naics3.parquet` | 16,118 | 55,120 | 55,120 |
| `staffing_targets_naics4.parquet` | 29,153 | 83,699 | 83,699 |
| `inputs.json` | | 4,739 | 4,746 |
| `report.json` | | 1,958,725 | 1,958,725 |
| `outputs.json` | | 7,003 | 7,003 |
| Total | | 4,431,439 | 4,431,446 |


## Coverage at each published grain

The grids cross each eligible NAICS 2022 industry with all 848 in-scope
SOC 2018 detailed occupations. Of the 867 canonical SOC codes, 818 have a
registered exact identity, 19 military-specific codes are out of scope, and
30 lack an exact registered source identity. The 30 remain in the coverage
and pair denominators. All 39 occupations with zero numeric cells remain in
those denominators at both grains. The authenticated `report.json` contains
the full `industry_scope` and `soc_scope`, code-level counts under
`industries` and `occupations`, and the complete `pair_support` histograms.

| Coverage measure | Published NAICS 3-digit | Published NAICS 4-digit |
| --- | ---: | ---: |
| Canonical industries | 96 | 308 |
| Documented out of scope | 12 | 25 |
| In-scope industries without an exact published identity | 2 | 59 |
| Eligible industries | 82 | 224 |
| In-scope detailed occupations | 848 | 848 |
| Occupations with any numeric employment | 809 | 809 |
| Grid cells | 69,536 | 189,952 |
| Numeric employment | 16,118 (23.2%) | 29,153 (15.3%) |
| Numeric employment estimates of exactly zero | 0 | 0 |
| Published unavailable employment (`**`) | 1,241 | 2,577 |
| Absent combinations | 52,177 | 158,222 |
| Numeric employment with a published RSE | 16,118 | 29,153 |
| Numeric employment without a published RSE | 0 | 0 |
| Numeric industries per in-scope occupation, median (Q1–Q3) | 11 (5–23) | 16 (6–37) |
| Numeric occupations per eligible industry, median (Q1–Q3) | 169 (131–242) | 125 (79–161) |
| Unordered occupation pairs | 359,128 | 359,128 |
| Pairs with at least one numeric industry in common | 277,951 (77.4%) | 254,004 (70.7%) |
| Pairs with zero common numeric industries | 81,177 (22.6%) | 105,124 (29.3%) |
| Common numeric industries across all pairs, median (Q1–Q3) | 3 (1–7) | 2 (0–7) |
| Common numeric industries among pairs with any overlap, median (Q1–Q3) | 4 (2–8) | 4 (2–10) |

The two three-digit mapping losses are partial subsectors. The 59 four-digit
mapping losses are covered by non-equivalent OEWS combinations. Exact groups
with the default published ownership use codes 5, 235, 57, and 1,
respectively 77, 2, 2, and 1 groups at three digits and 211, 10, 2, and 1 at
four digits. Separate ownership breakouts were outside the selected tabs.

| Native row disposition | Published NAICS 3-digit | Published NAICS 4-digit |
| --- | ---: | ---: |
| All native rows in the selected tab | 38,789 | 83,271 |
| Eligible detailed SOC rows, including unavailable cells | 17,359 | 31,730 |
| Broader SOC rows | 19,416 | 39,497 |
| Industry total rows | 82 | 224 |
| Partial industry group rows | 411 | 0 |
| Special industry group rows | 1,521 | 11,820 |
| Unassigned rows | 0 | 0 |

The mass comparison sums released jobs and the positive, verified
all-occupations totals across the eligible industries at each grain. All 82
three-digit and 224 four-digit industries have a comparable within-industry
total. Per-industry ratios and exact workbook locators are in `report.json`.
The two aggregate denominators cover each grain's eligible industry set.
Rounding and unpublished or excluded detail contribute to the differences.

| Employment mass diagnostic | Published NAICS 3-digit | Published NAICS 4-digit |
| --- | ---: | ---: |
| Released eligible detailed-SOC jobs | 134,616,610 | 114,588,430 |
| Published all-occupations jobs within eligible industries | 144,839,590 | 124,625,200 |
| Released jobs as a share of published jobs | 92.94% | 91.95% |
| Released jobs minus published jobs | −10,222,980 | −10,036,770 |

The selected workbook members supply no comparable cross-industry
occupation totals for the 848 in-scope occupations. Uncovered employment
mass by occupation and support by occupation size remain unknown.

## Published uncertainty

| Numeric cell RSE, percent | Published NAICS 3-digit | Published NAICS 4-digit |
| --- | ---: | ---: |
| Minimum | 0.0 | 0.0 |
| Q1 | 5.4 | 6.7 |
| Median | 11.3 | 13.3 |
| Q3 | 21.2 | 23.5 |
| P90 | 33.2 | 35.1 |
| Maximum | 49.9 | 49.9 |

Quantiles use the smallest value whose cumulative count reaches the stated
percentile. The two inventory columns preserve employment and RSE status
separately. Each unavailable and absent employment cell has the corresponding
RSE status in this release. `**` records unavailability. The release does
not establish a suppression cause for those cells. The RSE describes MB3
model error in an individual employment estimate. An interval for an
occupation profile or pair comparison would require joint error information,
such as covariance across the relevant cells or joint replicates that
preserve dependence across industries and occupations.

## Adopted evaluation panel

On 2026-12-07 the owner adopted the published **three-digit May 2025** table
as the evaluation-only reference for similarity of occupations’ national
job distributions across industries and approved closure of Stage 38. The
four-digit table distinguishes industries within subsectors and supplies more
cells per occupation. The three-digit release gives
23,947 additional pairs at least one common numeric industry on the same SOC
denominator, with lower median and 90th-percentile cell RSE. The adopted
fallback trades within-subsector detail for broader pair coverage and better
observed cell precision. The 81,177 pairs with no overlap still constrain a
later comparison.

The adopted artifact is `staffing_targets_naics3.parquet` in
`stage38_may2025_20261207_r1`, pinned by detached `outputs.json` SHA-256
`4bf4195c9cfcd63fde25d382e06ef19c586b6ba320f3680cc1a2820adc176b9a`.
Every cell in the adopted artifact comes from the published three-digit tab. The
later family-specific protocol owns common-support requirements, eligibility,
normalization, similarity and scoring. Scoring requires that protocol. The
four-digit table remains a coverage diagnostic.

## Reproduction commands

Run from the Stage 38 execution checkout with the locked environment. The
measured and replay builds used the clean production candidate recorded above.
The independent rerun used the reviewed checker correction. These commands
record the completed runs. A new production build requires its own approval
and fresh run ID.

```bash
data_root=/Users/lowell/Projects/embedding-data/data
run=stage38_may2025_20261207_r1
replay=stage38_may2025_20261207_r1_replay
run_pin=4bf4195c9cfcd63fde25d382e06ef19c586b6ba320f3680cc1a2820adc176b9a
replay_pin=c53fbedbd8278ab1eef4f94804b17fbcb8a3736aef5273a906774f46252636d4
release_pin=3fe4b7fd284b26b794fcfd7d7be7fb59f5fd6268979a6799809369847c99ad4f
codes_run=stage4_v11_20261013_r2
codes_pin=15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a

oews() { /usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing "$@"; }
oews build "$run" --data-dir "$data_root" --release-sha256 "$release_pin" \
  --codes-run "$codes_run" --codes-outputs-sha256 "$codes_pin"
shasum -a 256 "$data_root/derived/oews/soc-staffing/$run/outputs.json"
oews verify "$run" --data-dir "$data_root" --outputs-sha256 "$run_pin"
oews build "$replay" --data-dir "$data_root" --release-sha256 "$release_pin" \
  --codes-run "$codes_run" --codes-outputs-sha256 "$codes_pin"
shasum -a 256 "$data_root/derived/oews/soc-staffing/$replay/outputs.json"
oews verify "$replay" --data-dir "$data_root" --outputs-sha256 "$replay_pin"
oews compare-runs "$run" "$replay" --data-dir "$data_root" \
  --left-sha256 "$run_pin" --right-sha256 "$replay_pin"
/usr/bin/time -l uv run --offline --locked python scripts/reconcile_stage38_oews_staffing.py \
  "$run" --data-dir "$data_root" --outputs-sha256 "$run_pin" \
  --release-sha256 "$release_pin" --codes-run "$codes_run" --codes-outputs-sha256 "$codes_pin"
```
