# ACS headline eligibility implementation plan

**Status: COMPLETE (2026-12-01)** — executed via subagent-driven-development. Nothing deferred.

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) or executing-plans when the owner chooses inline execution. Use the checkboxes for the execution record.

Both authorized reads completed on 2026-12-01. The owner adopted five screened scopes and deferred headline use for supported-canonical workplace industry and the unmeasured staffing and workplace scopes. [Plan 28 outcome and O20 handoff](28-acs-headline-minimum-count.md#handoff-to-later-stages) · [Six measured results](../../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage)

**Goal:** Measure how many published industries or workplace areas retain precise forward shares in each of six ACS products. Deliver the verified coverage to Plan 28 for the owner's headline decisions.

**Architecture:** A Polars command reuses Plan 28's authenticated, partitioned reader and matches published targets to pooled support. A separate PyArrow command reconstructs the histogram directly from the target files. Both read the same pinned bundle in place.

**Tech stack:** Python 3.14, locked Polars 2.0.0 and PyArrow 23.0.1, pytest, macOS `/usr/bin/time -l`.

**Spec:** [Approved ACS headline eligibility design](../../completed/acs-headline-eligibility.md) at `25836dc`. This is the measurement follow-up to [Plan 28, Task 3](28-acs-headline-minimum-count.md#task-3-measure-r5-and-record-the-v9-decision). Plan 28 owns the four-family decision record, the Stage 28 completion stamp and the handoff to O20.

## Global Constraints

- Use `stage9_acs_targets_20261126_r5` under `/Users/lowell/Projects/embedding-data/data/derived/acs/targets/`. Authenticate `outputs.json` first against `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`. Authenticate the size and SHA-256 of `report.json`, `target_support.parquet`, `targets_observed.parquet` and `targets_canonical.parquet` before parsing their contents. Preserve the published rows, share denominators and `size_gate_pending` flags. [Member pins](../../naics-evaluation-data-stage-28-findings.md#3-inputs)
- Measure only strict `civilian_employed`, 2023–2024, `forward_share` cells in the six products below. The physical target file supplies its view. Defined pooled support supplies `product_id`. A group is `(unit_a_type, unit_a)` within one product and measure. An alternative is `(unit_b_type, unit_b)`. Observed and canonical products have different populations and denominators.
- A finite positive estimate with `n_unweighted ≥ 1` qualifies when the replicate SE is positive and `se / value ≤ 0.30` at stored precision. Keep distinct counts of passing, null SE, zero SE and above-limit cells. Invalid input fails the read. Count groups before screening. A stratum meets the coverage requirement exactly when `G > 0` and `10 × G1 ≥ 9 × G`, where `G1` counts groups with at least one qualifying alternative. Each prevalence or retained fraction uses its own published denominator. Use null for an undefined fraction.
- Fixture work uses temporary synthetic bundles and the existing locked dependencies. The production measurement and its independent check require an owner go-ahead distinct from approval of this plan, after the rule, full roster, queries and tests are committed and reviewed. Run them in sequence from a clean checkout. Check all 66 r5 software files against `b42a8de`. Emit only aggregates under R8.1 and R8.4. Stage 26 supplies sampled independent evidence. [Stage 26 handoff](25-acs-targets-sampled-reconciliation.md#handoff-to-later-stages)
- Before every commit, full test suite and full-data command, run both host checks below. Inspect hits for actual conflicting jobs and wait for them to finish. Run each measurement with its own wall-time and peak-RSS log outside the worktree and data root. [Plan 28 global constraints](28-acs-headline-minimum-count.md#global-constraints)

```bash
pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
pgrep -fl 'embedding_data|embedding-data|measure_acs_headline_minimum_count|measure_acs_headline_eligibility|check_acs_headline_eligibility'
```

### Selected roster and previously published checks

All six rows refer to `forward_share`. Expected cells and support are from §5.1. The four rightmost counts sum **disjoint base precision bins** in §5.4. The counts are available before the follow-up. The group histogram and retained support still have to be measured. [Published product totals](../../naics-evaluation-data-stage-28-findings.md#51-published-support-by-product-and-measure) · [Base precision bins](../../naics-evaluation-data-stage-28-findings.md#54-strict-calibration-curves)

| Family / dimension / view | Full product ID | Published cells | Published support | Pass | Null SE | Zero SE | Above limit |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Staffing / industry–occupation / observed | `52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79` | 48,345 | 2,547,252 | 11,399 | 0 | 0 | 36,946 |
| Staffing / industry–occupation / canonical | `8e01bf27ee12c09a800c8b5000047a7c2063c9dacc998e89c9e25b87668aeecb` | 418 | 24,641 | 79 | 0 | 0 | 339 |
| Workplace / industry / observed | `62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48` | 161,478 | 1,974,424 | 22,207 | 0 | 0 | 139,271 |
| Workplace / industry / canonical | `b5e02fb1343a37c4b003897b5e047cbed999db88a822d42e6b6624f0bb3cf330` | 3,704 | 22,579 | 667 | 0 | 26 | 3,011 |
| Workplace / occupation / observed | `ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9` | 276,514 | 1,974,424 | 24,999 | 0 | 0 | 251,515 |
| Workplace / occupation / canonical | `03c4e852e7c35b4e2ee16e2d5de21a61c95979e9dee440a1943958a55394790a` | 195,955 | 1,272,830 | 15,594 | 0 | 0 | 180,361 |

## Review Focus

1. Dropping groups with zero qualifying alternatives inflates coverage. `test_coverage_boundaries` checks exact 9/10, 8/10 and empty products, including their denominators and null fractions.
2. Shared identifiers across products, types or measures can merge independent groups. `test_typed_groups_and_selected_scope` checks the six separate records, typed endpoints and original published shares.
3. A missing target, duplicate support key or incorrect product total can survive a filter applied too early. `test_pinned_reader_refusals` checks both directions of the join, the full registry and reports for products outside the six.
4. A changed input or malformed estimate can yield a plausible aggregate. `test_cli_authentication_and_identity` and `test_invalid_eligibility_cells` require a refusal with empty stdout.
5. Different group histograms can have identical counts of groups, qualifying cells and groups with two or more alternatives. `test_control_rejects_redistributed_alternatives` requires the independent check to detect that change.

## Decisions

- **D1** (owner, sequencing approval in the O20 handoff discussion, 2026-11-30). Complete Stage 28 before O20. Applied in Task 3. The scientific scope, coverage rule and exit amendment were already approved in the design at `25836dc`.
- **D2** (owner, plan review, 2026-11-30). Implement and test the two commands in the plan reviewed at `845a399` on synthetic fixtures. Applied in Tasks 1 and 2. The production measurement and comparison are subject to Task 3's separate authorization.
- **D3** (owner, production authorization, 2026-11-30). After Tasks 1 and 2 pass their tests and code review and the queries are committed, run the six-product measurement and its independent comparison on the pinned `stage9_acs_targets_20261126_r5` bundle. Bring the verified coverage back to the owner for adoption or deferral. Applied in Task 3.
- **D4** (owner, measured results review, 2026-12-01). Adopt the five passing scopes and defer headline use for the missed and unmeasured scopes. Plan 28 records the decisions and carries forward the commuting and migration rulings. Applied in Task 3. [Parent decision](28-acs-headline-minimum-count.md#decisions)

### Task 1. Measure per-product coverage from authenticated, matched cells

- Create: `scripts/measure_acs_headline_eligibility.py`
- Test: `tests/test_measure_acs_headline_eligibility.py`

Reuse the reader in `scripts/measure_acs_headline_minimum_count.py` and the fixture helpers `FixtureRows`, `publish_bundle` and `repin` in `tests/test_measure_acs_headline_minimum_count.py`.

**Interface.** Implement `measure(data_dir: Path, run_id: str, outputs_sha256: str) -> dict` and `main(argv: list[str] | None = None) -> int` in `scripts/measure_acs_headline_eligibility.py`. From the repo root use `python -m scripts.measure_acs_headline_eligibility --data-dir PATH --run RUN --outputs-sha256 PIN`. A valid measurement exits 0, including a product that misses 90%. An invalid read exits 2, leaves stdout empty and prints a fixed diagnostic without row values.

- [x] **Write the failing fixture tests.** In `tests/test_measure_acs_headline_eligibility.py` use `FixtureRows.add_cell` and `FixtureRows.publish(tmp_path)`. For `test_coverage_boundaries` give one observed staffing group three failing cells with counts 2, 3 and 5, `value=1.0` and SEs `None`, `0.0` and `math.nextafter(0.30, math.inf)`. Give eight other groups one passing cell each and a tenth group two different passing cells, all with count 4 and SE 0.30 at value 1.0. Assert the following for that product.

  ```python
  assert row['denominator_groups'] == {'published': 10, 'retained': 9, 'retained_share': 0.9}
  assert row['histogram'] == [1, 8, 1]
  assert row['groups_with_two_or_more'] == {'count': 1, 'share': 0.1}
  assert row['cells'] == {'published': 13, 'retained': 10, 'retained_share': 10 / 13}
  assert row['unweighted_support'] == {'published': 50, 'retained': 40, 'retained_share': 0.8}
  assert row['precision'] == dict(precision_passes=10, undefined_se=1, zero_se=1, rse_above_limit=1)
  assert row['meets_coverage'] is True
  ```

  Move one single-alternative group's SE just above the limit. Expect `8/10` and `meets_coverage is False`. For an empty declared product expect published and retained counts of zero, histogram `[0]`, null fractions and `False`. In `test_typed_groups_and_selected_scope` repeat a group label across two selected products and two group types. Give two alternatives the same string with different types. Add the other measure, a private-worker product, a sensitivity product, an allocated product, a zero-person annual component, an undefined pooled cell and a denominator-status row. Use the support shapes in `test_support_distributions_keep_diagnostic_grains`. Only the six selected product/share records appear. A published share `0.20` with SE `0.08` fails even when it is its group's only published alternative. Include a two-cell support sum exceeding UInt64 and check the exact Python integer.
- [x] **Exercise the command's failure paths.** In `test_pinned_reader_refusals` use repinned fixtures with a target-only key, support-only key, duplicate key, different count, inconsistent SE availability, substituted product metadata, and a wrong `report.products[i].target_rows` for an unselected product. In `test_invalid_eligibility_cells` cover NaN, infinity, zero/negative estimate, negative SE and a method inconsistent with SE availability. In `test_cli_authentication_and_identity` cover a wrong detached pin, a changed member and a member replaced after the final partition. Assert exit 2 or the corresponding `Refused` at the Python boundary, empty stdout for the CLI, and aggregate-safe diagnostics. Reuse the existing reader tests for individual schema and inventory conditions.
- [x] **Run the new tests red.** `uv run --offline --locked python -m pytest -q tests/test_measure_acs_headline_eligibility.py` must fail because the new entry point is absent.
- [x] **Implement the measured query.** Import the existing reader as `from scripts import measure_acs_headline_minimum_count as stage28`. Call `open_bundle`, `_registry_tables` and `iter_partitions`. Keep the default 500,000-row budget, which keeps a complete typed group in one partition even when it exceeds the budget. In each partition use `_validate_support`, filter with `_defined_pooled_cell()`, and call `_calibration_rows(pooled, targets, target_registry)` **before** selecting the six IDs and `forward_share`. These calls supply the two-sided unique `STAT_KEY_COLUMNS` join, count/SE agreement and field checks. Sum defined pooled rows across both measures for **all 50** product IDs, treating absent IDs as zero, and compare with `bundle.target_rows`. Check the observed and canonical physical target counts per product against that same report using their unique registered scope. Allocated views have support counts and no physical target file in this read.
- [x] **Reduce each selected partition and serialize the result.** Declare the six full IDs from the table and check their family, dimension, view, universe, policy and period against `PRODUCTS`. Initialize all six even when empty. Group all matched selected cells by product, measure and typed group. Count qualifying typed alternatives per group, including zero. Accumulate the four precision counts, retained/published cells and support. Sum counts in Int128 before conversion to Python integers. Discard the partition after reducing it. Call `recheck_bundle` after all reads and validation, before emitting JSON.

  The top-level keys are `schema_version` (`acs-headline-eligibility-v1`), `inputs` (run ID, detached pin, and the four member sizes and SHA-256 values, in the existing Plan 28 format), `rule` (`max_relative_se=0.30`, `coverage_numerator=9`, `coverage_denominator=10`), and `products` keyed by full ID. Each product contains the registered `Product` fields at the top level, `years` as a JSON array, `measure='forward_share'` and the seven result fields asserted above. The dense histogram element at index `k` is the number of published groups with exactly `k` qualifying typed alternatives. Include bins 0 through the largest observed `k`. Emit one line with `json.dumps(..., sort_keys=True, allow_nan=False)`. Store elapsed time, commit and memory in the separate run record.
- [x] **Verify and commit.** Add `test_deterministic_eligibility_receipt`. Require byte-identical stdout on the same pin with different thread counts and hash seeds, equal statistics on a reversed and repinned fixture, intact input bytes and no group or alternative identifiers in the output. Run `uv run --offline --locked python -m pytest -q tests/test_measure_acs_headline_minimum_count.py tests/test_measure_acs_headline_eligibility.py` and `uv run --offline --locked ruff check scripts/measure_acs_headline_eligibility.py tests/test_measure_acs_headline_eligibility.py`. Run the Python fixture entry point under the existing `forbid_external_access` fixture helper. Expect all checks to pass. After the host checks, commit just the new command and its tests as `feat(acs): measure headline eligibility by denominator group`.

  > Deviation: The primary implementation landed at `d25cbfc`, followed by a cross-partition regression test at `c499d33`.

### Task 2. Reproduce the histogram from the published target files

- Create: `scripts/check_acs_headline_eligibility.py`
- Test: `tests/test_check_acs_headline_eligibility.py`

**Interface.** Implement `check(data_dir: Path, run_id: str, outputs_sha256: str, receipt: dict) -> None` and `main(argv: list[str] | None = None) -> int` in `scripts/check_acs_headline_eligibility.py`. Invoke `python -m scripts.check_acs_headline_eligibility` with the three input flags from Task 1 and `--receipt PATH`. Equality exits 0 with an aggregate JSON confirmation. A well-formed but unequal receipt exits 1. An unreadable, malformed or unauthenticated input exits 2. On failures keep stdout empty and report the reason on stderr.

- [x] **Write the independent-check tests.** In `tests/test_check_acs_headline_eligibility.py`, build five groups with respectively 0, 1, 1, 2 and 4 qualifying alternatives. Give the first group one published cell that fails. The genuine receipt must pass. In `test_control_rejects_redistributed_alternatives` replace `[1, 2, 1, 0, 1]` with `[1, 2, 0, 2]`. Both have five groups, four covered, two with multiple alternatives and eight qualifying cells. Assert a histogram mismatch and exit 1. Also check a wrong retained support sum, an omitted empty product, a mismatched receipt pin and a changed target file. Unit-test the six-row r5 reference comparison with the documented scalar counts and with one count changed, using an in-memory receipt. Force a tiny internal Arrow batch size on a fixture to put one group's alternatives in different batches, and verify the same result on reversed rows.
- [x] **Run the check tests red.** `uv run --offline --locked python -m pytest -q tests/test_check_acs_headline_eligibility.py` must fail because the checker is absent.
- [x] **Implement the independent calculation.** Share `open_bundle` and `recheck_bundle` for authentication. Identify the six scopes independently from registry metadata and physical file view. Read projected columns from the observed and canonical target files with `pyarrow.parquet.ParquetFile.iter_batches` (65,536 rows by default). Within each selected forward share, initialize a Python entry for its typed group before testing precision. Use the stored values, Python integer sums and sets of qualifying typed alternatives per group. Discard each batch. The verifier must reconstruct each histogram using this path independently of the primary join, Polars classification and group reducer.
- [x] **Compare the complete receipt.** Check exact roster, metadata, measure, inputs, rule, precision classes, cells, support, groups, two-or-more count and share, histogram, coverage decision and all published fractions. For every stratum require `sum(h) == G`, `sum(h[1:]) == G1`, `sum(h[2:])` equal to groups with two or more, and `sum(k * n for k, n in enumerate(h))` equal to qualifying cells. For the selected production run and detached pin, also check all six rows against the published counts in this plan's reference table. Other pins used by synthetic fixtures have their own hand-computed expectations. Recheck input identity before reporting equality.
- [x] **Verify and commit both implementations before any production read.** Run `uv run --offline --locked python -m pytest -q tests/test_check_acs_headline_eligibility.py tests/test_measure_acs_headline_eligibility.py tests/test_measure_acs_headline_minimum_count.py`. Run `uv run --offline --locked ruff check scripts/{measure,check}_acs_headline_eligibility.py tests/test_{measure,check}_acs_headline_eligibility.py`. Expect all checks to pass. Run the host checks before the full offline pytest suite, `uv run --offline --locked python -m pytest`, and again before committing the two new checker files as `test(acs): independently verify forward-share coverage`.

  > Deviation: Pre-production review found duplicate alternatives could escape detection and malformed native measures could be skipped before selection. The checker and its fixtures were corrected in `0d222e8` and `49bdfd9`. The reviewed rule passed 10,806 full-suite tests before the two authorized reads.

### Task 3. Measure r5 and return the evidence to Plan 28

- Create: `specs/findings/stage-28-acs-headline-eligibility-result.json`
- Modify: `specs/naics-evaluation-data-stage-28-findings.md`

**Inputs.** The reviewed rule commit from Tasks 1–2, the approved design and the pinned Stage 9 files. **Output.** A verified aggregate receipt, an independent comparison and the measured section in `specs/naics-evaluation-data-stage-28-findings.md`. The owner adopts or defers scopes through Plan 28.

- [x] **Confirm run authorization and the checkout.** Before using D3, verify that the committed queries passed the tests and code review in Tasks 1 and 2. Record the rule commit with `git rev-parse HEAD`. Require empty `git status --porcelain`, `git merge-base --is-ancestor 25836dc HEAD` exiting 0, and the check below exiting 0. It uses source files only. Follow the two host checks before each full-data command.

  ```bash
  uv run --offline --locked python - <<'PY'
  import subprocess
  from embedding_data.acs_target_inputs import SOFTWARE_FILES
  assert len(SOFTWARE_FILES) == 66
  subprocess.run(['git', 'diff', '--exit-code', 'b42a8de', '--', *SOFTWARE_FILES], check=True)
  PY
  ```

- [x] **Capture the complete primary measurement.** Use Bash or Zsh in the verified repository root. Keep the private receipt directory and both streams for each invocation. These commands are for the authorized run.

  ```bash
  umask 077
  stage28_receipts=$(mktemp -d /tmp/acs-eligibility.XXXXXXXX)
  stage28_args=(--data-dir /Users/lowell/Projects/embedding-data/data
                --run stage9_acs_targets_20261126_r5
                --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26)
  export POLARS_MAX_THREADS=2
  stage28_capture() {
      local stage28_label=$1 stage28_rc=0
      shift
      /usr/bin/time -l "$@" > "$stage28_receipts/$stage28_label.json" \
          2> "$stage28_receipts/$stage28_label.time" || stage28_rc=$?
      printf '%s\n' "$stage28_rc" > "$stage28_receipts/$stage28_label.exit"
      return "$stage28_rc"
  }
  stage28_capture measure uv run --offline --locked python -m scripts.measure_acs_headline_eligibility \
      "${stage28_args[@]}"
  ```

  Expect exit 0 and one deterministic record with six product IDs. A product may miss the coverage requirement. Retain any failure evidence and resolve a refusal before interpreting the receipt.

- [x] **Run the independent comparison.** Repeat the host checks. Use the same shell variables for the checker.

  ```bash
  stage28_capture check uv run --offline --locked python -m scripts.check_acs_headline_eligibility \
      "${stage28_args[@]}" --receipt "$stage28_receipts/measure.json"
  shasum -a 256 "$stage28_receipts/measure.json" "$stage28_receipts/check.json"
  ```

  Require checker exit 0 and equality on all six histograms and the published checks. Use the recorded `.exit` files for command status. On a discrepancy, retain both outputs, diagnose on fixtures and commit any correction before repeating the affected reads under the authorized scope. A change to the scientific scope or rule needs an owner decision before remeasurement.
- [x] **Record measured evidence and present the decision.** Copy the verified `measure.json` bytes to `specs/findings/stage-28-acs-headline-eligibility-result.json`. Use `cmp` to confirm the copy and link it from the Stage 28 finding. For each named product show published and retained groups, cells and summed `n_unweighted`, their fractions, all four precision counts, the number and fraction with at least two alternatives, and the 90% result. Record run ID and pin, exact commands, rule commit, date, both exit codes and digests, wall time including authentication, maximum RSS in bytes and any deviations. Keep earlier count proposals and the existing distributions available. State that SEs describe sampling uncertainty conditional on construction. Show observed and supported-canonical populations separately and identify the scopes this screen did not measure. Verify the recorded figures against the receipt, run `git diff --check` and commit the aggregate receipt and finding together after the host checks.
- [x] **Hand the six results to Plan 28, Task 3, steps 4–6.** Present each passing product for adoption or explicit deferral. Seek explicit deferral for each miss and a disposition for the unmeasured scopes. Record a null count minimum for a screen or deferral. Carry forward commuting's floor of 32 and the nationwide migration deferral with its restricted 2024 secondary panel. The parent plan records the owner's decisions in the finding, links R7.3 and V9, and makes the single Stage 28 completion stamp and O20 handoff. O20 uses the histogram to justify comparisons needing several alternatives. AM4 bars ACS workplace area mix from judging an embedding trained on ITA area mix. [Parent adoption and completion](28-acs-headline-minimum-count.md#task-3-measure-r5-and-record-the-v9-decision) · [Protocol prerequisite](../../evaluation-protocol.md#rules-for-every-family)
