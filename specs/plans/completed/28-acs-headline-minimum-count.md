# ACS Headline Minimum Count Implementation Plan

**Status: COMPLETE (2026-12-01)** — executed via subagent-driven-development. Nothing deferred.

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 28

**Goal:** Record an owner decision on headline use for each of the four ACS families in the selected r5 bundle under R7.3 and V9. [Stage 28 exit](../../naics-evaluation-data-roadmap.md#stage-28)

**Architecture:** For the original count measurement, authenticate four selected files against the detached Stage 9 inventory, then read projected columns in denominator-group partitions. Reduce the partitions to count and precision histograms, use those histograms to compute family proposals and coverage, and publish the owner's decisions in the Stage 28 finding.

**Tech Stack:** Python 3.14, locked Polars 2.0.0, argparse, pytest, and macOS `/usr/bin/time -l`.

**Spec:** [ACS headline minimum count](../../completed/acs-headline-minimum-count.md)

## Global Constraints

- Use `stage9_acs_targets_20261126_r5` at `derived/acs/targets/` with detached `outputs.json` SHA-256 `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`. The four inventory members are `report.json`, `target_support.parquet`, `targets_observed.parquet`, and `targets_canonical.parquet`.
- Use `evidence_policy = strict` and view `observed` or `canonical` for the original count calibration and count-floor coverage. Include `civilian_employed` and `private_wage_salary` and both measures, `annual_average_total` and `forward_share`. The registry must yield 4 `staffing_pattern`, 8 `area_mix`, 2 `commuting_flow`, and 2 `migration_flow` products, each with two declared strata. Strict migration uses 2024, and the other three families use 2023–2024.
- Count distributions cover all 50 products. Calibration uses `component_year = 0`, `record_kind = cell`, `point_status = defined`, and the published `n_unweighted ≥ 1`. Pooled support counts contributing records with multiplicity. Allocated support is positive-factor input support within a stratum.
- A precision pass requires `se > 0` and `se / value ≤ 0.30` at stored precision. Every complete band needs at least 50 rows in each stratum, and passing requires `10 × passes ≥ 9 × rows` in each stratum. Start with integer powers-of-two bins beginning at 1. A minimum of 1 is valid.
- Apply a proposed or adopted floor with `n_unweighted ≥ minimum` on the published estimates and original share denominators. Preserve the r5 bundle and its `size_gate_pending` flags, including the flag on zero-person annual component rows.
- Read the selected files in place and emit aggregate summaries under R8.1 and R8.4. Use the existing offline dependencies. Keep the r5 software pins valid, including `pyproject.toml` and `uv.lock`. The ACS protocol and scoring assignment belong to O20. Full replay and `compare-runs` remain in `specs/deferred_items.md`, section `24-acs-targets-first-build`.
- Commit the approved rule before any real-data calibration or coverage calculation. Time the complete real run, including file authentication. Keep timing and maximum RSS outside deterministic JSON.
- Follow `CLAUDE.md` before every commit, full pytest run, and full-data command. Run the two process checks below. Inspect hits for a real Stage 9 process, acquisition, or full-data job and wait for it to finish. Check for this script too, so its measurement is visible across sessions.

  ```bash
  pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
  pgrep -fl 'embedding_data|embedding-data|measure_acs_headline_minimum_count'
  ```

## Review Focus

1. A target-only denominator group can fall outside the support ranges. The command refuses unmatched rows from either side (`test_calibration_key_refusals`).
2. A declared strict product with no published estimates still supplies two strata. The family reports `insufficient_support` even if every populated stratum passes (`test_empty_declared_strata_block_a_minimum`).
3. Zero-person annual components, undefined pooled points, and denominator-status records remain visible in the diagnostics. Only defined pooled cells contribute published bins and coverage (`test_support_distributions_keep_diagnostic_grains`).
4. An incomplete upper tail can cause the last complete band to fail after merging. The family reports `highest_band_fails` even if a lower band passes (`test_sparse_tail_can_remove_the_minimum`).
5. A denominator group with both retained and excluded cells is retained once. Other strata that share its identifier keep their own group totals (`test_coverage_counts_typed_groups_once_per_stratum`).

## Decisions

- **D1** (owner, plan review, 2026-11-30): Approve the Stage 28 plan as written. Applied in: Global Constraints and Tasks 1–3.
- **D2** (2026-11-30). The owner approved the six-product follow-up design and both amendments proposed at `f85b556`. The revised Stage 28 exit and protocol prerequisite apply to Task 3, steps 4–6. A follow-up run requires separate authorization, and its results return to the owner for adoption or deferral. [Approved design](../../completed/acs-headline-eligibility.md)
- **D3** (owner, measured count and migration decisions, 2026-11-30). Adopt a commuting floor of 32. Defer nationwide migration headline use and adopt the direct precision screen for the restricted 2024 secondary migration panel. Applied in Task 3. [Commuting decision](../../naics-evaluation-data-stage-28-findings.md#1-decision) · [Secondary migration decision](../../findings/acs-migration-secondary-panel.md#owner-decision)
- **D4** (owner, measured results review, 2026-12-01). Adopt screened shares for the five passing strict civilian-employed products. Defer headline use for supported-canonical workplace industry and for staffing and workplace scopes outside the six-product screen. Carry forward D3. Applied in Task 3, steps 4–6. [Decision and supporting coverage](../../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage)

---

## File Structure

- Create: `scripts/measure_acs_headline_minimum_count.py` for input authentication, bounded reads, calibration, coverage, and the CLI. Reuse the Stage 9 schemas and registry.
- Create: `tests/test_measure_acs_headline_minimum_count.py` for synthetic authenticated bundles, golden summaries, and CLI checks.
- Create: `specs/naics-evaluation-data-stage-28-findings.md` as the V9 consumer interface.
- Modify: `specs/embedding-evaluation-data-spec.md` at R7.3 and V9 to link the owner's decisions by scope.
- Modify at completion: `specs/naics-evaluation-data-roadmap.md` with the Stage 28 stamp. The writing-plans protocol records the O20 handoff and retires the plan and spec.

### Task 1: Authenticate and partition the published inputs

**Files:** Create `scripts/measure_acs_headline_minimum_count.py` and `tests/test_measure_acs_headline_minimum_count.py`.

**Interfaces:**

- Consume `manifest.sha256_file(file: Path) -> str`, `acs_mapping_io.safe_path(file: Path) -> None`, and `acs_mapping_inputs._read_json(file: Path) -> dict` and `require_detached(file: Path, expected_sha256: str) -> None`. Use `PRODUCTS`, `MEASURES`, `STAT_KEY_COLUMNS`, `SUPPORT_SCHEMA`, and `SCHEMA_VERSION` from `src/embedding_data/acs_target_contract.py` and `TARGET_SCHEMA` from `src/embedding_data/target_contract.py`.
- Produce `open_bundle(data_dir: Path, run_id: str, outputs_sha256: str) -> Bundle`. The `Bundle` fields are `directory: Path`, `run_id: str`, `outputs_sha256: str`, `files: dict[str, dict]` containing the four inventory records, `target_rows: dict[str, int]` from the report keyed by product ID, and `file_stats: dict[str, os.stat_result]` covering the inventory and four members. Raise `Refused(ValueError)` with a short fixed reason.
- Produce `iter_partitions(bundle: Bundle, *, row_budget: int = 500_000) -> Iterator[tuple[pl.DataFrame, pl.DataFrame]]`. Each pair contains projected support and targets for a disjoint range of complete `(view, family, unit_a_type, unit_a)` keys. Attach the target view from the table name. Keep allocated support partitions even when the targets frame is empty.
- Produce `recheck_bundle(bundle: Bundle) -> None` to confirm the selected file identities after scanning.

- [x] **Step 1: Write the failing input tests**

Load the script from its path as in `tests/test_measure_acs_wage_minimum_earners.py`. Define `publish_bundle(root: Path, *, support=(), observed=(), canonical=()) -> tuple[Path, str]` in the new test file. It returns the run directory and its external pin. Use `RUN_ID = 'fixture_acs_stage9'` and write typed Parquets from the frozen schemas, including when empty. In the report, set `run_id = RUN_ID` and `schema_version = SCHEMA_VERSION`, and write `{'product': <JSON-normalized Product>, 'target_rows': <count>}` in `products` for all 50 products. Derive `target_rows` from defined pooled cells in the fixture support. Write the three Parquet metadata records under table stems in `report['tables']` and use `target_io.inventory(directory, names)` to pin the four inputs. Refresh the inventory of an intentionally malformed member when testing its parsed contents. Leave its entry stale when testing authentication. The `case` arguments below represent each fixture's root and pin after mutation.

```python
def test_detached_pin_precedes_inventory_parse(script, tmp_path):
    directory, _ = publish_bundle(tmp_path)
    (directory / 'outputs.json').write_text('{', encoding='utf-8')
    with pytest.raises(script.Refused, match='pin'):
        script.open_bundle(tmp_path, RUN_ID, '0' * 64)
```

For the following mutation cases, use the same public `open_bundle` call and assertions. Use fixed names from the member list in tests that identify a file.

```python
def test_member_authentication_precedes_content_reads(script, case):
    # Pin malformed report bytes correctly, then alter one Parquet member without re-pinning.
    with pytest.raises(script.Refused, match='member_identity'):
        script.open_bundle(case.root, RUN_ID, case.pin)

def test_report_identity_and_roster(script, case):
    # Repin each case: wrong run ID, missing or repeated product, wrong years,
    # bool pool_divisor, or bool target_rows.
    with pytest.raises(script.Refused, match='report_identity'):
        script.open_bundle(case.root, RUN_ID, case.pin)

def test_projected_input_schema(script, case):
    # Repin each case: missing support n_unweighted, support count retyped, target se retyped.
    with pytest.raises(script.Refused, match='schema'):
        script.open_bundle(case.root, RUN_ID, case.pin)

def test_input_identity_recheck(script, tmp_path):
    directory, pin = publish_bundle(tmp_path)
    bundle = script.open_bundle(tmp_path, RUN_ID, pin)
    with (directory / 'report.json').open('a', encoding='utf-8') as report:
        report.write('\n')
    with pytest.raises(script.Refused, match='member_identity'):
        script.recheck_bundle(bundle)
```

```python
def test_member_identity(script, case):
    # Each of the four members, with a same-size byte change, a size change, or an absent file.
    with pytest.raises(script.Refused, match='member_identity'):
        script.open_bundle(case.root, RUN_ID, case.pin)

def test_partition_ranges_include_either_side(script, bundle):
    # Observed group A is support-only, B is target-only, and C has support and targets.
    partitions = list(script.iter_partitions(bundle, row_budget=1))
    assert [(support.height, targets.height) for support, targets in partitions] == [
        (1, 0), (0, 1), (2, 1),
    ]
    assert all(set(targets['view']) <= {'observed'} for _, targets in partitions)
```

- [x] **Step 2: Run the input tests to verify red**

Run `uv run --offline --locked pytest tests/test_measure_acs_headline_minimum_count.py -v`. Expect failure because the script is missing.

- [x] **Step 3: Implement `open_bundle` and `recheck_bundle`**

Validate run IDs with `[A-Za-z0-9][A-Za-z0-9_-]*` and pins with `[0-9a-f]{64}`. Check paths for traversal and symlinks. Check the `outputs.json` pin before parsing. Require regular files, nonnegative integer sizes and lowercase hex digests for the four literal members. Authenticate all four sizes and SHA-256s before reading the report or Parquet footers. Extra inventory entries are allowed. Check the report's `run_id`, `schema_version`, and all product identities against `PRODUCTS` using canonical JSON comparison of each definition. Retain empty products, and reject duplicate IDs or a `target_rows` value other than a nonnegative integer. Match the three Parquet footers to the frozen ordered schemas. Require each consumed table's `rows` to agree between the report and inventory. Use fixed refusal reasons `pin`, `inventory`, `member_identity`, `report_identity`, and `schema`. Use the device, inode, size, and nanosecond change and modification times from `file_stats` to refuse changes during the read, before emitting JSON.

- [x] **Step 4: Implement `iter_partitions`**

For support, project `STAT_KEY_COLUMNS` plus `product_id`, `component_year`, `record_kind`, `pool_divisor`, `n_unweighted`, `point_status`, `se_status`, and `flags`. For targets, project `STAT_KEY_COLUMNS` without `view`, plus `n_unweighted`, `value`, `se`, `se_method`, and `flags`, then attach the view. Use `scan_parquet` with statistics enabled. Build a streaming row-count census over the partition keys from each scan. Reconcile totals with the authenticated table row counts. Refuse null or blank partition keys. Combine the small censuses, process one `(view, family, unit_a_type)` at a time, and pack sorted `unit_a` keys into nonoverlapping ranges using the combined row counts. A group larger than the budget occupies its own range. Apply the equality and inclusive range predicates to the lazy scans before collecting one range. Use a typed empty targets frame for allocated views. Keep only the census and the current range in memory. This uses r5's leading sort keys for pruning without depending on physical input order.

- [x] **Step 5: Run the input tests to verify green**

Run `uv run --offline --locked pytest tests/test_measure_acs_headline_minimum_count.py -v`. Expect all input tests to pass.

- [x] **Step 6: Commit the reader and its tests**

After the host check, run `git add scripts/measure_acs_headline_minimum_count.py tests/test_measure_acs_headline_minimum_count.py` and `git commit -m 'feat: authenticate inputs to the ACS count measurement'`. Expect the commit hooks to pass.

### Task 2: Measure precision, count floors, and coverage

**Files:** Modify `scripts/measure_acs_headline_minimum_count.py` and `tests/test_measure_acs_headline_minimum_count.py`.

**Interfaces:**

- Consume `open_bundle`, `iter_partitions`, `recheck_bundle`, and `Refused` from Task 1. Use the Stage 9 support key `AUXILIARY_KEYS['target_support']` and the declared registry for validation.
- Produce `measure(data_dir: Path, run_id: str, outputs_sha256: str) -> dict` and `main(argv: list[str] | None = None) -> int`. The CLI requires `--data-dir`, `--run`, and `--outputs-sha256`. Print one sorted JSON line on exit 0 (all four family proposals) or exit 1 (a valid measurement with at least one family without a proposal). A refusal exits 2 with empty stdout and the single stderr line `ACS headline minimum count refused (<reason>)` for input or measurement errors.

**Aggregate JSON contract**

- Top level `schema_version = 'acs-headline-minimum-count-v1'`, `status` (`proposed` or `no_minimum`), `inputs`, `rule`, `products`, and `families`. `inputs` has `run_id`, `outputs_sha256`, and `files` keyed by filename with `size` and `sha256`. `rule` is `{'max_relative_se': 0.30, 'min_rows_per_stratum': 50, 'pass_numerator': 9, 'pass_denominator': 10}`.
- `products[product_id]` has the JSON-normalized `Product` fields and `measures[measure]`. Each measure has `pooled_defined` (`rows`, `n_unweighted_sum`, `n_min`, `n_max`, `base_bins`), `annual_components` (one row per declared year, with `component_year`, `rows`, `n_unweighted_sum`, `zero_person_rows`), `denominator_status` (one count of `rows` per `component_year`, including 0), and `pooled_undefined_cells` (row counts keyed by `no_positive_cell_mass` and `nonpositive_denominator`). Each base bin has inclusive `lower`, exclusive `upper_exclusive`, `rows`, and `n_unweighted_sum`. Include empty base bins through the stratum's observed maximum. An empty distribution has zero totals, null min and max, and an empty bin list.
- `families[family]` has `status` (`proposed`, `insufficient_support`, or `highest_band_fails`), `proposed_minimum` (integer or null), `merged_bands` (each with `lower`, `upper_exclusive`, and boolean `band_passes`), and `strata[product_id][measure]`. Each stratum has `base_precision`, `merged_precision`, and `coverage`. Precision entries have `lower`, `upper_exclusive`, `rows`, `precision_passes`, `undefined_se`, `zero_se`, `rse_above_limit`, and `pass_share` (null if empty). Base precision arrays span the family maximum and include empty bins for each declared stratum. The highest merged band uses `upper_exclusive = null`. With no complete band the merged arrays are empty.
- `coverage` is null for a family without a proposal. Otherwise it has `cells`, `unweighted_support`, and `denominator_groups`, each with `published`, `retained`, and `retained_share` (null for zero published), plus `count_pass_precision_fail` and `count_fail_precision_pass`.
- Counts and bounds are integers. Sort JSON keys and ascending band and year arrays, use `allow_nan=False`, and terminate with one newline. The result contains aggregate fields only. The finding records adoption and measured cost.

- [x] **Step 1: Write the failing measurement tests**

Build rows for tests with a declared `Product`, matching statistic key and count, and `se_method = 'replicate'` for defined SE or `'none'` for null SE. Generate distinct typed `unit_b` keys per cell, with annual component rows using the declared years. Mark support and targets `size_gate_pending`. For the golden band cases use all 8 strict staffing strata unless the test calls for a missing stratum. Use a second universe or measure sharing the same group key to check separate coverage totals.

```python
def test_support_distributions_keep_diagnostic_grains(result, native_id, migration_id, allocated_id):
    # Native defined count 3 split as 0 + 3, a pooled undefined cell and its components,
    # and a pooled denominator-status record. Migration has count 4 in 2024 only.
    native = result['products'][native_id]['measures']['forward_share']
    assert native['pooled_defined'] == {
        'rows': 1, 'n_unweighted_sum': 3, 'n_min': 3, 'n_max': 3,
        'base_bins': [
            {'lower': 1, 'upper_exclusive': 2, 'rows': 0, 'n_unweighted_sum': 0},
            {'lower': 2, 'upper_exclusive': 4, 'rows': 1, 'n_unweighted_sum': 3},
        ],
    }
    assert native['annual_components'][0]['zero_person_rows'] == 1
    assert native['denominator_status'][0] == {'component_year': 0, 'rows': 1}
    assert native['pooled_undefined_cells']['nonpositive_denominator'] == 1
    migration = result['products'][migration_id]['measures']['forward_share']
    assert migration['annual_components'] == [
        {'component_year': 2024, 'rows': 1, 'n_unweighted_sum': 4, 'zero_person_rows': 0},
    ]
    assert result['products'][allocated_id]['measures']['forward_share']['pooled_defined']['rows'] == 1
    assert allocated_id not in result['families']['area_mix']['strata']
    assert len(result['products']) == 50
```

In that fixture use a positive 2023 support count on the pooled-undefined cell so the 2023 zero-person tally isolates the defined cell. Add a sensitivity product with a matching count distribution and assert it is absent from the calibration strata. Verify the family maps have 4, 8, 2, and 2 products respectively and that each product carries both measures.

```python
def test_calibration_key_refusals(command_result):
    # Cases: support-only and target-only keys in otherwise absent groups, duplicated
    # support key, duplicated target with a different se_method, and mismatched unit_b.
    assert command_result.returncode == 2
    assert command_result.stdout == ''
    assert '(calibration_key)' in command_result.stderr

def test_empty_declared_strata_block_a_minimum(result, empty_product_id):
    # Three staffing products have 50 precision passes per measure. The fourth is empty.
    family = result['families']['staffing_pattern']
    assert family['status'] == 'insufficient_support'
    assert family['proposed_minimum'] is None
    for stratum in family['strata'][empty_product_id].values():
        assert stratum['base_precision'][0]['rows'] == 0
        assert stratum['merged_precision'] == []
        assert stratum['coverage'] is None

def test_sparse_tail_can_remove_the_minimum(result, product_id):
    # Rows/passes in every staffing stratum: n=1 has 50/50, n=2 has 50/45, n=4 has 5/0.
    family = result['families']['staffing_pattern']
    assert family['status'] == 'highest_band_fails'
    assert family['proposed_minimum'] is None
    assert family['merged_bands'] == [
        {'lower': 1, 'upper_exclusive': 2, 'band_passes': True},
        {'lower': 2, 'upper_exclusive': None, 'band_passes': False},
    ]
    band = family['strata'][product_id]['forward_share']['merged_precision'][-1]
    assert (band['rows'], band['precision_passes']) == (55, 45)
```

Add `test_invalid_measurement_inputs` through the CLI. Assert exit 2 and empty stdout for each mutation with an authentic inventory. Cases are a wrong all-product `target_rows` total in a diagnostic-only product (`report_count`), conflicting support product metadata or component year, missing `size_gate_pending` on a zero-person component, or zero count in a defined pooled cell (`support_consistency`), a target count changed without changing support (`calibration_count`), a valid null target SE disagreeing with defined support SE (`calibration_se`), and nonpositive or nonfinite point, negative or nonfinite SE, or invalid `se_method`/SE-null pairing (`target_fields`). For duplicate strict pooled support, surface `calibration_key` when detecting the duplicate in the support check or the join. Use a correctly regenerated fixture report for key and field mutations that change the pooled count.

```python
def test_coverage_counts_typed_groups_once_per_stratum(result, product_id):
    # In one strict staffing stratum n=1 has 44/50 passes and n=2 has 45/50.
    # Group A supplies 49 n=1 rows and all 50 n=2 rows. Group B supplies one n=1 row.
    # Other staffing strata have 50/50 passes in both bins.
    family = result['families']['staffing_pattern']
    assert family['proposed_minimum'] == 2
    strata = family['strata'][product_id]
    assert strata['annual_average_total']['coverage'] == {
        'cells': {'published': 100, 'retained': 50, 'retained_share': 0.5},
        'unweighted_support': {'published': 150, 'retained': 100, 'retained_share': 2 / 3},
        'denominator_groups': {'published': 2, 'retained': 1, 'retained_share': 0.5},
        'count_pass_precision_fail': 5,
        'count_fail_precision_pass': 44,
    }
    # The other measure has every cell in group A and still retains its own group.
    assert strata['forward_share']['coverage']['denominator_groups'] == {
        'published': 1, 'retained': 1, 'retained_share': 1.0,
    }
```

```python
def test_precision_boundaries_and_failure_reasons(result, product_id):
    # Strict staffing totals have value=100.0, counts=(1, 2, 3, 4), and
    # SEs=(30.0, math.nextafter(30.0, math.inf), 0.0, None).
    strata = result['families']['staffing_pattern']['strata'][product_id]
    bins = strata['annual_average_total']['base_precision']
    fields = (
        'lower', 'upper_exclusive', 'rows', 'precision_passes',
        'undefined_se', 'zero_se', 'rse_above_limit',
    )
    assert [tuple(band[name] for name in fields) for band in bins] == [
        (1, 2, 1, 1, 0, 0, 0), (2, 4, 2, 0, 0, 1, 1), (4, 8, 1, 0, 1, 0, 0),
    ]
    # The count-1 share is 1.0 with SE 0.0.
    assert strata['forward_share']['base_precision'][0]['zero_se'] == 1

def test_band_construction_and_passing_suffix(result):
    # Rows/passes per staffing stratum at n=1, 2, 4, 8, 16:
    # 25/25, 25/25, 50/44, 50/50, 5/5.
    family = result['families']['staffing_pattern']
    assert family['merged_bands'] == [
        {'lower': 1, 'upper_exclusive': 4, 'band_passes': True},
        {'lower': 4, 'upper_exclusive': 8, 'band_passes': False},
        {'lower': 8, 'upper_exclusive': None, 'band_passes': True},
    ]
    assert family['proposed_minimum'] == 8

def test_all_passing_families_propose_one(command_result):
    # Use 50 passing count-1 cells per eligible stratum of all four families.
    assert command_result.returncode == 0
    families = json.loads(command_result.stdout)['families']
    assert [family['proposed_minimum'] for family in families.values()] == [1, 1, 1, 1]
    for family in families.values():
        for product in family['strata'].values():
            for stratum in product.values():
                for field in ('cells', 'unweighted_support', 'denominator_groups'):
                    assert stratum['coverage'][field]['retained_share'] == 1.0
```

Assert exit 1 and parse the JSON for the insufficient-support and failing-top cases. In `test_deterministic_offline_aggregate_output`, run the CLI twice on one fixture with different `POLARS_MAX_THREADS` and `PYTHONHASHSEED` values. Assert `first.stdout == second.stdout` and `first.returncode == second.returncode`. Publish a second fixture with reversed row order and compare decoded outputs with `inputs` removed. Assert output contains the contracted JSON fields and no fixture endpoint identifiers or cell `value`/`se` fields. Assert input bytes and directory membership are unchanged. Run `measure` under `forbid_external_access` from `tests/acs_mapping_fixtures.py` and assert it succeeds.

- [x] **Step 2: Run the measurement tests to verify red**

Run `uv run --offline --locked pytest tests/test_measure_acs_headline_minimum_count.py -v`. Expect the input tests to pass and the new tests to fail on the missing measurement and CLI.

- [x] **Step 3: Implement `measure` and `main`**

Within each partition, check support natural-key uniqueness, the declared product metadata (`source`, `family`, `view`, `sample_set`, `vintage`, `universe`, and `pool_divisor`), component years (0 or declared), measures, required keys and counts, and `size_gate_pending`. Use the status domains and relationships in `acs_target_contract._validate_support`. Cell endpoints are present, and a `denominator_status` row has null `unit_b_type` and `unit_b`, measure `forward_share`, zero contributor count, `nonpositive_denominator`, and `undefined_point`. A defined pooled cell needs positive count. Annual cell statuses describe the pooled statistic, so a zero annual count can accompany `point_status = defined`. Accumulate the diagnostics and the defined pooled row counts across all products. Require exact agreement with every product's `target_rows` before serializing.

Resolve target product scope from declared metadata using the view assigned in Task 1 and `universe = base_universe + ':' + evidence_policy`. Reject unknown target metadata. Join strict targets to strict defined pooled cells on `STAT_KEY_COLUMNS` with full join, `validate='1:1'`, and presence markers on both sides. Use `product_id` from support. Require equal `n_unweighted` and equal SE availability. Defined target SE is finite, at least zero, with `se_method = 'replicate'`. An undefined target SE is null with `se_method = 'none'`, and its defined-point support has `se_status = 'undefined_replicates'`. Require finite positive target values and `size_gate_pending`. Compute the ratio on the joined published `value` and `se` without rounding. Count mutually exclusive precision classes.

Use `63 - n_unweighted.bitwise_leading_zeros()` on positive UInt64 counts for the base-bin index. Use the published target count for the calibration and coverage tallies. Aggregate cell counts, integer support sums (Int128 accumulator), and precision classes by `(product_id, measure, bin)` in Polars. For coverage, group by `(product_id, measure, unit_a_type, unit_a)` inside the partition, take the largest published count, and accumulate a histogram of those maxima in the same bins. Reduce each partition immediately to histograms and diagnostic tallies. Use the union of declared strata and the family maximum over strict strata to fill zero bins and perform the spec's left-to-right merging, including the final merge back. Apply the exact integer pass test separately for each stratum and take the lower bound of the passing suffix. For coverage, sum the cell and group-maximum bins at or above that bound. Use precision failures there and precision passes below it for the two disagreement counts.

Call `recheck_bundle` before returning the aggregate JSON object. Translate expected file, JSON, and Polars read failures to a fixed refusal without row identifiers or values. Use `json.dumps(result, sort_keys=True, allow_nan=False)` and drive the exit code from `result['status']`.

- [x] **Step 4: Verify green and check the locked regression suite**

Run `uv run --offline --locked pytest tests/test_measure_acs_headline_minimum_count.py -v`, `uv run --offline --locked ruff check scripts/measure_acs_headline_minimum_count.py tests/test_measure_acs_headline_minimum_count.py`, and `uv lock --check`. After the host check, run `uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files`. Expect all tests and lint checks to pass and the lockfile check to exit 0.

- [x] **Step 5: Commit the complete rule before full-data measurement**

> Deviation: The clean timed run used local rule commit `90e7444`. The published commit `fed87e7` contains the same script and test bytes. [Measured rule identity](../../naics-evaluation-data-stage-28-findings.md#2-rule-and-constants)

After the host check, run `git add scripts/measure_acs_headline_minimum_count.py tests/test_measure_acs_headline_minimum_count.py` and `git commit -m 'feat: calibrate ACS headline minimum counts against published SEs'`. Record `git rev-parse HEAD` as the rule commit for Task 3. Expect the commit hooks to pass.

### Task 3: Measure r5 and record the V9 decision

**Files:** Record the decisions in [the Stage 28 finding](../../naics-evaluation-data-stage-28-findings.md#1-decision) and link it from R7.3 and V9 in `specs/embedding-evaluation-data-spec.md`. Stamp the roadmap entry and retire artifacts only through the completion protocol.

**Interfaces:** Steps 1–3 document the original count measurement using the committed Task 2 CLI and JSON. Steps 4–6 use that evidence and the measured results of any separately authorized follow-up to record the owner's disposition for each scope.

- [x] **Step 1: Verify the measurement checkout**

Use the committed rule checkout and locked environment. Run `git status --short` and verify that the approved rule, script, and tests are committed and match the checkout that will run. Check all 66 r5 source pins against the selected build commit with the current explicit software list.

```bash
uv run --offline --locked python -c 'import subprocess; from embedding_data.acs_target_inputs import SOFTWARE_FILES; subprocess.run(["git", "diff", "--exit-code", "b42a8de", "--", *SOFTWARE_FILES], check=True)'
```

Expect exit 0 and empty output. This compares the frozen files without rebuilding upstream tables.

- [x] **Step 2: Time the full offline run**

After the host check, create a new private temporary directory outside the data root and worktree. Capture stdout and stderr separately, and retain the actual exit code.

```bash
stage28_receipt_dir=$(mktemp -d "${TMPDIR:-/tmp}/acs-headline-stage28.XXXXXXXX")
stage28_run_status=0
/usr/bin/time -l uv run --offline --locked python scripts/measure_acs_headline_minimum_count.py \
  --data-dir /Users/lowell/Projects/embedding-data/data \
  --run stage9_acs_targets_20261126_r5 \
  --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26 \
  > "$stage28_receipt_dir/measurement.json" 2> "$stage28_receipt_dir/time.txt" \
  || stage28_run_status=$?
printf '%s\n' "$stage28_run_status" > "$stage28_receipt_dir/exit-status.txt"
```

Exit 0 or 1 must produce one parseable aggregate record. On exit 2 or a resource failure, keep the receipt and investigate the refusal. A correction to the implementation of the approved rule needs a new recorded rule commit and a fresh timed run. Any rule change requires the owner's decision. Record deviations in the finding.

- [x] **Step 3: Check the measurement and prepare the finding**

Use the structure of `specs/findings/v9-ita-naics-minimum-counts.md`. Check the 50 product totals against the published Stage 9 totals, and check that the 32 calibration strata agree with the roster. Verify that base-bin totals add to the published cells and support totals, that precision classes add to the band counts, and that the reported proposals reproduce the passing suffix. Verify coverage shares against their integer numerators and denominators. Record these results in the finding with the following sections.

1. **Decision** with each family, its proposed and adopted minimum or specific no-minimum reason, the adoption date when known, `n_unweighted` as the count field, and the eligible product IDs, measures, universes, views, and periods.
2. **Rule and constants** with the approved comparison and grouping rule, the rule commit, the use of original denominators, and the allocation, uncertainty, and leakage limits.
3. **Inputs** with the selected run, directory, detached pin, and each member's size and SHA-256. Cite the r5 finding and Stage 26 sampled reconciliation.
4. **Run** with the exact command, run date, result SHA-256 (`shasum -a 256 "$stage28_receipt_dir/measurement.json"`), wall seconds, maximum resident set size in bytes, and any deviations. Take the resource figures from `time.txt` including authentication.
5. **Distributions and coverage** with the all-product base bins, pooled support totals and bounds, annual components and zero-person counts, denominator diagnostics, strict base and merged precision curves, and each proposed floor's retained cells, support, and denominator groups, their shares, and both discordance counts. Use aggregate Markdown tables in the finding. Explain that a retained group can contain cells below the floor, a retained cell can fail the RSE criterion, and the SE is conditional on product construction. Keep overlapping views, universes, and measures separate.

- [x] **Step 4: Record the owner's headline decisions by scope**

> Deviation: The original count rule supported no staffing or area-mix floor. The owner amended the exit to accept measured direct screens and explicit headline deferrals, then decided the six measured products after [Plan 29](29-acs-headline-eligibility.md). The staffing and workplace decisions appear in the handoff below.

Carry forward the commuting minimum of 32 for the strict observed 2023–2024 products, both worker universes and both measures. The owner deferred nationwide migration headline use. Its adopted screen covers only the restricted secondary panel of strict observed 2024 domestic flows, both universes and measures. [Stage 28 decisions](../../naics-evaluation-data-stage-28-findings.md#1-decision) · [Secondary-panel decision](../../findings/acs-migration-secondary-panel.md#owner-decision)

After the separately authorized measurement, present coverage for each of the two staffing and four workplace area-mix products. The owner may adopt a passing product's screened shares or defer the product. Seek explicit deferral for each product that misses the coverage requirement. Identify scopes outside the follow-up as unmeasured by that screen and propose continued headline deferral. [Follow-up scope, screen and coverage](../../completed/acs-headline-eligibility.md)

Record each decision with its products, measures, universes, views and periods. Give the reason and evidence for each deferral and identify restricted secondary uses separately. Record a null count minimum for a direct screen or deferral. Preserve the original count proposals, disagreements and reasons. Label measured coverage for each tested rule with its scope and adoption status.

- [x] **Step 5: Verify and commit the decision record**

Run `git diff --check`. Confirm that the finding matches the aggregate receipts and resource logs, including observed count distributions, wall time and peak memory. Check that R7.3 and V9 link to the finding and identify adopted, deferred and secondary scopes accurately. After the host check, commit the finding and any R7.3/V9 edits. Expect the commit hooks to pass. Measured results may be committed while owner decisions are pending.

- [x] **Step 6: Complete Stage 28 after all four families have owner-approved dispositions**

Apply the roadmap exit once the committed finding records owner-approved dispositions for all four families and R7.3 and V9 link to it. Each named scope requires an adopted count minimum with measured coverage, an adopted direct precision screen with measured coverage, or an explicit headline deferral with its reason and evidence. Until then, Stage 28 stays open. [Stage 28 exit](../../naics-evaluation-data-roadmap.md#stage-28)

Run the writing-plans Plan Completion Protocol. In `## Handoff to later stages`, give O20 the r5 run and pin, the finding, the scope and measured coverage of each adopted rule, any deferrals and restricted secondary uses, and applicable deviation and deferred-item references. Stamp Stage 28 through the completion protocol and end with the roadmap resume handoff.

O20 must justify the retained breadth for its chosen use. Scoring requires its own approved O20 section, authenticated evidence and the role permitted by R8.4. A deferred headline scope stays unscored. AM4 bars ACS workplace area mix from judging an embedding trained on ITA area mix. [Protocol prerequisite](../../evaluation-protocol.md#rules-for-every-family) · [ITA area-mix conditions](../../evaluation-protocol.md#conditions-this-repository-keeps-3)

## Handoff to later stages

- **O20, ACS evaluation protocol.** Use the owner-approved V9 decisions for Stage 9 run `stage9_acs_targets_20261126_r5`, detached `outputs.json` SHA-256 `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`. The finding identifies the four authenticated members, the full product IDs, the count distributions and the measured costs. Keep the published denominators and `size_gate_pending` flags. [Stage 28 finding](../../naics-evaluation-data-stage-28-findings.md#1-decision) · [Input pins](../../naics-evaluation-data-stage-28-findings.md#3-inputs)

  The owner adopted five direct screens for pooled 2023–2024 `forward_share` in strict `civilian_employed`. Each retained share is defined and positive, has `n_unweighted ≥ 1`, and has a positive replicate SE with `se / value ≤ 0.30` at stored precision. The adoption criterion required at least 90% of all published groups to have one qualifying alternative. Each fraction below uses all published groups in that product, including groups with zero qualifying alternatives. A staffing group is an industry. A workplace group is a workplace PUMA. [Approved screen and group definition](../../completed/acs-headline-eligibility.md#cell-precision-and-group-coverage) · [Coverage by product](../../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage)

  | Product (ID prefix) | Headline disposition | Groups with ≥1 | Groups with ≥2 |
  | --- | --- | ---: | ---: |
  | Staffing, observed `52407c90` | Adopt screened shares | 257/257 | 255/257 |
  | Staffing, supported canonical `8e01bf27` | Adopt screened shares | 5/5 | 5/5 |
  | Workplace industry, observed `62dc8d65` | Adopt screened shares | 1,004/1,004 | 1,004/1,004 |
  | Workplace industry, supported canonical `b5e02fb1` | Defer headline use (56.08% with ≥1) | 563/1,004 | 71/1,004 |
  | Workplace occupation, observed `ae8af693` | Adopt screened shares | 997/1,004 | 971/1,004 |
  | Workplace occupation, supported canonical `03c4e852` | Adopt screened shares | 934/1,004 | 839/1,004 |

  Supported-canonical staffing covers only its five published industries. Each canonical product uses the workers assigned to supported leaves and its own original denominators. Keep omitted shares missing. The owner deferred headline use of staffing and workplace annual totals, either measure for private wage-and-salary workers, sensitivity products and population-allocated workplace views. Those scopes lack direct-screen coverage. The count minimum is null for a direct screen or a headline deferral. [Owner dispositions and full roster](../../naics-evaluation-data-stage-28-findings.md#1-decision)

  Commuting uses `n_unweighted ≥ 32` on strict observed 2023–2024 estimates for `civilian_employed` and `private_wage_salary`, for `annual_average_total` and `forward_share`. All 2,462 groups in each stratum retain a cell, along with 90.83–92.70% of support. The owner deferred nationwide migration headline use. The direct screen applies only to strict observed 2024 domestic migration in the restricted secondary panel, for those same universes and measures. Of 1,004 origins, it retains totals and shares in 718 and 897 civilian-employed origins respectively, and 556 and 820 private-worker origins. Interpret only retained flows within those origins. [Count-floor coverage](../../naics-evaluation-data-stage-28-findings.md#55-coverage-at-a-floor-of-32) · [Migration panel coverage](../../findings/acs-migration-secondary-panel.md#measured-coverage)

  O20 owns the scoring assignment and must justify the retained breadth for each comparison using the product histogram. A group with one retained share cannot supply a comparison of two alternatives. Replicate SEs describe sampling uncertainty conditional on construction. Classification uncertainty, allocation uncertainty and the precision of a difference need separate evidence. Coverage satisfies only the eligibility prerequisite. Scoring requires authenticated evidence, its own approved O20 section and the role permitted by R8.4. Deferred headline scopes stay unscored. R8.4 bars use in training, curriculum construction, hard-negative mining and model selection for the embedder evaluated. AM4 bars ACS workplace area mix from judging an embedding trained on ITA area mix. [Histograms](../../findings/stage-28-acs-headline-eligibility-result.json) · [Protocol prerequisite](../../evaluation-protocol.md#rules-for-every-family) · [AM4](../../evaluation-protocol.md#conditions-this-repository-keeps-3)

  Stage 26 supplies sampled independent reconciliation. Stage 9 full replay and `compare-runs` remain in the existing backlog → item: 24-acs-targets-first-build — 2026-11-28. [Stage 26 finding](../../findings/stage-26-acs-targets-sampled-reconciliation.md) · [Existing replay item](../../deferred_items.md#24-acs-targets-first-build--2026-11-28)
