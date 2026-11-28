# ACS targets: sampled independent reconciliation of r5 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.

> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 26

**Goal:** A committed script, `scripts/reconcile_stage9_sample.py`, that recomputes a seeded sample of denominator groups from all 50 products of `stage9_acs_targets_20261126_r5` without `embedding_data` code. It compares them with r5 in both directions, checks the full group-key census, and backs a committed acceptance finding.

**Architecture:** The new script wraps the existing independent calculation (`scripts/stage9_independent_estimates.py`, `scripts/stage9_independent_io.py`) and changes neither file. It filters each product's eligible frame (from `calc._native_plans`) to the sampled `unit_a` values. Then it runs the existing in-memory `complete_components` / `allocation` / `finalize` path and compares only the sampled groups with r5 rows that it reads through row-group-pruned filters. A parent process supervises a child that does the work. The parent enforces the 16 GiB footprint stop and the 4 h wall limit, and it removes the person-level scratch copy on every exit.

**Tech Stack:** Python 3.14, Polars (lazy), Typer, `decimal`, pytest. Memory sampling reuses `phys_footprint` from `scripts/stage9_guard.py`.

**Spec:** `specs/acs-targets-sampled-reconciliation.md`

## Global Constraints

- No file in r5's recorded software list changes (66 files: `src/embedding_data/**`, `pyproject.toml`, `uv.lock`, `tests/test_acs_ct_population.py`, `tests/test_acs_source_rules.py`). No dependency is added. `tests/xdist-requirements.txt` is unchanged.
- `scripts/stage9_independent_estimates.py`, `scripts/stage9_independent_io.py`, `scripts/reconcile_stage9.py`, `scripts/reconcile_stage8.py` and `scripts/stage9_guard.py` stay unchanged. The new script loads them as siblings (the `sibling()` pattern of `reconcile_stage9.py`). The spec allows a seam, but the plan needs none: `_native_plans` already returns the re-keyed `eligible` and `baseline` frames.
- The new script imports no `embedding_data` module, directly or through a sibling. A fresh-interpreter test proves it.
- Offline: no `.env`, no credential, no HTTP client, no upstream builder. The tests keep the `guarded_external_access` counters of `tests/test_acs_targets_reconciliation.py` at zero.
- Nothing is written into r5's run directory. The script authenticates r5's pin at the start and again at the end.
- Identity values (r5 run and pin, Stage 8 run and pin, seven-field request) come from the caller. In production they come from README line 1614 and the roadmap Stage 26 Consumes, never from r5's files.
- `result.json` holds no cell value, sum, replicate, SE or count. Its only numeric fields are the counts of groups, rows and mismatches, the seed, `k`, the wall times and the maximum footprint, plus the key fields `component_year` and `replicate`. The values of each mismatch go only to `mismatch-values.json`, which stays under `data/` and is never committed or quoted.
- Seed `20261128`. `k >= 5` for every product. Target `k = 30`.
- Tolerances: the existing ones, through `reconcile_stage9._field_equal` (shares `1e-12` absolute; allocated values and SEs `1e-8` absolute plus `1e-12` relative; everything else exact).
- Limits: a stop at 16 GiB physical footprint, and 4 h (14,400 s) of wall time for each run. Budget target 2 h and 8 GiB (an estimate, which the pilot tests).
- Exit codes: 0 equal, 1 unequal, 2 refused. A refusal prints only `Stage 26 sampled reconciliation failed: <reason>; run <run_id>; path <path>` to stderr.
- Control directory: `data/derived/acs/target-controls/stage26_acs_sampled_reconciliation_<YYYYMMDD>_rN/`, new for each run. Scratch: `<control_dir>.scratch/` beside it, removed on every exit.
- Host rule before every commit, every full pytest run and every real-data command: `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` and `pgrep -fl 'embedding_data|embedding-data'`. Stop on a real hit (read it first: another session's shell wrapper can match). Run one full-data job at a time (Stage 27's runs count). Each real-data run needs the owner's go-ahead.
- Do not edit any `.py` file while a full pytest run is in progress.
- 4-space indentation and single quotes, as in `scripts/reconcile_stage9.py`. 99 columns (ruff).

## Review Focus

1. **An interrupted run leaves the person-level scratch copy.** A crash, a limit stop or Ctrl-C in the child must leave no `<control_dir>.scratch/` and must leave a `result.json` that says `refused`. Pinned in Task 5 (`test_limit_stop_removes_scratch_and_records_refusal`).
2. **A group key repeats `unit_a` under another `unit_a_type`.** The sample, the filter and the census key on the pair, never on `unit_a` alone. Pinned in Task 2 (`test_groups_key_on_type_and_unit`).
3. **A pilot that names fewer products draws other groups for the products it shares.** Each product's draw depends only on its own groups and the seed. Pinned in Task 2 (`test_draw_is_independent_of_other_products`).
4. **An occupied or symlinked control directory.** It is refused before any read of r5 or Stage 8, and nothing is written. Pinned in Task 1 (`test_existing_or_symlinked_control_dir_is_refused`).
5. **A mismatch on a group whose rows hold null keys** (`denominator_status` rows with null `unit_b`) is named in `result.json` with the null keys kept, not dropped or turned into `''`. Pinned in Task 4 (`test_mismatch_on_denominator_status_row_keeps_null_keys`).

## Decisions

None.

Defaults that the spec left to the builder, settled here for the owner's review:

- **Request file:** `specs/findings/stage-26-r5-request.json` holds the seven values of README line 1614 (Task 6).
- **Path:** the in-memory path (`complete_components`, `allocation`, `finalize`) on the subset. The disk path exists for full-data scale, and a sample does not need it.
- **Census scope:** `target_support` group keys only. The per-group comparison already covers the target tables and `replicate_estimates` in both directions.
- **Mismatch cap:** 10,000 records in each output file, with the full count always recorded.
- **Limits:** a supervising parent polls `phys_footprint(child_pid)` and the wall clock once a second. It kills the child at a limit (Task 5).
- **Fixture re-pinning:** the mutation tests change the shared fixture bundle in place under a context manager. The context manager rewrites `outputs.json`, yields the new pin and restores both byte strings in `finally`. This is the pattern of `test_genuine_before_build_freeze_independent_reconciliation_and_mutations`.

---

## File Structure

- Create `scripts/reconcile_stage9_sample.py`: identity checks, sample draw, core preparation, subset calculation, census, r5 reading, comparison, result writing, supervisor and CLI. It is one file, as `reconcile_stage9.py` is. If it passes about 900 lines, split the supervisor into `scripts/stage26_sample_supervisor.py`. The name must keep `reconcile_stage9` or `stage9_independent` for `pgrep`.
- Create `tests/test_acs_targets_sampled_reconciliation.py`: every test of this plan. A module-scoped fixture builds the V12 chain once (`run_acs_target_v12` under `pytest.MonkeyPatch.context()`, in `tmp_path_factory`).
- Modify `tests/conftest.py`: add each fixture test of at least 60 s to `SLOW_TESTS`, with a dated timing comment, in the style of the existing entries.
- Create `specs/findings/stage-26-r5-request.json`, `specs/findings/stage-26-acs-targets-sampled-reconciliation.md` and `specs/findings/stage-26-acs-targets-sampled-reconciliation-result.json` (Tasks 6 to 8).
- Modify `README.md` (a short Stage 26 section after the Stage 9 section near line 1614) and `CLAUDE.md` (one paragraph after the Stage 9 paragraph) in Task 8.

---

### Task 1: Script skeleton, identity checks and refusals

**Files:**
- Create: `scripts/reconcile_stage9_sample.py`
- Create: `tests/test_acs_targets_sampled_reconciliation.py`
- Modify: `tests/conftest.py` (`SLOW_TESTS`)

**Interfaces:**
- Consumes: `io.stage8.authenticate_bundle(directory, pin) -> dict` (returns `inputs.json`), `io.target_directory(data_dir, run_id) -> Path`, `io.MEMBERS`, `io.REQUEST_FIELDS`, `io.selected_mapping(data_dir, mapping_run, pin, request) -> (directory, inputs, upstreams, files, compatibility)`, `io.stage8.record(path) -> dict` (`sha256`, `size`).
- Produces:
  - Constants `ROOT`, `DEFAULT_SEED = 20261128`, `MIN_K = 5`, `MEMORY_LIMIT_BYTES = 16 * 2**30`, `WALL_LIMIT_SECONDS = 14_400`, `MISMATCH_CAP = 10_000`, `TABLES_COMPARED = ('target_support', 'replicate_estimates', 'targets', 'allocation_residuals')`.
  - `class Refusal(Exception)` with attributes `reason: str` and `path: Path`. Reasons: `control_dir`, `pin`, `membership`, `run_identity`, `mapping_identity`, `request_identity`, `software`, `product_mapping`, `products`, `memory_limit`, `wall_limit`, `input`.
  - `software_check(recorded: dict[str, dict], checkout_root: Path) -> list[str]`: the sorted names whose file is missing, or whose SHA-256 or size differs.
  - `identity_checks(data_dir: Path, run_id: str, outputs_sha256: str, *, mapping_run: str, mapping_outputs_sha256: str, request: dict[str, str], checkout_root: Path = ROOT) -> tuple[Path, dict, dict]`: returns `(r5_directory, r5_inputs, identity_record)`. `identity_record` has `pin`, `membership`, `run_identity`, `mapping_identity`, `request_identity` (each `'pass'`), `software_files_checked: int`, and `environment` (`python_matches: bool`, `distributions_differing: list[str]`, information only). The checks run in the spec's order (pin and membership, then mapping and request, then software), so a wrong Stage 8 pin is reported as `mapping_identity`, not as a Stage 8 authentication failure.
  - `new_control_dir(control_dir: Path) -> Path`: refuses (`control_dir`) an existing path, a symlink at any level below `data_dir`, or an existing `<control_dir>.scratch`. It creates both directories exclusively.
  - `app` (Typer) with command `reconcile RUN_ID --data-dir --control-dir --outputs-sha256 --mapping-run --mapping-outputs-sha256 --request FILE --seed (default 20261128) --random-groups K (min 5) --products ID,... (optional) --memory-limit-gib (default 16) --wall-limit-seconds (default 14400)`.
- Test module fixture: `chain` (module scope). It is a dict with `data_dir`, `mapping_run`, `mapping_pin`, `request` (a dict, from `asdict(fixture['request'])`), `run_id = 'first'`, `pin` (SHA-256 of `first/outputs.json`) and `bundle` (the path of `first`). Helper `repinned(bundle: Path, member: str, transform: Callable[[bytes], bytes]) -> ContextManager[str]` yields the new pin and restores the bytes.

- [ ] **Step 1: Write the failing tests**

```python
def test_script_imports_no_production_package_in_a_fresh_interpreter():
    # subprocess: sys.executable -c "<load scripts/reconcile_stage9_sample.py by
    # spec_from_file_location, exec it, print json.dumps(sorted(sys.modules))>"
    assert not [m for m in modules if m == 'embedding_data' or m.startswith('embedding_data.')]
    # and an AST walk of the script finds no import of embedding_data (as the existing test does)

def test_identity_checks_pass_on_the_fixture(chain):
    directory, inputs, record = sample.identity_checks(chain['data_dir'], 'first', chain['pin'],
        mapping_run=chain['mapping_run'], mapping_outputs_sha256=chain['mapping_pin'],
        request=chain['request'])
    assert record['software_files_checked'] == len(inputs['software']['files'])
    assert all(record[n] == 'pass' for n in ('pin', 'membership', 'run_identity',
                                             'mapping_identity', 'request_identity'))

@pytest.mark.parametrize('case, reason', [
    ('wrong_pin', 'pin'), ('wrong_mapping_pin', 'mapping_identity'),
    ('changed_request', 'request_identity'), ('changed_software', 'software')])
def test_identity_refusals_exit_2_before_calculation(chain, tmp_path, case, reason, cli_runner):
    # wrong_pin: '0' * 64. wrong_mapping_pin: '1' * 64.
    # changed_request: one request value changed to another 64-hex string.
    # changed_software: checkout_root is a tmp copy of the recorded files with one byte changed
    #   in one file (called through sample.identity_checks; the CLI case is the first three).
    # CLI cases: exit_code == 2, stderr is exactly
    #   f'Stage 26 sampled reconciliation failed: {reason}; run first; path {path}\n'
    # and the control directory holds no result.json (refused before calculation).

def test_existing_or_symlinked_control_dir_is_refused(chain, tmp_path):
    # an existing directory, a symlink, and an existing '<dir>.scratch' each raise
    # Refusal(reason='control_dir'); none of them creates or changes a file.
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -v`
Expected: FAIL (`scripts/reconcile_stage9_sample.py` is missing).

- [ ] **Step 3: Implement the constants, `Refusal`, `software_check`, `identity_checks`, `new_control_dir` and the CLI shell in `scripts/reconcile_stage9_sample.py`**

Load `stage9_independent_io`, `stage9_independent_estimates` and `reconcile_stage9` with the `sibling()` loader. Map `ValueError` from `authenticate_bundle` to `Refusal('pin')`. Compare the member set with `io.MEMBERS` (`membership`) and `inputs['run_id']` with `run_id` (`run_identity`). The `reconcile` command calls a `run()` stub for now. Task 5 replaces it with the supervisor.

- [ ] **Step 4: Run the tests to verify they pass, and time the module fixture**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -v --durations=0`
Expected: PASS. Add each test of at least 60 s (call plus setup) to `SLOW_TESTS` with a comment that gives the date and the measured seconds.

- [ ] **Step 5: Commit** (host rule first)

```bash
git add scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py tests/conftest.py
git commit -m "feat(scripts): add Stage 26 sampled reconciliation identity checks"
```

---

### Task 2: The seeded sample draw

**Files:**
- Modify: `scripts/reconcile_stage9_sample.py`
- Test: `tests/test_acs_targets_sampled_reconciliation.py`

**Interfaces:**
- Consumes: nothing from Task 1 except the module.
- Produces:
  - `class Group(NamedTuple)`: `unit_a_type: str`, `unit_a: str`.
  - `class SampledGroup(NamedTuple)`: `group: Group`, `roles: tuple[str, ...]` (a sorted subset of `('largest', 'random', 'smallest', 'undefined')`).
  - `group_rank(seed: int, product_id: str, group: Group) -> str`: `hashlib.sha256(f'{seed}:{product_id}:{group.unit_a_type}:{group.unit_a}'.encode()).hexdigest()`.
  - `group_summary(support: pl.LazyFrame, product_ids: Sequence[str]) -> pl.DataFrame`: one row for each `(product_id, unit_a_type, unit_a)`, with `pooled_denominator_n` (the max of `denominator_n_unweighted` over rows with `component_year == 0`) and `undefined: bool` (any row with `point_status != 'defined'` or `se_status != 'defined'`). It reads only those columns of r5's `target_support`, filtered on `product_id`.
  - `draw_sample(summary: pl.DataFrame, *, seed: int, k: int) -> dict[str, list[SampledGroup]]`: for each product, the `k` lowest ranks are `random`. Then come the largest and the smallest `pooled_denominator_n` (ties go to the lowest rank) and the lowest-ranked `undefined` group, where one exists. A group drawn twice merges its roles. A product with at most `k + 3` groups has every group, each with the roles it earns. The output is sorted by rank inside each product.

- [ ] **Step 1: Write the failing tests** (pure, on small synthetic `pl.DataFrame`s; no fixture)

```python
def test_rank_is_the_documented_sha256():
    assert sample.group_rank(20261128, 'p', sample.Group('t', 'u')) == hashlib.sha256(
        b'20261128:p:t:u').hexdigest()

def test_same_seed_same_sample_and_other_seed_differs():
    # 40 groups, k=5: draw_sample twice -> equal; seed 1 -> a different random set

def test_edge_groups_are_added_once_and_ties_break_by_rank():
    # largest/smallest/undefined each present exactly once; a group that is both random and
    # largest has roles ('largest', 'random'); two groups tied for largest -> the lower rank wins

def test_small_product_is_checked_in_full():
    # 6 groups, k=5 -> all 6 returned

def test_groups_key_on_type_and_unit():
    # ('county','X') and ('cbsa','X') are two groups with two ranks; both can be drawn

def test_draw_is_independent_of_other_products():
    # the draw for product p from a summary of {p, q} equals the draw from a summary of {p} alone

def test_k_below_minimum_is_refused():
    # k=4 -> Refusal(reason='input')
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -k "rank or seed or edge or small_product or type_and_unit or independent_of or minimum" -v`
Expected: FAIL (`AttributeError: ... has no attribute 'group_rank'`).

- [ ] **Step 3: Implement `Group`, `SampledGroup`, `group_rank`, `group_summary` and `draw_sample`**

- [ ] **Step 4: Run the tests to verify they pass**

Same command. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py
git commit -m "feat(scripts): draw the Stage 26 seeded group sample"
```

---

### Task 3: Core preparation, subset calculation and census

**Files:**
- Modify: `scripts/reconcile_stage9_sample.py`
- Test: `tests/test_acs_targets_sampled_reconciliation.py`

**Interfaces:**
- Consumes: `calc.prepare_sources(data_dir, mapping_directory, mapping_inputs, scratch) -> (core, summaries)`, where `core = (frame, original_schema, categories, source, citation)`; `calc.semantic_frame(core) -> (base, codes, usable)`; `calc._native_plans(base, core, product, nodes, codes, usable) -> (eligible, baseline, diagnostics)`; `calc.aggregate(frame) -> dict`; `calc.complete_components(annual, product) -> dict`; `calc.denominator_groups(cells, allocated=False) -> dict`; `calc.allocation(native, product, factors, counties, *, measurements=None) -> (cells, residual_rows)`; `calc.products() -> list[dict]`; `reconcile_stage9.reference_facts(data_dir, frozen, mapping) -> (nodes, counties, factors, code_dir, geo_dir)`, called with `frozen={'request': request}`. The allocated-to-observed match uses the `comparison_fields` tuple of `reconcile_stage9.calculate`.
- Produces:
  - `core_only(mapping_inputs: dict) -> dict`: a deep copy whose `sources` holds only `'acs/core'`. It refuses (`input`) when `'acs/core'` is absent.
  - `prepare_core(data_dir: Path, mapping: Path, mapping_inputs: dict, scratch: Path) -> tuple[tuple, dict]`: runs `calc.prepare_sources` on `core_only(...)`. It sinks the joined core frame once to `scratch / 'core.parquet'` and returns `core` with the frame replaced by `pl.scan_parquet(scratch / 'core.parquet')`, plus the source summary.
  - `observed_for(allocated: dict, registry: list[dict]) -> dict`: the one observed product that matches on `comparison_fields`.
  - `native_subset(base, core, product, nodes, codes, usable, groups: set[Group]) -> tuple[dict, dict, set[Group]]`: returns `(cells, coverage, census)`. `cells` and `coverage` are built as `calc.expected_native` builds them, but from `eligible` and `baseline` filtered to `(unit_a_type, unit_a)` in `groups`, and without diagnostics. `census` is the distinct `(unit_a_type, unit_a)` of the unfiltered `eligible`. Collect the census and the subset aggregate together with `pl.collect_all`, so they share one scan.
  - `origins_for(view: str, groups: set[Group], factors: dict, counties: dict) -> set[str]`: for `allocated_county`, every origin with a positive factor into a sampled county. For `allocated_msa`, every origin with a positive factor into any county whose `cbsa_type == 'metropolitan'` and whose `cbsa_id` is sampled. The origins are work PUMA unit IDs, which is the observed `unit_a`.
  - `allocated_census(observed_census: set[Group], view: str, factors: dict, counties: dict) -> set[Group]`: the destinations of every observed origin by the rule of `calc.allocation`: `('county', county_id)` for each positive factor, or `('cbsa', cbsa_id)` for a metropolitan county.
  - `allocated_subset(observed_cells: dict, product: dict, factors, counties, groups: set[Group], origins: set[str]) -> tuple[dict, list[dict]]`: calls `calc.allocation` on `observed_cells` (already limited to `origins`). It returns the cells of the sampled destinations only, and for `allocated_msa` the residual rows of `origins`.
  - `expected_rows(cells: dict, coverage: dict, product: dict) -> dict[str, list[dict]]`: `calc.finalize`, keyed `target_support`, `replicate_estimates` and `targets`.

- [ ] **Step 1: Write the failing tests** (fixture)

```python
def test_core_only_keeps_core_and_refuses_without_it(chain): ...

def test_materialized_core_equals_the_joined_frame(chain, tmp_path):
    # prepare_core(...)[0][0].collect() equals calc.prepare_sources(<core_only inputs>)[0][0].collect()
    # (same columns, order, dtypes and rows)

def test_sampled_rows_equal_the_full_independent_calculation(chain, tmp_path):
    # V1. full = reconcile_stage9.calculate(data_dir, mapping, mapping_inputs,
    #   {'request': request}, scratch)[0]
    # For every product of calc.products(), with k=5 drawn from the fixture's target_support:
    #   expected_rows(subset) for the sampled groups == full rows filtered to
    #   (product_id or (family, vintage, sample_set, universe)) and the sampled groups,
    #   compared as sorted lists of dicts with exact equality (both sides run the same code
    #   on the same persons, so no tolerance is needed)
    # and the allocated_msa residual rows of the origins equal full['allocation_residuals']
    # filtered to that product_id and those workplace_unit values.

def test_census_equals_the_full_calculation_group_keys(chain, tmp_path):
    # for every product, native_subset(...)[2] or allocated_census(...) equals the distinct
    # (unit_a_type, unit_a) of full['target_support'] for that product_id
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -k "core or sampled_rows or census" -v`
Expected: FAIL (`AttributeError: ... 'prepare_core'`).

- [ ] **Step 3: Implement `core_only`, `prepare_core`, `observed_for`, `native_subset`, `origins_for`, `allocated_census`, `allocated_subset` and `expected_rows`**

For an allocated product, run `native_subset` on its observed product with `groups` built as the observed groups of the origins: `{Group('work_migration_puma', o) for o in origins}`. Check the observed `unit_a_type` on the fixture. `calc.allocation` runs `allocation_checks`, so the per-origin conservation checks run on the subset. A raised error there fails the test.

- [ ] **Step 4: Run the tests to verify they pass, and time them**

Same command with `--durations=0`. Expected: PASS. Update `SLOW_TESTS` for tests of at least 60 s.

- [ ] **Step 5: Commit**

```bash
git add scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py tests/conftest.py
git commit -m "feat(scripts): recompute sampled ACS groups and the group census"
```

---

### Task 4: r5 reading, comparison and result files

**Files:**
- Modify: `scripts/reconcile_stage9_sample.py`
- Test: `tests/test_acs_targets_sampled_reconciliation.py`

**Interfaces:**
- Consumes: Tasks 1–3; `reconcile_stage9.KEYS`, `reconcile_stage9.TARGET_KEYS`, `reconcile_stage9._field_equal(name, field, actual_value, expected_value, expected, exact) -> bool`, `reconcile_stage9.sort_key`. Do not call `reconcile_stage9.fail`, `compare_rows` or `_compare_fact_rows`: they put values into their failure records.
- Produces:
  - `target_selector(registry: list[dict]) -> dict[str, tuple[str, dict[str, str]]]`: `product_id -> (table, {'family', 'vintage', 'sample_set', 'universe'})`. The table is `targets_<view>`, or `targets_allocated_area_mix` for both allocated views, and `universe` is `base_universe + ':' + evidence_policy`. It refuses (`product_mapping`) unless the map is one-to-one across the 50 products.
  - `read_r5_rows(directory: Path, product: dict, groups: set[Group], selector, origins: set[str] | None) -> dict[str, list[dict]]`: lazy scans filtered on `view` (support and replicates) or on the selector fields (targets), and on `unit_a_type` / `unit_a` in `groups`. For `allocated_msa`, it also reads `allocation_residuals` filtered on `product_id` and `workplace_unit` in `origins`. Keys: `target_support`, `replicate_estimates`, `targets`, `allocation_residuals`.
  - `compare_table(table: str, product_id: str, actual: list[dict], expected: list[dict], keys: Sequence[str]) -> tuple[list[dict], list[dict], int]`: returns `(mismatches, values, rows_compared)`. A mismatch is `{'table', 'product_id', 'key': {name: value for the key fields}, 'field', 'kind'}`, with `kind` one of `value`, `missing_in_r5`, `extra_in_r5`, `duplicate_key`. Its `field` is `None` unless the kind is `value`. The value record at the same index adds `r5` and `independent`. Keys are `KEYS['target_support']`, `KEYS['replicate_estimates']`, `TARGET_KEYS` (`targets`) and `KEYS['allocation_residuals']`. Equality uses `_field_equal(table_name, ...)`, passing `targets_allocated_area_mix` as the name for allocated targets.
  - `census_mismatches(product_id: str, independent: set[Group], r5: set[Group]) -> list[dict]`: `{'table': 'census', 'product_id', 'key': {'unit_a_type', 'unit_a'}, 'field': None, 'kind'}`.
  - `reconcile(data_dir: Path, run_id: str, outputs_sha256: str, control_dir: Path, scratch: Path, *, mapping_run: str, mapping_outputs_sha256: str, request: dict, seed: int, k: int, products: Sequence[str] | None = None, checkout_root: Path = ROOT) -> dict`: the child's whole job, in this order: identity checks, `io.selected_mapping`, `prepare_core`, `reference_facts`, the summary and draw, the census and comparison per product, then the final `authenticate_bundle` and `software_check`. It records the wall seconds of each phase in `phases`. It writes `result.json` and `mismatch-values.json` exclusively (`io.write_exclusive`) and returns the result. Unknown product IDs in `products` refuse (`products`). `result.json` keys: `status` (`equal` / `unequal`), `scope` (`full` when all 50 products ran, else `pilot`), `run_id`, `outputs_sha256`, `identity`, `seed`, `k`, `products` (for each product: `sampled` as a list of `{unit_a_type, unit_a, roles}`, `census_size_independent`, `census_size_r5`, `rows_compared` by table), `mismatch_count`, `mismatches` (capped at `MISMATCH_CAP`), `phases`, `wall_seconds`. The parent adds `max_footprint_bytes` in Task 5.

- [ ] **Step 1: Write the failing tests** (fixture; each mutation uses `repinned`)

```python
def test_fixture_reconciles_equal(chain, tmp_path):
    # V1 end to end: reconcile(..., k=5) -> status 'equal', mismatch_count 0, scope 'full',
    # every product has >= min(5, its group count) groups with role 'random'

@pytest.mark.parametrize('table, column, view', [
    ('targets_observed', 'value', None),          # a forward_share row: changed share
    ('replicate_estimates', 'estimate', 'observed'),  # replicate 37
    ('targets_observed', 'se', None),
    ('target_support', 'n_unweighted', 'observed'),
])
def test_mutation_is_named_by_field(chain, tmp_path, table, column, view):
    # V2. Pick the row from a group that draw_sample(k=5) draws for its product, change it
    # (share + 0.01, estimate + 0.01, se + 1, n + 1), re-pin, reconcile -> exit status unequal,
    # and result['mismatches'] contains {'table': <table or 'targets'>, 'field': column,
    # 'kind': 'value'} for that product

def test_removed_group_is_caught_by_the_census(chain, tmp_path):
    # remove every target_support row of one group of an observed product, re-pin:
    # mismatches contain {'table': 'census', 'kind': 'missing_in_r5', 'key': that group}

def test_product_mapping_must_be_one_to_one():
    # two registry entries with the same (view table, family, vintage, sample_set, universe)
    # -> Refusal('product_mapping')

def test_result_json_holds_no_value_and_values_file_holds_both(chain, tmp_path):
    # V6. Mutate cell_weight_sum_exact on a support row with n_unweighted == 1 in a drawn group
    # (assert the fixture has one). Walk result.json: every numeric leaf's path ends in one of
    # {'seed', 'k', 'mismatch_count', 'census_size_independent', 'census_size_r5',
    #  'wall_seconds', 'max_footprint_bytes', 'software_files_checked', 'component_year',
    #  'replicate'} or lies under 'rows_compared' or 'phases'; no string leaf equals either
    # side's value. mismatch-values.json holds both values for that key and field.

def test_mismatch_on_denominator_status_row_keeps_null_keys(chain, tmp_path):
    # compare_table on synthetic rows whose unit_b_type/unit_b are None: the mismatch key
    # holds None for both (json null), not '' or a dropped field
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -k "equal or mutation or removed or one_to_one or no_value or null_keys" -v`
Expected: FAIL (`AttributeError: ... 'reconcile'`).

- [ ] **Step 3: Implement `target_selector`, `read_r5_rows`, `compare_table`, `census_mismatches` and `reconcile`**

The r5 census reads only `product_id`, `unit_a_type` and `unit_a` of `target_support`, and takes the distinct pairs for each product in one pass. Drop the `view` key field from expected target rows (target tables have no `view`). Compare `allocation_residuals` only for `allocated_msa`.

- [ ] **Step 4: Run the tests to verify they pass, and time them**

Same command with `--durations=0`. Expected: PASS. Update `SLOW_TESTS`.

- [ ] **Step 5: Commit**

```bash
git add scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py tests/conftest.py
git commit -m "feat(scripts): compare sampled ACS groups with r5 without publishing values"
```

---

### Task 5: Supervisor, limits and the command

**Files:**
- Modify: `scripts/reconcile_stage9_sample.py`
- Test: `tests/test_acs_targets_sampled_reconciliation.py`

**Interfaces:**
- Consumes: `reconcile` (Task 4), `new_control_dir` (Task 1), `phys_footprint(pid: int) -> int` from the sibling-loaded `scripts/stage9_guard.py`.
- Produces:
  - `supervise(child_argv: list[str], *, control_dir: Path, scratch: Path, run_id: str, memory_limit_bytes: int, wall_limit_seconds: float, poll_seconds: float = 1.0) -> int`: starts the child with `subprocess.Popen([sys.executable, __file__, '_child', ...])`. Once a second it samples `phys_footprint(child.pid)` and the elapsed time, and keeps the maximum. At a limit it sends SIGKILL and waits. When the child exits it removes `scratch` (`shutil.rmtree`) in every case. On a limit stop or a child that exits nonzero without a `result.json`, it removes any partial child output from `control_dir` and writes `result.json` as `{'status': 'refused', 'reason': 'memory_limit' | 'wall_limit' | 'input', 'run_id', 'wall_seconds', 'max_footprint_bytes'}`. Otherwise it adds `max_footprint_bytes` to the child's `result.json` by rewriting it once. It returns 0, 1 or 2. On SIGINT and SIGTERM it kills the child and takes the same refusal path.
  - The hidden `_child` command runs `reconcile` with the same options plus `--scratch`. It maps a `Refusal` to exit 2 and the fixed diagnostic.
  - The `reconcile` command calls `new_control_dir`, then `supervise`.

- [ ] **Step 1: Write the failing tests**

```python
def test_command_exits_0_on_the_fixture_and_leaves_no_scratch(chain, tmp_path, cli_runner):
    # subprocess run of the script's reconcile command with --random-groups 5 -> returncode 0;
    # control dir holds exactly {'result.json', 'mismatch-values.json'};
    # '<control>.scratch' does not exist; result['max_footprint_bytes'] > 0

def test_limit_stop_removes_scratch_and_records_refusal(chain, tmp_path):
    # --wall-limit-seconds 1 -> returncode 2, stderr is the fixed line with 'wall_limit',
    # no '<control>.scratch', result.json == {'status': 'refused', 'reason': 'wall_limit', ...}
    # and no mismatch-values.json; the same with --memory-limit-gib 0.001 -> 'memory_limit'

def test_running_child_is_visible_to_the_host_pgrep(chain, tmp_path):
    # while the child runs, `pgrep -f 'reconcile_stage9'` lists the child pid
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -k "command_exits or limit_stop or pgrep" -v`
Expected: FAIL.

- [ ] **Step 3: Implement `supervise`, the `_child` command and the final `reconcile` command**

- [ ] **Step 4: Run the whole new test file, then lint**

Run: `uv run --locked pytest tests/test_acs_targets_sampled_reconciliation.py -v --durations=0`, then `uv run --locked ruff check scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py`
Expected: all PASS, ruff clean. Update `SLOW_TESTS`.

- [ ] **Step 5: Run the full suite** (host rule first; edit nothing while it runs, about 20 min)

Run: `uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files`
Expected: PASS (every test except the deselected `network` canary).

- [ ] **Step 6: Check r5's software list against the checkout**

Run: `uv run --offline --locked python -c "import importlib.util,json,pathlib,sys; ..."`. It loads the script, calls `software_check(json.load(open('/Users/lowell/Projects/embedding-data/data/derived/acs/targets/stage9_acs_targets_20261126_r5/inputs.json'))['software']['files'], ROOT)` and prints the list.
Expected: `[]`.

- [ ] **Step 7: Commit**

```bash
git add scripts/reconcile_stage9_sample.py tests/test_acs_targets_sampled_reconciliation.py tests/conftest.py
git commit -m "feat(scripts): supervise the Stage 26 reconciliation under memory and wall limits"
```

---

### Task 6: Pilot on r5 (owner gate)

**Files:**
- Create: `specs/findings/stage-26-r5-request.json`

**Interfaces:**
- Consumes: the `reconcile` command (Task 5).
- Produces: the pilot's `result.json` in its control directory, and the measured phase times that set `k` for Task 7.

- [ ] **Step 1: Write the request file**

The file holds exactly the seven fields, with the values that README line 1614 gives for `stage9_guard.py build stage9_acs_targets_20261126_r5`: `codes_run`, `codes_outputs_sha256`, `geography_run`, `geography_outputs_sha256`, `ipums_run`, `ipums_outputs_sha256` and `ipums_references_receipt_sha256` (`--ipums-references-sha256`). Commit it:

```bash
git add specs/findings/stage-26-r5-request.json
git commit -m "docs(specs): record the Stage 26 upstream request for r5"
```

- [ ] **Step 2: STOP. Get the owner's go-ahead for the pilot**

Ask for the go-ahead. Report both `pgrep` outputs and confirm that no Stage 27 job is running. Name the control directory `stage26_acs_sampled_reconciliation_<YYYYMMDD>_r1`. Choose two pilot products: one observed `area_mix` product and the `allocated_msa` product that matches it. Take their IDs from `calc.products()`.

- [ ] **Step 3: Run the pilot**

```bash
uv run --offline --locked python scripts/reconcile_stage9_sample.py reconcile stage9_acs_targets_20261126_r5 --data-dir /Users/lowell/Projects/embedding-data/data --control-dir /Users/lowell/Projects/embedding-data/data/derived/acs/target-controls/stage26_acs_sampled_reconciliation_<YYYYMMDD>_r1 --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26 --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --request specs/findings/stage-26-r5-request.json --seed 20261128 --random-groups 5 --products <OBSERVED_ID>,<MSA_ID>
```

Run it in the background, with the user's notification on exit. Save a `pgrep` list after it ends.
Expected: exit 0 or 1 with `scope: pilot`, or exit 2 with a fixed reason.

- [ ] **Step 4: Measure and set `k`**

From `phases`, take the fixed cost (identity, `selected_mapping`, `prepare_core`), the cost of one product scan, the cost of finalizing one group, and the cost of the r5 reads. Estimate the full run as fixed + 50 scans + 50 × (k + 3) groups, and set the largest `k` up to 30 that fits 2 h and 8 GiB.
- A mismatch: triage it now (Task 7, Step 3) before you go on.
- If `k = 5` cannot fit 4 h: STOP and report the figures to the owner (spec, Run sequence).
- Otherwise: report the measured cost and the chosen `k` to the owner. This is the go / no-go.

---

### Task 7: Full sampled run on r5 (owner gate)

**Files:** none (the outputs stay under `data/`).

**Interfaces:**
- Consumes: Task 6's `k`.
- Produces: the selected run's `result.json` and its SHA-256, and the `mismatch-values.json` SHA-256.

- [ ] **Step 1: STOP. Get the owner's go-ahead for the full run**

The go-ahead covers up to 3 reruns for reconciler defects only, each under a new control ID (`_r2`, `_r3`, ...) and within 4 h (owner decision 4). Run the host rule.

- [ ] **Step 2: Run all 50 products**

The command of Task 6, Step 3, without `--products`, with `--random-groups <k>` and a new control directory.
Expected: `scope: full`, and every product in `result.json` has at least `min(k, its group count)` groups with role `random` (V7). Exit 0 ends this task. Exit 1 goes to Step 3. Exit 2 goes back to the owner with the reason.

- [ ] **Step 3: Triage every mismatch** (spec, Run sequence)

For each mismatch, read the rule in `specs/acs-targets.md` and the two values in `mismatch-values.json` (never copy them into a committed file or a chat message). Then classify it:
1. **Reconciler defect:** the rule is clear and the new script, or how it uses the shared independent code, breaks it. Write a failing fixture test, fix it, review it, rerun the full pytest suite, and rerun Step 2 under a new control ID. This counts against the 3 reruns.
2. **r5 defect:** the rule is clear and r5 breaks it. STOP. Report it to the owner. The stage does not tick.
3. **Spec silent or ambiguous:** STOP at an owner checkpoint. Never change the reconciler to match r5 without the owner's ruling.

A fourth rerun needs a new go-ahead.

- [ ] **Step 4: Post-run checks** (V8)

Rerun the command of Task 5, Step 6 (expected `[]`). Then authenticate r5's pin once more:

```bash
uv run --offline --locked python -c "import hashlib; print(hashlib.sha256(open('/Users/lowell/Projects/embedding-data/data/derived/acs/targets/stage9_acs_targets_20261126_r5/outputs.json','rb').read()).hexdigest())"
```

Expected: `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`. Also confirm that no `*.scratch` directory remains under `data/derived/acs/target-controls/`.

---

### Task 8: Finding, result copy and documentation

**Files:**
- Create: `specs/findings/stage-26-acs-targets-sampled-reconciliation.md`
- Create: `specs/findings/stage-26-acs-targets-sampled-reconciliation-result.json` (a byte copy of the selected run's `result.json`)
- Modify: `README.md` (a Stage 26 section after the Stage 9 commands near line 1614)
- Modify: `CLAUDE.md` (one paragraph after the Stage 9 paragraph)

**Interfaces:**
- Consumes: Tasks 6 and 7 results.
- Produces: the committed acceptance evidence that the Plan Completion Protocol stamps on the roadmap.

- [ ] **Step 1: Run the one-off `SOFTWARE_FILES` check with `embedding_data` imported**

```bash
uv run --offline --locked python -c "import json; from embedding_data import acs_target_inputs as a; r=set(json.load(open('/Users/lowell/Projects/embedding-data/data/derived/acs/targets/stage9_acs_targets_20261126_r5/inputs.json'))['software']['files']); s={str(p) for p in a.SOFTWARE_FILES}; print(len(r), len(s), sorted(r ^ s))"
```

Check the type of `SOFTWARE_FILES` first, and normalize its entries to repo-relative POSIX strings if they are `Path`s.
Expected: `66 66 []`.

- [ ] **Step 2: Copy the result and record the hashes**

Copy the selected `result.json` byte for byte. Record the SHA-256 of `result.json` and of `mismatch-values.json` (the latter only as a hash).

- [ ] **Step 3: Write the finding**

Follow the spec, Design section 8, and its value rule: keys, field names, counts and triage, never a cell value. It must contain:
- the identity results;
- the Step 1 output;
- the sample design, the seed and `k`;
- the groups and rows checked for each product (a table of 50 rows);
- the census sizes and differences;
- every mismatch and its triage, with each rerun's control ID;
- the detection power. For example, if 10% of a product's groups were wrong, `k` random draws would miss them with probability 0.9^k: 0.59 at 5 and 0.04 at 30. State the chosen `k`'s figure. A defect in shared code touches all 50 products;
- the wall time, the maximum footprint and the phase times of the pilot and the run;
- both SHA-256 values;
- the statement that the classification columns come from Stage 8 (covered by Stage 8's own reconciliation), so the check is independent of Stage 9's code, not of Stage 8's;
- what is not claimed: no replay, no `compare-runs`, no scientific acceptance, no headline minimum (O29), every target still `size_gate_pending`, R8.4 unchanged.

- [ ] **Step 4: Add the README and CLAUDE.md text**

README: the exact command of Task 7, the control-directory rule, the exit codes, and a link to the finding. CLAUDE.md: one paragraph that names the script, its exit codes, the selected control ID, the `result.json` SHA-256 and the finding link. It states that the script imports no `embedding_data` and writes nothing into r5.

- [ ] **Step 5: Commit** (host rule first; docs only, so the test hooks skip)

```bash
git add specs/findings/stage-26-acs-targets-sampled-reconciliation.md specs/findings/stage-26-acs-targets-sampled-reconciliation-result.json README.md CLAUDE.md
git commit -m "docs(specs): record the Stage 26 sampled reconciliation of r5"
```

Then run the Plan Completion Protocol. Tick Stage 26 only if the full run exited 0, or if every mismatch was a reconciler defect, fixed and followed by a clean rerun (spec, Rollout). A confirmed r5 defect does not tick the stage.
