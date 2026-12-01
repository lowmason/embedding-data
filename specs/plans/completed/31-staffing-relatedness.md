# Observed ACS Staffing Relatedness Implementation Plan

**Status: COMPLETE (2026-12-01)** — executed via subagent-driven-development; nothing deferred

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) or executing-plans when the owner chooses inline execution at handoff. Steps use checkbox syntax for tracking.

**Goal:** Build a fixture-backed judge for whether frozen staffing predictions from D9 improve within-industry occupation ordering over a matched industry-identifier reference.

**Architecture:** An opening boundary admits and authenticates synthetic evidence. A reader selects and screens the exact published panel shape, then typed mappings and frozen predictions determine common support. A pure scorer evaluates the same pairs in both arms and in all 80 replicates.

**Tech Stack:** Python 3.14, uv, Polars for Parquet and joins, pytest, and standard-library hashing and rational arithmetic.

**Spec:** [Observed ACS staffing relatedness](../../staffing-relatedness.md) at `1323d00623adfefbab06573b8b30d7005fa517ae`.

## Global Constraints

- The approved implementation scope is fixture-only. Generate all test inputs in memory or pytest-owned temporary storage. Real r5 access, including existence checks, path resolution, schema reads, hashing and verification, requires the opening gate below.
- One sealed judge-only panel. Exact product `52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79`, `staffing_pattern`, `industry_occupation`, `observed`, `strict`, `civilian_employed`, pooled 2023 and 2024, `forward_share`.
- Preserve the published all-eligible-observed-occupation denominator and `size_gate_pending`. The adopted screen requires a defined positive share, `n_unweighted ≥ 1`, and positive replicate SE with `se / value ≤ 0.30` at stored precision. Omitted cells stay missing.
- The candidate uses the unreduced 384-dimensional NAICS 2022 D9 table at `checkpoints/plan9_exit/text_only.parquet`, SHA-256 `f4fb4f574f880c940ee8cf44c7f86615638e59f113b527d0b86973cd45ba32ff`, and a regularized linear readout with one scalar per supported occupation. The reference uses one-hot indicators over the same mapped industry nodes. Both arms require the same independent evidence, outcome, objective, mapping and development and tuning budget. Follow the [domain-space ADR][domain-adr].
- Keep all 257 published industries in the coverage denominator. A positive decision requires at least 232 industries with a usable pair, a paired gain of at least 0.02 and a positive difference in all 80 replicates.
- Apply O20's four common conditions. Require owner-approved role, consumer and opening before access, authenticate the named r5 evidence, apply the exact screen, and enforce R8.4 and AM4 within their scopes. Keep judging cells, derivatives and overlapping descriptive findings out of fitting, tuning and selection. Any change of use requires its own upstream decision. Cite IPUMS USA when reporting ACS evidence.
- Add consumer modules and tests using the existing uv environment. Keep `pyproject.toml`, `uv.lock`, and modules in the frozen r5 software inventory intact. The fixture entry point is a library call in this repository.
- Before future commits, full suites or full-data commands, follow [CLAUDE.md](../../../CLAUDE.md) and run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`. Stop on an active ACS production process.
- Upstream protocol edits, Stage 28 decisions, the descriptive canonical staffing check and other ACS consumers have their own homes.

## Review Focus

- Missing or mismatched approval and a failed opening log must leave evidence untouched, even with correct-looking hashes. Task 1 pins zero reads.
- A hash or size mismatch on a late member must stop the run before decoding any member payload. Task 1 tests a corrupted file with only an inventory pin.
- A numerically identical cell in another view, annual component or measure must never repair missing pooled support or a replicate. Task 2 tests those near matches.
- A mapping collision with a screened-out label can still invalidate a retained label. Task 3 tests the collision and preserves the original roster.
- A replicate tie keeps the full-sample pair and gives each arm half credit. Task 4 tests that a zero difference blocks a positive decision.

## Decisions

- **D1** (owner, brief, 2026-12-01): House the staffing consumer spec and implementation plan in embedding-data. Applied in the Global Constraints and Tasks 1–4.
- **D2** (owner, plan review, 2026-12-01): Approve the fixture-only scope and in-memory contract for frozen scores, verified typed mappings and documented common fit support. Applied in the Global Constraints and Tasks 1–4.

## Owner review and activation prerequisites

**Approved fixture scope.** The tasks below consume precomputed fixture scores, verified typed mappings and documented common fit support through an in-memory interface. A later release may supply exact frozen scores or a frozen scoring procedure that produces those scores at this boundary. Task 1 would need the release identities and independent fit approval, Task 3 the label namespace, crosswalk and support, and Task 4 the corresponding report provenance. Task 2's panel reader consumes the same r5 stratum independently of the fit source. The score and decision rules follow the current spec.

1. **Artifact and reference gate.** The owner must approve an exact fit source and vintage and record permission for this use, evidence of independence from judging cells and their derivatives, and any feature, calibration or tuning inputs. Confirm matched development rules and fit support. Freeze the D9 identity, fitted arms, mapping, support, scoring inputs or procedures and rule version. Bring source-specific fitting, the development-label crosswalk and the release and adapter design to the owner once the source is established. Any cold-start rule or aggregation of mappings requires separate owner review.
2. **Shared protocol prerequisite.** The owner-approved staffing entry in [the shared protocol](../../evaluation-protocol.md) must name this exact judge-only use, selected members, approved consumer spec and admitting commit. The committed O20 proposal records the assignment and common conditions. The shared protocol owns admission and the evidence member list.
3. **Real opening gate.** Designate the data root. Validate the approved protocol entry, admitting commit, run and member pins, artifact and rule identities, and use restrictions from trusted records independent of r5. Log the opening with those identities and pins. Only then may a separately approved activation construct the real evidence source and authenticate `outputs.json` and the named members of `stage9_acs_targets_20261126_r5` under `derived/acs/targets/` in the designated root. A new run or scoring member requires an evidence entry amendment.

| Member at an authorized opening | Expected SHA-256 |
| --- | --- |
| `outputs.json` | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` detached pin |
| `report.json` | `28be9855a917167e9ef0a7b57f98ac042f3850e327f3645c3398e31a17bb588e` |
| `targets_observed.parquet` | `172dbb991f8d83c4133a218ea1e70d70864d72c0f9fc0ee99f7e69495869ba14` |
| `target_support.parquet` | `765bec4eb6033ea1d04ba1eb69b5f0483ceae349355b9fc89fba12686d28dde4` |
| `target_units.parquet` | Authenticated inventory |
| `replicate_estimates.parquet` | Authenticated inventory |

Review the production reader at activation. It must preserve authenticated file identity through decoding and detect drift. Use streaming hashes and filter and project Parquet before collecting. The committed r5 finding records 1,439,494,720 rows in the full replicate table. Reconcile the pre-mapping counts to Stage 28, which found 257 published industries and 255 with at least two screened occupations. Final usable coverage is unknown.

## File structure

| Path | Responsibility |
| --- | --- |
| `src/embedding_data/staffing_evidence.py` | Opening approval and logging checks, authenticated member access on fixtures, refusal reasons |
| `src/embedding_data/staffing_panel.py` | Scope, statistic keys, screen, unit registry and numbered replicate joins |
| `src/embedding_data/staffing_predictions.py` | Frozen score contract, typed identity checks and common pair eligibility |
| `src/embedding_data/staffing_judge.py` | Concordance, replicate stability, decision and fixture entry point |
| `tests/staffing_fixtures.py` and the four task test files | Synthetic input builders and checks |

---

### Task 1: Refuse unapproved openings and authenticate fixture evidence

**Files**

- Create: `src/embedding_data/staffing_evidence.py`
- Test: `tests/test_staffing_evidence.py`

**Interfaces**

- `OpeningRequest` carries kind (`fixture` or `r5`), protocol entry identity, consumer spec path and commit, role, product ID, measure, run ID, exact payload member names, detached inventory digest and `FrozenIdentity`.
- `FrozenIdentity` carries SHA-256 identities for the feature table, candidate, reference, mapping, common support and rules, plus an independent fit approval identity. Fixture identities are synthetic.
- `FixtureApproval` is a trusted test input carrying the approved request and any separate payload member pins. The application receives the request and approval as distinct inputs.
- `EvidenceSource.open_member(name: str) -> BinaryIO` supplies a seekable test stream. The fixture provider takes generated bytes.
- `open_staffing_evidence(request: OpeningRequest, approval: FixtureApproval | None, source: EvidenceSource, record_opening: Callable[[OpeningRequest], None]) -> AbstractContextManager[OpenedEvidence]`. `OpenedEvidence` holds the authenticated member streams and a receipt with the request and verified payload sizes and hashes. `StaffingRefused` carries a stable `reason: str`.

- [x] **Step 1. Write the failing tests.** Track open and log calls on a synthetic source. In `test_opening_refuses_before_any_evidence_access`, test absent approval, each mismatched request field (including fit approval identity and member set), `kind='r5'` with matching synthetic approval, and the real run ID with `kind='fixture'`. In `test_log_failure_precedes_inventory_access`, raise `OSError` from the logger.

  ```python
  assert source.opened == []
  assert exc.value.reason == expected_reason  # opening_not_approved, real_opening_disabled, opening_log_failed
  ```

  In `test_detached_pin_is_checked_before_inventory_is_trusted`, use malformed JSON with a wrong pin. Assert `reason == 'inventory_pin'` and `source.opened == ['outputs.json']`. In `test_used_members_are_verified_before_exposure`, vary absent or duplicate inventory record, wrong size, wrong digest and wrong separate pin. Include a changed `replicate_estimates.parquet` after generating its inventory. Assert `reason == 'member_integrity'` and that the context body was never entered. In `test_authenticated_fixture_yields_verified_bytes`, assert the log precedes the inventory open, each of the five payloads is verified, and extra inventory entries stay unopened.
- [x] **Step 2. Run the red check.** Run `uv run --locked pytest tests/test_staffing_evidence.py -q`. Expect failure because the evidence interface is absent.
- [x] **Step 3. Implement the opening boundary.** Require matching trusted approval, the exact judge scope, run ID `staffing-fixture-v1`, and the five named payloads. Refuse real access before consulting the source or logger. After logging, hash `outputs.json` before decoding it. Check the authenticated inventory's `size` and `sha256` for each payload and compare separate pins where listed. Hash before exposing any payload stream, rewind the verified streams, and close them on exit or error. The only provider exercised in this plan reads synthetic inputs. At activation, reuse `target_io.relative_file` for confined paths and follow the existing detached inventory pattern for ordered trust checks. The full-bundle verifier reads beyond the approved member list.
- [x] **Step 4. Run the green check.** Run `uv run --locked pytest tests/test_staffing_evidence.py -q`. Expect all tests to pass.
- [x] **Step 5. Commit.** Run `git add src/embedding_data/staffing_evidence.py tests/test_staffing_evidence.py` and `git commit -m "feat: gate and authenticate staffing fixtures"`.

  > Deviation: The initial coverage hook was interrupted. The recovered commit passed the focused checks and standard file hooks. Task 4 supplied full offline verification.

### Task 2: Select the published stratum and join pooled evidence

**Files**

- Create: `src/embedding_data/staffing_panel.py`
- Test: `tests/staffing_fixtures.py`, `tests/test_staffing_panel.py`

**Interfaces**

- Consumes Task 1's `OpenedEvidence` and `StaffingRefused`.
- `UnitKey = tuple[str, str]` holds `(unit_type, unit)`. `StatKey` holds the ordered full key below.
- `read_staffing_panel(evidence: OpenedEvidence) -> StaffPanel`. `StaffPanel` holds `published_industries: frozenset[UnitKey]`, `retained: tuple[PointShare, ...]`, `units: Mapping[UnitKey, UnitIdentity]` for published endpoints, and `screen_exclusions: Mapping[str, int]`. `PointShare` holds `key: StatKey`, typed `industry` and `occupation` keys, `value: float`, `se: float`, `n_unweighted: int`, pooled `denominator_mass: float` and `denominator_n_unweighted: int`, and `flags: tuple[str, ...]`. `UnitIdentity` holds ACS code system, source scheme, native vintage, lookup ID, source token and paired Census code.
- `read_replicates(evidence: OpenedEvidence, required: frozenset[StatKey]) -> Mapping[StatKey, tuple[float, ...]]`. Each tuple is ordered by replicate number 1 through 80.

- [x] **Step 1. Write the failing tests.** Generate Parquets with `TARGET_SCHEMA` and `SUPPORT_SCHEMA`, `UNIT_SCHEMA`, and `REPLICATE_SCHEMA` from the existing target contracts. Build matching fixture metadata with `target_io.inventory` and serialize it with `target_io.write_json`. Put shared builders in `tests/staffing_fixtures.py`. In `test_screen_preserves_published_denominator`, include a count-1 boundary cell with `value=0.5`, `se=0.15`, support denominator mass 200 and `size_gate_pending`. Include cells with zero count, zero SE, null SE and SE one float above the boundary. Include an industry with no passing cells and an omitted occupation.

  ```python
  assert panel.published_industries == frozenset({industry_a, industry_b})
  assert [(row.occupation, row.value, row.denominator_mass) for row in panel.retained] == [
      (kept_occupation, 0.5, 200.0)
  ]
  assert 'size_gate_pending' in panel.retained[0].flags
  ```

  In `test_pooled_point_requires_the_exact_statistic_key`, remove matching pooled support and supply a 2023 component, wrong measure or wrong view. Assert `reason == 'point_support'`. Also check duplicate key or count mismatch (`point_support`), conflicting scope in the report (`product_scope`), and an absent typed endpoint in the registry (`unit_registry`). In `test_replicates_join_by_exact_key_and_number`, shuffle the records, add wrong-view and wrong-measure decoys, and assert the tuple equals the 80 estimates in number order. In `test_required_replicate_cannot_be_repaired`, parameterize a missing, duplicated, undefined, nonfinite or out-of-range record for a required key, with a near match present. Assert `reason == 'replicate_integrity'`.
- [x] **Step 2. Run the red check.** Run `uv run --locked pytest tests/test_staffing_panel.py -q`. Expect failure because the panel interface is absent.
- [x] **Step 3. Implement the panel and replicate readers.** Check the authenticated report's `acs-targets-v1` schema, run and unique `products[].product` entry against the exact scope, including `sample_set='annual-core-2023-2024'`, `vintage='acs-naics2022-soc2018'` and `pool_divisor=2`. Reconcile the report's `target_rows` for the selected product across its measures. Form the coverage roster from distinct typed industry keys in the published forward-share rows before filtering, as in the Stage 28 screen. The report describes product scope and row counts.

  Reuse `acs_target_contract.PRODUCTS`, `STAT_KEY_COLUMNS` and `REPLICATES`. The statistic key is `(view, source, family, unit_a_type, unit_a, unit_b_type, unit_b, measure, sample_set, vintage, universe)`. Set the point view to `observed` from the authenticated table. The source is `acs` and the encoded universe is `civilian_employed:strict`. Select support for the exact product with `record_kind='cell'` and `component_year=0`. Check uniqueness before excluding undefined points, then require a one-to-one full-key match of defined support with the published point rows. Check count agreement, SE status and flags. Confirm the pooled denominator mass and count are positive and agree across published shares in the same industry, then carry them from support. Apply the adopted screen at stored precision. Record screen exclusions for a nonpositive share, an insufficient count, undefined SE, zero SE or relative SE above the limit if present. Keep missing cells missing. Validate registry uniqueness and role-specific identity for published endpoints. For required replicates, match the full key, full product ID and divisor, and require exactly one defined finite estimate without an undefined reason for each number 1 through 80. A defined zero estimate is valid.
- [x] **Step 4. Run the green check.** Run `uv run --locked pytest tests/test_staffing_evidence.py tests/test_staffing_panel.py -q`. Expect all tests to pass.
- [x] **Step 5. Commit.** Run `git add src/embedding_data/staffing_panel.py tests/staffing_fixtures.py tests/test_staffing_panel.py` and `git commit -m "feat: assemble the observed staffing fixture panel"`.

  > Deviation: The task commits used focused verification and standard file hooks. Task 4 supplied full offline verification.

### Task 3: Resolve typed mappings and freeze common pairs

**Files**

- Create: `src/embedding_data/staffing_predictions.py`
- Test: `tests/test_staffing_predictions.py`

**Interfaces**

- Consumes `StaffPanel`, `PointShare`, `UnitKey`, `UnitIdentity` and `FrozenIdentity`.
- `FrozenInputs` contains `identity: FrozenIdentity`, `mapping: Mapping[UnitKey, MappingEntry]`, `fit_industries: frozenset[str]`, `fit_occupations: frozenset[str]`, and `candidate_scores` and `reference_scores`, each `Mapping[tuple[str, str], float]` keyed by `(mapped_industry_id, mapped_occupation_id)`. A `MappingEntry` contains the expected `UnitIdentity`, disposition (`mapped`, `unresolved` or `one_to_many`), optional matched ID and independent equivalence provenance for mapped identities.
- `make_pairs(panel: StaffPanel, frozen: FrozenInputs) -> PairPanel`. `PairPanel` contains ordered `pairs: tuple[Pair, ...]`, industry counts `published`, `screened`, `mapped`, `usable`, and exclusion counts `exclusions: Mapping[str, int]`. A `Pair` holds `left` and `right` `PointShare` values for one industry, and `candidate_order` and `reference_order` in `{-1, 0, 1}` for the sign of the left score relative to the right.

- [x] **Step 1. Write the failing tests.** In `test_mapping_exclusions_preserve_published_roster`, put one verified industry and three distinct alternatives on common support. Give a second industry retained occupations whose frozen entries are unlisted, ambiguous or outside fit support. Assert `published == 2`, `screened == 2`, `mapped == usable == 1`, exactly three unordered pairs and one count for each exclusion reason. In `test_collision_excludes_mapped_label_even_when_other_label_fails_screen`, give a retained and a screened-out occupation the same mapped ID. Assert `exclusions['mapping_collision'] == 1` among retained cells, the coverage roster still counts that industry, and no pair uses the ID. Test a prefix-only parent as unresolved. In `test_declared_identity_conflict_refuses`, vary scheme, vintage and role and assert `reason == 'mapping_identity'`. In `test_declared_support_requires_two_finite_scores`, vary a missing or nonfinite score in either arm and assert `reason == 'score_integrity'`, including on a retained cell left with no pair by a share tie or a singleton. In `test_share_tie_excludes_both_arms_and_score_tie_is_kept`, assert one share-tie exclusion and order 0 for each exact prediction tie on a remaining pair.
- [x] **Step 2. Run the red check.** Run `uv run --locked pytest tests/test_staffing_predictions.py -q`. Expect failure because the prediction interface is absent.
- [x] **Step 3. Implement the frozen input boundary and pairing.** Match expected ACS identities to the authenticated registry by typed key. A declared identity conflict is a refusal. Accept verified equivalents, including a parent only with explicit independent evidence of equivalence. A shared prefix or ancestor alone leaves it unresolved. Detect identity collisions per role across published endpoints before screening and exclude every involved label. Require common fit support for both mapped identities. On declared support require one finite score from each arm for each retained cell before discarding pairs. Keep published shares and denominators. Within each industry, enumerate distinct occupations in stable typed-key order, pairing each combination once. Derive ordering from comparisons of stored values. Exclude exact stored-share ties and retain exact score ties. Count retained cell exclusions once at the first applicable reason (`mapping_unlisted`, `mapping_unresolved`, `mapping_one_to_many`, `mapping_collision`, `unsupported_score`). Count excluded pairs under `share_tied_pairs`. Keep Task 2's screen exclusions. Count `screened` and `mapped` at two alternatives and `usable` at one unequal-share pair.

  **Fit-source dependency.** The label namespace, independent equivalence and exact common support come from the owner-approved release. The fixture interface consumes those declarations and precomputed scores.
- [x] **Step 4. Run the green check.** Run `uv run --locked pytest tests/test_staffing_panel.py tests/test_staffing_predictions.py -q`. Expect all tests to pass.
- [x] **Step 5. Commit.** Run `git add src/embedding_data/staffing_predictions.py tests/test_staffing_predictions.py` and `git commit -m "feat: validate frozen staffing predictions and common pairs"`.

  > Deviation: The task commits used focused verification and standard file hooks. Task 4 supplied full offline verification.

### Task 4: Score the sealed fixture panel and report the decision

**Files**

- Create: `src/embedding_data/staffing_judge.py`
- Test: `tests/test_staffing_judge.py`

**Interfaces**

- Consumes Tasks 1–3. `score_staffing(pairs: PairPanel, replicates: Mapping[StatKey, tuple[float, ...]]) -> ScoreSummary` yields both means, paired difference, uncertainty, counts and decision. `concordance_credit(observed_order: int, predicted_order: int) -> int` returns credit in half-point units. `staffing_decision(usable: int, delta: Fraction | None, replicate_deltas: tuple[Fraction, ...]) -> Decision` applies the thresholds. `Decision` has `positive: bool` and `reasons: tuple[str, ...]`.
- `evaluate_fixture(request: OpeningRequest, approval: FixtureApproval | None, source: EvidenceSource, frozen: FrozenInputs, record_opening: Callable[[OpeningRequest], None]) -> FixtureReport`. `FixtureReport` includes `evidence_kind='fixture'`, opening receipt and `summary: ScoreSummary`. The summary has the waterfall, exclusions, `pair_count`, both arms' score-tie counts, `candidate_mean`, `reference_mean`, `delta`, `replicate_se`, `replicate_range`, `replicate_positive`, `coverage` and `decision`. Empty-panel scores and uncertainty are null.

- [x] **Step 1. Write the failing tests.** In `test_point_concordance_weights_industries_equally`, give industry A shares `(0.6, 0.3, 0.1)`, candidate scores `(3, 3, 1)` and reference scores `(2, 1, 3)`. Give industry B shares `(0.6, 0.4)`, candidate scores `(0, 1)` and reference scores `(2, 1)`. Pad the published roster to 257 with singleton industries. Assert four pairs, one candidate prediction tie and no reference ties.

  ```python
  assert summary.candidate_mean == pytest.approx(5 / 12)
  assert summary.reference_mean == pytest.approx(2 / 3)
  assert summary.delta == pytest.approx(-1 / 4)
  assert summary.coverage == pytest.approx(2 / 257)
  ```

  In `test_coordinated_replicates_keep_the_point_pairs`, use a single pair with point difference 1. Supply 78 replicates matching the point ordering, one reversal and one exact replicate-share tie. Assert `concordance_credit(0, 1) == concordance_credit(0, -1) == 1`, `replicate_range == (-1.0, 1.0)`, `replicate_positive == 78`, `replicate_se == pytest.approx(0.5)` and a nonpositive decision. In `test_decision_thresholds`, assert that a gain of `Fraction(1, 50)`, 232 usable industries and 80 positive differences passes. Independently vary usable industries to 231, gain to `Fraction(199, 10_000)`, one difference to zero or negative, and replicate count to 79. Assert `coverage_below_floor`, `gain_below_floor`, `replicates_not_all_positive` or `replicate_integrity` respectively. In `test_no_usable_pairs_has_no_score`, assert null means and uncertainty, zero coverage and `no_usable_pairs`.

  In `test_end_to_end_staffing_fixture`, generate 257 synthetic industries, including 232 with two retained, mapped, scoreable occupations each. Give each of these pairs all 80 matching-order replicates, a correct candidate and a reversed reference. Assert the fixture marker, waterfall `(257, 232, 232, 232)`, both means `(1.0, 0.0)` and a positive fixture decision. Assert the same summary after shuffling input rows. Drop one required replicate and assert refusal with no result. Change a frozen identity and assert `frozen_identity` before any evidence access. Drop one published singleton industry and assert `published_roster` rather than accepting a smaller denominator.
- [x] **Step 2. Run the red check.** Run `uv run --locked pytest tests/test_staffing_judge.py -q`. Expect failure because the judge interface is absent.
- [x] **Step 3. Implement scoring and the fixture entry point.** Check the frozen identities against the request before opening. Require 257 published industries in the end-to-end check and request replicates for endpoints of the usable pairs. Use `concordance_credit` for both point and replicate ordering. An agreement earns two half-points, a reversal earns zero and a tie in either order earns one half-point. Average within each industry, then equally across industries. Compute candidate minus reference on identical pairs. Hold the pair set, scores and weights fixed throughout. Compare separately stored same-number estimates for each pair and give both arms half credit on a replicate-share tie. Accumulate half-credit counts by industry and replicate. Use rational arithmetic for decision thresholds and sign checks and convert for reporting. Report `sqrt((4 / 80) * sum((delta_r - delta)**2))`, the replicate range and strictly positive count. The dispersion is conditional on the frozen screen and mapping and carries no nominal confidence level. Incomplete or invalid required replicates refuse a scored report. Report the waterfall and exclusions, aggregate scores and frozen provenance with the fixture marker. A later real report must cite IPUMS USA and carry approved release provenance.
- [x] **Step 4. Run the green checks.** Run `uv run --locked pytest tests/test_staffing_evidence.py tests/test_staffing_panel.py tests/test_staffing_predictions.py tests/test_staffing_judge.py -q` and `uv run --locked ruff check src/embedding_data/staffing_*.py tests/staffing_fixtures.py tests/test_staffing_*.py`. Expect all tests to pass and no lint errors. Apply the host checks, then run the repository's offline suite and acceptance commands `uv run --locked pytest` and `uv run --locked behave`. Expect all baseline tests and scenarios to pass. Check `git diff --check`.

  > Deviation: Full offline pytest used the locked xdist overlay with tests grouped by file. A fresh bytecode cache resolved stale paths after the worktree move.
- [x] **Step 5. Commit.** Run `git add src/embedding_data/staffing_judge.py tests/test_staffing_judge.py` and `git commit -m "feat: score the observed staffing judge on fixtures"`.

  > Deviation: The commit used standard file hooks after the tested file versions passed the full suite.

## Fixture verification

Execution started from `origin/main` at `e3cbe7a` after [plan PR #89](https://github.com/lowmason/embedding-data/pull/89) merged. The plan and spec matched the pinned revision `da82653`.

- The implementation at `ec6b4bc` passed all 10,917 selected offline pytest tests and both Behave scenarios. The full suite included the slow tests.
- Final review added table-specific refusals for missing columns at `2a88168`. The reviewed fix passed 439 staffing and adjacent ACS tests, Ruff, the whitespace check and both Behave scenarios.
- The [staffing spec](../../staffing-relatedness.md) remains active. It records the pending independent fit evidence, frozen releases and admission.

## Committed references for execution

- Consumer scope and method. [Staffing spec](../../staffing-relatedness.md)
- Admission and common read conditions. [O20 decision record][o20] · [Shared protocol](../../evaluation-protocol.md)
- Published product, screen and pre-mapping coverage. [Stage 28 finding][stage28]
- Statistic keys and physical columns. [ACS target spec][acs] · [ACS contract][contract] · [targets-v1 contract][targets] · [Stage 28 reader][reader]
- Committed r5 identity and scale. [Stage 9 finding][stage9]
- D9 table and pin. [Economic decision record][d9]

[domain-adr]: https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/adr/0001-keep-embedding-spaces-separate-by-domain.md
[o20]: ../../evaluation-protocol-acs-targets.md#read-conditions-for-all-four-families
[stage28]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage
[acs]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/acs-targets.md#outputs-identities-and-publication
[contract]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/src/embedding_data/acs_target_contract.py
[targets]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/src/embedding_data/target_contract.py
[reader]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/scripts/measure_acs_headline_minimum_count.py
[stage9]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/naics-evaluation-data-stage-9-findings.md#42-r5-build-and-verify
[d9]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/economic-decision.md
