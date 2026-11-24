**Status: SHIPPED (2026-11-24)** — its tasks shipped in commits 6a30106…1a6377d, merged into main by plan 24. Plan 24 (specs/plans/24-acs-targets-first-build.md) replaces its open checkpoints.

# ACS Targets Throughput Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the repeated-scan and per-row-Python costs that stopped the third full Stage 9 attempt, without changing any published value, key order, tolerance or refusal.

**Architecture:** Five bounded changes inside existing modules: one sequential slice pass for wide-to-long conversion, one ordered pass for allocated denominator validation, a vectorized group reader for the estimator, a checked-concatenation fast path under the existing D4 consolidation exception, and one shared native binding per observed product. A final readiness task measures them on synthetic data, runs the single D2 coverage gate, and stops at an owner checkpoint. Nothing here runs production data.

**Tech Stack:** Python >=3.14, locked Polars 2.0.0, PyArrow 23 (only inside the D4 consolidation engine), pytest. No new dependency, module, marker or test configuration.

**Spec:** [specs/acs-targets.md](../acs-targets.md) and [plan 9](9-acs-targets.md) (Stage 9 stays plan 9's; this plan is a performance follow-up to its Task 10 hold). Plan 9's Global Constraints and Decisions D1–D3 remain binding; the D4–D7 execution decisions are recorded in the private ledger `.sdd/9-acs-targets/progress.md` (D4 exception at line 533).

## Global Constraints

Copied from plan 9, verbatim where quoted. Every task includes them.

- Work exclusively in `/Users/lowell/.codex/worktrees/acs-targets-design/embedding-data`, branch `codex/acs-targets-design`; explicitly set every repository command's working directory to that root. Do not write the primary checkout.
- “Production transformations are deterministic lazy Polars; small public reference tables may be eager.” PyArrow is allowed only in the consolidation engine (`merge_fragments` and its helpers), as D4 states. The estimator reader (Task 3) and validator (Task 2) use Polars only.
- Frozen upstream executing files, `scripts/reconcile_stage9.py` and the other acceptance scripts stay byte-identical. Add **no new module**: the executing-software inventory (`acs_target_inputs.SOFTWARE_FILES`) and the independent whitelist must not change. Only existing `src/embedding_data/acs_target_*.py` file contents and tests change.
- Full-data independent comparisons: “allocated masses and SEs `abs(actual - expected) <= 1e-8 + 1e-12 * abs(expected)`. Never widen these after measuring.” No tolerance, refusal message, key order, schema or published value changes.
- Owner D2 governs verification: focused tests during development; one complete coverage-enabled suite for the final tested source state (Task 6); reuse receipts only as plan 9 states.
- Build/verify/compare stay offline with explicit `--data-dir`. Planning and this plan authorize no production-data operation.
- Stage 9 stays unticked. Completion belongs to plan 9 Tasks 10–11.

## Decisions

- **D1** (owner, brief, 2026-10-21): “Do not start a fourth FIRST, REPLAY, full-data probe, or any production-data run. Those require separate, explicit approval of a concrete proposal.” Preserve Tasks 1–9, the worktree, private evidence and failed-run artifacts; keep Stage 9 and its gates open. Applied in: Global Constraints, Task 6.
- **D2** (owner, planning chat, 2026-10-22): approved the budget study, the synthetic benchmarks, and writing this plan (“Yes”). It authorizes this document only. Applied in: this plan; execution needs a further owner go-ahead.

- **D3** (owner, plan review, 2026-10-22): “Approve the plan and P1 (WIP commits with SKIP=coverage-check). Do not execute yet.” Tasks 1–5 each make one WIP commit with `SKIP=coverage-check` (every other hook runs); Task 6 runs the one complete coverage gate on the final HEAD. This is a recorded owner exception to the plan 9 D2 reuse condition and applies to this plan's task commits only. Approval does not authorize execution or any production-data operation. Applied in: Tasks 1–5 commit steps, Task 6 Step 3.

- **D8** (owner, 2026-10-23, Task 6 checkpoint): “Accept the reader result (79.3 s meets the 80 s bound) and ratify the three plan deviations.” The reader gate reads “≥1.5M rows/s (≤80 s)”. The measured result is 79.3 s over 116,761,500 rows, which is 1.47M rows/s. The owner accepted it on the 80 s bound. The rate figure was not met, and the plan's two figures disagree (116.76M rows ÷ 1.5M rows/s = 77.8 s). This entry does not record the gate as passed. Ratified deviations: (1) Task 4 pins three existing tests to the heap path, because the plan contradicted itself, and adds one fast-path test; (2) Task 2 sorts the input of one existing test in `tests/test_acs_target_tables.py`; (3) Task 3 reads the anchor from per-column scalars, rewrites three spill tests and loosens the resource bound to carry plus batch. Names and reasons: `.sdd/10-acs-targets/progress.md`, Tasks 2–4. Applied in: Tasks 2–4 and 6. It authorizes no run.
- **D9** (owner, 2026-10-23): “Approve the one-product probe as proposed: product C only, outputs under /private/tmp, read-only on the data root, 24 GiB guard, 90 min deadline, acceptance=false.” The owner later chose option B (absolute 9000 s, compute deadline 5400 s), with one launch and no retry. That launch is spent. Probe `stage9_probe_c_20261023_p1` exited 0 and met all four pass rules in `.sdd/10-acs-targets/probe-launch-authorization.md`, “Decision 2”: compute wall 44.0 min (rule ≤45); compute-phase footprint 14.90 GiB (rule ≤20); merge path `concatenate` on all 6 merges (target, support, replicate); data-root digest equal with 0 write attempts. The global peak was 17.78 GiB, in the `select_targets` phase. The probe skipped the `_input_evidence` pass and covers one product, so it cannot show memory building up across products. It authorizes nothing else. Acceptance is false. Stage 9 and Task 10 stay open. Ledger: `.sdd/9-acs-targets/progress.md` from line 619. Applied in: P2 and P4 below.
- **D10** (owner, 2026-10-23): “Approved as drafted (Decision A yes, B no, C as recommended). Build the extension in /private/tmp/stage9-probe2/ with tests first, run the synthetic dry run only, then bring me a final launch authorization. No production-data read.” This approved `.sdd/10-acs-targets/probe2-launch-proposal.md`. Units: staffing with its canonical child, commuting, migration (pooled sensitivity), and product C with its canonical, county and MSA children. Decision A (county child): included. Decision B (occupation area-mix): left out; P2 records it as a gap. Decision C (deadlines): 18,000 s absolute and 12,600 s of compute. Build result: the tooling is in `/private/tmp/stage9-probe2/`, and the probe 1 tooling is unchanged. 109 tests pass (the 60 existing cases unchanged, plus 49 new). The synthetic dry runs `dry6` and `dry7` pass. The launch command was checked offline against both parsers. `driver.py` SHA-256 is `76a2002d272fd40f647b022d433b8e805cc3e3622098966310fe724ef69fafe1`. The 12-file `SHA256SUMS` is listed in `.sdd/10-acs-targets/probe2-launch-authorization.md`. Ratified deviations (owner: “I ratify the four deviations. Do not launch yet.”): (1) `SHA256SUMS` has 12 files, not 11, because `synthetic_units_dryrun.py` was added; (2) one condition in `synthetic_dryrun.py` excludes the new `target_units` sink, and `synthetic_child.py` accepts `--unit`; (3) the legacy option pair is read at run time, and the legacy path no longer requires the child to be the county child; (4) an extra disk check named `start` runs before authentication. This entry does not authorize a launch. A launch needs a final owner “yes” on `probe2-launch-authorization.md` (D1, Task 6 Step 5). Acceptance is false. Stage 9 and Task 10 stay open. Applied in: P2 and P4 below.
- **D11** (owner, 2026-10-23 and 2026-10-27): After the walkthrough of `probe2-launch-authorization.md` the owner replied “yes”, the final launch authorization under D1 and Task 6 Step 5. The launch ran once, with no retry. Probe `stage9_probe_units_20261023_p2` failed: the guardian stopped it with SIGKILL at 24.54 GiB (limit 24 GiB) after 5,973 s, `stop_reason` `footprint_limit`, in `_sink_table_fragment` for the last table (`allocation_residuals`) of the MSA child of unit 4. Units 1–3 finished in about 6 min each, and the parent, canonical and county children of unit 4 finished. Pass rule 1 (exit 0, all units and children finished) and rule 2 (compute footprint at most 20 GiB) failed. Rule 4 (data-root digest, 0 write attempts) was not checked, because `result.json` was never written. Rule 5 (carry-over) was not computed. All 24 `merge-path` events seen were `concatenate`. Every phase except the final one stayed at or below 16.6 GiB. Diagnosis, read-only: `_sink_table_fragment` runs `frame.sort(...).sink_parquet(...)` on the concatenation of 539 already-ordered fragments (56 MiB on disk), and the partial output file was 0 bytes. Only the MSA child has non-empty residuals, so probe 1 never ran this sort. A synthetic repro (3M rows) peaked at 1.76 GiB with the sort and 0.20 GiB without it. The real row count is unmeasured. The owner then said “Approve adding Task 7 and D11 to the plan”, which approves this entry and the Task 7 text below. It authorizes no source edit, run, probe or commit; those need the separate approvals in Task 7. Acceptance is false. Stage 9 and Task 10 stay open. Evidence: `.sdd/10-acs-targets/residual-sink-fix-proposal.md`, ledger `.sdd/9-acs-targets/progress.md`. Applied in: Task 7, P2 and P4.

## Open items for plan review (owner)

- **P1 — intermediate commits.** Decided by D3 (approved). Task 6 still runs the full gate before the work is treated as tested.
- **P2 — 8 h / 24 GiB profile.** Not decided here. Task 6 produced reader, converter, validator and merge numbers. Probe 2 (D11) found a residual-sink spike that a full run would repeat for every area-mix product with an MSA child. Task 7 addresses it. Choose no profile until a probe after Task 7 reports.
- **P3 — validator semantics.** Task 2 keeps the ordered `cum_sum` check per `unit_a` (no unordered float sum), so the existing order-pinning test stays valid. It is slower than an unordered `group_by` (3.7 s measured) but linear.
- **P4 — any production-shaped probe** needs its own approval of a concrete proposal after Task 6.

## Evidence this plan rests on (private ledger, not in git)

Third attempt `stage9_acs_targets_20261021_r3` stopped at the 24 GiB guard in the replicate sink, 141 min into the first allocated-county industry product (C). Phases of C: native binding ≈10.3 min, wide-to-long 85.7 min, unexplained gap 23.6 min (matches the per-county validator), estimation 15.1 min. Synthetic benchmarks (14 cores, one thread, product-C shape, 116.6M long rows): semi-join conversion 762 s against 56 s for slices; per-county validator extrapolated ≈25 min; row-wise reader 229k rows/s against 7.8M rows/s vectorized; heap merge 4–7k rows/s against 63–84 s for checked concatenation of 76.3M rows. Synthetic values only; production conversion was 6.8× slower than the synthetic old method.

## File map

| File | Change |
| --- | --- |
| `src/embedding_data/acs_target_projection.py` | Task 1 `_sink_projection`, `_spill_projected_long`; Task 5 `_native_vectors`, `_prepare_native_vectors`, `_allocate_area_mix_spilled` |
| `src/embedding_data/acs_target_tables.py` | Task 2 `_validate_aggregate_denominators`; Task 4 `_Reader`, `_Writer`, `merge_fragments`; Task 5 `derive_tables` |
| `src/embedding_data/acs_target_estimation.py` | Task 3 `_OrderedAggregateReader` |
| `tests/test_acs_target_projection_spill.py` | Tasks 1, 5 |
| `tests/test_acs_target_validation_spill.py` | Task 2 |
| `tests/test_acs_target_estimator_spill.py` | Task 3 |
| `tests/test_acs_target_ordered_merge.py` | Task 4 |
| `src/embedding_data/acs_target_tables.py` (Task 7) | Add `_sink_ordered_table_fragment` and `_require_ordered`; send `allocation_residuals` through them in `_spill_product_outputs`. |
| `tests/test_acs_target_assembly_spill.py` (Task 7) | Add the ordered-sink tests. Existing tests unchanged. |

Tasks run in order (Tasks 1 and 5 share a file, as do 2, 4 and 5).

Execution note: the snippets below were written and partly prototyped (order checks, Arrow cast) in scratch, but the repository tests were not run at planning time. Run each red/green step. If a snippet fails for a reason the plan did not foresee, report the deviation; do not weaken a test or a refusal.

---

### Task 1: Sequential slice conversion from wide to long

**Files:**
- Modify: `src/embedding_data/acs_target_projection.py` (`_sink_projection` ~line 296, `_spill_projected_long` ~line 488)
- Test: `tests/test_acs_target_projection_spill.py`

**Interfaces:**
- Consumes: `_unpivot_projection(frame, keys)`, `_append_projection_fragment(fragments, frame, directory, label, keys)`, `_projection_fragment_scan(fragments)`, `COMPONENT_KEYS`, `_MASS_COLUMNS`.
- Produces: `_sink_projection(frame, directory, label, **options) -> LazyFrame` (options go to `sink_parquet`); `_spill_projected_long(wide, keys, directory, label, batch_size)` with the same signature, same long rows and order, but no semi-join. `_spill_residual_long` is **not** changed (its serialized key puts `residual_type` after `replicate`, so slices must stay key-aligned).

- [ ] **Step 1: Write the failing and parity tests**

Append to `tests/test_acs_target_projection_spill.py`:

```python
WIDE_SCHEMA = {
    'unit_a_type': pl.String, 'unit_a': pl.String, 'unit_b_type': pl.String,
    'unit_b': pl.String, 'component_year': pl.Int64,
    **dict.fromkeys(projection._MASS_COLUMNS, pl.Float64),
    'fractional_support_mass': pl.Float64, 'n_unweighted': pl.UInt64,
    'flags': pl.List(pl.String),
}


def wide_projection(key_count):
    '''Wide rows, three components per pair key, in deliberately reversed order.'''
    rows = []
    for index in range(key_count):
        for year in (0, 2023, 2024):
            rows.append({
                'unit_a_type': 'county', 'unit_a': f'c{index // 4:02d}',
                'unit_b_type': 'acs_industry_category', 'unit_b': f'{index:03d}',
                'component_year': year,
                **{name: float(index * 1000 + year + r)
                   for r, name in enumerate(projection._MASS_COLUMNS)},
                'fractional_support_mass': float(index), 'n_unweighted': index + 1,
                'flags': ['flag_a']})
    return pl.DataFrame(rows, schema=WIDE_SCHEMA).reverse()


def wide_denominators(wide):
    keys = [*DENOMINATOR_KEYS, 'component_year']
    return wide.group_by(keys).agg(
        *[pl.col(name).sum() for name in projection._MASS_COLUMNS],
        pl.col('fractional_support_mass').sum(), pl.col('n_unweighted').sum(),
        pl.col('flags').first())


def long_oracle(wide, keys, label):
    columns = [*keys, 'component_year', 'replicate', 'mass', 'fractional_support_mass',
               'n_unweighted']
    columns += ['flags', 'sum_exact'] if label == 'cells' else ['sum_exact', 'flags']
    return projection._unpivot_projection(wide.lazy(), keys).with_columns(
        pl.lit(None, dtype=pl.String).alias('sum_exact')).select(columns).collect()


@pytest.mark.parametrize('batch_size', [1, 2, 5, 128])
def test_projected_long_matches_global_unpivot_for_any_batch_size(tmp_path, batch_size):
    wide = wide_projection(11)
    cells = projection._spill_projected_long(
        wide.lazy(), PAIR_KEYS, tmp_path, 'cells', batch_size).collect()
    assert cells.equals(long_oracle(wide, PAIR_KEYS, 'cells'))
    denominators = wide_denominators(wide)
    actual = projection._spill_projected_long(
        denominators.lazy(), DENOMINATOR_KEYS, tmp_path, 'denominators', batch_size).collect()
    assert actual.equals(long_oracle(denominators, DENOMINATOR_KEYS, 'denominators'))


def test_projected_long_makes_one_fragment_per_slice_and_never_semi_joins(tmp_path, monkeypatch):
    original = pl.LazyFrame.join

    def guarded(self, other, *args, **kwargs):
        if kwargs.get('how') == 'semi':
            pytest.fail('conversion must not rescan the wide file once per batch')
        return original(self, other, *args, **kwargs)

    monkeypatch.setattr(pl.LazyFrame, 'join', guarded)
    wide = wide_projection(11)  # 33 wide rows, 6 wide rows per fragment
    projection._spill_projected_long(wide.lazy(), PAIR_KEYS, tmp_path, 'cells', 2).collect()
    assert len(list(tmp_path.glob('cells-long-*.parquet'))) == 6


def test_projected_long_of_empty_wide_input_is_one_typed_empty_fragment(tmp_path):
    wide = wide_projection(3).clear()
    actual = projection._spill_projected_long(
        wide.lazy(), PAIR_KEYS, tmp_path, 'cells', 2).collect()
    assert actual.height == 0
    assert actual.columns == [*PAIR_KEYS, 'component_year', 'replicate', 'mass',
                              'fractional_support_mass', 'n_unweighted', 'flags', 'sum_exact']
```

- [ ] **Step 2: Run to verify the semi-join test fails**

Run: `cd /Users/lowell/.codex/worktrees/acs-targets-design/embedding-data && UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache UV_OFFLINE=1 uv run --offline --locked pytest tests/test_acs_target_projection_spill.py -k "projected_long" -q`
Expected: `test_projected_long_makes_one_fragment_per_slice_and_never_semi_joins` FAILS ("conversion must not rescan"); the parity and empty tests pass (they pin the behavior to keep).

- [ ] **Step 3: Implement**

In `src/embedding_data/acs_target_projection.py` replace `_sink_projection`:

```python
def _sink_projection(frame, directory, label, **options):
    path = directory / (label + '.parquet')
    safe_path(path)
    with path.open('xb') as stream:
        frame.sink_parquet(stream, **options)
    return pl.scan_parquet(path)
```

Replace `_spill_projected_long` (keep `_unpivot_projection` above it and `_wide_residuals` below it):

```python
_WIDE_ROWS_PER_KEY = 3  # annual years plus pooled; only sizes a fragment, never affects order


def _spill_projected_long(wide, keys, directory, label, batch_size):
    '''Unpivot ordered wide rows in one sequential pass over bounded slices.'''
    rows = batch_size * _WIDE_ROWS_PER_KEY
    # One sort, written in slice-sized row groups, so each slice reads only its own rows.
    ordered = _sink_projection(wide.sort([*keys, 'component_year']), directory,
                               label + '-ordered', row_group_size=rows)
    total = ordered.select(pl.len()).collect().item()
    columns = [*keys, *COMPONENT_KEYS, 'mass', 'fractional_support_mass', 'n_unweighted']
    columns += ['flags', 'sum_exact'] if label == 'cells' else ['sum_exact', 'flags']
    paths = []
    for offset in range(0, max(total, 1), rows):
        long = _unpivot_projection(ordered.slice(offset, rows), keys).with_columns(
            pl.lit(None, dtype=pl.String).alias('sum_exact'))
        _append_projection_fragment(paths, long.select(columns), directory,
            f'{label}-long-{len(paths):08d}', [*keys, *COMPONENT_KEYS])
    return _projection_fragment_scan(paths)
```

A slice may cut a key between two component rows. That is safe: wide rows are unique per `(keys, component_year)`, the global sort is by that grain, and `_append_projection_fragment` still proves strictly ascending full keys across fragments.

- [ ] **Step 4: Run the focused tests**

Run: `... pytest tests/test_acs_target_projection_spill.py tests/test_acs_target_projection.py tests/test_acs_target_estimator_spill.py -q`
Expected: all pass. If a test pins the list of files in a projection directory, add only the two new `cells-ordered.parquet` / `denominators-ordered.parquet` names to its expectation.

- [ ] **Step 5: Lint and commit**

Run: `uv run --offline --locked ruff check src/embedding_data/acs_target_projection.py tests/test_acs_target_projection_spill.py`
Commit per open item P1: `git add src/embedding_data/acs_target_projection.py tests/test_acs_target_projection_spill.py && SKIP=coverage-check git commit -m 'perf: convert projected wide aggregates in one sequential slice pass'` (only if P1 approved; otherwise leave uncommitted).

---

### Task 2: Single ordered pass for allocated denominator validation

**Files:**
- Modify: `src/embedding_data/acs_target_tables.py` (`_validate_aggregate_denominators`, ~line 826)
- Test: `tests/test_acs_target_validation_spill.py`

**Interfaces:**
- Consumes: `_check_denominator_sums(frame, keys, numerator, denominator, *, native, scale=None)` (unchanged; the `native=False` branch sorts by `unit_b_type, unit_b` and uses `cum_sum`).
- Produces: `_validation_batches(cells) -> iterator[DataFrame]` (test seam); `_check_allocated_denominators(cells, denominators, keys)`; `_validate_aggregate_denominators` keeps its signature and messages. The native (`observed`, `canonical`) branch is untouched.

- [ ] **Step 1: Write the tests**

Append to `tests/test_acs_target_validation_spill.py`:

```python
def allocated_tables(units=('a', 'b', 'c'), per_unit=5, replicates=(0, 1)):
    from embedding_data.acs_target_estimation import AggregateSet

    cells = pl.DataFrame([
        {'unit_a_type': 'county', 'unit_a': a, 'unit_b_type': 'acs_industry_category',
         'unit_b': f'{b:03}', 'component_year': 2024, 'replicate': r,
         'mass': float(10 * b + r + 1)}
        for a in units for b in range(per_unit) for r in replicates])
    denominators = pl.DataFrame([
        {'unit_a_type': 'county', 'unit_a': a, 'component_year': 2024, 'replicate': r,
         'mass': float(sum(10 * b + r + 1 for b in range(per_unit)))}
        for a in units for r in replicates])
    product = next(p for p in contract.PRODUCTS if p.view == 'allocated_county')
    return cells, denominators, AggregateSet(cells.lazy(), denominators.lazy(),
                                             pl.LazyFrame(), product)


def test_allocated_validation_is_one_ordered_pass(monkeypatch):
    cells, _, aggregate = allocated_tables()
    monkeypatch.setattr(assembly, '_validation_batches',
                        lambda lazy: iter(cells.iter_slices(7)))

    def forbidden(*args, **kwargs):
        pytest.fail('allocated validation must not filter the product once per unit')

    monkeypatch.setattr(assembly, '_validation_partitions', forbidden)
    seen = []
    original = assembly._check_denominator_sums

    def spy(frame, *args, **kwargs):
        seen.append(frame.lazy().select(pl.col('unit_a').n_unique(), pl.len())
                    .collect().row(0))
        return original(frame, *args, **kwargs)

    monkeypatch.setattr(assembly, '_check_denominator_sums', spy)
    assembly._validate_aggregate_denominators(aggregate)
    assert seen == [(1, 10)] * 3  # every unit closes once, complete, across 7-row chunks


@pytest.mark.parametrize('defect', ['late_unit', 'missing_denominator'])
def test_allocated_validation_detects_defect_in_last_unit(defect):
    from dataclasses import replace

    _, denominators, aggregate = allocated_tables()
    if defect == 'late_unit':
        broken = denominators.with_columns(pl.when(pl.col('unit_a').eq('c'))
            .then(pl.col('mass') + 1.).otherwise(pl.col('mass')).alias('mass'))
    else:
        broken = denominators.filter(pl.col('unit_a').ne('c'))
    with pytest.raises(ValueError, match='denominator'):
        assembly._validate_aggregate_denominators(
            replace(aggregate, denominators=broken.lazy()))


def test_allocated_validation_rejects_a_unit_that_reappears_in_a_later_chunk(monkeypatch):
    cells, _, aggregate = allocated_tables(units=('a', 'b'))
    first = cells.filter(pl.col('unit_a').eq('a'))
    batches = [first, cells.filter(pl.col('unit_a').eq('b')), first]
    monkeypatch.setattr(assembly, '_validation_batches', lambda lazy: iter(batches))
    with pytest.raises(ValueError, match='globally ordered'):
        assembly._validate_aggregate_denominators(aggregate)
```

- [ ] **Step 2: Run to verify the first test fails**

Run: `... pytest tests/test_acs_target_validation_spill.py -k allocated -q`
Expected: `test_allocated_validation_is_one_ordered_pass` FAILS ("must not filter the product"). Other new tests error on the missing `_validation_batches` attribute (monkeypatch `raising=True`) or pass; both are acceptable red states.

- [ ] **Step 3: Implement**

In `acs_target_tables.py`, replace `_validate_aggregate_denominators` and add the helpers above it:

```python
_VALIDATION_PASS_ROWS = 1 << 18


def _validation_batches(cells):
    return cells.collect_batches(chunk_size=_VALIDATION_PASS_ROWS, maintain_order=True,
                                 engine='streaming', lazy=True)


def _check_allocated_denominators(cells, denominators, keys):
    '''One ordered pass: close each complete unit_a with the unchanged ordered-sum check.'''
    prefix = ['unit_a_type', 'unit_a']
    expected = denominators.collect()
    previous = None
    carry = None

    def close(done):
        nonlocal previous
        parts = done.partition_by(prefix, maintain_order=True)
        units = [part.select(prefix).row(0) for part in parts]
        if units != sorted(units) or (previous is not None and units[0] <= previous):
            raise ValueError('aggregate input must be globally ordered by full grain')
        previous = units[-1]
        for part in parts:
            scoped = expected.join(part.select(prefix).unique(), on=prefix, how='semi')
            joined = part.join(scoped, on=keys, how='left', validate='m:1')
            _check_denominator_sums(joined, keys, 'mass', '_denominator', native=False)

    for batch in _validation_batches(cells):
        if not batch.height:
            continue
        frame = batch if carry is None else pl.concat([carry, batch])
        tail = frame.select(prefix).row(-1)
        is_tail = (pl.col(prefix[0]).eq_missing(tail[0])
                   & pl.col(prefix[1]).eq_missing(tail[1]))
        done, carry = frame.filter(~is_tail), frame.filter(is_tail)
        if done.height:
            close(done)
    if carry is not None:
        close(carry)


def _validate_aggregate_denominators(aggregates):
    keys = ['unit_a_type', 'unit_a', 'component_year', 'replicate']
    native = aggregates.product.view in {'observed', 'canonical'}
    column = 'sum_exact' if native else 'mass'
    denominators = aggregates.denominators.select(*keys, pl.col(column).alias('_denominator'))
    if not native:
        _check_allocated_denominators(aggregates.cells, denominators, keys)
        return
    joined = aggregates.cells.join(denominators, on=keys, how='left', validate='m:1')
    scale = _denominator_scale(joined, column, '_denominator')
    for (part,) in _validation_partitions([joined], ['unit_a_type', 'unit_a']):
        _check_denominator_sums(part, keys, column, '_denominator', native=True, scale=scale)
```

`close` checks order before sums, so a revisited unit fails with the ordering message even when its partial sums still match.

- [ ] **Step 4: Run focused tests**

Run: `... pytest tests/test_acs_target_validation_spill.py tests/test_acs_target_tables.py -q`
Expected: pass, including `test_allocated_signed_replicate_closure_keeps_full_code_reduction_order` and `test_native_and_both_allocated_views_close_for_all_components`.

- [ ] **Step 5: Lint and commit**

`ruff check` both files; commit per P1 with message `perf: validate allocated denominators in one ordered pass`.

---

### Task 3: Vectorized estimator group reader

**Files:**
- Modify: `src/embedding_data/acs_target_estimation.py` (`_OrderedAggregateReader`, ~line 449; add `from collections import deque` if absent)
- Test: `tests/test_acs_target_estimator_spill.py`

**Interfaces:**
- Consumes: `_aggregate_batches(frame)`, `REPLICATE_COUNT`, `product.years`.
- Produces: the same class API — `__init__(frame, keys, product)`, `next_group() -> (key_tuple, DataFrame) | None`, `release()`, attribute `schema`. Groups are slices of the validated block (same schema and rows as before). Defects raise the same four messages, choosing the earliest offending row in the order null, duplicate, descending, membership; an unfinished group at end of input raises the incomplete-membership message.

- [ ] **Step 1: Write the tests**

Append to `tests/test_acs_target_estimator_spill.py`:

```python
READER_KEYS = ['unit_a_type', 'unit_a', 'unit_b_type', 'unit_b']
READER_SCHEMA = {'unit_a_type': pl.String, 'unit_a': pl.String, 'unit_b_type': pl.String,
                 'unit_b': pl.String, 'component_year': pl.Int64, 'replicate': pl.UInt8,
                 'mass': pl.Float64}


def reader_product():
    from embedding_data.acs_target_contract import PRODUCTS

    return next(p for p in PRODUCTS if len(p.years) == 2)


def reader_group(unit_b, product=None):
    product = product or reader_product()
    return [{'unit_a_type': 'county', 'unit_a': 'a1', 'unit_b_type': 'naics',
             'unit_b': unit_b, 'component_year': year, 'replicate': replicate,
             'mass': float(replicate)}
            for year in sorted([0, *product.years]) for replicate in range(81)]


def make_reader(rows, monkeypatch, batch_rows):
    frame = pl.DataFrame(rows, schema=READER_SCHEMA)
    monkeypatch.setattr(estimation, '_aggregate_batches',
                        lambda lazy: iter(lazy.collect().iter_slices(batch_rows)))
    return estimation._OrderedAggregateReader(frame.lazy(), READER_KEYS, reader_product())


def drain(reader):
    groups = []
    while (group := reader.next_group()) is not None:
        groups.append(group)
    return groups


@pytest.mark.parametrize('batch_rows', [1, 100, 243, 500, 10_000])
def test_reader_returns_complete_groups_across_batch_boundaries(monkeypatch, batch_rows):
    rows = [row for unit_b in ('b1', 'b2', 'b3') for row in reader_group(unit_b)]
    groups = drain(make_reader(rows, monkeypatch, batch_rows))
    assert [key for key, _ in groups] == [
        ('county', 'a1', 'naics', unit_b) for unit_b in ('b1', 'b2', 'b3')]
    for (key, frame), unit_b in zip(groups, ('b1', 'b2', 'b3'), strict=True):
        assert frame.equals(pl.DataFrame(reader_group(unit_b), schema=READER_SCHEMA))


def test_reader_does_not_build_python_rows_for_every_input_row(monkeypatch):
    calls = []
    original = pl.DataFrame.row

    def counted(self, *args, **kwargs):
        calls.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pl.DataFrame, 'row', counted)
    rows = [row for unit_b in ('b1', 'b2', 'b3') for row in reader_group(unit_b)]
    assert len(drain(make_reader(rows, monkeypatch, 100))) == 3
    assert len(calls) <= 3  # at most one key lookup per group, never one per row


def corrupt(mutation):
    rows = [row for unit_b in ('b1', 'b2') for row in reader_group(unit_b)]
    if mutation == 'null':
        rows[5]['unit_a'] = None
    elif mutation == 'duplicate':
        rows.insert(6, dict(rows[5]))
    elif mutation == 'descending':
        rows = reader_group('b2') + reader_group('b1')
    elif mutation == 'short':
        rows.pop()
    elif mutation == 'foreign_component':
        rows[242]['component_year'] = 2025
    elif mutation == 'key_changes_in_group':
        rows[100]['unit_b'] = 'b1x'
    elif mutation == 'replicate_81':
        rows[80]['replicate'] = 81
    return rows


@pytest.mark.parametrize('mutation,message', [
    ('null', 'null aggregate join key'),
    ('duplicate', 'duplicate aggregate join keys'),
    ('descending', 'globally ordered'),
    ('short', 'incomplete aggregate component/replicate membership'),
    ('foreign_component', 'incomplete aggregate component/replicate membership'),
    ('key_changes_in_group', 'incomplete aggregate component/replicate membership'),
    ('replicate_81', 'incomplete aggregate component/replicate membership'),
])
@pytest.mark.parametrize('batch_rows', [7, 10_000])
def test_reader_keeps_every_refusal(monkeypatch, mutation, message, batch_rows):
    with pytest.raises(ValueError, match=message):
        drain(make_reader(corrupt(mutation), monkeypatch, batch_rows))


def test_reader_of_empty_input_returns_none(monkeypatch):
    assert drain(make_reader([], monkeypatch, 10)) == []
```

- [ ] **Step 2: Run to verify the row-count test fails**

Run: `... pytest tests/test_acs_target_estimator_spill.py -k reader -q`
Expected: only `test_reader_does_not_build_python_rows_for_every_input_row` FAILS (old reader calls `row` per input row). The behavior tests pass on the old reader; they pin what must not change.

- [ ] **Step 3: Implement**

Replace the class body (keep the `ESTIMATE_INPUT_CHUNK_ROWS` constant and `_aggregate_batches` above it):

```python
class _OrderedAggregateReader:
    '''Read and validate one complete fact key with a bounded unfinished carry.'''

    _REFUSALS = {1: 'null aggregate join key', 2: 'duplicate aggregate join keys',
                 3: 'aggregate input must be globally ordered by full grain',
                 4: 'incomplete aggregate component/replicate membership'}

    def __init__(self, frame, keys, product):
        self.schema = frame.collect_schema()
        expected = {**{key: pl.String for key in keys},
                    'component_year': pl.Int64, 'replicate': pl.UInt8}
        if any(self.schema.get(key) != dtype for key, dtype in expected.items()):
            raise ValueError('aggregate join key types must match ordered aggregate schema')
        self._keys = list(keys)
        self._grain = [*keys, 'component_year', 'replicate']
        self._components = sorted([0, *product.years])
        self._group_rows = len(self._components) * (REPLICATE_COUNT + 1)
        self._batches = _aggregate_batches(frame)
        self._carry = None      # validated rows of the unfinished group
        self._anchor = None     # grain of the last row handed out
        self._ready = deque()   # complete, validated (key, frame) groups
        self._done = False

    def release(self):
        # The pinned Polars batch iterator has no public cancellation method.
        self._batches = None
        self._carry = None
        self._ready.clear()

    def _check(self, frame):
        '''Refuse the earliest offending row, in the order the row-wise reader used.'''
        null = pl.any_horizontal(pl.col(name).is_null() for name in self._grain)
        less, tied = pl.lit(False), pl.lit(True)
        for index, name in enumerate(self._grain):
            before = pl.col(name).shift(1)
            if self._anchor is not None:
                before = before.fill_null(pl.lit(self._anchor[index], dtype=self.schema[name]))
            less = less | (tied & pl.col(name).lt(before))
            tied = tied & pl.col(name).eq(before)
        group = pl.int_range(pl.len()) // self._group_rows
        wrong_key = pl.any_horizontal(
            pl.col(name).ne(pl.col(name).first().over(group)) for name in self._keys)
        wrong_member = (~pl.col('component_year').is_in(self._components)
                        | ~pl.col('replicate').is_between(0, REPLICATE_COUNT))
        code = (pl.when(null).then(1).when(tied).then(2).when(less).then(3)
                .when(wrong_key | wrong_member).then(4).otherwise(0))
        codes = frame.select(code.alias('code')).get_column('code')
        if codes.max():
            raise ValueError(self._REFUSALS[codes[(codes > 0).arg_max()]])

    def _fill(self):
        batch = None if self._done else next(self._batches, None)
        if batch is None:
            self._done = True
            if self._carry is not None and self._carry.height:
                raise ValueError(self._REFUSALS[4])
            return False
        frame = batch if self._carry is None else pl.concat([self._carry, batch])
        self._carry = None
        if not frame.height:
            return True
        self._check(frame)
        for index in range(frame.height // self._group_rows):
            group = frame.slice(index * self._group_rows, self._group_rows)
            self._ready.append((group.select(self._keys).row(0), group))
        used = frame.height // self._group_rows * self._group_rows
        if used:
            self._anchor = frame.select(self._grain).row(used - 1)
        if used < frame.height:
            self._carry = frame.slice(used)
        return True

    def next_group(self):
        while not self._ready:
            if not self._fill():
                return None
        return self._ready.popleft()
```

`_check` revalidates the carried rows (at most 242 per batch) against the grain before them, so a duplicate or reversal across a batch or group boundary is still refused. `_keys` and `_grain` are now names, not indexes; they are private and used only here.

- [ ] **Step 4: Run focused tests**

Run: `... pytest tests/test_acs_target_estimator_spill.py tests/test_acs_target_estimation.py tests/test_acs_target_projection_spill.py tests/test_acs_target_ordered_merge.py -q`
Expected: all pass (the projection tests drive `_persist_native_vectors` through the reader; the merge tests drive `_spill_estimate_fragments`).

- [ ] **Step 5: Lint and commit** — message `perf: validate estimator input groups with vectorized blocks`.

---

### Task 4: Checked concatenation for provably ordered fragments (D4 scope)

**Files:**
- Modify: `src/embedding_data/acs_target_tables.py` (`import os` to module top; `_Reader`, `_Writer`, new helpers, `merge_fragments`)
- Test: `tests/test_acs_target_ordered_merge.py`

**Interfaces:**
- Consumes: `_records`, `_preflight`, `_Reader`, `_Writer`, `_key`, `_emit`, `_refuse`, `append_fragment`, `MergedFragment`.
- Produces: `_Reader.next_batch() -> pa.RecordBatch | None`; `_Writer.append_batch(batch)`; `_Writer._stage(batch)`; `_descends(frame, keys)`; `_check_key_types(arrow_schema, keys)`; `_boundaries_proven(manifest, schema, keys)`; `_checked_batches(record, schema, keys, telemetry, *, after=None)`; `_concatenate_ordered(manifest, path, schema, keys, telemetry) -> MergedFragment`; telemetry event `merge-path` with `path` equal to `concatenate` or `heap`. `merge_fragments` keeps its signature, refusals, budgets and result. This stays inside D4 (private Python/PyArrow estimator-fragment consolidation); it adds no other Arrow use.

Existing single-fragment tests in this file now take the fast path and must pass unchanged. If one fails, the fast path lacks a guard the heap path had: fix the implementation, not the test.

- [ ] **Step 1: Write the tests**

Append to `tests/test_acs_target_ordered_merge.py`:

```python
def ordered_frames(count, rows=3):
    return [pl.DataFrame([
        {'key': None if index == 0 and row == 0 else f'k{index:03d}', 'tie': row,
         'signed': -float(index), 'exact': Decimal('1.25'), 'labels': [str(index), 'z']}
        for row in range(rows)], schema=SCHEMA) for index in range(count)]


def paths_taken(events):
    return [event['path'] for event in events if event['event'] == 'merge-path']


def test_provably_ordered_fragments_are_concatenated_without_heap(tmp_path, monkeypatch):
    module = merger()
    frames = ordered_frames(35)
    manifest = synthetic_manifest(module, tmp_path, frames)
    monkeypatch.setattr(module, '_merge_group',
                        lambda *args, **kwargs: pytest.fail('heap merge used'))
    events = []
    result = module.merge_fragments(manifest, tmp_path / 'result.parquet', SCHEMA, KEYS,
                                    telemetry=events.append)
    actual = pl.read_parquet(result.path)
    assert actual.equals(pl.concat(frames))
    assert actual.schema == pl.concat(frames).schema
    assert result.row_count == 105
    assert paths_taken(events) == ['concatenate']
    assert not (tmp_path / 'result.parquet.merge').exists()


def test_overlapping_fragments_still_use_the_heap_merge(tmp_path):
    module = merger()
    frames = [pl.DataFrame([{'key': key, 'tie': 1, 'signed': -float(index),
                             'exact': Decimal('1.00'), 'labels': []} for key in ('a', 'z')],
                           schema=SCHEMA) for index in range(3)]
    manifest = synthetic_manifest(module, tmp_path, frames)
    events = []
    result = module.merge_fragments(manifest, tmp_path / 'result.parquet', SCHEMA, KEYS,
                                    telemetry=events.append)
    expected = pl.concat(frames).sort(KEYS, nulls_last=False, maintain_order=True)
    assert pl.read_parquet(result.path).equals(expected)
    assert paths_taken(events) == ['heap']


def test_equal_boundary_keys_fall_back_to_the_stable_heap_merge(tmp_path):
    module = merger()

    def frame(rows, signed):
        return pl.DataFrame([{'key': key, 'tie': tie, 'signed': signed,
                              'exact': Decimal('1.00'), 'labels': []} for key, tie in rows],
                            schema=SCHEMA)

    frames = [frame([('a', 1), ('a', 2)], -0.), frame([('a', 2), ('b', 1)], -1.)]
    manifest = synthetic_manifest(module, tmp_path, frames)
    events = []
    result = module.merge_fragments(manifest, tmp_path / 'result.parquet', SCHEMA, KEYS,
                                    telemetry=events.append)
    assert pl.read_parquet(result.path).equals(pl.concat(frames))
    assert paths_taken(events) == ['heap']


@pytest.mark.parametrize('lie', ['inner_order', 'boundary'])
def test_fast_path_checks_the_data_not_the_descriptors(tmp_path, lie):
    module = merger()
    frames = ordered_frames(2)
    manifest = synthetic_manifest(module, tmp_path, frames)
    original = {path: path.read_bytes() for path in tmp_path.glob('input-*')}
    target = tmp_path / ('input-00000.parquet' if lie == 'inner_order'
                         else 'input-00001.parquet')
    frames[0 if lie == 'inner_order' else 1].reverse().write_parquet(target)
    with pytest.raises(ValueError):
        module.merge_fragments(manifest, tmp_path / 'result.parquet', SCHEMA, KEYS)
    assert not (tmp_path / 'result.parquet').exists()
    assert not (tmp_path / 'result.parquet.merge').exists()
    other = tmp_path / ('input-00001.parquet' if lie == 'inner_order' else 'input-00000.parquet')
    assert other.read_bytes() == original[other]


def test_fast_path_keeps_the_writer_group_budget(tmp_path, monkeypatch):
    module = merger()
    manifest = synthetic_manifest(module, tmp_path, [pl.concat(ordered_frames(14))])
    monkeypatch.setattr(module, 'GROUP_ROWS', 8)
    monkeypatch.setattr(module, 'BATCH_ROWS', 4)
    monkeypatch.setattr(module, 'WRITER_GROUPS', 3)
    events = []
    with pytest.raises(ValueError, match='writer-row-groups'):
        module.merge_fragments(manifest, tmp_path / 'result.parquet', SCHEMA, KEYS,
                               telemetry=events.append)
    assert paths_taken(events) == ['concatenate']
    assert sum(event['event'] == 'writer-group' for event in events) == 3
    assert not (tmp_path / 'result.parquet').exists()
```

- [ ] **Step 2: Run to verify they fail**

Run: `... pytest tests/test_acs_target_ordered_merge.py -k "concatenated or heap_merge or equal_boundary or descriptors or group_budget" -q`
Expected: the concatenation test and group-budget test FAIL (no `merge-path` events; the heap merge runs). The heap-fallback tests also fail on the missing event. `test_fast_path_checks_the_data_not_the_descriptors` passes (the heap path also refuses); keep it as a guard.

- [ ] **Step 3: Refactor `_Reader` (behavior-preserving)**

Replace the head of `_Reader.next` with a shared `next_batch`:

```python
    def next_batch(self):
        '''Return the next bounded Arrow batch of the file, or None after the last one.'''
        try:
            batch = next(self.batches)
        except StopIteration:
            return None
        if batch.num_rows > BATCH_ROWS:
            _refuse('input-batch-rows')
        size = batch.get_total_buffer_size()
        _emit(self.telemetry, 'input-batch', rows=batch.num_rows, bytes=size)
        if size > BATCH_BYTES:
            _refuse('input-batch-backing-bytes')
        return batch

    def next(self):
        if self.batch is None or self.position == self.batch.num_rows:
            self.batch = None
            batch = self.next_batch()
            if batch is None:
                expected_last = self.record['last_key']
                if (self.count != self.record['row_count']
                        or self.first != self.record['first_key']
                        or (list(self.previous) if self.previous is not None else None)
                        != expected_last):
                    raise ValueError('ordered-merge descriptor boundaries/count differ')
                return None
            self.batch, self.position = batch, 0
        row = tuple(column[self.position].as_py() for column in self.batch.columns)
        ...  # the rest of next() is unchanged
```

Run `... pytest tests/test_acs_target_ordered_merge.py -q`; expected same results as before this step.

- [ ] **Step 4: Refactor `_Writer`**

In `_Writer.append`, keep everything up to `batch = pa.RecordBatch.from_pylist(...)`, then end the method with `self._stage(batch)`. Add:

```python
    def _stage(self, batch):
        size = batch.get_total_buffer_size()
        if size > BATCH_BYTES:
            _refuse('output-batch-backing-bytes')
        _emit(self.telemetry, 'output-batch', rows=batch.num_rows, bytes=size)
        if (self.batch_rows + batch.num_rows > GROUP_ROWS
                or self.batch_bytes + size > min(GROUP_BYTES, GROUP_TARGET_BYTES)):
            self.flush()
        self.batches.append(batch)
        self.batch_rows += batch.num_rows
        self.batch_bytes += size

    def append_batch(self, batch):
        '''Stage one already-validated Arrow batch under the same budgets as appended rows.'''
        table = pa.Table.from_batches([batch]).cast(self.arrow_schema)
        for staged in table.to_batches():
            self._stage(staged)
```

The cast maps the file's `string` types to the writer's `large_string` and is a no-op otherwise. Run the whole merge test file again; expected unchanged results.

- [ ] **Step 5: Add the fast path**

Move `import os` to the module imports (delete the inline `import os` in `merge_fragments`). Add above `merge_fragments`:

```python
def _descends(frame, keys):
    '''True when any row sorts strictly before its predecessor (None first, as in _key).'''
    less, tied = pl.lit(False), pl.lit(True)
    for name in keys:
        now, before = pl.col(name), pl.col(name).shift(1)
        both = now.is_not_null() & before.is_not_null()
        less = less | (tied & ((now.is_null() & before.is_not_null())
                               | (both & now.lt(before))))
        tied = tied & now.eq_missing(before)
    return frame.select(less.any()).item()


def _check_key_types(arrow_schema, keys):
    for name in keys:
        dtype = arrow_schema.field(name).type
        if not (pa.types.is_string(dtype) or pa.types.is_large_string(dtype)
                or pa.types.is_integer(dtype)):
            raise ValueError('ordered-merge unsupported key value')


def _boundaries_proven(manifest, schema, keys):
    '''True when the descriptors alone show each non-empty fragment sorts after the last.'''
    previous = None
    for record in _records(manifest, schema, keys):
        if not record['row_count']:
            continue
        first, last = record['first_key'], record['last_key']
        if (first is None or last is None or len(first) != len(keys) or len(last) != len(keys)
                or (previous is not None and not _key(previous) < _key(first))):
            return False
        previous = last
    return True


def _checked_batches(record, schema, keys, telemetry, *, after=None):
    '''Yield bounded Arrow batches of one file after vectorized order and descriptor checks.'''
    reader = _Reader(record, schema, keys, telemetry)
    try:
        _check_key_types(reader.reader.schema_arrow, keys)
        previous = first = None
        count = 0
        while (batch := reader.next_batch()) is not None:
            columns = pl.from_arrow(pa.Table.from_batches([batch]).select(keys))
            head = tuple(columns[name][0] for name in keys)
            tail = tuple(columns[name][-1] for name in keys)
            if previous is None and after is not None and _key(head) <= _key(after):
                raise ValueError('ordered-merge input is not ordered')
            if ((previous is not None and _key(head) < _key(previous))
                    or _descends(columns, keys)):
                raise ValueError('ordered-merge input is not ordered')
            if first is None:
                first = list(head)
            previous = tail
            count += batch.num_rows
            yield batch
        if (count != record['row_count'] or first != record['first_key']
                or (list(previous) if previous is not None else None)
                != record['last_key']):
            raise ValueError('ordered-merge descriptor boundaries/count differ')
    finally:
        reader.close()


def _concatenate_ordered(manifest, path, schema, keys, telemetry):
    '''Copy proven-disjoint fragments in order; every row is still checked as it is read.'''
    writer = None
    try:
        writer = _Writer(path, schema, keys, telemetry)
        after = None
        for record in _records(manifest, schema, keys):
            for batch in _checked_batches(record, schema, keys, telemetry, after=after):
                writer.append_batch(batch)
            if record['row_count']:
                after = tuple(record['last_key'])
        merged = writer.finish()
        final = dict(path=path, row_count=merged.row_count,
                     first_key=list(merged.first_key) if merged.row_count else None,
                     last_key=list(merged.last_key) if merged.row_count else None)
        for _ in _checked_batches(final, schema, keys, telemetry):
            pass
        return merged
    except BaseException:
        if writer is not None:
            writer.close()
        path.unlink(missing_ok=True)
        raise
```

In `merge_fragments`, right after `current, level = manifest, 0` and inside the existing `try:`, insert before the `while True:` loop:

```python
        if _boundaries_proven(manifest, schema, keys):
            _emit(telemetry, 'merge-path', path='concatenate')
            result = _concatenate_ordered(manifest, workspace / 'concatenated.parquet',
                                          schema, keys, telemetry)
            os.link(result.path, destination)
            return MergedFragment(destination, result.row_count, result.first_key,
                                  result.last_key, result.schema)
        _emit(telemetry, 'merge-path', path='heap')
```

The existing `finally: shutil.rmtree(workspace)` removes the owned workspace.

- [ ] **Step 6: Run focused tests**

Run: `... pytest tests/test_acs_target_ordered_merge.py tests/test_acs_target_estimator_spill.py tests/test_acs_target_assembly_spill.py tests/test_acs_target_bundle_spill.py -q`
Expected: all pass, including `test_complete_production_inventory_matches_independent_acceptance_literal` (no new module).

- [ ] **Step 7: Lint and commit** — message `perf: concatenate provably ordered estimator fragments under the D4 engine`.

---

### Task 5: Build the native vectors once per observed product

**Files:**
- Modify: `src/embedding_data/acs_target_projection.py` (`_allocate_area_mix_spilled`, new helpers); `src/embedding_data/acs_target_tables.py` (`derive_tables`, import)
- Test: `tests/test_acs_target_projection_spill.py`

**Interfaces:**
- Consumes: `_projection_native_artifacts`, `_persist_native_vectors`, `_validate_native_vectors`.
- Produces: `_native_vectors(native, native_wide_root, directory, batch_size) -> dict`; `_prepare_native_vectors(native, native_wide_root, workspace, *, batch_size=128) -> dict` (keys `cells`, `denominators`; directory `vectors-<product_id>` under `workspace`, owned by the caller); `_allocate_area_mix_spilled(..., native_vectors=None)`. With `native_vectors` given, binding, persistence and native validation are skipped; the children's outputs must not change.

- [ ] **Step 1: Write the test**

Append to `tests/test_acs_target_projection_spill.py`:

```python
def test_prepared_vectors_are_built_once_and_shared_by_both_children(tmp_path, monkeypatch):
    case = projection_case()
    case['native'] = _aggregate_native_spilled(case['rows'], tmp_path, batch_size=1)
    root = tmp_path / ('native-' + case['native'].product.product_id)
    calls = []
    original = projection._projection_native_artifacts

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(projection, '_projection_native_artifacts', counted)
    vectors = projection._prepare_native_vectors(case['native'], root, tmp_path, batch_size=1)
    for view in ('county', 'msa'):
        expected, residual = projection.allocate_area_mix(
            case['native'], case['factors'], case['counties'], case[view + '_product'])
        actual, actual_residual = projection._allocate_area_mix_spilled(
            case['native'], case['factors'], case['counties'], case[view + '_product'],
            tmp_path, native_vectors=vectors, batch_size=1)
        assert_same(expected, actual)
        assert residual.sort(AUXILIARY_KEYS['allocation_residuals']).collect().equals(
            actual_residual.collect())
    assert calls == [1]  # one binding for two children


def test_native_vectors_argument_must_hold_cells_and_denominators(tmp_path):
    with pytest.raises(ValueError, match='native_vectors'):
        spill(projection_case(), tmp_path, native_vectors={'cells': None})
```

- [ ] **Step 2: Run to verify failure** — `... pytest tests/test_acs_target_projection_spill.py -k "prepared_vectors or native_vectors_argument" -q`. Expected: FAIL (`_prepare_native_vectors` missing; unknown keyword).

- [ ] **Step 3: Implement the projection side**

Add after `_validate_native_vectors`:

```python
def _native_vectors(native, native_wide_root, directory, batch_size):
    '''Rebuild (when a wide root is given), persist and validate the native vectors.'''
    sources = ({name: getattr(native, name) for name in ('cells', 'denominators')}
        if native_wide_root is None else
        _projection_native_artifacts(native, native_wide_root, directory, batch_size))
    vectors = {label: _persist_native_vectors(sources[label], keys, native.product,
                directory, label, batch_size)
               for label, keys in [('cells', PAIR_KEYS), ('denominators', DENOMINATOR_KEYS)]}
    if native_wide_root is not None:
        shutil.rmtree(directory / 'binding')
    _validate_native_vectors(vectors['cells'], vectors['denominators'], native.product)
    return vectors


def _prepare_native_vectors(native, native_wide_root, workspace, *, batch_size=128):
    '''Build the vectors once so every projected child of this product can share them.'''
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
        raise ValueError('batch_size must be a positive integer')
    workspace = Path(workspace)
    safe_path(workspace)
    directory = workspace / ('vectors-' + native.product.product_id)
    safe_path(directory)
    directory.mkdir()
    try:
        return _native_vectors(native, native_wide_root, directory, batch_size)
    except BaseException:
        shutil.rmtree(directory)
        raise
```

In `_allocate_area_mix_spilled` add the keyword `native_vectors: dict | None = None` after `native_wide_root`, validate it next to `batch_size`:

```python
    if native_vectors is not None and (
            not isinstance(native_vectors, dict)
            or set(native_vectors) != {'cells', 'denominators'}):
        raise ValueError('native_vectors must provide cells and denominators')
```

and replace the block from `sources = (...)` through `_validate_native_vectors(...)` with:

```python
        vectors = (native_vectors if native_vectors is not None
                   else _native_vectors(native, native_wide_root, directory, batch_size))
```

(The `relations = _allocation_relations(...)` line before it stays.)

- [ ] **Step 4: Wire `derive_tables`**

In `acs_target_tables.py` import `_prepare_native_vectors` with `_allocate_area_mix_spilled`. Inside the observed-product loop, before `for projected in PRODUCTS:` add `shared = None`, and replace the allocation call:

```python
                            else:
                                if shared is None:
                                    shared = _prepare_native_vectors(
                                        native, product_work / ('native-' + product.product_id),
                                        product_work)
                                aggregates, residuals = _allocate_area_mix_spilled(
                                    native, factors, counties, projected, projected_work,
                                    native_vectors=shared)
```

`shared` lives in `product_work`, which the existing `finally: shutil.rmtree(product_work)` removes after all children.

- [ ] **Step 5: Run focused tests**

Run: `... pytest tests/test_acs_target_projection_spill.py tests/test_acs_target_projection.py tests/test_acs_target_tables.py tests/test_acs_target_assembly_spill.py -q`
Expected: pass. The end-to-end `derive_tables` path is covered by `tests/test_acs_target_v12.py` in Task 6; do not run it here.

- [ ] **Step 6: Lint and commit** — message `perf: share native binding between county and MSA children`.

---

### Task 6: Readiness gate and owner checkpoint

**Files:**
- Create (outside the repo): `/private/tmp/stage9-readiness/bench.py`, scratch data under `/private/tmp/stage9-readiness/data`
- Modify: the private ledger `.sdd/9-acs-targets/progress.md` (append only)

No source change in this task.

- [ ] **Step 1: Write the synthetic benchmark**

Create `/private/tmp/stage9-readiness/bench.py`:

```python
'''Synthetic product-C-shaped readiness benchmark. Usage: python bench.py PHASE SCALE ROOT'''
import json
import resource
import sys
import time
from decimal import Decimal
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

from embedding_data import acs_target_estimation as est
from embedding_data import acs_target_projection as proj
from embedding_data import acs_target_tables as tables
from embedding_data.acs_target_contract import PRODUCTS

PHASE, SCALE, ROOT = sys.argv[1], float(sys.argv[2]), Path(sys.argv[3])
PRODUCT = next(p for p in PRODUCTS if p.view == 'allocated_county')


def make_wide():
    path = ROOT / 'wide.parquet'
    if path.exists():
        return pl.scan_parquet(path)
    units, writer = max(1, int(3100 * SCALE)), None
    for start in range(0, units, 10):
        rows = [(f'u{u:05d}', f'{b:06d}', y) for u in range(start, min(start + 10, units))
                for b in range(155) for y in (0, 2023, 2024)]
        frame = pl.DataFrame(rows, schema=['unit_a', 'unit_b', 'component_year'], orient='row')
        frame = frame.with_columns(
            pl.lit('county').alias('unit_a_type'),
            pl.lit('acs_industry_category').alias('unit_b_type'),
            pl.col('component_year').cast(pl.Int64),
            *[(pl.col('unit_b').str.to_integer() * 0.001 + r).alias(name)
              for r, name in enumerate(proj._MASS_COLUMNS)],
            pl.lit(1.0).alias('fractional_support_mass'),
            pl.lit(1, dtype=pl.UInt64).alias('n_unweighted'),
            pl.lit(['flag_a'], dtype=pl.List(pl.String)).alias('flags'),
        ).select('unit_a_type', 'unit_a', 'unit_b_type', 'unit_b', 'component_year',
                 *proj._MASS_COLUMNS, 'fractional_support_mass', 'n_unweighted', 'flags')
        table = frame.to_arrow()
        writer = writer or pq.ParquetWriter(path, table.schema)
        writer.write_table(table)
    writer.close()
    return pl.scan_parquet(path)


def convert(wide):
    keys = [*est.DENOMINATOR_KEYS, 'component_year']
    dens = wide.group_by(keys).agg(*[pl.col(n).sum() for n in proj._MASS_COLUMNS],
        pl.col('fractional_support_mass').sum(), pl.col('n_unweighted').sum(),
        pl.col('flags').first())
    out = ROOT / f'convert-{PHASE}'
    out.mkdir()
    cells = proj._spill_projected_long(wide, est.PAIR_KEYS, out, 'cells', 128)
    return cells, proj._spill_projected_long(dens, est.DENOMINATOR_KEYS, out, 'denominators', 128)


def merge():
    schema = {'key': pl.String, 'tie': pl.UInt8, 'signed': pl.Float64,
              'exact': pl.Decimal(38, 2), 'labels': pl.List(pl.String)}
    keys = ['key', 'tie']
    out = ROOT / 'merge'
    out.mkdir()
    count, per = int(5676 * SCALE) or 1, 13_500
    with (out / 'm.jsonl').open('x') as manifest:
        for i in range(count):
            frame = pl.DataFrame({'key': [f'k{i:07d}'] * per, 'tie': [j % 256 for j in range(per)],
                'signed': [0.5] * per, 'exact': [Decimal('1.25')] * per,
                'labels': [['x']] * per}, schema=schema).sort(keys)
            path = out / f'in-{i:06d}.parquet'
            frame.write_parquet(path, row_group_size=16384)
            tables.append_fragment(manifest, path, schema, keys, per,
                                   frame.select(keys).row(0), frame.select(keys).row(-1))
    start = time.perf_counter()
    result = tables.merge_fragments(out / 'm.jsonl', out / 'final.parquet', schema, keys)
    return start, result.row_count


ROOT.mkdir(parents=True, exist_ok=True)
rows = 0
if PHASE == 'merge':
    start, rows = merge()
else:
    wide = make_wide()
    if PHASE == 'convert':
        start = time.perf_counter()
        cells, _ = convert(wide)
        rows = cells.select(pl.len()).collect().item()
    else:
        cells, dens = convert(wide)
        start = time.perf_counter()
        if PHASE == 'validate':
            tables._validate_aggregate_denominators(
                est.AggregateSet(cells, dens, pl.LazyFrame(), PRODUCT))
        else:
            reader = est._OrderedAggregateReader(cells, est.PAIR_KEYS, PRODUCT)
            while (group := reader.next_group()) is not None:
                rows += group[1].height
seconds = time.perf_counter() - start
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30  # bytes on macOS
print(json.dumps(dict(phase=PHASE, scale=SCALE, seconds=round(seconds, 1), rows=rows,
                      peak_rss_gib=round(peak, 2))))
```

- [ ] **Step 2: Smoke-run at scale 0.05, then 1.0, one phase at a time, one thread**

For each phase in `convert validate reader merge`, run from the worktree with a fresh subdirectory (generated wide data is reused between phases of one scale):

```bash
cd /Users/lowell/.codex/worktrees/acs-targets-design/embedding-data && POLARS_MAX_THREADS=1 POLARS_IDEAL_MORSEL_SIZE=8192 .venv/bin/python /private/tmp/stage9-readiness/bench.py convert 0.05 /private/tmp/stage9-readiness/data-0.05
```

Run the same for `validate`, `reader` and `merge`, then repeat all four at scale `1.0` with root `data-1.0`. Delete the root after each scale. Run them one at a time: the machine has 36 GiB.

Pass gates at scale 1.0 (plan-level choices for review; synthetic values only):

| Phase | Gate | Reference |
| --- | --- | --- |
| convert | ≤ 180 s | old method 762 s; slice prototype 56 s |
| validate | ≤ 300 s | per-county validator ≈ 1,500 s extrapolated |
| reader | ≥ 1.5M rows/s (≤ 80 s) | row reader 229k rows/s |
| merge | ≤ 240 s for ~76M rows | heap merge ≈ 4.2 h shape-only |
| every phase | peak RSS ≤ 8 GiB | production guard 24 GiB |

If any gate fails, stop. Record the numbers and report; do not tune outside this plan.

- [ ] **Step 3: One complete D2 coverage gate on the final tested state**

Confirm `git status` shows only Tasks 1–5 files. Run once (record threshold, counts, duration, exit status, Python/dependency identity and file hashes as plan 9's D2 requires):

```bash
cd /Users/lowell/.codex/worktrees/acs-targets-design/embedding-data && UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache UV_OFFLINE=1 uv run --offline --locked pytest --cov=embedding_data --cov-report=term-missing --cov-fail-under="${COVERAGE_THRESHOLD:-0}" --durations=20
```

Expected: no failure; `tests/test_acs_target_v12.py` (raw to four-family chain) passes with unchanged detached verification and replay. Then run Behave and `ruff check .` and `uv lock --check`. If P1 was not approved, make the one commit now with the normal hooks.

- [ ] **Step 4: Independent review**

Dispatch a fresh code-reviewer on the diff from `9930e4b` to HEAD with this plan as the brief. Required checks: no new module, scripts and frozen files byte-identical, tolerances and messages unchanged, D4 Arrow use confined to the consolidation engine, no production data touched. Resolve findings before Step 5.

- [ ] **Step 5: Record and stop at the owner checkpoint**

Append to `.sdd/9-acs-targets/progress.md` a dated entry with: the task commits or diff hash, benchmark lines and gate results, the D2 receipt, review result, and the statement that Stage 9, Task 10 and the performance/scientific gates remain open. Then stop and report these decisions to the owner:

1. The 8 h / 24 GiB profile (P2), using the measured numbers against the r3 per-phase budget (about 25–30 min per county-industry product is the target the synthetic gates imply; only real data can confirm it).
2. Whether to approve a concrete production-shaped probe (P4). A fourth full FIRST, REPLAY or production-data run stays unauthorized. Changed executing software also needs fresh science IDs, a new freeze and a new D2 receipt before any production attempt.

Do not start any run, probe or cleanup.

---

### Task 7: Bounded-memory sink for `allocation_residuals` (D11)

**Files:** `src/embedding_data/acs_target_tables.py`, `tests/test_acs_target_assembly_spill.py`. No new module. Frozen upstream files, `scripts/` and `acs_target_inputs.SOFTWARE_FILES` stay unchanged. No tolerance, key order, schema or published value changes. The only new refusal message belongs to the new path.

**Reason:** `_sink_table_fragment` sorts a table whose fragments are already ordered. `_append_projection_fragment` proves the order when the fragments are made. The sort holds every row in memory and stopped probe 2.

- [ ] **Step 1: Write the failing tests (red first)**

Add these tests. Do not edit existing tests.
1. With `pl.LazyFrame.sort` patched to raise, the ordered helper writes a file whose rows equal those from `_sink_table_fragment` on the same ordered input.
2. Descending input is refused and no destination file remains.
3. With `_VALIDATION_PASS_ROWS` set small, a descent exactly on a chunk boundary is refused.
4. Equal keys across a chunk boundary pass.
5. An occupied destination and a symlink destination are refused. The caller's bytes stay unchanged.
6. In `_spill_product_outputs`, with `_sink_table_fragment` patched to fail for `allocation_residuals`, the product still succeeds. With it patched to fail for `eligibility_diagnostics`, the existing failure test still passes unchanged.
7. A schema mismatch is refused.

Run them and confirm they fail for the right reason.

- [ ] **Step 2: Implement**

Add `_sink_ordered_table_fragment(name, frame, destination)` with the 3-argument signature of `_sink_table_fragment`. It has the same schema check, `safe_path`, exclusive open and writer options, and no sort. After the write, `_require_ordered(scan, keys)` reads the file in `_validation_batches` chunks, reuses `_descends` and `_key`, and compares each chunk's first row with the previous chunk's last row. A violation raises `ValueError(name + ': fragment is not ordered')`. The helper deletes the destination only when this call created it. Share the write code through one private function. Send only `allocation_residuals` to the new helper in `_spill_product_outputs`.

- [ ] **Step 3: Focused tests, then the differential check**

Run the new tests, then `tests/test_acs_target_assembly_spill.py` and `tests/test_acs_target_v12.py`. Then compare the old and new helpers on random ordered fragment sets. Record the result in the ledger. It is not a suite test.

- [ ] **Step 4: Synthetic memory benchmark and assembly timing (measure and report)**

Extend `/private/tmp/stage9-diag/repro.py` and run the sorted and ordered sinks one at a time with `POLARS_MAX_THREADS=1 POLARS_IDEAL_MORSEL_SIZE=8192`. Plan-level gate for review: at 20M synthetic rows, the ordered sink peak RSS is at most 4 GiB and at most 25% of the sorted sink peak. Then time `_assemble_table_spilled('allocation_residuals', ...)` on synthetic fragments with about 69,000 distinct prefixes. Report the time. It has no gate. Neither probe ran assembly. Row counts for sizing come only from the owner's separate approval to read probe 2 Parquet footers. If a gate fails, stop and report.

- [ ] **Step 5: One complete D2 coverage gate, review, commit**

Run the Task 6 Step 3 command once on the final tested state, then Behave, `ruff check .` and `uv lock --check`. Dispatch a fresh code-reviewer on the diff from `f85d6bd` with this task as the brief. Commit policy (owner, Task 7): stage the two files and record `git write-tree`. Run the gate on that staged state. Then make one commit with `SKIP=coverage-check` under plan 9 D2 evidence reuse (every other hook runs). Confirm the commit's tree hash equals the recorded tree. Record both hashes in the D2 receipt. If the gate fails, fix, re-stage and rerun the gate before any commit.

- [ ] **Step 6: Record and stop**

Append a dated ledger entry with the diff hash, test and benchmark lines, the D2 receipt and the review result. State that Stage 9, Task 10 and the performance and scientific gates stay open. Then stop and report: the P2 profile is still undecided, and any probe or production run needs fresh science IDs, a new freeze, a new D2 receipt and its own authorization. Do not start any run, probe or cleanup.
