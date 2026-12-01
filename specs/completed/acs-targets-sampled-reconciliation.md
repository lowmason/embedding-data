# ACS targets: sampled independent reconciliation of r5

**Status: COMPLETE (2026-11-29)** — implemented by [plan 25](../plans/completed/25-acs-targets-sampled-reconciliation.md); measured run in the [Stage 26 finding](../findings/stage-26-acs-targets-sampled-reconciliation.md).

Approved 2026-11-28 (owner: "Approve").

This is the stage spec for Stage 26 of `specs/naics-evaluation-data-roadmap.md` (Track F,
outcome O27). It decides how this repository gets independent evidence for the Stage 9 ACS
target bundle `stage9_acs_targets_20261126_r5` without a second full build. It does not change
any target that `specs/acs-targets.md` defines, and it does not change r5.

## Design provenance

A brainstorming session with the owner on 2026-11-28, in this repository at `7eaa31e`. The
inputs read were:

- the Stage 26 entry of the roadmap and its "Resume after Stages 9 and 11" choice;
- `specs/findings/naics-evaluation-data-stage-9-findings.md` and `specs/completed/acs-targets-first-build.md`;
- `specs/deferred_items.md`, section `24-acs-targets-first-build`;
- `scripts/reconcile_stage9.py`, `scripts/stage9_independent_estimates.py` and
  `scripts/stage9_independent_io.py`;
- r5's `inputs.json` and `report.json` keys, and the Parquet footers of r5's tables (metadata
  only, no row values).

Recon results that shaped the design:

- `reconcile_stage9.py reconcile` recomputes every cell of every product. That costs about as
  much as a build. It also requires a freeze, a snapshot of the data tree taken before the
  build, and r5 never took one (Stage 9 findings, section 5). It has no subset option.
- Its calculation code imports no `embedding_data` module. It has fixture tests
  (`tests/test_acs_targets_independent_spill.py`, `tests/test_acs_targets_independent_ddi.py`).
  It has never run on real data.
- `prepare_sources` loops over every profile in the Stage 8 mapping inputs (three ACS
  deliveries). For each, it decompresses the raw `.csv.gz` into scratch, compares every value
  with the converted Parquet, and checks every one of the 81 weight values of every row in a
  Python loop. For the core profile alone that is about 260 million Python checks. Its cost on
  real data is unmeasured.
- The core frame that the calculation uses is Stage 8's core companion
  (`acs_core_canonical.parquet`) without its weights, joined column-wise with the 81 raw CSV
  weights cast to `Decimal(38, scale)`. So the calculation reads Stage 8's core table for every
  classification column, as the roadmap Exit says, and takes the weights from the raw delivery.
- A share's denominator group is `(unit_a_type, unit_a, component_year)`
  (`denominator_groups` in `stage9_independent_estimates.py`). A share cannot be recomputed
  without every cell of its group.
- r5's tables sort by `view`, then `source`, `family`, `unit_a_type`, `unit_a`. Each row group
  carries tight `unit_a` statistics (for example one county ID for a whole row group of
  `replicate_estimates`). A filter on `view` and `unit_a` therefore skips almost every row group.
  A filter on `product_id` alone skips none.
- `targets_observed`, `targets_canonical` and `targets_allocated_area_mix` have no `view` and
  no `product_id` column. `target_support` and `replicate_estimates` have both.
- r5's `inputs.json` records 66 software files with SHA-256 and size. On 2026-11-28 all 66
  matched this checkout (roadmap, Stage 26 Consumes). No file under `scripts/` is in that list.

## Owner decisions (2026-11-28)

1. **No second long compute.** The owner does not want to run the 2-day compute again
   (owner: "I just do not want to run the 2 days of compute again."). This rules out a replay
   build and a full run of `reconcile_stage9.py`.
2. **Approach A.** Reuse the existing independent calculation and add a sample step (owner:
   "go ahead with A").

3. **A 4 h ceiling for each run.** A pilot or a full run that reaches 4 h of wall time stops
   and returns to the owner (owner: "4 hours").
4. **Up to 3 reruns for each go-ahead**, for reconciler defects only, each under a new control
   ID and within the ceiling (owner: "Up to 3").

The owner left the trust bar open ("IDK"). The sample rule, the pass rule, the 2 h / 8 GiB
target and the 16 GiB memory stop below are Claude's calls, marked as such.

## Intent

r5 passed `verify`, but `verify` rebuilds the tables with the same code that built them. A logic
error in that code would appear in both and pass. This stage adds a second calculation, written
separately from `src/embedding_data/`, and checks it against r5 on a sample. A clean result lets
the later Track F work (O29, the minimum count, and O20, the protocol section) read r5 with
independent evidence behind it.

## Goals, non-goals and anti-goals

Goals:

- A committed script, `scripts/reconcile_stage9_sample.py`, that imports no `embedding_data`
  module and recomputes a seeded sample of r5's denominator groups from all 50 products.
- For each sampled group, a two-way comparison with r5 of the target rows (point values and
  standard errors), every `target_support` row (support counts and exact sums), and every
  `replicate_estimates` row (all replicates). Both directions: a row that only one side has is
  a mismatch.
- A full census of the group keys of all 50 products, compared in both directions. A sample
  drawn from r5 cannot see a group that r5 dropped. The census can.
- Identity checks: r5's detached pin, r5's recorded upstream identities against values the
  caller supplies, and every recorded software file against the executing checkout.
- A committed long-form acceptance finding under `specs/findings/`.

Non-goals:

- A replay build or `compare-runs`. They stay deferred (`specs/deferred_items.md`, section
  `24-acs-targets-first-build`) → item: 24-acs-targets-first-build.
- The freeze and preservation gate of `reconcile_stage9.py`. r5 has already finished, so there
  is no build to guard. The pin and software checks cover drift since the build.
- Checks that the roadmap Exit does not name: `eligibility_diagnostics`, the `report.json`
  funnels and conservation totals, and `target_units`.
- The ACS minimum count (O29), the protocol section (O20) and the R8.4 training-role amendment.

Anti-goals (failure even if the script works):

- Any change to a file in r5's recorded software list, which includes `pyproject.toml` and
  `uv.lock`. That makes `verify` refuse r5.
- Any write into r5's run directory, or any rebuild of r5 or of an upstream bundle.
- A result that cites r5 as the source of the facts it checks. Identity values come from the
  caller, never from r5's own files.
- An "equal" result that rests on a sample alone, with no census and no stated detection power.
- Any person-level value in a committed file. The repository is public. r5 has cells with one
  unweighted person in all 50 products (`report.json`, `n_min = 1`), and the edge rule draws
  each product's smallest group. For such a cell, an exact sum or a replicate value is one
  person's weights, which are IPUMS microdata. See Design, section 6, for the rule.

## Approaches

| | Approach | Trade-off | Verdict |
| --- | --- | --- | --- |
| A | Reuse the existing independent calculation on a filtered set of persons, and compare only the sampled groups | Most of the logic exists, is independent and has fixture tests. This is its first real-data run, so a mismatch can be a reconciler defect, not an r5 defect | Picked by the owner |
| B | Write a fresh script from `specs/acs-targets.md` | A third reading of the rules. It must re-implement the evidence policies, the Decimal sums, the replicate SEs, the canonical subsets and the allocation: most of 2,000 lines, with new defects | Rejected: cost and new defect risk |
| C | Run `reconcile_stage9.py` on everything | Complete coverage. It costs about a build and needs a freeze that r5 lacks | Rejected: owner decision 1 |

## Design

The script has five parts. Each part is a function with one purpose and can be tested alone.

### 1. Identity checks (before any calculation)

The caller passes, as explicit options: the r5 run ID and detached pin, the Stage 8 run ID and
pin, and the seven-field upstream request. The plan takes these values from README or from
committed constants, not from r5's files.

The script then checks, and records each result:

1. r5's `outputs.json` SHA-256 equals the pin, and the bundle authenticates
   (`stage9_independent_io.stage8.authenticate_bundle`). The bundle holds exactly the 11
   expected files.
2. r5's `inputs.json` `mapping` equals the supplied Stage 8 run and pin, and its
   `selected_upstreams.request` equals the supplied request. These follow the
   `fail(gates, 2, ...)` checks of `reconcile_stage9.reconcile`.
3. Every file in r5's `inputs.json` `software.files` has the recorded SHA-256 and size in the
   executing checkout. The finding states that this list is r5's own record, because the
   script cannot import `acs_target_inputs.SOFTWARE_FILES`.
4. The Python version and the installed distributions are compared with r5's record and
   reported. They are information, not a gate (Claude's call): the calculation does not run
   r5's software.

A failed check in 1 to 3 stops the run before any calculation, with a fixed diagnostic. At the
end, the script authenticates r5 again, so a change during the run fails it.

### 2. Source preparation (core profile only)

The script calls the existing `prepare_sources` with a copy of the Stage 8 mapping inputs that
holds only the `acs/core` source (Claude's call). The targets read only the core profile. The
other two deliveries feed only report summaries, which are out of scope. This keeps every
check of the core delivery (raw against converted values, lexical weight checks, Q-flag
domains) and drops two thirds of the CSV work. Then `semantic_frame` runs unchanged.

If `prepare_sources` cannot take that copy unchanged, the plan may add the smallest seam in
`stage9_independent_estimates.py` and keep its existing tests passing. Files under `scripts/`
are not in r5's software list.

The core frame is a horizontal concat of the Stage 8 companion scan and the raw CSV scan, so a
later filter on `unit_a` cannot push down into either scan. Each product plan and each census
pass would then read all 3.2 million rows and their 81 Decimal weights again. The plan may
therefore write the joined core frame once to a Parquet file in the run's scratch directory and
scan that file for every later step (Claude's call). The copy is person-level, stays in scratch
on this machine, and is removed at the end, as the Stage 10 and TRI scratch copies are.

### 3. The sample

The sample unit is a denominator group: one `(product_id, unit_a_type, unit_a)` with all of its
component years, including the pooled year `0`. All rows of a sampled group are compared.

The draw reads r5's `target_support` for the list of groups of each product, with each group's
pooled `denominator_n_unweighted` and its point and SE status. For each product it takes:

- **Random groups.** Rank every group by
  `sha256(f'{seed}:{product_id}:{unit_a_type}:{unit_a}')` and take the lowest `k`. The seed is
  `20261128` (Claude's call). A hash rank does not depend on the Polars random generator, so the
  draw is the same on any version.
- **Edge groups.** The group with the largest pooled denominator support, the group with the
  smallest, and one group with an undefined point or SE in any row, where one exists. A group
  that is already drawn is not drawn twice.
- A product with fewer groups than the rule asks for is checked in full.

`k` is at least 5 for every product (Claude's call). The pilot (Run sequence, step 1) measures
the cost of one group of each product kind. The plan then sets `k` as high as the budget
allows, with a target of 30. The finding states the detection power plainly. Example: if 10% of
a product's groups were wrong, 5 random draws would miss them with probability 0.59, and 30
draws with probability 0.04. A defect in shared code, such as the SE formula, touches every
product, so the 50 products together make its detection near certain.

### 4. The subset calculation

For each product, the script runs the existing product path (`classify_product`, then
`_native_plans`, then the existing cell, denominator and finalize functions) on a filtered set
of persons:

- **Observed and canonical products.** Filter on the product's final `unit_a`, after
  classification and after canonical re-keying. Canonical staffing products re-key `unit_a` to
  the canonical industry node, so a filter on the raw ACS code gives wrong cells. Apply the
  filter to every frame that feeds cells, denominators and canonical coverage (the `baseline`
  frame).
- **Allocated county products.** The sampled counties come from r5. The origin set is every
  work PUMA with a positive factor into a sampled county, taken from the independent factors
  table (`reference_facts`). Filter the native frame to those origins, run the existing
  `allocation`, and compare only the sampled counties.
- **Allocated MSA products.** The origin set is every work PUMA with a positive factor into any
  county of a sampled CBSA, with CBSA membership from the independent county facts. Also compare
  the `allocation_residuals` rows of those origins (Claude's call). Each origin is complete, so
  its residual rows are complete too.

Every whole origin is in its subset, so the existing per-origin conservation checks in
`allocation_checks` hold on the subset. The plan confirms this on the fixture.

### 5. The census and the comparison

**Census.** For each observed and canonical product, one group-by over the independent eligible
frame (without weights) gives the full set of `(unit_a_type, unit_a)` keys. For each allocated
product, the destinations come from the origins with eligible persons and the independent
factors, by the same rule as `allocation`. Each set is compared in both directions with r5's
distinct keys of that product in `target_support`. Every difference is a mismatch.

**Product-to-table mapping.** The three target tables have no `product_id`. The script maps each
product to its target rows through `(family, vintage, sample_set, universe)` and the table of
its view. It refuses to run unless that mapping is one-to-one across the 50 products.

**Comparison.** The r5 side reads only the sampled groups, with filters on `view` and `unit_a`,
so row-group statistics skip the rest. Keys and fields follow `reconcile_stage9.py` (`KEYS`,
`TARGET_KEYS` and `_compare_fact_rows`). Tolerances are the existing ones: shares within
`1e-12` absolute; allocated values and SEs within `1e-8` absolute plus `1e-12` relative; counts,
statuses, reasons, flags and exact Decimal text equal. The pass rule is zero mismatches and a
census with zero differences (Claude's call).

### 6. Command and outputs

One command:

```text
uv run --offline --locked python scripts/reconcile_stage9_sample.py reconcile RUN_ID \
  --data-dir ROOT --control-dir DIR --outputs-sha256 PIN \
  --mapping-run ID --mapping-outputs-sha256 PIN --request FILE \
  --seed 20261128 --random-groups K
```

- The control directory is new for each run:
  `data/derived/acs/target-controls/stage26_acs_sampled_reconciliation_<YYYYMMDD>_rN/`. An
  existing directory fails the run. Scratch is a temporary directory beside it, removed at the
  end.
- The script writes two files, each exclusively, in the control directory (Claude's call):
  - `result.json`, the shareable result. It holds the identity check results, the seed, `k`,
    the sampled groups for each product (product IDs and public unit IDs), the census sizes and
    differences (keys only), the rows compared for each table and product, the mismatches as
    keys, field names and a kind (`value`, `missing_in_r5`, `extra_in_r5`), the wall time and
    the maximum RSS. It holds no cell value, sum, replicate, SE or count.
  - `mismatch-values.json`, which holds both sides' values of each mismatch, for triage. It
    stays under `data/` and is never committed or quoted.
- Exit codes: 0 equal, 1 unequal, 2 refused (identity, input or limit failure), with a fixed
  diagnostic on refusal.
- A copy of `result.json` is committed beside the finding (Claude's call), and the finding
  records the SHA-256 of both files. A test checks that `result.json` has no numeric field
  except the counts of groups, rows and mismatches, the seed, `k`, the wall time and the RSS.

The name contains `reconcile_stage9`, so the host check in `CLAUDE.md`
(`pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`) sees a
running reconciliation from any session.

### 7. Run sequence

Each step that writes under `data/` needs the owner's go-ahead and the host rule of `CLAUDE.md`
(both `pgrep` checks, one full-data job at a time; Stage 27's runs are full-data jobs too).

1. **Pilot.** Source preparation plus one observed product and one `allocated_msa` product,
   under a memory stop at 16 GiB physical footprint (Claude's call) and the owner's 4 h wall
   limit (owner decision 3). It measures the fixed
   cost of source preparation and the cost of one group of each kind. Go or no-go: the plan
   reports the measured cost and the `k` it supports. The plan may reuse the footprint sampler
   of `scripts/stage9_guard.py`.
2. **Full sampled run.** All 50 products and the census, under the same limits. The budget
   target is 2 h and 8 GiB (Claude's call). The pilot tests that target; it is not a measured
   fact yet.
3. **Finding.** `specs/findings/stage-26-acs-targets-sampled-reconciliation.md`.

The pilot and the full run need a product option (`--products ID,...`) beside the command in
section 6. A run that names fewer than 50 products is a pilot and cannot tick the stage.

**r5 is never rebuilt in this stage.** Each mismatch is triaged, with evidence from
`specs/acs-targets.md`, into one of three kinds (Claude's call):

1. **Reconciler defect:** the spec's rule is clear and the reconciler breaks it. It gets a
   reviewed fix and a rerun under a new control ID.
2. **r5 defect:** the spec's rule is clear and r5 breaks it. The stage stops and the case goes
   to the owner.
3. **Spec silent or ambiguous:** both readings are defensible. The stage stops at an owner
   checkpoint. The reconciler is never changed to match r5 without the owner's ruling, because
   that would remove the independence this stage exists for. The ruling is recorded in the
   finding.

One go-ahead for the full run covers up to 3 reruns for reconciler defects, each under a new
control ID and within the 4 h ceiling (owner decision 4). Kinds 2 and 3 always stop, whatever
reruns remain. A fourth rerun needs a new go-ahead. If the pilot shows that the full run with
`k = 5` cannot fit the 4 h ceiling, the stage stops and returns to the owner with the measured
figures.

### 8. The finding

The finding follows the value rule of section 6: keys, field names, counts and triage, never a
cell value. It records: the identity check results; a separate check, run once with
`embedding_data` imported, that r5's 66-file list equals `acs_target_inputs.SOFTWARE_FILES` (the
roadmap Exit names that list); the sample design, the seed and `k`; the groups and rows checked
for each product; the census sizes and differences; every mismatch and its triage; the detection
power; the wall time and maximum RSS of the pilot and the run; the
`result.json` SHA-256; and what is not claimed (no replay, no scientific acceptance, no headline
minimum, every target still `size_gate_pending`, R8.4 unchanged). It also says that the
classification columns come from Stage 8, which Stage 8's own reconciliation covers, so this
check is independent of Stage 9's code, not of Stage 8's.

## Constraints

- No file in r5's recorded software list changes, and no dependency is added. The overlay tools
  of `tests/xdist-requirements.txt` stay outside the lock.
- The script imports no `embedding_data` module. A test proves it in a fresh interpreter.
- Offline: no `.env`, no credential, no HTTP client, no upstream builder.
- Polars work is lazy where the existing code is lazy. The existing ACS code uses 4-space
  indentation in `scripts/`; match each file.
- Editing a `.py` file during a full pytest run fails two ACS reconciliation tests (they hash
  every `.py` file). Do not edit during a full run.
- IPUMS microdata never leave the machine or enter git.

## Verification: observable outcomes

1. Fixture: on the existing Stage 9 fixture bundle, the sampled reconciliation exits 0, and its
   sampled rows equal the same rows from the full `reconcile_stage9.py` calculation.
2. Fixture mutations, each on a re-pinned copy of the fixture bundle, exit 1 and name the
   field: one changed share, one changed replicate, one changed SE, one changed support count,
   and one removed group (caught by the census).
3. Fixture refusals exit 2: a wrong pin, a changed software file, and a supplied Stage 8 pin
   that differs from r5's record.
4. The same seed gives the same sample twice.
5. A fresh interpreter that runs the script has no `embedding_data` module in `sys.modules`.
6. On a fixture with a one-person cell and a mutated value, `result.json` names the mismatch by
   key and field but holds no value, and only `mismatch-values.json` holds the two values.
7. Real data: the full sampled run on r5 exits 0, or the finding records each mismatch and its
   triage. Every product has at least `k` random groups, or all of its groups.
8. After the run, every file in r5's software list still matches r5's record, and r5's pin still
   authenticates.

## Left to the builder

- The internal structure of the script, and whether the subset filter is a parameter or a
  wrapper around the existing functions.
- Whether to reuse the in-memory path (`finalize`, `allocation`) or the disk path
  (`_expected_native_disk`, `_allocation_disk`, `_finalize_disk`) that `reconcile` uses.
- Where the request file lives. README holds the seven request values and r5's pins.
- Whether the census also covers the target tables and `replicate_estimates`.
- How the fixture mutation tests re-pin a copy of the fixture bundle.
- The mismatch cap in `result.json`, and the exact diagnostic strings.
- How the memory stop and the wall limit are implemented.
- The final `k`, from the pilot, within the rule in Design, section 3.

## Rollout

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 26 — on plan completion, tick the stage
and re-validate later stages against what shipped.

Tick Stage 26 only when the full sampled run has exited 0, or when every mismatch is triaged as
a reconciler defect and fixed with a clean rerun. A confirmed r5 defect does not tick the stage;
it goes to the owner.
