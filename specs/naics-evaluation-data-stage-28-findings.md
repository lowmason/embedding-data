# Stage 28 findings for the ACS headline minimum count

The owner completed the R7.3 and V9 headline decisions for all four ACS
families in the selected Stage 9 r5 bundle on 2026-12-01. The evidence comes
from the 2026-11-30 count calibration and the 2026-12-01 direct-screen follow-up.

## 1. Decision

The published count field is `n_unweighted`. An eligible published cell meets an
adopted headline floor when its count is at least that family's minimum. The observed
and canonical products below use strict evidence. Each product supplies separate
`annual_average_total` and `forward_share` strata.

| Family | Proposed count minimum | Adopted count minimum | Headline decision and count evidence |
| --- | --- | --- | --- |
| Staffing pattern | `null` | `null` | Direct screen adopted for two forward-share products. Highest count band [8, ∞) fails in 8 of 8 strata. The lowest share is 57.4627% (77 of 134) for `8e01bf27` `annual_average_total`. |
| Workplace area mix | `null` | `null` | Direct screen adopted for three forward-share products. Canonical workplace industry mix is deferred. Highest count band [16, ∞) fails in 14 of 16 strata. The lowest share is 81.9876% (132 of 161) for `81caaebe` `annual_average_total`. |
| Commuting flow | 32 | 32 | Owner adopted on 2026-11-30. Passing suffix starts at 32. |
| Migration flow | 32 | `null` | Nationwide headline deferred. Passing suffix starts at 32. The direct screen applies to the restricted secondary panel. |

The adopted commuting floor applies to both measures and both universes in
the strict observed 2023–2024 products. It retains every denominator group
and 90.83–92.70% of unweighted support across the four strata.

The candidate migration count floor of 32 retained 21.81–40.64% of denominator
groups and 24.05–43.20% of cells meeting the precision criterion across the four
strata. On 2026-11-30 the owner adopted a direct precision screen for the
restricted secondary migration panel. In the strict observed 2024 domestic
flows, across both worker universes and both measures, a published cell
qualifies when its replicate SE is positive and
`se / value ≤ 0.30`. The nationwide migration headline remains deferred.
[Secondary-panel decision and coverage](findings/acs-migration-secondary-panel.md#owner-decision)

For staffing pattern and area mix, every precision failure in a failing
highest-band stratum came from relative SE above 30%. On 2026-11-30 the owner
approved a follow-up to measure direct-screen coverage for six civilian-employed
forward-share products. On 2026-12-01 the owner adopted the screen for the five
products that met the 90% group-coverage requirement and deferred headline use
of canonical workplace industry mix and the unmeasured staffing and workplace
scopes. [Six product decisions and their coverage](#11-direct-screen-coverage) · [Approved scope and coverage rule](completed/acs-headline-eligibility.md#cell-precision-and-group-coverage)

Products eligible for calibration and their periods

| Family | Product ID | Dimension | View | Universe | Period |
| --- | --- | --- | --- | --- | --- |
| Staffing pattern | `0def1be053d838a2851cd00ee464efaffce0fc52ec772676978edf7a8c03f9a9` | `industry_occupation` | `observed` | `private_wage_salary` | 2023–2024 |
| Staffing pattern | `52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79` | `industry_occupation` | `observed` | `civilian_employed` | 2023–2024 |
| Staffing pattern | `8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb` | `industry_occupation` | `canonical` | `civilian_employed` | 2023–2024 |
| Staffing pattern | `ab24c89a53a9b9da3457e676f035543c2d36597e4c9d508973410e5f3ca0fc86` | `industry_occupation` | `canonical` | `private_wage_salary` | 2023–2024 |
| Area mix | `03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a` | `occupation` | `canonical` | `civilian_employed` | 2023–2024 |
| Area mix | `1d7f813147d95213ead814388368a94e15a21fad68b069e138d49be479199182` | `occupation` | `observed` | `private_wage_salary` | 2023–2024 |
| Area mix | `2e0b2c37c641748639433d27ef24cdd3ef1de06483bb41d47d6b67ee24c13062` | `industry` | `observed` | `private_wage_salary` | 2023–2024 |
| Area mix | `62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48` | `industry` | `observed` | `civilian_employed` | 2023–2024 |
| Area mix | `68b87ba188b67790bc34baff20d9918de79c4b26fa4cc7df4c240d7237c46583` | `occupation` | `canonical` | `private_wage_salary` | 2023–2024 |
| Area mix | `81caaebedab0585d03f37289290b75e4b484f077186175cb1d6a10d97c50c17e` | `industry` | `canonical` | `private_wage_salary` | 2023–2024 |
| Area mix | `ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9` | `occupation` | `observed` | `civilian_employed` | 2023–2024 |
| Area mix | `b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330` | `industry` | `canonical` | `civilian_employed` | 2023–2024 |
| Commuting flow | `150b962cb0d0a88013519cbb23585b138cf89ca680cc2fa680b55dc3a527f68c` | `flow` | `observed` | `private_wage_salary` | 2023–2024 |
| Commuting flow | `8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a` | `flow` | `observed` | `civilian_employed` | 2023–2024 |
| Migration flow | `6dba282015514413b9c234ce9538874ae370ea768658e413452c8299063c0c05` | `flow` | `observed` | `civilian_employed` | 2024 |
| Migration flow | `9c1a46892bcbe15133eae87f9209e076c96a6fb0143f5fbb8cc0b3037ec4600d` | `flow` | `observed` | `private_wage_salary` | 2024 |

### 1.1 Direct-screen coverage

The six products below measure pooled 2023–2024 `forward_share` for strict
`civilian_employed` workers. In staffing, a group is an industry and its
alternatives are occupations. In workplace area mix, a group is a workplace
Public Use Microdata Area (PUMA) and its alternatives are industries or occupations. Observed shares use
published ACS categories. Canonical shares use only workers assigned to
supported classification leaves, with their own published denominators.
For staffing, that restriction leaves five published industries in the
canonical product compared with 257 in the observed product.

A published, defined share qualifies when it is positive, has at least one
contributing record, and has a positive replicate SE with `se / value ≤ 0.30`
at stored precision. Each qualifying share keeps its original denominator,
and omitted alternatives remain missing.
A product passes when at least 90% of all its published groups have at least
one qualifying alternative. Groups with zero qualifying alternatives count in
both group denominators below. The cell and support columns each use their
own published denominator. Support sums `n_unweighted` with multiplicity.

| Product and view | Groups with ≥1 qualifying alternative | Groups with ≥2 qualifying alternatives | Qualifying / published shares | Retained / published support | 90% group test | Owner decision, 2026-12-01 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Staffing · observed `52407c90` | 257/257 (100.00%) | 255/257 (99.22%) | 11,399/48,345 (23.58%) | 2,398,507/2,547,252 (94.16%) | Pass | Adopt screened shares |
| Staffing · canonical `8e01bf27` | 5/5 (100.00%) | 5/5 (100.00%) | 79/418 (18.90%) | 23,281/24,641 (94.48%) | Pass | Adopt screened shares for these five industries |
| Workplace industry · observed `62dc8d65` | 1,004/1,004 (100.00%) | 1,004/1,004 (100.00%) | 22,207/161,478 (13.75%) | 1,381,269/1,974,424 (69.96%) | Pass | Adopt screened shares |
| Workplace industry · canonical `b5e02fb1` | 563/1,004 (56.08%) | 71/1,004 (7.07%) | 667/3,704 (18.01%) | 13,317/22,579 (58.98%) | Miss | Defer headline use |
| Workplace occupation · observed `ae8af693` | 997/1,004 (99.30%) | 971/1,004 (96.71%) | 24,999/276,514 (9.04%) | 1,067,871/1,974,424 (54.09%) | Pass | Adopt screened shares |
| Workplace occupation · canonical `03c4e852` | 934/1,004 (93.03%) | 839/1,004 (83.57%) | 15,594/195,955 (7.96%) | 633,350/1,272,830 (49.76%) | Pass | Adopt screened shares |

| Product and view | Qualifying cells | Undefined SE | Zero SE | Relative SE above 30% |
| --- | ---: | ---: | ---: | ---: |
| Staffing · observed `52407c90` | 11,399 | 0 | 0 | 36,946 |
| Staffing · canonical `8e01bf27` | 79 | 0 | 0 | 339 |
| Workplace industry · observed `62dc8d65` | 22,207 | 0 | 0 | 139,271 |
| Workplace industry · canonical `b5e02fb1` | 667 | 0 | 26 | 3,011 |
| Workplace occupation · observed `ae8af693` | 24,999 | 0 | 0 | 251,515 |
| Workplace occupation · canonical `03c4e852` | 15,594 | 0 | 0 | 180,361 |

The five adoptions apply only to qualifying shares in the listed strict
civilian-employed products. The owner deferred canonical workplace industry
mix because only 563 of 1,004 workplace areas retained one or more shares,
below the 90% requirement. Just 71 retained two or more.

The owner also deferred headline use of staffing and workplace
`annual_average_total`, either measure in the `private_wage_salary`
universe, sensitivity products and population-allocated workplace views.
These scopes have no adopted count floor or measured direct-screen group
coverage. The count minimum is `null` for every screen or deferral.

Canonical workplace occupation illustrates the distinction between group
coverage and breadth. At least one qualifying share remains in 93.03% of
published workplace PUMAs, while only 7.96% of published shares qualify.
The receipt gives the exact number of groups with each number of qualifying
alternatives. O20 must use those histograms to justify the breadth of any
comparison requiring several alternatives. Replicate SEs measure sampling
uncertainty conditional on product construction. Classification, allocation
and the precision of a difference between shares require separate evidence.
AM4 bars ACS workplace area mix from judging an embedding trained on ITA
area mix. [Aggregate receipt and histograms](findings/stage-28-acs-headline-eligibility-result.json) · [Run record](#41-direct-screen-measurement-and-independent-check) · [Evaluation protocol](evaluation-protocol.md#rules-for-every-family)

## 2. Rule and constants

The script calibrates on defined pooled estimates and joins their published counts
and standard errors to pooled support one-to-one. For each cell a precision pass
requires a positive replicate SE and `se / value ≤ 0.30` at stored precision.
Undefined SE, zero SE and positive SE above the RSE limit are separate failure
classes. The timed run used local rule commit `90e7444f469ffeb8ab4acedc7e86d1b5d04947ba`.
The pull request carries the byte-identical script and tests in commit
`fed87e7d16b413cb2b25eb66b8ff3ed1e9f632c1`.

Within each family, start at count 1 with powers-of-two base bins. Close a
consecutive band once every declared product-measure stratum has at least 50 cells.
Merge an incomplete tail into the last complete band and report the highest band
as open-ended. A band passes when each stratum satisfies
`10 × precision passes ≥ 9 × rows`. The minimum is the lower bound of the
lowest band whose entire upward suffix passes. A family needs at least one complete
band and a passing highest band to support a minimum.

Counts represent contributing source records with multiplicity. Zero-person annual
components retain the published `size_gate_pending` flag. Two-year counts
sum the annual counts. Strict migration uses 2024. Apply any adopted floor to the
published estimate with its original share denominator. Sensitivity products and
population-allocated views contribute support diagnostics. Allocated counts are
positive-factor input support within a stratum and can count a source record in
multiple areas.

Replicate SEs measure sampling uncertainty conditional on the product and its
construction. They omit classification and allocation uncertainty. R8.1 limits
shared evidence to aggregates. R8.4 bars use for embedder training, curriculum,
hard-negative mining and model selection. Evaluation protocol and scoring
assignment remain with O20. [Evaluation data specification](embedding-evaluation-data-spec.md)

## 3. Inputs

The measurement read `stage9_acs_targets_20261126_r5` in place under
`derived/acs/targets/stage9_acs_targets_20261126_r5/` in the explicit production
data root. The detached digest authenticates the inventory first. Each selected
member was checked against the authenticated size and SHA-256 before parsing.

[Stage 9 r5 finding](findings/naics-evaluation-data-stage-9-findings.md) ·
[Stage 26 sampled reconciliation](findings/stage-26-acs-targets-sampled-reconciliation.md) ·
[Deferred Stage 9 replay and compare-runs](deferred_items.md#24-acs-targets-first-build--2026-11-28)

| Input | Bytes | SHA-256 |
| --- | --- | --- |
| `outputs.json` | 12,515 | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
| `report.json` | 3,725,185 | `28be9855a917167e9ef0a7b57f98ac042f3850e327f3645c3398e31a17bb588e` |
| `target_support.parquet` | 417,209,893 | `765bec4eb6033ea1d04ba1eb69b5f0483ceae349355b9fc89fba12686d28dde4` |
| `targets_canonical.parquet` | 25,822,066 | `2fd6fbfc6405b84b1437ad66ffc5e952466c873bb53fea1bc5a3496fecf0bd54` |
| `targets_observed.parquet` | 81,057,666 | `172dbb991f8d83c4133a218ea1e70d70864d72c0f9fc0ee99f7e69495869ba14` |

## 4. Run

Executed on 2026-11-30 from the clean rule checkout. All 66 Stage 9 software files
matched build commit `b42a8de`. The timed command was

```bash
/usr/bin/time -l uv run --offline --locked python scripts/measure_acs_headline_minimum_count.py \
  --data-dir /Users/lowell/Projects/embedding-data/data \
  --run stage9_acs_targets_20261126_r5 \
  --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26
```

| Result field | Value |
| --- | --- |
| CLI exit code | 1 |
| Measurement JSON SHA-256 | `2bc1a991b9a6d900dcf2cbce64b2d7750dc70835970a29e9b24064a9cb8bffc8` |
| Wall seconds, including authentication | 27.73 |
| Maximum resident set size, bytes | 1,870,938,112 |

The timed invocation followed the approved run procedure.

### 4.1 Direct-screen measurement and independent check

On 2026-12-01 the two authorized commands ran sequentially from clean rule
commit `49bdfd99bc3f938cf3c034a7d7e851a4e11c282b`, a descendant of
`25836dc`. All 66 frozen r5 software files matched `b42a8de`. Both host
checks were clear before each command. Each read authenticated the detached
inventory and the four members listed in section 3, and rechecked input
identity at the end. Timings include authentication. The private receipt
directory for this run was `/tmp/acs-eligibility.xXrqOcLs`.

```bash
umask 077
stage28_receipts=$(mktemp -d /tmp/acs-eligibility.XXXXXXXX)
stage28_args=(--data-dir /Users/lowell/Projects/embedding-data/data
              --run stage9_acs_targets_20261126_r5
              --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26)
export POLARS_MAX_THREADS=2
/usr/bin/time -l uv run --offline --locked python -m scripts.measure_acs_headline_eligibility \
  "${stage28_args[@]}" > "$stage28_receipts/measure.json" 2> "$stage28_receipts/measure.time"
/usr/bin/time -l uv run --offline --locked python -m scripts.check_acs_headline_eligibility \
  "${stage28_args[@]}" --receipt "$stage28_receipts/measure.json" \
  > "$stage28_receipts/check.json" 2> "$stage28_receipts/check.time"
```

| Command | Exit | Wall seconds | Maximum resident set size (bytes) | Stdout SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Measurement | 0 | 46.01 | 1,621,966,848 | `3a215bc4013ae608e1db0063cfe8193a8a3f7c4fa6770cef82694f57400e310b` |
| Independent check | 0 | 6.19 | 851,869,696 | `3cee03982bdf527f816d7c779b79a2d0357905ac8c309ec4ca461be920ea3010` |

The primary calculation joined published targets to defined pooled support.
The independent checker reconstructed all six histograms from the physical
observed and canonical target files. It confirmed all receipt fields and
matched published cell and support counts to §5.1 and the four precision
counts to the disjoint base bins in §5.4. The receipt is a byte-for-byte
copy of measurement stdout. Both commands followed the approved procedure
without deviations. [Aggregate receipt](findings/stage-28-acs-headline-eligibility-result.json)

## 5. Distributions and coverage

The aggregate receipt reconciled all 50 published product totals to the Stage 9
report and finding. The diagnostics and pooled cells account for 53,709,492
support rows. The 32 strict strata match the roster in section 1. The checks also
reconstructed the merged bands, precision classes, passing suffixes and coverage
fractions from the integer tallies. Percentages below are rounded for display.

### 5.1 Published support by product and measure

The product key in subsequent tables is the first eight characters of its
published ID. These prefixes are unique within the run.

| Product ID | Family | Dimension | View | Universe | Evidence | Period |
| --- | --- | --- | --- | --- | --- | --- |
| `03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a` | `area_mix` | `occupation` | `canonical` | `civilian_employed` | `strict` | 2023–2024 |
| `0642ada2184209bd821dcd25010510e01483598b9cc8249234e1c9a1d509f974` | `commuting_flow` | `flow` | `observed` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `066ffda43021b2e21c9e9759877809bf5a3018061c36074670e4d3265e51b6f4` | `staffing_pattern` | `industry_occupation` | `canonical` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `07adc49fc0ff01cdf996b05b2b66053ab63c929006713f532638de0efb3e0061` | `area_mix` | `industry` | `observed` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `0ab18ab35d847bec60de87a0c7b4f90b246fe8dcc8082f881b42a13aa59996e2` | `migration_flow` | `flow` | `observed` | `private_wage_salary` | `sensitivity` | 2024 |
| `0cb6a14431a56a1156e3d3bb2c10dd8dc3fc89121d792e3d3939e0cdb65e0bf5` | `area_mix` | `occupation` | `canonical` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `0def1be053d838a2851cd00ee464efaffce0fc52ec772676978edf7a8c03f9a9` | `staffing_pattern` | `industry_occupation` | `observed` | `private_wage_salary` | `strict` | 2023–2024 |
| `150b962cb0d0a88013519cbb23585b138cf89ca680cc2fa680b55dc3a527f68c` | `commuting_flow` | `flow` | `observed` | `private_wage_salary` | `strict` | 2023–2024 |
| `192e239b08015c2860ca5a731250d2ebfaa8fdc291baed0f851f24e58813f023` | `area_mix` | `industry` | `allocated_msa` | `private_wage_salary` | `strict` | 2023–2024 |
| `1cf742bc62d8c5b2e7588a47929886832e7c723137dc5d74a11106e0afd2fef6` | `area_mix` | `industry` | `allocated_county` | `civilian_employed` | `strict` | 2023–2024 |
| `1d7f813147d95213ead814388368a94e15a21fad68b069e138d49be479199182` | `area_mix` | `occupation` | `observed` | `private_wage_salary` | `strict` | 2023–2024 |
| `1e4e346daae2d07f8781fcc901885fa17c7178013f544d469822799b1cbf4b94` | `staffing_pattern` | `industry_occupation` | `observed` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `2e0b2c37c641748639433d27ef24cdd3ef1de06483bb41d47d6b67ee24c13062` | `area_mix` | `industry` | `observed` | `private_wage_salary` | `strict` | 2023–2024 |
| `3de1b026c7dc771c930e16f2b1223cd63e37912d9fef44ad1cce49ccf92b9d5c` | `area_mix` | `industry` | `canonical` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `406d98d587a00973efcffc35c49df4d346936cbc1a58e29872ec3f4dd4beee4a` | `area_mix` | `occupation` | `allocated_county` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `40fc9397159b11868dd4a3d9c75a00637c6e3a5ff40263b5b4aadd59f9dbb4c1` | `area_mix` | `occupation` | `allocated_county` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `46e6e74db5ef8a5bed908ed63ddd02f010b3135921d11e8b78c02d140ebc30c0` | `migration_flow` | `flow` | `observed` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79` | `staffing_pattern` | `industry_occupation` | `observed` | `civilian_employed` | `strict` | 2023–2024 |
| `54690d6c7b89804038d8fdb44e930a86109ec9aae0d5cdc3b830a37f9d7852d6` | `staffing_pattern` | `industry_occupation` | `canonical` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `57803b68e494106a4130cded650152942f3f76555aa5eeea0604a3953fe35ecb` | `area_mix` | `occupation` | `allocated_msa` | `private_wage_salary` | `strict` | 2023–2024 |
| `58c923806c16789ec3660510d39a8a82ba5dea5cc6315cd23dd128bb711fa28e` | `commuting_flow` | `flow` | `observed` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `59bc8c5a7b1e6529f1a4fa8147aed3a37450c2f60b9ce55ff949855d00a54e74` | `area_mix` | `occupation` | `observed` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `60c853c1186c2f2aad461981a239738d952f433ee092a9933a7391aac383a530` | `area_mix` | `occupation` | `allocated_county` | `private_wage_salary` | `strict` | 2023–2024 |
| `62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48` | `area_mix` | `industry` | `observed` | `civilian_employed` | `strict` | 2023–2024 |
| `68b87ba188b67790bc34baff20d9918de79c4b26fa4cc7df4c240d7237c46583` | `area_mix` | `occupation` | `canonical` | `private_wage_salary` | `strict` | 2023–2024 |
| `6dba282015514413b9c234ce9538874ae370ea768658e413452c8299063c0c05` | `migration_flow` | `flow` | `observed` | `civilian_employed` | `strict` | 2024 |
| `746b9eae50fcd25c53f8cf504b3d8fe3abf0d45a861c9dead512ec9213745b09` | `migration_flow` | `flow` | `observed` | `civilian_employed` | `sensitivity` | 2024 |
| `7c1329241c1ffbe942756fda0f836f6cc4aadabca2d100767060a54493c50fc9` | `area_mix` | `industry` | `allocated_county` | `private_wage_salary` | `strict` | 2023–2024 |
| `7c7240c1170240394294a432f1acbd22e4bb681a84fb8b4f88d941a13626e791` | `area_mix` | `industry` | `observed` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `808375a8d4f933432cdc0083b4e98310d3e3f4a09c15548bbbf8a0ceebac91f0` | `area_mix` | `industry` | `allocated_county` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `81caaebedab0585d03f37289290b75e4b484f077186175cb1d6a10d97c50c17e` | `area_mix` | `industry` | `canonical` | `private_wage_salary` | `strict` | 2023–2024 |
| `84e8e3574ae28ac210bb7c7d382ab109357a055c5c09b4d73ae54d315874a662` | `area_mix` | `industry` | `allocated_county` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `878a0c6d4057f864d131d709a310fd083191d861116f022c07357e0197ee7bb5` | `area_mix` | `industry` | `allocated_msa` | `civilian_employed` | `strict` | 2023–2024 |
| `8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a` | `commuting_flow` | `flow` | `observed` | `civilian_employed` | `strict` | 2023–2024 |
| `8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb` | `staffing_pattern` | `industry_occupation` | `canonical` | `civilian_employed` | `strict` | 2023–2024 |
| `992f2e995790413833b100f65ac767f999c7d5f6c0024a47e1497d1552684643` | `area_mix` | `occupation` | `allocated_county` | `civilian_employed` | `strict` | 2023–2024 |
| `9a678be657761765d3c0617b5c3ff5793f455ed6789459949d45549fd4acec8c` | `area_mix` | `industry` | `canonical` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `9c1a46892bcbe15133eae87f9209e076c96a6fb0143f5fbb8cc0b3037ec4600d` | `migration_flow` | `flow` | `observed` | `private_wage_salary` | `strict` | 2024 |
| `9fd979730ce62913c12d45c58861532a6a8dfe988a29be6a332fffa76a2dcafd` | `area_mix` | `industry` | `allocated_msa` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `a01d7aeb62612362e2b1d51c7083ccf5b32683e5df8d86777c5b26b4fbdb30e9` | `area_mix` | `occupation` | `allocated_msa` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `a5394408f668c0b54e12d2cf250df5a1cbaf3f2c3702faa3a38be4d9d3a385f0` | `area_mix` | `occupation` | `allocated_msa` | `civilian_employed` | `strict` | 2023–2024 |
| `a59666bd9f85df08dafe6fc62ebe4784c47d7e20a0b6fd18d5c84ccdacc1833a` | `area_mix` | `occupation` | `allocated_msa` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `ab24c89a53a9b9da3457e676f035543c2d36597e4c9d508973410e5f3ca0fc86` | `staffing_pattern` | `industry_occupation` | `canonical` | `private_wage_salary` | `strict` | 2023–2024 |
| `ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9` | `area_mix` | `occupation` | `observed` | `civilian_employed` | `strict` | 2023–2024 |
| `b1f18161ae0701ccab92affc1939cae6b72b3bd34439d03e142e06da877860bb` | `area_mix` | `occupation` | `canonical` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `b21127f2e23bd38c6975408f84081a43cc1249bca5cde38d6200e4ce8911828f` | `area_mix` | `industry` | `allocated_msa` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330` | `area_mix` | `industry` | `canonical` | `civilian_employed` | `strict` | 2023–2024 |
| `c24782ebf53daaf5c382b3eb82a83544b46272182df26f88766e7cb62df59464` | `migration_flow` | `flow` | `observed` | `private_wage_salary` | `sensitivity` | 2023–2024 |
| `e539779582bf1418b074304820500e78cbbe38a7e37bf3cde986f9c2494c00db` | `area_mix` | `occupation` | `observed` | `civilian_employed` | `sensitivity` | 2023–2024 |
| `fd42a6de23643e114b08850122a66e0c50dcadcbdb2633354da0d72fdc660d6a` | `staffing_pattern` | `industry_occupation` | `observed` | `civilian_employed` | `sensitivity` | 2023–2024 |

| Product | Measure | Defined pooled cells | Support | Minimum count | Maximum count |
| --- | --- | --- | --- | --- | --- |
| `066ffda4` | `annual_average_total` | 423 | 19,278 | 1 | 6,056 |
| `066ffda4` | `forward_share` | 423 | 19,278 | 1 | 6,056 |
| `0def1be0` | `annual_average_total` | 43,251 | 1,836,690 | 1 | 33,569 |
| `0def1be0` | `forward_share` | 43,251 | 1,836,690 | 1 | 33,569 |
| `1e4e346d` | `annual_average_total` | 45,509 | 2,346,499 | 1 | 40,407 |
| `1e4e346d` | `forward_share` | 45,509 | 2,346,499 | 1 | 40,407 |
| `52407c90` | `annual_average_total` | 48,345 | 2,547,252 | 1 | 57,487 |
| `52407c90` | `forward_share` | 48,345 | 2,547,252 | 1 | 57,487 |
| `54690d6c` | `annual_average_total` | 458 | 31,412 | 1 | 14,229 |
| `54690d6c` | `forward_share` | 458 | 31,412 | 1 | 14,229 |
| `8e01bf27` | `annual_average_total` | 418 | 24,641 | 1 | 11,358 |
| `8e01bf27` | `forward_share` | 418 | 24,641 | 1 | 11,358 |
| `ab24c89a` | `annual_average_total` | 389 | 14,381 | 1 | 4,383 |
| `ab24c89a` | `forward_share` | 389 | 14,381 | 1 | 4,383 |
| `fd42a6de` | `annual_average_total` | 50,635 | 3,179,388 | 1 | 66,065 |
| `fd42a6de` | `forward_share` | 50,635 | 3,179,388 | 1 | 66,065 |
| `03c4e852` | `annual_average_total` | 195,955 | 1,272,830 | 1 | 1,731 |
| `03c4e852` | `forward_share` | 195,955 | 1,272,830 | 1 | 1,731 |
| `07adc49f` | `annual_average_total` | 178,548 | 2,676,234 | 1 | 5,467 |
| `07adc49f` | `forward_share` | 178,548 | 2,676,234 | 1 | 5,467 |
| `0cb6a144` | `annual_average_total` | 217,468 | 1,734,989 | 1 | 2,257 |
| `0cb6a144` | `forward_share` | 217,468 | 1,734,989 | 1 | 2,257 |
| `192e239b` | `annual_average_total` | 67,244 | 1,396,184 | 1 | 5,431 |
| `192e239b` | `forward_share` | 67,244 | 1,396,184 | 1 | 5,431 |
| `1cf742bc` | `annual_average_total` | 480,039 | 4,624,583 | 1 | 3,797 |
| `1cf742bc` | `forward_share` | 480,039 | 4,624,583 | 1 | 3,797 |
| `1d7f8131` | `annual_average_total` | 233,544 | 1,432,938 | 1 | 1,709 |
| `1d7f8131` | `forward_share` | 233,544 | 1,432,938 | 1 | 1,709 |
| `2e0b2c37` | `annual_average_total` | 143,816 | 1,432,938 | 1 | 3,346 |
| `2e0b2c37` | `forward_share` | 143,816 | 1,432,938 | 1 | 3,346 |
| `3de1b026` | `annual_average_total` | 4,046 | 31,014 | 1 | 495 |
| `3de1b026` | `forward_share` | 4,046 | 31,014 | 1 | 495 |
| `406d98d5` | `annual_average_total` | 900,358 | 6,148,013 | 1 | 2,257 |
| `406d98d5` | `forward_share` | 900,358 | 6,148,013 | 1 | 2,257 |
| `40fc9397` | `annual_average_total` | 757,843 | 4,408,546 | 1 | 2,215 |
| `40fc9397` | `forward_share` | 757,843 | 4,408,546 | 1 | 2,215 |
| `57803b68` | `annual_average_total` | 116,497 | 1,396,184 | 1 | 2,476 |
| `57803b68` | `forward_share` | 116,497 | 1,396,184 | 1 | 2,476 |
| `59bc8c5a` | `annual_average_total` | 264,092 | 1,985,310 | 1 | 2,215 |
| `59bc8c5a` | `forward_share` | 264,092 | 1,985,310 | 1 | 2,215 |
| `60c853c1` | `annual_average_total` | 662,849 | 3,225,974 | 1 | 1,709 |
| `60c853c1` | `forward_share` | 662,849 | 3,225,974 | 1 | 1,709 |
| `62dc8d65` | `annual_average_total` | 161,478 | 1,974,424 | 1 | 3,797 |
| `62dc8d65` | `forward_share` | 161,478 | 1,974,424 | 1 | 3,797 |
| `68b87ba1` | `annual_average_total` | 164,640 | 977,228 | 1 | 1,709 |
| `68b87ba1` | `forward_share` | 164,640 | 977,228 | 1 | 1,709 |
| `7c132924` | `annual_average_total` | 420,136 | 3,225,974 | 1 | 3,346 |
| `7c132924` | `forward_share` | 420,136 | 3,225,974 | 1 | 3,346 |
| `7c7240c1` | `annual_average_total` | 161,765 | 1,985,310 | 1 | 4,997 |
| `7c7240c1` | `forward_share` | 161,765 | 1,985,310 | 1 | 4,997 |
| `808375a8` | `annual_average_total` | 479,148 | 4,408,546 | 1 | 4,997 |
| `808375a8` | `forward_share` | 479,148 | 4,408,546 | 1 | 4,997 |
| `81caaebe` | `annual_average_total` | 3,140 | 13,932 | 1 | 162 |
| `81caaebe` | `forward_share` | 3,140 | 13,932 | 1 | 162 |
| `84e8e357` | `annual_average_total` | 535,798 | 6,148,013 | 1 | 5,467 |
| `84e8e357` | `forward_share` | 535,798 | 6,148,013 | 1 | 5,467 |
| `878a0c6d` | `annual_average_total` | 73,459 | 1,916,618 | 1 | 9,584 |
| `878a0c6d` | `forward_share` | 73,459 | 1,916,618 | 1 | 9,584 |
| `992f2e99` | `annual_average_total` | 805,793 | 4,624,583 | 1 | 1,731 |
| `992f2e99` | `forward_share` | 805,793 | 4,624,583 | 1 | 1,731 |
| `9a678be6` | `annual_average_total` | 3,594 | 20,064 | 1 | 236 |
| `9a678be6` | `forward_share` | 3,594 | 20,064 | 1 | 236 |
| `9fd97973` | `annual_average_total` | 72,765 | 1,938,167 | 1 | 7,621 |
| `9fd97973` | `forward_share` | 72,765 | 1,938,167 | 1 | 7,621 |
| `a01d7aeb` | `annual_average_total` | 127,434 | 1,938,167 | 1 | 3,513 |
| `a01d7aeb` | `forward_share` | 127,434 | 1,938,167 | 1 | 3,513 |
| `a5394408` | `annual_average_total` | 133,431 | 1,916,618 | 1 | 3,309 |
| `a5394408` | `forward_share` | 133,431 | 1,916,618 | 1 | 3,309 |
| `a59666bd` | `annual_average_total` | 143,566 | 2,604,111 | 1 | 4,660 |
| `a59666bd` | `forward_share` | 143,566 | 2,604,111 | 1 | 4,660 |
| `ae8af693` | `annual_average_total` | 276,514 | 1,974,424 | 1 | 1,731 |
| `ae8af693` | `forward_share` | 276,514 | 1,974,424 | 1 | 1,731 |
| `b1f18161` | `annual_average_total` | 186,004 | 1,352,790 | 1 | 2,215 |
| `b1f18161` | `forward_share` | 186,004 | 1,352,790 | 1 | 2,215 |
| `b21127f2` | `annual_average_total` | 78,590 | 2,604,111 | 1 | 13,212 |
| `b21127f2` | `forward_share` | 78,590 | 2,604,111 | 1 | 13,212 |
| `b5e02fb1` | `annual_average_total` | 3,704 | 22,579 | 1 | 352 |
| `b5e02fb1` | `forward_share` | 3,704 | 22,579 | 1 | 352 |
| `e5397795` | `annual_average_total` | 306,597 | 2,676,234 | 1 | 2,257 |
| `e5397795` | `forward_share` | 306,597 | 2,676,234 | 1 | 2,257 |
| `0642ada2` | `annual_average_total` | 49,536 | 2,676,234 | 1 | 2,544 |
| `0642ada2` | `forward_share` | 49,536 | 2,676,234 | 1 | 2,544 |
| `150b962c` | `annual_average_total` | 39,608 | 1,432,938 | 1 | 1,350 |
| `150b962c` | `forward_share` | 39,608 | 1,432,938 | 1 | 1,350 |
| `58c92380` | `annual_average_total` | 44,019 | 1,985,310 | 1 | 1,752 |
| `58c92380` | `forward_share` | 44,019 | 1,985,310 | 1 | 1,752 |
| `8d38d5d4` | `annual_average_total` | 45,273 | 1,974,424 | 1 | 2,014 |
| `8d38d5d4` | `forward_share` | 45,273 | 1,974,424 | 1 | 2,014 |
| `0ab18ab3` | `annual_average_total` | 35,752 | 132,207 | 1 | 187 |
| `0ab18ab3` | `forward_share` | 35,752 | 132,207 | 1 | 187 |
| `46e6e74d` | `annual_average_total` | 71,358 | 341,887 | 1 | 392 |
| `46e6e74d` | `forward_share` | 71,358 | 341,887 | 1 | 392 |
| `6dba2820` | `annual_average_total` | 31,652 | 118,442 | 1 | 158 |
| `6dba2820` | `forward_share` | 31,652 | 118,442 | 1 | 158 |
| `746b9eae` | `annual_average_total` | 41,349 | 168,252 | 1 | 206 |
| `746b9eae` | `forward_share` | 41,349 | 168,252 | 1 | 206 |
| `9c1a4689` | `annual_average_total` | 27,027 | 92,005 | 1 | 143 |
| `9c1a4689` | `forward_share` | 27,027 | 92,005 | 1 | 143 |
| `c24782eb` | `annual_average_total` | 61,985 | 269,310 | 1 | 349 |
| `c24782eb` | `forward_share` | 61,985 | 269,310 | 1 | 349 |

### 5.2 Base support bins

<details>
<summary>Staffing pattern</summary>

| Product | Measure | Count interval | Cells | Support |
| --- | --- | --- | --- | --- |
| `066ffda4` | `annual_average_total` | [1, 2) | 131 | 131 |
| `066ffda4` | `annual_average_total` | [2, 4) | 77 | 179 |
| `066ffda4` | `annual_average_total` | [4, 8) | 62 | 300 |
| `066ffda4` | `annual_average_total` | [8, 16) | 45 | 466 |
| `066ffda4` | `annual_average_total` | [16, 32) | 48 | 1,020 |
| `066ffda4` | `annual_average_total` | [32, 64) | 24 | 1,052 |
| `066ffda4` | `annual_average_total` | [64, 128) | 16 | 1,420 |
| `066ffda4` | `annual_average_total` | [128, 256) | 7 | 1,201 |
| `066ffda4` | `annual_average_total` | [256, 512) | 5 | 1,903 |
| `066ffda4` | `annual_average_total` | [512, 1,024) | 6 | 4,072 |
| `066ffda4` | `annual_average_total` | [1,024, 2,048) | 1 | 1,478 |
| `066ffda4` | `annual_average_total` | [2,048, 4,096) | 0 | 0 |
| `066ffda4` | `annual_average_total` | [4,096, 8,192) | 1 | 6,056 |
| `066ffda4` | `forward_share` | [1, 2) | 131 | 131 |
| `066ffda4` | `forward_share` | [2, 4) | 77 | 179 |
| `066ffda4` | `forward_share` | [4, 8) | 62 | 300 |
| `066ffda4` | `forward_share` | [8, 16) | 45 | 466 |
| `066ffda4` | `forward_share` | [16, 32) | 48 | 1,020 |
| `066ffda4` | `forward_share` | [32, 64) | 24 | 1,052 |
| `066ffda4` | `forward_share` | [64, 128) | 16 | 1,420 |
| `066ffda4` | `forward_share` | [128, 256) | 7 | 1,201 |
| `066ffda4` | `forward_share` | [256, 512) | 5 | 1,903 |
| `066ffda4` | `forward_share` | [512, 1,024) | 6 | 4,072 |
| `066ffda4` | `forward_share` | [1,024, 2,048) | 1 | 1,478 |
| `066ffda4` | `forward_share` | [2,048, 4,096) | 0 | 0 |
| `066ffda4` | `forward_share` | [4,096, 8,192) | 1 | 6,056 |
| `0def1be0` | `annual_average_total` | [1, 2) | 12,523 | 12,523 |
| `0def1be0` | `annual_average_total` | [2, 4) | 8,722 | 20,705 |
| `0def1be0` | `annual_average_total` | [4, 8) | 6,789 | 35,297 |
| `0def1be0` | `annual_average_total` | [8, 16) | 5,145 | 55,787 |
| `0def1be0` | `annual_average_total` | [16, 32) | 3,763 | 82,789 |
| `0def1be0` | `annual_average_total` | [32, 64) | 2,588 | 115,473 |
| `0def1be0` | `annual_average_total` | [64, 128) | 1,675 | 149,212 |
| `0def1be0` | `annual_average_total` | [128, 256) | 973 | 172,879 |
| `0def1be0` | `annual_average_total` | [256, 512) | 525 | 187,034 |
| `0def1be0` | `annual_average_total` | [512, 1,024) | 289 | 204,348 |
| `0def1be0` | `annual_average_total` | [1,024, 2,048) | 139 | 199,930 |
| `0def1be0` | `annual_average_total` | [2,048, 4,096) | 69 | 198,504 |
| `0def1be0` | `annual_average_total` | [4,096, 8,192) | 36 | 197,469 |
| `0def1be0` | `annual_average_total` | [8,192, 16,384) | 12 | 131,756 |
| `0def1be0` | `annual_average_total` | [16,384, 32,768) | 2 | 39,415 |
| `0def1be0` | `annual_average_total` | [32,768, 65,536) | 1 | 33,569 |
| `0def1be0` | `forward_share` | [1, 2) | 12,523 | 12,523 |
| `0def1be0` | `forward_share` | [2, 4) | 8,722 | 20,705 |
| `0def1be0` | `forward_share` | [4, 8) | 6,789 | 35,297 |
| `0def1be0` | `forward_share` | [8, 16) | 5,145 | 55,787 |
| `0def1be0` | `forward_share` | [16, 32) | 3,763 | 82,789 |
| `0def1be0` | `forward_share` | [32, 64) | 2,588 | 115,473 |
| `0def1be0` | `forward_share` | [64, 128) | 1,675 | 149,212 |
| `0def1be0` | `forward_share` | [128, 256) | 973 | 172,879 |
| `0def1be0` | `forward_share` | [256, 512) | 525 | 187,034 |
| `0def1be0` | `forward_share` | [512, 1,024) | 289 | 204,348 |
| `0def1be0` | `forward_share` | [1,024, 2,048) | 139 | 199,930 |
| `0def1be0` | `forward_share` | [2,048, 4,096) | 69 | 198,504 |
| `0def1be0` | `forward_share` | [4,096, 8,192) | 36 | 197,469 |
| `0def1be0` | `forward_share` | [8,192, 16,384) | 12 | 131,756 |
| `0def1be0` | `forward_share` | [16,384, 32,768) | 2 | 39,415 |
| `0def1be0` | `forward_share` | [32,768, 65,536) | 1 | 33,569 |
| `1e4e346d` | `annual_average_total` | [1, 2) | 11,508 | 11,508 |
| `1e4e346d` | `annual_average_total` | [2, 4) | 9,307 | 22,168 |
| `1e4e346d` | `annual_average_total` | [4, 8) | 7,321 | 37,959 |
| `1e4e346d` | `annual_average_total` | [8, 16) | 5,687 | 61,488 |
| `1e4e346d` | `annual_average_total` | [16, 32) | 4,247 | 93,772 |
| `1e4e346d` | `annual_average_total` | [32, 64) | 2,942 | 131,393 |
| `1e4e346d` | `annual_average_total` | [64, 128) | 1,988 | 178,357 |
| `1e4e346d` | `annual_average_total` | [128, 256) | 1,173 | 209,403 |
| `1e4e346d` | `annual_average_total` | [256, 512) | 631 | 222,909 |
| `1e4e346d` | `annual_average_total` | [512, 1,024) | 372 | 264,116 |
| `1e4e346d` | `annual_average_total` | [1,024, 2,048) | 175 | 248,797 |
| `1e4e346d` | `annual_average_total` | [2,048, 4,096) | 89 | 256,360 |
| `1e4e346d` | `annual_average_total` | [4,096, 8,192) | 47 | 278,335 |
| `1e4e346d` | `annual_average_total` | [8,192, 16,384) | 16 | 178,350 |
| `1e4e346d` | `annual_average_total` | [16,384, 32,768) | 5 | 111,177 |
| `1e4e346d` | `annual_average_total` | [32,768, 65,536) | 1 | 40,407 |
| `1e4e346d` | `forward_share` | [1, 2) | 11,508 | 11,508 |
| `1e4e346d` | `forward_share` | [2, 4) | 9,307 | 22,168 |
| `1e4e346d` | `forward_share` | [4, 8) | 7,321 | 37,959 |
| `1e4e346d` | `forward_share` | [8, 16) | 5,687 | 61,488 |
| `1e4e346d` | `forward_share` | [16, 32) | 4,247 | 93,772 |
| `1e4e346d` | `forward_share` | [32, 64) | 2,942 | 131,393 |
| `1e4e346d` | `forward_share` | [64, 128) | 1,988 | 178,357 |
| `1e4e346d` | `forward_share` | [128, 256) | 1,173 | 209,403 |
| `1e4e346d` | `forward_share` | [256, 512) | 631 | 222,909 |
| `1e4e346d` | `forward_share` | [512, 1,024) | 372 | 264,116 |
| `1e4e346d` | `forward_share` | [1,024, 2,048) | 175 | 248,797 |
| `1e4e346d` | `forward_share` | [2,048, 4,096) | 89 | 256,360 |
| `1e4e346d` | `forward_share` | [4,096, 8,192) | 47 | 278,335 |
| `1e4e346d` | `forward_share` | [8,192, 16,384) | 16 | 178,350 |
| `1e4e346d` | `forward_share` | [16,384, 32,768) | 5 | 111,177 |
| `1e4e346d` | `forward_share` | [32,768, 65,536) | 1 | 40,407 |
| `52407c90` | `annual_average_total` | [1, 2) | 13,665 | 13,665 |
| `52407c90` | `annual_average_total` | [2, 4) | 9,577 | 22,769 |
| `52407c90` | `annual_average_total` | [4, 8) | 7,463 | 38,920 |
| `52407c90` | `annual_average_total` | [8, 16) | 5,751 | 62,140 |
| `52407c90` | `annual_average_total` | [16, 32) | 4,300 | 94,895 |
| `52407c90` | `annual_average_total` | [32, 64) | 3,034 | 135,351 |
| `52407c90` | `annual_average_total` | [64, 128) | 1,973 | 176,658 |
| `52407c90` | `annual_average_total` | [128, 256) | 1,212 | 216,838 |
| `52407c90` | `annual_average_total` | [256, 512) | 646 | 229,166 |
| `52407c90` | `annual_average_total` | [512, 1,024) | 364 | 256,612 |
| `52407c90` | `annual_average_total` | [1,024, 2,048) | 180 | 253,020 |
| `52407c90` | `annual_average_total` | [2,048, 4,096) | 99 | 271,383 |
| `52407c90` | `annual_average_total` | [4,096, 8,192) | 52 | 301,359 |
| `52407c90` | `annual_average_total` | [8,192, 16,384) | 19 | 210,018 |
| `52407c90` | `annual_average_total` | [16,384, 32,768) | 8 | 169,603 |
| `52407c90` | `annual_average_total` | [32,768, 65,536) | 2 | 94,855 |
| `52407c90` | `forward_share` | [1, 2) | 13,665 | 13,665 |
| `52407c90` | `forward_share` | [2, 4) | 9,577 | 22,769 |
| `52407c90` | `forward_share` | [4, 8) | 7,463 | 38,920 |
| `52407c90` | `forward_share` | [8, 16) | 5,751 | 62,140 |
| `52407c90` | `forward_share` | [16, 32) | 4,300 | 94,895 |
| `52407c90` | `forward_share` | [32, 64) | 3,034 | 135,351 |
| `52407c90` | `forward_share` | [64, 128) | 1,973 | 176,658 |
| `52407c90` | `forward_share` | [128, 256) | 1,212 | 216,838 |
| `52407c90` | `forward_share` | [256, 512) | 646 | 229,166 |
| `52407c90` | `forward_share` | [512, 1,024) | 364 | 256,612 |
| `52407c90` | `forward_share` | [1,024, 2,048) | 180 | 253,020 |
| `52407c90` | `forward_share` | [2,048, 4,096) | 99 | 271,383 |
| `52407c90` | `forward_share` | [4,096, 8,192) | 52 | 301,359 |
| `52407c90` | `forward_share` | [8,192, 16,384) | 19 | 210,018 |
| `52407c90` | `forward_share` | [16,384, 32,768) | 8 | 169,603 |
| `52407c90` | `forward_share` | [32,768, 65,536) | 2 | 94,855 |
| `54690d6c` | `annual_average_total` | [1, 2) | 144 | 144 |
| `54690d6c` | `annual_average_total` | [2, 4) | 89 | 207 |
| `54690d6c` | `annual_average_total` | [4, 8) | 68 | 341 |
| `54690d6c` | `annual_average_total` | [8, 16) | 43 | 449 |
| `54690d6c` | `annual_average_total` | [16, 32) | 52 | 1,139 |
| `54690d6c` | `annual_average_total` | [32, 64) | 24 | 1,052 |
| `54690d6c` | `annual_average_total` | [64, 128) | 17 | 1,540 |
| `54690d6c` | `annual_average_total` | [128, 256) | 6 | 957 |
| `54690d6c` | `annual_average_total` | [256, 512) | 5 | 1,852 |
| `54690d6c` | `annual_average_total` | [512, 1,024) | 5 | 3,180 |
| `54690d6c` | `annual_average_total` | [1,024, 2,048) | 4 | 6,322 |
| `54690d6c` | `annual_average_total` | [2,048, 4,096) | 0 | 0 |
| `54690d6c` | `annual_average_total` | [4,096, 8,192) | 0 | 0 |
| `54690d6c` | `annual_average_total` | [8,192, 16,384) | 1 | 14,229 |
| `54690d6c` | `forward_share` | [1, 2) | 144 | 144 |
| `54690d6c` | `forward_share` | [2, 4) | 89 | 207 |
| `54690d6c` | `forward_share` | [4, 8) | 68 | 341 |
| `54690d6c` | `forward_share` | [8, 16) | 43 | 449 |
| `54690d6c` | `forward_share` | [16, 32) | 52 | 1,139 |
| `54690d6c` | `forward_share` | [32, 64) | 24 | 1,052 |
| `54690d6c` | `forward_share` | [64, 128) | 17 | 1,540 |
| `54690d6c` | `forward_share` | [128, 256) | 6 | 957 |
| `54690d6c` | `forward_share` | [256, 512) | 5 | 1,852 |
| `54690d6c` | `forward_share` | [512, 1,024) | 5 | 3,180 |
| `54690d6c` | `forward_share` | [1,024, 2,048) | 4 | 6,322 |
| `54690d6c` | `forward_share` | [2,048, 4,096) | 0 | 0 |
| `54690d6c` | `forward_share` | [4,096, 8,192) | 0 | 0 |
| `54690d6c` | `forward_share` | [8,192, 16,384) | 1 | 14,229 |
| `8e01bf27` | `annual_average_total` | [1, 2) | 152 | 152 |
| `8e01bf27` | `annual_average_total` | [2, 4) | 73 | 176 |
| `8e01bf27` | `annual_average_total` | [4, 8) | 59 | 309 |
| `8e01bf27` | `annual_average_total` | [8, 16) | 46 | 523 |
| `8e01bf27` | `annual_average_total` | [16, 32) | 38 | 824 |
| `8e01bf27` | `annual_average_total` | [32, 64) | 18 | 793 |
| `8e01bf27` | `annual_average_total` | [64, 128) | 14 | 1,232 |
| `8e01bf27` | `annual_average_total` | [128, 256) | 4 | 660 |
| `8e01bf27` | `annual_average_total` | [256, 512) | 7 | 2,499 |
| `8e01bf27` | `annual_average_total` | [512, 1,024) | 4 | 3,098 |
| `8e01bf27` | `annual_average_total` | [1,024, 2,048) | 2 | 3,017 |
| `8e01bf27` | `annual_average_total` | [2,048, 4,096) | 0 | 0 |
| `8e01bf27` | `annual_average_total` | [4,096, 8,192) | 0 | 0 |
| `8e01bf27` | `annual_average_total` | [8,192, 16,384) | 1 | 11,358 |
| `8e01bf27` | `forward_share` | [1, 2) | 152 | 152 |
| `8e01bf27` | `forward_share` | [2, 4) | 73 | 176 |
| `8e01bf27` | `forward_share` | [4, 8) | 59 | 309 |
| `8e01bf27` | `forward_share` | [8, 16) | 46 | 523 |
| `8e01bf27` | `forward_share` | [16, 32) | 38 | 824 |
| `8e01bf27` | `forward_share` | [32, 64) | 18 | 793 |
| `8e01bf27` | `forward_share` | [64, 128) | 14 | 1,232 |
| `8e01bf27` | `forward_share` | [128, 256) | 4 | 660 |
| `8e01bf27` | `forward_share` | [256, 512) | 7 | 2,499 |
| `8e01bf27` | `forward_share` | [512, 1,024) | 4 | 3,098 |
| `8e01bf27` | `forward_share` | [1,024, 2,048) | 2 | 3,017 |
| `8e01bf27` | `forward_share` | [2,048, 4,096) | 0 | 0 |
| `8e01bf27` | `forward_share` | [4,096, 8,192) | 0 | 0 |
| `8e01bf27` | `forward_share` | [8,192, 16,384) | 1 | 11,358 |
| `ab24c89a` | `annual_average_total` | [1, 2) | 139 | 139 |
| `ab24c89a` | `annual_average_total` | [2, 4) | 65 | 154 |
| `ab24c89a` | `annual_average_total` | [4, 8) | 59 | 308 |
| `ab24c89a` | `annual_average_total` | [8, 16) | 47 | 553 |
| `ab24c89a` | `annual_average_total` | [16, 32) | 30 | 666 |
| `ab24c89a` | `annual_average_total` | [32, 64) | 19 | 818 |
| `ab24c89a` | `annual_average_total` | [64, 128) | 13 | 1,120 |
| `ab24c89a` | `annual_average_total` | [128, 256) | 4 | 620 |
| `ab24c89a` | `annual_average_total` | [256, 512) | 8 | 2,701 |
| `ab24c89a` | `annual_average_total` | [512, 1,024) | 3 | 1,845 |
| `ab24c89a` | `annual_average_total` | [1,024, 2,048) | 1 | 1,074 |
| `ab24c89a` | `annual_average_total` | [2,048, 4,096) | 0 | 0 |
| `ab24c89a` | `annual_average_total` | [4,096, 8,192) | 1 | 4,383 |
| `ab24c89a` | `forward_share` | [1, 2) | 139 | 139 |
| `ab24c89a` | `forward_share` | [2, 4) | 65 | 154 |
| `ab24c89a` | `forward_share` | [4, 8) | 59 | 308 |
| `ab24c89a` | `forward_share` | [8, 16) | 47 | 553 |
| `ab24c89a` | `forward_share` | [16, 32) | 30 | 666 |
| `ab24c89a` | `forward_share` | [32, 64) | 19 | 818 |
| `ab24c89a` | `forward_share` | [64, 128) | 13 | 1,120 |
| `ab24c89a` | `forward_share` | [128, 256) | 4 | 620 |
| `ab24c89a` | `forward_share` | [256, 512) | 8 | 2,701 |
| `ab24c89a` | `forward_share` | [512, 1,024) | 3 | 1,845 |
| `ab24c89a` | `forward_share` | [1,024, 2,048) | 1 | 1,074 |
| `ab24c89a` | `forward_share` | [2,048, 4,096) | 0 | 0 |
| `ab24c89a` | `forward_share` | [4,096, 8,192) | 1 | 4,383 |
| `fd42a6de` | `annual_average_total` | [1, 2) | 12,467 | 12,467 |
| `fd42a6de` | `annual_average_total` | [2, 4) | 10,203 | 24,355 |
| `fd42a6de` | `annual_average_total` | [4, 8) | 8,001 | 41,615 |
| `fd42a6de` | `annual_average_total` | [8, 16) | 6,356 | 68,845 |
| `fd42a6de` | `annual_average_total` | [16, 32) | 4,805 | 107,038 |
| `fd42a6de` | `annual_average_total` | [32, 64) | 3,375 | 151,285 |
| `fd42a6de` | `annual_average_total` | [64, 128) | 2,315 | 207,675 |
| `fd42a6de` | `annual_average_total` | [128, 256) | 1,418 | 253,536 |
| `fd42a6de` | `annual_average_total` | [256, 512) | 808 | 286,722 |
| `fd42a6de` | `annual_average_total` | [512, 1,024) | 447 | 320,479 |
| `fd42a6de` | `annual_average_total` | [1,024, 2,048) | 226 | 326,684 |
| `fd42a6de` | `annual_average_total` | [2,048, 4,096) | 115 | 332,038 |
| `fd42a6de` | `annual_average_total` | [4,096, 8,192) | 57 | 337,767 |
| `fd42a6de` | `annual_average_total` | [8,192, 16,384) | 28 | 310,051 |
| `fd42a6de` | `annual_average_total` | [16,384, 32,768) | 12 | 288,240 |
| `fd42a6de` | `annual_average_total` | [32,768, 65,536) | 1 | 44,526 |
| `fd42a6de` | `annual_average_total` | [65,536, 131,072) | 1 | 66,065 |
| `fd42a6de` | `forward_share` | [1, 2) | 12,467 | 12,467 |
| `fd42a6de` | `forward_share` | [2, 4) | 10,203 | 24,355 |
| `fd42a6de` | `forward_share` | [4, 8) | 8,001 | 41,615 |
| `fd42a6de` | `forward_share` | [8, 16) | 6,356 | 68,845 |
| `fd42a6de` | `forward_share` | [16, 32) | 4,805 | 107,038 |
| `fd42a6de` | `forward_share` | [32, 64) | 3,375 | 151,285 |
| `fd42a6de` | `forward_share` | [64, 128) | 2,315 | 207,675 |
| `fd42a6de` | `forward_share` | [128, 256) | 1,418 | 253,536 |
| `fd42a6de` | `forward_share` | [256, 512) | 808 | 286,722 |
| `fd42a6de` | `forward_share` | [512, 1,024) | 447 | 320,479 |
| `fd42a6de` | `forward_share` | [1,024, 2,048) | 226 | 326,684 |
| `fd42a6de` | `forward_share` | [2,048, 4,096) | 115 | 332,038 |
| `fd42a6de` | `forward_share` | [4,096, 8,192) | 57 | 337,767 |
| `fd42a6de` | `forward_share` | [8,192, 16,384) | 28 | 310,051 |
| `fd42a6de` | `forward_share` | [16,384, 32,768) | 12 | 288,240 |
| `fd42a6de` | `forward_share` | [32,768, 65,536) | 1 | 44,526 |
| `fd42a6de` | `forward_share` | [65,536, 131,072) | 1 | 66,065 |

</details>

<details>
<summary>Area mix</summary>

| Product | Measure | Count interval | Cells | Support |
| --- | --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | [1, 2) | 67,162 | 67,162 |
| `03c4e852` | `annual_average_total` | [2, 4) | 53,967 | 128,165 |
| `03c4e852` | `annual_average_total` | [4, 8) | 36,503 | 188,116 |
| `03c4e852` | `annual_average_total` | [8, 16) | 21,801 | 231,662 |
| `03c4e852` | `annual_average_total` | [16, 32) | 10,487 | 225,314 |
| `03c4e852` | `annual_average_total` | [32, 64) | 4,017 | 173,604 |
| `03c4e852` | `annual_average_total` | [64, 128) | 1,433 | 123,797 |
| `03c4e852` | `annual_average_total` | [128, 256) | 441 | 75,586 |
| `03c4e852` | `annual_average_total` | [256, 512) | 123 | 41,537 |
| `03c4e852` | `annual_average_total` | [512, 1,024) | 17 | 12,666 |
| `03c4e852` | `annual_average_total` | [1,024, 2,048) | 4 | 5,221 |
| `03c4e852` | `forward_share` | [1, 2) | 67,162 | 67,162 |
| `03c4e852` | `forward_share` | [2, 4) | 53,967 | 128,165 |
| `03c4e852` | `forward_share` | [4, 8) | 36,503 | 188,116 |
| `03c4e852` | `forward_share` | [8, 16) | 21,801 | 231,662 |
| `03c4e852` | `forward_share` | [16, 32) | 10,487 | 225,314 |
| `03c4e852` | `forward_share` | [32, 64) | 4,017 | 173,604 |
| `03c4e852` | `forward_share` | [64, 128) | 1,433 | 123,797 |
| `03c4e852` | `forward_share` | [128, 256) | 441 | 75,586 |
| `03c4e852` | `forward_share` | [256, 512) | 123 | 41,537 |
| `03c4e852` | `forward_share` | [512, 1,024) | 17 | 12,666 |
| `03c4e852` | `forward_share` | [1,024, 2,048) | 4 | 5,221 |
| `07adc49f` | `annual_average_total` | [1, 2) | 39,927 | 39,927 |
| `07adc49f` | `annual_average_total` | [2, 4) | 42,227 | 101,847 |
| `07adc49f` | `annual_average_total` | [4, 8) | 37,700 | 197,037 |
| `07adc49f` | `annual_average_total` | [8, 16) | 27,040 | 290,633 |
| `07adc49f` | `annual_average_total` | [16, 32) | 15,559 | 338,440 |
| `07adc49f` | `annual_average_total` | [32, 64) | 8,412 | 371,647 |
| `07adc49f` | `annual_average_total` | [64, 128) | 4,644 | 409,107 |
| `07adc49f` | `annual_average_total` | [128, 256) | 1,944 | 336,777 |
| `07adc49f` | `annual_average_total` | [256, 512) | 727 | 255,693 |
| `07adc49f` | `annual_average_total` | [512, 1,024) | 279 | 186,636 |
| `07adc49f` | `annual_average_total` | [1,024, 2,048) | 73 | 100,297 |
| `07adc49f` | `annual_average_total` | [2,048, 4,096) | 13 | 32,660 |
| `07adc49f` | `annual_average_total` | [4,096, 8,192) | 3 | 15,533 |
| `07adc49f` | `forward_share` | [1, 2) | 39,927 | 39,927 |
| `07adc49f` | `forward_share` | [2, 4) | 42,227 | 101,847 |
| `07adc49f` | `forward_share` | [4, 8) | 37,700 | 197,037 |
| `07adc49f` | `forward_share` | [8, 16) | 27,040 | 290,633 |
| `07adc49f` | `forward_share` | [16, 32) | 15,559 | 338,440 |
| `07adc49f` | `forward_share` | [32, 64) | 8,412 | 371,647 |
| `07adc49f` | `forward_share` | [64, 128) | 4,644 | 409,107 |
| `07adc49f` | `forward_share` | [128, 256) | 1,944 | 336,777 |
| `07adc49f` | `forward_share` | [256, 512) | 727 | 255,693 |
| `07adc49f` | `forward_share` | [512, 1,024) | 279 | 186,636 |
| `07adc49f` | `forward_share` | [1,024, 2,048) | 73 | 100,297 |
| `07adc49f` | `forward_share` | [2,048, 4,096) | 13 | 32,660 |
| `07adc49f` | `forward_share` | [4,096, 8,192) | 3 | 15,533 |
| `0cb6a144` | `annual_average_total` | [1, 2) | 67,459 | 67,459 |
| `0cb6a144` | `annual_average_total` | [2, 4) | 58,022 | 138,380 |
| `0cb6a144` | `annual_average_total` | [4, 8) | 41,443 | 214,188 |
| `0cb6a144` | `annual_average_total` | [8, 16) | 26,840 | 287,823 |
| `0cb6a144` | `annual_average_total` | [16, 32) | 14,302 | 308,831 |
| `0cb6a144` | `annual_average_total` | [32, 64) | 6,026 | 259,698 |
| `0cb6a144` | `annual_average_total` | [64, 128) | 2,311 | 199,390 |
| `0cb6a144` | `annual_average_total` | [128, 256) | 778 | 133,278 |
| `0cb6a144` | `annual_average_total` | [256, 512) | 229 | 79,101 |
| `0cb6a144` | `annual_average_total` | [512, 1,024) | 47 | 30,994 |
| `0cb6a144` | `annual_average_total` | [1,024, 2,048) | 10 | 13,590 |
| `0cb6a144` | `annual_average_total` | [2,048, 4,096) | 1 | 2,257 |
| `0cb6a144` | `forward_share` | [1, 2) | 67,459 | 67,459 |
| `0cb6a144` | `forward_share` | [2, 4) | 58,022 | 138,380 |
| `0cb6a144` | `forward_share` | [4, 8) | 41,443 | 214,188 |
| `0cb6a144` | `forward_share` | [8, 16) | 26,840 | 287,823 |
| `0cb6a144` | `forward_share` | [16, 32) | 14,302 | 308,831 |
| `0cb6a144` | `forward_share` | [32, 64) | 6,026 | 259,698 |
| `0cb6a144` | `forward_share` | [64, 128) | 2,311 | 199,390 |
| `0cb6a144` | `forward_share` | [128, 256) | 778 | 133,278 |
| `0cb6a144` | `forward_share` | [256, 512) | 229 | 79,101 |
| `0cb6a144` | `forward_share` | [512, 1,024) | 47 | 30,994 |
| `0cb6a144` | `forward_share` | [1,024, 2,048) | 10 | 13,590 |
| `0cb6a144` | `forward_share` | [2,048, 4,096) | 1 | 2,257 |
| `192e239b` | `annual_average_total` | [1, 2) | 13,697 | 13,697 |
| `192e239b` | `annual_average_total` | [2, 4) | 14,700 | 35,354 |
| `192e239b` | `annual_average_total` | [4, 8) | 13,414 | 70,264 |
| `192e239b` | `annual_average_total` | [8, 16) | 10,386 | 112,871 |
| `192e239b` | `annual_average_total` | [16, 32) | 6,840 | 150,444 |
| `192e239b` | `annual_average_total` | [32, 64) | 4,118 | 180,893 |
| `192e239b` | `annual_average_total` | [64, 128) | 2,218 | 196,907 |
| `192e239b` | `annual_average_total` | [128, 256) | 1,123 | 198,318 |
| `192e239b` | `annual_average_total` | [256, 512) | 492 | 172,869 |
| `192e239b` | `annual_average_total` | [512, 1,024) | 174 | 125,136 |
| `192e239b` | `annual_average_total` | [1,024, 2,048) | 66 | 90,602 |
| `192e239b` | `annual_average_total` | [2,048, 4,096) | 13 | 34,501 |
| `192e239b` | `annual_average_total` | [4,096, 8,192) | 3 | 14,328 |
| `192e239b` | `forward_share` | [1, 2) | 13,697 | 13,697 |
| `192e239b` | `forward_share` | [2, 4) | 14,700 | 35,354 |
| `192e239b` | `forward_share` | [4, 8) | 13,414 | 70,264 |
| `192e239b` | `forward_share` | [8, 16) | 10,386 | 112,871 |
| `192e239b` | `forward_share` | [16, 32) | 6,840 | 150,444 |
| `192e239b` | `forward_share` | [32, 64) | 4,118 | 180,893 |
| `192e239b` | `forward_share` | [64, 128) | 2,218 | 196,907 |
| `192e239b` | `forward_share` | [128, 256) | 1,123 | 198,318 |
| `192e239b` | `forward_share` | [256, 512) | 492 | 172,869 |
| `192e239b` | `forward_share` | [512, 1,024) | 174 | 125,136 |
| `192e239b` | `forward_share` | [1,024, 2,048) | 66 | 90,602 |
| `192e239b` | `forward_share` | [2,048, 4,096) | 13 | 34,501 |
| `192e239b` | `forward_share` | [4,096, 8,192) | 3 | 14,328 |
| `1cf742bc` | `annual_average_total` | [1, 2) | 131,647 | 131,647 |
| `1cf742bc` | `annual_average_total` | [2, 4) | 125,805 | 302,272 |
| `1cf742bc` | `annual_average_total` | [4, 8) | 101,236 | 523,906 |
| `1cf742bc` | `annual_average_total` | [8, 16) | 62,733 | 668,593 |
| `1cf742bc` | `annual_average_total` | [16, 32) | 31,272 | 674,501 |
| `1cf742bc` | `annual_average_total` | [32, 64) | 15,650 | 690,254 |
| `1cf742bc` | `annual_average_total` | [64, 128) | 8,237 | 715,865 |
| `1cf742bc` | `annual_average_total` | [128, 256) | 2,405 | 407,901 |
| `1cf742bc` | `annual_average_total` | [256, 512) | 794 | 275,385 |
| `1cf742bc` | `annual_average_total` | [512, 1,024) | 191 | 131,408 |
| `1cf742bc` | `annual_average_total` | [1,024, 2,048) | 64 | 86,678 |
| `1cf742bc` | `annual_average_total` | [2,048, 4,096) | 5 | 16,173 |
| `1cf742bc` | `forward_share` | [1, 2) | 131,647 | 131,647 |
| `1cf742bc` | `forward_share` | [2, 4) | 125,805 | 302,272 |
| `1cf742bc` | `forward_share` | [4, 8) | 101,236 | 523,906 |
| `1cf742bc` | `forward_share` | [8, 16) | 62,733 | 668,593 |
| `1cf742bc` | `forward_share` | [16, 32) | 31,272 | 674,501 |
| `1cf742bc` | `forward_share` | [32, 64) | 15,650 | 690,254 |
| `1cf742bc` | `forward_share` | [64, 128) | 8,237 | 715,865 |
| `1cf742bc` | `forward_share` | [128, 256) | 2,405 | 407,901 |
| `1cf742bc` | `forward_share` | [256, 512) | 794 | 275,385 |
| `1cf742bc` | `forward_share` | [512, 1,024) | 191 | 131,408 |
| `1cf742bc` | `forward_share` | [1,024, 2,048) | 64 | 86,678 |
| `1cf742bc` | `forward_share` | [2,048, 4,096) | 5 | 16,173 |
| `1d7f8131` | `annual_average_total` | [1, 2) | 86,858 | 86,858 |
| `1d7f8131` | `annual_average_total` | [2, 4) | 63,792 | 150,892 |
| `1d7f8131` | `annual_average_total` | [4, 8) | 41,060 | 210,455 |
| `1d7f8131` | `annual_average_total` | [8, 16) | 23,423 | 249,772 |
| `1d7f8131` | `annual_average_total` | [16, 32) | 11,645 | 250,054 |
| `1d7f8131` | `annual_average_total` | [32, 64) | 4,479 | 193,240 |
| `1d7f8131` | `annual_average_total` | [64, 128) | 1,625 | 139,444 |
| `1d7f8131` | `annual_average_total` | [128, 256) | 505 | 86,938 |
| `1d7f8131` | `annual_average_total` | [256, 512) | 130 | 44,244 |
| `1d7f8131` | `annual_average_total` | [512, 1,024) | 23 | 16,060 |
| `1d7f8131` | `annual_average_total` | [1,024, 2,048) | 4 | 4,981 |
| `1d7f8131` | `forward_share` | [1, 2) | 86,858 | 86,858 |
| `1d7f8131` | `forward_share` | [2, 4) | 63,792 | 150,892 |
| `1d7f8131` | `forward_share` | [4, 8) | 41,060 | 210,455 |
| `1d7f8131` | `forward_share` | [8, 16) | 23,423 | 249,772 |
| `1d7f8131` | `forward_share` | [16, 32) | 11,645 | 250,054 |
| `1d7f8131` | `forward_share` | [32, 64) | 4,479 | 193,240 |
| `1d7f8131` | `forward_share` | [64, 128) | 1,625 | 139,444 |
| `1d7f8131` | `forward_share` | [128, 256) | 505 | 86,938 |
| `1d7f8131` | `forward_share` | [256, 512) | 130 | 44,244 |
| `1d7f8131` | `forward_share` | [512, 1,024) | 23 | 16,060 |
| `1d7f8131` | `forward_share` | [1,024, 2,048) | 4 | 4,981 |
| `2e0b2c37` | `annual_average_total` | [1, 2) | 40,723 | 40,723 |
| `2e0b2c37` | `annual_average_total` | [2, 4) | 37,916 | 90,757 |
| `2e0b2c37` | `annual_average_total` | [4, 8) | 28,849 | 148,994 |
| `2e0b2c37` | `annual_average_total` | [8, 16) | 17,949 | 191,737 |
| `2e0b2c37` | `annual_average_total` | [16, 32) | 9,876 | 214,500 |
| `2e0b2c37` | `annual_average_total` | [32, 64) | 5,145 | 223,639 |
| `2e0b2c37` | `annual_average_total` | [64, 128) | 2,175 | 189,344 |
| `2e0b2c37` | `annual_average_total` | [128, 256) | 762 | 133,125 |
| `2e0b2c37` | `annual_average_total` | [256, 512) | 323 | 112,614 |
| `2e0b2c37` | `annual_average_total` | [512, 1,024) | 75 | 53,836 |
| `2e0b2c37` | `annual_average_total` | [1,024, 2,048) | 20 | 25,681 |
| `2e0b2c37` | `annual_average_total` | [2,048, 4,096) | 3 | 7,988 |
| `2e0b2c37` | `forward_share` | [1, 2) | 40,723 | 40,723 |
| `2e0b2c37` | `forward_share` | [2, 4) | 37,916 | 90,757 |
| `2e0b2c37` | `forward_share` | [4, 8) | 28,849 | 148,994 |
| `2e0b2c37` | `forward_share` | [8, 16) | 17,949 | 191,737 |
| `2e0b2c37` | `forward_share` | [16, 32) | 9,876 | 214,500 |
| `2e0b2c37` | `forward_share` | [32, 64) | 5,145 | 223,639 |
| `2e0b2c37` | `forward_share` | [64, 128) | 2,175 | 189,344 |
| `2e0b2c37` | `forward_share` | [128, 256) | 762 | 133,125 |
| `2e0b2c37` | `forward_share` | [256, 512) | 323 | 112,614 |
| `2e0b2c37` | `forward_share` | [512, 1,024) | 75 | 53,836 |
| `2e0b2c37` | `forward_share` | [1,024, 2,048) | 20 | 25,681 |
| `2e0b2c37` | `forward_share` | [2,048, 4,096) | 3 | 7,988 |
| `3de1b026` | `annual_average_total` | [1, 2) | 962 | 962 |
| `3de1b026` | `annual_average_total` | [2, 4) | 1,125 | 2,703 |
| `3de1b026` | `annual_average_total` | [4, 8) | 935 | 4,806 |
| `3de1b026` | `annual_average_total` | [8, 16) | 615 | 6,470 |
| `3de1b026` | `annual_average_total` | [16, 32) | 250 | 5,426 |
| `3de1b026` | `annual_average_total` | [32, 64) | 112 | 4,927 |
| `3de1b026` | `annual_average_total` | [64, 128) | 31 | 2,671 |
| `3de1b026` | `annual_average_total` | [128, 256) | 15 | 2,554 |
| `3de1b026` | `annual_average_total` | [256, 512) | 1 | 495 |
| `3de1b026` | `forward_share` | [1, 2) | 962 | 962 |
| `3de1b026` | `forward_share` | [2, 4) | 1,125 | 2,703 |
| `3de1b026` | `forward_share` | [4, 8) | 935 | 4,806 |
| `3de1b026` | `forward_share` | [8, 16) | 615 | 6,470 |
| `3de1b026` | `forward_share` | [16, 32) | 250 | 5,426 |
| `3de1b026` | `forward_share` | [32, 64) | 112 | 4,927 |
| `3de1b026` | `forward_share` | [64, 128) | 31 | 2,671 |
| `3de1b026` | `forward_share` | [128, 256) | 15 | 2,554 |
| `3de1b026` | `forward_share` | [256, 512) | 1 | 495 |
| `406d98d5` | `annual_average_total` | [1, 2) | 303,683 | 303,683 |
| `406d98d5` | `annual_average_total` | [2, 4) | 247,141 | 586,317 |
| `406d98d5` | `annual_average_total` | [4, 8) | 163,590 | 841,845 |
| `406d98d5` | `annual_average_total` | [8, 16) | 99,969 | 1,068,356 |
| `406d98d5` | `annual_average_total` | [16, 32) | 54,423 | 1,176,424 |
| `406d98d5` | `annual_average_total` | [32, 64) | 22,342 | 953,440 |
| `406d98d5` | `annual_average_total` | [64, 128) | 6,469 | 556,605 |
| `406d98d5` | `annual_average_total` | [128, 256) | 1,977 | 333,441 |
| `406d98d5` | `annual_average_total` | [256, 512) | 612 | 208,599 |
| `406d98d5` | `annual_average_total` | [512, 1,024) | 130 | 87,751 |
| `406d98d5` | `annual_average_total` | [1,024, 2,048) | 20 | 27,152 |
| `406d98d5` | `annual_average_total` | [2,048, 4,096) | 2 | 4,400 |
| `406d98d5` | `forward_share` | [1, 2) | 303,683 | 303,683 |
| `406d98d5` | `forward_share` | [2, 4) | 247,141 | 586,317 |
| `406d98d5` | `forward_share` | [4, 8) | 163,590 | 841,845 |
| `406d98d5` | `forward_share` | [8, 16) | 99,969 | 1,068,356 |
| `406d98d5` | `forward_share` | [16, 32) | 54,423 | 1,176,424 |
| `406d98d5` | `forward_share` | [32, 64) | 22,342 | 953,440 |
| `406d98d5` | `forward_share` | [64, 128) | 6,469 | 556,605 |
| `406d98d5` | `forward_share` | [128, 256) | 1,977 | 333,441 |
| `406d98d5` | `forward_share` | [256, 512) | 612 | 208,599 |
| `406d98d5` | `forward_share` | [512, 1,024) | 130 | 87,751 |
| `406d98d5` | `forward_share` | [1,024, 2,048) | 20 | 27,152 |
| `406d98d5` | `forward_share` | [2,048, 4,096) | 2 | 4,400 |
| `40fc9397` | `annual_average_total` | [1, 2) | 281,978 | 281,978 |
| `40fc9397` | `annual_average_total` | [2, 4) | 210,596 | 498,629 |
| `40fc9397` | `annual_average_total` | [4, 8) | 132,478 | 678,082 |
| `40fc9397` | `annual_average_total` | [8, 16) | 75,394 | 803,391 |
| `40fc9397` | `annual_average_total` | [16, 32) | 38,169 | 822,179 |
| `40fc9397` | `annual_average_total` | [32, 64) | 13,537 | 574,877 |
| `40fc9397` | `annual_average_total` | [64, 128) | 4,035 | 349,290 |
| `40fc9397` | `annual_average_total` | [128, 256) | 1,182 | 202,318 |
| `40fc9397` | `annual_average_total` | [256, 512) | 381 | 129,319 |
| `40fc9397` | `annual_average_total` | [512, 1,024) | 82 | 52,696 |
| `40fc9397` | `annual_average_total` | [1,024, 2,048) | 10 | 13,572 |
| `40fc9397` | `annual_average_total` | [2,048, 4,096) | 1 | 2,215 |
| `40fc9397` | `forward_share` | [1, 2) | 281,978 | 281,978 |
| `40fc9397` | `forward_share` | [2, 4) | 210,596 | 498,629 |
| `40fc9397` | `forward_share` | [4, 8) | 132,478 | 678,082 |
| `40fc9397` | `forward_share` | [8, 16) | 75,394 | 803,391 |
| `40fc9397` | `forward_share` | [16, 32) | 38,169 | 822,179 |
| `40fc9397` | `forward_share` | [32, 64) | 13,537 | 574,877 |
| `40fc9397` | `forward_share` | [64, 128) | 4,035 | 349,290 |
| `40fc9397` | `forward_share` | [128, 256) | 1,182 | 202,318 |
| `40fc9397` | `forward_share` | [256, 512) | 381 | 129,319 |
| `40fc9397` | `forward_share` | [512, 1,024) | 82 | 52,696 |
| `40fc9397` | `forward_share` | [1,024, 2,048) | 10 | 13,572 |
| `40fc9397` | `forward_share` | [2,048, 4,096) | 1 | 2,215 |
| `57803b68` | `annual_average_total` | [1, 2) | 33,725 | 33,725 |
| `57803b68` | `annual_average_total` | [2, 4) | 28,981 | 69,091 |
| `57803b68` | `annual_average_total` | [4, 8) | 21,559 | 111,279 |
| `57803b68` | `annual_average_total` | [8, 16) | 14,592 | 157,456 |
| `57803b68` | `annual_average_total` | [16, 32) | 8,986 | 196,319 |
| `57803b68` | `annual_average_total` | [32, 64) | 4,817 | 213,125 |
| `57803b68` | `annual_average_total` | [64, 128) | 2,348 | 206,110 |
| `57803b68` | `annual_average_total` | [128, 256) | 979 | 171,318 |
| `57803b68` | `annual_average_total` | [256, 512) | 375 | 128,866 |
| `57803b68` | `annual_average_total` | [512, 1,024) | 107 | 71,674 |
| `57803b68` | `annual_average_total` | [1,024, 2,048) | 26 | 32,567 |
| `57803b68` | `annual_average_total` | [2,048, 4,096) | 2 | 4,654 |
| `57803b68` | `forward_share` | [1, 2) | 33,725 | 33,725 |
| `57803b68` | `forward_share` | [2, 4) | 28,981 | 69,091 |
| `57803b68` | `forward_share` | [4, 8) | 21,559 | 111,279 |
| `57803b68` | `forward_share` | [8, 16) | 14,592 | 157,456 |
| `57803b68` | `forward_share` | [16, 32) | 8,986 | 196,319 |
| `57803b68` | `forward_share` | [32, 64) | 4,817 | 213,125 |
| `57803b68` | `forward_share` | [64, 128) | 2,348 | 206,110 |
| `57803b68` | `forward_share` | [128, 256) | 979 | 171,318 |
| `57803b68` | `forward_share` | [256, 512) | 375 | 128,866 |
| `57803b68` | `forward_share` | [512, 1,024) | 107 | 71,674 |
| `57803b68` | `forward_share` | [1,024, 2,048) | 26 | 32,567 |
| `57803b68` | `forward_share` | [2,048, 4,096) | 2 | 4,654 |
| `59bc8c5a` | `annual_average_total` | [1, 2) | 89,279 | 89,279 |
| `59bc8c5a` | `annual_average_total` | [2, 4) | 70,752 | 168,187 |
| `59bc8c5a` | `annual_average_total` | [4, 8) | 47,939 | 246,727 |
| `59bc8c5a` | `annual_average_total` | [8, 16) | 29,309 | 313,407 |
| `59bc8c5a` | `annual_average_total` | [16, 32) | 16,086 | 348,146 |
| `59bc8c5a` | `annual_average_total` | [32, 64) | 6,874 | 297,082 |
| `59bc8c5a` | `annual_average_total` | [64, 128) | 2,658 | 230,197 |
| `59bc8c5a` | `annual_average_total` | [128, 256) | 866 | 149,564 |
| `59bc8c5a` | `annual_average_total` | [256, 512) | 261 | 88,713 |
| `59bc8c5a` | `annual_average_total` | [512, 1,024) | 57 | 38,221 |
| `59bc8c5a` | `annual_average_total` | [1,024, 2,048) | 10 | 13,572 |
| `59bc8c5a` | `annual_average_total` | [2,048, 4,096) | 1 | 2,215 |
| `59bc8c5a` | `forward_share` | [1, 2) | 89,279 | 89,279 |
| `59bc8c5a` | `forward_share` | [2, 4) | 70,752 | 168,187 |
| `59bc8c5a` | `forward_share` | [4, 8) | 47,939 | 246,727 |
| `59bc8c5a` | `forward_share` | [8, 16) | 29,309 | 313,407 |
| `59bc8c5a` | `forward_share` | [16, 32) | 16,086 | 348,146 |
| `59bc8c5a` | `forward_share` | [32, 64) | 6,874 | 297,082 |
| `59bc8c5a` | `forward_share` | [64, 128) | 2,658 | 230,197 |
| `59bc8c5a` | `forward_share` | [128, 256) | 866 | 149,564 |
| `59bc8c5a` | `forward_share` | [256, 512) | 261 | 88,713 |
| `59bc8c5a` | `forward_share` | [512, 1,024) | 57 | 38,221 |
| `59bc8c5a` | `forward_share` | [1,024, 2,048) | 10 | 13,572 |
| `59bc8c5a` | `forward_share` | [2,048, 4,096) | 1 | 2,215 |
| `60c853c1` | `annual_average_total` | [1, 2) | 268,524 | 268,524 |
| `60c853c1` | `annual_average_total` | [2, 4) | 185,930 | 438,044 |
| `60c853c1` | `annual_average_total` | [4, 8) | 111,120 | 566,887 |
| `60c853c1` | `annual_average_total` | [8, 16) | 59,368 | 629,973 |
| `60c853c1` | `annual_average_total` | [16, 32) | 26,549 | 565,333 |
| `60c853c1` | `annual_average_total` | [32, 64) | 7,986 | 337,767 |
| `60c853c1` | `annual_average_total` | [64, 128) | 2,439 | 207,538 |
| `60c853c1` | `annual_average_total` | [128, 256) | 709 | 122,655 |
| `60c853c1` | `annual_average_total` | [256, 512) | 197 | 68,212 |
| `60c853c1` | `annual_average_total` | [512, 1,024) | 23 | 16,060 |
| `60c853c1` | `annual_average_total` | [1,024, 2,048) | 4 | 4,981 |
| `60c853c1` | `forward_share` | [1, 2) | 268,524 | 268,524 |
| `60c853c1` | `forward_share` | [2, 4) | 185,930 | 438,044 |
| `60c853c1` | `forward_share` | [4, 8) | 111,120 | 566,887 |
| `60c853c1` | `forward_share` | [8, 16) | 59,368 | 629,973 |
| `60c853c1` | `forward_share` | [16, 32) | 26,549 | 565,333 |
| `60c853c1` | `forward_share` | [32, 64) | 7,986 | 337,767 |
| `60c853c1` | `forward_share` | [64, 128) | 2,439 | 207,538 |
| `60c853c1` | `forward_share` | [128, 256) | 709 | 122,655 |
| `60c853c1` | `forward_share` | [256, 512) | 197 | 68,212 |
| `60c853c1` | `forward_share` | [512, 1,024) | 23 | 16,060 |
| `60c853c1` | `forward_share` | [1,024, 2,048) | 4 | 4,981 |
| `62dc8d65` | `annual_average_total` | [1, 2) | 40,841 | 40,841 |
| `62dc8d65` | `annual_average_total` | [2, 4) | 40,712 | 97,891 |
| `62dc8d65` | `annual_average_total` | [4, 8) | 33,686 | 174,764 |
| `62dc8d65` | `annual_average_total` | [8, 16) | 22,051 | 236,051 |
| `62dc8d65` | `annual_average_total` | [16, 32) | 12,203 | 265,620 |
| `62dc8d65` | `annual_average_total` | [32, 64) | 6,648 | 293,923 |
| `62dc8d65` | `annual_average_total` | [64, 128) | 3,358 | 293,021 |
| `62dc8d65` | `annual_average_total` | [128, 256) | 1,260 | 217,898 |
| `62dc8d65` | `annual_average_total` | [256, 512) | 530 | 186,100 |
| `62dc8d65` | `annual_average_total` | [512, 1,024) | 145 | 100,050 |
| `62dc8d65` | `annual_average_total` | [1,024, 2,048) | 39 | 52,092 |
| `62dc8d65` | `annual_average_total` | [2,048, 4,096) | 5 | 16,173 |
| `62dc8d65` | `forward_share` | [1, 2) | 40,841 | 40,841 |
| `62dc8d65` | `forward_share` | [2, 4) | 40,712 | 97,891 |
| `62dc8d65` | `forward_share` | [4, 8) | 33,686 | 174,764 |
| `62dc8d65` | `forward_share` | [8, 16) | 22,051 | 236,051 |
| `62dc8d65` | `forward_share` | [16, 32) | 12,203 | 265,620 |
| `62dc8d65` | `forward_share` | [32, 64) | 6,648 | 293,923 |
| `62dc8d65` | `forward_share` | [64, 128) | 3,358 | 293,021 |
| `62dc8d65` | `forward_share` | [128, 256) | 1,260 | 217,898 |
| `62dc8d65` | `forward_share` | [256, 512) | 530 | 186,100 |
| `62dc8d65` | `forward_share` | [512, 1,024) | 145 | 100,050 |
| `62dc8d65` | `forward_share` | [1,024, 2,048) | 39 | 52,092 |
| `62dc8d65` | `forward_share` | [2,048, 4,096) | 5 | 16,173 |
| `68b87ba1` | `annual_average_total` | [1, 2) | 61,038 | 61,038 |
| `68b87ba1` | `annual_average_total` | [2, 4) | 45,181 | 106,880 |
| `68b87ba1` | `annual_average_total` | [4, 8) | 29,550 | 151,730 |
| `68b87ba1` | `annual_average_total` | [8, 16) | 16,658 | 176,668 |
| `68b87ba1` | `annual_average_total` | [16, 32) | 7,783 | 166,741 |
| `68b87ba1` | `annual_average_total` | [32, 64) | 2,943 | 126,892 |
| `68b87ba1` | `annual_average_total` | [64, 128) | 1,066 | 91,464 |
| `68b87ba1` | `annual_average_total` | [128, 256) | 326 | 56,449 |
| `68b87ba1` | `annual_average_total` | [256, 512) | 81 | 27,767 |
| `68b87ba1` | `annual_average_total` | [512, 1,024) | 11 | 7,729 |
| `68b87ba1` | `annual_average_total` | [1,024, 2,048) | 3 | 3,870 |
| `68b87ba1` | `forward_share` | [1, 2) | 61,038 | 61,038 |
| `68b87ba1` | `forward_share` | [2, 4) | 45,181 | 106,880 |
| `68b87ba1` | `forward_share` | [4, 8) | 29,550 | 151,730 |
| `68b87ba1` | `forward_share` | [8, 16) | 16,658 | 176,668 |
| `68b87ba1` | `forward_share` | [16, 32) | 7,783 | 166,741 |
| `68b87ba1` | `forward_share` | [32, 64) | 2,943 | 126,892 |
| `68b87ba1` | `forward_share` | [64, 128) | 1,066 | 91,464 |
| `68b87ba1` | `forward_share` | [128, 256) | 326 | 56,449 |
| `68b87ba1` | `forward_share` | [256, 512) | 81 | 27,767 |
| `68b87ba1` | `forward_share` | [512, 1,024) | 11 | 7,729 |
| `68b87ba1` | `forward_share` | [1,024, 2,048) | 3 | 3,870 |
| `7c132924` | `annual_average_total` | [1, 2) | 130,215 | 130,215 |
| `7c132924` | `annual_average_total` | [2, 4) | 115,592 | 276,787 |
| `7c132924` | `annual_average_total` | [4, 8) | 82,727 | 426,155 |
| `7c132924` | `annual_average_total` | [8, 16) | 49,280 | 524,249 |
| `7c132924` | `annual_average_total` | [16, 32) | 24,488 | 528,897 |
| `7c132924` | `annual_average_total` | [32, 64) | 12,023 | 517,382 |
| `7c132924` | `annual_average_total` | [64, 128) | 4,086 | 350,007 |
| `7c132924` | `annual_average_total` | [128, 256) | 1,128 | 195,426 |
| `7c132924` | `annual_average_total` | [256, 512) | 470 | 160,824 |
| `7c132924` | `annual_average_total` | [512, 1,024) | 88 | 64,803 |
| `7c132924` | `annual_average_total` | [1,024, 2,048) | 36 | 43,241 |
| `7c132924` | `annual_average_total` | [2,048, 4,096) | 3 | 7,988 |
| `7c132924` | `forward_share` | [1, 2) | 130,215 | 130,215 |
| `7c132924` | `forward_share` | [2, 4) | 115,592 | 276,787 |
| `7c132924` | `forward_share` | [4, 8) | 82,727 | 426,155 |
| `7c132924` | `forward_share` | [8, 16) | 49,280 | 524,249 |
| `7c132924` | `forward_share` | [16, 32) | 24,488 | 528,897 |
| `7c132924` | `forward_share` | [32, 64) | 12,023 | 517,382 |
| `7c132924` | `forward_share` | [64, 128) | 4,086 | 350,007 |
| `7c132924` | `forward_share` | [128, 256) | 1,128 | 195,426 |
| `7c132924` | `forward_share` | [256, 512) | 470 | 160,824 |
| `7c132924` | `forward_share` | [512, 1,024) | 88 | 64,803 |
| `7c132924` | `forward_share` | [1,024, 2,048) | 36 | 43,241 |
| `7c132924` | `forward_share` | [2,048, 4,096) | 3 | 7,988 |
| `7c7240c1` | `annual_average_total` | [1, 2) | 40,666 | 40,666 |
| `7c7240c1` | `annual_average_total` | [2, 4) | 40,214 | 96,719 |
| `7c7240c1` | `annual_average_total` | [4, 8) | 33,580 | 174,500 |
| `7c7240c1` | `annual_average_total` | [8, 16) | 22,559 | 241,429 |
| `7c7240c1` | `annual_average_total` | [16, 32) | 12,799 | 279,219 |
| `7c7240c1` | `annual_average_total` | [32, 64) | 6,788 | 299,780 |
| `7c7240c1` | `annual_average_total` | [64, 128) | 3,198 | 279,096 |
| `7c7240c1` | `annual_average_total` | [128, 256) | 1,280 | 220,597 |
| `7c7240c1` | `annual_average_total` | [256, 512) | 466 | 163,626 |
| `7c7240c1` | `annual_average_total` | [512, 1,024) | 162 | 106,740 |
| `7c7240c1` | `annual_average_total` | [1,024, 2,048) | 46 | 61,983 |
| `7c7240c1` | `annual_average_total` | [2,048, 4,096) | 6 | 15,958 |
| `7c7240c1` | `annual_average_total` | [4,096, 8,192) | 1 | 4,997 |
| `7c7240c1` | `forward_share` | [1, 2) | 40,666 | 40,666 |
| `7c7240c1` | `forward_share` | [2, 4) | 40,214 | 96,719 |
| `7c7240c1` | `forward_share` | [4, 8) | 33,580 | 174,500 |
| `7c7240c1` | `forward_share` | [8, 16) | 22,559 | 241,429 |
| `7c7240c1` | `forward_share` | [16, 32) | 12,799 | 279,219 |
| `7c7240c1` | `forward_share` | [32, 64) | 6,788 | 299,780 |
| `7c7240c1` | `forward_share` | [64, 128) | 3,198 | 279,096 |
| `7c7240c1` | `forward_share` | [128, 256) | 1,280 | 220,597 |
| `7c7240c1` | `forward_share` | [256, 512) | 466 | 163,626 |
| `7c7240c1` | `forward_share` | [512, 1,024) | 162 | 106,740 |
| `7c7240c1` | `forward_share` | [1,024, 2,048) | 46 | 61,983 |
| `7c7240c1` | `forward_share` | [2,048, 4,096) | 6 | 15,958 |
| `7c7240c1` | `forward_share` | [4,096, 8,192) | 1 | 4,997 |
| `808375a8` | `annual_average_total` | [1, 2) | 132,748 | 132,748 |
| `808375a8` | `annual_average_total` | [2, 4) | 126,103 | 302,135 |
| `808375a8` | `annual_average_total` | [4, 8) | 99,673 | 516,060 |
| `808375a8` | `annual_average_total` | [8, 16) | 62,992 | 671,306 |
| `808375a8` | `annual_average_total` | [16, 32) | 32,044 | 690,301 |
| `808375a8` | `annual_average_total` | [32, 64) | 16,131 | 710,807 |
| `808375a8` | `annual_average_total` | [64, 128) | 6,496 | 559,798 |
| `808375a8` | `annual_average_total` | [128, 256) | 2,014 | 341,371 |
| `808375a8` | `annual_average_total` | [256, 512) | 680 | 242,064 |
| `808375a8` | `annual_average_total` | [512, 1,024) | 187 | 121,637 |
| `808375a8` | `annual_average_total` | [1,024, 2,048) | 73 | 99,364 |
| `808375a8` | `annual_average_total` | [2,048, 4,096) | 6 | 15,958 |
| `808375a8` | `annual_average_total` | [4,096, 8,192) | 1 | 4,997 |
| `808375a8` | `forward_share` | [1, 2) | 132,748 | 132,748 |
| `808375a8` | `forward_share` | [2, 4) | 126,103 | 302,135 |
| `808375a8` | `forward_share` | [4, 8) | 99,673 | 516,060 |
| `808375a8` | `forward_share` | [8, 16) | 62,992 | 671,306 |
| `808375a8` | `forward_share` | [16, 32) | 32,044 | 690,301 |
| `808375a8` | `forward_share` | [32, 64) | 16,131 | 710,807 |
| `808375a8` | `forward_share` | [64, 128) | 6,496 | 559,798 |
| `808375a8` | `forward_share` | [128, 256) | 2,014 | 341,371 |
| `808375a8` | `forward_share` | [256, 512) | 680 | 242,064 |
| `808375a8` | `forward_share` | [512, 1,024) | 187 | 121,637 |
| `808375a8` | `forward_share` | [1,024, 2,048) | 73 | 99,364 |
| `808375a8` | `forward_share` | [2,048, 4,096) | 6 | 15,958 |
| `808375a8` | `forward_share` | [4,096, 8,192) | 1 | 4,997 |
| `81caaebe` | `annual_average_total` | [1, 2) | 1,101 | 1,101 |
| `81caaebe` | `annual_average_total` | [2, 4) | 1,033 | 2,450 |
| `81caaebe` | `annual_average_total` | [4, 8) | 624 | 3,117 |
| `81caaebe` | `annual_average_total` | [8, 16) | 221 | 2,243 |
| `81caaebe` | `annual_average_total` | [16, 32) | 113 | 2,332 |
| `81caaebe` | `annual_average_total` | [32, 64) | 33 | 1,369 |
| `81caaebe` | `annual_average_total` | [64, 128) | 14 | 1,158 |
| `81caaebe` | `annual_average_total` | [128, 256) | 1 | 162 |
| `81caaebe` | `forward_share` | [1, 2) | 1,101 | 1,101 |
| `81caaebe` | `forward_share` | [2, 4) | 1,033 | 2,450 |
| `81caaebe` | `forward_share` | [4, 8) | 624 | 3,117 |
| `81caaebe` | `forward_share` | [8, 16) | 221 | 2,243 |
| `81caaebe` | `forward_share` | [16, 32) | 113 | 2,332 |
| `81caaebe` | `forward_share` | [32, 64) | 33 | 1,369 |
| `81caaebe` | `forward_share` | [64, 128) | 14 | 1,158 |
| `81caaebe` | `forward_share` | [128, 256) | 1 | 162 |
| `84e8e357` | `annual_average_total` | [1, 2) | 130,793 | 130,793 |
| `84e8e357` | `annual_average_total` | [2, 4) | 134,222 | 322,634 |
| `84e8e357` | `annual_average_total` | [4, 8) | 115,013 | 599,686 |
| `84e8e357` | `annual_average_total` | [8, 16) | 78,815 | 844,416 |
| `84e8e357` | `annual_average_total` | [16, 32) | 40,530 | 873,028 |
| `84e8e357` | `annual_average_total` | [32, 64) | 19,709 | 866,942 |
| `84e8e357` | `annual_average_total` | [64, 128) | 11,027 | 973,264 |
| `84e8e357` | `annual_average_total` | [128, 256) | 4,099 | 698,257 |
| `84e8e357` | `annual_average_total` | [256, 512) | 1,099 | 386,952 |
| `84e8e357` | `annual_average_total` | [512, 1,024) | 366 | 243,258 |
| `84e8e357` | `annual_average_total` | [1,024, 2,048) | 101 | 144,086 |
| `84e8e357` | `annual_average_total` | [2,048, 4,096) | 21 | 49,164 |
| `84e8e357` | `annual_average_total` | [4,096, 8,192) | 3 | 15,533 |
| `84e8e357` | `forward_share` | [1, 2) | 130,793 | 130,793 |
| `84e8e357` | `forward_share` | [2, 4) | 134,222 | 322,634 |
| `84e8e357` | `forward_share` | [4, 8) | 115,013 | 599,686 |
| `84e8e357` | `forward_share` | [8, 16) | 78,815 | 844,416 |
| `84e8e357` | `forward_share` | [16, 32) | 40,530 | 873,028 |
| `84e8e357` | `forward_share` | [32, 64) | 19,709 | 866,942 |
| `84e8e357` | `forward_share` | [64, 128) | 11,027 | 973,264 |
| `84e8e357` | `forward_share` | [128, 256) | 4,099 | 698,257 |
| `84e8e357` | `forward_share` | [256, 512) | 1,099 | 386,952 |
| `84e8e357` | `forward_share` | [512, 1,024) | 366 | 243,258 |
| `84e8e357` | `forward_share` | [1,024, 2,048) | 101 | 144,086 |
| `84e8e357` | `forward_share` | [2,048, 4,096) | 21 | 49,164 |
| `84e8e357` | `forward_share` | [4,096, 8,192) | 3 | 15,533 |
| `878a0c6d` | `annual_average_total` | [1, 2) | 13,025 | 13,025 |
| `878a0c6d` | `annual_average_total` | [2, 4) | 14,987 | 36,177 |
| `878a0c6d` | `annual_average_total` | [4, 8) | 14,512 | 76,086 |
| `878a0c6d` | `annual_average_total` | [8, 16) | 12,006 | 130,664 |
| `878a0c6d` | `annual_average_total` | [16, 32) | 8,286 | 182,718 |
| `878a0c6d` | `annual_average_total` | [32, 64) | 5,070 | 224,238 |
| `878a0c6d` | `annual_average_total` | [64, 128) | 2,860 | 255,029 |
| `878a0c6d` | `annual_average_total` | [128, 256) | 1,542 | 272,347 |
| `878a0c6d` | `annual_average_total` | [256, 512) | 749 | 260,687 |
| `878a0c6d` | `annual_average_total` | [512, 1,024) | 275 | 192,160 |
| `878a0c6d` | `annual_average_total` | [1,024, 2,048) | 107 | 143,513 |
| `878a0c6d` | `annual_average_total` | [2,048, 4,096) | 33 | 89,061 |
| `878a0c6d` | `annual_average_total` | [4,096, 8,192) | 6 | 31,329 |
| `878a0c6d` | `annual_average_total` | [8,192, 16,384) | 1 | 9,584 |
| `878a0c6d` | `forward_share` | [1, 2) | 13,025 | 13,025 |
| `878a0c6d` | `forward_share` | [2, 4) | 14,987 | 36,177 |
| `878a0c6d` | `forward_share` | [4, 8) | 14,512 | 76,086 |
| `878a0c6d` | `forward_share` | [8, 16) | 12,006 | 130,664 |
| `878a0c6d` | `forward_share` | [16, 32) | 8,286 | 182,718 |
| `878a0c6d` | `forward_share` | [32, 64) | 5,070 | 224,238 |
| `878a0c6d` | `forward_share` | [64, 128) | 2,860 | 255,029 |
| `878a0c6d` | `forward_share` | [128, 256) | 1,542 | 272,347 |
| `878a0c6d` | `forward_share` | [256, 512) | 749 | 260,687 |
| `878a0c6d` | `forward_share` | [512, 1,024) | 275 | 192,160 |
| `878a0c6d` | `forward_share` | [1,024, 2,048) | 107 | 143,513 |
| `878a0c6d` | `forward_share` | [2,048, 4,096) | 33 | 89,061 |
| `878a0c6d` | `forward_share` | [4,096, 8,192) | 6 | 31,329 |
| `878a0c6d` | `forward_share` | [8,192, 16,384) | 1 | 9,584 |
| `992f2e99` | `annual_average_total` | [1, 2) | 296,346 | 296,346 |
| `992f2e99` | `annual_average_total` | [2, 4) | 224,191 | 530,778 |
| `992f2e99` | `annual_average_total` | [4, 8) | 142,207 | 730,630 |
| `992f2e99` | `annual_average_total` | [8, 16) | 82,333 | 875,870 |
| `992f2e99` | `annual_average_total` | [16, 32) | 40,974 | 882,048 |
| `992f2e99` | `annual_average_total` | [32, 64) | 14,133 | 602,674 |
| `992f2e99` | `annual_average_total` | [64, 128) | 4,100 | 353,081 |
| `992f2e99` | `annual_average_total` | [128, 256) | 1,130 | 196,694 |
| `992f2e99` | `annual_average_total` | [256, 512) | 315 | 107,180 |
| `992f2e99` | `annual_average_total` | [512, 1,024) | 55 | 37,885 |
| `992f2e99` | `annual_average_total` | [1,024, 2,048) | 9 | 11,397 |
| `992f2e99` | `forward_share` | [1, 2) | 296,346 | 296,346 |
| `992f2e99` | `forward_share` | [2, 4) | 224,191 | 530,778 |
| `992f2e99` | `forward_share` | [4, 8) | 142,207 | 730,630 |
| `992f2e99` | `forward_share` | [8, 16) | 82,333 | 875,870 |
| `992f2e99` | `forward_share` | [16, 32) | 40,974 | 882,048 |
| `992f2e99` | `forward_share` | [32, 64) | 14,133 | 602,674 |
| `992f2e99` | `forward_share` | [64, 128) | 4,100 | 353,081 |
| `992f2e99` | `forward_share` | [128, 256) | 1,130 | 196,694 |
| `992f2e99` | `forward_share` | [256, 512) | 315 | 107,180 |
| `992f2e99` | `forward_share` | [512, 1,024) | 55 | 37,885 |
| `992f2e99` | `forward_share` | [1,024, 2,048) | 9 | 11,397 |
| `9a678be6` | `annual_average_total` | [1, 2) | 1,046 | 1,046 |
| `9a678be6` | `annual_average_total` | [2, 4) | 1,170 | 2,801 |
| `9a678be6` | `annual_average_total` | [4, 8) | 777 | 3,963 |
| `9a678be6` | `annual_average_total` | [8, 16) | 363 | 3,764 |
| `9a678be6` | `annual_average_total` | [16, 32) | 155 | 3,418 |
| `9a678be6` | `annual_average_total` | [32, 64) | 58 | 2,468 |
| `9a678be6` | `annual_average_total` | [64, 128) | 19 | 1,657 |
| `9a678be6` | `annual_average_total` | [128, 256) | 6 | 947 |
| `9a678be6` | `forward_share` | [1, 2) | 1,046 | 1,046 |
| `9a678be6` | `forward_share` | [2, 4) | 1,170 | 2,801 |
| `9a678be6` | `forward_share` | [4, 8) | 777 | 3,963 |
| `9a678be6` | `forward_share` | [8, 16) | 363 | 3,764 |
| `9a678be6` | `forward_share` | [16, 32) | 155 | 3,418 |
| `9a678be6` | `forward_share` | [32, 64) | 58 | 2,468 |
| `9a678be6` | `forward_share` | [64, 128) | 19 | 1,657 |
| `9a678be6` | `forward_share` | [128, 256) | 6 | 947 |
| `9fd97973` | `annual_average_total` | [1, 2) | 12,705 | 12,705 |
| `9fd97973` | `annual_average_total` | [2, 4) | 14,705 | 35,725 |
| `9fd97973` | `annual_average_total` | [4, 8) | 14,257 | 74,916 |
| `9fd97973` | `annual_average_total` | [8, 16) | 11,882 | 129,501 |
| `9fd97973` | `annual_average_total` | [16, 32) | 8,412 | 185,097 |
| `9fd97973` | `annual_average_total` | [32, 64) | 5,219 | 230,753 |
| `9fd97973` | `annual_average_total` | [64, 128) | 2,852 | 253,119 |
| `9fd97973` | `annual_average_total` | [128, 256) | 1,569 | 277,052 |
| `9fd97973` | `annual_average_total` | [256, 512) | 735 | 260,873 |
| `9fd97973` | `annual_average_total` | [512, 1,024) | 276 | 192,909 |
| `9fd97973` | `annual_average_total` | [1,024, 2,048) | 113 | 155,256 |
| `9fd97973` | `annual_average_total` | [2,048, 4,096) | 34 | 93,647 |
| `9fd97973` | `annual_average_total` | [4,096, 8,192) | 6 | 36,614 |
| `9fd97973` | `forward_share` | [1, 2) | 12,705 | 12,705 |
| `9fd97973` | `forward_share` | [2, 4) | 14,705 | 35,725 |
| `9fd97973` | `forward_share` | [4, 8) | 14,257 | 74,916 |
| `9fd97973` | `forward_share` | [8, 16) | 11,882 | 129,501 |
| `9fd97973` | `forward_share` | [16, 32) | 8,412 | 185,097 |
| `9fd97973` | `forward_share` | [32, 64) | 5,219 | 230,753 |
| `9fd97973` | `forward_share` | [64, 128) | 2,852 | 253,119 |
| `9fd97973` | `forward_share` | [128, 256) | 1,569 | 277,052 |
| `9fd97973` | `forward_share` | [256, 512) | 735 | 260,873 |
| `9fd97973` | `forward_share` | [512, 1,024) | 276 | 192,909 |
| `9fd97973` | `forward_share` | [1,024, 2,048) | 113 | 155,256 |
| `9fd97973` | `forward_share` | [2,048, 4,096) | 34 | 93,647 |
| `9fd97973` | `forward_share` | [4,096, 8,192) | 6 | 36,614 |
| `a01d7aeb` | `annual_average_total` | [1, 2) | 32,737 | 32,737 |
| `a01d7aeb` | `annual_average_total` | [2, 4) | 30,563 | 73,192 |
| `a01d7aeb` | `annual_average_total` | [4, 8) | 23,992 | 124,598 |
| `a01d7aeb` | `annual_average_total` | [8, 16) | 17,049 | 184,411 |
| `a01d7aeb` | `annual_average_total` | [16, 32) | 11,117 | 244,274 |
| `a01d7aeb` | `annual_average_total` | [32, 64) | 6,297 | 278,108 |
| `a01d7aeb` | `annual_average_total` | [64, 128) | 3,341 | 294,782 |
| `a01d7aeb` | `annual_average_total` | [128, 256) | 1,452 | 253,723 |
| `a01d7aeb` | `annual_average_total` | [256, 512) | 630 | 220,612 |
| `a01d7aeb` | `annual_average_total` | [512, 1,024) | 194 | 136,980 |
| `a01d7aeb` | `annual_average_total` | [1,024, 2,048) | 54 | 74,354 |
| `a01d7aeb` | `annual_average_total` | [2,048, 4,096) | 8 | 20,396 |
| `a01d7aeb` | `forward_share` | [1, 2) | 32,737 | 32,737 |
| `a01d7aeb` | `forward_share` | [2, 4) | 30,563 | 73,192 |
| `a01d7aeb` | `forward_share` | [4, 8) | 23,992 | 124,598 |
| `a01d7aeb` | `forward_share` | [8, 16) | 17,049 | 184,411 |
| `a01d7aeb` | `forward_share` | [16, 32) | 11,117 | 244,274 |
| `a01d7aeb` | `forward_share` | [32, 64) | 6,297 | 278,108 |
| `a01d7aeb` | `forward_share` | [64, 128) | 3,341 | 294,782 |
| `a01d7aeb` | `forward_share` | [128, 256) | 1,452 | 253,723 |
| `a01d7aeb` | `forward_share` | [256, 512) | 630 | 220,612 |
| `a01d7aeb` | `forward_share` | [512, 1,024) | 194 | 136,980 |
| `a01d7aeb` | `forward_share` | [1,024, 2,048) | 54 | 74,354 |
| `a01d7aeb` | `forward_share` | [2,048, 4,096) | 8 | 20,396 |
| `a5394408` | `annual_average_total` | [1, 2) | 33,771 | 33,771 |
| `a5394408` | `annual_average_total` | [2, 4) | 32,259 | 77,368 |
| `a5394408` | `annual_average_total` | [4, 8) | 25,662 | 133,066 |
| `a5394408` | `annual_average_total` | [8, 16) | 17,800 | 192,305 |
| `a5394408` | `annual_average_total` | [16, 32) | 11,864 | 259,978 |
| `a5394408` | `annual_average_total` | [32, 64) | 6,532 | 287,742 |
| `a5394408` | `annual_average_total` | [64, 128) | 3,356 | 294,854 |
| `a5394408` | `annual_average_total` | [128, 256) | 1,394 | 244,136 |
| `a5394408` | `annual_average_total` | [256, 512) | 561 | 194,558 |
| `a5394408` | `annual_average_total` | [512, 1,024) | 175 | 116,840 |
| `a5394408` | `annual_average_total` | [1,024, 2,048) | 52 | 68,693 |
| `a5394408` | `annual_average_total` | [2,048, 4,096) | 5 | 13,307 |
| `a5394408` | `forward_share` | [1, 2) | 33,771 | 33,771 |
| `a5394408` | `forward_share` | [2, 4) | 32,259 | 77,368 |
| `a5394408` | `forward_share` | [4, 8) | 25,662 | 133,066 |
| `a5394408` | `forward_share` | [8, 16) | 17,800 | 192,305 |
| `a5394408` | `forward_share` | [16, 32) | 11,864 | 259,978 |
| `a5394408` | `forward_share` | [32, 64) | 6,532 | 287,742 |
| `a5394408` | `forward_share` | [64, 128) | 3,356 | 294,854 |
| `a5394408` | `forward_share` | [128, 256) | 1,394 | 244,136 |
| `a5394408` | `forward_share` | [256, 512) | 561 | 194,558 |
| `a5394408` | `forward_share` | [512, 1,024) | 175 | 116,840 |
| `a5394408` | `forward_share` | [1,024, 2,048) | 52 | 68,693 |
| `a5394408` | `forward_share` | [2,048, 4,096) | 5 | 13,307 |
| `a59666bd` | `annual_average_total` | [1, 2) | 32,152 | 32,152 |
| `a59666bd` | `annual_average_total` | [2, 4) | 32,871 | 78,985 |
| `a59666bd` | `annual_average_total` | [4, 8) | 28,030 | 146,167 |
| `a59666bd` | `annual_average_total` | [8, 16) | 20,240 | 219,043 |
| `a59666bd` | `annual_average_total` | [16, 32) | 14,078 | 310,488 |
| `a59666bd` | `annual_average_total` | [32, 64) | 8,380 | 369,567 |
| `a59666bd` | `annual_average_total` | [64, 128) | 4,499 | 397,819 |
| `a59666bd` | `annual_average_total` | [128, 256) | 2,043 | 358,070 |
| `a59666bd` | `annual_average_total` | [256, 512) | 863 | 305,855 |
| `a59666bd` | `annual_average_total` | [512, 1,024) | 297 | 203,427 |
| `a59666bd` | `annual_average_total` | [1,024, 2,048) | 90 | 122,542 |
| `a59666bd` | `annual_average_total` | [2,048, 4,096) | 22 | 55,336 |
| `a59666bd` | `annual_average_total` | [4,096, 8,192) | 1 | 4,660 |
| `a59666bd` | `forward_share` | [1, 2) | 32,152 | 32,152 |
| `a59666bd` | `forward_share` | [2, 4) | 32,871 | 78,985 |
| `a59666bd` | `forward_share` | [4, 8) | 28,030 | 146,167 |
| `a59666bd` | `forward_share` | [8, 16) | 20,240 | 219,043 |
| `a59666bd` | `forward_share` | [16, 32) | 14,078 | 310,488 |
| `a59666bd` | `forward_share` | [32, 64) | 8,380 | 369,567 |
| `a59666bd` | `forward_share` | [64, 128) | 4,499 | 397,819 |
| `a59666bd` | `forward_share` | [128, 256) | 2,043 | 358,070 |
| `a59666bd` | `forward_share` | [256, 512) | 863 | 305,855 |
| `a59666bd` | `forward_share` | [512, 1,024) | 297 | 203,427 |
| `a59666bd` | `forward_share` | [1,024, 2,048) | 90 | 122,542 |
| `a59666bd` | `forward_share` | [2,048, 4,096) | 22 | 55,336 |
| `a59666bd` | `forward_share` | [4,096, 8,192) | 1 | 4,660 |
| `ae8af693` | `annual_average_total` | [1, 2) | 93,452 | 93,452 |
| `ae8af693` | `annual_average_total` | [2, 4) | 74,647 | 177,298 |
| `ae8af693` | `annual_average_total` | [4, 8) | 50,745 | 261,584 |
| `ae8af693` | `annual_average_total` | [8, 16) | 30,863 | 329,532 |
| `ae8af693` | `annual_average_total` | [16, 32) | 16,527 | 357,043 |
| `ae8af693` | `annual_average_total` | [32, 64) | 6,763 | 292,546 |
| `ae8af693` | `annual_average_total` | [64, 128) | 2,452 | 212,201 |
| `ae8af693` | `annual_average_total` | [128, 256) | 797 | 136,637 |
| `ae8af693` | `annual_average_total` | [256, 512) | 213 | 71,066 |
| `ae8af693` | `annual_average_total` | [512, 1,024) | 46 | 31,668 |
| `ae8af693` | `annual_average_total` | [1,024, 2,048) | 9 | 11,397 |
| `ae8af693` | `forward_share` | [1, 2) | 93,452 | 93,452 |
| `ae8af693` | `forward_share` | [2, 4) | 74,647 | 177,298 |
| `ae8af693` | `forward_share` | [4, 8) | 50,745 | 261,584 |
| `ae8af693` | `forward_share` | [8, 16) | 30,863 | 329,532 |
| `ae8af693` | `forward_share` | [16, 32) | 16,527 | 357,043 |
| `ae8af693` | `forward_share` | [32, 64) | 6,763 | 292,546 |
| `ae8af693` | `forward_share` | [64, 128) | 2,452 | 212,201 |
| `ae8af693` | `forward_share` | [128, 256) | 797 | 136,637 |
| `ae8af693` | `forward_share` | [256, 512) | 213 | 71,066 |
| `ae8af693` | `forward_share` | [512, 1,024) | 46 | 31,668 |
| `ae8af693` | `forward_share` | [1,024, 2,048) | 9 | 11,397 |
| `b1f18161` | `annual_average_total` | [1, 2) | 62,587 | 62,587 |
| `b1f18161` | `annual_average_total` | [2, 4) | 49,879 | 118,554 |
| `b1f18161` | `annual_average_total` | [4, 8) | 34,233 | 176,554 |
| `b1f18161` | `annual_average_total` | [8, 16) | 21,328 | 227,633 |
| `b1f18161` | `annual_average_total` | [16, 32) | 10,957 | 236,268 |
| `b1f18161` | `annual_average_total` | [32, 64) | 4,498 | 194,236 |
| `b1f18161` | `annual_average_total` | [64, 128) | 1,755 | 151,897 |
| `b1f18161` | `annual_average_total` | [128, 256) | 557 | 95,628 |
| `b1f18161` | `annual_average_total` | [256, 512) | 172 | 58,938 |
| `b1f18161` | `annual_average_total` | [512, 1,024) | 32 | 21,786 |
| `b1f18161` | `annual_average_total` | [1,024, 2,048) | 5 | 6,494 |
| `b1f18161` | `annual_average_total` | [2,048, 4,096) | 1 | 2,215 |
| `b1f18161` | `forward_share` | [1, 2) | 62,587 | 62,587 |
| `b1f18161` | `forward_share` | [2, 4) | 49,879 | 118,554 |
| `b1f18161` | `forward_share` | [4, 8) | 34,233 | 176,554 |
| `b1f18161` | `forward_share` | [8, 16) | 21,328 | 227,633 |
| `b1f18161` | `forward_share` | [16, 32) | 10,957 | 236,268 |
| `b1f18161` | `forward_share` | [32, 64) | 4,498 | 194,236 |
| `b1f18161` | `forward_share` | [64, 128) | 1,755 | 151,897 |
| `b1f18161` | `forward_share` | [128, 256) | 557 | 95,628 |
| `b1f18161` | `forward_share` | [256, 512) | 172 | 58,938 |
| `b1f18161` | `forward_share` | [512, 1,024) | 32 | 21,786 |
| `b1f18161` | `forward_share` | [1,024, 2,048) | 5 | 6,494 |
| `b1f18161` | `forward_share` | [2,048, 4,096) | 1 | 2,215 |
| `b21127f2` | `annual_average_total` | [1, 2) | 11,979 | 11,979 |
| `b21127f2` | `annual_average_total` | [2, 4) | 14,591 | 35,443 |
| `b21127f2` | `annual_average_total` | [4, 8) | 15,221 | 80,078 |
| `b21127f2` | `annual_average_total` | [8, 16) | 13,228 | 144,554 |
| `b21127f2` | `annual_average_total` | [16, 32) | 9,911 | 218,251 |
| `b21127f2` | `annual_average_total` | [32, 64) | 6,350 | 282,255 |
| `b21127f2` | `annual_average_total` | [64, 128) | 3,552 | 317,084 |
| `b21127f2` | `annual_average_total` | [128, 256) | 2,068 | 367,199 |
| `b21127f2` | `annual_average_total` | [256, 512) | 1,032 | 366,776 |
| `b21127f2` | `annual_average_total` | [512, 1,024) | 413 | 286,619 |
| `b21127f2` | `annual_average_total` | [1,024, 2,048) | 174 | 239,973 |
| `b21127f2` | `annual_average_total` | [2,048, 4,096) | 57 | 161,597 |
| `b21127f2` | `annual_average_total` | [4,096, 8,192) | 11 | 61,478 |
| `b21127f2` | `annual_average_total` | [8,192, 16,384) | 3 | 30,825 |
| `b21127f2` | `forward_share` | [1, 2) | 11,979 | 11,979 |
| `b21127f2` | `forward_share` | [2, 4) | 14,591 | 35,443 |
| `b21127f2` | `forward_share` | [4, 8) | 15,221 | 80,078 |
| `b21127f2` | `forward_share` | [8, 16) | 13,228 | 144,554 |
| `b21127f2` | `forward_share` | [16, 32) | 9,911 | 218,251 |
| `b21127f2` | `forward_share` | [32, 64) | 6,350 | 282,255 |
| `b21127f2` | `forward_share` | [64, 128) | 3,552 | 317,084 |
| `b21127f2` | `forward_share` | [128, 256) | 2,068 | 367,199 |
| `b21127f2` | `forward_share` | [256, 512) | 1,032 | 366,776 |
| `b21127f2` | `forward_share` | [512, 1,024) | 413 | 286,619 |
| `b21127f2` | `forward_share` | [1,024, 2,048) | 174 | 239,973 |
| `b21127f2` | `forward_share` | [2,048, 4,096) | 57 | 161,597 |
| `b21127f2` | `forward_share` | [4,096, 8,192) | 11 | 61,478 |
| `b21127f2` | `forward_share` | [8,192, 16,384) | 3 | 30,825 |
| `b5e02fb1` | `annual_average_total` | [1, 2) | 1,060 | 1,060 |
| `b5e02fb1` | `annual_average_total` | [2, 4) | 1,097 | 2,624 |
| `b5e02fb1` | `annual_average_total` | [4, 8) | 822 | 4,223 |
| `b5e02fb1` | `annual_average_total` | [8, 16) | 446 | 4,619 |
| `b5e02fb1` | `annual_average_total` | [16, 32) | 183 | 3,960 |
| `b5e02fb1` | `annual_average_total` | [32, 64) | 69 | 3,042 |
| `b5e02fb1` | `annual_average_total` | [64, 128) | 20 | 1,816 |
| `b5e02fb1` | `annual_average_total` | [128, 256) | 6 | 883 |
| `b5e02fb1` | `annual_average_total` | [256, 512) | 1 | 352 |
| `b5e02fb1` | `forward_share` | [1, 2) | 1,060 | 1,060 |
| `b5e02fb1` | `forward_share` | [2, 4) | 1,097 | 2,624 |
| `b5e02fb1` | `forward_share` | [4, 8) | 822 | 4,223 |
| `b5e02fb1` | `forward_share` | [8, 16) | 446 | 4,619 |
| `b5e02fb1` | `forward_share` | [16, 32) | 183 | 3,960 |
| `b5e02fb1` | `forward_share` | [32, 64) | 69 | 3,042 |
| `b5e02fb1` | `forward_share` | [64, 128) | 20 | 1,816 |
| `b5e02fb1` | `forward_share` | [128, 256) | 6 | 883 |
| `b5e02fb1` | `forward_share` | [256, 512) | 1 | 352 |
| `e5397795` | `annual_average_total` | [1, 2) | 94,014 | 94,014 |
| `e5397795` | `annual_average_total` | [2, 4) | 80,612 | 192,231 |
| `e5397795` | `annual_average_total` | [4, 8) | 57,500 | 297,168 |
| `e5397795` | `annual_average_total` | [8, 16) | 37,331 | 400,529 |
| `e5397795` | `annual_average_total` | [16, 32) | 21,586 | 469,838 |
| `e5397795` | `annual_average_total` | [32, 64) | 9,862 | 427,237 |
| `e5397795` | `annual_average_total` | [64, 128) | 3,829 | 331,144 |
| `e5397795` | `annual_average_total` | [128, 256) | 1,338 | 229,704 |
| `e5397795` | `annual_average_total` | [256, 512) | 412 | 140,795 |
| `e5397795` | `annual_average_total` | [512, 1,024) | 91 | 62,022 |
| `e5397795` | `annual_average_total` | [1,024, 2,048) | 20 | 27,152 |
| `e5397795` | `annual_average_total` | [2,048, 4,096) | 2 | 4,400 |
| `e5397795` | `forward_share` | [1, 2) | 94,014 | 94,014 |
| `e5397795` | `forward_share` | [2, 4) | 80,612 | 192,231 |
| `e5397795` | `forward_share` | [4, 8) | 57,500 | 297,168 |
| `e5397795` | `forward_share` | [8, 16) | 37,331 | 400,529 |
| `e5397795` | `forward_share` | [16, 32) | 21,586 | 469,838 |
| `e5397795` | `forward_share` | [32, 64) | 9,862 | 427,237 |
| `e5397795` | `forward_share` | [64, 128) | 3,829 | 331,144 |
| `e5397795` | `forward_share` | [128, 256) | 1,338 | 229,704 |
| `e5397795` | `forward_share` | [256, 512) | 412 | 140,795 |
| `e5397795` | `forward_share` | [512, 1,024) | 91 | 62,022 |
| `e5397795` | `forward_share` | [1,024, 2,048) | 20 | 27,152 |
| `e5397795` | `forward_share` | [2,048, 4,096) | 2 | 4,400 |

</details>

<details>
<summary>Commuting flow</summary>

| Product | Measure | Count interval | Cells | Support |
| --- | --- | --- | --- | --- |
| `0642ada2` | `annual_average_total` | [1, 2) | 22,309 | 22,309 |
| `0642ada2` | `annual_average_total` | [2, 4) | 9,686 | 22,211 |
| `0642ada2` | `annual_average_total` | [4, 8) | 4,321 | 22,010 |
| `0642ada2` | `annual_average_total` | [8, 16) | 3,135 | 34,333 |
| `0642ada2` | `annual_average_total` | [16, 32) | 2,655 | 59,478 |
| `0642ada2` | `annual_average_total` | [32, 64) | 2,180 | 97,872 |
| `0642ada2` | `annual_average_total` | [64, 128) | 1,489 | 131,870 |
| `0642ada2` | `annual_average_total` | [128, 256) | 894 | 162,543 |
| `0642ada2` | `annual_average_total` | [256, 512) | 757 | 291,276 |
| `0642ada2` | `annual_average_total` | [512, 1,024) | 1,632 | 1,220,118 |
| `0642ada2` | `annual_average_total` | [1,024, 2,048) | 470 | 594,556 |
| `0642ada2` | `annual_average_total` | [2,048, 4,096) | 8 | 17,658 |
| `0642ada2` | `forward_share` | [1, 2) | 22,309 | 22,309 |
| `0642ada2` | `forward_share` | [2, 4) | 9,686 | 22,211 |
| `0642ada2` | `forward_share` | [4, 8) | 4,321 | 22,010 |
| `0642ada2` | `forward_share` | [8, 16) | 3,135 | 34,333 |
| `0642ada2` | `forward_share` | [16, 32) | 2,655 | 59,478 |
| `0642ada2` | `forward_share` | [32, 64) | 2,180 | 97,872 |
| `0642ada2` | `forward_share` | [64, 128) | 1,489 | 131,870 |
| `0642ada2` | `forward_share` | [128, 256) | 894 | 162,543 |
| `0642ada2` | `forward_share` | [256, 512) | 757 | 291,276 |
| `0642ada2` | `forward_share` | [512, 1,024) | 1,632 | 1,220,118 |
| `0642ada2` | `forward_share` | [1,024, 2,048) | 470 | 594,556 |
| `0642ada2` | `forward_share` | [2,048, 4,096) | 8 | 17,658 |
| `150b962c` | `annual_average_total` | [1, 2) | 19,686 | 19,686 |
| `150b962c` | `annual_average_total` | [2, 4) | 5,910 | 13,746 |
| `150b962c` | `annual_average_total` | [4, 8) | 3,370 | 17,536 |
| `150b962c` | `annual_average_total` | [8, 16) | 2,756 | 30,121 |
| `150b962c` | `annual_average_total` | [16, 32) | 2,246 | 50,310 |
| `150b962c` | `annual_average_total` | [32, 64) | 1,597 | 70,814 |
| `150b962c` | `annual_average_total` | [64, 128) | 1,030 | 93,162 |
| `150b962c` | `annual_average_total` | [128, 256) | 858 | 161,728 |
| `150b962c` | `annual_average_total` | [256, 512) | 1,533 | 573,577 |
| `150b962c` | `annual_average_total` | [512, 1,024) | 611 | 389,456 |
| `150b962c` | `annual_average_total` | [1,024, 2,048) | 11 | 12,802 |
| `150b962c` | `forward_share` | [1, 2) | 19,686 | 19,686 |
| `150b962c` | `forward_share` | [2, 4) | 5,910 | 13,746 |
| `150b962c` | `forward_share` | [4, 8) | 3,370 | 17,536 |
| `150b962c` | `forward_share` | [8, 16) | 2,756 | 30,121 |
| `150b962c` | `forward_share` | [16, 32) | 2,246 | 50,310 |
| `150b962c` | `forward_share` | [32, 64) | 1,597 | 70,814 |
| `150b962c` | `forward_share` | [64, 128) | 1,030 | 93,162 |
| `150b962c` | `forward_share` | [128, 256) | 858 | 161,728 |
| `150b962c` | `forward_share` | [256, 512) | 1,533 | 573,577 |
| `150b962c` | `forward_share` | [512, 1,024) | 611 | 389,456 |
| `150b962c` | `forward_share` | [1,024, 2,048) | 11 | 12,802 |
| `58c92380` | `annual_average_total` | [1, 2) | 20,046 | 20,046 |
| `58c92380` | `annual_average_total` | [2, 4) | 8,055 | 18,512 |
| `58c92380` | `annual_average_total` | [4, 8) | 3,913 | 20,016 |
| `58c92380` | `annual_average_total` | [8, 16) | 2,952 | 32,155 |
| `58c92380` | `annual_average_total` | [16, 32) | 2,502 | 55,938 |
| `58c92380` | `annual_average_total` | [32, 64) | 1,944 | 86,839 |
| `58c92380` | `annual_average_total` | [64, 128) | 1,181 | 105,212 |
| `58c92380` | `annual_average_total` | [128, 256) | 812 | 146,170 |
| `58c92380` | `annual_average_total` | [256, 512) | 1,178 | 460,644 |
| `58c92380` | `annual_average_total` | [512, 1,024) | 1,330 | 914,607 |
| `58c92380` | `annual_average_total` | [1,024, 2,048) | 106 | 125,171 |
| `58c92380` | `forward_share` | [1, 2) | 20,046 | 20,046 |
| `58c92380` | `forward_share` | [2, 4) | 8,055 | 18,512 |
| `58c92380` | `forward_share` | [4, 8) | 3,913 | 20,016 |
| `58c92380` | `forward_share` | [8, 16) | 2,952 | 32,155 |
| `58c92380` | `forward_share` | [16, 32) | 2,502 | 55,938 |
| `58c92380` | `forward_share` | [32, 64) | 1,944 | 86,839 |
| `58c92380` | `forward_share` | [64, 128) | 1,181 | 105,212 |
| `58c92380` | `forward_share` | [128, 256) | 812 | 146,170 |
| `58c92380` | `forward_share` | [256, 512) | 1,178 | 460,644 |
| `58c92380` | `forward_share` | [512, 1,024) | 1,330 | 914,607 |
| `58c92380` | `forward_share` | [1,024, 2,048) | 106 | 125,171 |
| `8d38d5d4` | `annual_average_total` | [1, 2) | 23,060 | 23,060 |
| `8d38d5d4` | `annual_average_total` | [2, 4) | 6,796 | 15,697 |
| `8d38d5d4` | `annual_average_total` | [4, 8) | 3,575 | 18,451 |
| `8d38d5d4` | `annual_average_total` | [8, 16) | 2,936 | 32,131 |
| `8d38d5d4` | `annual_average_total` | [16, 32) | 2,457 | 54,836 |
| `8d38d5d4` | `annual_average_total` | [32, 64) | 1,921 | 85,809 |
| `8d38d5d4` | `annual_average_total` | [64, 128) | 1,154 | 102,604 |
| `8d38d5d4` | `annual_average_total` | [128, 256) | 801 | 142,674 |
| `8d38d5d4` | `annual_average_total` | [256, 512) | 1,140 | 443,334 |
| `8d38d5d4` | `annual_average_total` | [512, 1,024) | 1,305 | 898,823 |
| `8d38d5d4` | `annual_average_total` | [1,024, 2,048) | 128 | 157,005 |
| `8d38d5d4` | `forward_share` | [1, 2) | 23,060 | 23,060 |
| `8d38d5d4` | `forward_share` | [2, 4) | 6,796 | 15,697 |
| `8d38d5d4` | `forward_share` | [4, 8) | 3,575 | 18,451 |
| `8d38d5d4` | `forward_share` | [8, 16) | 2,936 | 32,131 |
| `8d38d5d4` | `forward_share` | [16, 32) | 2,457 | 54,836 |
| `8d38d5d4` | `forward_share` | [32, 64) | 1,921 | 85,809 |
| `8d38d5d4` | `forward_share` | [64, 128) | 1,154 | 102,604 |
| `8d38d5d4` | `forward_share` | [128, 256) | 801 | 142,674 |
| `8d38d5d4` | `forward_share` | [256, 512) | 1,140 | 443,334 |
| `8d38d5d4` | `forward_share` | [512, 1,024) | 1,305 | 898,823 |
| `8d38d5d4` | `forward_share` | [1,024, 2,048) | 128 | 157,005 |

</details>

<details>
<summary>Migration flow</summary>

| Product | Measure | Count interval | Cells | Support |
| --- | --- | --- | --- | --- |
| `0ab18ab3` | `annual_average_total` | [1, 2) | 21,240 | 21,240 |
| `0ab18ab3` | `annual_average_total` | [2, 4) | 9,298 | 20,804 |
| `0ab18ab3` | `annual_average_total` | [4, 8) | 2,173 | 10,571 |
| `0ab18ab3` | `annual_average_total` | [8, 16) | 908 | 9,888 |
| `0ab18ab3` | `annual_average_total` | [16, 32) | 1,266 | 29,208 |
| `0ab18ab3` | `annual_average_total` | [32, 64) | 766 | 32,257 |
| `0ab18ab3` | `annual_average_total` | [64, 128) | 98 | 7,770 |
| `0ab18ab3` | `annual_average_total` | [128, 256) | 3 | 469 |
| `0ab18ab3` | `forward_share` | [1, 2) | 21,240 | 21,240 |
| `0ab18ab3` | `forward_share` | [2, 4) | 9,298 | 20,804 |
| `0ab18ab3` | `forward_share` | [4, 8) | 2,173 | 10,571 |
| `0ab18ab3` | `forward_share` | [8, 16) | 908 | 9,888 |
| `0ab18ab3` | `forward_share` | [16, 32) | 1,266 | 29,208 |
| `0ab18ab3` | `forward_share` | [32, 64) | 766 | 32,257 |
| `0ab18ab3` | `forward_share` | [64, 128) | 98 | 7,770 |
| `0ab18ab3` | `forward_share` | [128, 256) | 3 | 469 |
| `46e6e74d` | `annual_average_total` | [1, 2) | 39,385 | 39,385 |
| `46e6e74d` | `annual_average_total` | [2, 4) | 21,086 | 47,553 |
| `46e6e74d` | `annual_average_total` | [4, 8) | 5,691 | 27,972 |
| `46e6e74d` | `annual_average_total` | [8, 16) | 1,953 | 20,363 |
| `46e6e74d` | `annual_average_total` | [16, 32) | 789 | 17,225 |
| `46e6e74d` | `annual_average_total` | [32, 64) | 1,076 | 51,586 |
| `46e6e74d` | `annual_average_total` | [64, 128) | 1,153 | 100,498 |
| `46e6e74d` | `annual_average_total` | [128, 256) | 213 | 33,752 |
| `46e6e74d` | `annual_average_total` | [256, 512) | 12 | 3,553 |
| `46e6e74d` | `forward_share` | [1, 2) | 39,385 | 39,385 |
| `46e6e74d` | `forward_share` | [2, 4) | 21,086 | 47,553 |
| `46e6e74d` | `forward_share` | [4, 8) | 5,691 | 27,972 |
| `46e6e74d` | `forward_share` | [8, 16) | 1,953 | 20,363 |
| `46e6e74d` | `forward_share` | [16, 32) | 789 | 17,225 |
| `46e6e74d` | `forward_share` | [32, 64) | 1,076 | 51,586 |
| `46e6e74d` | `forward_share` | [64, 128) | 1,153 | 100,498 |
| `46e6e74d` | `forward_share` | [128, 256) | 213 | 33,752 |
| `46e6e74d` | `forward_share` | [256, 512) | 12 | 3,553 |
| `6dba2820` | `annual_average_total` | [1, 2) | 19,003 | 19,003 |
| `6dba2820` | `annual_average_total` | [2, 4) | 7,992 | 17,670 |
| `6dba2820` | `annual_average_total` | [4, 8) | 1,776 | 8,725 |
| `6dba2820` | `annual_average_total` | [8, 16) | 869 | 9,661 |
| `6dba2820` | `annual_average_total` | [16, 32) | 1,242 | 28,253 |
| `6dba2820` | `annual_average_total` | [32, 64) | 689 | 28,732 |
| `6dba2820` | `annual_average_total` | [64, 128) | 79 | 6,110 |
| `6dba2820` | `annual_average_total` | [128, 256) | 2 | 288 |
| `6dba2820` | `forward_share` | [1, 2) | 19,003 | 19,003 |
| `6dba2820` | `forward_share` | [2, 4) | 7,992 | 17,670 |
| `6dba2820` | `forward_share` | [4, 8) | 1,776 | 8,725 |
| `6dba2820` | `forward_share` | [8, 16) | 869 | 9,661 |
| `6dba2820` | `forward_share` | [16, 32) | 1,242 | 28,253 |
| `6dba2820` | `forward_share` | [32, 64) | 689 | 28,732 |
| `6dba2820` | `forward_share` | [64, 128) | 79 | 6,110 |
| `6dba2820` | `forward_share` | [128, 256) | 2 | 288 |
| `746b9eae` | `annual_average_total` | [1, 2) | 23,259 | 23,259 |
| `746b9eae` | `annual_average_total` | [2, 4) | 11,793 | 26,420 |
| `746b9eae` | `annual_average_total` | [4, 8) | 2,912 | 14,199 |
| `746b9eae` | `annual_average_total` | [8, 16) | 955 | 10,155 |
| `746b9eae` | `annual_average_total` | [16, 32) | 1,061 | 24,986 |
| `746b9eae` | `annual_average_total` | [32, 64) | 1,121 | 48,724 |
| `746b9eae` | `annual_average_total` | [64, 128) | 237 | 18,859 |
| `746b9eae` | `annual_average_total` | [128, 256) | 11 | 1,650 |
| `746b9eae` | `forward_share` | [1, 2) | 23,259 | 23,259 |
| `746b9eae` | `forward_share` | [2, 4) | 11,793 | 26,420 |
| `746b9eae` | `forward_share` | [4, 8) | 2,912 | 14,199 |
| `746b9eae` | `forward_share` | [8, 16) | 955 | 10,155 |
| `746b9eae` | `forward_share` | [16, 32) | 1,061 | 24,986 |
| `746b9eae` | `forward_share` | [32, 64) | 1,121 | 48,724 |
| `746b9eae` | `forward_share` | [64, 128) | 237 | 18,859 |
| `746b9eae` | `forward_share` | [128, 256) | 11 | 1,650 |
| `9c1a4689` | `annual_average_total` | [1, 2) | 16,839 | 16,839 |
| `9c1a4689` | `annual_average_total` | [2, 4) | 6,189 | 13,696 |
| `9c1a4689` | `annual_average_total` | [4, 8) | 1,420 | 7,071 |
| `9c1a4689` | `annual_average_total` | [8, 16) | 1,011 | 11,397 |
| `9c1a4689` | `annual_average_total` | [16, 32) | 1,171 | 25,753 |
| `9c1a4689` | `annual_average_total` | [32, 64) | 365 | 14,802 |
| `9c1a4689` | `annual_average_total` | [64, 128) | 31 | 2,304 |
| `9c1a4689` | `annual_average_total` | [128, 256) | 1 | 143 |
| `9c1a4689` | `forward_share` | [1, 2) | 16,839 | 16,839 |
| `9c1a4689` | `forward_share` | [2, 4) | 6,189 | 13,696 |
| `9c1a4689` | `forward_share` | [4, 8) | 1,420 | 7,071 |
| `9c1a4689` | `forward_share` | [8, 16) | 1,011 | 11,397 |
| `9c1a4689` | `forward_share` | [16, 32) | 1,171 | 25,753 |
| `9c1a4689` | `forward_share` | [32, 64) | 365 | 14,802 |
| `9c1a4689` | `forward_share` | [64, 128) | 31 | 2,304 |
| `9c1a4689` | `forward_share` | [128, 256) | 1 | 143 |
| `c24782eb` | `annual_average_total` | [1, 2) | 36,377 | 36,377 |
| `c24782eb` | `annual_average_total` | [2, 4) | 16,761 | 37,763 |
| `c24782eb` | `annual_average_total` | [4, 8) | 4,434 | 21,800 |
| `c24782eb` | `annual_average_total` | [8, 16) | 1,486 | 15,542 |
| `c24782eb` | `annual_average_total` | [16, 32) | 752 | 17,100 |
| `c24782eb` | `annual_average_total` | [32, 64) | 1,311 | 61,061 |
| `c24782eb` | `annual_average_total` | [64, 128) | 763 | 63,596 |
| `c24782eb` | `annual_average_total` | [128, 256) | 98 | 15,133 |
| `c24782eb` | `annual_average_total` | [256, 512) | 3 | 938 |
| `c24782eb` | `forward_share` | [1, 2) | 36,377 | 36,377 |
| `c24782eb` | `forward_share` | [2, 4) | 16,761 | 37,763 |
| `c24782eb` | `forward_share` | [4, 8) | 4,434 | 21,800 |
| `c24782eb` | `forward_share` | [8, 16) | 1,486 | 15,542 |
| `c24782eb` | `forward_share` | [16, 32) | 752 | 17,100 |
| `c24782eb` | `forward_share` | [32, 64) | 1,311 | 61,061 |
| `c24782eb` | `forward_share` | [64, 128) | 763 | 63,596 |
| `c24782eb` | `forward_share` | [128, 256) | 98 | 15,133 |
| `c24782eb` | `forward_share` | [256, 512) | 3 | 938 |

</details>

### 5.3 Annual components, denominator status and undefined pooled cells

Year 0 is pooled. The annual component table counts cell rows, including
components of undefined pooled cells. The denominator table counts its own
record kind at the pooled and annual grains.

<details>
<summary>Staffing pattern</summary>

| Product | Measure | Year | Annual component rows | Support | Zero-person rows |
| --- | --- | --- | --- | --- | --- |
| `066ffda4` | `annual_average_total` | 2023 | 423 | 9,931 | 92 |
| `066ffda4` | `annual_average_total` | 2024 | 423 | 9,347 | 93 |
| `066ffda4` | `forward_share` | 2023 | 423 | 9,931 | 92 |
| `066ffda4` | `forward_share` | 2024 | 423 | 9,347 | 93 |
| `0def1be0` | `annual_average_total` | 2023 | 43,251 | 918,938 | 8,711 |
| `0def1be0` | `annual_average_total` | 2024 | 43,251 | 917,752 | 8,116 |
| `0def1be0` | `forward_share` | 2023 | 43,251 | 918,938 | 8,711 |
| `0def1be0` | `forward_share` | 2024 | 43,251 | 917,752 | 8,116 |
| `1e4e346d` | `annual_average_total` | 2023 | 45,509 | 1,171,341 | 9,089 |
| `1e4e346d` | `annual_average_total` | 2024 | 45,509 | 1,175,158 | 8,542 |
| `1e4e346d` | `forward_share` | 2023 | 45,509 | 1,171,341 | 9,089 |
| `1e4e346d` | `forward_share` | 2024 | 45,509 | 1,175,158 | 8,542 |
| `52407c90` | `annual_average_total` | 2023 | 48,345 | 1,272,677 | 9,506 |
| `52407c90` | `annual_average_total` | 2024 | 48,345 | 1,274,575 | 8,874 |
| `52407c90` | `forward_share` | 2023 | 48,345 | 1,272,677 | 9,506 |
| `52407c90` | `forward_share` | 2024 | 48,345 | 1,274,575 | 8,874 |
| `54690d6c` | `annual_average_total` | 2023 | 458 | 15,897 | 103 |
| `54690d6c` | `annual_average_total` | 2024 | 458 | 15,515 | 104 |
| `54690d6c` | `forward_share` | 2023 | 458 | 15,897 | 103 |
| `54690d6c` | `forward_share` | 2024 | 458 | 15,515 | 104 |
| `8e01bf27` | `annual_average_total` | 2023 | 418 | 12,481 | 92 |
| `8e01bf27` | `annual_average_total` | 2024 | 418 | 12,160 | 96 |
| `8e01bf27` | `forward_share` | 2023 | 418 | 12,481 | 92 |
| `8e01bf27` | `forward_share` | 2024 | 418 | 12,160 | 96 |
| `ab24c89a` | `annual_average_total` | 2023 | 389 | 7,396 | 85 |
| `ab24c89a` | `annual_average_total` | 2024 | 389 | 6,985 | 90 |
| `ab24c89a` | `forward_share` | 2023 | 389 | 7,396 | 85 |
| `ab24c89a` | `forward_share` | 2024 | 389 | 6,985 | 90 |
| `fd42a6de` | `annual_average_total` | 2023 | 50,635 | 1,584,841 | 9,849 |
| `fd42a6de` | `annual_average_total` | 2024 | 50,635 | 1,594,547 | 9,305 |
| `fd42a6de` | `forward_share` | 2023 | 50,635 | 1,584,841 | 9,849 |
| `fd42a6de` | `forward_share` | 2024 | 50,635 | 1,594,547 | 9,305 |

| Product | Measure | Year | Denominator-status rows |
| --- | --- | --- | --- |
| `066ffda4` | `annual_average_total` | 0 | 0 |
| `066ffda4` | `annual_average_total` | 2023 | 0 |
| `066ffda4` | `annual_average_total` | 2024 | 0 |
| `066ffda4` | `forward_share` | 0 | 0 |
| `066ffda4` | `forward_share` | 2023 | 0 |
| `066ffda4` | `forward_share` | 2024 | 0 |
| `0def1be0` | `annual_average_total` | 0 | 0 |
| `0def1be0` | `annual_average_total` | 2023 | 0 |
| `0def1be0` | `annual_average_total` | 2024 | 0 |
| `0def1be0` | `forward_share` | 0 | 0 |
| `0def1be0` | `forward_share` | 2023 | 0 |
| `0def1be0` | `forward_share` | 2024 | 0 |
| `1e4e346d` | `annual_average_total` | 0 | 0 |
| `1e4e346d` | `annual_average_total` | 2023 | 0 |
| `1e4e346d` | `annual_average_total` | 2024 | 0 |
| `1e4e346d` | `forward_share` | 0 | 0 |
| `1e4e346d` | `forward_share` | 2023 | 0 |
| `1e4e346d` | `forward_share` | 2024 | 0 |
| `52407c90` | `annual_average_total` | 0 | 0 |
| `52407c90` | `annual_average_total` | 2023 | 0 |
| `52407c90` | `annual_average_total` | 2024 | 0 |
| `52407c90` | `forward_share` | 0 | 0 |
| `52407c90` | `forward_share` | 2023 | 0 |
| `52407c90` | `forward_share` | 2024 | 0 |
| `54690d6c` | `annual_average_total` | 0 | 0 |
| `54690d6c` | `annual_average_total` | 2023 | 0 |
| `54690d6c` | `annual_average_total` | 2024 | 0 |
| `54690d6c` | `forward_share` | 0 | 0 |
| `54690d6c` | `forward_share` | 2023 | 0 |
| `54690d6c` | `forward_share` | 2024 | 0 |
| `8e01bf27` | `annual_average_total` | 0 | 0 |
| `8e01bf27` | `annual_average_total` | 2023 | 0 |
| `8e01bf27` | `annual_average_total` | 2024 | 0 |
| `8e01bf27` | `forward_share` | 0 | 0 |
| `8e01bf27` | `forward_share` | 2023 | 0 |
| `8e01bf27` | `forward_share` | 2024 | 0 |
| `ab24c89a` | `annual_average_total` | 0 | 0 |
| `ab24c89a` | `annual_average_total` | 2023 | 0 |
| `ab24c89a` | `annual_average_total` | 2024 | 0 |
| `ab24c89a` | `forward_share` | 0 | 0 |
| `ab24c89a` | `forward_share` | 2023 | 0 |
| `ab24c89a` | `forward_share` | 2024 | 0 |
| `fd42a6de` | `annual_average_total` | 0 | 0 |
| `fd42a6de` | `annual_average_total` | 2023 | 0 |
| `fd42a6de` | `annual_average_total` | 2024 | 0 |
| `fd42a6de` | `forward_share` | 0 | 0 |
| `fd42a6de` | `forward_share` | 2023 | 0 |
| `fd42a6de` | `forward_share` | 2024 | 0 |

| Product | Measure | No positive cell mass | Nonpositive denominator |
| --- | --- | --- | --- |
| `066ffda4` | `annual_average_total` | 0 | 0 |
| `066ffda4` | `forward_share` | 0 | 0 |
| `0def1be0` | `annual_average_total` | 0 | 0 |
| `0def1be0` | `forward_share` | 0 | 0 |
| `1e4e346d` | `annual_average_total` | 0 | 0 |
| `1e4e346d` | `forward_share` | 0 | 0 |
| `52407c90` | `annual_average_total` | 0 | 0 |
| `52407c90` | `forward_share` | 0 | 0 |
| `54690d6c` | `annual_average_total` | 0 | 0 |
| `54690d6c` | `forward_share` | 0 | 0 |
| `8e01bf27` | `annual_average_total` | 0 | 0 |
| `8e01bf27` | `forward_share` | 0 | 0 |
| `ab24c89a` | `annual_average_total` | 0 | 0 |
| `ab24c89a` | `forward_share` | 0 | 0 |
| `fd42a6de` | `annual_average_total` | 0 | 0 |
| `fd42a6de` | `forward_share` | 0 | 0 |

</details>

<details>
<summary>Area mix</summary>

| Product | Measure | Year | Annual component rows | Support | Zero-person rows |
| --- | --- | --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | 2023 | 195,955 | 635,597 | 46,723 |
| `03c4e852` | `annual_average_total` | 2024 | 195,955 | 637,233 | 46,269 |
| `03c4e852` | `forward_share` | 2023 | 195,955 | 635,597 | 46,723 |
| `03c4e852` | `forward_share` | 2024 | 195,955 | 637,233 | 46,269 |
| `07adc49f` | `annual_average_total` | 2023 | 178,548 | 1,329,331 | 30,914 |
| `07adc49f` | `annual_average_total` | 2024 | 178,548 | 1,346,903 | 31,013 |
| `07adc49f` | `forward_share` | 2023 | 178,548 | 1,329,331 | 30,914 |
| `07adc49f` | `forward_share` | 2024 | 178,548 | 1,346,903 | 31,013 |
| `0cb6a144` | `annual_average_total` | 2023 | 217,468 | 863,189 | 48,805 |
| `0cb6a144` | `annual_average_total` | 2024 | 217,468 | 871,800 | 47,614 |
| `0cb6a144` | `forward_share` | 2023 | 217,468 | 863,189 | 48,805 |
| `0cb6a144` | `forward_share` | 2024 | 217,468 | 871,800 | 47,614 |
| `192e239b` | `annual_average_total` | 2023 | 67,244 | 696,646 | 10,465 |
| `192e239b` | `annual_average_total` | 2024 | 67,244 | 699,538 | 10,587 |
| `192e239b` | `forward_share` | 2023 | 67,244 | 696,646 | 10,465 |
| `192e239b` | `forward_share` | 2024 | 67,244 | 699,538 | 10,587 |
| `1cf742bc` | `annual_average_total` | 2023 | 480,039 | 2,307,322 | 97,069 |
| `1cf742bc` | `annual_average_total` | 2024 | 480,039 | 2,317,261 | 98,194 |
| `1cf742bc` | `forward_share` | 2023 | 480,039 | 2,307,322 | 97,069 |
| `1cf742bc` | `forward_share` | 2024 | 480,039 | 2,317,261 | 98,194 |
| `1d7f8131` | `annual_average_total` | 2023 | 233,544 | 715,224 | 58,948 |
| `1d7f8131` | `annual_average_total` | 2024 | 233,544 | 717,714 | 58,440 |
| `1d7f8131` | `forward_share` | 2023 | 233,544 | 715,224 | 58,948 |
| `1d7f8131` | `forward_share` | 2024 | 233,544 | 717,714 | 58,440 |
| `2e0b2c37` | `annual_average_total` | 2023 | 143,816 | 715,224 | 29,595 |
| `2e0b2c37` | `annual_average_total` | 2024 | 143,816 | 717,714 | 29,935 |
| `2e0b2c37` | `forward_share` | 2023 | 143,816 | 715,224 | 29,595 |
| `2e0b2c37` | `forward_share` | 2024 | 143,816 | 717,714 | 29,935 |
| `3de1b026` | `annual_average_total` | 2023 | 4,046 | 15,619 | 761 |
| `3de1b026` | `annual_average_total` | 2024 | 4,046 | 15,395 | 775 |
| `3de1b026` | `forward_share` | 2023 | 4,046 | 15,619 | 761 |
| `3de1b026` | `forward_share` | 2024 | 4,046 | 15,395 | 775 |
| `406d98d5` | `annual_average_total` | 2023 | 900,358 | 3,056,055 | 215,050 |
| `406d98d5` | `annual_average_total` | 2024 | 900,358 | 3,091,958 | 212,022 |
| `406d98d5` | `forward_share` | 2023 | 900,358 | 3,056,055 | 215,050 |
| `406d98d5` | `forward_share` | 2024 | 900,358 | 3,091,958 | 212,022 |
| `40fc9397` | `annual_average_total` | 2023 | 757,843 | 2,193,553 | 194,728 |
| `40fc9397` | `annual_average_total` | 2024 | 757,843 | 2,214,993 | 192,150 |
| `40fc9397` | `forward_share` | 2023 | 757,843 | 2,193,553 | 194,728 |
| `40fc9397` | `forward_share` | 2024 | 757,843 | 2,214,993 | 192,150 |
| `57803b68` | `annual_average_total` | 2023 | 116,497 | 696,646 | 24,056 |
| `57803b68` | `annual_average_total` | 2024 | 116,497 | 699,538 | 23,703 |
| `57803b68` | `forward_share` | 2023 | 116,497 | 696,646 | 24,056 |
| `57803b68` | `forward_share` | 2024 | 116,497 | 699,538 | 23,703 |
| `59bc8c5a` | `annual_average_total` | 2023 | 264,092 | 987,191 | 63,030 |
| `59bc8c5a` | `annual_average_total` | 2024 | 264,092 | 998,119 | 61,625 |
| `59bc8c5a` | `forward_share` | 2023 | 264,092 | 987,191 | 63,030 |
| `59bc8c5a` | `forward_share` | 2024 | 264,092 | 998,119 | 61,625 |
| `60c853c1` | `annual_average_total` | 2023 | 662,849 | 1,611,435 | 178,459 |
| `60c853c1` | `annual_average_total` | 2024 | 662,849 | 1,614,539 | 179,022 |
| `60c853c1` | `forward_share` | 2023 | 662,849 | 1,611,435 | 178,459 |
| `60c853c1` | `forward_share` | 2024 | 662,849 | 1,614,539 | 179,022 |
| `62dc8d65` | `annual_average_total` | 2023 | 161,478 | 984,333 | 30,546 |
| `62dc8d65` | `annual_average_total` | 2024 | 161,478 | 990,091 | 30,816 |
| `62dc8d65` | `forward_share` | 2023 | 161,478 | 984,333 | 30,546 |
| `62dc8d65` | `forward_share` | 2024 | 161,478 | 990,091 | 30,816 |
| `68b87ba1` | `annual_average_total` | 2023 | 164,640 | 488,875 | 41,538 |
| `68b87ba1` | `annual_average_total` | 2024 | 164,640 | 488,353 | 41,100 |
| `68b87ba1` | `forward_share` | 2023 | 164,640 | 488,875 | 41,538 |
| `68b87ba1` | `forward_share` | 2024 | 164,640 | 488,353 | 41,100 |
| `7c132924` | `annual_average_total` | 2023 | 420,136 | 1,611,435 | 92,947 |
| `7c132924` | `annual_average_total` | 2024 | 420,136 | 1,614,539 | 94,310 |
| `7c132924` | `forward_share` | 2023 | 420,136 | 1,611,435 | 92,947 |
| `7c132924` | `forward_share` | 2024 | 420,136 | 1,614,539 | 94,310 |
| `7c7240c1` | `annual_average_total` | 2023 | 161,765 | 987,191 | 30,750 |
| `7c7240c1` | `annual_average_total` | 2024 | 161,765 | 998,119 | 30,656 |
| `7c7240c1` | `forward_share` | 2023 | 161,765 | 987,191 | 30,750 |
| `7c7240c1` | `forward_share` | 2024 | 161,765 | 998,119 | 30,656 |
| `808375a8` | `annual_average_total` | 2023 | 479,148 | 2,193,553 | 99,134 |
| `808375a8` | `annual_average_total` | 2024 | 479,148 | 2,214,993 | 98,481 |
| `808375a8` | `forward_share` | 2023 | 479,148 | 2,193,553 | 99,134 |
| `808375a8` | `forward_share` | 2024 | 479,148 | 2,214,993 | 98,481 |
| `81caaebe` | `annual_average_total` | 2023 | 3,140 | 7,114 | 763 |
| `81caaebe` | `annual_average_total` | 2024 | 3,140 | 6,818 | 818 |
| `81caaebe` | `forward_share` | 2023 | 3,140 | 7,114 | 763 |
| `81caaebe` | `forward_share` | 2024 | 3,140 | 6,818 | 818 |
| `84e8e357` | `annual_average_total` | 2023 | 535,798 | 3,056,055 | 100,325 |
| `84e8e357` | `annual_average_total` | 2024 | 535,798 | 3,091,958 | 100,242 |
| `84e8e357` | `forward_share` | 2023 | 535,798 | 3,056,055 | 100,325 |
| `84e8e357` | `forward_share` | 2024 | 535,798 | 3,091,958 | 100,242 |
| `878a0c6d` | `annual_average_total` | 2023 | 73,459 | 955,161 | 10,290 |
| `878a0c6d` | `annual_average_total` | 2024 | 73,459 | 961,457 | 10,322 |
| `878a0c6d` | `forward_share` | 2023 | 73,459 | 955,161 | 10,290 |
| `878a0c6d` | `forward_share` | 2024 | 73,459 | 961,457 | 10,322 |
| `992f2e99` | `annual_average_total` | 2023 | 805,793 | 2,307,322 | 202,072 |
| `992f2e99` | `annual_average_total` | 2024 | 805,793 | 2,317,261 | 201,226 |
| `992f2e99` | `forward_share` | 2023 | 805,793 | 2,307,322 | 202,072 |
| `992f2e99` | `forward_share` | 2024 | 805,793 | 2,317,261 | 201,226 |
| `9a678be6` | `annual_average_total` | 2023 | 3,594 | 10,266 | 799 |
| `9a678be6` | `annual_average_total` | 2024 | 3,594 | 9,798 | 810 |
| `9a678be6` | `forward_share` | 2023 | 3,594 | 10,266 | 799 |
| `9a678be6` | `forward_share` | 2024 | 3,594 | 9,798 | 810 |
| `9fd97973` | `annual_average_total` | 2023 | 72,765 | 963,603 | 10,196 |
| `9fd97973` | `annual_average_total` | 2024 | 72,765 | 974,564 | 10,212 |
| `9fd97973` | `forward_share` | 2023 | 72,765 | 963,603 | 10,196 |
| `9fd97973` | `forward_share` | 2024 | 72,765 | 974,564 | 10,212 |
| `a01d7aeb` | `annual_average_total` | 2023 | 127,434 | 963,603 | 24,407 |
| `a01d7aeb` | `annual_average_total` | 2024 | 127,434 | 974,564 | 23,974 |
| `a01d7aeb` | `forward_share` | 2023 | 127,434 | 963,603 | 24,407 |
| `a01d7aeb` | `forward_share` | 2024 | 127,434 | 974,564 | 23,974 |
| `a5394408` | `annual_average_total` | 2023 | 133,431 | 955,161 | 24,908 |
| `a5394408` | `annual_average_total` | 2024 | 133,431 | 961,457 | 24,484 |
| `a5394408` | `forward_share` | 2023 | 133,431 | 955,161 | 24,908 |
| `a5394408` | `forward_share` | 2024 | 133,431 | 961,457 | 24,484 |
| `a59666bd` | `annual_average_total` | 2023 | 143,566 | 1,293,071 | 24,823 |
| `a59666bd` | `annual_average_total` | 2024 | 143,566 | 1,311,040 | 24,202 |
| `a59666bd` | `forward_share` | 2023 | 143,566 | 1,293,071 | 24,823 |
| `a59666bd` | `forward_share` | 2024 | 143,566 | 1,311,040 | 24,202 |
| `ae8af693` | `annual_average_total` | 2023 | 276,514 | 984,333 | 64,951 |
| `ae8af693` | `annual_average_total` | 2024 | 276,514 | 990,091 | 64,303 |
| `ae8af693` | `forward_share` | 2023 | 276,514 | 984,333 | 64,951 |
| `ae8af693` | `forward_share` | 2024 | 276,514 | 990,091 | 64,303 |
| `b1f18161` | `annual_average_total` | 2023 | 186,004 | 673,972 | 44,333 |
| `b1f18161` | `annual_average_total` | 2024 | 186,004 | 678,818 | 43,142 |
| `b1f18161` | `forward_share` | 2023 | 186,004 | 673,972 | 44,333 |
| `b1f18161` | `forward_share` | 2024 | 186,004 | 678,818 | 43,142 |
| `b21127f2` | `annual_average_total` | 2023 | 78,590 | 1,293,071 | 9,837 |
| `b21127f2` | `annual_average_total` | 2024 | 78,590 | 1,311,040 | 9,873 |
| `b21127f2` | `forward_share` | 2023 | 78,590 | 1,293,071 | 9,837 |
| `b21127f2` | `forward_share` | 2024 | 78,590 | 1,311,040 | 9,873 |
| `b5e02fb1` | `annual_average_total` | 2023 | 3,704 | 11,404 | 788 |
| `b5e02fb1` | `annual_average_total` | 2024 | 3,704 | 11,175 | 814 |
| `b5e02fb1` | `forward_share` | 2023 | 3,704 | 11,404 | 788 |
| `b5e02fb1` | `forward_share` | 2024 | 3,704 | 11,175 | 814 |
| `e5397795` | `annual_average_total` | 2023 | 306,597 | 1,329,331 | 67,851 |
| `e5397795` | `annual_average_total` | 2024 | 306,597 | 1,346,903 | 66,504 |
| `e5397795` | `forward_share` | 2023 | 306,597 | 1,329,331 | 67,851 |
| `e5397795` | `forward_share` | 2024 | 306,597 | 1,346,903 | 66,504 |

| Product | Measure | Year | Denominator-status rows |
| --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | 0 | 0 |
| `03c4e852` | `annual_average_total` | 2023 | 0 |
| `03c4e852` | `annual_average_total` | 2024 | 0 |
| `03c4e852` | `forward_share` | 0 | 0 |
| `03c4e852` | `forward_share` | 2023 | 0 |
| `03c4e852` | `forward_share` | 2024 | 0 |
| `07adc49f` | `annual_average_total` | 0 | 0 |
| `07adc49f` | `annual_average_total` | 2023 | 0 |
| `07adc49f` | `annual_average_total` | 2024 | 0 |
| `07adc49f` | `forward_share` | 0 | 0 |
| `07adc49f` | `forward_share` | 2023 | 0 |
| `07adc49f` | `forward_share` | 2024 | 0 |
| `0cb6a144` | `annual_average_total` | 0 | 0 |
| `0cb6a144` | `annual_average_total` | 2023 | 0 |
| `0cb6a144` | `annual_average_total` | 2024 | 0 |
| `0cb6a144` | `forward_share` | 0 | 0 |
| `0cb6a144` | `forward_share` | 2023 | 0 |
| `0cb6a144` | `forward_share` | 2024 | 0 |
| `192e239b` | `annual_average_total` | 0 | 0 |
| `192e239b` | `annual_average_total` | 2023 | 0 |
| `192e239b` | `annual_average_total` | 2024 | 0 |
| `192e239b` | `forward_share` | 0 | 0 |
| `192e239b` | `forward_share` | 2023 | 0 |
| `192e239b` | `forward_share` | 2024 | 0 |
| `1cf742bc` | `annual_average_total` | 0 | 0 |
| `1cf742bc` | `annual_average_total` | 2023 | 0 |
| `1cf742bc` | `annual_average_total` | 2024 | 0 |
| `1cf742bc` | `forward_share` | 0 | 0 |
| `1cf742bc` | `forward_share` | 2023 | 0 |
| `1cf742bc` | `forward_share` | 2024 | 0 |
| `1d7f8131` | `annual_average_total` | 0 | 0 |
| `1d7f8131` | `annual_average_total` | 2023 | 0 |
| `1d7f8131` | `annual_average_total` | 2024 | 0 |
| `1d7f8131` | `forward_share` | 0 | 0 |
| `1d7f8131` | `forward_share` | 2023 | 0 |
| `1d7f8131` | `forward_share` | 2024 | 0 |
| `2e0b2c37` | `annual_average_total` | 0 | 0 |
| `2e0b2c37` | `annual_average_total` | 2023 | 0 |
| `2e0b2c37` | `annual_average_total` | 2024 | 0 |
| `2e0b2c37` | `forward_share` | 0 | 0 |
| `2e0b2c37` | `forward_share` | 2023 | 0 |
| `2e0b2c37` | `forward_share` | 2024 | 0 |
| `3de1b026` | `annual_average_total` | 0 | 0 |
| `3de1b026` | `annual_average_total` | 2023 | 0 |
| `3de1b026` | `annual_average_total` | 2024 | 0 |
| `3de1b026` | `forward_share` | 0 | 0 |
| `3de1b026` | `forward_share` | 2023 | 0 |
| `3de1b026` | `forward_share` | 2024 | 0 |
| `406d98d5` | `annual_average_total` | 0 | 0 |
| `406d98d5` | `annual_average_total` | 2023 | 0 |
| `406d98d5` | `annual_average_total` | 2024 | 0 |
| `406d98d5` | `forward_share` | 0 | 0 |
| `406d98d5` | `forward_share` | 2023 | 0 |
| `406d98d5` | `forward_share` | 2024 | 0 |
| `40fc9397` | `annual_average_total` | 0 | 0 |
| `40fc9397` | `annual_average_total` | 2023 | 0 |
| `40fc9397` | `annual_average_total` | 2024 | 0 |
| `40fc9397` | `forward_share` | 0 | 0 |
| `40fc9397` | `forward_share` | 2023 | 0 |
| `40fc9397` | `forward_share` | 2024 | 0 |
| `57803b68` | `annual_average_total` | 0 | 0 |
| `57803b68` | `annual_average_total` | 2023 | 0 |
| `57803b68` | `annual_average_total` | 2024 | 0 |
| `57803b68` | `forward_share` | 0 | 0 |
| `57803b68` | `forward_share` | 2023 | 0 |
| `57803b68` | `forward_share` | 2024 | 0 |
| `59bc8c5a` | `annual_average_total` | 0 | 0 |
| `59bc8c5a` | `annual_average_total` | 2023 | 0 |
| `59bc8c5a` | `annual_average_total` | 2024 | 0 |
| `59bc8c5a` | `forward_share` | 0 | 0 |
| `59bc8c5a` | `forward_share` | 2023 | 0 |
| `59bc8c5a` | `forward_share` | 2024 | 0 |
| `60c853c1` | `annual_average_total` | 0 | 0 |
| `60c853c1` | `annual_average_total` | 2023 | 0 |
| `60c853c1` | `annual_average_total` | 2024 | 0 |
| `60c853c1` | `forward_share` | 0 | 0 |
| `60c853c1` | `forward_share` | 2023 | 0 |
| `60c853c1` | `forward_share` | 2024 | 0 |
| `62dc8d65` | `annual_average_total` | 0 | 0 |
| `62dc8d65` | `annual_average_total` | 2023 | 0 |
| `62dc8d65` | `annual_average_total` | 2024 | 0 |
| `62dc8d65` | `forward_share` | 0 | 0 |
| `62dc8d65` | `forward_share` | 2023 | 0 |
| `62dc8d65` | `forward_share` | 2024 | 0 |
| `68b87ba1` | `annual_average_total` | 0 | 0 |
| `68b87ba1` | `annual_average_total` | 2023 | 0 |
| `68b87ba1` | `annual_average_total` | 2024 | 0 |
| `68b87ba1` | `forward_share` | 0 | 0 |
| `68b87ba1` | `forward_share` | 2023 | 0 |
| `68b87ba1` | `forward_share` | 2024 | 0 |
| `7c132924` | `annual_average_total` | 0 | 0 |
| `7c132924` | `annual_average_total` | 2023 | 0 |
| `7c132924` | `annual_average_total` | 2024 | 0 |
| `7c132924` | `forward_share` | 0 | 0 |
| `7c132924` | `forward_share` | 2023 | 0 |
| `7c132924` | `forward_share` | 2024 | 0 |
| `7c7240c1` | `annual_average_total` | 0 | 0 |
| `7c7240c1` | `annual_average_total` | 2023 | 0 |
| `7c7240c1` | `annual_average_total` | 2024 | 0 |
| `7c7240c1` | `forward_share` | 0 | 0 |
| `7c7240c1` | `forward_share` | 2023 | 0 |
| `7c7240c1` | `forward_share` | 2024 | 0 |
| `808375a8` | `annual_average_total` | 0 | 0 |
| `808375a8` | `annual_average_total` | 2023 | 0 |
| `808375a8` | `annual_average_total` | 2024 | 0 |
| `808375a8` | `forward_share` | 0 | 0 |
| `808375a8` | `forward_share` | 2023 | 0 |
| `808375a8` | `forward_share` | 2024 | 0 |
| `81caaebe` | `annual_average_total` | 0 | 0 |
| `81caaebe` | `annual_average_total` | 2023 | 0 |
| `81caaebe` | `annual_average_total` | 2024 | 0 |
| `81caaebe` | `forward_share` | 0 | 0 |
| `81caaebe` | `forward_share` | 2023 | 0 |
| `81caaebe` | `forward_share` | 2024 | 0 |
| `84e8e357` | `annual_average_total` | 0 | 0 |
| `84e8e357` | `annual_average_total` | 2023 | 0 |
| `84e8e357` | `annual_average_total` | 2024 | 0 |
| `84e8e357` | `forward_share` | 0 | 0 |
| `84e8e357` | `forward_share` | 2023 | 0 |
| `84e8e357` | `forward_share` | 2024 | 0 |
| `878a0c6d` | `annual_average_total` | 0 | 0 |
| `878a0c6d` | `annual_average_total` | 2023 | 0 |
| `878a0c6d` | `annual_average_total` | 2024 | 0 |
| `878a0c6d` | `forward_share` | 0 | 0 |
| `878a0c6d` | `forward_share` | 2023 | 0 |
| `878a0c6d` | `forward_share` | 2024 | 0 |
| `992f2e99` | `annual_average_total` | 0 | 0 |
| `992f2e99` | `annual_average_total` | 2023 | 0 |
| `992f2e99` | `annual_average_total` | 2024 | 0 |
| `992f2e99` | `forward_share` | 0 | 0 |
| `992f2e99` | `forward_share` | 2023 | 0 |
| `992f2e99` | `forward_share` | 2024 | 0 |
| `9a678be6` | `annual_average_total` | 0 | 0 |
| `9a678be6` | `annual_average_total` | 2023 | 0 |
| `9a678be6` | `annual_average_total` | 2024 | 0 |
| `9a678be6` | `forward_share` | 0 | 0 |
| `9a678be6` | `forward_share` | 2023 | 0 |
| `9a678be6` | `forward_share` | 2024 | 0 |
| `9fd97973` | `annual_average_total` | 0 | 0 |
| `9fd97973` | `annual_average_total` | 2023 | 0 |
| `9fd97973` | `annual_average_total` | 2024 | 0 |
| `9fd97973` | `forward_share` | 0 | 0 |
| `9fd97973` | `forward_share` | 2023 | 0 |
| `9fd97973` | `forward_share` | 2024 | 0 |
| `a01d7aeb` | `annual_average_total` | 0 | 0 |
| `a01d7aeb` | `annual_average_total` | 2023 | 0 |
| `a01d7aeb` | `annual_average_total` | 2024 | 0 |
| `a01d7aeb` | `forward_share` | 0 | 0 |
| `a01d7aeb` | `forward_share` | 2023 | 0 |
| `a01d7aeb` | `forward_share` | 2024 | 0 |
| `a5394408` | `annual_average_total` | 0 | 0 |
| `a5394408` | `annual_average_total` | 2023 | 0 |
| `a5394408` | `annual_average_total` | 2024 | 0 |
| `a5394408` | `forward_share` | 0 | 0 |
| `a5394408` | `forward_share` | 2023 | 0 |
| `a5394408` | `forward_share` | 2024 | 0 |
| `a59666bd` | `annual_average_total` | 0 | 0 |
| `a59666bd` | `annual_average_total` | 2023 | 0 |
| `a59666bd` | `annual_average_total` | 2024 | 0 |
| `a59666bd` | `forward_share` | 0 | 0 |
| `a59666bd` | `forward_share` | 2023 | 0 |
| `a59666bd` | `forward_share` | 2024 | 0 |
| `ae8af693` | `annual_average_total` | 0 | 0 |
| `ae8af693` | `annual_average_total` | 2023 | 0 |
| `ae8af693` | `annual_average_total` | 2024 | 0 |
| `ae8af693` | `forward_share` | 0 | 0 |
| `ae8af693` | `forward_share` | 2023 | 0 |
| `ae8af693` | `forward_share` | 2024 | 0 |
| `b1f18161` | `annual_average_total` | 0 | 0 |
| `b1f18161` | `annual_average_total` | 2023 | 0 |
| `b1f18161` | `annual_average_total` | 2024 | 0 |
| `b1f18161` | `forward_share` | 0 | 0 |
| `b1f18161` | `forward_share` | 2023 | 0 |
| `b1f18161` | `forward_share` | 2024 | 0 |
| `b21127f2` | `annual_average_total` | 0 | 0 |
| `b21127f2` | `annual_average_total` | 2023 | 0 |
| `b21127f2` | `annual_average_total` | 2024 | 0 |
| `b21127f2` | `forward_share` | 0 | 0 |
| `b21127f2` | `forward_share` | 2023 | 0 |
| `b21127f2` | `forward_share` | 2024 | 0 |
| `b5e02fb1` | `annual_average_total` | 0 | 0 |
| `b5e02fb1` | `annual_average_total` | 2023 | 0 |
| `b5e02fb1` | `annual_average_total` | 2024 | 0 |
| `b5e02fb1` | `forward_share` | 0 | 0 |
| `b5e02fb1` | `forward_share` | 2023 | 0 |
| `b5e02fb1` | `forward_share` | 2024 | 0 |
| `e5397795` | `annual_average_total` | 0 | 0 |
| `e5397795` | `annual_average_total` | 2023 | 0 |
| `e5397795` | `annual_average_total` | 2024 | 0 |
| `e5397795` | `forward_share` | 0 | 0 |
| `e5397795` | `forward_share` | 2023 | 0 |
| `e5397795` | `forward_share` | 2024 | 0 |

| Product | Measure | No positive cell mass | Nonpositive denominator |
| --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | 0 | 0 |
| `03c4e852` | `forward_share` | 0 | 0 |
| `07adc49f` | `annual_average_total` | 0 | 0 |
| `07adc49f` | `forward_share` | 0 | 0 |
| `0cb6a144` | `annual_average_total` | 0 | 0 |
| `0cb6a144` | `forward_share` | 0 | 0 |
| `192e239b` | `annual_average_total` | 0 | 0 |
| `192e239b` | `forward_share` | 0 | 0 |
| `1cf742bc` | `annual_average_total` | 0 | 0 |
| `1cf742bc` | `forward_share` | 0 | 0 |
| `1d7f8131` | `annual_average_total` | 0 | 0 |
| `1d7f8131` | `forward_share` | 0 | 0 |
| `2e0b2c37` | `annual_average_total` | 0 | 0 |
| `2e0b2c37` | `forward_share` | 0 | 0 |
| `3de1b026` | `annual_average_total` | 0 | 0 |
| `3de1b026` | `forward_share` | 0 | 0 |
| `406d98d5` | `annual_average_total` | 0 | 0 |
| `406d98d5` | `forward_share` | 0 | 0 |
| `40fc9397` | `annual_average_total` | 0 | 0 |
| `40fc9397` | `forward_share` | 0 | 0 |
| `57803b68` | `annual_average_total` | 0 | 0 |
| `57803b68` | `forward_share` | 0 | 0 |
| `59bc8c5a` | `annual_average_total` | 0 | 0 |
| `59bc8c5a` | `forward_share` | 0 | 0 |
| `60c853c1` | `annual_average_total` | 0 | 0 |
| `60c853c1` | `forward_share` | 0 | 0 |
| `62dc8d65` | `annual_average_total` | 0 | 0 |
| `62dc8d65` | `forward_share` | 0 | 0 |
| `68b87ba1` | `annual_average_total` | 0 | 0 |
| `68b87ba1` | `forward_share` | 0 | 0 |
| `7c132924` | `annual_average_total` | 0 | 0 |
| `7c132924` | `forward_share` | 0 | 0 |
| `7c7240c1` | `annual_average_total` | 0 | 0 |
| `7c7240c1` | `forward_share` | 0 | 0 |
| `808375a8` | `annual_average_total` | 0 | 0 |
| `808375a8` | `forward_share` | 0 | 0 |
| `81caaebe` | `annual_average_total` | 0 | 0 |
| `81caaebe` | `forward_share` | 0 | 0 |
| `84e8e357` | `annual_average_total` | 0 | 0 |
| `84e8e357` | `forward_share` | 0 | 0 |
| `878a0c6d` | `annual_average_total` | 0 | 0 |
| `878a0c6d` | `forward_share` | 0 | 0 |
| `992f2e99` | `annual_average_total` | 0 | 0 |
| `992f2e99` | `forward_share` | 0 | 0 |
| `9a678be6` | `annual_average_total` | 0 | 0 |
| `9a678be6` | `forward_share` | 0 | 0 |
| `9fd97973` | `annual_average_total` | 0 | 0 |
| `9fd97973` | `forward_share` | 0 | 0 |
| `a01d7aeb` | `annual_average_total` | 0 | 0 |
| `a01d7aeb` | `forward_share` | 0 | 0 |
| `a5394408` | `annual_average_total` | 0 | 0 |
| `a5394408` | `forward_share` | 0 | 0 |
| `a59666bd` | `annual_average_total` | 0 | 0 |
| `a59666bd` | `forward_share` | 0 | 0 |
| `ae8af693` | `annual_average_total` | 0 | 0 |
| `ae8af693` | `forward_share` | 0 | 0 |
| `b1f18161` | `annual_average_total` | 0 | 0 |
| `b1f18161` | `forward_share` | 0 | 0 |
| `b21127f2` | `annual_average_total` | 0 | 0 |
| `b21127f2` | `forward_share` | 0 | 0 |
| `b5e02fb1` | `annual_average_total` | 0 | 0 |
| `b5e02fb1` | `forward_share` | 0 | 0 |
| `e5397795` | `annual_average_total` | 0 | 0 |
| `e5397795` | `forward_share` | 0 | 0 |

</details>

<details>
<summary>Commuting flow</summary>

| Product | Measure | Year | Annual component rows | Support | Zero-person rows |
| --- | --- | --- | --- | --- | --- |
| `0642ada2` | `annual_average_total` | 2023 | 49,536 | 1,329,331 | 14,859 |
| `0642ada2` | `annual_average_total` | 2024 | 49,536 | 1,346,903 | 14,943 |
| `0642ada2` | `forward_share` | 2023 | 49,536 | 1,329,331 | 14,859 |
| `0642ada2` | `forward_share` | 2024 | 49,536 | 1,346,903 | 14,943 |
| `150b962c` | `annual_average_total` | 2023 | 39,608 | 715,224 | 11,434 |
| `150b962c` | `annual_average_total` | 2024 | 39,608 | 717,714 | 11,428 |
| `150b962c` | `forward_share` | 2023 | 39,608 | 715,224 | 11,434 |
| `150b962c` | `forward_share` | 2024 | 39,608 | 717,714 | 11,428 |
| `58c92380` | `annual_average_total` | 2023 | 44,019 | 987,191 | 12,982 |
| `58c92380` | `annual_average_total` | 2024 | 44,019 | 998,119 | 12,966 |
| `58c92380` | `forward_share` | 2023 | 44,019 | 987,191 | 12,982 |
| `58c92380` | `forward_share` | 2024 | 44,019 | 998,119 | 12,966 |
| `8d38d5d4` | `annual_average_total` | 2023 | 45,273 | 984,333 | 13,380 |
| `8d38d5d4` | `annual_average_total` | 2024 | 45,273 | 990,091 | 13,418 |
| `8d38d5d4` | `forward_share` | 2023 | 45,273 | 984,333 | 13,380 |
| `8d38d5d4` | `forward_share` | 2024 | 45,273 | 990,091 | 13,418 |

| Product | Measure | Year | Denominator-status rows |
| --- | --- | --- | --- |
| `0642ada2` | `annual_average_total` | 0 | 0 |
| `0642ada2` | `annual_average_total` | 2023 | 0 |
| `0642ada2` | `annual_average_total` | 2024 | 0 |
| `0642ada2` | `forward_share` | 0 | 0 |
| `0642ada2` | `forward_share` | 2023 | 0 |
| `0642ada2` | `forward_share` | 2024 | 0 |
| `150b962c` | `annual_average_total` | 0 | 0 |
| `150b962c` | `annual_average_total` | 2023 | 0 |
| `150b962c` | `annual_average_total` | 2024 | 0 |
| `150b962c` | `forward_share` | 0 | 0 |
| `150b962c` | `forward_share` | 2023 | 0 |
| `150b962c` | `forward_share` | 2024 | 0 |
| `58c92380` | `annual_average_total` | 0 | 0 |
| `58c92380` | `annual_average_total` | 2023 | 0 |
| `58c92380` | `annual_average_total` | 2024 | 0 |
| `58c92380` | `forward_share` | 0 | 0 |
| `58c92380` | `forward_share` | 2023 | 0 |
| `58c92380` | `forward_share` | 2024 | 0 |
| `8d38d5d4` | `annual_average_total` | 0 | 0 |
| `8d38d5d4` | `annual_average_total` | 2023 | 0 |
| `8d38d5d4` | `annual_average_total` | 2024 | 0 |
| `8d38d5d4` | `forward_share` | 0 | 0 |
| `8d38d5d4` | `forward_share` | 2023 | 0 |
| `8d38d5d4` | `forward_share` | 2024 | 0 |

| Product | Measure | No positive cell mass | Nonpositive denominator |
| --- | --- | --- | --- |
| `0642ada2` | `annual_average_total` | 0 | 0 |
| `0642ada2` | `forward_share` | 0 | 0 |
| `150b962c` | `annual_average_total` | 0 | 0 |
| `150b962c` | `forward_share` | 0 | 0 |
| `58c92380` | `annual_average_total` | 0 | 0 |
| `58c92380` | `forward_share` | 0 | 0 |
| `8d38d5d4` | `annual_average_total` | 0 | 0 |
| `8d38d5d4` | `forward_share` | 0 | 0 |

</details>

<details>
<summary>Migration flow</summary>

| Product | Measure | Year | Annual component rows | Support | Zero-person rows |
| --- | --- | --- | --- | --- | --- |
| `0ab18ab3` | `annual_average_total` | 2024 | 35,752 | 132,207 | 0 |
| `0ab18ab3` | `forward_share` | 2024 | 35,752 | 132,207 | 0 |
| `46e6e74d` | `annual_average_total` | 2023 | 71,358 | 173,635 | 27,899 |
| `46e6e74d` | `annual_average_total` | 2024 | 71,358 | 168,252 | 30,009 |
| `46e6e74d` | `forward_share` | 2023 | 71,358 | 173,635 | 27,899 |
| `46e6e74d` | `forward_share` | 2024 | 71,358 | 168,252 | 30,009 |
| `6dba2820` | `annual_average_total` | 2024 | 31,652 | 118,442 | 0 |
| `6dba2820` | `forward_share` | 2024 | 31,652 | 118,442 | 0 |
| `746b9eae` | `annual_average_total` | 2024 | 41,349 | 168,252 | 0 |
| `746b9eae` | `forward_share` | 2024 | 41,349 | 168,252 | 0 |
| `9c1a4689` | `annual_average_total` | 2024 | 27,027 | 92,005 | 0 |
| `9c1a4689` | `forward_share` | 2024 | 27,027 | 92,005 | 0 |
| `c24782eb` | `annual_average_total` | 2023 | 61,985 | 137,103 | 24,271 |
| `c24782eb` | `annual_average_total` | 2024 | 61,985 | 132,207 | 26,233 |
| `c24782eb` | `forward_share` | 2023 | 61,985 | 137,103 | 24,271 |
| `c24782eb` | `forward_share` | 2024 | 61,985 | 132,207 | 26,233 |

| Product | Measure | Year | Denominator-status rows |
| --- | --- | --- | --- |
| `0ab18ab3` | `annual_average_total` | 0 | 0 |
| `0ab18ab3` | `annual_average_total` | 2024 | 0 |
| `0ab18ab3` | `forward_share` | 0 | 0 |
| `0ab18ab3` | `forward_share` | 2024 | 0 |
| `46e6e74d` | `annual_average_total` | 0 | 0 |
| `46e6e74d` | `annual_average_total` | 2023 | 0 |
| `46e6e74d` | `annual_average_total` | 2024 | 0 |
| `46e6e74d` | `forward_share` | 0 | 0 |
| `46e6e74d` | `forward_share` | 2023 | 0 |
| `46e6e74d` | `forward_share` | 2024 | 0 |
| `6dba2820` | `annual_average_total` | 0 | 0 |
| `6dba2820` | `annual_average_total` | 2024 | 0 |
| `6dba2820` | `forward_share` | 0 | 0 |
| `6dba2820` | `forward_share` | 2024 | 0 |
| `746b9eae` | `annual_average_total` | 0 | 0 |
| `746b9eae` | `annual_average_total` | 2024 | 0 |
| `746b9eae` | `forward_share` | 0 | 0 |
| `746b9eae` | `forward_share` | 2024 | 0 |
| `9c1a4689` | `annual_average_total` | 0 | 0 |
| `9c1a4689` | `annual_average_total` | 2024 | 0 |
| `9c1a4689` | `forward_share` | 0 | 0 |
| `9c1a4689` | `forward_share` | 2024 | 0 |
| `c24782eb` | `annual_average_total` | 0 | 0 |
| `c24782eb` | `annual_average_total` | 2023 | 0 |
| `c24782eb` | `annual_average_total` | 2024 | 0 |
| `c24782eb` | `forward_share` | 0 | 0 |
| `c24782eb` | `forward_share` | 2023 | 0 |
| `c24782eb` | `forward_share` | 2024 | 0 |

| Product | Measure | No positive cell mass | Nonpositive denominator |
| --- | --- | --- | --- |
| `0ab18ab3` | `annual_average_total` | 0 | 0 |
| `0ab18ab3` | `forward_share` | 0 | 0 |
| `46e6e74d` | `annual_average_total` | 0 | 0 |
| `46e6e74d` | `forward_share` | 0 | 0 |
| `6dba2820` | `annual_average_total` | 0 | 0 |
| `6dba2820` | `forward_share` | 0 | 0 |
| `746b9eae` | `annual_average_total` | 0 | 0 |
| `746b9eae` | `forward_share` | 0 | 0 |
| `9c1a4689` | `annual_average_total` | 0 | 0 |
| `9c1a4689` | `forward_share` | 0 | 0 |
| `c24782eb` | `annual_average_total` | 0 | 0 |
| `c24782eb` | `forward_share` | 0 | 0 |

</details>

### 5.4 Strict calibration curves

| Family | Merged count interval | Result across all strata |
| --- | --- | --- |
| Staffing pattern | [1, 2) | Fail |
| Staffing pattern | [2, 4) | Fail |
| Staffing pattern | [4, 8) | Fail |
| Staffing pattern | [8, ∞) | Fail |
| Area mix | [1, 2) | Fail |
| Area mix | [2, 4) | Fail |
| Area mix | [4, 8) | Fail |
| Area mix | [8, 16) | Fail |
| Area mix | [16, ∞) | Fail |
| Commuting flow | [1, 2) | Fail |
| Commuting flow | [2, 4) | Fail |
| Commuting flow | [4, 8) | Fail |
| Commuting flow | [8, 16) | Fail |
| Commuting flow | [16, 32) | Fail |
| Commuting flow | [32, 64) | Pass |
| Commuting flow | [64, 128) | Pass |
| Commuting flow | [128, 256) | Pass |
| Commuting flow | [256, 512) | Pass |
| Commuting flow | [512, ∞) | Pass |
| Migration flow | [1, 2) | Fail |
| Migration flow | [2, 4) | Fail |
| Migration flow | [4, 8) | Fail |
| Migration flow | [8, 16) | Fail |
| Migration flow | [16, 32) | Fail |
| Migration flow | [32, ∞) | Pass |

<details>
<summary>Staffing pattern base precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `0def1be0` | `annual_average_total` | [1, 2) | 12,523 | 3 | 0 | 0 | 12,520 | 0.0240% |
| `0def1be0` | `annual_average_total` | [2, 4) | 8,722 | 9 | 0 | 0 | 8,713 | 0.1032% |
| `0def1be0` | `annual_average_total` | [4, 8) | 6,789 | 8 | 0 | 0 | 6,781 | 0.1178% |
| `0def1be0` | `annual_average_total` | [8, 16) | 5,145 | 394 | 0 | 0 | 4,751 | 7.6579% |
| `0def1be0` | `annual_average_total` | [16, 32) | 3,763 | 2,942 | 0 | 0 | 821 | 78.1823% |
| `0def1be0` | `annual_average_total` | [32, 64) | 2,588 | 2,586 | 0 | 0 | 2 | 99.9227% |
| `0def1be0` | `annual_average_total` | [64, 128) | 1,675 | 1,675 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [128, 256) | 973 | 973 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [256, 512) | 525 | 525 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [512, 1,024) | 289 | 289 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [1,024, 2,048) | 139 | 139 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [2,048, 4,096) | 69 | 69 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [4,096, 8,192) | 36 | 36 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [8,192, 16,384) | 12 | 12 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [16,384, 32,768) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `annual_average_total` | [32,768, 65,536) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [1, 2) | 12,523 | 3 | 0 | 0 | 12,520 | 0.0240% |
| `0def1be0` | `forward_share` | [2, 4) | 8,722 | 9 | 0 | 0 | 8,713 | 0.1032% |
| `0def1be0` | `forward_share` | [4, 8) | 6,789 | 8 | 0 | 0 | 6,781 | 0.1178% |
| `0def1be0` | `forward_share` | [8, 16) | 5,145 | 406 | 0 | 0 | 4,739 | 7.8912% |
| `0def1be0` | `forward_share` | [16, 32) | 3,763 | 2,953 | 0 | 0 | 810 | 78.4746% |
| `0def1be0` | `forward_share` | [32, 64) | 2,588 | 2,586 | 0 | 0 | 2 | 99.9227% |
| `0def1be0` | `forward_share` | [64, 128) | 1,675 | 1,675 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [128, 256) | 973 | 973 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [256, 512) | 525 | 525 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [512, 1,024) | 289 | 289 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [1,024, 2,048) | 139 | 139 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [2,048, 4,096) | 69 | 69 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [4,096, 8,192) | 36 | 36 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [8,192, 16,384) | 12 | 12 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [16,384, 32,768) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `0def1be0` | `forward_share` | [32,768, 65,536) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [1, 2) | 13,665 | 2 | 0 | 0 | 13,663 | 0.0146% |
| `52407c90` | `annual_average_total` | [2, 4) | 9,577 | 8 | 0 | 0 | 9,569 | 0.0835% |
| `52407c90` | `annual_average_total` | [4, 8) | 7,463 | 12 | 0 | 0 | 7,451 | 0.1608% |
| `52407c90` | `annual_average_total` | [8, 16) | 5,751 | 411 | 0 | 0 | 5,340 | 7.1466% |
| `52407c90` | `annual_average_total` | [16, 32) | 4,300 | 3,344 | 0 | 0 | 956 | 77.7674% |
| `52407c90` | `annual_average_total` | [32, 64) | 3,034 | 3,031 | 0 | 0 | 3 | 99.9011% |
| `52407c90` | `annual_average_total` | [64, 128) | 1,973 | 1,973 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [128, 256) | 1,212 | 1,212 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [256, 512) | 646 | 646 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [512, 1,024) | 364 | 364 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [1,024, 2,048) | 180 | 180 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [2,048, 4,096) | 99 | 99 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [4,096, 8,192) | 52 | 52 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [8,192, 16,384) | 19 | 19 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [16,384, 32,768) | 8 | 8 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `annual_average_total` | [32,768, 65,536) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [1, 2) | 13,665 | 2 | 0 | 0 | 13,663 | 0.0146% |
| `52407c90` | `forward_share` | [2, 4) | 9,577 | 8 | 0 | 0 | 9,569 | 0.0835% |
| `52407c90` | `forward_share` | [4, 8) | 7,463 | 12 | 0 | 0 | 7,451 | 0.1608% |
| `52407c90` | `forward_share` | [8, 16) | 5,751 | 419 | 0 | 0 | 5,332 | 7.2857% |
| `52407c90` | `forward_share` | [16, 32) | 4,300 | 3,371 | 0 | 0 | 929 | 78.3953% |
| `52407c90` | `forward_share` | [32, 64) | 3,034 | 3,032 | 0 | 0 | 2 | 99.9341% |
| `52407c90` | `forward_share` | [64, 128) | 1,973 | 1,973 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [128, 256) | 1,212 | 1,212 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [256, 512) | 646 | 646 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [512, 1,024) | 364 | 364 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [1,024, 2,048) | 180 | 180 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [2,048, 4,096) | 99 | 99 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [4,096, 8,192) | 52 | 52 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [8,192, 16,384) | 19 | 19 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [16,384, 32,768) | 8 | 8 | 0 | 0 | 0 | 100.0000% |
| `52407c90` | `forward_share` | [32,768, 65,536) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [1, 2) | 152 | 0 | 0 | 0 | 152 | 0.0000% |
| `8e01bf27` | `annual_average_total` | [2, 4) | 73 | 1 | 0 | 0 | 72 | 1.3699% |
| `8e01bf27` | `annual_average_total` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `8e01bf27` | `annual_average_total` | [8, 16) | 46 | 5 | 0 | 0 | 41 | 10.8696% |
| `8e01bf27` | `annual_average_total` | [16, 32) | 38 | 22 | 0 | 0 | 16 | 57.8947% |
| `8e01bf27` | `annual_average_total` | [32, 64) | 18 | 18 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [64, 128) | 14 | 14 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [128, 256) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [256, 512) | 7 | 7 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [512, 1,024) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [1,024, 2,048) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `annual_average_total` | [4,096, 8,192) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `annual_average_total` | [8,192, 16,384) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `annual_average_total` | [16,384, 32,768) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `annual_average_total` | [32,768, 65,536) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `forward_share` | [1, 2) | 152 | 0 | 0 | 0 | 152 | 0.0000% |
| `8e01bf27` | `forward_share` | [2, 4) | 73 | 1 | 0 | 0 | 72 | 1.3699% |
| `8e01bf27` | `forward_share` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `8e01bf27` | `forward_share` | [8, 16) | 46 | 5 | 0 | 0 | 41 | 10.8696% |
| `8e01bf27` | `forward_share` | [16, 32) | 38 | 23 | 0 | 0 | 15 | 60.5263% |
| `8e01bf27` | `forward_share` | [32, 64) | 18 | 18 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [64, 128) | 14 | 14 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [128, 256) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [256, 512) | 7 | 7 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [512, 1,024) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [1,024, 2,048) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `forward_share` | [4,096, 8,192) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `forward_share` | [8,192, 16,384) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `8e01bf27` | `forward_share` | [16,384, 32,768) | 0 | 0 | 0 | 0 | 0 | — |
| `8e01bf27` | `forward_share` | [32,768, 65,536) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `annual_average_total` | [1, 2) | 139 | 0 | 0 | 0 | 139 | 0.0000% |
| `ab24c89a` | `annual_average_total` | [2, 4) | 65 | 1 | 0 | 0 | 64 | 1.5385% |
| `ab24c89a` | `annual_average_total` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `ab24c89a` | `annual_average_total` | [8, 16) | 47 | 4 | 0 | 0 | 43 | 8.5106% |
| `ab24c89a` | `annual_average_total` | [16, 32) | 30 | 20 | 0 | 0 | 10 | 66.6667% |
| `ab24c89a` | `annual_average_total` | [32, 64) | 19 | 19 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [64, 128) | 13 | 13 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [128, 256) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [256, 512) | 8 | 8 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [512, 1,024) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [1,024, 2,048) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `annual_average_total` | [4,096, 8,192) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `annual_average_total` | [8,192, 16,384) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `annual_average_total` | [16,384, 32,768) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `annual_average_total` | [32,768, 65,536) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `forward_share` | [1, 2) | 139 | 0 | 0 | 0 | 139 | 0.0000% |
| `ab24c89a` | `forward_share` | [2, 4) | 65 | 1 | 0 | 0 | 64 | 1.5385% |
| `ab24c89a` | `forward_share` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `ab24c89a` | `forward_share` | [8, 16) | 47 | 4 | 0 | 0 | 43 | 8.5106% |
| `ab24c89a` | `forward_share` | [16, 32) | 30 | 21 | 0 | 0 | 9 | 70.0000% |
| `ab24c89a` | `forward_share` | [32, 64) | 19 | 19 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [64, 128) | 13 | 13 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [128, 256) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [256, 512) | 8 | 8 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [512, 1,024) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [1,024, 2,048) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `forward_share` | [4,096, 8,192) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `ab24c89a` | `forward_share` | [8,192, 16,384) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `forward_share` | [16,384, 32,768) | 0 | 0 | 0 | 0 | 0 | — |
| `ab24c89a` | `forward_share` | [32,768, 65,536) | 0 | 0 | 0 | 0 | 0 | — |

</details>

<details>
<summary>Staffing pattern merged precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `0def1be0` | `annual_average_total` | [1, 2) | 12,523 | 3 | 0 | 0 | 12,520 | 0.0240% |
| `0def1be0` | `annual_average_total` | [2, 4) | 8,722 | 9 | 0 | 0 | 8,713 | 0.1032% |
| `0def1be0` | `annual_average_total` | [4, 8) | 6,789 | 8 | 0 | 0 | 6,781 | 0.1178% |
| `0def1be0` | `annual_average_total` | [8, ∞) | 15,217 | 9,643 | 0 | 0 | 5,574 | 63.3699% |
| `0def1be0` | `forward_share` | [1, 2) | 12,523 | 3 | 0 | 0 | 12,520 | 0.0240% |
| `0def1be0` | `forward_share` | [2, 4) | 8,722 | 9 | 0 | 0 | 8,713 | 0.1032% |
| `0def1be0` | `forward_share` | [4, 8) | 6,789 | 8 | 0 | 0 | 6,781 | 0.1178% |
| `0def1be0` | `forward_share` | [8, ∞) | 15,217 | 9,666 | 0 | 0 | 5,551 | 63.5211% |
| `52407c90` | `annual_average_total` | [1, 2) | 13,665 | 2 | 0 | 0 | 13,663 | 0.0146% |
| `52407c90` | `annual_average_total` | [2, 4) | 9,577 | 8 | 0 | 0 | 9,569 | 0.0835% |
| `52407c90` | `annual_average_total` | [4, 8) | 7,463 | 12 | 0 | 0 | 7,451 | 0.1608% |
| `52407c90` | `annual_average_total` | [8, ∞) | 17,640 | 11,341 | 0 | 0 | 6,299 | 64.2914% |
| `52407c90` | `forward_share` | [1, 2) | 13,665 | 2 | 0 | 0 | 13,663 | 0.0146% |
| `52407c90` | `forward_share` | [2, 4) | 9,577 | 8 | 0 | 0 | 9,569 | 0.0835% |
| `52407c90` | `forward_share` | [4, 8) | 7,463 | 12 | 0 | 0 | 7,451 | 0.1608% |
| `52407c90` | `forward_share` | [8, ∞) | 17,640 | 11,377 | 0 | 0 | 6,263 | 64.4955% |
| `8e01bf27` | `annual_average_total` | [1, 2) | 152 | 0 | 0 | 0 | 152 | 0.0000% |
| `8e01bf27` | `annual_average_total` | [2, 4) | 73 | 1 | 0 | 0 | 72 | 1.3699% |
| `8e01bf27` | `annual_average_total` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `8e01bf27` | `annual_average_total` | [8, ∞) | 134 | 77 | 0 | 0 | 57 | 57.4627% |
| `8e01bf27` | `forward_share` | [1, 2) | 152 | 0 | 0 | 0 | 152 | 0.0000% |
| `8e01bf27` | `forward_share` | [2, 4) | 73 | 1 | 0 | 0 | 72 | 1.3699% |
| `8e01bf27` | `forward_share` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `8e01bf27` | `forward_share` | [8, ∞) | 134 | 78 | 0 | 0 | 56 | 58.2090% |
| `ab24c89a` | `annual_average_total` | [1, 2) | 139 | 0 | 0 | 0 | 139 | 0.0000% |
| `ab24c89a` | `annual_average_total` | [2, 4) | 65 | 1 | 0 | 0 | 64 | 1.5385% |
| `ab24c89a` | `annual_average_total` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `ab24c89a` | `annual_average_total` | [8, ∞) | 126 | 73 | 0 | 0 | 53 | 57.9365% |
| `ab24c89a` | `forward_share` | [1, 2) | 139 | 0 | 0 | 0 | 139 | 0.0000% |
| `ab24c89a` | `forward_share` | [2, 4) | 65 | 1 | 0 | 0 | 64 | 1.5385% |
| `ab24c89a` | `forward_share` | [4, 8) | 59 | 0 | 0 | 0 | 59 | 0.0000% |
| `ab24c89a` | `forward_share` | [8, ∞) | 126 | 74 | 0 | 0 | 52 | 58.7302% |

</details>

<details>
<summary>Area mix base precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | [1, 2) | 67,162 | 23 | 0 | 0 | 67,139 | 0.0342% |
| `03c4e852` | `annual_average_total` | [2, 4) | 53,967 | 25 | 0 | 0 | 53,942 | 0.0463% |
| `03c4e852` | `annual_average_total` | [4, 8) | 36,503 | 15 | 0 | 0 | 36,488 | 0.0411% |
| `03c4e852` | `annual_average_total` | [8, 16) | 21,801 | 1,343 | 0 | 0 | 20,458 | 6.1603% |
| `03c4e852` | `annual_average_total` | [16, 32) | 10,487 | 7,951 | 0 | 0 | 2,536 | 75.8177% |
| `03c4e852` | `annual_average_total` | [32, 64) | 4,017 | 4,009 | 0 | 0 | 8 | 99.8008% |
| `03c4e852` | `annual_average_total` | [64, 128) | 1,433 | 1,433 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `annual_average_total` | [128, 256) | 441 | 441 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `annual_average_total` | [256, 512) | 123 | 123 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `annual_average_total` | [512, 1,024) | 17 | 17 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `annual_average_total` | [1,024, 2,048) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `03c4e852` | `forward_share` | [1, 2) | 67,162 | 22 | 0 | 0 | 67,140 | 0.0328% |
| `03c4e852` | `forward_share` | [2, 4) | 53,967 | 23 | 0 | 0 | 53,944 | 0.0426% |
| `03c4e852` | `forward_share` | [4, 8) | 36,503 | 15 | 0 | 0 | 36,488 | 0.0411% |
| `03c4e852` | `forward_share` | [8, 16) | 21,801 | 1,418 | 0 | 0 | 20,383 | 6.5043% |
| `03c4e852` | `forward_share` | [16, 32) | 10,487 | 8,086 | 0 | 0 | 2,401 | 77.1050% |
| `03c4e852` | `forward_share` | [32, 64) | 4,017 | 4,012 | 0 | 0 | 5 | 99.8755% |
| `03c4e852` | `forward_share` | [64, 128) | 1,433 | 1,433 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `forward_share` | [128, 256) | 441 | 441 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `forward_share` | [256, 512) | 123 | 123 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `forward_share` | [512, 1,024) | 17 | 17 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `forward_share` | [1,024, 2,048) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `03c4e852` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `1d7f8131` | `annual_average_total` | [1, 2) | 86,858 | 33 | 0 | 0 | 86,825 | 0.0380% |
| `1d7f8131` | `annual_average_total` | [2, 4) | 63,792 | 30 | 0 | 0 | 63,762 | 0.0470% |
| `1d7f8131` | `annual_average_total` | [4, 8) | 41,060 | 23 | 0 | 0 | 41,037 | 0.0560% |
| `1d7f8131` | `annual_average_total` | [8, 16) | 23,423 | 1,511 | 0 | 0 | 21,912 | 6.4509% |
| `1d7f8131` | `annual_average_total` | [16, 32) | 11,645 | 8,820 | 0 | 0 | 2,825 | 75.7407% |
| `1d7f8131` | `annual_average_total` | [32, 64) | 4,479 | 4,469 | 0 | 0 | 10 | 99.7767% |
| `1d7f8131` | `annual_average_total` | [64, 128) | 1,625 | 1,625 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `annual_average_total` | [128, 256) | 505 | 505 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `annual_average_total` | [256, 512) | 130 | 130 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `annual_average_total` | [512, 1,024) | 23 | 23 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `annual_average_total` | [1,024, 2,048) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `1d7f8131` | `forward_share` | [1, 2) | 86,858 | 32 | 0 | 0 | 86,826 | 0.0368% |
| `1d7f8131` | `forward_share` | [2, 4) | 63,792 | 29 | 0 | 0 | 63,763 | 0.0455% |
| `1d7f8131` | `forward_share` | [4, 8) | 41,060 | 25 | 0 | 0 | 41,035 | 0.0609% |
| `1d7f8131` | `forward_share` | [8, 16) | 23,423 | 1,597 | 0 | 0 | 21,826 | 6.8181% |
| `1d7f8131` | `forward_share` | [16, 32) | 11,645 | 8,925 | 0 | 0 | 2,720 | 76.6423% |
| `1d7f8131` | `forward_share` | [32, 64) | 4,479 | 4,470 | 0 | 0 | 9 | 99.7991% |
| `1d7f8131` | `forward_share` | [64, 128) | 1,625 | 1,625 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `forward_share` | [128, 256) | 505 | 505 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `forward_share` | [256, 512) | 130 | 130 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `forward_share` | [512, 1,024) | 23 | 23 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `forward_share` | [1,024, 2,048) | 4 | 4 | 0 | 0 | 0 | 100.0000% |
| `1d7f8131` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `2e0b2c37` | `annual_average_total` | [1, 2) | 40,723 | 22 | 0 | 0 | 40,701 | 0.0540% |
| `2e0b2c37` | `annual_average_total` | [2, 4) | 37,916 | 19 | 0 | 0 | 37,897 | 0.0501% |
| `2e0b2c37` | `annual_average_total` | [4, 8) | 28,849 | 17 | 0 | 0 | 28,832 | 0.0589% |
| `2e0b2c37` | `annual_average_total` | [8, 16) | 17,949 | 957 | 0 | 0 | 16,992 | 5.3318% |
| `2e0b2c37` | `annual_average_total` | [16, 32) | 9,876 | 7,272 | 0 | 0 | 2,604 | 73.6330% |
| `2e0b2c37` | `annual_average_total` | [32, 64) | 5,145 | 5,122 | 0 | 0 | 23 | 99.5530% |
| `2e0b2c37` | `annual_average_total` | [64, 128) | 2,175 | 2,175 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `annual_average_total` | [128, 256) | 762 | 762 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `annual_average_total` | [256, 512) | 323 | 323 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `annual_average_total` | [512, 1,024) | 75 | 75 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `annual_average_total` | [1,024, 2,048) | 20 | 20 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `annual_average_total` | [2,048, 4,096) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [1, 2) | 40,723 | 22 | 0 | 0 | 40,701 | 0.0540% |
| `2e0b2c37` | `forward_share` | [2, 4) | 37,916 | 19 | 0 | 0 | 37,897 | 0.0501% |
| `2e0b2c37` | `forward_share` | [4, 8) | 28,849 | 16 | 0 | 0 | 28,833 | 0.0555% |
| `2e0b2c37` | `forward_share` | [8, 16) | 17,949 | 998 | 0 | 0 | 16,951 | 5.5602% |
| `2e0b2c37` | `forward_share` | [16, 32) | 9,876 | 7,376 | 0 | 0 | 2,500 | 74.6861% |
| `2e0b2c37` | `forward_share` | [32, 64) | 5,145 | 5,125 | 0 | 0 | 20 | 99.6113% |
| `2e0b2c37` | `forward_share` | [64, 128) | 2,175 | 2,175 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [128, 256) | 762 | 762 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [256, 512) | 323 | 323 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [512, 1,024) | 75 | 75 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [1,024, 2,048) | 20 | 20 | 0 | 0 | 0 | 100.0000% |
| `2e0b2c37` | `forward_share` | [2,048, 4,096) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [1, 2) | 40,841 | 17 | 0 | 0 | 40,824 | 0.0416% |
| `62dc8d65` | `annual_average_total` | [2, 4) | 40,712 | 17 | 0 | 0 | 40,695 | 0.0418% |
| `62dc8d65` | `annual_average_total` | [4, 8) | 33,686 | 19 | 0 | 0 | 33,667 | 0.0564% |
| `62dc8d65` | `annual_average_total` | [8, 16) | 22,051 | 1,147 | 0 | 0 | 20,904 | 5.2016% |
| `62dc8d65` | `annual_average_total` | [16, 32) | 12,203 | 8,873 | 0 | 0 | 3,330 | 72.7116% |
| `62dc8d65` | `annual_average_total` | [32, 64) | 6,648 | 6,623 | 0 | 0 | 25 | 99.6239% |
| `62dc8d65` | `annual_average_total` | [64, 128) | 3,358 | 3,358 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [128, 256) | 1,260 | 1,260 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [256, 512) | 530 | 530 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [512, 1,024) | 145 | 145 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [1,024, 2,048) | 39 | 39 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `annual_average_total` | [2,048, 4,096) | 5 | 5 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [1, 2) | 40,841 | 17 | 0 | 0 | 40,824 | 0.0416% |
| `62dc8d65` | `forward_share` | [2, 4) | 40,712 | 17 | 0 | 0 | 40,695 | 0.0418% |
| `62dc8d65` | `forward_share` | [4, 8) | 33,686 | 18 | 0 | 0 | 33,668 | 0.0534% |
| `62dc8d65` | `forward_share` | [8, 16) | 22,051 | 1,194 | 0 | 0 | 20,857 | 5.4147% |
| `62dc8d65` | `forward_share` | [16, 32) | 12,203 | 9,001 | 0 | 0 | 3,202 | 73.7606% |
| `62dc8d65` | `forward_share` | [32, 64) | 6,648 | 6,623 | 0 | 0 | 25 | 99.6239% |
| `62dc8d65` | `forward_share` | [64, 128) | 3,358 | 3,358 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [128, 256) | 1,260 | 1,260 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [256, 512) | 530 | 530 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [512, 1,024) | 145 | 145 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [1,024, 2,048) | 39 | 39 | 0 | 0 | 0 | 100.0000% |
| `62dc8d65` | `forward_share` | [2,048, 4,096) | 5 | 5 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [1, 2) | 61,038 | 24 | 0 | 0 | 61,014 | 0.0393% |
| `68b87ba1` | `annual_average_total` | [2, 4) | 45,181 | 22 | 0 | 0 | 45,159 | 0.0487% |
| `68b87ba1` | `annual_average_total` | [4, 8) | 29,550 | 14 | 0 | 0 | 29,536 | 0.0474% |
| `68b87ba1` | `annual_average_total` | [8, 16) | 16,658 | 1,022 | 0 | 0 | 15,636 | 6.1352% |
| `68b87ba1` | `annual_average_total` | [16, 32) | 7,783 | 5,930 | 0 | 0 | 1,853 | 76.1917% |
| `68b87ba1` | `annual_average_total` | [32, 64) | 2,943 | 2,941 | 0 | 0 | 2 | 99.9320% |
| `68b87ba1` | `annual_average_total` | [64, 128) | 1,066 | 1,066 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [128, 256) | 326 | 326 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [256, 512) | 81 | 81 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [512, 1,024) | 11 | 11 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [1,024, 2,048) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `68b87ba1` | `forward_share` | [1, 2) | 61,038 | 23 | 0 | 0 | 61,015 | 0.0377% |
| `68b87ba1` | `forward_share` | [2, 4) | 45,181 | 21 | 0 | 0 | 45,160 | 0.0465% |
| `68b87ba1` | `forward_share` | [4, 8) | 29,550 | 14 | 0 | 0 | 29,536 | 0.0474% |
| `68b87ba1` | `forward_share` | [8, 16) | 16,658 | 1,104 | 0 | 0 | 15,554 | 6.6274% |
| `68b87ba1` | `forward_share` | [16, 32) | 7,783 | 6,031 | 0 | 0 | 1,752 | 77.4894% |
| `68b87ba1` | `forward_share` | [32, 64) | 2,943 | 2,941 | 0 | 0 | 2 | 99.9320% |
| `68b87ba1` | `forward_share` | [64, 128) | 1,066 | 1,066 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `forward_share` | [128, 256) | 326 | 326 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `forward_share` | [256, 512) | 81 | 81 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `forward_share` | [512, 1,024) | 11 | 11 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `forward_share` | [1,024, 2,048) | 3 | 3 | 0 | 0 | 0 | 100.0000% |
| `68b87ba1` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `annual_average_total` | [1, 2) | 1,101 | 2 | 0 | 0 | 1,099 | 0.1817% |
| `81caaebe` | `annual_average_total` | [2, 4) | 1,033 | 1 | 0 | 0 | 1,032 | 0.0968% |
| `81caaebe` | `annual_average_total` | [4, 8) | 624 | 0 | 0 | 0 | 624 | 0.0000% |
| `81caaebe` | `annual_average_total` | [8, 16) | 221 | 10 | 0 | 0 | 211 | 4.5249% |
| `81caaebe` | `annual_average_total` | [16, 32) | 113 | 84 | 0 | 0 | 29 | 74.3363% |
| `81caaebe` | `annual_average_total` | [32, 64) | 33 | 33 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `annual_average_total` | [64, 128) | 14 | 14 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `annual_average_total` | [128, 256) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `annual_average_total` | [256, 512) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `annual_average_total` | [512, 1,024) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `annual_average_total` | [1,024, 2,048) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `forward_share` | [1, 2) | 1,101 | 10 | 1 | 46 | 1,044 | 0.9083% |
| `81caaebe` | `forward_share` | [2, 4) | 1,033 | 65 | 0 | 29 | 939 | 6.2924% |
| `81caaebe` | `forward_share` | [4, 8) | 624 | 88 | 0 | 10 | 526 | 14.1026% |
| `81caaebe` | `forward_share` | [8, 16) | 221 | 102 | 0 | 2 | 117 | 46.1538% |
| `81caaebe` | `forward_share` | [16, 32) | 113 | 111 | 0 | 0 | 2 | 98.2301% |
| `81caaebe` | `forward_share` | [32, 64) | 33 | 33 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `forward_share` | [64, 128) | 14 | 14 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `forward_share` | [128, 256) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `81caaebe` | `forward_share` | [256, 512) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `forward_share` | [512, 1,024) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `forward_share` | [1,024, 2,048) | 0 | 0 | 0 | 0 | 0 | — |
| `81caaebe` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `ae8af693` | `annual_average_total` | [1, 2) | 93,452 | 33 | 0 | 0 | 93,419 | 0.0353% |
| `ae8af693` | `annual_average_total` | [2, 4) | 74,647 | 34 | 0 | 0 | 74,613 | 0.0455% |
| `ae8af693` | `annual_average_total` | [4, 8) | 50,745 | 23 | 0 | 0 | 50,722 | 0.0453% |
| `ae8af693` | `annual_average_total` | [8, 16) | 30,863 | 1,999 | 0 | 0 | 28,864 | 6.4770% |
| `ae8af693` | `annual_average_total` | [16, 32) | 16,527 | 12,438 | 0 | 0 | 4,089 | 75.2587% |
| `ae8af693` | `annual_average_total` | [32, 64) | 6,763 | 6,744 | 0 | 0 | 19 | 99.7191% |
| `ae8af693` | `annual_average_total` | [64, 128) | 2,452 | 2,452 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `annual_average_total` | [128, 256) | 797 | 797 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `annual_average_total` | [256, 512) | 213 | 213 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `annual_average_total` | [512, 1,024) | 46 | 46 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `annual_average_total` | [1,024, 2,048) | 9 | 9 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `ae8af693` | `forward_share` | [1, 2) | 93,452 | 32 | 0 | 0 | 93,420 | 0.0342% |
| `ae8af693` | `forward_share` | [2, 4) | 74,647 | 32 | 0 | 0 | 74,615 | 0.0429% |
| `ae8af693` | `forward_share` | [4, 8) | 50,745 | 23 | 0 | 0 | 50,722 | 0.0453% |
| `ae8af693` | `forward_share` | [8, 16) | 30,863 | 2,066 | 0 | 0 | 28,797 | 6.6941% |
| `ae8af693` | `forward_share` | [16, 32) | 16,527 | 12,581 | 0 | 0 | 3,946 | 76.1239% |
| `ae8af693` | `forward_share` | [32, 64) | 6,763 | 6,748 | 0 | 0 | 15 | 99.7782% |
| `ae8af693` | `forward_share` | [64, 128) | 2,452 | 2,452 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `forward_share` | [128, 256) | 797 | 797 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `forward_share` | [256, 512) | 213 | 213 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `forward_share` | [512, 1,024) | 46 | 46 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `forward_share` | [1,024, 2,048) | 9 | 9 | 0 | 0 | 0 | 100.0000% |
| `ae8af693` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `annual_average_total` | [1, 2) | 1,060 | 2 | 0 | 0 | 1,058 | 0.1887% |
| `b5e02fb1` | `annual_average_total` | [2, 4) | 1,097 | 1 | 0 | 0 | 1,096 | 0.0912% |
| `b5e02fb1` | `annual_average_total` | [4, 8) | 822 | 0 | 0 | 0 | 822 | 0.0000% |
| `b5e02fb1` | `annual_average_total` | [8, 16) | 446 | 24 | 0 | 0 | 422 | 5.3812% |
| `b5e02fb1` | `annual_average_total` | [16, 32) | 183 | 139 | 0 | 0 | 44 | 75.9563% |
| `b5e02fb1` | `annual_average_total` | [32, 64) | 69 | 69 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `annual_average_total` | [64, 128) | 20 | 20 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `annual_average_total` | [128, 256) | 6 | 6 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `annual_average_total` | [256, 512) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `annual_average_total` | [512, 1,024) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `annual_average_total` | [1,024, 2,048) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `annual_average_total` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `forward_share` | [1, 2) | 1,060 | 1 | 0 | 7 | 1,052 | 0.0943% |
| `b5e02fb1` | `forward_share` | [2, 4) | 1,097 | 26 | 0 | 8 | 1,063 | 2.3701% |
| `b5e02fb1` | `forward_share` | [4, 8) | 822 | 132 | 0 | 10 | 680 | 16.0584% |
| `b5e02fb1` | `forward_share` | [8, 16) | 446 | 237 | 0 | 1 | 208 | 53.1390% |
| `b5e02fb1` | `forward_share` | [16, 32) | 183 | 175 | 0 | 0 | 8 | 95.6284% |
| `b5e02fb1` | `forward_share` | [32, 64) | 69 | 69 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `forward_share` | [64, 128) | 20 | 20 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `forward_share` | [128, 256) | 6 | 6 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `forward_share` | [256, 512) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `b5e02fb1` | `forward_share` | [512, 1,024) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `forward_share` | [1,024, 2,048) | 0 | 0 | 0 | 0 | 0 | — |
| `b5e02fb1` | `forward_share` | [2,048, 4,096) | 0 | 0 | 0 | 0 | 0 | — |

</details>

<details>
<summary>Area mix merged precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `03c4e852` | `annual_average_total` | [1, 2) | 67,162 | 23 | 0 | 0 | 67,139 | 0.0342% |
| `03c4e852` | `annual_average_total` | [2, 4) | 53,967 | 25 | 0 | 0 | 53,942 | 0.0463% |
| `03c4e852` | `annual_average_total` | [4, 8) | 36,503 | 15 | 0 | 0 | 36,488 | 0.0411% |
| `03c4e852` | `annual_average_total` | [8, 16) | 21,801 | 1,343 | 0 | 0 | 20,458 | 6.1603% |
| `03c4e852` | `annual_average_total` | [16, ∞) | 16,522 | 13,978 | 0 | 0 | 2,544 | 84.6023% |
| `03c4e852` | `forward_share` | [1, 2) | 67,162 | 22 | 0 | 0 | 67,140 | 0.0328% |
| `03c4e852` | `forward_share` | [2, 4) | 53,967 | 23 | 0 | 0 | 53,944 | 0.0426% |
| `03c4e852` | `forward_share` | [4, 8) | 36,503 | 15 | 0 | 0 | 36,488 | 0.0411% |
| `03c4e852` | `forward_share` | [8, 16) | 21,801 | 1,418 | 0 | 0 | 20,383 | 6.5043% |
| `03c4e852` | `forward_share` | [16, ∞) | 16,522 | 14,116 | 0 | 0 | 2,406 | 85.4376% |
| `1d7f8131` | `annual_average_total` | [1, 2) | 86,858 | 33 | 0 | 0 | 86,825 | 0.0380% |
| `1d7f8131` | `annual_average_total` | [2, 4) | 63,792 | 30 | 0 | 0 | 63,762 | 0.0470% |
| `1d7f8131` | `annual_average_total` | [4, 8) | 41,060 | 23 | 0 | 0 | 41,037 | 0.0560% |
| `1d7f8131` | `annual_average_total` | [8, 16) | 23,423 | 1,511 | 0 | 0 | 21,912 | 6.4509% |
| `1d7f8131` | `annual_average_total` | [16, ∞) | 18,411 | 15,576 | 0 | 0 | 2,835 | 84.6016% |
| `1d7f8131` | `forward_share` | [1, 2) | 86,858 | 32 | 0 | 0 | 86,826 | 0.0368% |
| `1d7f8131` | `forward_share` | [2, 4) | 63,792 | 29 | 0 | 0 | 63,763 | 0.0455% |
| `1d7f8131` | `forward_share` | [4, 8) | 41,060 | 25 | 0 | 0 | 41,035 | 0.0609% |
| `1d7f8131` | `forward_share` | [8, 16) | 23,423 | 1,597 | 0 | 0 | 21,826 | 6.8181% |
| `1d7f8131` | `forward_share` | [16, ∞) | 18,411 | 15,682 | 0 | 0 | 2,729 | 85.1773% |
| `2e0b2c37` | `annual_average_total` | [1, 2) | 40,723 | 22 | 0 | 0 | 40,701 | 0.0540% |
| `2e0b2c37` | `annual_average_total` | [2, 4) | 37,916 | 19 | 0 | 0 | 37,897 | 0.0501% |
| `2e0b2c37` | `annual_average_total` | [4, 8) | 28,849 | 17 | 0 | 0 | 28,832 | 0.0589% |
| `2e0b2c37` | `annual_average_total` | [8, 16) | 17,949 | 957 | 0 | 0 | 16,992 | 5.3318% |
| `2e0b2c37` | `annual_average_total` | [16, ∞) | 18,379 | 15,752 | 0 | 0 | 2,627 | 85.7065% |
| `2e0b2c37` | `forward_share` | [1, 2) | 40,723 | 22 | 0 | 0 | 40,701 | 0.0540% |
| `2e0b2c37` | `forward_share` | [2, 4) | 37,916 | 19 | 0 | 0 | 37,897 | 0.0501% |
| `2e0b2c37` | `forward_share` | [4, 8) | 28,849 | 16 | 0 | 0 | 28,833 | 0.0555% |
| `2e0b2c37` | `forward_share` | [8, 16) | 17,949 | 998 | 0 | 0 | 16,951 | 5.5602% |
| `2e0b2c37` | `forward_share` | [16, ∞) | 18,379 | 15,859 | 0 | 0 | 2,520 | 86.2887% |
| `62dc8d65` | `annual_average_total` | [1, 2) | 40,841 | 17 | 0 | 0 | 40,824 | 0.0416% |
| `62dc8d65` | `annual_average_total` | [2, 4) | 40,712 | 17 | 0 | 0 | 40,695 | 0.0418% |
| `62dc8d65` | `annual_average_total` | [4, 8) | 33,686 | 19 | 0 | 0 | 33,667 | 0.0564% |
| `62dc8d65` | `annual_average_total` | [8, 16) | 22,051 | 1,147 | 0 | 0 | 20,904 | 5.2016% |
| `62dc8d65` | `annual_average_total` | [16, ∞) | 24,188 | 20,833 | 0 | 0 | 3,355 | 86.1295% |
| `62dc8d65` | `forward_share` | [1, 2) | 40,841 | 17 | 0 | 0 | 40,824 | 0.0416% |
| `62dc8d65` | `forward_share` | [2, 4) | 40,712 | 17 | 0 | 0 | 40,695 | 0.0418% |
| `62dc8d65` | `forward_share` | [4, 8) | 33,686 | 18 | 0 | 0 | 33,668 | 0.0534% |
| `62dc8d65` | `forward_share` | [8, 16) | 22,051 | 1,194 | 0 | 0 | 20,857 | 5.4147% |
| `62dc8d65` | `forward_share` | [16, ∞) | 24,188 | 20,961 | 0 | 0 | 3,227 | 86.6587% |
| `68b87ba1` | `annual_average_total` | [1, 2) | 61,038 | 24 | 0 | 0 | 61,014 | 0.0393% |
| `68b87ba1` | `annual_average_total` | [2, 4) | 45,181 | 22 | 0 | 0 | 45,159 | 0.0487% |
| `68b87ba1` | `annual_average_total` | [4, 8) | 29,550 | 14 | 0 | 0 | 29,536 | 0.0474% |
| `68b87ba1` | `annual_average_total` | [8, 16) | 16,658 | 1,022 | 0 | 0 | 15,636 | 6.1352% |
| `68b87ba1` | `annual_average_total` | [16, ∞) | 12,213 | 10,358 | 0 | 0 | 1,855 | 84.8113% |
| `68b87ba1` | `forward_share` | [1, 2) | 61,038 | 23 | 0 | 0 | 61,015 | 0.0377% |
| `68b87ba1` | `forward_share` | [2, 4) | 45,181 | 21 | 0 | 0 | 45,160 | 0.0465% |
| `68b87ba1` | `forward_share` | [4, 8) | 29,550 | 14 | 0 | 0 | 29,536 | 0.0474% |
| `68b87ba1` | `forward_share` | [8, 16) | 16,658 | 1,104 | 0 | 0 | 15,554 | 6.6274% |
| `68b87ba1` | `forward_share` | [16, ∞) | 12,213 | 10,459 | 0 | 0 | 1,754 | 85.6383% |
| `81caaebe` | `annual_average_total` | [1, 2) | 1,101 | 2 | 0 | 0 | 1,099 | 0.1817% |
| `81caaebe` | `annual_average_total` | [2, 4) | 1,033 | 1 | 0 | 0 | 1,032 | 0.0968% |
| `81caaebe` | `annual_average_total` | [4, 8) | 624 | 0 | 0 | 0 | 624 | 0.0000% |
| `81caaebe` | `annual_average_total` | [8, 16) | 221 | 10 | 0 | 0 | 211 | 4.5249% |
| `81caaebe` | `annual_average_total` | [16, ∞) | 161 | 132 | 0 | 0 | 29 | 81.9876% |
| `81caaebe` | `forward_share` | [1, 2) | 1,101 | 10 | 1 | 46 | 1,044 | 0.9083% |
| `81caaebe` | `forward_share` | [2, 4) | 1,033 | 65 | 0 | 29 | 939 | 6.2924% |
| `81caaebe` | `forward_share` | [4, 8) | 624 | 88 | 0 | 10 | 526 | 14.1026% |
| `81caaebe` | `forward_share` | [8, 16) | 221 | 102 | 0 | 2 | 117 | 46.1538% |
| `81caaebe` | `forward_share` | [16, ∞) | 161 | 159 | 0 | 0 | 2 | 98.7578% |
| `ae8af693` | `annual_average_total` | [1, 2) | 93,452 | 33 | 0 | 0 | 93,419 | 0.0353% |
| `ae8af693` | `annual_average_total` | [2, 4) | 74,647 | 34 | 0 | 0 | 74,613 | 0.0455% |
| `ae8af693` | `annual_average_total` | [4, 8) | 50,745 | 23 | 0 | 0 | 50,722 | 0.0453% |
| `ae8af693` | `annual_average_total` | [8, 16) | 30,863 | 1,999 | 0 | 0 | 28,864 | 6.4770% |
| `ae8af693` | `annual_average_total` | [16, ∞) | 26,807 | 22,699 | 0 | 0 | 4,108 | 84.6756% |
| `ae8af693` | `forward_share` | [1, 2) | 93,452 | 32 | 0 | 0 | 93,420 | 0.0342% |
| `ae8af693` | `forward_share` | [2, 4) | 74,647 | 32 | 0 | 0 | 74,615 | 0.0429% |
| `ae8af693` | `forward_share` | [4, 8) | 50,745 | 23 | 0 | 0 | 50,722 | 0.0453% |
| `ae8af693` | `forward_share` | [8, 16) | 30,863 | 2,066 | 0 | 0 | 28,797 | 6.6941% |
| `ae8af693` | `forward_share` | [16, ∞) | 26,807 | 22,846 | 0 | 0 | 3,961 | 85.2240% |
| `b5e02fb1` | `annual_average_total` | [1, 2) | 1,060 | 2 | 0 | 0 | 1,058 | 0.1887% |
| `b5e02fb1` | `annual_average_total` | [2, 4) | 1,097 | 1 | 0 | 0 | 1,096 | 0.0912% |
| `b5e02fb1` | `annual_average_total` | [4, 8) | 822 | 0 | 0 | 0 | 822 | 0.0000% |
| `b5e02fb1` | `annual_average_total` | [8, 16) | 446 | 24 | 0 | 0 | 422 | 5.3812% |
| `b5e02fb1` | `annual_average_total` | [16, ∞) | 279 | 235 | 0 | 0 | 44 | 84.2294% |
| `b5e02fb1` | `forward_share` | [1, 2) | 1,060 | 1 | 0 | 7 | 1,052 | 0.0943% |
| `b5e02fb1` | `forward_share` | [2, 4) | 1,097 | 26 | 0 | 8 | 1,063 | 2.3701% |
| `b5e02fb1` | `forward_share` | [4, 8) | 822 | 132 | 0 | 10 | 680 | 16.0584% |
| `b5e02fb1` | `forward_share` | [8, 16) | 446 | 237 | 0 | 1 | 208 | 53.1390% |
| `b5e02fb1` | `forward_share` | [16, ∞) | 279 | 271 | 0 | 0 | 8 | 97.1326% |

</details>

<details>
<summary>Commuting flow base precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `150b962c` | `annual_average_total` | [1, 2) | 19,686 | 97 | 0 | 0 | 19,589 | 0.4927% |
| `150b962c` | `annual_average_total` | [2, 4) | 5,910 | 12 | 0 | 0 | 5,898 | 0.2030% |
| `150b962c` | `annual_average_total` | [4, 8) | 3,370 | 1 | 0 | 0 | 3,369 | 0.0297% |
| `150b962c` | `annual_average_total` | [8, 16) | 2,756 | 199 | 0 | 0 | 2,557 | 7.2206% |
| `150b962c` | `annual_average_total` | [16, 32) | 2,246 | 1,705 | 0 | 0 | 541 | 75.9127% |
| `150b962c` | `annual_average_total` | [32, 64) | 1,597 | 1,587 | 0 | 0 | 10 | 99.3738% |
| `150b962c` | `annual_average_total` | [64, 128) | 1,030 | 1,030 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [128, 256) | 858 | 858 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [256, 512) | 1,533 | 1,533 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [512, 1,024) | 611 | 611 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [1,024, 2,048) | 11 | 11 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [1, 2) | 19,686 | 94 | 0 | 0 | 19,592 | 0.4775% |
| `150b962c` | `forward_share` | [2, 4) | 5,910 | 11 | 0 | 0 | 5,899 | 0.1861% |
| `150b962c` | `forward_share` | [4, 8) | 3,370 | 1 | 0 | 0 | 3,369 | 0.0297% |
| `150b962c` | `forward_share` | [8, 16) | 2,756 | 232 | 0 | 0 | 2,524 | 8.4180% |
| `150b962c` | `forward_share` | [16, 32) | 2,246 | 1,743 | 0 | 0 | 503 | 77.6046% |
| `150b962c` | `forward_share` | [32, 64) | 1,597 | 1,589 | 0 | 0 | 8 | 99.4991% |
| `150b962c` | `forward_share` | [64, 128) | 1,030 | 1,030 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [128, 256) | 858 | 858 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [256, 512) | 1,533 | 1,533 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [512, 1,024) | 611 | 611 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [1,024, 2,048) | 11 | 11 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [1, 2) | 23,060 | 107 | 0 | 0 | 22,953 | 0.4640% |
| `8d38d5d4` | `annual_average_total` | [2, 4) | 6,796 | 13 | 0 | 0 | 6,783 | 0.1913% |
| `8d38d5d4` | `annual_average_total` | [4, 8) | 3,575 | 0 | 0 | 0 | 3,575 | 0.0000% |
| `8d38d5d4` | `annual_average_total` | [8, 16) | 2,936 | 224 | 0 | 0 | 2,712 | 7.6294% |
| `8d38d5d4` | `annual_average_total` | [16, 32) | 2,457 | 1,817 | 0 | 0 | 640 | 73.9520% |
| `8d38d5d4` | `annual_average_total` | [32, 64) | 1,921 | 1,911 | 0 | 0 | 10 | 99.4794% |
| `8d38d5d4` | `annual_average_total` | [64, 128) | 1,154 | 1,154 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [128, 256) | 801 | 801 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [256, 512) | 1,140 | 1,140 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [512, 1,024) | 1,305 | 1,305 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [1,024, 2,048) | 128 | 128 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [1, 2) | 23,060 | 104 | 0 | 0 | 22,956 | 0.4510% |
| `8d38d5d4` | `forward_share` | [2, 4) | 6,796 | 13 | 0 | 0 | 6,783 | 0.1913% |
| `8d38d5d4` | `forward_share` | [4, 8) | 3,575 | 0 | 0 | 0 | 3,575 | 0.0000% |
| `8d38d5d4` | `forward_share` | [8, 16) | 2,936 | 243 | 0 | 0 | 2,693 | 8.2766% |
| `8d38d5d4` | `forward_share` | [16, 32) | 2,457 | 1,843 | 0 | 0 | 614 | 75.0102% |
| `8d38d5d4` | `forward_share` | [32, 64) | 1,921 | 1,912 | 0 | 0 | 9 | 99.5315% |
| `8d38d5d4` | `forward_share` | [64, 128) | 1,154 | 1,154 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [128, 256) | 801 | 801 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [256, 512) | 1,140 | 1,140 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [512, 1,024) | 1,305 | 1,305 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [1,024, 2,048) | 128 | 128 | 0 | 0 | 0 | 100.0000% |

</details>

<details>
<summary>Commuting flow merged precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `150b962c` | `annual_average_total` | [1, 2) | 19,686 | 97 | 0 | 0 | 19,589 | 0.4927% |
| `150b962c` | `annual_average_total` | [2, 4) | 5,910 | 12 | 0 | 0 | 5,898 | 0.2030% |
| `150b962c` | `annual_average_total` | [4, 8) | 3,370 | 1 | 0 | 0 | 3,369 | 0.0297% |
| `150b962c` | `annual_average_total` | [8, 16) | 2,756 | 199 | 0 | 0 | 2,557 | 7.2206% |
| `150b962c` | `annual_average_total` | [16, 32) | 2,246 | 1,705 | 0 | 0 | 541 | 75.9127% |
| `150b962c` | `annual_average_total` | [32, 64) | 1,597 | 1,587 | 0 | 0 | 10 | 99.3738% |
| `150b962c` | `annual_average_total` | [64, 128) | 1,030 | 1,030 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [128, 256) | 858 | 858 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [256, 512) | 1,533 | 1,533 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `annual_average_total` | [512, ∞) | 622 | 622 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [1, 2) | 19,686 | 94 | 0 | 0 | 19,592 | 0.4775% |
| `150b962c` | `forward_share` | [2, 4) | 5,910 | 11 | 0 | 0 | 5,899 | 0.1861% |
| `150b962c` | `forward_share` | [4, 8) | 3,370 | 1 | 0 | 0 | 3,369 | 0.0297% |
| `150b962c` | `forward_share` | [8, 16) | 2,756 | 232 | 0 | 0 | 2,524 | 8.4180% |
| `150b962c` | `forward_share` | [16, 32) | 2,246 | 1,743 | 0 | 0 | 503 | 77.6046% |
| `150b962c` | `forward_share` | [32, 64) | 1,597 | 1,589 | 0 | 0 | 8 | 99.4991% |
| `150b962c` | `forward_share` | [64, 128) | 1,030 | 1,030 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [128, 256) | 858 | 858 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [256, 512) | 1,533 | 1,533 | 0 | 0 | 0 | 100.0000% |
| `150b962c` | `forward_share` | [512, ∞) | 622 | 622 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [1, 2) | 23,060 | 107 | 0 | 0 | 22,953 | 0.4640% |
| `8d38d5d4` | `annual_average_total` | [2, 4) | 6,796 | 13 | 0 | 0 | 6,783 | 0.1913% |
| `8d38d5d4` | `annual_average_total` | [4, 8) | 3,575 | 0 | 0 | 0 | 3,575 | 0.0000% |
| `8d38d5d4` | `annual_average_total` | [8, 16) | 2,936 | 224 | 0 | 0 | 2,712 | 7.6294% |
| `8d38d5d4` | `annual_average_total` | [16, 32) | 2,457 | 1,817 | 0 | 0 | 640 | 73.9520% |
| `8d38d5d4` | `annual_average_total` | [32, 64) | 1,921 | 1,911 | 0 | 0 | 10 | 99.4794% |
| `8d38d5d4` | `annual_average_total` | [64, 128) | 1,154 | 1,154 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [128, 256) | 801 | 801 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [256, 512) | 1,140 | 1,140 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `annual_average_total` | [512, ∞) | 1,433 | 1,433 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [1, 2) | 23,060 | 104 | 0 | 0 | 22,956 | 0.4510% |
| `8d38d5d4` | `forward_share` | [2, 4) | 6,796 | 13 | 0 | 0 | 6,783 | 0.1913% |
| `8d38d5d4` | `forward_share` | [4, 8) | 3,575 | 0 | 0 | 0 | 3,575 | 0.0000% |
| `8d38d5d4` | `forward_share` | [8, 16) | 2,936 | 243 | 0 | 0 | 2,693 | 8.2766% |
| `8d38d5d4` | `forward_share` | [16, 32) | 2,457 | 1,843 | 0 | 0 | 614 | 75.0102% |
| `8d38d5d4` | `forward_share` | [32, 64) | 1,921 | 1,912 | 0 | 0 | 9 | 99.5315% |
| `8d38d5d4` | `forward_share` | [64, 128) | 1,154 | 1,154 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [128, 256) | 801 | 801 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [256, 512) | 1,140 | 1,140 | 0 | 0 | 0 | 100.0000% |
| `8d38d5d4` | `forward_share` | [512, ∞) | 1,433 | 1,433 | 0 | 0 | 0 | 100.0000% |

</details>

<details>
<summary>Migration flow base precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `6dba2820` | `annual_average_total` | [1, 2) | 19,003 | 314 | 0 | 0 | 18,689 | 1.6524% |
| `6dba2820` | `annual_average_total` | [2, 4) | 7,992 | 51 | 0 | 0 | 7,941 | 0.6381% |
| `6dba2820` | `annual_average_total` | [4, 8) | 1,776 | 2 | 0 | 0 | 1,774 | 0.1126% |
| `6dba2820` | `annual_average_total` | [8, 16) | 869 | 16 | 0 | 0 | 853 | 1.8412% |
| `6dba2820` | `annual_average_total` | [16, 32) | 1,242 | 594 | 0 | 0 | 648 | 47.8261% |
| `6dba2820` | `annual_average_total` | [32, 64) | 689 | 662 | 0 | 0 | 27 | 96.0813% |
| `6dba2820` | `annual_average_total` | [64, 128) | 79 | 79 | 0 | 0 | 0 | 100.0000% |
| `6dba2820` | `annual_average_total` | [128, 256) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `6dba2820` | `forward_share` | [1, 2) | 19,003 | 265 | 0 | 0 | 18,738 | 1.3945% |
| `6dba2820` | `forward_share` | [2, 4) | 7,992 | 44 | 0 | 0 | 7,948 | 0.5506% |
| `6dba2820` | `forward_share` | [4, 8) | 1,776 | 5 | 0 | 0 | 1,771 | 0.2815% |
| `6dba2820` | `forward_share` | [8, 16) | 869 | 63 | 0 | 0 | 806 | 7.2497% |
| `6dba2820` | `forward_share` | [16, 32) | 1,242 | 832 | 0 | 0 | 410 | 66.9887% |
| `6dba2820` | `forward_share` | [32, 64) | 689 | 674 | 0 | 0 | 15 | 97.8229% |
| `6dba2820` | `forward_share` | [64, 128) | 79 | 79 | 0 | 0 | 0 | 100.0000% |
| `6dba2820` | `forward_share` | [128, 256) | 2 | 2 | 0 | 0 | 0 | 100.0000% |
| `9c1a4689` | `annual_average_total` | [1, 2) | 16,839 | 282 | 0 | 0 | 16,557 | 1.6747% |
| `9c1a4689` | `annual_average_total` | [2, 4) | 6,189 | 44 | 0 | 0 | 6,145 | 0.7109% |
| `9c1a4689` | `annual_average_total` | [4, 8) | 1,420 | 3 | 0 | 0 | 1,417 | 0.2113% |
| `9c1a4689` | `annual_average_total` | [8, 16) | 1,011 | 31 | 0 | 0 | 980 | 3.0663% |
| `9c1a4689` | `annual_average_total` | [16, 32) | 1,171 | 552 | 0 | 0 | 619 | 47.1392% |
| `9c1a4689` | `annual_average_total` | [32, 64) | 365 | 356 | 0 | 0 | 9 | 97.5342% |
| `9c1a4689` | `annual_average_total` | [64, 128) | 31 | 31 | 0 | 0 | 0 | 100.0000% |
| `9c1a4689` | `annual_average_total` | [128, 256) | 1 | 1 | 0 | 0 | 0 | 100.0000% |
| `9c1a4689` | `forward_share` | [1, 2) | 16,839 | 225 | 0 | 0 | 16,614 | 1.3362% |
| `9c1a4689` | `forward_share` | [2, 4) | 6,189 | 39 | 0 | 0 | 6,150 | 0.6302% |
| `9c1a4689` | `forward_share` | [4, 8) | 1,420 | 8 | 0 | 0 | 1,412 | 0.5634% |
| `9c1a4689` | `forward_share` | [8, 16) | 1,011 | 155 | 0 | 0 | 856 | 15.3314% |
| `9c1a4689` | `forward_share` | [16, 32) | 1,171 | 811 | 0 | 0 | 360 | 69.2570% |
| `9c1a4689` | `forward_share` | [32, 64) | 365 | 360 | 0 | 0 | 5 | 98.6301% |
| `9c1a4689` | `forward_share` | [64, 128) | 31 | 31 | 0 | 0 | 0 | 100.0000% |
| `9c1a4689` | `forward_share` | [128, 256) | 1 | 1 | 0 | 0 | 0 | 100.0000% |

</details>

<details>
<summary>Migration flow merged precision</summary>

| Product | Measure | Count interval | Cells | Passes | Undefined SE | Zero SE | RSE above limit | Pass share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `6dba2820` | `annual_average_total` | [1, 2) | 19,003 | 314 | 0 | 0 | 18,689 | 1.6524% |
| `6dba2820` | `annual_average_total` | [2, 4) | 7,992 | 51 | 0 | 0 | 7,941 | 0.6381% |
| `6dba2820` | `annual_average_total` | [4, 8) | 1,776 | 2 | 0 | 0 | 1,774 | 0.1126% |
| `6dba2820` | `annual_average_total` | [8, 16) | 869 | 16 | 0 | 0 | 853 | 1.8412% |
| `6dba2820` | `annual_average_total` | [16, 32) | 1,242 | 594 | 0 | 0 | 648 | 47.8261% |
| `6dba2820` | `annual_average_total` | [32, ∞) | 770 | 743 | 0 | 0 | 27 | 96.4935% |
| `6dba2820` | `forward_share` | [1, 2) | 19,003 | 265 | 0 | 0 | 18,738 | 1.3945% |
| `6dba2820` | `forward_share` | [2, 4) | 7,992 | 44 | 0 | 0 | 7,948 | 0.5506% |
| `6dba2820` | `forward_share` | [4, 8) | 1,776 | 5 | 0 | 0 | 1,771 | 0.2815% |
| `6dba2820` | `forward_share` | [8, 16) | 869 | 63 | 0 | 0 | 806 | 7.2497% |
| `6dba2820` | `forward_share` | [16, 32) | 1,242 | 832 | 0 | 0 | 410 | 66.9887% |
| `6dba2820` | `forward_share` | [32, ∞) | 770 | 755 | 0 | 0 | 15 | 98.0519% |
| `9c1a4689` | `annual_average_total` | [1, 2) | 16,839 | 282 | 0 | 0 | 16,557 | 1.6747% |
| `9c1a4689` | `annual_average_total` | [2, 4) | 6,189 | 44 | 0 | 0 | 6,145 | 0.7109% |
| `9c1a4689` | `annual_average_total` | [4, 8) | 1,420 | 3 | 0 | 0 | 1,417 | 0.2113% |
| `9c1a4689` | `annual_average_total` | [8, 16) | 1,011 | 31 | 0 | 0 | 980 | 3.0663% |
| `9c1a4689` | `annual_average_total` | [16, 32) | 1,171 | 552 | 0 | 0 | 619 | 47.1392% |
| `9c1a4689` | `annual_average_total` | [32, ∞) | 397 | 388 | 0 | 0 | 9 | 97.7330% |
| `9c1a4689` | `forward_share` | [1, 2) | 16,839 | 225 | 0 | 0 | 16,614 | 1.3362% |
| `9c1a4689` | `forward_share` | [2, 4) | 6,189 | 39 | 0 | 0 | 6,150 | 0.6302% |
| `9c1a4689` | `forward_share` | [4, 8) | 1,420 | 8 | 0 | 0 | 1,412 | 0.5634% |
| `9c1a4689` | `forward_share` | [8, 16) | 1,011 | 155 | 0 | 0 | 856 | 15.3314% |
| `9c1a4689` | `forward_share` | [16, 32) | 1,171 | 811 | 0 | 0 | 360 | 69.2570% |
| `9c1a4689` | `forward_share` | [32, ∞) | 397 | 392 | 0 | 0 | 5 | 98.7406% |

</details>

### 5.5 Coverage at a floor of 32

The commuting rows report the adopted floor. The migration rows report the
measured candidate. The denominator group is the distinct typed pair
`(unit_a_type, unit_a)` within one product and measure. A group is retained
if at least one cell clears the floor, so a retained group can contain cells
below the floor. A cell that clears the floor can still fail the RSE criterion.
Counts are kept separate across overlapping views, universes and measures.
Each coverage fraction is retained over published.

| Family | Floor status | Product | Measure | Cells | Unweighted support | Denominator groups | Count pass, precision fail | Count fail, precision pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Commuting flow | Adopted | `150b962c` | `annual_average_total` | 5,640 / 39,608 (14.2395%) | 1,301,539 / 1,432,938 (90.8301%) | 2,462 / 2,462 (100.0000%) | 10 | 2,014 |
| Commuting flow | Adopted | `150b962c` | `forward_share` | 5,640 / 39,608 (14.2395%) | 1,301,539 / 1,432,938 (90.8301%) | 2,462 / 2,462 (100.0000%) | 8 | 2,081 |
| Commuting flow | Adopted | `8d38d5d4` | `annual_average_total` | 6,449 / 45,273 (14.2447%) | 1,830,249 / 1,974,424 (92.6979%) | 2,462 / 2,462 (100.0000%) | 10 | 2,161 |
| Commuting flow | Adopted | `8d38d5d4` | `forward_share` | 6,449 / 45,273 (14.2447%) | 1,830,249 / 1,974,424 (92.6979%) | 2,462 / 2,462 (100.0000%) | 9 | 2,203 |
| Migration flow | Proposed | `6dba2820` | `annual_average_total` | 770 / 31,652 (2.4327%) | 35,130 / 118,442 (29.6601%) | 408 / 1,004 (40.6375%) | 27 | 977 |
| Migration flow | Proposed | `6dba2820` | `forward_share` | 770 / 31,652 (2.4327%) | 35,130 / 118,442 (29.6601%) | 408 / 1,004 (40.6375%) | 15 | 1,209 |
| Migration flow | Proposed | `9c1a4689` | `annual_average_total` | 397 / 27,027 (1.4689%) | 17,249 / 92,005 (18.7479%) | 219 / 1,004 (21.8127%) | 9 | 912 |
| Migration flow | Proposed | `9c1a4689` | `forward_share` | 397 / 27,027 (1.4689%) | 17,249 / 92,005 (18.7479%) | 219 / 1,004 (21.8127%) | 5 | 1,238 |
