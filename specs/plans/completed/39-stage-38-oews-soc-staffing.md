# Stage 38 OEWS SOC Staffing Qualification Implementation Plan

**Status: COMPLETE (2026-12-07)** — executed via subagent-driven-development; nothing deferred

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Qualify one May 2025 national OEWS release for a possible occupation-to-occupation industry staffing benchmark (O38).

**Architecture:** Pin one release and build two independent coverage diagnostics from its published cells. Use the shared published-target writer for candidate employment cells, keep native status and MB3 precision in companion evidence, and verify the result with both pinned replay and a separate workbook reader.

**Tech Stack:** Python 3.14, uv, Polars, fastexcel, pytest, Parquet, the standard-library ZIP/XML reader for independent reconciliation.

**Spec:** [Stage 38 OEWS staffing evidence for SOC](../../completed/stage-38-oews-soc-staffing.md), approved at `bed08057443c2bca7da206ff3ed40ff93143844c`.

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 38

## Global Constraints

- Plan approval precedes implementation. Workbook acquisition and the measured run have separate owner gates in Tasks 4 and 6. At every task boundary surface deviations and record the review checkpoint.
- Use May 2025 National Industry-Specific and by Ownership (`oesm25in4.zip`). The population is national wage and salary jobs in the documented OEWS universe. Use each group's default published national industry scope, including combined ownership where BLS defines it. Withhold narrower or unresolved groups and record why.
- Profile exact, nonoverlapping NAICS 2022 industry groups and subsectors separately with exact detailed SOC 2018 occupations. Four digits first, with published three-digit groups as the fallback. Keep one grain across the recommended panel.
- Preserve published numeric employment, the native employment and RSE statuses, and the distinction between zero, suppression, unavailability and absence. R7.5 uses `targets-published-v1`, with unavailable counts and SE null and flagged. Retain percent employment RSE as published, separately as MB3 model-error evidence.
- R8.4 reserves the cells and derivatives for evaluation qualification. Exclude them from training, curriculum, hard-negative mining, tuning and model selection. Future candidate admission requires a lineage check for exposure to both cells and derivatives.
- The proposed claim concerns similarity of occupations' national distributions of jobs across industries. Leave work content, substitutability, local staffing, forecasting and the workplace-PUMA panel outside the pilot. The later family-specific protocol sets the evaluation population, common support, profile normalization, similarity, candidate/reference identities and scoring. Use no embeddings or scores here.
- Follow [repository checks](../../../CLAUDE.md#task-checks-and-integration) and the [production host rule](../../../README.md). Keep fixture roots temporary and binaries and derived runs outside Git. Preserve the frozen top-level CLI and existing Stage 4 and Stage 9 artifacts.
- Before every commit, full pytest run, acquisition and full-data command, run both host checks below and stop on a real competing run or any Stage 9 match. Show both outputs to the owner at production gates. Run one acquisition and one full-data build at a time. Get explicit owner go-ahead for each production write and confirmation that the Stage 9 freeze window is closed. This includes any cleanup of leftover staging.

```bash
pgrep -fl 'embedding_data|embedding-data'
pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
```

## Review Focus

- An exact-looking padded code appears at the wrong reporting level or in a narrower ownership row. The resulting panel excludes it and the companion explains why (Task 2).
- Published zero shares a column with suppression, unavailability and a missing row. The resulting tables preserve all four states (Tasks 2–3).
- An in-scope occupation has no numeric cells. All its unordered pairs remain in the common-support histogram (Task 3).
- An apparently plausible total comes from an incompatible universe. The reported employment mass for that denominator stays unknown (Task 3).
- A bundle has internally consistent file hashes but an altered value or provenance claim. Detached replay and independent reconciliation reject it (Task 5).

## Decisions

- **D1** (owner, brief, 2026-12-06) — Use four-digit industry groups first with the same release's published three-digit subsectors as fallback. Applied in Global Constraints and Tasks 3 and 6.
- **D2** (owner, brief, 2026-12-06) — End planning at owner review before implementation, acquisition or measurement. Keep similarity and scoring with the later protocol. Applied in Global Constraints and Tasks 4 and 6.

- **D3** (owner, 2026-12-07) — Adopt the pinned three-digit OEWS panel for evaluation and close Stage 38. Applied in Task 6 and the adoption finding.

---

## File layout

| Path | Responsibility |
| --- | --- |
| `specs/findings/stage-38-oews-soc-staffing.md` | Source and field evidence, authority and checkpoints, measured findings and proposed disposition |
| `src/embedding_data/oews_staffing_raw.py` | Offline import of delivered bytes and validation of the raw release receipt |
| `src/embedding_data/oews_staffing_cells.py` | Pinned layout, workbook decode, reference loading, identity and scope |
| `src/embedding_data/oews_staffing_coverage.py` | Diagnostic grids, tallies and R7.5 candidate rows |
| `src/embedding_data/oews_staffing_may2025.json` | Verified header, legend, native mapping and scope evidence frozen after inspection |
| `src/embedding_data/oews_staffing_bundle.py` | Exclusive build, detached verification and run comparison |
| `src/embedding_data/oews_staffing.py` | Standalone offline CLI with explicit data root |
| `scripts/reconcile_stage38_oews_staffing.py` | Independent raw-to-artifact check, with no `embedding_data` imports |

The test files below own their synthetic workbooks and temporary roots. Use a tiny synthetic XLSX built in tests with ZIP/XML and an explicit synthetic layout. Keep release-specific claims in the real layout evidence and finding.

### Task 1 — Document source identity, authority and reference requirements

**Files**

- Create: `specs/findings/stage-38-oews-soc-staffing.md`

**Interfaces**

- Consumes the approved design, R1.1, R7.5 and R8.4 in [the evaluation data specification](../../embedding-evaluation-data-spec.md), and the [accepted Stage 4 reference finding](../../findings/v11-ita-naics-mapping.md).
- Produces a documentation checkpoint with release URL, use-role matrix, candidate taxonomy pin, pending workbook facts and requested scope for later acquisition.

- [x] Record the [release index](https://www.bls.gov/oes/tables.htm), [exact archive](https://www.bls.gov/oes/special-requests/oesm25in4.zip), [May 2025 industry index](https://www.bls.gov/oes/2025/may/oessrci.htm), [technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm), [BLS public-domain policy](https://www.bls.gov/bls/linksite.htm) and [MB3 uncertainty documentation](https://www.bls.gov/opub/hom/oews/presentation.htm). Record dated release and revision/errata evidence, the six-panel MB3 lineage and QCEW employment controls. State the population and documented survey exclusions, including most agriculture, private households and federal coverage limits.
- [x] Record authority and availability by field family. Include native industry/occupation/ownership identifiers and types, employment, percent employment RSE, totals, legend/status, and any unpublished R7.1/R7.3 fields. Cite BLS for released data. Record the project restriction on exact cells and derivatives, and require documented lineage for any future candidate or reference before judging use. Leave member name, sheet names, physical fields, tokens, ownership encoding and comparability of totals pending authorized inspection.
- [x] Specify the proposed Stage 4 input `stage4_v11_20261013_r2` at detached inventory SHA-256 `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`. Name `naics_nodes.parquet` and `soc_nodes.parquet` and list the release evidence needed to establish exact identity. A publisher code or label alone does not establish scope equivalence.
- [x] Run `git diff --no-index --check /dev/null specs/findings/stage-38-oews-soc-staffing.md` for a new file and manually verify URLs and the Stage 4 pin against the cited records. Expect no whitespace diagnostics and no unmarked workbook claims.
- [x] Apply the host checks and commit the finding as `docs: record Stage 38 OEWS source evidence`. Present the evidence and gaps at the task checkpoint.

### Task 2 — Pin and decode the release, then classify native identities

**Files**

- Create: `src/embedding_data/oews_staffing_raw.py`, `src/embedding_data/oews_staffing_cells.py`
- Test: `tests/test_oews_staffing_raw.py`, `tests/test_oews_staffing_cells.py`

**Interfaces**

- `import_release(data_dir: Path, archive: Path, layout: Path, acquired_at: datetime) -> Path` returns `raw/oews/national-industry/may2025/release.json` under the explicit data root.
- `read_release(data_dir: Path, release_sha256: str) -> tuple[bytes, dict]` authenticates the receipt and returns the workbook bytes and registered layout.
- `load_codes(data_dir: Path, codes_run: str, codes_outputs_sha256: str) -> tuple[pl.DataFrame, pl.DataFrame]` returns canonical NAICS nodes and SOC nodes, in that order.
- `classify_cells(workbook: bytes, layout: dict, naics_nodes: pl.DataFrame, soc_nodes: pl.DataFrame) -> pl.DataFrame` returns one row per source record with a unique `(sheet, excel_row)` locator. Keep `native_naics`, `native_soc`, `native_ownership`, native row types, raw employment and RSE tokens, `grain` (nullable 3 or 4), `naics_node_id`, `soc_node_id`, `employment` (nullable integer jobs), `employment_status`, `employment_rse_pct` (nullable float), `rse_status`, and `disposition`. Include total/ownership/mapping reasons and keep all source rows.

- [x] Write fixture tests with these observable assertions. The fixture legend may use synthetic tokens. Use the delivered legend only for the real layout.
  - `test_import_preserves_exact_archive_and_workbook`: assert stored archive bytes equal the input bytes, receipt member SHA equals the SHA of the named member bytes and `read_release` returns those bytes. Change the archive bytes or layout hash and expect `ValueError`. A second import preserves the first receipt and manifest.
  - `test_archive_and_layout_conflicts_fail`: for unsafe, duplicate or ambiguous member paths and missing or duplicated registered headers, assert failure and no accepted result.
  - `test_identity_requires_level_scope_and_membership`: in a fixture where the selected reference contains `311` and `3111`, assert documented padded `311100` maps to `naics:2022:industry_group:3111`. Assert the same text with incompatible row type, a narrower ownership row, an overlapping special group, and a broad SOC row each receives its evidence-backed disposition and never becomes eligible. A documented default national row and its ownership breakout coexist without a collision. Two eligible rows at the same grain/key raise `ValueError`.
  - `test_statuses_preserve_zero_and_fail_closed`: assert employment values for `[0, fixture_suppressed, fixture_unavailable]` equal `[0, None, None]` with distinct statuses. Assert unknown employment and employment-RSE tokens fail independently.
  - `test_code_reference_requires_detached_and_table_pins`: assert a changed inventory hash or a changed nodes table fails before joining.
- [x] Run `uv run --locked pytest tests/test_oews_staffing_raw.py tests/test_oews_staffing_cells.py -q`. Expect failure at the absent interfaces before implementing.
- [x] Implement the raw interfaces using repository manifest and exclusive staging conventions. Preserve the original ZIP, exact member locator and hash, retrieval time, release/revision and evidence/document pin records, exact copies and hashes of the layout, legend and evidence consulted for interpretation. The layout gives document locators, hashes and paths relative to its own directory. Import verifies and copies those evidence files to the snapshot. Pin archive URL, size and SHA-256. Verify the manifest and receipt before decode. Record the source locator on each row and retain native codes as strings, including leading zeros. Use a registered single workbook member and registered tabs/header rows. Refuse unsafe paths, symlinks, duplicate members and changed layout evidence. Serialize imports under the host rule. Preflight the manifest and leave interrupted artifacts refused and diagnosable. Follow the repo's owner policy for leftover staging.
  > Deviation: Task 4's authorized production layout uses two registered workbook members, one per grain, and records workbook, sheet and row.
- [x] Implement code loading and classification. Authenticate the detached code inventory and each selected nodes table before reading. Use `naics/2022/subsector`, `naics/2022/industry_group` and `soc/2018/detailed`, with exact registered row-level mappings from publisher evidence. Require documented nonoverlap among admitted groups at each grain. Record totals, special combinations, partial groups, out-of-scope, unmapped and ambiguous rows. Fail on duplicate eligible `(grain, naics_node_id, soc_node_id)` even when values agree. Keep released statuses `numeric`, `suppressed` and `unavailable` distinct as evidenced by the legend, including any finer native token distinctions. Reject unrecognized tokens or nonfinite numeric inputs. Leave the production binding to Task 4.
- [x] Rerun the Task 2 command. Expect all cases passing. Mutate the scope filter and confirm the identity test fails, then restore and rerun.
- [x] Apply host checks and commit the files as `feat: pin and classify OEWS release cells`. Review the fixture result before starting diagnostics.

### Task 3 — Profile both grains and produce R7.5 candidate rows

**Files**

- Create: `src/embedding_data/oews_staffing_coverage.py`
- Test: `tests/test_oews_staffing_coverage.py`

**Interfaces**

- `profile_grain(cells: pl.DataFrame, naics_nodes: pl.DataFrame, soc_nodes: pl.DataFrame, layout: dict, grain: Literal[3, 4]) -> tuple[pl.DataFrame, dict]` returns the eligible-grid cell inventory and a coverage report. Key the grid by `(grain, naics_node_id, soc_node_id)`. Include `employment`, `employment_status`, `employment_rse_pct`, `rse_status`, native source locator and raw tokens (null for absent cells), and separate flags for unavailable precision and uncertain publication scope.
- `published_targets(inventory: pl.DataFrame, grain: Literal[3, 4]) -> pl.DataFrame` returns ordered canonical `TARGET_SCHEMA` rows for numeric employment only. Task 5 serializes them through `write_published_targets`.

- [x] Write fixture tests with these assertions.
  - `test_common_support_counts_all_in_scope_pairs`: two SOCs share one numeric industry, a third in-scope SOC with unclear publishing scope has zero eligible cells, and a fourth is documented out of scope. Assert the histogram is `{0: 2, 1: 1}`, three total pairs, and the third SOC has zero coverage. An explicit zero counts as numeric support.
  - `test_profiles_use_published_cells_at_their_own_grain`: assert published jobs of 40 at three digits stay 40 even if four-digit cells sum to 20. Check that an absent combination is `absent` with null locator and that suppression keeps its source locator.
  - `test_mass_requires_comparable_published_total`: assert comparable positive totals of 40 with 20 released jobs produce `0.5`. Assert wrong scope, unknown scope, absent and zero denominator produce a null ratio with reason. Confirm the numeric-cell and pair denominators stay unchanged.
  - `test_targets_keep_value_and_flag_unpublished_fields`: assert an eligible numeric zero emits `value == 0.0`, `se_method == 'none'`, null SE/counts and flags `count_not_published`, `published_aggregate`, `se_not_published`. A missing RSE remains in the grid, and an available published RSE of `2.5` remains `2.5` percent there. No suppressed, unavailable or absent cell emits a target row.
- [x] Run `uv run --locked pytest tests/test_oews_staffing_coverage.py -q`. Expect failure at the absent interfaces.
- [x] Implement coverage from canonical inventories. Show industry categories for documented exclusions, missing published groups, narrower or unresolved ownership, mapping loss and eligible groups. Count uncertain-scope SOCs in the pair denominator, subtract only documented SOC exclusions. Expand the eligible industry by in-scope detailed SOC grid, left-join classified cells, and account for each cell's status. Record source-row disposition counts separately from the canonical grid counts. Reconcile each denominator to its disjoint status counts and report the specific codes and evidence for canonical exclusions and unknown scope. Report every in-scope occupation's numeric industry count and each eligible industry's numeric occupation count, plus counts of numeric employment with and without published RSE and the frequency distribution of published RSE values on numeric employment.
- [x] Implement unordered pair support by counting intersections of numeric industry IDs. Record integer bins including zero, and enforce that their sum equals `N * (N - 1) // 2` for the in-scope SOC inventory. Compute per-occupation support against same-archive totals only when comparable by published universe, period and ownership. Report released sums, comparable numerator and denominator definitions, comparable totals with coverage counts (report support by occupation size from these), and reasons for unknown mass. Keep occupation-total and industry-total comparisons distinct where both are available. Report rounded-value discrepancies as diagnostics. Preserve model-error percent without inferring cell dependence or profile/pair intervals.
- [x] Implement target rows with `source='oews'`, `family='oews_soc_staffing'`, `unit_a_type='soc_detailed'`, and `unit_a` equal to the canonical SOC node ID. Set `unit_b_type='industry'` and `unit_b='feature:industry:' + naics_node_id` for the profile feature. Use `measure='employment_jobs'`, `sample_set='may2025_national_industry'`, `vintage='naics2022_soc2018'` and `universe='oews_default_national_industry'`. Use shared validation and the flags in the test. Carry the RSE and availability in the inventory keyed by grain and the underlying IDs. Document all field mappings in the finding.
- [x] Rerun Tasks 2 and 3 tests and `uv run --locked pytest tests/test_published_target_contract.py -q`. Expect all passing. Mutate support to count only SOCs with data, verify the zero-bin assertion fails, restore and rerun.
- [x] Apply host checks and commit as `feat: measure OEWS employment support by published grain`. Show both fixture reports at the checkpoint.

### Task 4 — Gate acquisition and register the actual layout

**Files**

- Create: `src/embedding_data/oews_staffing_may2025.json`
- Modify: `specs/findings/stage-38-oews-soc-staffing.md`
- Test: `tests/test_oews_staffing_cells.py`

**Interfaces**

- Consumes Task 1 evidence and the Task 2 raw import/decoder interfaces. Produces the reviewed production layout and detached `release.json` pin for Tasks 5 and 6.

- [x] On the clean fixture candidate, run the full integration, Behave and lock checks specified in Task 6. Record the tree, commands and receipt. Present the exact source and owner-facing host results. **Stop before downloading or importing the workbook and get explicit owner approval for acquisition and import**, including a closed Stage 9 freeze window.
- [x] After approval, save the original ZIP from the exact BLS link outside the data root. Record elapsed acquisition time and original byte size, retrieval time and any delivery failure. Inspect only delivery structure and layout evidence. Specify the exact workbook member, relevant tabs/header rows, authoritative field names and token rules, native row types, and explicit publisher-backed code and ownership mappings in the layout JSON. Register verifiable scope and totals rules, using unresolved categories where evidence is incomplete. Save the evidence files next to the local import layout and record their locators and hashes. Commit the layout rules and evidence citations only. Record released field availability and gaps in the finding. An archive variant, absent exact-edition evidence or unresolved layout semantics that prevent interpreting the delivery returns to owner review.
  > Deviation: The initial request returned HTTP 403. The successful BLS request used owner-approved contact headers. The original archive pins two selected data workbooks and the publisher's file descriptions.
- [x] Add `test_may2025_layout_contract` to assert that the registered schema lists a single member, unique required employment and RSE bindings or explicit publisher-backed RSE unavailability, evidence for both grains, and explicit total/ownership and status rules. Exercise these registrations against a matching synthetic workbook. Run the Task 2 command and expect all passing.
  > Deviation: The reviewed layout contract and its fixture tests bind the two delivered workbooks and check the grain-specific worksheet, field and token rules.
- [x] Apply host checks and commit the layout as `feat: register the May 2025 OEWS workbook layout`. Run the Task 6 integration checks again on the clean layout candidate before writing the raw import. Show its receipt and current host outputs to confirm the owner's go-ahead covers the exact import; otherwise obtain it first.
- [x] Import with the Task 2 interface, setting `DATA_ROOT`, `OEWS_ZIP`, `OEWS_LAYOUT` and `ACQUIRED_AT` to the approved root, absolute saved ZIP path, absolute path to the exact committed layout bytes staged beside the evidence, and timezone-aware ISO timestamp. Expect a new receipt and manifest citation with exact byte hashes. No qualification output is produced at this checkpoint.

```bash
uv run --offline --locked python -c 'from datetime import datetime; from pathlib import Path; import sys; from embedding_data.oews_staffing_raw import import_release; print(import_release(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), datetime.fromisoformat(sys.argv[4])))' "$DATA_ROOT" "$OEWS_ZIP" "$OEWS_LAYOUT" "$ACQUIRED_AT"
shasum -a 256 "$DATA_ROOT/raw/oews/national-industry/may2025/release.json"
```

- [x] Record the detached pin, resolved scope and layout decisions, remaining gaps and acquisition cost in the finding. Apply host checks and commit as `docs: pin the delivered May 2025 OEWS workbook`. Present the acquisition checkpoint.

### Task 5 — Seal bundles and reconcile independently

**Files**

- Create: `src/embedding_data/oews_staffing_bundle.py`, `src/embedding_data/oews_staffing.py`, `scripts/reconcile_stage38_oews_staffing.py`
- Test: `tests/test_oews_staffing_bundle.py`, `tests/test_reconcile_stage38_oews_staffing.py`

**Interfaces**

- `build(data_dir: Path, run_id: str, release_sha256: str, codes_run: str, codes_outputs_sha256: str) -> Path` publishes `derived/oews/soc-staffing/<RUN_ID>/`.
- `verify_bundle(data_dir: Path, run_id: str, outputs_sha256: str) -> dict` verifies pins, then rebuilds and compares logical outputs in temporary scratch.
- `compare_runs(data_dir: Path, left_id: str, left_sha256: str, right_id: str, right_sha256: str) -> dict` authenticates both inventories and reports logical equality, excluding only execution/run metadata.
- `reconcile(data_dir: Path, run_id: str, outputs_sha256: str, release_sha256: str, codes_run: str, codes_outputs_sha256: str) -> dict` independently verifies and reconciles the same release and both grains.

- [x] Write red tests. In `test_bundle_is_exclusive_and_replays`, assert a second build under the same ID fails and preserves the first, and independent run IDs produce logically equal outputs. In `test_replay_rejects_resealed_wrong_value`, replace a valid target value and update its checksum and the detached pin, and assert verify detects the replay mismatch. In `test_independent_reconciler_checks_resealed_evidence`, start with agreement and assert separate resealed changes to a status, report pair count, or input pin fail their corresponding check. Assert raw byte and software changes fail verification. Assert using an explicit fixture data root leaves other roots untouched.
- [x] Run `uv run --locked pytest tests/test_oews_staffing_bundle.py tests/test_reconcile_stage38_oews_staffing.py -q`. Expect failure at the absent interfaces.
- [x] Implement the bundle using `target_io` staging, inventories and raw verification, with the BEA published-aggregate bundle as a reference. Persist sorted `source_cells.parquet`, `cell_inventory_naics4.parquet`, `cell_inventory_naics3.parquet`, `staffing_targets_naics4.parquet`, `staffing_targets_naics3.parquet`, `inputs.json`, `report.json` and detached `outputs.json`. The target files are diagnostic candidates until disposition. Authenticate source, layout, taxonomy and the actual software import closure, including `pyproject.toml`, `uv.lock`, Python and installed dependency versions. Recheck pins before publication. Record schema, rows, size and hash, with the inventory excluding itself. Validate exact artifact sets, paths and pins on read. Verify replay equality of ordered schemas, keys, values, statuses, coverage and substantive input records. Capture timing externally so the deterministic report stays comparable.
- [x] Implement the standalone offline CLI commands shown in Task 6. Require explicit roots and pins. Use exit 0 for verified/equal, 1 for unequal, and 2 for invalid inputs or operational failure. Verification uses ephemeral scratch and leaves existing data intact.
- [x] Implement independent reconciliation using standard-library ZIP/XML, resolving XLSX sheet relationships, shared strings and inline strings independently. Use only the frozen evidence and detached pins as shared inputs. Independently validate raw and reference files, read native keys/values/statuses and source locators, apply the agreed scope rules, rebuild both canonical grids and numeric targets, and reconcile the per-code counts, pair histogram, RSE counts/distribution and comparable totals. Compare row-level keys, values and statuses as well as aggregates. Return structured mismatches and a nonzero exit on disagreement.
- [x] Rerun all five OEWS test files from Tasks 2, 3 and 5, plus `tests/test_published_target_contract.py`. Expect all passing. Mutate a reconciled report field comparison, confirm the corresponding negative test fails, and restore and rerun.
- [x] Apply host checks and commit as `feat: verify and independently reconcile OEWS staffing bundles`. Review the fixture replay, mutation results and CLI contract.

### Task 6 — Measure, replay and present a proposed disposition

**Files**

- Modify: `specs/findings/stage-38-oews-soc-staffing.md`

**Interfaces**

- Consumes the accepted layout and release pin, the code pin and the clean tested CLI candidate. Produces two authenticated diagnostic runs and a finding recommending one eligible grain or identifying the unsupported comparison.

- [x] Run the two host checks and the clean candidate's integration gate. Run Behave and the lock check separately. Expect an exit-zero coverage receipt for the exact clean Git tree, all Behave scenarios passing and a valid lock. Use the same checks for Task 4's production checkpoints.

```bash
uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose
uv run --locked behave
uv lock --check
```

- [x] Present the clean tree, receipt, full host check outputs, detached input pins and proposed commands. **Stop for explicit owner approval before the measured build** and confirm that there is no Stage 9 freeze or other production job. Request the separate owner go-ahead for the replay build with fresh host evidence.
- [x] Set `DATA_ROOT`, `RELEASE_PIN`, `CODES_RUN`, `CODES_PIN`, `RUN` and `REPLAY` to the approved root, recorded release and Stage 4 inputs, and two fresh run IDs. Use the commands below and capture each detached SHA-256 as `RUN_PIN` or `REPLAY_PIN` before verification. On this macOS host capture `/usr/bin/time -l` wall time and maximum resident set size in bytes per full-data step and record exact artifact sizes from inventories. Record the acquisition time and bytes from Task 4. Capture acquisition RSS if the delivery method exposes a meaningful process measurement. Mark it unavailable for an uninstrumented browser transfer. Stop on any failed verification or reconciliation and document its evidence.
  > Deviation: The first independent check stopped on numeric RSE spellings. The approved checker fix compares exact parsed float values for numeric RSE tokens and compares status tokens literally. Independent reconciliation passed on rerun with both original pins preserved.

```bash
/usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing build "$RUN" --data-dir "$DATA_ROOT" --release-sha256 "$RELEASE_PIN" --codes-run "$CODES_RUN" --codes-outputs-sha256 "$CODES_PIN"
shasum -a 256 "$DATA_ROOT/derived/oews/soc-staffing/$RUN/outputs.json"
/usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing build "$REPLAY" --data-dir "$DATA_ROOT" --release-sha256 "$RELEASE_PIN" --codes-run "$CODES_RUN" --codes-outputs-sha256 "$CODES_PIN"
shasum -a 256 "$DATA_ROOT/derived/oews/soc-staffing/$REPLAY/outputs.json"
/usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing verify "$RUN" --data-dir "$DATA_ROOT" --outputs-sha256 "$RUN_PIN"
/usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing verify "$REPLAY" --data-dir "$DATA_ROOT" --outputs-sha256 "$REPLAY_PIN"
/usr/bin/time -l uv run --offline --locked python -m embedding_data.oews_staffing compare-runs "$RUN" "$REPLAY" --data-dir "$DATA_ROOT" --left-sha256 "$RUN_PIN" --right-sha256 "$REPLAY_PIN"
/usr/bin/time -l uv run --offline --locked python scripts/reconcile_stage38_oews_staffing.py "$RUN" --data-dir "$DATA_ROOT" --outputs-sha256 "$RUN_PIN" --release-sha256 "$RELEASE_PIN" --codes-run "$CODES_RUN" --codes-outputs-sha256 "$CODES_PIN"
```

- [x] Record measured results, source role and use limits, period and population, resolved scope and taxonomy exclusions, publication resolution, field availability and mapping, native suppression and missing precision, full denominators and losses, and both grains' per-code and unordered-pair coverage. Report comparable employment mass and support by occupation size where possible, cost and method, exact commands, pins and reconciliation outcomes. Explain what MB3 cell RSE establishes and the dependence evidence a profile or pair interval would require.
- [x] Compare the evidence side by side. Recommend the verified four-digit candidate if its coverage and precision support a defensible later comparison. If the four-digit evidence is insufficient and the evidence supports the published three-digit scope, state the loss of detail and why the observed support warrants that fallback. If neither comparison is supported, identify the evidence gaps and whether a hold or rejection is warranted. Leave score eligibility and numerical support thresholds for the later protocol. Cite the exact candidate table and detached pin for any recommendation.
- [x] Audit the finding against the authenticated reports and commit subject to the host checks (`docs: report Stage 38 OEWS staffing qualification`). Present coverage, uncertainty, measured cost and the proposed disposition to the owner. Stop before adopting a panel or changing roadmap status. After owner disposition, follow the writing-plans completion protocol for any authorized closure.

## Handoff to later stages

- The OEWS staffing evaluation protocol takes the adopted `staffing_targets_naics3.parquet` from `stage38_may2025_20261207_r1`, with detached `outputs.json` SHA-256 `4bf4195c9cfcd63fde25d382e06ef19c586b6ba320f3680cc1a2820adc176b9a`. Read the matching three-digit inventory and coverage report for numeric support, unavailable and absent combinations, and published cell RSE. National default-scope, exact NAICS 2022 subsectors intersect exact detailed SOC 2018 occupations. The four-digit table is retained as a diagnostic. The source spans two BLS workbooks, with workbook, sheet and row as the native locator. The family protocol establishes common support and scoring. See the [adoption finding](../../findings/stage-38-oews-soc-staffing.md#adopted-evaluation-panel).
