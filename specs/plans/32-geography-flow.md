# Geography Flow Consumer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default), or executing-plans when the owner chooses inline execution at handoff. Steps use checkbox syntax for tracking. Start only after the owner approves this plan.

**Goal:** Verify on synthetic fixtures that the geography flow consumer can authenticate and reconcile the ACS commuting panel, enforce shared coverage, and judge a frozen geography artifact against a frozen reference.

**Architecture:** An allowlisted reader opens authenticated aggregate evidence. The predictor resolves native PUMA endpoints and normalizes over an independent workplace frame. A coverage gate hands only the shared score set to a paired scorer, and a fixture opening records the decisions and aggregate results.

**Tech Stack:** Python 3.14, standard library, Polars, pytest, locked uv environment.

**Spec:** [Geography flow judge](../geography-flow.md), read at `24a8b250aafe6e5ad9fe5beef3a3befb03d5d1d1` on `origin/main`.

**Status:** Approved for fixture execution (owner, 2026-12-01). Operational admission remains pending.

## Global Constraints

- One sealed judge-only panel for `commuting_flow`, dimension `flow`, view `observed`, policy `strict`, `civilian_employed`, pooled 2023–2024, measure `forward_share`. Full product ID `8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a`.
- Apply `n_unweighted >= 32`, preserve `size_gate_pending` and the published share value and denominator. One shared retained cell can qualify an origin. Within-area flows are eligible. Omitted observations remain missing.
- Require at least 2,216 of 2,462 published origins and at least 5,805 of 6,449 floor-retained cells, with both predictors covering the complete eligible destination frame for every included origin. Also report against all 45,273 published cells. Committed counts of 1,974,424 published support and 1,830,249 floor-retained support (92.6979%) are pre-mapping anchors.
- Use one common, independent, compatible 2020 domestic workplace-PUMA registry for the original destination domain. A published destination outside it stops the opening, including in a below-floor cell.
- Apply R8.1, R8.4 and AM4 as scoped by the spec and O20. Use aggregate evidence, keep the panel sealed for judging, and cite IPUMS USA in ACS reporting. Keep all judging and overlapping descriptive evidence out of training, curriculum, hard-negative mining, model selection and calibration.
- Use synthetic files generated under pytest temporary roots for all six tasks. Use the Python fixture entry point in Task 6. The later opening gate in this plan governs every production access, including inventory authentication and post-mapping coverage.
- Keep the producer, its frozen software and dependency closure, Stage 28 eligibility, and the evaluation protocol outside the file map. Scope covers directed cell agreement on the covered panel. Other consumers and strata, ranking, totals, new splits, and unseen-place claims need independent decisions.
- Before commits and the full test suite, follow the host checks in [CLAUDE.md](../../CLAUDE.md). Stop on a real hit from either `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` or `pgrep -fl 'embedding_data|embedding-data'`. Use the explicit isolated checkout and the existing lock.

## Review Focus

- An unapproved opening or a changed authenticated input yields a fixed refusal and no score. Tasks 1 and 6.
- An unframed destination in a below-floor cell still invalidates the opening. Task 4.
- A missing input at a frame-only destination affects every origin even when every retained cell maps. Tasks 3 and 4.
- Repeated area codes across states or roles preserve two ordered endpoints through scoring. Tasks 2 and 3.
- A well-formed undefined replicate produces an inconclusive point-only result. An absent, duplicate or invalid replicate key stops the result. Tasks 5 and 6.

## Decisions

- **D1** (owner, plan review, 2026-12-01): “Plan approved.” Proceed with Tasks 1–6 and the provisional synthetic input contract. Apply the separate admission gate before any real r5 access. Applied in: Global Constraints and Tasks 1–6.

---

## Owner Review

1. D1 approves Tasks 1–6 as the fixture-backed consumer scope and the Python test boundary for the first implementation. The fixtures exercise the authentication, coverage and scoring sequence intended for an admitted opening.
2. Review the provisional contract, great-circle radius and numerical normalization tolerance with the concrete package. A different approved representation may change the adapter, its tests and the opening interface. Record approved plan changes in Decisions. If an approved decision changes the method, add the exact spec amendment as a task before executing that change.
3. Approve operational admission separately once the concrete evidence exists. Use these durable homes.

| Pending decision or evidence | Home |
| --- | --- |
| Specific native artifact, endpoint map, frozen predictor and gravity reference, role points and jobs, independently authorized calibration inputs, scope, objective and fitted versions | [Artifact, endpoint map and prediction](../geography-flow.md#artifact-endpoint-map-and-prediction) |
| Exact workplace-PUMA registry and independent proof of compatibility and complete denominator support | [Original denominator](../geography-flow.md#original-denominator) |
| Exact approved r5 evidence members and authenticated post-mapping coverage disposition | [Authenticated evidence and coverage](../geography-flow.md#authenticated-evidence-and-coverage) and the logged opening |
| Family assignment, judging role, product and measure, r5 run and pins, named spec and admitting commit, allowed members and opening conditions | The owner-approved commuting entry in [the operational protocol](../evaluation-protocol.md), in a separate admission edit as assigned in [O20](../evaluation-protocol-acs-targets.md#commuting-and-restricted-secondary-migration) |
| Eligibility floor and adopted scope | [Stage 28 decision](../naics-evaluation-data-stage-28-findings.md#1-decision) |

## Provisional Inputs and File Map

The fixture implementation uses the committed ACS formats and a proposed prediction package. The owner must review the package format again against real inputs and their provenance at admission.

| Input | Fixture contract |
| --- | --- |
| Evidence selection | A trusted fixture request carries a synthetic run ID beginning `fixture-`, an explicit data root, the detached SHA-256, and optional extra member pins. Resolve the run under `derived/acs/targets/<run_id>/`. Use the same five basenames and published schemas as the eventual opening. The test fixture creates the trust record outside the inventory. |
| Prediction envelope | An explicit package root and an independently supplied detached SHA-256 for `package.json`. The strict JSON object has `schema_version=geography-flow-fixture-v1`, package ID and version, named artifact ID/version/digest, feature sources and training lineage, frame ID/version and eligibility evidence, map and predictor versions, feature-preprocessing and prediction-code digests, and reference, point, jobs and calibration receipts. The calibration receipt identifies independent source, scope, objective, reference-first fit order, fitted versions and independence evidence including overlap with any descriptive use. Include a `files` object of exact member basenames, byte sizes and SHA-256. Freeze finite `alpha`, `beta` and a finite rectangular `W` in JSON. The proposed independent OD-count source and conditional-likelihood fit require owner approval at admission. Executing the judge uses fitted parameters and receipt metadata. |
| Three typed Parquets | `frame.parquet` has one row per eligible workplace endpoint. `endpoint_map.parquet` has one row per independently resolved or explicitly unresolved endpoint/role. `features.parquet` has one row per role-specific feature record. Each uses `unit_type, state_fips, area_code: String` and `puma_vintage: Int64`. The map adds `role: String, feature_id: String?, unresolved_reason: String?` with exactly one of the nullable fields populated. Features add `role, feature_id: String`, `latitude_deg, longitude_deg, jobs: Float64?`, and `vector: List(Float64)?`. Jobs apply to workplace records. Non-null vector elements follow the frozen preprocessing and matrix dimensions. A null needed input has an explicit coverage disposition. The frame holds the eligible keys independently of feature availability. |
| Fixture policies and outputs | `CoverageMinimums(min_origins: int, min_cells: int)` carries small synthetic thresholds in tests and the spec's absolute floors for a later admitted opening. `EvaluationResult` carries a status, fixed reasons, aggregate coverage when available and an optional aggregate score. A separate opening log records provenance and disposition. |

Use the existing `TARGET_SCHEMA`, `UNIT_SCHEMA`, `SUPPORT_SCHEMA`, `REPLICATE_SCHEMA`, `STAT_KEY_COLUMNS`, `PRODUCTS` and `REPLICATES` from the target contracts. The published observed file has no `view` column. Add the literal `observed` for joining. The target file identifies the product by the statistic scope. The support and replicate files carry the product ID. In `report.json` the exact product is nested under `products[*].product`, and its `target_rows` counts both measures. Check table row metadata against the inventory and use the committed measure-specific totals for the later production opening.

| Path | Responsibility |
| --- | --- |
| `src/embedding_data/geography_flow_evidence.py` | Authenticate selected evidence and package files, validate published panel and read selected replicates. |
| `src/embedding_data/geography_flow_prediction.py` | Validate the package contract, resolve endpoints and compute both full-domain predictions. |
| `src/embedding_data/geography_flow.py` | Freeze the shared score set, compute coverage and paired scores, and orchestrate the logged fixture opening. |
| `tests/geography_flow_fixtures.py` | Generate synthetic published bundles and prediction packages with the committed schemas and detached fixture pins. |
| `tests/test_geography_flow_evidence.py`, `tests/test_geography_flow_prediction.py`, `tests/test_geography_flow.py` | Verify the reader, predictors and complete opening through public fixture outcomes. |

### Task 1. Authenticate only the named aggregate evidence

- Create: `src/embedding_data/geography_flow_evidence.py`
- Create: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow_evidence.py`

**Interfaces.** Define `EvidenceSelection(data_root: Path, run_id: str, outputs_sha256: str, member_pins: Mapping[str, str])`. `authenticate_evidence(selection: EvidenceSelection) -> AuthenticatedEvidence` returns the verified run and `files: AuthenticatedFiles`. `authenticate_files(directory: Path, manifest_name: str, detached_sha256: str, members: tuple[str, ...], *, inventory_key: str | None = None, member_pins: Mapping[str, str] | None = None) -> AuthenticatedFiles` returns `AuthenticatedFiles` with `manifest: dict`, `records: dict[str, dict]` and `paths: dict[str, Path]`. Define `REQUIRED_MEMBERS` as the five evidence basenames below. `AuthenticatedFiles.recheck() -> None` verifies stable identity. Raise `FlowRefused(reason: str)` with a fixed reason string. Start `write_evidence(root: Path) -> EvidenceSelection` in the fixture helper. Build it with the committed full ordered schemas from the start.

- [ ] **Write refusal tests.** In `test_inventory_precedes_parsers` and `test_only_allowlisted_members_open` instrument file opens and parsers. Assert `detached_pin` and zero JSON member/Parquet parser calls for a wrong detached hash. With valid pins assert the opened members equal the five required basenames. An inventory entry for `targets_canonical.parquet` must cause zero opens of that file.
- [ ] **Write tamper tests.** In `test_member_authentication_refusals`, parametrize a missing replicate file, wrong size, same-size byte change, inventory/O20-style pin disagreement, duplicate JSON key, and symlink. Assert `member_identity` for missing, size, digest or unsafe path, and `inventory` for malformed inventory. In `test_member_replacement_refuses`, replace a verified file with an identical byte copy at the same path and assert `member_identity` on recheck. In the allowlist test also assert `set(result.files.records) == set(REQUIRED_MEMBERS)`.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow_evidence.py`. Expect failure at the missing reader interface.
- [ ] **Implement authentication.** Authenticate `outputs.json` before trusting its content, then require regular files, size and SHA-256 for `report.json`, `targets_observed.parquet`, `target_support.parquet`, `target_units.parquet` and `replicate_estimates.parquet` before any member parser can run. Require selected Parquet inventory row metadata. Validate names against the allowlist and reject unsafe paths. Reuse `safe_path`, `sha256_file` and the strict JSON rules in `acs_mapping_inputs.py`. Follow the stable device/inode/size/time checks in `scripts/measure_acs_headline_minimum_count.py` around hashing, parsing and final result publication. Its four-member reader includes canonical targets and has a different authority boundary. Use the configured `inventory_key='files'` for the independently pinned prediction envelope in Task 3.
- [ ] **Green.** Rerun the Task 1 command. Expect all evidence authentication tests to pass.
- [ ] **Commit.** Stage the three files above, run the host checks and commit with `feat: authenticate geography flow evidence`.

### Task 2. Reconcile the original directed panel

- Modify: `src/embedding_data/geography_flow_evidence.py`
- Modify: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow_evidence.py`

**Interfaces.** `read_panel(evidence: AuthenticatedEvidence) -> PublishedPanel`. Define `EndpointKey(unit_type: str, state_fips: str, area_code: str, puma_vintage: int)`. `PublishedPanel.cells: pl.DataFrame` contains each original published cell with `STAT_KEY_COLUMNS`, full product ID, observed share, published count and flags, cell and denominator masses, exact weight sums and both resolved registry identities. `read_replicates(evidence: AuthenticatedEvidence, score_keys: pl.DataFrame) -> pl.DataFrame` projects the full statistic key, product ID, replicate ID, estimate, status and reason for keys selected in Task 4. Task 5 validates the resulting required replicate set.

- [ ] **Write panel tests.** In `test_original_panel_keeps_typed_endpoints_and_below_floor` assert that a published 31-count share survives the reader and the two role IDs and state strings survive a fixture with repeated `00001` and states `01` and `02`. Include an actual same-area flow, an annual component and another stratum sharing endpoint codes. Assert the read returns only the named product and measure with original values and support. For the 31-count cell, assert `(row["n_unweighted"], row["value"], row["denominator_mass"]) == (31, 0.25, 64.0)` using an exact cell mass of 16. In `test_reconcile_refusals` repin after each synthetic mutation. Assert refusal for substituted product metadata, duplicate observed key differing only in SE method, target-only or defined-support-only key, count disagreement, missing or conflicting flags, wrong registry role/vintage or duplicate endpoint, or exact mass and published denominator mismatch including one attributable only to a 31-count cell. Use `report_identity`, `panel_key`, `panel_support`, `unit_identity` and `denominator_reconciliation` for those respective failure classes.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow_evidence.py`. Expect the new panel tests to fail at the missing reader interface.
- [ ] **Implement the panel reader.** After authentication, check ordered Parquet schemas with `pl.read_parquet_schema` before projecting rows. Check the report schema, run, selected table metadata and exact `Product` fields, including `annual-core-2023-2024`, `residence2020-work-migration2020` and pool divisor 2. Scope observed rows by source `acs`, `civilian_employed:strict` and the complete registered statistic metadata. Join in both directions against defined pooled cell support on the full key, requiring the exact support product, `record_kind=cell`, `component_year=0` and matching count and flags. Join the registry twice on `(unit_type, unit)`. Require unique native-area identities in the correct roles (`residence_puma` with `residence`, `work_migration_puma` with `workplace`), 2020 vintage, two-digit state and five-digit area strings and canonical unit IDs. Check positive finite stored masses, common denominator and exact native sums, including closure of the sum of exact published cell weights to the common exact origin denominator before filtering. Sum exact weights without rounding, for example with scaled integers or exact rational arithmetic. Verify that each pooled mass equals Float64-converted exact weight divided by 2, that `value == cell_mass / denominator_mass`, and that `n_weighted == cell_mass`. Pass the original stored share through. Project and predicate-push aggregate reads with Polars, rechecking identity. For replicates, project the replicate schema, filter by statistic scope, then semi-join on full statistic keys so wrong-product rows for a required key can be refused by Task 5. Retain duplicate rows for validation. Do not use the whole Stage 9 verifier, which opens other members and producer inputs.
- [ ] **Green.** Rerun the Task 2 command. Expect the reconciliation and authentication tests to pass.
- [ ] **Commit.** Stage the three files above, run the host checks and commit with `feat: reconcile the directed ACS commuting panel`.

### Task 3. Prepare the frozen predictions on the complete frame

- Create: `src/embedding_data/geography_flow_prediction.py`
- Modify: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow_prediction.py`

**Interfaces.** `PredictionSelection(root: Path, package_sha256: str)`. `load_predictors(selection: PredictionSelection) -> FrozenPredictors`. `FrozenPredictors.files: AuthenticatedFiles`, `frame: tuple[EndpointKey, ...]`, `endpoint_disposition(key: EndpointKey, role: str) -> tuple[str | None, str | None]` (reference and candidate reason, with `None` for compatible inputs), and `predict_origin(origin: EndpointKey) -> OriginPrediction`. `OriginPrediction` holds `reference, candidate: Mapping[EndpointKey, float] | None` and `reference_reason, candidate_reason: str | None`. A successful mapping contains the entire frame. A failed model carries a reason and no mapping. Reuse Task 1 for package authentication and Task 2 for typed keys. Add `write_predictors(root: Path) -> PredictionSelection` to the fixtures.

- [ ] **Write predictor tests.** In `test_full_frame_normalizes_unobserved_and_within_area_destinations` give three workplace keys, zero distances and zero jobs, and directed terms `(0, log(2), log(4))`. Assert `tuple(prediction.reference.values()) == approx((1/3, 1/3, 1/3))` and `tuple(prediction.candidate.values()) == approx((1/7, 2/7, 4/7))` in the fixture’s sorted frame order, including the frame-only destination. Construct opposing ordered flows with different directed terms and assert each result follows its role-specific vectors. In `test_gravity_formula_and_stability` set `alpha = beta = 1`, origin point `(0, 179)`, and destinations at `(0, 179)` and `(0, -179)` with 0 and 3 jobs. Assert reference weights proportional to `(1, 4 / (1 + 6371 * radians(2)))`. Add a common finite candidate logit offset of 1,000 and assert unchanged candidate shares within `1e-12`.
- [ ] **Write coverage and refusal tests.** In `test_frame_only_destination_requires_both_models`, remove the vector at a frame-only destination and assert the reference has support but the origin cannot yield a paired prediction. In `test_invalid_prediction_package` repin fixtures for a repeated frame key, resolved feature metadata contradicting the native role/state, wrong matrix shape, invalid coordinates or jobs, nonfinite values and missing lineage receipts. Assert `prediction_frame`, `prediction_mapping`, `prediction_parameters`, `prediction_features` or `prediction_receipt` as applicable. A valid `missing` or `ambiguous` map row yields the corresponding unresolved reason without fallback.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow_prediction.py`. Expect failure at the missing predictor interface.
- [ ] **Implement package validation and prediction.** Resolve exact native keys in an ordered role. A resolution needs one record agreeing with its own typed metadata, and an unresolved or absent record yields a coverage reason. Validate vector lengths against `W`, with rows for origin coordinates and columns for workplace coordinates in vector space. Use the same frozen `alpha` and `beta` for both models. Compute `beta * log1p(jobs) - alpha * log1p(distance_km)` using great-circle distance between pinned role points, and add `x_origin^T W x_workplace` for the candidate. For fixtures use a spherical radius of 6,371 km as prediction-code metadata, subject to package review. Normalize each model with a max-shifted softmax over every key in the independently supplied frame. Require complete finite logits, finite nonnegative shares and unit sums within absolute tolerance `1e-12` using stable summation. A numerical normalization failure stops the opening. Predictors take only the frozen package and requested typed origin. An observed value, denominator, count or published destination list never enters prediction or package preparation.
- [ ] **Green.** Rerun the Task 3 command. Expect all predictor tests to pass.
- [ ] **Commit.** Stage the files above, run the host checks and commit with `feat: predict directed shares on the frozen workplace frame`.

### Task 4. Audit frame compatibility and freeze shared coverage

- Create: `src/embedding_data/geography_flow.py`
- Modify: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow.py`

**Interfaces.** `build_coverage(panel: PublishedPanel, predictors: FrozenPredictors, minimums: CoverageMinimums) -> CoverageResult`. `CoverageResult` contains `passed: bool`, `summary: dict`, `scored_destinations_by_origin: Mapping[EndpointKey, int]`, and `score_cells: pl.DataFrame` with original keys, full product ID, observed share, count and flags, original denominator and both probabilities named `reference_share` and `candidate_share`. `require_score_cells(coverage: CoverageResult) -> pl.DataFrame` raises `FlowRefused('coverage_minimum')` on a failed gate. `CoverageMinimums` uses the two integer fields in the contract.

- [ ] **Write gate tests.** In `test_audit_precedes_floor` supply an unframed destination used only on a 31-count row and assert `frame_compatibility` before any call to `predict_origin`. In `test_frame_only_gap_blocks_every_affected_origin` assert the complete-frame failure produces zero score cells even though all floor-retained cells have point features. In `test_shared_coverage_retains_zero_cell_origins` use four typed origins with counts `(32,40,31), (32,), (31,), (32,)`, with only the last origin unresolved. Assert `published, floor, scored` counts of `(6,4,3)` for cells and `(198,136,104)` for support, per-origin scored destination counts `(2,1,0,0)`, and 2/4 origin retention. Assert state subtotals close to those totals, including the below-floor and unresolved losses. In `test_coverage_minimum_boundaries` assert a summary of `(2216,5805)` passes and either integer one below fails using the production minima. Assert the scorer cannot receive an empty or below-minimum panel. For the same requested origin, assert the probabilities on surviving keys stay identical when another in-frame cell moves across the floor.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow.py`. Expect failure at the missing coverage interface.
- [ ] **Implement coverage.** First compare every published workplace identity with the independently frozen frame. Start the audit with all published typed origins. Apply the inclusive count floor, audit endpoint availability for each model, then require full-frame support for both models at the origin. Record the actual common cell-key set. Tally disjoint first losses by floor, endpoint reason and full-denominator reason, with model-specific diagnostics for asymmetric availability. Report stage totals and losses by origin state, distinct typed scored destinations per typed origin including zeros, and scored cell and unweighted support fractions against original and floor totals. Encode an empty denominator as an unavailable fraction. Keep typed keys and origin-level diagnostics local, with histograms and state aggregates for the fixture report. A minimum failure carries only aggregate coverage and refusal into the opening outcome. No fallback, renormalization or threshold relaxation follows a gap.
- [ ] **Green.** Rerun the Task 4 command. Expect the coverage tests to pass.
- [ ] **Commit.** Stage the files above, run the host checks and commit with `feat: gate geography flow scoring on shared coverage`.

### Task 5. Score the shared panel with paired ACS replicates

- Modify: `src/embedding_data/geography_flow.py`
- Modify: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow.py`

**Interfaces.** `score_panel(coverage: CoverageResult, replicates: pl.DataFrame) -> ScoreResult` consumes Task 4 coverage and Task 2 replicate projection. `ScoreResult` has `reference_loss_pp, candidate_loss_pp, improvement_pp: float`, `se_pp: float | None`, `interval_pp: tuple[float, float] | None`, `decision: str` and aggregate `undefined_replicate_reasons: Mapping[str, int]`.

- [ ] **Write exact scoring tests.** In `test_equal_origin_loss_and_paired_replicate_interval` use one cell at origin A and two at B. Point shares are `(0.5; 0.25, 0.5)`, reference predictions `(0.25; 0.25, 0.25)`, and candidate predictions `(0.5; 0.375, 0.375)`. Assert losses of `(18.75, 6.25)` pp and a contrast of `12.5` pp. For replicate 1 use `(-0.125; 0.5, 0.5)` and for IDs 2–80 use the point shares. Shuffle replicate rows. Assert `Delta_1 = -0.0625` via its implied `se_pp == approx(100 * sqrt((4 / 80) * 0.1875**2))`, exact normal interval arithmetic within float tolerance, and `candidate_better`. Swap model predictions to assert `reference_better` and reverse the interval. Test an interval endpoint equal to zero and exact point/replicate ties for `inconclusive`. Use the same replicate tensor for both models in every case.
- [ ] **Write replicate tests.** In `test_undefined_and_malformed_replicates`, replace a required row by a valid `zero_denominator` row with null estimate and reason. Assert the point contrast stays `12.5` pp, the SE and interval are null, and the reason count is retained with decision `inconclusive`. Delete a row, duplicate a row, use ID 81, change its product or full statistic key, or inject a nonfinite defined estimate. Assert `replicate_key` or `replicate_status` refusal and no score. Include a malformed row alongside an explicitly undefined one to ensure structural validation precedes the point-only fallback.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow.py`. Expect the new scoring tests to fail at the missing score interface.
- [ ] **Implement the paired scorer.** Validate exactly one selected-product row per `STAT_KEY_COLUMNS` and ID 1–80 for every scored cell. Validate `defined` finite estimates with null reason. Accept `zero_denominator` and `nonfinite_ratio` with null estimate and `reason == status`, as emitted by the producer. Keep finite signed estimates at their stored precision. Freeze both prediction vectors and the cell set. Calculate absolute share errors, average cells within each origin, and average origin means equally. Take reference loss minus candidate loss. For each ACS replicate index compute both losses on that same fixed panel, then their paired contrast. Reuse the existing `acs_target_estimation.replicate_se` for the `4/80` variance factor around the full point contrast. Use `Delta ± 1.96 * SE` and zero margin. The full interval must be strictly above or below zero for a directional decision. Validate the complete replicate set before returning a point-only result for a well-formed undefined estimate. Convert results to percentage points at report time. Record that the working SE conditions on the frozen panel and omits mapping, artifact and panel selection uncertainty. The normal interval is approximate, including at absolute-error ties.
- [ ] **Green.** Rerun the Task 5 command. Expect the coverage and paired-score tests to pass.
- [ ] **Commit.** Stage the files above, run the host checks and commit with `feat: score paired geography flow agreement`.

### Task 6. Demonstrate one logged fixture opening

- Modify: `src/embedding_data/geography_flow.py`
- Modify: `tests/geography_flow_fixtures.py`
- Test: `tests/test_geography_flow.py`

**Interfaces.** `evaluate_fixture(evidence: EvidenceSelection, prediction: PredictionSelection, *, minimums: CoverageMinimums, log_path: Path) -> EvaluationResult` uses the earlier tasks. `EvaluationResult` has `status: str` (`scored` or `refused`), `reason: str | None`, `coverage: dict | None` and `score: ScoreResult | None`. The opening log is a new JSON Lines file at the explicit fixture location, with a start and a terminal event.

- [ ] **Write full-path tests.** In `test_logged_fixture_opens_in_order` assert pin verification, panel and frame audit, shared coverage, replicate key read, and score in that order. Assert both log events say `fixture_software_check`. The start records the spec base, synthetic IDs, frozen rules and expected pins. The terminal event adds verified member and package digests as available and the coverage disposition. Assert the result and log contain no cell rows or vector values. Assert real r5 identity refuses with `admission_pending` at the fixture boundary, before any path lookup, including an inventory stat. In `test_failed_opening_cannot_produce_score`, assert bad member bytes, frame incompatibility and below-minimum coverage all return a terminal refusal and no scoring call. Below-minimum coverage also makes no replicate-row parse call. Test propagation of the well-formed undefined replicate outcome and refusal for a changed verified input before publication.
- [ ] **Red.** Run `uv run --offline --locked pytest -q tests/test_geography_flow.py`. Expect the opening tests to fail at the missing fixture orchestration interface.
- [ ] **Implement the fixture opening.** Accept only trusted synthetic test selections with a fixture run ID and the fixture package schema. Check fixture authority before any evidence filesystem access. Create the opening log after the fixture authority check and before input authentication. Authenticate and freeze the package and rules before parsing panel data, authenticate the selected evidence, and audit coverage before retrieving replicate values. On a failed gate log the aggregate disposition and end the opening. Use deterministic rule, reason and status values in both log events. On a valid score recheck both authenticated inputs before returning the result and record success once. Use fixed refusal reasons and JSON without nonfinite numbers. Report only approved aggregate fields and mark fixture output as a software check. An occupied log path refuses with `opening_log` before evidence access and leaves the prior opening intact.
- [ ] **Green.** Run `uv run --offline --locked pytest -q tests/test_geography_flow_evidence.py tests/test_geography_flow_prediction.py tests/test_geography_flow.py`. Expect all three suites to pass.
- [ ] **Verify the fixture implementation.** Run `uv run --offline --locked ruff check src/embedding_data/geography_flow*.py tests/geography_flow_fixtures.py tests/test_geography_flow*.py`. Expect no lint errors. After the host checks, run `uv run --offline --locked pytest` and `uv run --offline --locked behave`. Expect both to pass with the network canary deselected from pytest.
- [ ] **Commit.** Stage the files above, run the host checks and commit with `feat: run the logged geography flow fixture judge`. Return command results and the fixture-only status to the owner.

## Later Opening Gate

This is the operational dependency and acceptance sequence for the consumer. The owner reviews the concrete package and any required plan changes before production wiring. The operational commuting entry is a separate approval and edit.

1. Freeze the actual artifact, approved endpoint map, frame, points, jobs, reference parameters, matrix, code and calibration receipts in their decision homes. Verify calibration independence, including overlapping descriptive evidence. Revisit the provisional contract against those inputs. Freeze rules, thresholds and publication scope before reading evidence.
2. Require the approved operational commuting entry to bind the exact role, product, measure, named consumer spec and admitting commit, run, detached hash and all five members, including replicates. Pending, missing or mismatched authority stops the opening before any r5 filesystem access. Document the reviewed production call and its data root as part of the admitting package.
3. After these approvals and the host checks, log the opening and use `stage9_acs_targets_20261126_r5` under `derived/acs/targets/` in the designated data root. Use these committed O20 pins with authenticated inventory byte sizes.

   | File | SHA-256 |
   | --- | --- |
   | `outputs.json` | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
   | `report.json` | `28be9855a917167e9ef0a7b57f98ac042f3850e327f3645c3398e31a17bb588e` |
   | `targets_observed.parquet` | `172dbb991f8d83c4133a218ea1e70d70864d72c0f9fc0ee99f7e69495869ba14` |
   | `target_support.parquet` | `765bec4eb6033ea1d04ba1eb69b5f0483ceae349355b9fc89fba12686d28dde4` |
   | `target_units.parquet`, `replicate_estimates.parquet` | Exact member records from the authenticated inventory, plus any pins the admitting entry adds |

4. Within that sealed opening reconcile the exact product, including observed published and floor counts and support against the committed anchors. Measure authenticated post-mapping coverage and record the actual paired intersection, reason and state breakdowns, and per-origin counts in the approved audit. Stop before scoring on frame incompatibility, reconciliation failure or a failed minimum. Return the gap to the owner. A revised comparison requires separate approval and independent evidence. Any new member or run needs an upstream entry amendment. Any extra geographic exclusion, split restriction or intersection needs fresh exact counts.
5. On an eligible opening use Task 5's paired scorer with the authenticated replicate rows. Record the spec and bundle IDs, verified member and predictor digests, frozen rules, coverage and outcome. Publish only the approved aggregates with IPUMS USA attribution, coverage and uncertainty limitations. The Stage 28 counts measure the pre-mapping panel. The result applies to the covered cells and origins of this one sealed comparison.
