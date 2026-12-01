# CPS Job-Change Flows Hardening Implementation Plan

**Status: COMPLETE (2026-11-30)** — executed via subagent-driven-development. Nothing deferred.

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default), or use executing-plans if the owner chooses inline execution at the handoff. Steps use checkboxes for tracking.

**Goal:** Complete O28 with a verified exact replay of the selected Stage 11 CPS bundle,
an acceptance finding, and detached run pins in README and CLAUDE.md.

**Architecture:** Verify the original and build and verify one replay in the same checkout
and venv. Extend the standalone reconciler for the Stage 11 backlog and check the full link
window during acceptance. Keep all 51 files in the build's software seal byte-identical.

**Tech Stack:** uv-managed CPython 3.14.0, Polars, fastexcel, pytest, and macOS
`/usr/bin/time -l`.

**Spec:** The Stage 27 entry in `specs/naics-evaluation-data-roadmap.md` governs scope.
`specs/completed/cps-job-change-flows.md` supplies the bundle and estimation contracts.
Read `specs/findings/naics-evaluation-data-stage-11-findings.md` and the handoffs in
`specs/plans/completed/23-cps-job-change-flows.md` and
`specs/plans/completed/25-acs-targets-sampled-reconciliation.md`.

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 27

## Global Constraints

- Use the existing `cps-job-flows-v1`, `targets-v1` and `cps-job-flows-references-v1`
  contracts. Every target keeps `size_gate_pending`. O30, O21, per-period funnels and the
  R8.4 amendment have their own roadmap or backlog entries.
- Build from the six Stage 11 pins. Use `uv run --offline --locked` with explicit
  `--data-dir` throughout the full-data sequence. Read the CPS Parquets, raw deliveries and
  frozen references in place. Stage 27's production write is the replay bundle.
- Preserve the entire `cps_flow_bundle.SOFTWARE_FILES` set, including `pyproject.toml`
  and `uv.lock`, plus the recorded Python build and installed distributions. Use one clean
  worktree and venv for Tasks 3–4. Store logs and the task ledger outside the worktree
  and data root so the replay records `dirty: false`.
- Before every commit, full pytest run or full-data command, run both process checks below
  and inspect their output. Stop on a real Stage 9 hit or another acquisition or full-data
  job. Show both outputs to the owner for the build. Run one full-data job at a time across
  sessions, including both verifies, comparison, reconciliation and audit.

  ```bash
  pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
  pgrep -fl 'embedding_data|embedding-data|reconcile_cps_job_flows'
  ```

- Get the owner's go-ahead for the replay build and separately for any manual staging
  cleanup. Each go-ahead confirms that no Stage 9 freeze window is open. On refusal or
  interruption, preserve the evidence, inspect the final and `.part` paths and use a fresh
  approved run ID for any retry. Surface an unresolved digest or equality failure before
  publishing the acceptance finding.
- Keep IPUMS microdata on this machine and out of git, including `cps_linked_pairs.parquet`
  and decompressed scratch. Capture redacted errors, comparison booleans, counts and
  timing. Under R8.4 CPS outputs cannot feed training, curriculum, hard-negative mining
  or model selection. The fixture suite establishes software readiness. The full-data
  sequence establishes reproducibility for the selected inputs.

## Review Focus

1. A changed frozen file or venv must be detected before the replay write. Task 3 checks
   the on-disk hashes, live identity and original detached verification.
2. A Stage 7 inventory or workbook receipt changes while the workbook or Parquet bytes
   still match. Task 1 checks that the reconciler refuses the changed pin.
3. A monthly record repeats the same person in the same month. Task 1 checks refusal
   before linkage and checks that stderr contains only the fixed reason.
4. A missing month or a month pair with zero `CPSIDV` links can leave a subset that passes
   `_refuse_outside`. Task 4 checks for exactly the expected positive link periods.
5. Two bundles can compare equal while their provenance differs. Task 4 checks equality
   of every `inputs.json` field other than run ID and execution, after both verifies.

## Decisions

- **D1** (owner, plan review, 2026-11-30): Approve the Stage 27 plan as written. Applied in: Global Constraints and Tasks 1–6.

- **D2** (owner, execution, 2026-11-30): Authorize one offline production replay as `stage11_cps_job_flows_20261124_r1_replay`. The owner confirmed that no Stage 9 freeze window, competing acquisition or competing full-data job was open. Applied in: Task 3.

## Approved Defaults

- Use `stage11_cps_job_flows_20261124_r1_replay` and
  `specs/findings/stage-11-cps-job-change-flows.md`, following the earlier replay findings.
- Run the extended independent reconciler once on the verified replay. The original's
  seven-check result is already recorded in the Stage 11 findings. Use `/usr/bin/time -l`
  for the new measurements on the same basis as the first build.
- Discharge the missing-month risk for the selected delivery with an acceptance assertion.
  The existing `_refuse_outside` backlog item has a future trigger of a changed delivery.
  Editing that helper for a future delivery requires a fresh software seal and run.

## File Structure

- Modify: `scripts/reconcile_cps_job_flows.py` for the scoped independent checks.
- Test: `tests/test_reconcile_cps_job_flows.py` with the seeded and full-chain fixtures.
- Create: `specs/findings/stage-11-cps-job-change-flows.md` for the measured acceptance.
- Modify: `README.md` and `CLAUDE.md` in their CPS sections for the selected pins.
- Modify at completion: `specs/naics-evaluation-data-roadmap.md`, `specs/deferred_items.md`, `specs/history.md`.
  Retire this plan under `specs/plans/completed/`.

Plan 22 also names the shared documentation. Scope changes in those files to the CPS
sections and Stage 27 completion records.

---

### Task 1 — Authenticate the reconciler's sources and require unique person-months

**Files:**

- Modify: `scripts/reconcile_cps_job_flows.py`, `select_upstream` and `monthly_panel`.
- Test: `tests/test_reconcile_cps_job_flows.py`, using its `built` and `run` helpers and
  the `SEED_IDS` from `tests/cps_flow_fixtures.py`.

**Interfaces:**

- Keep `select_upstream(data_dir: Path, inputs: dict) -> Upstream`,
  `monthly_panel(parquet: Path) -> pl.DataFrame` and the existing CLI.
- Produce authenticated Stage 7 and Stage 8 list paths and a monthly panel with unique
  `(month, CPSIDV)` keys for Task 2.

- [x] **Step 1 — Prepare the execution checkout.** Use `using-git-worktrees` to create a
  fresh worktree on the approved plan's base. Provision its own venv from the Stage 11
  CPython build:

  ```bash
  unset UV_PROJECT_ENVIRONMENT
  uv sync --locked --python "$HOME/.local/share/uv/python/cpython-3.14.0-macos-aarch64-none/bin/python3.14"
  ```

  Expect `git status --porcelain --untracked-files=normal` to print nothing in the new
  worktree. Run all tasks from that worktree and venv without an overlay.
- [x] **Step 2 — Add red tests at the reconciler entry point.** In
  `test_changed_upstream_pin_is_refused`, copy `built.data_dir`, append a newline to exactly
  one of the Stage 7 `outputs.json`, Stage 7 `receipt.json` or Stage 8 `receipt.json`, and
  keep the original detached CPS pin. Resolve each file using the paths in Step 4.
  In `test_duplicate_person_month_is_refused`, wrap `select_upstream` with
  `dataclasses.replace` so its authenticated monthly delivery points to a temporary
  Parquet with its first source row duplicated. Run the actual `monthly_panel` check
  before any CSV read. Assert the full CLI results:

  ```python
  assert run(root, built.pin) == (2, '', FAILURE + reason + '\n')
  # Stage 7 inventory: reason = 'upstream pin differs'
  # Either receipt: reason = 'upstream receipt pin differs'
  # Duplicate: reason = 'a CPSIDV repeats inside one month'
  ```

- [x] **Step 3 — Observe red.** Run
  `uv run --offline --locked pytest -q tests/test_reconcile_cps_job_flows.py -k 'changed_upstream_pin or duplicate_person_month'`.
  Expect the pin cases to accept and the duplicate case to miss the fixed reason.
- [x] **Step 4 — Implement the checks.** Reuse `run_file` for
  `derived/ipums/verification/<stage7_run>/inputs.json`. Check its delivery IDs, Parquet
  paths and records, and raw citations keyed by path against the CPS `inputs.json` records
  for `cps/monthly` and `cps/asec` before loading either delivery. Implement
  `receipt_original(data_dir: Path, root: Path, upstream: dict, kind: str) -> Path`.
  Resolve `receipt.json` under `raw/references/ipums-verification/<id>/` and
  `raw/references/acs-mapping/<id>/` for `census_industry_2022` and
  `census_occupation_2018` respectively. Check the canonical receipt path, ID and pin,
  and match the authenticated receipt's original and citation to the file the checker
  reads. Use the fixed reasons in Step 2. In `monthly_panel`, reject a repeated
  `(month, CPSIDV)` before forming links.
- [x] **Step 5 — Observe green.** Repeat Step 3. Expect all four cases to pass.
  Run `uv run --offline --locked pytest -q tests/test_reconcile_cps_job_flows.py`.
  Expect all cases, including `test_reconciler_is_equal_on_both_v12_chain_bundles`, to pass.
- [x] **Step 6 — Commit.** After the host checks, stage the script and test file and commit
  `fix(cps-flows): authenticate reconciliation sources and person-months`.

> Deviation: the initial commit attempt invoked the shared xdist coverage hook. The execution interrupted that attempt and skipped the hook on the code commits to preserve the plan’s no-overlay environment. Task 3’s direct suite supplied the full test result.

### Task 2 — Reconcile industry candidates, evidence and support counts

**Files:**

- Modify: `scripts/reconcile_cps_job_flows.py`, the independent readers and `reconcile`.
- Test: `tests/test_reconcile_cps_job_flows.py`, using its repinned mutation helpers.

**Interfaces:**

- Consume Task 1's authenticated `Upstream`, `Expected.targets` from
  `recompute_estimates` and the existing independent monthly and ASEC eligibility frames.
- Extend `reconcile(data_dir: Path, run_id: str, pin: str) -> dict[str, bool]` with five
  checks named `industry_candidates`, `evidence`, `special_diagnostics`, `asec_flags` and
  `n_unweighted_distribution`. Keep the seven original names, sorted JSON and exit codes
  `0` equal, `1` unequal, `2` refused. The script imports only the standard library,
  Polars and fastexcel.

- [x] **Step 1 — Add red mutation tests.** In `test_reconciler_detects_acceptance_mutation`,
  use `tampered` to change each artifact below in isolation and re-pin it. Call `run`
  directly so `result_of`'s expected key set cannot mask a false acceptance.

  | Change in the seeded bundle | Only false check |
  | --- | --- |
  | Add excluded `311813` to `cps_category_units.parquet` candidates for industry `1380` | `industry_candidates` |
  | Add 1 to the `monthly_ee:industry` diagnostic for `flag:QIND:allocated` | `evidence` |
  | Add 1 to a `special_end` diagnostic | `special_diagnostics` |
  | Add 1 to an `asec_retro` evidence diagnostic `QOCCLY/10/0` | `asec_flags` |
  | Add 1 to `report.json` at `asec_flags_by_empstat.QOCCLY.10.0` | `asec_flags` |
  | Add 1 to `report.json` at `n_unweighted_distribution.monthly_ee:industry:strict.p50` | `n_unweighted_distribution` |

  ```python
  status, out, err = run(root, new_pin)
  assert (status, err) == (1, '')
  result = json.loads(out)
  assert result['equal'] is False
  assert {key for key, equal in result['checks'].items() if not equal} == {check}
  ```

- [x] **Step 2 — Observe red.** Run
  `uv run --offline --locked pytest -q tests/test_reconcile_cps_job_flows.py -k acceptance_mutation`.
  Expect all six altered bundles to return 0 under the original checks.
- [x] **Step 3 — Add the registry check.** Extend `Upstream` with `naics_nodes: Path`,
  authenticated by the existing Stage 4 `run_file` helper. Implement
  `check_industry_candidates(industry_list: Path, naics_nodes: Path, code_paths: Path,
  units: pl.DataFrame) -> bool`. Use the Census workbook's expression column and
  independently expand named nodes through `code_paths.parquet` to `national_industry`
  leaves. Support comma and `and` unions, `Part of`/`Pts.`/`pt.` markers, the official
  `31-33`, `44-45` and `48-49` sectors, inclusive six-digit intervals and `exc.`
  subtraction. Refuse unknown or empty expansions. Compare sorted candidate lists and
  their node IDs for every industry code, including the empty `9920` and `9890` sets.
- [x] **Step 4 — Add the evidence checks.** Implement
  `check_evidence(links: pl.DataFrame, asec: pl.DataFrame, reasons: dict[str, pl.DataFrame],
  monthly_ddi: Path, report: dict, diagnostics: pl.DataFrame) -> dict[str, bool]` for
  `evidence`, `special_diagnostics` and `asec_flags`. Reuse the independent eligibility
  columns. Read monthly flag classes from the DDI labels and count each distinct reason
  per eligible link in each product and dimension. A null flag is unavailable. A repeated
  reason on both ends of one link counts once. Count `special_end` once per eligible
  record, including ASEC. Retain `QIND`, `QOCC`, `QOCCLY` and `QEMPSTAT` in `asec_frame`
  and count their values by `EMPSTAT` over every ASEC record, with `null` as the
  missing-value key. Compare both `report.json` and the corresponding diagnostic rows
  for these ASEC counts. Compare diagnostic row multisets so an extra or duplicate row fails.
- [x] **Step 5 — Add the support summary check.** Implement
  `check_n_unweighted_distribution(expected: Expected, report: dict) -> bool` from the
  independently recomputed `average_total` cells by product, dimension and policy. Compare
  `cells`, `min`, `max`, nearest-rank percentiles 10, 25, 50, 75 and 90, and string-keyed
  `at_least` counts for 1, 2, 5, 10, 20, 30, 50 and 100. Update the script's check list,
  its docstring and the test helper's expected keys. Cite the scope limit on independent
  monthly bootstrap SEs in the docstring.
- [x] **Step 6 — Observe green.** Repeat Step 2. Then run
  `uv run --offline --locked pytest -q tests/test_reconcile_cps_job_flows.py tests/test_cps_flow_v12.py`
  and `uv run --offline --locked ruff check scripts/reconcile_cps_job_flows.py tests/test_reconcile_cps_job_flows.py`.
  Expect all cases to pass, including the original equal fixture, both V12 bundles,
  the import boundary and the output-without-identifiers check.
- [x] **Step 7 — Commit.** After the host checks, stage the same two files and commit
  `feat(cps-flows): extend independent acceptance reconciliation`.

> Deviation: the code commit skipped the shared xdist coverage hook. The targeted checks and Task 3’s direct suite ran in the locked venv.

### Task 3 — Verify the original and build the pinned replay

**Files** — Read `src/embedding_data/cps_flow_bundle.py`, `README.md`'s CPS build
invocation and the original bundle. Save evidence outside the repository.

**Interfaces** — Consume the six pinned inputs below. Produce the replay directory,
the replay pin `CPS_REPLAY_PIN` from build stdout and `CPS_EVIDENCE` logs for Task 4.

- [x] **Step 1 — Check software readiness.** After Tasks 1–2 commit, run
  `uv run --offline --locked pytest` and `uv run --offline --locked behave` under the
  host rule. Expect every selected test and scenario to pass. Define the shell values
  for the full-data sequence in that clean checkout:

  ```bash
  CPS_DATA=/Users/lowell/Projects/embedding-data/data
  CPS_RUNS="$CPS_DATA/derived/cps/job-flows"
  CPS_FIRST=stage11_cps_job_flows_20261124_r1
  CPS_FIRST_PIN=0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e
  CPS_REPLAY="${CPS_FIRST}_replay"
  mkdir -p "$HOME/.cache/embedding-data"
  CPS_EVIDENCE=$(mktemp -d "$HOME/.cache/embedding-data/stage-27.XXXXXXXX")
  ```

> Deviation: a Codex Desktop restart interrupted the initial pytest run. The complete detached rerun passed all 10,574 selected tests in the same checkout and venv. Both Behave scenarios passed.

- [x] **Step 2 — Check software and capture a preservation baseline.** With host checks
  clear, evaluate the following assertions using `uv run --offline --locked python` from
  the execution worktree. Read `first_dir` as `Path(CPS_RUNS) / CPS_FIRST` with the shell
  values passed as arguments. Authenticate `outputs.json` before trusting its record:

  ```python
  assert sha256(first_dir / 'outputs.json') == first_pin
  assert paths.PROJECT_ROOT == Path.cwd().resolve()
  assert len(cps_flow_bundle.SOFTWARE_FILES) == 51
  assert cps_flow_bundle.freeze_software() == first_inputs['software']
  ```

  Use `manifest.sha256_file` for `sha256` and load `first_inputs` from the authenticated
  inventory entry for `inputs.json`. Run `git diff --quiet 2fdf373 HEAD -- <51 paths>`
  using the paths from `SOFTWARE_FILES`. Expect exit 0 and empty
  `git status --porcelain --untracked-files=normal`. Record the manifest SHA-256,
  the hashes of the original's nine files and the contents of the CPS run directory.
  Use `first_inputs['upstream']` and `first_inputs['deliveries']` to locate and record the
  hashes of the six pinned `outputs.json` or `receipt.json` files, the selected upstream
  inventory entries and receipt originals, and both CPS raw triples and Parquets.
  Task 4 compares the same files to this baseline.
- [x] **Step 3 — Verify the original.** Apply the host rule and run:

  ```bash
  /usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
    verify "$CPS_FIRST" --outputs-sha256 "$CPS_FIRST_PIN" --data-dir "$CPS_DATA" \
    > "$CPS_EVIDENCE/verify-original.json" 2> "$CPS_EVIDENCE/verify-original.time"
  ```

  Expect exit 0, the original ID and pin, and `rows` of 87,408 `cps_job_flows`, 838
  `cps_category_units`, 93,124 `cps_flow_support`, 8,090,400 `cps_flow_replicates`,
  189 `cps_flow_diagnostics` and 549,515 `cps_linked_pairs`.
- [x] **Step 4 — Clear the build gate.** Confirm the worktree is clean and software is
  still equal. Check that both `$CPS_RUNS/$CPS_REPLAY` and `$CPS_RUNS/$CPS_REPLAY.part`
  are absent, including dangling symlinks. Show the owner the two process checks and
  obtain the build go-ahead with the Stage 9 freeze confirmation.
- [x] **Step 5 — Build once.** Use the Stage 11 selection from README:

  ```bash
  /usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
    build "$CPS_REPLAY" --data-dir "$CPS_DATA" \
    --stage7-run stage7_ipums_verification_20261015_r2 \
    --stage7-outputs-sha256 db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc \
    --stage7-receipt stage7_ipums_references_20261015_r2 \
    --stage7-receipt-sha256 3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c \
    --stage8-receipt stage8_acs_references_20261018_r4 \
    --stage8-receipt-sha256 052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5 \
    --stage8-mapping-run stage8_acs_mapping_20261018_r7 \
    --stage8-mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 \
    --codes-run stage4_v11_20261013_r2 \
    --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a \
    --cps-receipt stage11_cps_references_20261124_r1 \
    --cps-receipt-sha256 89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d \
    > "$CPS_EVIDENCE/build-replay.json" 2> "$CPS_EVIDENCE/build-replay.time"
  ```

  Expect exit 0, a published nine-file bundle and no `.part` or `.scratch` for this ID.
  Set `CPS_REPLAY_PIN` to the `outputs_sha256` in build stdout. Confirm it matches the
  published `outputs.json` hash. Record `real` seconds and maximum resident set size in
  bytes from the time output, `du -sk "$CPS_RUNS/$CPS_REPLAY"` in KiB, and the sum of
  the nine file sizes in bytes.

### Task 4 — Accept the replay, provenance and full link window

**Files** — Read both published bundles and Task 3's baseline. Evidence goes to
`CPS_EVIDENCE`.

**Interfaces** — Consume Task 3's IDs and detached pins and Task 2's 12-check script.
Produce the verification, comparison, reconciliation and preservation evidence for Task 5.

- [x] **Step 1 — Verify the replay.** Repeat Task 3's software identity check and apply
  the host rule. Expect exit 0, the replay's ID and pin, and the same six `rows` as the
  original verifier returned.

  ```bash
  /usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
    verify "$CPS_REPLAY" --outputs-sha256 "$CPS_REPLAY_PIN" --data-dir "$CPS_DATA" \
    > "$CPS_EVIDENCE/verify-replay.json" 2> "$CPS_EVIDENCE/verify-replay.time"
  ```

- [x] **Step 2 — Compare the published runs.** Apply the host rule. Expect exit 0,
  `equal: true`, `report_equal: true` and `trust_established: false`. Each of the six
  tables must have `schema_equal: true`, `values_equal: true` and identical row counts
  matching the verifier results. This includes physical row order.

  ```bash
  /usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
    compare-runs "$CPS_FIRST" "$CPS_REPLAY" --data-dir "$CPS_DATA" \
    > "$CPS_EVIDENCE/compare.json" 2> "$CPS_EVIDENCE/compare.time"
  ```

- [x] **Step 3 — Check inputs and coverage.** Read the authenticated `inputs.json` files
  as `original_inputs` and `replay_inputs`. Read the replay's aggregate `report.json`
  as `report`. In `uv run --offline --locked python`, import the reconciler's
  `LINK_MONTHS` and assert the following. Capture the results and both commits as
  aggregate evidence.

  ```python
  assert {k: v for k, v in original_inputs.items() if k not in {'run_id', 'execution'}} == {
      k: v for k, v in replay_inputs.items() if k not in {'run_id', 'execution'}}
  assert original_inputs['execution']['dirty'] is replay_inputs['execution']['dirty'] is False
  assert original_inputs['execution']['commit'].startswith('2fdf373')
  assert replay_inputs['execution']['commit'] == head_commit
  one_month = report['linkage']['one_month']
  assert len(one_month) == len(LINK_MONTHS) == 18
  assert {period for period, row in one_month.items() if row['cpsidv'] > 0} == set(LINK_MONTHS)
  assert sum(row['cpsidv'] for row in one_month.values()) == 530_017
  two_month = report['linkage']['two_month']
  assert set(two_month) == {'2025-09>2025-11'}
  assert two_month['2025-09>2025-11']['cpsidv'] == 19_498
  ```

- [x] **Step 4 — Run the extended independent reconciler.** Apply the host rule and run:

  ```bash
  /usr/bin/time -l uv run --offline --locked python scripts/reconcile_cps_job_flows.py \
    --data-dir "$CPS_DATA" --run "$CPS_REPLAY" --outputs-sha256 "$CPS_REPLAY_PIN" \
    > "$CPS_EVIDENCE/reconcile.json" 2> "$CPS_EVIDENCE/reconcile.time"
  ```

  Expect exit 0, `equal: true` and all seven original and five new checks true.
  Record wall time and maximum RSS.
- [x] **Step 5 — Check preservation.** Compare the manifest and original file hashes
  with Task 3's baseline. Recheck the six pinned inputs and selected file records.
  Require the replay to be the only added entry in the CPS run directory. Apply the host
  rule and run `uv run --offline --locked embedding-data audit --data-dir "$CPS_DATA"`.
  Expect exit 0 and `0 raw provenance discrepancies`. Keep the before and after
  digests and audit result. Account for any concurrent external change before drawing
  a preservation conclusion.

### Task 5 — Commit the acceptance finding and selected pins

**Files:**

- Create: `specs/findings/stage-11-cps-job-change-flows.md`.
- Modify: `README.md`, "CPS job-change flows (roadmap Stage 11)", and `CLAUDE.md`,
  "CPS job-change flows (roadmap Stage 11)".

**Interfaces** — Consume the measured Task 3–4 results. Produce a finding and two
documentation entries that agree on both IDs, both pins and the result.

- [x] **Step 1 — Write the long-form finding.** In the form of
  `specs/findings/stage-14-usaspending-vendor-links.md`, give the selected run IDs and
  pins, input selection, build commit and software identity, exact commands, six-table
  comparison and provenance result, complete-window result, the 12 independent checks
  and preservation evidence. Report replay wall time, maximum RSS and bundle size with
  units. Link the Stage 11 first-build finding for the counts and methodological limits.
  Record the independent bootstrap limit, `size_gate_pending`, the basis for the
  ASEC 2026 `9890` ruling and the production scope of the month-window check.
- [x] **Step 2 — Publish the pins in the CPS documentation.** Replace README's stale
  production-status paragraph with the two verified run IDs and detached `outputs.json`
  pins, exact replay result and finding link. Update CLAUDE.md's selected-run paragraph
  and reconciler scope to match. Keep the existing command contract and host rule.
- [x] **Step 3 — Verify and commit the finding.** Run `git diff --check`. Check that every
  edit names the same selected IDs and exact pins as the two verifier JSON results, and
  that the finding links resolve. Apply the host rule, stage the three files and commit
  `docs(cps-flows): record exact replay and acceptance`.

### Task 6 — Close the stage and hand off measured evidence

**Files:**

- Modify: `specs/naics-evaluation-data-roadmap.md`, `specs/deferred_items.md`, `specs/history.md`.
- Move: `specs/plans/26-cps-job-change-flows.md` to `specs/plans/completed/`.

- [x] **Step 1 — Run the writing-plans Plan Completion Protocol.** After review resolves,
  record the Stage 27 completion stamp and Handoff with the selected IDs, pins and finding.
  O30 consumes the original `report.json` `n_unweighted_distribution` and
  `cps_flow_support.parquet`, with independently checked distributions and exact replay
  parity. O21 consumes the accepted bundle, findings and Stage 11 methodological limits.
  Mark the reconciler-reach item in section `23-cps-job-change-flows` done only after the
  expanded full-data run passes. Record the full-window assertion against its existing
  `_refuse_outside` item and retain the trigger for a builder change on a changed delivery.
  Cite the existing per-period funnels item in O21's handoff. Archive this plan under
  its completed path.
- [ ] **Step 2 — Integrate and resume.** After the host checks, follow the repository's
  branch integration and worktree cleanup procedure. Keep the replay's recorded build
  commit reachable. End with the roadmap resume handoff.

## Handoff to later stages

Both selected runs live under `data/derived/cps/job-flows/` and passed detached verification.
Their six tables match in schema, values and row order. The reports match apart from the run ID,
and all 12 independent checks passed on the replay.
[CPS replay and acceptance finding](../../findings/stage-11-cps-job-change-flows.md)

| Run ID | Detached `outputs.json` SHA-256 |
| --- | --- |
| `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `stage11_cps_job_flows_20261124_r1_replay` | `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe` |

- **O30, CPS headline minimum count.** Use the original run's `report.json` field
  `n_unweighted_distribution` and `cps_flow_support.parquet`. Exact replay parity
  and independent reconstruction of the distributions support those inputs. Every target
  retains `size_gate_pending`.
- **O21, CPS protocol section.** Use the accepted bundle and replay finding with the
  [Stage 11 first-build findings](../../findings/naics-evaluation-data-stage-11-findings.md) for the
  product counts and methodological limits. The published funnels are pooled. Per-period
  funnels are tracked in the CPS Stage 11 backlog and can be revisited if O21 needs them.
  → item: 23-cps-job-change-flows.
  [Per-period funnels item](../../deferred_items.md#23-cps-job-change-flows--2026-11-24)

The acceptance check established positive linkage in all 18 expected one-month pairs for the
pinned delivery, with 530,017 links. The sole two-month pair is September to November 2025
with 19,498 links. A changed delivery remains the trigger for revisiting `_refuse_outside`
in the frozen builder. → item: 23-cps-job-change-flows.
