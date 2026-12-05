# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

The [current roadmap](specs/naics-evaluation-data-roadmap.md#current-scope-and-work) covers evaluation of NAICS, SOC, and U.S. geography embeddings. It also stages the preparation of independently sourced NAICS and SOC code–text pairs for training. The [corpus specification](specs/completed/code-text-corpus.md) governs source admission and separation from benchmark data. R8.4 protects evaluation tables and ITA descriptions from training.

The three core evaluation sources are OSHA ITA Form 300A summaries, ACS via IPUMS USA, and CPS via IPUMS CPS. Evidence sources admitted by `specs/uncovered-uses-evidence-sources.md` add further families, each adopted by its own roadmap stage, starting with EPA TRI parent links (roadmap Stage 5, `python -m embedding_data.tri_parent_links`), USAspending vendor links (roadmap Stage 14, `python -m embedding_data.usaspending_vendor_links`), and BEA input-output tables (roadmap Stage 15, `python -m embedding_data.bea_io_tables`). The [evaluation-data specification](specs/embedding-evaluation-data-spec.md) governs these targets.

The IPUMS extract scripts (define → submit → download → CSV-to-Parquet), the OSHA Form 300A summary acquisition with its stacked establishment-year table, and an OSHA case-detail download (download → CSV-to-Parquet) exist; every raw file is recorded in an append-only manifest (`data/raw/manifest.jsonl`); canonical NAICS/SOC graphs, NAICS concordances, ITA candidate mapping and filing-universe diagnostics are built. Geography reference bundles now supply the complete 2025 county inventory, July 2023 metropolitan/micropolitan membership and 2025Q4 HUD eligibility; the Stage 6 commands have measured full-data ITA assignment, a 2023 ITA area-mix target and exact cached replay through the shared target writer; the selected data acceptance is recorded in `specs/findings/stage-6-ita-area-mix-build.md`. Stage 7 now measures the five delivered IPUMS extracts with full-file parity, exact aggregate replay and frozen public references; its source-backed decisions and limits are in `specs/findings/stage-7-ipums-extract-verification.md`. Stage 8 ACS code parsing, population allocation, companion replay and full independent reconciliation are science-sealed in `specs/findings/stage-8-acs-codes-area-allocation.md`; repository completion is recorded in the [retired plan](specs/plans/completed/8-acs-codes-area-allocation.md) and [archived roadmap](specs/completed/embedding-evaluation-data-spec-roadmap.md). Stage 9 built the four ACS target families. Stage 11 mapped CPS industry and occupation codes, linked person-months, and built job-change flows. The selected CPS bundle and replay are descriptive-only under the [evaluation protocol](specs/evaluation-protocol.md#cps-job-change-flows).

## Commands

```bash
uv sync --locked            # Python 3.14 env + dev deps (pytest, hypothesis, behave, ruff, pre-commit)
uv run --locked pytest      # unit + property tests (testpaths = tests/)
uv run --locked pytest tests/test_cps_benchmark_extract.py::test_monthly_start_option_filters_catalog
uv run --locked behave      # Gherkin acceptance scenarios in features/
uv run --locked behave -n "Preview monthly samples from a later start"
uv run --locked pytest -m network   # live osha.gov page canary; deselected by default
uv lock --check
uv run embedding-data acs core --dry-run --data-dir "$(mktemp -d)"   # offline: no key, no network
uv run --locked ruff check .                 # lint: E, F, isort, single quotes; 99 columns
uv run --locked pre-commit install           # once per clone, from the primary checkout
uv run --locked pre-commit run --all-files
uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose
```

### Task checks and integration

- **Commits.** Install the hooks from the primary checkout. Linked worktrees share
  `.git/hooks`, and the installed scripts record the installing environment's Python.
  Each commit runs the file checks and Ruff with autofix.
- **Task review.** The implementer runs the task's focused tests and affected regressions,
  including any affected slow cases. After a fix, rerun the tests it affects. The
  controller independently reruns the affected focused tests and checks the mutation
  evidence before sending the diff for task review. The evidence should identify the
  deliberate change and the assertion that failed.
- **Integration.** Run the `coverage-check-full` command above on the clean candidate.
  It runs the full offline pytest suite under coverage, including slow tests. Record the
  exact command, Git tree and result once. The hook reuses a successful receipt for the
  same tree, dependencies and test settings through push and merge. A change to any of
  those inputs requires a fresh pass. Run Behave acceptance scenarios and the lock check
  as separate checks. The live OSHA canary is opt-in via `pytest -m network`.
- **Production.** Before a production write, require a passing full-suite receipt for its
  candidate. Present that evidence and the plan's host checks for the owner's go-ahead.
  Each stage still requires its specified file pins, detached verification and independent
  reconciliation.

Pre-push checks the proposed ref and pre-merge-commit checks the staged merge tree.
Verbose output shows the tree, successful receipt path and whether the suite ran or
reused an earlier pass. For a fast-forward, run the pre-push command on the incoming
tree before merging. For a multi-ref push, pre-commit exposes one ref to the hook.
Gate each candidate in its matching checkout or push branches separately. The Git
common directory holds successful receipts under `integration-test-gate/<sha256>.json`.

For a conflict resolution, `git merge --no-commit`, or `git merge --squash`, stage
the final changes with `git add`, then check the staged tree before committing it.

```bash
uv run --locked pre-commit run coverage-check-merge --hook-stage pre-merge-commit --all-files --verbose
```

The full gate uses `PYTEST_WORKERS` (default 7), `POLARS_MAX_THREADS` (default 2
per worker) and `COVERAGE_THRESHOLD` (default 0). Its xdist workers use the Hypothesis
`parallel` profile, which disables per-example deadlines on shared CPUs.
`tests/conftest.py` marks full-chain cases as `slow` for focused selection.
Keep test tools in the `uv run --locked --with-requirements tests/xdist-requirements.txt`
overlay. Stages 4–9 freeze the lock hash, Stages 6–9 hash `pyproject.toml`, and
Stages 7–9 record every installed distribution. `tests/test_xdist_requirements.py`
checks that the overlay's pytest pins match `uv.lock`. Populate each uv cache once
with network access, including a restricted workspace's `UV_CACHE_DIR`.
Keep the Ruff hook's `rev` aligned with `uv.lock`. Run yapf manually when needed,
as it reindents the ACS module to four spaces. The project has no type checker or CI.

## Architecture

**Extract modules are commands of one console entry point.** `embedding-data = "embedding_data.cli:app"` registers each module's `main` directly (`acs`, `cps`, `osha`) rather than mounting its Typer `app` with `add_typer`, which would add a `main` subcommand. The top-level `@app.callback()` supplies its help and keeps it a command group, and its `pretty_exceptions_show_locals=False` keeps the API key out of tracebacks. Each module keeps its own single-command `app` for tests. `pyproject.toml` is the only dependency list (the modules carry no PEP 723 blocks). `paths.PROJECT_ROOT = Path(__file__).resolve().parents[2]` assumes the `src/embedding_data/` layout and an editable install, uv's default. `paths.py` also fixes the data layout under `--data-dir` (default `paths.DATA_DIR`): `raw/<source>/`, `raw/manifest.jsonl`, `derived/<source>/`, `preview/<source>/`.

**Shared flow.** `build_extract()` returns an `ipumspy.MicrodataExtract` (CSV, data-quality flags). `--dry-run` writes its definition to `data/preview/<source>/<set>/extract.json`, never under `raw/`. Otherwise `ipums_delivery.deliver()` submits, then stages the delivery of `<name>` (`<collection>_<number>`) in a new `data/raw/<source>/<set>/<name>.part/`; an existing `<name>/` or `<name>.part/` fails the run, because raw downloads are immutable. It writes the submitted `extract.json` into staging, waits, downloads the `.csv.gz` and `.xml` into it, and renames it to `<set>/<name>/` only when all three files are there, so a `.part` directory is an interrupted delivery (not recorded, not a delivery). It then appends exactly those three files, and nothing else in the directory, to `data/raw/manifest.jsonl` (`manifest.py`: SHA-256, extract number, sample IDs, retrieval time, client version). `csv_to_parquet()` delegates to `ipums_conversion.convert`: it streams each `.csv.gz` into an owned temporary directory under `data/derived/<source>/<set>/`, lazily sinks an exclusive `.part` Parquet, validates it, then publishes by no-replacement hard link and removes the owned partial. Existing finals/partials and symlinks are refused. Code columns stay strings: ACS `INDNAICS`/`OCCSOC` through schema overrides (values like `31M`, `1110XX`); CPS `IND`/`OCC`/`INDLY`/`OCCLY` zero-padded to four characters. Normal acquisition submits a new extract into a new directory. Explicit `--convert-only` calls `ipums_conversion.recover`, preflights every selected manifested raw triple, and converts only missing Parquets offline; it never resubmits or replaces an existing output.

**CPS sample IDs come from the live IPUMS catalog, never a hardcoded list.** `select_samples()` keeps one sample per month, preferring the `b` basic file over the `s` supplement, and takes ASEC from 2025 on regardless of `--start`. So a CPS `--dry-run` still needs `IPUMS_API_KEY` and network access; an ACS `--dry-run` is fully offline. Apart from `--help` and explicit offline `--convert-only`, do not run CPS commands, ACS without `--dry-run`, or `osha` unless the user asks — the IPUMS commands call the API with the real key, and `osha` downloads up to about 730 MB from osha.gov into the real data tree.

**OSHA download.** `osha` needs no key and takes sets like the IPUMS commands: `summary`, `case-detail`, or both by default. osha.gov's CloudFront returns 403 to non-browser user agents, so `USER_AGENT` is a browser string. `summary` reads the ITA data page (`ita_catalog`) for every `<year> Summary Data` link from 2016 on and refuses a page that lists a year twice, skips a year, names an impossible through-date, or gives the current file no through-date. Each file goes to `raw/osha/summary/<year>/` under OSHA's name; the current year's name carries its through-date, so a later release lands beside the earlier one as a new manifest entry with `through_date`. A summary file on disk but unrecorded stops the run, because `raw_backfill` records only the case-detail files, and so, before any download, does a year whose files plus the listed one leave `ita_summary.latest_release_name` no single latest release (an undated file beside another, or two with one through-date). `ita_summary.build_summary_table` then rebuilds `derived/osha/ita_300a_summary.parquet` on every run (never convert-once) from each year's latest-through-date file, harmonizing size (`size_class` merges 21/22 into 2; 2 is never split), `naics_year` (2012 from the dictionary before 2023, marked; a vintage outside 2012/2017/2022 becomes null and is flagged, `flag_naics_year_unknown`), and the R2.9 flags; an `establishment_type` with no digit becomes null; scientific-notation `total_hours_worked` (`8.62847E+11`) is read as the whole number it spells; structure it cannot harmonize fails the build, and an unrecorded input, or one whose SHA-256 differs from its manifest entry, fails it too. For both sets, existing files in `data/raw/osha` are never re-downloaded (raw immutability), and a file absent but still recorded makes the run exit 1 before that set downloads anything, naming the start of the recorded SHA-256. `case-detail` warns about an unrecorded existing file (its suggested `--data-dir` shell-quoted) and converts its CSV only when that Parquet is absent. Downloads go to `.part`, are renamed only after `num_bytes_downloaded` matches `Content-Length`, and are then recorded. The CSVs mix Windows-1252 and UTF-8 bytes, sometimes within one line; `osha_encoding.decode_line` transcodes them to temporary UTF-8 CSVs that are cast strictly (codes stay strings). A first summary run downloads about 258 MB, a case-detail run about 475 MB.

**Raw provenance.** `manifest.append_entries()` refuses a path already recorded, so each raw file maps to one hash for good; `manifest.entry_for()` looks an entry up for output manifests to cite. `raw_backfill.py` is a one-off (`python -m embedding_data.raw_backfill`) that moved the files delivered before the manifest into this layout; their entries flag `retrieved_at` and `client_version` as proxies. On a migrated tree it moves nothing, but it still records the OSHA case-detail files missing from the manifest (what the `osha` warning points to). Every check runs before the first move, but a failure after files moved (a failing rename, or `append_entries` failing after the renames) is not recoverable by re-running, because a fully moved set no longer has a top-level `.csv.gz` and is skipped; verify the tree and manifest by hand.

**Credentials.** Both modules load the root `.env` (`DOTENV_PATH`) with python-dotenv; an exported `IPUMS_API_KEY` takes precedence. ACS loads it only without `--dry-run`, because its definitions need no catalog. `--data-dir` defaults to `data/` under the project root (`paths.DATA_DIR`).

**ITA audit and verification.** `uv run embedding-data audit --data-dir data` is
read-only and exits 1 on a discrepancy. `manifest.entry_for` verifies file hashes;
`recorded_entry_for` only looks up recorded provenance for restoration/existence
diagnostics. The separate `uv run python -m embedding_data.ita_verification_run`
command group takes `--data-dir`: `references` and `geocode` acquire public data;
`import-hud WORKBOOK QUARTER` imports an official HUD ZIP-to-county workbook;
`sample HUD RUN_ID` and `measure RUN_ID` are offline. `sample` rebuilds the source
table once under the Stage 2 source/hash contract, freezes the deterministic
sample and headerless batch requests, and records input/code hashes and dependency
versions. `measure` never rebuilds the table or recontacts Census; changed
sample/table/request bytes fail. Runs write measurement reports, not target
tables, under `derived/osha/verification/<run_id>/`; raw references and Census
responses remain immutable under `raw/references/` and are manifest-covered.
HUD `retrieved_at` is local import time and is flagged as a proxy, not the original
browser download time. Census Current catalogs identify request options but do
not freeze address-source data across batches or resumed acquisition. Software
completion and fixture reports do not adopt V1–V3 decisions.

**Adopted ITA rules (owner, 2026-10-13).** The actual
[V1–V3 finding](specs/findings/v1-v3-ita-verification.md) settles R2.6–R2.8.
Keep delivered strings; keys use NFKC, casefold and collapsed whitespace, with
exact placeholder and official 2012/2017/2022 title flags. Employer fallback and
reconstructed EIN remain explicit; blank employers never form a shared group.
Use establishment IDs as all-year candidates; confirm only unique-ID links with
the same usable unreconstructed EIN and complete normalized full address. Changed-ID
fallback also requires uniquely matched EIN/name/address tuples. County assignment
uses an exact cached Census ACS2025 geography match first, then a compatible HUD
single-positive-BUS county (reviewed quarter 2025Q4); dominant-share selection is
diagnostic only. Preserve ambiguity, scope and incompatible-vintage flags, including
legacy CT counties. Check the chosen returned county against territory prefixes
60/66/69/72/74/78 for assignment and both returned counties for comparison,
in addition to delivered-state exclusions; retain separate method scope counts.
The scope correction is measured in `v1_v3_20261013_scopefix` using verified
original response bytes and receipt metadata from `v1_v3_20261013`.
Sample comparisons are not county accuracy, a county hierarchy
or full-table target construction. Each run records its own code/dependency hashes
and all cached batches; fresh acquisition can differ under mutable Current data.

**Canonical classification and ITA bundle (Stage 4).** `codes acquire` verifies
cached references and acquires missing official originals; missing BLS downloads
require `BLS_CONTACT_EMAIL`. `codes import-reference KIND FILE` imports exact
public original bytes with a registered official identity and proxy import time.
Use `uv run --offline --locked embedding-data codes build NEW_RUN_ID --data-dir
/Users/lowell/Projects/embedding-data/data` for the offline build; always supply
the intended root, especially in a worktree. Restricted workspaces use
`UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache`. Never call `osha`,
`build_summary_table` or verification `sample` to prepare a codes build: it reads
and checks the existing source against selected raw releases without rewriting it.
Existing run or `.part` names fail and earlier bundles remain immutable.

The [actual V11 finding](specs/findings/v11-ita-naics-mapping.md) records
`stage4_v11_20261013_r2`, `codes-ita-v1`, all 3,206,055 rows, all original columns
and verified row order. This selected run remeasures reviewed code `ccd138f`
after the CLI workbook-error diagnostic fix; the earlier `stage4_v11_20261013`
bundle remains byte-identical. Classification forests have child-to-parent `hierarchy`
edges and no invented root; their single-parent validator is classification-specific.
Sorted candidate lists retain every official possibility. Known-vintage mismatches
remain unresolved with empty candidates; unknown-vintage unions retain uncertainty
and never populate canonical scalar/node IDs. Singleton crosswalks remain flagged.
Filing flags are nullable under disagreement; bridged legacy-label and reference
ambiguity flags persist independently of a determinate result. The published
exemption labels `5173` and `5181` use the bounded official 2002-to-2007 bridge;
2007 `517110` retains mixed membership. Nominal filing cycles cannot resolve late
submission timing. These diagnostics do not judge whether a submission was improper.

The bundle contains twelve Parquet tables plus `inputs.json`, `report.json` and
`outputs.json`; the last hashes the other fourteen files and excludes itself.
The finding records its detached checksum. Raw originals/source/code/lock hashes,
dependency versions, schemas and aggregates support later provenance; this is not
the R7 target writer. Source summary and Stage 3 file hashes must remain unchanged.
Geography, ACS/CPS parsing, targets and headline-inclusion decisions retain their
later-stage scope and the source spec's Core principle and stricter V11 contract.

**Geography bundle (Stage 5).** `geography acquire` and `geography import-reference KIND FILE`
register verified original bytes; `geography build RUN_ID --data-dir ROOT` builds offline.
Use the real root explicitly in worktrees. The selected production run and its original,
software and output inventories are in
`specs/findings/stage-5-geography-reference-build.md`. Six Parquets use `geography-v1`,
shared node/edge schemas and dedicated geography validation. Both metro and micro CBSAs
retain type and central/outlying roles; their counties may span states. Complete county
inventory is independent of HUD/CBSA coverage. HUD retains every ZIP and row; compute
eligibility from all original positive candidates before scope checks. `zip_dominant_county`
is diagnostic; only `eligible` has `zip_fallback_county`. Preserve Stage 3 selector/importer
interfaces and exact Census-first/delivered-state rules. This stage supplies references;
Stage 6 assigns establishments and Stage 8 allocates PUMAs. Never rebuild source summaries,
Stage 3 verification artifacts or Stage 4 code bundles to prepare geography references.

**ITA assignment and target commands (Stage 6).** `targets prepare-ita ASSIGNMENT_ID`
requires `--codes-run` and `--geography-run`; the selected production runs have pinned
detached inventories. Alternate runs require `--codes-outputs-sha256` and/or
`--geography-outputs-sha256`. Preparation freezes source/request indexes and batches
under `derived/osha/assignment-inputs/`. `targets acquire-ita ASSIGNMENT_ID` alone
contacts Census, sequentially with a 600-second timeout, storing verified immutable
catalogs/responses/receipts under `raw/references/census-geocoder/ita-assignment/`.
Explicit cached resume verifies completed batches and frozen software; do not edit
requests or retry blindly. `targets build-ita ASSIGNMENT_ID TARGET_ID --year 2023`
is offline, as is preparation. Always pass `--data-dir
/Users/lowell/Projects/embedding-data/data`; `uv --offline` only prevents package
fetching, not the acquisition command's HTTP calls. README gives exact commands.

Stage 6 preparation uses its own operational limit of 1,000 Census records per batch.
Stage 3's default and the Census service maximum remain 10,000. Verification reconstructs
each preparation's recorded limit. Changing preparation software requires a new preparation;
preserve the original `stage6_ita_assignment_20261014` and its acquisition controls with
their original frozen software contract. Execution correction D5 also preserves
`stage6_ita_assignment_20261014_1000` and its 283 completed raw batches. Stage 6's CSV
writer and validator now use backslash escaping with doubled quotes, preserving all
logical strings and IDs; Stage 3 is unchanged. The selected preparation is
`stage6_ita_assignment_20261014_1000_csv`, with targets
`stage6_ita_area_mix_20261014_1000_csv` / `_replay`. The
[measured production finding](specs/findings/stage-6-ita-area-mix-build.md) records
all detached input/output pins and frozen inventories: 1,114 completed fresh batches
for 1,113,538 distinct tuples, 3,206,055 ordered source records, and 126,958 target
cells supported by 324,191 eligible 2023 records. Both public verifiers, exact
ordered four-table replay, independent support reconciliation and the whole-tree
audit passed. The 3,069 denominator counties include four with zero eligible
support and no target cells. These are measured data gates; final repository
checks/reviews and completion protocol are tracked separately in the finding.
Do not edit old frozen requests or import old/diagnostic responses.

The seven-file target bundle preserves all-year source order and duplicate
multiplicity while estimating native-2022 submitted-record shares for 2023 only.
The shared `target_contract` validates/writes `targets-v1`; `ita_target_build.verify_bundle`
verifies publication. Denominators and true/null flag counts retain diagnostic
support; all targets have null SE/`none` and `size_gate_pending`. The common county
2025, CBSA July 2023, HUD 2025Q4 and mutable Census Current frames are separate.
Coverage does not validate accuracy or representativeness. Keep source summary,
prior verification/code/geography bundles and manifested originals unchanged;
never call upstream builders or `sample` to prepare this stage. Occupied run and
staging names require inspection and a fresh selection, never overwrite. Relevant
software/dependency changes invalidate preparation/resume. The nonfixture production
measurement is separate from the 21-row/five-eligible V12 readiness fixture;
later families remain planned. The V9 headline minimum for the 2023 area mix is in
`specs/findings/v9-ita-naics-minimum-counts.md`. Reads of the 2023 area mix follow
`specs/evaluation-protocol.md`, Section 4: it may train only naics-embedder's relatedness
embedding, never judges or selects it, and trains only after R8.4 is amended (G1).

**Delivered IPUMS verification (Stage 7).** `embedding-data ipums` provides explicit
`acquire-references REFERENCE_ID`, `import-reference REFERENCE_ID KIND FILE`, offline
`measure RUN_ID --references REFERENCE_ID --selection FILE`, `verify RUN_ID
--outputs-sha256 PIN`, and `compare-runs FIRST SECOND`. Always pass the intended
`--data-dir`; worktree defaults are not the production root. `ipums_references`
registers 27 exact official originals under `ipums-public-references-v3`; the BLS
POST body is an additional receipt input, and the generated receipt is separately
manifested (29 files total). The two protected ACS queries alone may read explicitly
supplied Census credentials during uncached acquisition. Imports/cache checks and
all offline commands neither load `.env` nor instantiate an IPUMS client.

`ipums_ddi.read_definition` retains nullable legacy API versions and independent
quality-flag settings; `read_ddi` preserves ordered variables, categories, decimal
exponents, study notes, citation and unknown optional metadata. Neither uses pandas
microdata readers. `ipums_acceptance` checks actual selected samples/variables,
complete numbered replicates and selection predicates; exact REPWTP is an availability
helper, not a replicate. `ipums_parity` streams full ordered value/schema comparison.
`ipums_weights` uses lexical Decimal38 arithmetic, with DDI fixed-width alternatives
kept diagnostic. `ipums_industry` reports exact lexical membership and leaves native
scheme interpretation external. `ipums_totals` keeps universe, units, period,
missingness and signed published gaps explicit. `ipums_verification_run` freezes
selected raw/Parquet/reference/software/lock inputs and publishes only after checks.

The selected `stage7_ipums_verification_20261015_r2` and `_r2_replay`, using
`stage7_ipums_references_20261015_r2`, have exact full-file parity and eight-table
replay. Their actual pins, independent reconciliation and all 177 employment
comparison rows are recorded in the Stage 7 finding. Machine `unresolved` status,
`external_required` industry fields and pending generic weight adoption are not
rewritten: the finding records external source-based adoption separately. Literal
CSV weights use factor 1. Both ASEC industry fields in 2025/2026 use the verified
2022 scheme, but 9890 remains outside-list and its 2026 meaning unknown. Preserve
raw short-code evidence, delivery-specific QMIGRAT1 missingness/types, guard NIU and
MISH exceptions, and absent linkage weights. New snapshots/runs are required after
relevant code or reference-schema changes; old v2 diagnostic artifacts are immutable.
No upstream builders, acquisition, targets, code parser, concordance, linkage or
replicate-SE helper is invoked to prepare verification.

**Test seams.** Tests and Behave steps patch the module-level `IpumsApiClient` (autospec) and `DOTENV_PATH` with `patch.object`, so both must remain module globals looked up at call time. OSHA tests patch `make_client` with a `partial` that injects an `httpx.MockTransport`; fake responses must use `stream=httpx.ByteStream(...)`, because a `content=` body is preloaded and leaves `num_bytes_downloaded` at 0. OSHA summary tests serve the recorded ITA page `tests/fixtures/osha/itadata.html` and bodies from `tests/ita_fixtures.year_file`, one per published file format; `write_release` places and records a raw summary file. The `cli_runner` fixture in `tests/conftest.py` removes `IPUMS_API_KEY` from the environment. The root `.env` holds a real key: a new test that does not patch both `DOTENV_PATH` and `IpumsApiClient` can load it and make live IPUMS requests. Every command test must also pass `--data-dir` (the `data_directory` fixture): `--data-dir` defaults to the real `data/` tree through a Typer default bound at import, so patching `paths.DATA_DIR` cannot redirect it, and a stray test would write fake extracts into `data/raw` and append fake entries to the append-only manifest.

## Spec rules

- Where a script and the spec disagree, the spec governs; fix the script.
- The spec's header names `derive-roadmap` as the required next skill: do not plan the spec directly or split it into per-subsystem plans. Plans and finished specs go in `specs/plans/`, `specs/plans/completed/`, and `specs/completed/`.
- Facts marked *(open — …)* are settled by the spec's Verification items (V1–V12), not by assumption. Never describe planned targets as built, or fixture or partial-extract results as benchmarks.

Invariants for new code (details in the spec):

- **Relatedness is observed, never assumed.** No target is derived from NAICS, SOC, or geographic code structure; formal trees appear only as node and edge tables.
- Imputed values — Census allocations (Q-prefixed flags), crosswalked codes, allocated PUMAs, CPS dependent-interviewing carry-forwards — are flagged at ingestion and excluded from headline targets.
- Mixed-depth codes are parsed into candidate sets, never truncated or guessed; an unparseable code fails the build. Vintage concordances keep one-to-many relationships as flagged candidate sets.
- Geography is typed node and edge tables (county → state → division → region, and county → CBSA), never a single tree. PUMAs map to counties through population-weighted factors, never majority assignment.
- Raw downloads are immutable. Transformations are deterministic, offline, lazy Polars with method-style expressions; ipumspy's pandas readers are not used.
- IPUMS microdata never leave the machine or enter git (`data/` is gitignored); only aggregates are shared, except that naics-embedder may read the ACS wage microdata in place on this machine under their detached pin (R8.1). The API key is never written to a file, log, or manifest. Benchmark tables never become embedder training data (R8.4).
- ITA is a program-selected filing universe, not a frame. The Form 300A summaries that R2 requires are under `data/raw/osha/summary/`; the case-detail files directly under `data/raw/osha/` feed no target.

## Conventions

Single-quoted strings and `'''` docstrings. Indentation differs by file — the CPS module and all tests use 4 spaces, the ACS module uses 2 — so match the file being edited.


**ACS mapping software (Stage 8).** The independent `python -m
embedding_data.acs_mapping` command group exposes exactly `acquire-references`,
`import-reference`, `build`, `verify` and `compare-runs`; it is intentionally separate
from the frozen top-level CLI. Always pass `--data-dir`, explicit upstream run IDs,
detached upstream/output pins and the pinned Stage 8 reference receipt. README shows
the full invocation contract. Only public acquisition retrieves bytes. Build/verify/
comparison never load environment files or credentials and consume selected upstreams
in place. An occupied final or partial requires inspection and a fresh run ID.

The eleven-file bundle freezes all selected raw/reference/source bytes, ordered
schemas, rules, frames and explicit executing software/dependency identities. Public
verification authenticates the external inventory pin first and reconstructs all
five reference tables and all three ordered companion annotations. Comparison checks
eight logical tables and report content, omitting only top-level run ID/time; it does
not authenticate either run. Preserve Q columns, source order, duplicate multiplicity,
raw strings and delivery-specific evidence. Unweighted classification possibilities
retain aggregate/partial/crosswalk provenance; population allocation is not individual
location inference. Keep 2020 population/PUMAs, 2022 county composition, 2025 inventory
and July 2023 MSAs distinct, with Puerto Rico reference exclusions measured.

The authenticated V12 extension fixture starts with synthetic manifested delivery
triples and unchanged CSV conversion, imports committed exact public Stage 4 originals,
builds real Stage 4/5 bundles and measures real Stage 7 evidence before actual Stage 8
selection/build/replay/verification. Its synthetic Stage 5 originals retain all nine
Connecticut planning regions and Puerto Rico controls. No production fixture input,
mocked selector or copied finished classification graph supplies this chain. This is
software readiness. The selected full-data first/replay runs are
`stage8_acs_mapping_20261018_r7` / `_replay`, with external output pins
`1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` /
`a115c5f7e2691ecbffe763bd1b6b9780fb6a71bc512a2691cf4014f9857b3565`.
At executing source `1542f8d8f1db2e55f28b9cfec4b1306739589ce8`, both detached
verifiers, replay, full independent reconciliation and preservation passed. The
immutable science seal is
`b09d1a56308f09d6e99f97070c02ffbbc0523d6c595f7901bb0e01a999bd3ddf`;
the 880-file control inventory pin is
`7af71e3b57c6c07867224259f49563c20e0cd3b75e1d99f54b4cea4f92cc221a`.
The [Stage 8 finding](specs/findings/stage-8-acs-codes-area-allocation.md)
separates measured science and the immutable seal's historical `adoption=false`
from completed repository adoption; the roadmap now ticks Stage 8. No ACS universe,
headline inclusion, Stage 9–13, V9 or full eight-family V12 acceptance follows.


Owner decision D5 permits only the exact selected historical Stage 5 run/output pin
and approved old/current `cli.py` hashes. The current CLI must match strictly
verified selected Stage 7 software and frozen Stage 8 executing software. Preserve
the old inventory and explicit compatibility diagnostics; this is historical
entrypoint provenance, with no general stale-software exception. All other files,
dependencies, Python/lock identities, inventories, citations and tables stay strict.
The approved run/pins/hashes and registration-only source commits are recorded in
the Stage 8 plan's D5 decision and selector constants.

**ACS target software (Stage 9).** `python -m embedding_data.acs_targets` exposes
exactly `build`, `verify` and `compare-runs`, separate from the frozen top-level CLI.
Always pass explicit `--data-dir`, mapping run and detached mapping pin; build also
requires the unchanged seven-field Stage4/5/7 request and verify requires the detached
target pin before any bundle content is trusted. README records the exact selected
upstream identities and full invocation contract. Commands run offline with no env-file
access, live clients, acquisition, upstream rebuild or automatic refresh. Existing
final/partial paths, symlinks, unsafe IDs, changed inputs/software and mixed selections
are refused. Build owns exclusive staging; failure cleans only its temporary paths.
Success emits aggregate JSON; validation errors use a fixed safe diagnostic (exit2),
while unequal comparisons exit1. Compare establishes exact logical replay, not trust;
verify both bundles independently with external target pins.

Stage9 bundles contain eight aggregate Parquets and inputs/report/outputs JSON; only
three target tables use unchanged targets-v1. The actual raw→converter→Stage4/5/7→Stage8
→four-family Stage9 fixture measures external-access attempts, preserves all nine CT
regions/PR controls and tests detached verification/replay. Its tiny numeric/null CSV
naturally converts QMIGRAT1 to Int64; direct small-frame tests cover production String
storage separately. Fixture software readiness does not establish full-data feasibility,
science acceptance or roadmap completion. The first three full builds
(`stage9_acs_targets_20261019_r1`, `20261021_r2`, `20261021_r3`) and the fourth
(`stage9_acs_targets_20261125_r4`) failed and published no final. Preserve their paths and
controls. The fourth died in the report step, `acs_target_bundle._report`, at the 24 GiB
guard limit. The guarded build `stage9_acs_targets_20261126_r5` then passed: detached pin
`674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`, commit `b42a8de`
(`dirty: false`), 23.3 h, peak footprint 21.15 GiB. Its guarded `verify` returned
`verified` (19.3 h, peak 20.71 GiB). Both ran through `scripts/stage9_guard.py`, which
supervises memory, disk and wall-clock limits: `stage9_guard.py build RUN_ID` with the
`acs_targets build` options, `stage9_guard.py verify RUN_ID` with the `verify` options,
and `post-checks RUN_ID --data-dir ROOT`. Each production write needs the owner's go-ahead.
Stage 9's first build took no freeze window. No replay, `compare-runs`, independent
reconciliation or scientific acceptance ran. The
[Stage 9 findings](specs/findings/naics-evaluation-data-stage-9-findings.md) record the causes of the
failed builds, the r5 figures and the limits. The old
[attempt finding](specs/findings/stage-9-acs-targets.md) stays unchanged.

Only core produces targets. Native strict/sensitivity products retain explicit family
Q-evidence; canonical products require supported scalar six-digit NAICS/detailed SOC
leaves with supported-subset denominators. Population allocation applies only to
observed workplace mixes, with typed county→CBSA membership, separate micro/noCBSA
residuals and no renormalization or allocated flows. Preserve every mapping/evidence
flag and separate population2020/PUMA2020/composition2022/inventory2025/July2023 frames.
PERWT and exactly REPWTP1–80 use literal factor1, Decimal native sums, signed replicates
and one division by k. Strict migration and matched sensitivity use2024/k1; pooled
migration sensitivity and other products use2023–2024/k2. Shares condition on identified
eligible pairs with identical numerator/denominator restrictions. Sampling SEs are
conditional on allocation and exclude allocation/mapping uncertainty. Keep
size_gate_pending without a minimum count. Publish aggregate evidence only; never use
evaluation inputs for embedder training, mining or model selection. Migration is
domestic geographic movement, not a prior-job/job-related claim.

**ACS targets sampled reconciliation (roadmap Stage 26).** `scripts/reconcile_stage9_sample.py`
(supervisor `scripts/reconcile_stage9_sample_supervisor.py`) has one command, `reconcile`. It
recomputes a seeded sample of denominator groups (seed `20261128`, `k = 30` random groups for each
of the 50 products, plus the largest, the smallest and one undefined-SE group) with the unchanged
`scripts/stage9_independent_estimates.py` and compares them with r5 in both directions, plus the
group-key census. It imports no `embedding_data` module and writes nothing into r5's run
directory. Exit codes: 0 equal, 1 unequal, 2 refused. Each run needs a new control directory under
`data/derived/acs/target-controls/` and the owner's go-ahead, and it runs under a 16 GiB and 4 h
limit. The selected run is `stage26_acs_sampled_reconciliation_20261129_r2` (launched from commit
`af8cc34`; `result.json` does not record the tree state, and the scripts are byte-identical
between `af8cc34` and `4819274`, before the control-directory fix): `status: equal`, 0 mismatches, 1,492 groups. The committed copy of its
`result.json` has SHA-256 `f46643b808464f76bcfb71fe219f33240c5cef27ac427e079e4b6c66bdbb4d62`. The
[Stage 26 finding](specs/findings/stage-26-acs-targets-sampled-reconciliation.md) records the
commands, the counts, the cost and the limits. This is a sample. No full replay,
`compare-runs`, scientific acceptance or headline minimum (O29) follows, and every target keeps
`size_gate_pending`. Owner ruling (2026-11-29): a zero-person component-year support row keeps
`size_gate_pending`, and the reconciler expects it.

**ITA establishment targets (Stage 10).** `python -m embedding_data.ita_establishment_targets`
exposes exactly `acquire-references`, `import-reference`, `build`, `verify` and
`compare-runs`, separate from the frozen top-level CLI. Always pass an explicit
`--data-dir`. README gives the exact production invocations. Only `acquire-references`
uses the network. The other four load no `.env`, read no credential, construct no HTTP
client and run no upstream builder. `build` takes codes run `stage4_v11_20261013_r2`
with detached pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`.
That bundle cites the adopted Stage 2 summary, SHA-256
`6335cda7adb40a41c4a11d57d22048999449ac8d078a2ec0291f0198cd9136a8` (139,930,636 bytes).
Gate scope: for the adopted source, the V1/V2 constants in `ita_establishment_expected`,
all 3,206,055 source records and the production index registry are mandatory, and
explicit expectations are refused. Any other source needs explicit `expectations=`
through the Python API, which only tests use, so the command group cannot build it.
D2: each NAICS index file ends with 25 `******` cross-reference rows. Keep them with the
delivered code, count them and include their entries in the copied-index flags. Changed
index bytes or a failed parse need an owner decision, never a relaxed parser. Bundles
live in `derived/osha/establishment-targets/<RUN_ID>/` (eight Parquets, `inputs.json`,
`report.json`, detached `outputs.json`). Build scratch stays in `<RUN_ID>.part/.scratch/`.
Success prints one sorted JSON line. Failure prints only `ITA establishment <command>
failed: <reason>; run <run_id>; path <path>` and exits 2. Unequal comparison exits 1.
Stage 10 adds modules only. Never edit a frozen module (Stage 6 `FROZEN_MODULES` and
`TARGET_MODULES`, the Stage 7–9 software files, `cli.py`, `code_references.py`). Stop and
ask the owner if a reused function cannot serve unchanged. Before every commit, full
pytest run and full-data command, run `pgrep -fl
'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` and stop if it prints
anything. Each of the four production writes (index acquisition or import, first build,
replay build, cleanup of leftover staging) needs the owner's go-ahead and a confirmed
closed Stage 9 freeze window. Fixture results are software readiness, never benchmarks.
Measured full-data acceptance is recorded in the
[Stage 10 finding](specs/findings/stage-10-ita-establishment-targets.md). The selected
first and replay runs are `stage10_ita_establishment_20261116_r1` / `_replay`, with
detached output pins
`e19b0d58f61f106c3994aa6fe51f4fb71244188145dd90f8cccaa8dc8a8b09df` /
`e38e820b6e999f751687918d8f578b0f9d69ce145bbcb672b966a19a78d536a4`. The replay is
`build stage10_ita_establishment_20261116_r1_replay --data-dir
/Users/lowell/Projects/embedding-data/data --codes-run stage4_v11_20261013_r2
--codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`,
built at commit `be4e8da` (first run `1f3abf0`, both `dirty: false`). Both runs pass
`verify` with the `adopted_v1_v3_finding` basis, and `compare-runs` reports equal with
`trust_established` false. The independent reconcilers ran on the first run only. The
finding records the exact verifiers, counts and limits. No Stage 10 output may
feed embedder training, curriculum, hard-negative mining or model selection (R8.4).
One exception (owner, 2026-11-18, the stage spec's amendment): selection may read the
validation part of the text–code pairs, split by `description_key`. The sealed part
only judges, and no pair trains. Reads of the text–code pairs follow
`specs/evaluation-protocol.md`, Section 1. A family with no section there is not scored.
Selection for naics-embedder's relatedness artifact may also read the validation part of
co-ownership, split by anchor industry (owner, 2026-11-23). Reads of co-ownership follow
Section 3 of the protocol. The link table keeps the full exclusion.
The published Stage 6 and Stage 10 bundles keep `size_gate_pending`, and
`specs/findings/v9-ita-naics-minimum-counts.md` holds the headline minimum counts for ITA
co-ownership, the 2023 ITA area mix and ITA text–code pairs.

**ACS wage microdata (Stage 17).** `python -m embedding_data.acs_wage_microdata` exposes
exactly `build`, `verify` and `compare-runs`, separate from the frozen top-level CLI. Always
pass an explicit `--data-dir`. All three run offline: no `.env`, no credential, no HTTP client
and no upstream builder. `build` takes the Stage 8 run with its detached pin and the Stage 4
codes run with its detached pin. `verify` authenticates the detached pin before it reads any
other file of the run. A bundle lives in `derived/acs/wage-microdata/<RUN_ID>/`:
`acs_wage_persons.parquet`, `inputs.json`, `report.json` and the detached `outputs.json`.
Failure prints only `ACS wage microdata <command> failed: <reason>; run <run_id>; path
<path>` and exits 2. An unequal comparison exits 1. The file is a person-level analysis file,
not a target family. It has one row for each Stage 8 core row with `INCWAGE > 0` (ACS
2023–2024), carries 120 Stage 8 columns and adds 10: `log_wage_2010`, three industry node
columns and six flags. `flag_headline` marks the rows that a panel reads. Person rows never
leave this machine or enter git, and `report.json` holds counts only. naics-embedder may
read the file in place on this machine under its detached pin (R8.1). It only judges and
never trains (R8.4). One exception (owner, 2026-11-23): its selecting part may select which
embedder candidate goes forward. The selected runs are
`stage17_acs_wage_microdata_20261119_r1` and `..._r1_replay`, with detached pins
`6cb253e2e5c2e48a5b31d2790a0378636d3b6ef9197cfb2d33cca2813ac201d1` and
`f4e47d9c2e0d3274bc047372d440d73276df56b627d1d4c7c6da9a939a0658e8`, built from the Stage 8
run `stage8_acs_mapping_20261018_r7` (pin
`1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4`) at commit `a800dd5`
(`dirty: false`). Both pass `verify`, `compare-runs` finds them equal, and the independent
`scripts/reconcile_stage17.py reconcile` is equal. `freeze` and `preservation` of the same
script showed that nothing outside the two runs changed. A change to any file in
`acs_wage_inputs.SOFTWARE_FILES` (this includes `pyproject.toml` and `uv.lock`) makes `verify`
refuse both runs and needs a fresh run ID and new owner gates. Before every commit, full
pytest run and full-data command, run `pgrep -fl
'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` and stop if it prints
anything. Each production write needs the owner's go-ahead and the owner's confirmation that
no Stage 9 freeze window is open: the freeze with the first build, the replay build and any
cleanup of a failed run's leftover staging. The
[Stage 17 finding](specs/findings/naics-evaluation-data-stage-17-findings.md) records the commands,
counts, cost and what is not claimed. The minimum number of headline earners for each
category (O23) is in `specs/findings/v9-acs-wage-minimum-earners.md`. Reads of the file follow
`specs/evaluation-protocol.md`, Section 2 (O24). No read is allowed, and no panel result is
claimed, until the owner names naics-embedder's wage panel spec there (W7).

**USAspending vendor links (roadmap Stage 14).** `python -m
embedding_data.usaspending_vendor_links` exposes seven commands, separate from the frozen
top-level CLI: `acquire-subawards`, `acquire-sam-extract`, `import-subawards`,
`import-sam-extract`, `build`, `verify` and `compare-runs`. Always pass an explicit
`--data-dir`. Only the two `acquire-*` commands use the network, and only
`acquire-sam-extract` reads a key. The other five load no `.env`, read no credential and
construct no HTTP client. Failure prints only `USAspending vendor links <command> failed:
<reason>; run <run_id>; path <path>` to stderr and exits 2. An unequal `compare-runs` exits 1.
README gives the invocations. `build` takes the codes run `stage4_v11_20261013_r2` with its
detached pin, the snapshot and the extract month, reads `naics_nodes.parquet` only, and writes
`derived/usaspending/vendor-links/<RUN_ID>/` (four Parquets, `inputs.json`, `report.json` and
the detached `outputs.json`). Raw files sit under `raw/usaspending/subcontracts/<snapshot>/`
and `raw/sam/entity-extract/public-monthly-v2/<YYYY-MM>/`. Run one acquisition or one
full-data build at a time, because the manifest append has no lock, and run the Stage 9
`pgrep` check before each. A change to any file in `vendor_link_bundle.SOFTWARE_FILES` (this
includes `pyproject.toml` and `uv.lock`) makes `verify` refuse the run.

Readings fixed by the owner or by the real files: an extract line with the wrong field count
is skipped and counted (owner, 2026-11-19, which overrides the spec's rule that it fails the
build). Extract lines end at LF, so the layout note's CRLF is wrong for the delivered file,
and the build drops one CR so that both read. A blank or invalid last update date makes a
firm `dnb_era_record` (D2). A malformed code in a firm's other codes, or a malformed subaward
NAICS, is not counted. `compare-runs` skips `inputs.json` (D3).

The selected run is `stage14_vendor_links_20261122_r2`, with detached pin
`248943dc5603f8e035b0f1c49bf624a36ed702b70eb6b961a35b64ee97c7a2be`, snapshot `2026-11-19` and
extract month `2026-10`, built at commit `1eddb3e` (`dirty: false`). `verify` exits 0, and the
independent `scripts/reconcile_usaspending_vendor_links.py` (standard library and Polars, no
`embedding_data` import) is equal on all 87 checks.
The replay `stage14_vendor_links_20261122_r2_replay`, with detached pin `d08ed4cb396fae172ebde8be65fe6dfc492cb4c2731ad4308cfcf7cd55fd6055`, was
built at commit `3d0c63d` (`dirty: false`) with the same arguments. Both runs pass
`verify`, `compare-runs` finds them equal, and their `inputs.json` files differ only in the
run ID and the execution commit and time. The
[Stage 14 finding](specs/findings/stage-14-usaspending-vendor-links.md) records the commands,
the cost and the limits. The first run, `r1`, is superseded: the
wrapped-ZIP check in `sam_raw.py` changed a hashed file, so `verify` refuses `r1`. Its
`report.json` equals that of `r2`. The registration status and EVS source tallies of the
preflight script close to a domain (`A`, `E`, `A~E`; `D&B`, `E&Y`). The
[Stage 14 findings](specs/findings/naics-evaluation-data-stage-14-findings.md) record the commands,
counts, cost and limits. `vendor_link_pairs.parquet` holds UEI pairs and stays on this
machine. No output may feed embedder training, curriculum, hard-negative mining or model
selection (R8.4). Every target keeps `size_gate_pending`. The headline minimum counts (O26),
one for `supplier_share` and one for `buyer_share`, are in
`specs/findings/v9-usaspending-minimum-counts.md`. Reads of the vendor links follow
`specs/evaluation-protocol.md`, Section 5: they judge only, with the reference and the margin
set inside one opening, and no read is allowed until the owner names the consuming spec there.

**TRI parent links (roadmap Stage 5).** `python -m embedding_data.tri_parent_links` exposes
`acquire`, `import-file`, `build`, `verify` and `compare-runs`, separate from the frozen
top-level CLI. Always pass an explicit `--data-dir`. Only `acquire` uses the network, and it
refuses every EPA file because EPA's endpoint sends no `Content-Length`: the owner downloads
in a browser and `import-file` records the exact bytes. The other four load no `.env`, read
no credential and construct no HTTP client. Failure prints only `TRI parent links <command>
failed: <reason>; run <run_id>; path <path>` and exits 2. An unequal `compare-runs` exits 1.
A bundle lives in `derived/epa_tri/parent-links/<RUN_ID>/` (five Parquets, `inputs.json`,
`report.json` and the detached `outputs.json`). Build scratch in `<RUN_ID>.part/.scratch/`
holds transcoded raw copies with D&B numbers, and the outputs publish none. The selected runs
are `stage5_tri_parent_links_20261121_r1` and `stage5_tri_parent_links_20261121_r1_replay`,
with detached pins `65159b8374d36beec136ae6a7779a5763bf8ced9360e2a365b67b138e10b7f8b` and
`555f6b58099da43c054d828d27048f31a9e992ee32719c7e1462c59b30919cfc`, built from snapshot
`2025-11-05` and codes run `stage4_v11_20261013_r2` (pin
`15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`) at commits `786ebcc` and
`0f517d7` (both `dirty: false`). Both pass `verify`, and `compare-runs` finds them
equal. A change to any file in `tri_bundle.SOFTWARE_FILES` (24 files, including
`pyproject.toml`, `uv.lock` and the shared Stage 4 to 6 modules), the Python build or the
installed distributions makes `verify` refuse both runs. Each production write needs the
owner's go-ahead under README's host rule. The
[Stage 5 finding](specs/findings/stage-5-tri-parent-links.md) records the commands, the cost
and the limits. No output may feed embedder training, curriculum, hard-negative mining or
model selection (R8.4). One exception (owner, P8, 2026-11-23): selection for naics-embedder's
relatedness artifact may read the validation part of the parent links, split by anchor industry.
Reads follow `specs/evaluation-protocol.md`, Section 6, and none is allowed until the owner names
there the relatedness spec's commit that admits TRI (TR8). Every target keeps
`size_gate_pending`. The headline minimum count (O13) is in
`specs/findings/v9-tri-minimum-counts.md`.

**BEA input-output tables (roadmap Stage 15).** `python -m embedding_data.bea_io_tables`
exposes `acquire`, `import-file`, `build`, `verify`, and `compare-runs`. Every command
takes an explicit `--data-dir`. Only `acquire` uses the network. The four offline
commands load no environment file or credentials and construct no HTTP client. Follow
the Stage 9 process check and owner host checkpoint before acquisition or a full build.
The command exits 2 for a failure and prints only
`BEA input-output <command> failed: <reason>; run <run_id>; path <path>`. An unequal
`compare-runs` exits 1.

A bundle under `data/derived/bea/input-output/<RUN_ID>/` has
`bea_io_use_targets.parquet`, `bea_io_codes.parquet`, `bea_io_totals.parquet`,
`inputs.json`, `report.json`, and the detached inventory `outputs.json`.
`bea_io_bundle.SOFTWARE_FILES` includes the registered layout
`src/embedding_data/bea_io_layout.json`, whose SHA-256 is in the software record.
`verify` checks the detached pin and replays from the pinned inputs and software.
The [Stage 15 finding](specs/findings/naics-evaluation-data-stage-15-findings.md) records the
accepted run. BEA evidence is non-headline and carries no `size_gate_pending` flag.
R8.4 excludes the outputs from training, curriculum, hard-negative mining, and model
selection.

**CPS job-change flows (roadmap Stage 11).** `python -m embedding_data.cps_job_flows` exposes
exactly five commands, separate from the frozen top-level CLI: `acquire-references`,
`import-reference`, `build`, `verify` and `compare-runs`. Always pass an explicit `--data-dir`.
Only `acquire-references` uses the network. BLS refuses non-browser clients, so the owner
downloads the two BLS workbooks in a browser and `import-reference` records the exact bytes. The
other four load no `.env`, read no credential and construct no HTTP client, and no command reads
`IPUMS_API_KEY`. A transport failure prints reason `network`, a refused kind stays missing in
`<REFERENCE_ID>.part`. Failure prints only `CPS job flows <command> failed: <reason>; run
<run_id>; path <path>` and exits 2. An unequal `compare-runs` exits 1. `build` reads the two
Stage 7 CPS Parquets and raw deliveries in place, plus the Stage 4, 7 and 8 upstream runs and the
Stage 11 references receipt, each with a detached pin. A bundle lives in
`derived/cps/job-flows/<RUN_ID>/`: six Parquets (`cps_job_flows` in `targets-v1`,
`cps_category_units`, `cps_flow_support`, `cps_flow_replicates`, `cps_flow_diagnostics` and
`cps_linked_pairs`), `inputs.json`, `report.json` and the detached `outputs.json`. Only
`cps_linked_pairs` holds person identifiers (`CPSIDV`). It stays on this machine and never enters
git. Build scratch in `<RUN_ID>.part/.scratch/` holds decompressed raw CSVs and is removed before
publication.

Guard and code rules: industry and occupation each have their own guard. An industry move counts
only when `EMPSAME` reports a different employer, and a same-employer duty change admits an
occupation move only. A difference without it is coding noise and is excluded. The usable-guard
share is in `report.json` only. `strict` needs nonallocation flags at both months. `sensitivity`
admits allocated, edited, longitudinal and unavailable flag evidence and the specials, and it is
the only policy for `asec_retro`. CPS industry `9890` and occupation `9840` are armed-forces
specials. They keep every row, have no candidate or node, and appear only in sensitivity
universes. The meaning of `9890` in ASEC 2026 stays unresolved by owner decision. A delivered
code that is short, padded or unlisted fails the build. `LNKFW1MWT` sits on the earlier month
of a link, so a September to November 2025 two-month link has no linking weight and enters no
flow. Weights are literal factor 1 Decimal sums with `float(S) / k`. The divisor `k` is
fixed at 18 (monthly) and 2 (ASEC).
Monthly standard errors come from a seeded household-cluster bootstrap and are labeled
approximate. ASEC standard errors use the 160 replicate weights.

Software identity: `verify` refuses a bundle if any file in `cps_flow_bundle.SOFTWARE_FILES`
(the measured import closure of `cps_job_flows`, plus `pyproject.toml` and `uv.lock`), the Python
build or an installed distribution differs from the build's record. A change to any of them needs
a fresh run ID and the owner's go-ahead for a new build. The independent
`scripts/reconcile_cps_job_flows.py` imports no `embedding_data` module. It authenticates the
Stage 7 run inventory and the Stage 7 and Stage 8 reference receipts, checks both delivery
records, and refuses duplicate person-months. Its 12 exact checks are
`value_classes`, `x_residuals`, `links`, `guards`, `eligibility`, `targets`, `asec_se`,
`industry_candidates`, `evidence`, `special_diagnostics`, `asec_flags` and
`n_unweighted_distribution`. The independent standard-error check covers ASEC replicate SEs.
The detached verifiers recompute the seeded monthly bootstrap.

Host rule: run one acquisition or one full-data build at a time. Before every commit, full pytest
run, acquisition and full-data command, run `pgrep -fl
'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` and `pgrep -fl
'embedding_data|embedding-data'` and stop on a real hit. Each production write needs the owner's
go-ahead, which also confirms that no Stage 9 freeze window is open. Never delete staging without
it.

The selected runs use reference snapshot `stage11_cps_references_20261124_r1`. Both runs
passed detached verification, and `compare-runs` matched all six tables in schema, values and
row order and matched the reports apart from the run ID. All 12 independent checks passed on
the replay. [CPS replay and acceptance finding](specs/findings/stage-11-cps-job-change-flows.md)

| Run ID | Detached `outputs.json` SHA-256 |
| --- | --- |
| `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `stage11_cps_job_flows_20261124_r1_replay` | `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe` |

R8.4 bars use in embedder training, curriculum, hard-negative mining and model selection.
Every target keeps `size_gate_pending`. The owner adopted descriptive-only use for all ten
groups of these two runs. Descriptive reads follow the CPS job-change flows section of
the shared protocol. A scored panel requires a separate owner decision reopening use,
evidence for an eligibility rule and an approved protocol amendment.
[CPS protocol](specs/evaluation-protocol.md#cps-job-change-flows) ·
[Stage 29 CPS decision](specs/naics-evaluation-data-stage-29-findings.md#1-decision)
