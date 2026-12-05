# Stage 13 remaining core evaluation verification implementation plan

**Status: COMPLETE (2026-12-05)** — executed via subagent-driven-development; nothing deferred

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) or executing-plans when the owner chooses inline execution. Track steps with checkboxes.
>
> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 13

**Goal:** Close O32 with measured V9 dispositions, guarded offline V12 coverage for the original eight families, targeted five-year ACS comparisons, a 2022 applicability decision, and IPUMS citations.

**Architecture:** Authenticate pinned evidence through a Stage 13 reader. Freeze the eligible comparator keys from the annual core and the adopted V9 decisions before opening the five-year observations. Reuse source rules and estimation primitives behind Stage 13 adapters, independently reconcile the selected comparisons, and publish a new aggregate evidence run.

**Tech Stack:** Locked Python 3.14, Polars, PyArrow, standard-library Decimal and statistics, pytest, and the existing offline fixture chain.

**Spec:** [Stage 13 design](../../completed/remaining-core-evaluation-verification.md) at `f0e10fc`, approved by the owner on 2026-12-04. [O32](../../naics-evaluation-data-roadmap.md#december-1-stage-entries)

## Global Constraints

- Stage 12 uses only the two accepted publications. Authenticate their inventories and every member before reading tables. For earlier inputs authenticate the detached inventory and consumed members. Use typed keys, source-specific periods, exact weights, and separate strict and sensitivity scopes.
- ACS core uses 2023–2024 with divisor 2 and 80 signed replicates. Monthly CPS uses 20 observed months, October 2025 absent, divisor 20 and the 200 common household draws. ASEC keeps its two annual lookbacks separate with divisor 1 and 160 signed replicates each. Shared staffing uses `sector_major` and each survey's own denominator. Native staffing uses `native`.
- Use `us2024c` only for the frozen annual-core shortfall keys. Use its delivered weights in both panels and its own `MULTYEAR` to select the internal 2023–2024 panel. Preserve the externally published annual-core values as evidence of selection. The 2022 delivery supports an applicability decision.
- Keep historical data and detached pins immutable. Use new Stage 13 modules and the existing locked environment. Reuse the existing estimator and bundle primitives where their semantics match. Preserve historical hashed software and the top-level `embedding-data` CLI. Publish only aggregates and aggregate provenance. Apply R8.1, R8.4, and the separate ACS wage microdata protocol.
- Use an isolated execution checkout based on the approved design and reviewed plan. In each code task, run the listed focal command once at red and once at green, then run the affected regressions before task review. Record a deliberate mutation and the assertion that catches it for the task's risk cases. Run `pgrep -fl 'embedding_data|embedding-data'` and `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` before each commit, full test run, acquisition and full-data command. The [host rule](../../../README.md) requires one production run at a time, the owner's go-ahead for each production write, and confirmation that the Stage 9 freeze window is closed.

## Review Focus

1. A right pin for a different run, a repinned changed member or a positionally shifted weight must fail before publication. Tasks 2, 5 and 8 exercise these paths.
2. Support-only cells and missing middle replicate IDs can vanish in an inner join or across a batch boundary. Task 3 pins the expected coverage and null reasons.
3. A single-sided staffing cell or a selected destination can make a share denominator too small. Tasks 3 and 6 verify the full source denominators.
4. The five-year file can appear to have one period because every delivered `YEAR` is 2024. Strict recode exclusions can also remove its additional years. Tasks 5 and 6 test both cases.
5. A self-consistent but changed detached citation manifest can misattribute a cross-survey output. Task 8 verifies citation roles against authenticated deliveries.

## Decisions

- **D1** (owner, brief, 2026-12-04). Use the accepted Stage 12 runs and their detached pins, keep the native and shared staffing frames distinct, and preserve source-specific support, uncertainty and use restrictions. Applied in Global Constraints and Tasks 2–4 and 8.

- **D2** (owner, plan review, 2026-12-04). Approved Plan 34 for execution via the recommended subagent-driven workflow. Applied in Tasks 1–10. Production operations follow the host and approval checkpoints in Global Constraints.

The owner selected the targeted five-year comparison and the 2022 applicability disposition in the approved design.

## Input selection and file map

Use a UTF-8 JSON file with `schema_version: "stage13-selection-v1"` and a `runs` object. Each key below has exactly `id` and `sha256` fields. The reader supplies the registered relative parent for each key. Fixtures use the same format and parents in a temporary data root. The plan's production selection uses these IDs and detached `outputs.json` pins.

| Key | Parent below data root | Run ID | Detached SHA-256 |
| --- | --- | --- | --- |
| `ita_area` | `derived/targets` | `stage6_ita_area_mix_20261014_1000_csv` | `084292b6835eb09ce27ecc4a3aef03a6f43bfe7b39b815665c29190a431e2473` |
| `ita_establishment` | `derived/osha/establishment-targets` | `stage10_ita_establishment_20261116_r1` | `e19b0d58f61f106c3994aa6fe51f4fb71244188145dd90f8cccaa8dc8a8b09df` |
| `ipums` | `derived/ipums/verification` | `stage7_ipums_verification_20261015_r2` | `db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc` |
| `mapping` | `derived/acs/mapping` | `stage8_acs_mapping_20261018_r7` | `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` |
| `acs_r5` | `derived/acs/targets` | `stage9_acs_targets_20261126_r5` | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
| `cps_flows` | `derived/cps/job-flows` | `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `acs_profiles` | `derived/acs/worker-profiles` | `stage12_acs_worker_profiles_20261202_r1` | `068e6d83b6d5366e58812d90cfe4ba72ac427bc4eafe92c912dadb3fcd454fd3` |
| `cps_sections` | `derived/cps/cross-sections` | `stage12_cps_cross_sections_20261202_r1` | `f405e9fe349b45dd965015ee8b1dc9412e3b2a79c8416857dcb3f640b3ee04bf` |

The [accepted mapping](../../findings/stage-8-acs-codes-area-allocation.md)
and [Stage 7 receipt](../../findings/stage-7-ipums-extract-verification.md)
bind the `us2024c` and `us2022a` deliveries. The [Stage 12 handoff](../../findings/stage-12-worker-profiles-cps-cross-sections.md#stage-13-handoff)
binds the two Stage 12 runs and their original selection bytes. Record each
read's member digest, size, schema and projected columns in the Stage 13 lineage.

| File group | Responsibility |
| --- | --- |
| Existing V12 fixture helpers and `tests/test_stage13_v12.py` | Credential-free fixture-chain setup and guarded acceptance |
| `stage13_inputs.py`, `stage13_v9.py`, `stage13_selection.py` | Authenticate runs, measure reliability, and freeze shortfall keys |
| `stage13_acs_source.py`, `stage13_acs_panels.py`, `stage13_acs_vintage.py` | Exact comparator-aligned source, matched estimates, and 2022 disposition |
| `stage13_citations.py`, `stage13_bundle.py`, `stage13.py` | Citation contract, bundle publication, offline CLI |
| `scripts/reconcile_stage13.py`, `scripts/stage13_independent.py` | Independent aggregate selection and comparator reconciliation |

---

### Task 1. Guard all eight fixture paths from raw setup through verification

- Modify: `tests/acs_target_fixtures.py`, `tests/worker_profile_fixtures.py`, `tests/test_worker_profile_bundles.py`
- Test: `tests/test_stage13_v12.py` and the five fixture node IDs below

**Interfaces.** Extend `install_counted_guards(monkeypatch, counts, *, allow_mock_transport=False)` and expose an optional guard callback for `seed_stage12_chain`. Return the existing probes. A credential-free pytest invocation plus per-chain assertions supplies the exact-tree V12 receipt recorded in Task 10.

- [x] Write probes in `test_stage13_v12.py` for a raw socket, an environment-file open, a production data path, a plain HTTP client, and a client with a non-mock transport. Assert they fail at the guard and increment the right counter. For an explicit `httpx.MockTransport`, assert the local handler receives one request and the real-access counters stay zero.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_v12.py`. Expect red on the missing opt-in interface.
- [x] Install the guards before Stage 12 fixture raw setup. Re-layer counted guards after helpers that install their own guards, using the Stage 9 or Stage 11 fixture pattern. Allow only the explicit mock transport in the earnings-reference fixture and the shared client factory it uses. Keep the later Stage 12 prohibition on rebuilding upstreams in the aggregate phase.

  > Deviation: Scoped fixture helper changes restore the counted V12 guards during both ITA setups and the standalone ACS and CPS reference or population setup.

- [x] Rerun the probe command. Run the following five fixture paths in a credential-stripped process. Require five passes and zero network, environment-file and live-client attempts, including guard coverage during worker-profile setup. Record the exact command and candidate tree.

  ```sh
  env -i PATH="$PATH" TMPDIR="${TMPDIR:-/private/tmp}" UV_CACHE_DIR="$(uv cache dir)" \
    POLARS_MAX_THREADS=2 PYTHON_DOTENV_DISABLED=1 \
    uv run --offline --locked --no-env-file pytest -q -p no:cacheprovider \
    tests/test_target_contract_v12.py::test_ita_raw_to_target_contract_offline \
    tests/test_ita_establishment_v12.py::test_ita_establishment_raw_to_target_offline \
    tests/test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable \
    tests/test_cps_flow_v12.py::test_raw_to_job_flows_is_offline_and_replayable \
    tests/test_worker_profile_bundles.py::test_offline_stage12_chain
  ```

- [x] After review and host checks, commit `test: guard Stage 13 offline fixture paths`.

### Task 2. Authenticate publication and delivery selections

- Create: `src/embedding_data/stage13_inputs.py`
- Test: `tests/test_stage13_inputs.py`

**Interfaces.** `load_selection(path: Path) -> dict` validates the public selection. `open_run(data_dir: Path, key: str, record: dict, *, members: frozenset[str] | None) -> PinnedRun` returns the run ID, pin, validated file and schema records, and safe member paths. `members=None` checks the whole bundle. `PinnedRun.recheck() -> None` rejects drift at consumption and publication boundaries. `open_delivery(data_dir: Path, ipums: PinnedRun, profile: str, *, data_members: bool) -> PinnedDelivery` verifies the Stage 7 definition and DDI, returning ordered samples, raw citation records, metadata and optional authenticated original data paths.

- [x] Write `test_detached_pin_precedes_parse`, `test_member_hash_precedes_parquet_metadata`, `test_wrong_run_or_parent_rejected` and `test_late_change_refused`. Use malformed bytes under a wrong pin, prove that parsing seams are untouched until authentication, and refuse a symlink, extra Stage 12 file and duplicate JSON keys.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_inputs.py`. Expect red on the missing interfaces.
- [x] Implement the reader using `target_io.relative_file`, the existing detached-pin and strict-object helpers, and the Stage 28 selected-member approach. Check exact required identity fields before use, including cross-links from Stage 9 and both Stage 12 runs to their recorded upstreams. Validate Stage 7 delivery record, manifested source records, ordered sample list and DDI before selecting projections. Check both Stage 12 bundles in full and verify their ordered Parquet metadata. Earlier bundles use authenticated member subsets. Keep checks read-only and independent of historical replay commands.
- [x] Rerun the task tests. Run `uv run --offline --locked pytest -q tests/test_manifest.py tests/test_worker_profile_inputs.py tests/test_measure_acs_headline_eligibility.py`. Require all selected cases to pass. Commit `feat: authenticate Stage 13 source selections` after review and host checks.

### Task 3. Reconcile Stage 12 support and measure V9 coverage

- Create: `src/embedding_data/stage13_v9.py`
- Test: `tests/test_stage13_v9.py`

**Interfaces.** `measure_v9(acs: PinnedRun, cps: PinnedRun) -> dict` emits a sorted `stage13-v9-v1` receipt for all native scopes and a descriptive shared-frame section. `reconcile_uncertainty(support: Path, replicates: Path, targets: Path, *, source: str) -> dict` consumes preauthenticated paths and returns coverage and discrepancies for every expected series. Use the Stage 12 contracts for typed keys and the published receipt and frame rules.

- [x] Write fixture tests for a support-only row, a component with zero records and defined pooled status, two targets with the same statistic key and differing `se_method`, and a shared pair present on only one side. Assert the original source denominators and weighted totals remain fixed. Test duplicate or missing middle replicate IDs split across record batches, a wrong divisor and a changed null reason. For a point of 0.5 with one signed replicate at −0.5 and all others at 0.5, expect `sqrt(4/80)` or `sqrt(4/160)`. For 100 draws at zero and 100 at two, expect `sqrt(200/199)` even if the point is 1.25.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_v9.py`. Expect red on the missing interfaces.
- [x] Join native defined pooled support to projected targets on the full typed statistic key. Confirm both endpoint registries and the feature registry. Retain undefined support separately and component counts and exact decimal weights for every period. Group by source, family, frame, sample set, vintage, universe, typed axes and measure. For group coverage use a roster before filtering. Count common profile distribution denominators once across categories or quartiles. Keep sums with multiplicity labeled as such.
- [x] Stream complete replicate vectors by full key using the existing bounded ACS reader and projected CPS batches. Check IDs, statuses, reason set, sample-specific divisor and supported domain on both sides. Reconcile standard error at `abs(error) <= 1e-8 + 1e-12 * abs(expected)` and compare IDs, counts, exact weights and undefined reasons exactly. Match shared staffing sources by policy and typed endpoints. Assess the existing paired comparison as descriptive.
- [x] Tabulate nearest-rank min, p10, p25, p50, p75, p90 and max, zero shares and component recurrence, and count coverage at 1, 2, 5, 10, 20, 30, 50, 100 and 200. Report groups with 0, 1 and 2+ retained alternatives. Retain null, zero and positive SE strata and native-unit SE for quantiles, including changed replicate weeks bands. Report relative SE only for positive shares and totals. These thresholds describe the evidence for owner review.
- [x] Rerun the task tests. Run `uv run --offline --locked pytest -q tests/test_stage12_audit_replicates.py tests/test_stage12_replicate_windows.py`. Require all selected cases to pass. Commit `feat: measure Stage 13 support and uncertainty` after review and host checks.

### Task 4. Carry forward V9 decisions and freeze comparator selection

- Create: `src/embedding_data/stage13_selection.py`
- Test: `tests/test_stage13_selection.py`

**Interfaces.** `read_v9_decisions(path: Path, *, calibration_sha256: str) -> dict` reads `stage13-v9-decisions-v1`. `select_comparators(annual: tuple[PinnedRun, PinnedRun], decisions: dict, metadata: dict) -> tuple[pl.DataFrame, dict]` returns the candidate ledger and per-product applicability ledger. Its metadata uses `sample_id`, `component_years`, `ddi`, and `registry_paths` supplied by Task 5. Fixture metadata can exercise this task in isolation. This selector has no path to five-year observations.

- [x] Test an adopted screen exactly at and beyond the cutoff, a defined estimate with null SE under an adopted precision rule, a concrete cell with zero eligible denominator, a Stage 9 null-destination status and a Stage 12 distribution sentinel. Assert exact admitted keys and reasons and that sentinel or geographic scopes cannot generate additional endpoints. Test a deferred scope with no defined numerical rule and an annual-average total without comparable weighting. Test that a repinned calibration or missing decision fails before selector output.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_selection.py`. Expect red on the missing schema and selector.
- [x] Implement a complete scope inventory keyed by annual run ID and pin, product or full source/statistic scope, and measure. Carry the exact [ITA](../../findings/v9-ita-naics-minimum-counts.md), [Stage 28](../../naics-evaluation-data-stage-28-findings.md#1-decision) and [Stage 29](../../naics-evaluation-data-stage-29-findings.md#1-decision) dispositions. Match the 32-count commuting rule, the five strict forward-share screens with positive replicate SE and `se/value <= 0.30`, and the [restricted 2024 migration panel](../../findings/acs-migration-secondary-panel.md#owner-decision) by their exact product IDs, views, universes, periods and measures. For new Stage 12 scopes record the owner decision ID, evidence pin and reason, and the declared minimum count or absolute or relative precision rule when adopted. Support a reasoned descriptive or deferred decision with a null rule.
- [x] Emit keys from Stage 9 r5 and Stage 12 ACS using their published schemas. Require a concrete typed cell and a reproducible estimand, policy and endpoint frame. Resolve classification proxies by released scheme and typed registry, preserving ambiguous candidates and documenting any unmatched scope. Use the explicit reasons `zero_eligible_denominator`, `below_adopted_count`, `missing_required_se` and `outside_adopted_precision`. Record all applicable reasons in canonical order. Record nonconcrete denominator sentinels as scope evidence without expanding them. Identify no-rule deferrals, unavailable measurements and incompatible endpoints separately. Keep annual support, stored point/SE, original evidence flag and decision reference with each admitted key, and sort before serialization.
- [x] Rerun the task tests and `uv run --offline --locked pytest -q tests/test_stage13_inputs.py tests/test_stage13_v9.py`. Require all cases to pass. Commit `feat: freeze Stage 13 comparator selection from core evidence` after review and host checks.

### Task 5. Align the five-year delivery to exact point and replicate weights

- Create: `src/embedding_data/stage13_acs_source.py`
- Test: `tests/test_stage13_acs_source.py`

**Interfaces.** `five_year_metadata(ipums: PinnedRun, mapping: PinnedRun, data_dir: Path) -> dict` returns the authenticated sample, DDI, registries and compatibility evidence for Task 4. It reads metadata required to screen reproducibility, without reading five-year estimates. `open_five_year(data_dir: Path, ipums: PinnedRun, mapping: PinnedRun, scratch: Path) -> AbstractContextManager[pl.LazyFrame]` yields the aligned companion with `source_row: UInt64`, `MULTYEAR`, DDI evidence, annotation fields, exact `PERWT` and `REPWTP1…80`.

- [x] Write a five-component fixture where all `YEAR` values are 2024 and `SAMPLE=202403`. Include signed replicate values and tied source rows. Assert the 2020–2024 roster, preserved original sample and release year, exact weights by physical row and correct recoding flags. Shift a companion annotation or weight row without changing the counts, or omit `REPWTP80`, and assert failure.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_acs_source.py`. Expect red on missing interfaces.
- [x] Verify Stage 7 sample/component counts and lineage to `acs_five_year_canonical.parquet` under the Stage 8 pin. Use the existing DDI reader, `ipums_weights.measure_weights` with `('acs','five_year')`, the ordered parity helpers, and source schema and hash checks from the Stage 9/12 patterns. Compare ordered values and weights against the authenticated original, then join by checked UInt64 position. Use private bounded scratch and restrict yielded projections to the estimators' requirements. Recheck source identity on exit. Keep the delivery's own evidence for `QMIGRAT1` and exclude unrelated axis evidence from role-specific tests.

  > Deviation: A streaming positional zip uses the checked UInt64 ordinal order after independent parity checks. It preserves bounded memory on the locked Polars version.

- [x] Rerun the task tests and `uv run --offline --locked pytest -q tests/test_acs_target_weights.py tests/test_worker_profile_sources.py tests/test_acs_mapping_companions.py`. Require all cases to pass. Commit `feat: align five-year ACS weights and components for Stage 13` after review and host checks.

### Task 6. Estimate matched five-year panels for the frozen selection

- Create: `src/embedding_data/stage13_acs_panels.py`
- Test: `tests/test_stage13_acs_panels.py`

**Interfaces.** `estimate_panels(source: pl.LazyFrame, ledger: pl.LazyFrame, metadata: dict, scratch: Path) -> dict[str, Path]` emits sorted fragments named `five_year_comparison.parquet` and `five_year_replicates.parquet`. Both carry the complete annual selection key. The comparison has the annual value/SE and two panel structs, each with estimate, SE, status/reason, contributing component years and counts, and numerator/denominator support, plus paired difference and SE. Preserve exact decimal mass where defined and the historical fractional allocation arithmetic where applicable. Replicates add `replicate: UInt16` and the two nullable panel estimates, mass and denominator as applicable, paired difference and reasons.

- [x] For a five-component source with one typed origin and alternatives B, B, A, A, B weighted 2, 1, 2, 3, 1, select only A. Assert sensitivity shares `5/9` and `3/4`, and paired difference `-7/36`. With signed replicate 1 weights `[-1, 1, 2, 4, 0]` and the other 79 unchanged, assert paired SE `sqrt(4/80) * 7/36`. In a separate fixture make recent replicate 80's denominator zero, and assert a null paired SE with ID 80 while retaining both point estimates. Test an absent selected endpoint, an undefined origin, a fractional area allocation, signed tied quantiles and a strict industry scope that gains no eligible years.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_acs_panels.py`. Expect red on the missing interface.
- [x] Reuse Stage 9 typed units, flag classification, candidate/scalar rules, geographic factor relations and exact aggregate primitives. Keep Stage 13 period and support adapters local where Stage 9 hard-codes the annual sample ID, `YEAR`, or its product registry. Compute membership for the complete eligible origins, including unselected alternatives. Preserve the Stage 9 published view's denominator and the provenance and residual treatment of any allocated view. Report applicability limitations from Task 4 rather than constructing a panel with a different estimand.
- [x] Reuse ACS profile membership, feature expressions and `worker_profile_estimation.estimate_into(..., design='acs', emit_stat=...)` with a Stage 13 emitter. Process selected profiles by feature × native axis × universe × policy while preserving each full eligible distribution. Keep weights on delivered scale. Apply `flag_source_industry_recoded` only for an industry endpoint and the role-specific geography recode flags only for the used area roles. Apply other strict gates as published and preserve recoding as sensitivity evidence.

  > Deviation: The Stage 13 profile adapter reuses Stage 12 disk-backed distribution blocks with scoped emission and materializes eligible membership once per panel.

- [x] Retain all selected slots through a left join from the frozen ledger. An absent endpoint with an eligible positive denominator has zero point share. A zero or inapplicable denominator keeps a null estimate and reason. Use all 80 paired replicates, with full minus recent differences and paired SDR SE, and keep explicit undefined reasons. Compute actual component coverage and report the same-component strict case. Keep the requested periods and `us2024c` explicit. Emit valid typed empty tables if the frozen selection is empty. Use bounded scans or on-disk intermediates for the full role/domain products.
- [x] Rerun the task tests. Prove estimator equivalence to the Stage 9 and Stage 12 estimands on the same eligible synthetic inputs, then rerun `uv run --offline --locked pytest -q tests/test_acs_target_estimation.py tests/test_acs_target_projection.py tests/test_acs_worker_profiles.py`. Commit `feat: estimate matched Stage 13 ACS panels` after review and host checks.

### Task 7. Measure applicability of the optional 2022 comparison

- Create: `src/embedding_data/stage13_acs_vintage.py`
- Test: `tests/test_stage13_acs_vintage.py`

**Interfaces.** `vintage_dispositions(data_dir: Path, ipums: PinnedRun, mapping: PinnedRun, annual_products: dict) -> dict` emits `stage13-vintage-v1` with the 2022 delivery and mapping lineage, product/frame dispositions, reason codes, candidate lists and aggregate coverage.

- [x] Test a reversible 2017-to-2022 match, multiple candidates that all resolve to one sector, candidates crossing sectors, a missing frame and missing strict migration quality evidence. Assert exact classification and closing counts by typed unit and contributing positions. Assert the result contains no 2022 comparator estimates.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_acs_vintage.py`. Expect red on the missing interface.
- [x] Use the authenticated `acs_vintage_canonical.parquet` and code/area lookup evidence. Retain the full 2017-to-2022 candidate sets. Report exact/common NAICS 2022 sector coverage, unresolved and unmapped coverage, and compatible SOC 2018 and 2020 PUMA roles. Assess universe, period, weights and DDI eligibility for each scoped estimand. Treat the absent 2022 migration quality field and documented suppressed endpoints as distinct coverage reasons. State that a future comparison would combine time and classification differences.
- [x] Rerun the task tests and `uv run --offline --locked pytest -q tests/test_acs_code_mapping.py tests/test_acs_area_mapping.py`. Require all cases to pass. Commit `feat: document 2022 ACS comparator applicability` after review and host checks.

### Task 8. Publish and verify a Stage 13 evidence bundle with citations

- Create: `src/embedding_data/stage13_citations.py`, `src/embedding_data/stage13_bundle.py`, `src/embedding_data/stage13.py`
- Modify: `README.md`
- Test: `tests/test_stage13_bundle.py`

**Interfaces.** `compile_citations(runs: dict[str, PinnedRun], deliveries: dict[str, PinnedDelivery]) -> dict` emits `stage13-citations-v1`. `build(data_dir: Path, run_id: str, selection_file: Path, controls: Path, *, controls_sha256: str) -> dict` publishes one bundle at `derived/stage13/core-verification/RUN` and returns the run ID, path and detached pin. `verify(data_dir: Path, run_id: str, *, outputs_sha256: str) -> dict` authenticates and validates the run, returning `status=verified` with its pin. Its scientific cross-check is Task 9.

The offline CLI is `python -m embedding_data.stage13`. Each subcommand requires
`--data-dir ROOT`. With `--selection FILE` and `--control-dir NEW`, use
`calibrate` to write `v9_calibration.json`, and `select` to write
`selection.parquet` and `r32_applicability.json`. `select` also requires
`--calibration FILE --calibration-sha256 PIN --decisions FILE --decisions-sha256 PIN`.
Each command reports detached member hashes. The production
`build RUN --selection FILE --control-dir CONTROLS --controls-sha256 PIN` reads preexisting controls.
`verify RUN --outputs-sha256 PIN` reads the immutable release.

- [x] Write public CLI fixture tests for wrong pin before parse, tampered dependencies, wrong exact selection, occupied run or staging, and late source drift. Assert an extendable lineage check rejects a repinned citation manifest with missing ACS attribution, the wrong DOI, or reordered/wrong sample attribution. Assert exact sorted table keys, output row counts, and no person-level fields in the publication.
- [x] Run `uv run --offline --locked pytest -q tests/test_stage13_bundle.py`. Expect red on the missing CLI and publication interfaces.
- [x] Read citation text from authenticated Stage 7 delivery XML. Record IPUMS USA 16.0 (`10.18128/D010.V16.0`) and CPS 13.0 (`10.18128/D030.V13.0`) with underlying provider acknowledgments. Record run ID and detached pin, sample IDs, delivery and XML identity, collection, and use role. Stage 9 estimates use ACS annual core. Stage 11 uses CPS monthly and ASEC. Stage 12 ACS profiles use ACS core. Stage 12 CPS native products use their CPS delivery; shared `sector_major` products and paired staffing attribute ACS core and CPS monthly. Both new five-year panels cite `us2024c`; separate annual selection evidence and the 2022 disposition cite their own deliveries. Add the collection citations and Stage 13 controls and command usage to README.
- [x] Pin the controls in a top-level `controls.json` with exact member names, hashes and sizes for the calibration, decisions, selection, applicability and V12 receipt. The build authenticates this manifest through `--controls-sha256 PIN`; validate the identity and lineage of each member, including approval and exact fixture checkout. Refuse incompatible or changed controls before opening comparator observations. The final bundle consists of `inputs.json`, `report.json`, `v9_calibration.json`, `v9_decisions.json`, `v12.json`, `selection.parquet`, `r32_applicability.json`, `five_year_comparison.parquet`, `five_year_replicates.parquet`, `vintage_disposition.json`, `citations.json` and detached `outputs.json`. Use exclusive staging and native no-replacement publish. Include source identities, exact selectors/control pins, package and execution identity, row and schema inventory, coverage and timing. Verify by detached pin and checked member/lineage validation, including regenerated citation tuples, full key relations, statuses and paired replicate reconciliation.
- [x] Rerun the CLI fixture tests and `uv run --offline --locked pytest -q tests/test_stage13_inputs.py tests/test_stage13_selection.py tests/test_stage13_acs_panels.py tests/test_worker_profile_inputs.py`. Require all cases to pass. Commit `feat: publish verified Stage 13 evidence and citations` after review and host checks.

### Task 9. Reconcile the comparator independently

- Create: `scripts/reconcile_stage13.py`, `scripts/stage13_independent.py`
- Test: `tests/test_reconcile_stage13.py`

**Interfaces.** `python scripts/reconcile_stage13.py RUN --data-dir ROOT --outputs-sha256 PIN --control-dir NEW` writes an aggregate `result.json` and exits 0 only when the exact selected domain and the comparator calculations agree. The checker imports no producer selector or estimator. Its launcher may use the existing low-level inventory and path conventions.

- [x] Test a separately authored synthetic direct calculation and compare it to Task 8 output. Repin a changed frozen key without changing roster size, a selected-destination denominator, a panel component, an interior replicate and a falsely computed paired SE. Require each fault to cause a distinct nonzero result with the affected scope. Cover a zero-row comparability ledger and a selected row with both sides undefined.
- [x] Run `uv run --offline --locked pytest -q tests/test_reconcile_stage13.py`. Expect red on the missing checker.
- [x] Independently regenerate exact annual selection keys and reasons from Stage 9 and Stage 12 records and adopted dispositions. Authenticate the original five-year data and recompute membership, denominators, points, and complete paired replicates on the entire frozen domain. Use a separate exact accumulator and signed quantile/paired-SE calculation, bounded input projections and temporary scratch. Require exact discrete, count, decimal weight and coverage agreement and the Task 3 numeric tolerance for floating values. Emit per-check matched/expected counts, discrepancies and elapsed timings.
- [x] Rerun the task tests and `uv run --offline --locked pytest -q tests/test_stage13_bundle.py tests/test_stage13_acs_panels.py`. Require all cases to pass. Commit `test: independently reconcile Stage 13 comparators` after review and host checks.

### Task 10. Run the production checkpoints and record acceptance

- Create: `specs/findings/stage-13-remaining-core-evaluation-verification.md`
- Modify: `specs/embedding-evaluation-data-spec.md`, `specs/naics-evaluation-data-roadmap.md`, `specs/deferred_items.md`, `specs/history.md`

**Interfaces.** Use the commands from Tasks 1, 8 and 9 on the reviewed candidate. The acceptance record carries the new run's detached inventory hash, fixture and full-suite receipts, the owner-approved V9 decision evidence, the checker result, and measured costs.

- [x] Run the two host checks and the candidate gate `uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose`. Require a successful receipt for the candidate tree. Run `uv run --locked behave` and `uv lock --check` as separate checks. Run the Task 1 credential-free command on the exact candidate, record runtime, environment and family coverage in `v12.json`, and retain the zero-access evidence.
- [x] Use a fresh physical controls parent outside the raw and derived roots. After the host checkpoint and approval for the applicable control write, run `calibrate --data-dir ROOT --selection FILE --control-dir CALIBRATION_NEW`. Record its pin and resource measurements. Present support, uncertainty and candidate coverage by estimand to the owner. Record an adopted count or precision rule or reasoned deferral for each scope in `v9_decisions.json`, with the exact calibration pin and approval reference.
- [x] Authenticate and freeze the annual selection using `select` and the Task 8 control options. Record every candidate, empty scope and incompatibility before opening five-year observations. Assemble the pinned controls for build. Use fixture and bounded resource evidence to size full-source, output and scratch I/O before full-data work. Keep elapsed time, peak memory and scratch high-water observations for the finding.
- [x] Obtain the owner's go-ahead with the current process listings, closed Stage 9 freeze window and exact-tree integration receipt. Run `uv run --offline --locked python -m embedding_data.stage13 build RUN --data-dir ROOT --selection FILE --control-dir CONTROLS --controls-sha256 PIN`. Keep stdout and stderr separately. Record the detached output pin and apply the [host rule](../../../README.md) for each subsequent production operation.
- [x] Run `uv run --offline --locked python -m embedding_data.stage13 verify RUN --data-dir ROOT --outputs-sha256 OUTPUT_PIN`. Require `status=verified` and the same pin. Run `uv run --offline --locked python scripts/reconcile_stage13.py RUN --data-dir ROOT --outputs-sha256 OUTPUT_PIN --control-dir AUDIT_NEW` in its own approved window. Require equality for the full selected domain and complete paired uncertainty.
- [x] Write the finding with the exact selections and pins, run commands and resource costs, the V9 decisions and coverage, all V12 family outcomes, the paired comparison and applicability ledger, the 2022 disposition, and the inventory and citation records. Update R7.3/V9 and R8.2 with measured findings and owner decisions. Retain original input flags and the existing protocol. Close O32 only after its exit criteria pass. Run the writing-plans completion protocol to record deviations, stage handoff, review and retire this plan and its spec.

  > Deviation: The read-level lineage is a digest-bound companion to the accepted release and audit. It records the authenticated member records and exact logical projections inferred from the creator code.

[Measured finding](../../findings/stage-13-remaining-core-evaluation-verification.md) · [Read-level lineage](../../findings/stage-13-input-lineage.json)

## Handoff to later stages

None: shipped as the roadmap's Produces states.
