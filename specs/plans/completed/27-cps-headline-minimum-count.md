# CPS Headline Minimum Count Implementation Plan

**Status: COMPLETE (2026-11-30)** — executed via subagent-driven-development. Nothing deferred.

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure matched-month recurrence in the four strict monthly CPS job-change flow groups and record the owner’s decision on headline use of the selected bundle.

**Architecture:** An offline script authenticates the three allowed Stage 11 files and reconstructs the published pooled distributions from support counts. It then applies the common-band rule to the matched windows and emits aggregate JSON. Two runs at the same rule commit supply the Stage 29 finding. An adopted cutoff or an owner-approved descriptive-only disposition under D2 supplies the CPS decision for R7.3 and V9.

**Tech Stack:** Python 3.14, Polars, argparse, pytest, uv, and macOS `/usr/bin/time -l`.

**Spec:** `specs/completed/cps-headline-minimum-count.md` (owner approved 2026-11-30, `baf5be1`). The owner adopted the [descriptive-only amendment](../../completed/cps-descriptive-disposition.md) on 2026-11-30.

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 29

## Global Constraints

- Use the original run `stage11_cps_job_flows_20261124_r1` under `derived/cps/job-flows/` and its detached `outputs.json` SHA-256 `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e`.
- Read only `outputs.json`, `report.json` and `cps_flow_support.parquet` in the selected bundle. Treat the data root as read-only. Keep production output and timing outside the data root and git.
- Preserve the Stage 11 bundle, all `size_gate_pending` flags and every path in `cps_flow_bundle.SOFTWARE_FILES`, including `pyproject.toml` and `uv.lock`. Use the existing locked environment. The standalone script uses Polars and the standard library, runs offline, and emits aggregates only.
- Fix `LEVEL = 0.90`, `TOP_BAND = 10` and `MIN_BAND_CELLS = 50`. Commit the rule and tests before the first real run. Use that same commit for both runs and keep its SHA reachable through integration.
- If the rule establishes a common cutoff, apply it to pooled `n_unweighted` in strict `monthly_ee` and `monthly_ue`, for industry and occupation, for `average_total` and `forward_share` where published. Consumers use the original pooled share denominators. Coverage for the other six groups is descriptive.
- R8.4 bars CPS data from embedder training, curriculum, hard-negative mining and model selection. O21 owns the scoring protocol and precision requirements.
- Follow the `CLAUDE.md` host rule before every commit, full pytest run and real measurement. Run the two checks below, inspect any matches, and stop on a real Stage 9 hit or competing acquisition or full-data job. Run one full-data job at a time.

  ```bash
  pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
  pgrep -fl 'embedding_data|embedding-data'
  ```

## Review Focus

1. A same-size change to an inventoried file, or a bad support record paired with a malformed report, must yield an authenticity refusal before parsing. Tasks 1 and 2.
2. A duplicate zero-count cell-period leaves the pooled sum unchanged and must still be refused. Tasks 1 and 2.
3. A reverse pair in the follow-up window must leave the original directed pair in the denominator without making it recur. Task 2.
4. One sparse group can force both an upward merge and a merge into the preceding band at the high end. The returned boundaries must apply to all four groups. Task 2.
5. A pooled cell can meet the cutoff exactly using only the two unmatched month pairs. It counts in pooled coverage and falls below the cutoff in both matched windows. Task 2.

## Decisions

- **D1** (owner, plan review, 2026-11-30): “Approved as proposed.” The owner chose `subagent-driven-development` for execution in a fresh session. Applied in: Global Constraints and Tasks 1–3.
- **D2** (owner, 2026-11-30): An authenticated, reproducible no-cutoff finding can close O30 when the owner adopts descriptive-only use for the selected bundle. The owner chose that disposition for the original and its verified replay. Applied in: Task 3 (spec amendment), R7.3, V9 and the Stage 29 exit.

## File Structure

- Create: `scripts/measure_cps_minimum_count.py` for authenticated input, reconciliation, recurrence, and aggregate JSON output. Use the detached-read and exit-status conventions in `scripts/measure_tri_minimum_counts.py`.
- Test: `tests/test_measure_cps_minimum_count.py` with synthetic pinned bundles and band cases.
- Create: `specs/naics-evaluation-data-stage-29-findings.md` from the two committed-rule runs.
- Modify on adoption: `specs/embedding-evaluation-data-spec.md` at R7.3 and V9.
- Modify at completion: `specs/naics-evaluation-data-roadmap.md` and `specs/history.md`. Retire the plan and design under the writing-plans completion protocol.

---

### Task 1. Authenticate the bundle and reconcile pooled counts

**Files**

- Create: `scripts/measure_cps_minimum_count.py`.
- Test: `tests/test_measure_cps_minimum_count.py`.

Read the inventory format in `src/embedding_data/target_io.py`, the report contract in `src/embedding_data/cps_flow_targets.py`, `LINK_MONTHS`, `ASEC_PERIODS` and `POLICIES` in `src/embedding_data/cps_flow_bundle.py`, and `SUPPORT_SCHEMA` in `src/embedding_data/cps_flow_estimation.py`.

**Interfaces**

- Consumes a `Path` data root, `str` run ID and `str` detached pin.
- Produces `load_counts(data_dir: Path, run_id: str, outputs_sha256: str) -> CheckedCounts`. `CheckedCounts` carries `run_id: str`, `outputs_sha256: str`, `file_sha256: dict[str, str]` for the report and support Parquet, `support: pl.DataFrame`, `pooled: pl.DataFrame` and `distributions: dict[str, dict]`.
- `support` has one row per observed cell-period with `product`, `dimension`, `policy`, `unit_a`, `unit_b`, `period` as strings and `n_unweighted` as `UInt64`. `pooled` has the five cell key columns and `pooled: UInt64`. Failures raise `Refused` with a fixed reason code.

- [x] **Step 1. Write the failing synthetic tests.** Load the standalone module by file path using the pattern in `tests/test_measure_tri_minimum_counts.py`. A `publish(data_dir: Path, rows: list[dict], distributions: dict[str, dict]) -> tuple[Path, str, str]` fixture helper writes the frozen schema, report headers and detached inventory. Use the frozen production schema in fixtures and supply expected report distributions independently. Include an inventory entry for an unneeded table that is absent on disk.

  The `tiny` fixture gives `monthly_ee:industry:strict` the following cell counts. The displayed vectors give `(period, n_unweighted)` for each pair.

  | Pair | Period counts |
  | --- | --- |
  | `(a, b)` | `2025-01>2025-02` 1, `2025-08>2025-09` 2, `2025-11>2025-12` 7, `2025-12>2026-01` 11, `2026-08>2026-09` 4 |
  | `(b, a)` | `2025-01>2025-02` 2 |
  | `(a, a)` | `2025-08>2025-09` 0 |
  | `(c, d)` | `2026-01>2026-02` 5 |

  Add a `denominator` row with a null `unit_b` and an `undefined_share` row with period `all`, each with count 999. Give the other nine groups one cell with count 1 in the first allowed period for the product. Supply this expected distribution for the four-cell group and the single-value distribution for each other group.

  ```python
  def test_reconciles_pooled_cells(script, tiny):
      checked = script.load_counts(*tiny)
      group = checked.pooled.filter(
          (pl.col('product') == 'monthly_ee') & (pl.col('dimension') == 'industry')
          & (pl.col('policy') == 'strict')
      )
      assert set(group.select('unit_a', 'unit_b', 'pooled').iter_rows()) == {
          ('a', 'b', 25), ('b', 'a', 2), ('a', 'a', 0), ('c', 'd', 5),
      }
      assert len(checked.distributions) == 10
      assert checked.distributions['monthly_ee:industry:strict'] == {
          'cells': 4, 'min': 0, 'max': 25, 'p10': 0, 'p25': 0, 'p50': 2,
          'p75': 5, 'p90': 25,
          'at_least': {'1': 3, '2': 3, '5': 2, '10': 1, '20': 1, '30': 0, '50': 0, '100': 0},
      }
  ```

  Parameterize the refusal test over these fixture mutations. Re-pin test bundles when testing a contract or reconciliation failure, so the earlier authenticity check succeeds.

  | Mutation | `reason` |
  | --- | --- |
  | Incorrect detached pin, missing required inventory record, or either inventoried file changes bytes at the same size | `authenticity` |
  | Report contains invalid JSON with a matching record, while the authenticated inventory gives the support file the wrong size and correct hash | `authenticity` |
  | Report `run_id`, `schema_version` or a contract version differs | `report_contract` |
  | Re-type the support column `mass` from `Float64` to `Float32` | `support_schema` |
  | Repeat the zero-count cell-period, supply a null cell count, or introduce `2025-09>2025-11` as a cell period | `support_cells` |
  | Change `at_least['10']` to `0` or `1.0`, or omit one of the ten report groups | `distribution_mismatch` |

  ```python
  def test_refuses_untrusted_or_unreconciled_bundle(script, mutated_bundle, reason):
      with pytest.raises(script.Refused, match=f'^{reason}$'):
          script.load_counts(*mutated_bundle)
  ```

- [x] **Step 2. Verify red.** Run `uv run --offline --locked pytest -q tests/test_measure_cps_minimum_count.py`. Expect failure when the loader looks for the missing script.

- [x] **Step 3. Implement `load_counts` and `Refused`.** Check the run ID against `[A-Za-z0-9][A-Za-z0-9_-]*` and the pin against `[0-9a-f]{64}`. Use fixed bundle filenames and refuse symlinks beneath the supplied root, following `target_io.relative_file`. Authenticate the inventory bytes ahead of JSON decoding. Authenticate the report and support bytes against their `size` and `sha256` entries before parsing either. Parse the bytes that were authenticated with `json.loads`, `pl.read_parquet_schema` and `pl.read_parquet`. The standalone reader declares the frozen schema and contract locally, with fixture tests against their source definitions.

  Require the report `run_id` to equal the argument, `schema_version` to be `cps-job-flows-v1`, and `contracts` to be `{'bundle': 'cps-job-flows-v1', 'references': 'cps-job-flows-references-v1', 'targets': 'targets-v1'}`. Check the complete ordered Parquet schema against `SUPPORT_SCHEMA` before projecting columns. Select `kind == 'cell'`, check the allowed groups and periods, require non-null key/count values, and refuse repeated cell-period keys. Use all 18 monthly periods from `LINK_MONTHS` for each monthly group and `asec-2025` and `asec-2026` for the ASEC groups.

  Sum by the five cell key columns and retain observed zero counts. For each group, calculate `cells`, `min`, `max`, nearest ranks `ceil(p * cells / 100)` at `p10`, `p25`, `p50`, `p75`, `p90`, and the inclusive `at_least` counts with string keys `1`, `2`, `5`, `10`, `20`, `30`, `50`, `100`. Require the exact ten group keys (`product:dimension:policy`), field keys and integer values in the report. Each distribution describes one count per observed cell. Return `CheckedCounts` after the exact match.

- [x] **Step 4. Verify green.** Run `uv run --offline --locked pytest -q tests/test_measure_cps_minimum_count.py`. Expect every synthetic reconciliation and refusal test to pass.

- [x] **Step 5. Commit after the host checks.**

  ```bash
  git add scripts/measure_cps_minimum_count.py tests/test_measure_cps_minimum_count.py
  git commit -m 'feat(cps): reconcile pinned flow support counts'
  ```

### Task 2. Implement the common cutoff and aggregate command

**Files**

- Modify: `scripts/measure_cps_minimum_count.py`.
- Test: `tests/test_measure_cps_minimum_count.py`.

**Interfaces**

- Consumes `load_counts(...) -> CheckedCounts` from Task 1.
- Produces `select_cutoff(cells: pl.DataFrame) -> dict` with keys `cutoff`, `reason`, `initial_bands` and `merged_bands`. Its input has one row per observed strict monthly cell, with the five cell key columns and `base` and `followup` counts as `UInt64`. Each band has integer `low`, integer or null `high` with an inclusive upper bound, and `groups` keyed by the four `product:dimension:policy` strings. Each group has `base_cells`, `recurring_cells` and `rate` (null for an empty initial band). Merged bands add `qualifies: bool`.
- Produces `measure(checked: CheckedCounts) -> dict` and `main(argv: list[str] | None = None) -> int`. The command requires `--data-dir`, `--run` and `--outputs-sha256`. Valid JSON results add `status`, `inputs`, `rule`, `distributions` and `coverage` to the output of `select_cutoff`. `inputs` contains `run_id`, `outputs_sha256` and `file_sha256`. `rule` contains `level`, `top_band`, `min_band_cells`, `base_periods` and `followup_periods`.
- Status `'cutoff'` exits 0 with an integer `cutoff` and null `reason`. Status `'no_cutoff'` exits 1 with null `cutoff` and `coverage`, plus reason `'insufficient_base_cells'` or `'top_band_below_level'`. Status `'refused'` exits 2 with only `status` and a fixed `reason` in JSON.
- With a cutoff, `coverage` has all ten group keys. Each value has `scope` (`'headline'` or `'descriptive'`), `total_cells`, `kept_cells`, `cell_fraction`, `total_count`, `kept_count`, `count_fraction` and `matched_windows`. For strict groups, `matched_windows` has `below_base`, `below_both` and `present_both`, each with `cells` and `fraction`. It is null for descriptive groups.

- [x] **Step 1. Write failing band tests.** Generate strict cells from `(base_count, base_cells, recurring_cells)` triples with `followup = 1` for the first `recurring_cells` and 0 for the rest. In `thin_tail`, give three groups `(1, 50, 45)`, `(2, 1, 1)`, `(3, 50, 44)`, `(4, 50, 45)`, `(12, 50, 45)`. For `monthly_ue:industry:strict` use `(1, 49, 44)` and `(12, 1, 1)` in place of the corresponding triples.

  ```python
  def test_common_bands_select_trailing_passes(script, thin_tail):
      result = script.select_cutoff(thin_tail)
      assert [(band['low'], band['high']) for band in result['initial_bands']] == [
          *((n, n) for n in range(1, 10)), (10, None),
      ]
      key = 'monthly_ue:industry:strict'
      assert result['initial_bands'][4]['groups'][key] == {
          'base_cells': 0, 'recurring_cells': 0, 'rate': None,
      }
      bands = result['merged_bands']
      assert [(b['low'], b['high'], b['qualifies']) for b in bands] == [
          (1, 2, True), (3, 3, False), (4, None, True),
      ]
      assert bands[0]['groups'][key] == {'base_cells': 50, 'recurring_cells': 45, 'rate': 0.90}
      assert bands[2]['groups'][key]['base_cells'] == 51
      assert bands[2]['groups'][key]['recurring_cells'] == 46
      assert result['cutoff'] == 4
  ```

  Parameterize `test_cutoff_and_stopping_reasons` with `expected` equal to `(1, None)` for `(1, 50, 45)` in each group, `(None, 'insufficient_base_cells')` when one group has just `(1, 49, 49)`, and `(None, 'top_band_below_level')` when each group has `(1, 50, 50)` and `(10, 50, 45)` except one group with `(10, 50, 44)`. Also assert that the insufficient case emits its ten initial bands and an empty merged list.

  ```python
  def test_cutoff_and_stopping_reasons(script, cells, expected):
      result = script.select_cutoff(cells)
      assert (result['cutoff'], result['reason']) == expected
      if expected[1] == 'insufficient_base_cells':
          assert len(result['initial_bands']) == 10
          assert result['merged_bands'] == []
  ```

- [x] **Step 2. Write failing command tests.** Build a pinned `cutoff_bundle` through `publish`. Give each strict group 50 cells with base count 1 and 50 cells with base count 10. For the latter, distribute counts `(1, 1, 1, 1, 1, 1, 1, 3)` over the base periods and give 45 cells follow-up count 1, cycling their follow-up periods across all eight. Among the base-count-1 cells, give 45 a follow-up count of 1 in each group except `monthly_ee:industry:strict`, where 44 recur. In that group add a follow-up-only reverse of a nonrecurring base-count-1 pair with count 2, a cell with one count in each unmatched monthly period, and a zero-count observed cell. Use distinct pair keys apart from the deliberate reversal. Give each descriptive group one zero-count cell.

  For the fixture report, the selected group's pooled histogram is `0:1, 1:6, 2:46, 10:5, 11:45`. The other strict groups have `1:5, 2:45, 10:5, 11:45`. All four strict groups have `p10`, `p25`, `p50` equal to 2 and `p75`, `p90` equal to 11. Each descriptive group's only count is 0. A local `command(script, bundle, capsys) -> tuple[int, str]` calls `main` with the three explicit options and returns its exit status and captured stdout.

  ```python
  def test_cli_cutoff_uses_pooled_counts(script, cutoff_bundle, capsys):
      status, line = command(script, cutoff_bundle, capsys)
      result = json.loads(line)
      assert (status, result['status'], result['cutoff']) == (0, 'cutoff', 2)
      assert result['initial_bands'][0]['groups']['monthly_ee:industry:strict'] == {
          'base_cells': 50, 'recurring_cells': 44, 'rate': 0.88,
      }
      assert result['coverage']['monthly_ee:industry:strict'] == {
          'scope': 'headline', 'total_cells': 103, 'kept_cells': 96,
          'cell_fraction': 96 / 103, 'total_count': 643, 'kept_count': 637,
          'count_fraction': 637 / 643, 'matched_windows': {
              'below_base': {'cells': 46, 'fraction': 46 / 96},
              'below_both': {'cells': 45, 'fraction': 45 / 96},
              'present_both': {'cells': 89, 'fraction': 89 / 96},
          },
      }
      assert len(result['coverage']) == 10
      assert sum(c['scope'] == 'descriptive' for c in result['coverage'].values()) == 6
      assert result['coverage']['asec_retro:occupation:sensitivity'] == {
          'scope': 'descriptive', 'total_cells': 1, 'kept_cells': 0,
          'cell_fraction': 0.0, 'total_count': 0, 'kept_count': 0,
          'count_fraction': None, 'matched_windows': None,
      }
      data_dir, run_id, pin = cutoff_bundle
      rerun = subprocess.run(
          [sys.executable, str(SCRIPT), '--data-dir', str(data_dir), '--run', run_id,
           '--outputs-sha256', pin],
          capture_output=True, text=True, check=False,
      )
      assert (rerun.returncode, rerun.stdout, rerun.stderr) == (status, line, '')
  ```

  Extend this test to assert the rule and provenance fields shown below. Compare filenames and file hashes in the fixture tree before and after both calls. Give one synthetic unit the identifier `synthetic_unit_for_leak_check` and assert both outputs omit it.

  ```python
  assert result['rule'] == {
      'level': 0.90, 'top_band': 10, 'min_band_cells': 50,
      'base_periods': [f'2025-{m:02d}>2025-{m + 1:02d}' for m in range(1, 9)],
      'followup_periods': [f'2026-{m:02d}>2026-{m + 1:02d}' for m in range(1, 9)],
  }
  assert result['inputs']['run_id'] == run_id
  assert result['inputs']['outputs_sha256'] == pin
  assert set(result['inputs']['file_sha256']) == {'report.json', 'cps_flow_support.parquet'}
  assert 'synthetic_unit_for_leak_check' not in line
  ```

  For `test_cli_distinguishes_no_cutoff_and_refusal`, exercise the valid `tiny` fixture, its same-size file change, bad support record paired with a malformed report, duplicate zero row and changed distribution from Task 1. Use a fresh fixture per case.

  ```python
  def test_cli_distinguishes_no_cutoff_and_refusal(script, bundle, expected_reason, capsys):
      status, line = command(script, bundle, capsys)
      result = json.loads(line)
      if expected_reason == 'insufficient_base_cells':
          assert (status, result['status'], result['reason']) == (1, 'no_cutoff', expected_reason)
          assert result['cutoff'] is result['coverage'] is None
          assert len(result['distributions']) == len(result['initial_bands']) == 10
      else:
          assert status == 2
          assert result == {'status': 'refused', 'reason': expected_reason}
  ```

- [x] **Step 3. Verify red.** Run `uv run --offline --locked pytest -q tests/test_measure_cps_minimum_count.py`. Expect the new tests to fail on missing `select_cutoff` and `main`, with Task 1 still green.

- [x] **Step 4. Implement `select_cutoff`.** Tabulate only cells with positive `base` into `1` through `9` and `10+`, counting `followup > 0` as recurring. Preserve all initial bands. If any group has fewer than `MIN_BAND_CELLS` base cells across the bands, return `insufficient_base_cells`. Otherwise, scan upward, accumulating adjacent initial bands until all four group denominators reach `MIN_BAND_CELLS`. If the final open-ended remainder is too small, add it to the immediately preceding closed band and extend that band's `high` to null. Derive the integer ratio 9/10 from `Fraction(str(LEVEL))` and set `qualifies` when `10 * recurring_cells >= 9 * base_cells` for every group. Choose the lower bound of the trailing run of qualifying bands. A failing top band returns `top_band_below_level`.

- [x] **Step 5. Implement `measure` and `main`.** From `CheckedCounts.support`, sum `base` over `2025-01>2025-02` through `2025-08>2025-09` and `followup` over the corresponding eight 2026 pairs. Retain every pooled strict cell with zero for a missing window. Use the full directed key and keep every positive-base cell eligible even if its origin or destination is absent from follow-up. Pass the matched counts to `select_cutoff`.

  If a cutoff exists, sum `pooled` and count cells for both the whole group and the subset with `pooled >= cutoff`. For the strict subset count `base < cutoff`, `base < cutoff and followup < cutoff`, and `base > 0 and followup > 0`. Divide each by that group's `kept_cells`. Use null for a ratio with denominator zero. Serialize with `json.dumps(..., sort_keys=True, allow_nan=False)` and one trailing newline. Use a fixed `'unexpected_error'` reason for unexpected read or computation failures so diagnostic text contains no row values. Invoke `raise SystemExit(main())` in the script entry point.

- [x] **Step 6. Verify green and run the repository checks.** Run the focused suite and lint, then apply the host checks before the full offline suite.

  ```bash
  uv run --offline --locked pytest -q tests/test_measure_cps_minimum_count.py
  uv run --offline --locked ruff check scripts/measure_cps_minimum_count.py tests/test_measure_cps_minimum_count.py
  ```

  After the host checks, run the full offline suite and Behave.

  ```bash
  uv run --offline --locked pytest
  uv run --offline --locked behave
  ```

  Expect all selected tests and scenarios to pass and Ruff to report `All checks passed!`.

- [x] **Step 7. Commit the rule after the host checks.**

  ```bash
  git add scripts/measure_cps_minimum_count.py tests/test_measure_cps_minimum_count.py
  git commit -m 'feat(cps): precommit the matched-month headline count rule'
  ```

### Task 3. Reproduce the real-data result and record the decision

**Files**

- Create: `specs/naics-evaluation-data-stage-29-findings.md` in the format of the ITA V9 decision.
- Modify on adoption: `specs/embedding-evaluation-data-spec.md` at R7.3 and V9.

Use `specs/findings/v9-ita-naics-minimum-counts.md` for the finding format.

**Interfaces**

- Consumes the committed `scripts/measure_cps_minimum_count.py` CLI, statuses and aggregate JSON from Task 2.
- Produces the aggregate Stage 29 finding. On adoption it supplies O21 with the disposition, both run pins, and the interpretation limits.

- [x] **Step 1. Record execution identity and prepare external evidence paths.** From the execution checkout at the Task 2 rule commit, run `git status --porcelain`. Expect empty output. Open a shell at the repository root, record the commit, and define the run command.

  ```bash
  stage29_out="$(mktemp -d /tmp/embedding-data-stage29.XXXXXX)"
  git rev-parse HEAD > "$stage29_out/rule-commit"
  stage29_measure() {
    local stage29_run_number="$1" stage29_status=0
    /usr/bin/time -l uv run --offline --locked python scripts/measure_cps_minimum_count.py \
      --data-dir /Users/lowell/Projects/embedding-data/data \
      --run stage11_cps_job_flows_20261124_r1 \
      --outputs-sha256 0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e \
      > "$stage29_out/run-$stage29_run_number.json" \
      2> "$stage29_out/run-$stage29_run_number.time" || stage29_status=$?
    printf '%s\n' "$stage29_status" > "$stage29_out/run-$stage29_run_number.exit"
  }
  ```

- [x] **Step 2. Run the first measurement after the host checks.** Run `stage29_measure 1`. Expect one aggregate JSON line and exit 0 or 1 in `run-1.exit`. An exit 2 is a refusal to diagnose before measuring again.

- [x] **Step 3. Run the replication after fresh host checks.** Confirm `git rev-parse HEAD` still matches `rule-commit`, then run `stage29_measure 2` with the same locked environment and input pin. Expect the same status and result.

- [x] **Step 4. Verify determinism and extract measured costs.**

  ```bash
  cmp "$stage29_out/run-1.json" "$stage29_out/run-2.json"
  cmp "$stage29_out/run-1.exit" "$stage29_out/run-2.exit"
  shasum -a 256 "$stage29_out/run-1.json" "$stage29_out/run-2.json"
  ```

  Both comparisons must exit 0 and the digests must match. Read `real` wall time in seconds and `maximum resident set size` in bytes from each timing file, on the same basis as Stage 27. If a run is refused or the results differ, resolve the cause before publishing a decision. If a correction is needed to implement the approved rule, record the deviation and rerun both measurements from the corrected committed script and tests. Cite the original rule commit and the commit that produced the accepted results. A change to the rule requires an owner decision.

- [x] **Step 5. Write the finding from the verified outputs.** Record the full rule commit, input run and detached pin, checked file digests, commands, output digests, exits, both wall times and peak RSS values with units. Include the ten reconciled distributions, initial and merged band boundaries, the four groups' recurrence numerators, denominators and rates, the verdict and the coverage and matched-window diagnostics when available. Label the six sensitivity groups' coverage descriptive. Explain that design used the published Stage 11 findings and frozen schema and that the deciding curves were first read after the rule commit. Explain the eight-pair calibration versus 18-pair pooled application, returning household overlap, category availability and the Stage 11 limits on coding, guards, linkage and sampling. Cite the Stage 11 first-build and replay findings.

- [x] **Step 6. Apply the result to the decision record.** For a cutoff, append the following paragraphs within R7.3 before R7.4 and within V9 before V10, substituting the positive integer from the result for `<cutoff>`. Stage 28 also adds links in these blocks. Base each addition on the current section text and retain every existing family decision during integration.

  ```markdown
  Strict monthly CPS job-change flows use a headline minimum of `<cutoff>` pooled
  `n_unweighted`. [V9 CPS decision](naics-evaluation-data-stage-29-findings.md)
  ```

  ```markdown
    The strict monthly CPS decision records matched-month recurrence and pooled coverage at
    the adopted minimum. [Stage 29 finding](naics-evaluation-data-stage-29-findings.md)
  ```

  A valid no-cutoff result goes to the owner with its stop reason and the supporting band counts. Under D2, owner adoption of descriptive-only use records the decision in the finding, R7.3 and V9.

  > Deviation: The measured no-cutoff result initially stopped at the owner handoff. The owner then amended the exit and adopted descriptive-only use for all ten groups of the selected original and its replay.

- [x] **Step 7. Verify and commit the finding after the host checks.** Compare the finding's numbers to the verified JSON and both timing logs. Check the R7.3 and V9 links on the cutoff path. Stage the applicable files below and run `git diff --cached --check`. Expect no whitespace errors.

  ```bash
  git add specs/naics-evaluation-data-stage-29-findings.md
  ```

  Stage the R7.3 and V9 links on adoption of either disposition. The measurement finding was committed before adoption. Its recorded design approval was corrected from plan approval at `7f2ef85` to design approval at `baf5be1` in `9849f15`. The original commit command was `git commit -m 'docs(cps): record the Stage 29 headline count measurement'`.

- [x] **Step 8. Hand off the adopted disposition.** Complete the writing-plans Plan Completion Protocol after review. Give O21 the finding, adopted scope, pins, pooled denominator rule and interpretation limits. Tick and stamp Stage 29 and preserve the measured rule commit through integration. O21 owns the separate protocol design.

## Execution evidence

Task 1 passed 17 focused tests at `4f59e57`. Task 2 passed 27 focused tests, Ruff,
10,601 selected pytest tests and both Behave scenarios before the rule commit
`a63f42c`. The finding landed at `00930e0`. Whole-branch review accepted the
approval-provenance correction at `9849f15`. The [run records](../../naics-evaluation-data-stage-29-findings.md#4-runs)
give the identical aggregate digest, both exit statuses and measured cost.

## Handoff to later stages

- **O21, CPS protocol design.** The [Stage 29 finding](../../naics-evaluation-data-stage-29-findings.md#1-decision) records descriptive-only use for all four strict monthly groups and all six sensitivity groups of `stage11_cps_job_flows_20261124_r1` (detached pin `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e`) and `stage11_cps_job_flows_20261124_r1_replay` (pin `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe`). Both measurements used the original. The replay matched all six tables. The precommitted rule at `a63f42c` returned `no_cutoff` and `top_band_below_level`, with null `cutoff` and `coverage`. Exit 1 is valid evidence. Exit 2 indicates a refusal. Recurrence measures presence across the eight matched month pairs per year. Published monthly shares retain their original pooled denominators across 18 pairs. A future score requires an owner decision reopening headline use, evidence for an eligibility rule and an approved O21 section. Monthly bootstrap uncertainty omits strata and primary sampling units. The existing per-period funnels item belongs to `specs/deferred_items.md`, section `23-cps-job-change-flows`. [Adopted scope](../../completed/cps-descriptive-disposition.md) · [Replay and pins](../../findings/stage-11-cps-job-change-flows.md#selected-runs) · [Protocol prerequisites](../../evaluation-protocol.md#rules-for-every-family)
