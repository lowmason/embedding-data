# Stage 26: sampled independent reconciliation of the Stage 9 ACS targets (r5)

An independent recomputation of 1,492 sampled denominator groups from all 50 products of
`stage9_acs_targets_20261126_r5` equals r5. The full run `stage26_acs_sampled_reconciliation_20261129_r2`
exited 0 with `status: equal` and 0 mismatches. This file records the commands, the counts, the cost
and the limits. It states no cell value.

The run is a sample. It does not replace the full replay or `compare-runs`, which stay deferred
(`specs/deferred_items.md`, section `24-acs-targets-first-build`). See "Not claimed".

## Selected run and hashes

| Item | Value |
| --- | --- |
| Script | `scripts/reconcile_stage9_sample.py` (supervisor `scripts/reconcile_stage9_sample_supervisor.py`) |
| Executing commit | `af8cc34`. `result.json` does not record the tree state. The scripts are byte-identical between `af8cc34` and `4819274`, before the control-directory fix |
| Control directory | `data/derived/acs/target-controls/stage26_acs_sampled_reconciliation_20261129_r2/` |
| Result | `status: equal`, `scope: full`, `seed: 20261128`, `k: 30`, `mismatch_count: 0` |
| Committed copy of `result.json` | `specs/findings/stage-26-acs-targets-sampled-reconciliation-result.json` (a byte copy) |
| SHA-256 of `result.json` | `f46643b808464f76bcfb71fe219f33240c5cef27ac427e079e4b6c66bdbb4d62` |
| SHA-256 of `mismatch-values.json` | `37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570` (a hash only; the file holds no mismatch, stays under `data/` and is never committed) |
| r5 detached pin (`outputs.json`) | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |

## Identity results

All results come from `result.json` of the selected run:

- `pin: pass`, `run_identity: pass`, `request_identity: pass`, `mapping_identity: pass` and
  `membership: pass`. The Stage 8 run is `stage8_acs_mapping_20261018_r7` with its detached pin
  `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4`. The seven-field request is
  `specs/findings/stage-26-r5-request.json`.
- `software_files_checked: 66`, `distributions_differing: []`, `python_matches: true`.
- After the child ended, the parent authenticated the r5 pin again: `post_checks` is
  `{pin: pass, software_differing: []}`.
- Outside the script, `shasum -a 256` of r5's `outputs.json` gives
  `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`, equal to the pin.
- No `*.scratch` directory remains under `data/derived/acs/target-controls/`.
- The one-off check that r5's recorded software list equals `acs_target_inputs.SOFTWARE_FILES`
  printed `66 66 []`.

## Sample design

- Seed `20261128`. Each group's rank is `sha256(f'{seed}:{product_id}:{unit_a_type}:{unit_a}')`.
  A product's draw depends only on its own groups and the seed.
- A group is a `(unit_a_type, unit_a)` pair, the denominator group of Stage 9. The sample, the
  filter and the census all key on the pair, never on `unit_a` alone.
- Each product has `min(30, its group count)` random groups, plus the group with the largest and
  the group with the smallest pooled denominator, plus one group whose `se_status` is not
  `defined`, when the product has one. Four products have only 5 groups (all of them are sampled).
- Totals: 1,492 groups: 1,400 random, 50 largest, 50 smallest and 1 undefined-SE group. In real r5
  only 3 support rows have an `se_status` other than `defined` (`undefined_replicates`), so only
  one sampled group carries that role.
- Detection power: if a fraction p of a product's groups were wrong, k random draws miss all of
  them with probability (1 − p)^k. For p = 10% that is 0.59 at k = 5 and 0.04 at k = 30. The run
  used k = 30. A defect in code that all products share shows in every product, so it is far
  more likely to be seen than a group-local defect.
- The independent calculation is `scripts/stage9_independent_estimates.py`, unchanged, run on the
  persons of the sampled groups (allocated products: on every origin PUMA with a positive factor
  into a sampled group). The classification columns come from Stage 8
  (`stage8_acs_mapping_20261018_r7`), which has its own independent reconciliation. This check is
  therefore independent of the Stage 9 code, not of Stage 8.

## Comparison and census

The script compares four tables in both directions (a row only in r5, a row only in the
independent calculation, a value difference): `target_support`, `replicate_estimates`, the targets
table of the product, and for the `allocated_msa` view `allocation_residuals`. Tolerances are the
existing ones through `reconcile_stage9._field_equal`: shares `1e-12` absolute, allocated values
and SEs `1e-8` absolute plus `1e-12` relative, everything else exact. The group census compares the
set of `(unit_a_type, unit_a)` pairs of the independent calculation with those of r5's
`target_support`. For every one of the 50 products the two sets have the same size and no pair
differs (`census_size_independent == census_size_r5`; no `extra_in_r5` or `missing_in_r5`).

Rows compared in the run: `target_support` 1,439,576; `replicate_estimates` 38,707,680; targets
483,846; `allocation_residuals` 14,554,485. The table at the end of this file has one row for
each product.

## Mismatches and triage

The selected run has none. Earlier executions:

| Control ID | Commit | Outcome | Triage |
| --- | --- | --- | --- |
| `..._20261128_r1` pilot | `214be03` | refused `memory_limit`, 202 s, 18.2 GB | Design finding: the sink of the horizontal concat of the core frame was not bounded |
| `..._20261128_r2` pilot | `3f3c705` | refused `memory_limit`, 199 s, 19.7 GB | Profiled: `prepare_core:sink` 18.35 GiB, `prepare_core:sources` 4.64 GiB |
| `..._20261128_r3` pilot (limit 24 GiB) | `3f3c705` | refused `memory_limit`, 205 s, 26.8 GB | A higher limit did not help: the sink took what the limit gave. Task 5c |
| `..._20261128_r4` pilot | `aa21055` | `unequal`, 1,370 mismatches, 244 s, 7.5 GB | Kind 3 (spec silent). All mismatches were the `flags` of `target_support` rows with `n_unweighted == 0`: r5 holds `size_gate_pending`, the independent calculation held none. Owner ruling 2026-11-29: r5 is right. Task 5d |
| `..._20261128_r5` pilot | `49c5524` | `equal`, 0 mismatches, 251 s, 7.4 GB | none |
| `..._20261129_r1` full | `49c5524` | refused `memory_limit`, 1,381 s, 18.5 GB | Reconciler defect (resource): all r5 rows of all sampled groups were held at once. Task 5e. Rerun 1 of 3 |
| `..._20261129_r2` full | `af8cc34` | `equal`, 0 mismatches, 2,233 s, 14.9 GB | none (selected run) |

The `flags` ruling is in the reconciler as `expect_size_gate_on_empty_cells`: a zero-person
component-year support row expects `size_gate_pending`. The spec says every target keeps it
(`specs/acs-targets.md` line 323) and is silent on rows with no persons. The Stage 9 contract
requires the flag on every support row. The reconciler adds it only on the independent side of
`target_support` rows with `n_unweighted == 0`. A missing flag on r5's side still reports.

## Cost

| Run | Wall | Maximum footprint | Notes |
| --- | --- | --- | --- |
| Pilot `_20261128_r5` (2 products, k = 5) | 251.0 s | 7,397,778,840 bytes | fixed cost about 224 s |
| Full `_20261129_r2` (50 products, k = 30) | 2,232.8 s | 14,931,380,920 bytes (13.9 GiB) | peak in `compare` of one allocated product |

Phase times of the full run: `identity` 10.1 s, `selected_mapping` 5.5 s, `prepare_core` 212.9 s
(the source checks take about 189 s of that, the chunked write of the core frame about 21 s),
`sample` 0.4 s, all product work about 2,000 s, `post_checks` 4.1 s. The slowest product took
about 387 s of comparison. The 16 GiB stop and the 4 h limit were not reached. The plan's budget
estimate (2 h and 8 GiB) was a guess. The time fits the budget, and the footprint did not: it is
under the 16 GiB limit but above 8 GiB.

## Deviations from the plan

- Task 5b (owner, 2026-11-28): the child records per-phase wall time and peak footprint, and a
  refused `result.json` may carry a `phases_profile`.
- Task 5c: `prepare_core` writes the core frame as Parquet parts of 100,000 rows
  (`CORE_PART_ROWS`) instead of one sink. A slice reaches both scans of the horizontal concat.
- Task 5d: the owner ruling on zero-person flags above.
- Task 5e: `compare_product` reads and compares r5 rows one group at a time, and the residual rows
  in chunks of 50 origins (`RESIDUAL_ORIGIN_CHUNK`). `read_r5_rows` lost its `origins` parameter, and
  `TABLES_COMPARED` and `rows_by_group` no longer exist, so lines 76 and 280 of
  `specs/plans/completed/25-acs-targets-sampled-reconciliation.md` describe the earlier shape.
- The supervisor's file name is `scripts/reconcile_stage9_sample_supervisor.py`, not
  `scripts/stage26_sample_supervisor.py`. The name must keep `reconcile_stage9` so that the host
  rule's `pgrep` sees the process.
- V6 (plan test): the fixture's smallest `n_unweighted` is 3, not 1. The test draws the smallest
  native cell and keeps every value-rule assertion, and a new fast test covers the one-person case.

## Limits

- A `SIGKILL` of the parent leaves the child and the scratch directory, because no handler can
  catch it. The next run needs a new control ID, and the scratch is removed by hand after a check.
- `max_footprint_bytes` and the phase profile come from one-second polls of the physical
  footprint, so a spike shorter than a second can pass. The phase of a stop is the last marker the
  child wrote. The `read_r5` marker phase covers the first read only; later reads are counted under
  `compare`. The body's `phases` holds the summed read time.
- `result.json` holds counts, keys and times only. The values of any mismatch would go to
  `mismatch-values.json`. This run has none.

## Not claimed

- No full replay and no `compare-runs`. Both stay deferred.
- No scientific acceptance of the ACS targets and no change to `verify`.
- No headline minimum count (O29). Every target keeps `size_gate_pending`.
- No claim about groups that were not drawn. A fixed seed makes the draw repeatable, not
  exhaustive. A group-local defect in an undrawn group could remain.
- R8.4 is unchanged: no output of this stage may feed embedder training, curriculum,
  hard-negative mining or model selection.

## Groups and rows checked for each product

"groups" is the number of sampled groups and "r5 groups" the size of r5's census of the product.
| # | product_id | view | family | groups | r5 groups | target_support | replicate_estimates | targets | allocation_residuals |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a | canonical | area_mix | 32 | 1004 | 37,032 | 987,520 | 12,344 | 0 |
| 2 | 0642ada2184209bd821dcd25010510e01483598b9cc8249234e1c9a1d509f974 | observed | commuting_flow | 32 | 2462 | 3,948 | 105,280 | 1,316 | 0 |
| 3 | 066ffda43021b2e21c9e9759877809bf5a3018061c36074670e4d3265e51b6f4 | canonical | staffing_pattern | 5 | 5 | 2,538 | 67,680 | 846 | 0 |
| 4 | 07adc49fc0ff01cdf996b05b2b66053ab63c929006713f532638de0efb3e0061 | observed | area_mix | 32 | 1004 | 34,584 | 922,240 | 11,528 | 0 |
| 5 | 0ab18ab35d847bec60de87a0c7b4f90b246fe8dcc8082f881b42a13aa59996e2 | observed | migration_flow | 32 | 1004 | 5,812 | 232,480 | 2,906 | 0 |
| 6 | 0cb6a14431a56a1156e3d3bb2c10dd8dc3fc89121d792e3d3939e0cdb65e0bf5 | canonical | area_mix | 32 | 1004 | 42,006 | 1,120,160 | 14,002 | 0 |
| 7 | 0def1be053d838a2851cd00ee464efaffce0fc52ec772676978edf7a8c03f9a9 | observed | staffing_pattern | 32 | 249 | 31,116 | 829,760 | 10,372 | 0 |
| 8 | 150b962cb0d0a88013519cbb23585b138cf89ca680cc2fa680b55dc3a527f68c | observed | commuting_flow | 32 | 2462 | 3,342 | 89,120 | 1,114 | 0 |
| 9 | 192e239b08015c2860ca5a731250d2ebfaa8fdc291baed0f851f24e58813f023 | allocated_msa | area_mix | 32 | 387 | 35,772 | 953,920 | 11,924 | 1,397,007 |
| 10 | 1cf742bc62d8c5b2e7588a47929886832e7c723137dc5d74a11106e0afd2fef6 | allocated_county | area_mix | 32 | 3144 | 29,208 | 778,880 | 9,736 | 0 |
| 11 | 1d7f813147d95213ead814388368a94e15a21fad68b069e138d49be479199182 | observed | area_mix | 32 | 1004 | 45,492 | 1,213,120 | 15,164 | 0 |
| 12 | 1e4e346daae2d07f8781fcc901885fa17c7178013f544d469822799b1cbf4b94 | observed | staffing_pattern | 32 | 249 | 34,284 | 914,240 | 11,428 | 0 |
| 13 | 2e0b2c37c641748639433d27ef24cdd3ef1de06483bb41d47d6b67ee24c13062 | observed | area_mix | 32 | 1004 | 28,008 | 746,880 | 9,336 | 0 |
| 14 | 3de1b026c7dc771c930e16f2b1223cd63e37912d9fef44ad1cce49ccf92b9d5c | canonical | area_mix | 32 | 1004 | 762 | 20,320 | 254 | 0 |
| 15 | 406d98d587a00973efcffc35c49df4d346936cbc1a58e29872ec3f4dd4beee4a | allocated_county | area_mix | 32 | 3144 | 54,990 | 1,466,400 | 18,330 | 0 |
| 16 | 40fc9397159b11868dd4a3d9c75a00637c6e3a5ff40263b5b4aadd59f9dbb4c1 | allocated_county | area_mix | 32 | 3144 | 45,786 | 1,220,960 | 15,262 | 0 |
| 17 | 46e6e74db5ef8a5bed908ed63ddd02f010b3135921d11e8b78c02d140ebc30c0 | observed | migration_flow | 32 | 1004 | 18,186 | 484,960 | 6,062 | 0 |
| 18 | 52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79 | observed | staffing_pattern | 32 | 257 | 35,520 | 947,200 | 11,840 | 0 |
| 19 | 54690d6c7b89804038d8fdb44e930a86109ec9aae0d5cdc3b830a37f9d7852d6 | canonical | staffing_pattern | 5 | 5 | 2,748 | 73,280 | 916 | 0 |
| 20 | 57803b68e494106a4130cded650152942f3f76555aa5eeea0604a3953fe35ecb | allocated_msa | area_mix | 32 | 387 | 59,778 | 1,594,080 | 19,926 | 2,291,004 |
| 21 | 58c923806c16789ec3660510d39a8a82ba5dea5cc6315cd23dd128bb711fa28e | observed | commuting_flow | 32 | 2462 | 3,420 | 91,200 | 1,140 | 0 |
| 22 | 59bc8c5a7b1e6529f1a4fa8147aed3a37450c2f60b9ce55ff949855d00a54e74 | observed | area_mix | 32 | 1004 | 49,374 | 1,316,640 | 16,458 | 0 |
| 23 | 60c853c1186c2f2aad461981a239738d952f433ee092a9933a7391aac383a530 | allocated_county | area_mix | 32 | 3144 | 43,968 | 1,172,480 | 14,656 | 0 |
| 24 | 62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48 | observed | area_mix | 32 | 1004 | 30,276 | 807,360 | 10,092 | 0 |
| 25 | 68b87ba188b67790bc34baff20d9918de79c4b26fa4cc7df4c240d7237c46583 | canonical | area_mix | 32 | 1004 | 31,242 | 833,120 | 10,414 | 0 |
| 26 | 6dba282015514413b9c234ce9538874ae370ea768658e413452c8299063c0c05 | observed | migration_flow | 32 | 1004 | 5,920 | 236,800 | 2,960 | 0 |
| 27 | 746b9eae50fcd25c53f8cf504b3d8fe3abf0d45a861c9dead512ec9213745b09 | observed | migration_flow | 32 | 1004 | 6,192 | 247,680 | 3,096 | 0 |
| 28 | 7c1329241c1ffbe942756fda0f836f6cc4aadabca2d100767060a54493c50fc9 | allocated_county | area_mix | 32 | 3144 | 27,210 | 725,600 | 9,070 | 0 |
| 29 | 7c7240c1170240394294a432f1acbd22e4bb681a84fb8b4f88d941a13626e791 | observed | area_mix | 32 | 1004 | 31,518 | 840,480 | 10,506 | 0 |
| 30 | 808375a8d4f933432cdc0083b4e98310d3e3f4a09c15548bbbf8a0ceebac91f0 | allocated_county | area_mix | 32 | 3144 | 29,514 | 787,040 | 9,838 | 0 |
| 31 | 81caaebedab0585d03f37289290b75e4b484f077186175cb1d6a10d97c50c17e | canonical | area_mix | 32 | 989 | 642 | 17,120 | 214 | 0 |
| 32 | 84e8e3574ae28ac210bb7c7d382ab109357a055c5c09b4d73ae54d315874a662 | allocated_county | area_mix | 32 | 3144 | 31,818 | 848,480 | 10,606 | 0 |
| 33 | 878a0c6d4057f864d131d709a310fd083191d861116f022c07357e0197ee7bb5 | allocated_msa | area_mix | 32 | 387 | 36,798 | 981,280 | 12,266 | 1,491,291 |
| 34 | 8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a | observed | commuting_flow | 32 | 2462 | 3,474 | 92,640 | 1,158 | 0 |
| 35 | 8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb | canonical | staffing_pattern | 5 | 5 | 2,508 | 66,880 | 836 | 0 |
| 36 | 992f2e995790413833b100f65ac767f999c7d5f6c0024a47e1497d1552684643 | allocated_county | area_mix | 32 | 3144 | 51,996 | 1,386,560 | 17,332 | 0 |
| 37 | 9a678be657761765d3c0617b5c3ff5793f455ed6789459949d45549fd4acec8c | canonical | area_mix | 32 | 1001 | 684 | 18,240 | 228 | 0 |
| 38 | 9c1a46892bcbe15133eae87f9209e076c96a6fb0143f5fbb8cc0b3037ec4600d | observed | migration_flow | 32 | 1004 | 6,000 | 240,000 | 3,000 | 0 |
| 39 | 9fd979730ce62913c12d45c58861532a6a8dfe988a29be6a332fffa76a2dcafd | allocated_msa | area_mix | 32 | 387 | 36,438 | 971,680 | 12,146 | 1,061,667 |
| 40 | a01d7aeb62612362e2b1d51c7083ccf5b32683e5df8d86777c5b26b4fbdb30e9 | allocated_msa | area_mix | 32 | 387 | 63,522 | 1,693,920 | 21,174 | 1,652,886 |
| 41 | a5394408f668c0b54e12d2cf250df5a1cbaf3f2c3702faa3a38be4d9d3a385f0 | allocated_msa | area_mix | 32 | 387 | 72,456 | 1,932,160 | 24,152 | 2,395,251 |
| 42 | a59666bd9f85df08dafe6fc62ebe4784c47d7e20a0b6fd18d5c84ccdacc1833a | allocated_msa | area_mix | 32 | 387 | 76,254 | 2,033,440 | 25,418 | 3,317,193 |
| 43 | ab24c89a53a9b9da3457e676f035543c2d36597e4c9d508973410e5f3ca0fc86 | canonical | staffing_pattern | 5 | 5 | 2,334 | 62,240 | 778 | 0 |
| 44 | ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9 | observed | area_mix | 32 | 1004 | 57,408 | 1,530,880 | 19,136 | 0 |
| 45 | b1f18161ae0701ccab92affc1939cae6b72b3bd34439d03e142e06da877860bb | canonical | area_mix | 32 | 1004 | 37,626 | 1,003,360 | 12,542 | 0 |
| 46 | b21127f2e23bd38c6975408f84081a43cc1249bca5cde38d6200e4ce8911828f | allocated_msa | area_mix | 32 | 387 | 38,478 | 1,026,080 | 12,826 | 948,186 |
| 47 | b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330 | canonical | area_mix | 32 | 1004 | 738 | 19,680 | 246 | 0 |
| 48 | c24782ebf53daaf5c382b3eb82a83544b46272182df26f88766e7cb62df59464 | observed | migration_flow | 32 | 1004 | 15,846 | 422,560 | 5,282 | 0 |
| 49 | e539779582bf1418b074304820500e78cbbe38a7e37bf3cde986f9c2494c00db | observed | area_mix | 32 | 1004 | 61,488 | 1,639,680 | 20,496 | 0 |
| 50 | fd42a6de23643e114b08850122a66e0c50dcadcbdb2633354da0d72fdc660d6a | observed | staffing_pattern | 32 | 257 | 33,522 | 893,920 | 11,174 | 0 |
