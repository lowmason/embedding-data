# embedding-data

This project builds evaluation data for industry (NAICS), occupation (SOC), and
U.S. geography embeddings. The targets measure which occupations industries
employ, where people work, and how workers move between jobs and places.
The project also plans to prepare independently sourced text paired with NAICS
or SOC codes for training. The embedder projects fit their models.
[Current scope and roadmap](specs/naics-evaluation-data-roadmap.md#current-scope-and-work)

The evaluation-data specification defines the sources, samples and target
tables. The evaluation protocol sets the conditions for using each family.
The [corpus specification](specs/completed/code-text-corpus.md) governs training pairs and source
admission. Benchmark tables and OSHA ITA descriptions stay out of training
under R8.4. [Evaluation-data specification](specs/embedding-evaluation-data-spec.md) ·
[Evaluation protocol](specs/evaluation-protocol.md)

## Current state

The repository currently implements IPUMS ACS and CPS extract definitions,
submission, download, and CSV-to-Parquet conversion, run as the `acs` and `cps`
commands of the `embedding-data` Typer CLI. The `osha` command acquires
every OSHA ITA Form 300A summary file from 2016 on and stacks them into one
establishment-year table, and downloads the case-detail CSV and its dictionary.

The `codes` command builds NAICS 2022 and SOC 2018 classification graphs, full
NAICS concordances, candidate mappings and filing-universe diagnostics in a
separate immutable ITA bundle. The [measured V11 finding](specs/findings/v11-ita-naics-mapping.md)
records the full-data run and its unresolved source codes. Geography references and
the shared target writer are implemented. The [measured Stage 6 finding](specs/findings/stage-6-ita-area-mix-build.md)
records full-data ITA assignment, the 2023 area-mix target and exact cached replay.
Stage 8 ACS code parsing and PUMA allocation are measured and science-sealed;
the [Stage 8 finding](specs/findings/stage-8-acs-codes-area-allocation.md) records
the three profile companions in each of two full-data bundles, replay and independent
reconciliation. Repository completion is recorded in that finding, the
[retired plan](specs/plans/completed/8-acs-codes-area-allocation.md) and the
[archived roadmap](specs/completed/embedding-evaluation-data-spec-roadmap.md).
Stage 9 produced ACS staffing, workplace area mix, commuting and migration targets.
Stage 11 mapped CPS industry and occupation codes, linked person-months and
built job-change flows. The selected CPS bundle and its replay support
descriptive reporting only. [ACS target finding](specs/findings/naics-evaluation-data-stage-9-findings.md) ·
[CPS job-change flows protocol](specs/evaluation-protocol.md#cps-job-change-flows)

Raw downloads are recorded in `data/raw/manifest.jsonl`.
The OSHA case-detail files are acquired but feed no target; the specification's
establishment data are the Form 300A summaries.

The five 2026-10-12 deliveries have now been measured in full, with exact ordered
CSV-to-Parquet parity and aggregate replay. The [Stage 7 finding](specs/findings/stage-7-ipums-extract-verification.md)
records sample/variable acceptance, literal CSV weight storage, the ASEC industry
scheme matrix, missing flag/metadata limits and published employment gaps.
Bundle integrity is verified; conservative machine interpretation fields remain
unresolved where the finding must supply external source review.

## IPUMS recovery and delivered-data verification

`--convert-only` recovers missing Parquets from complete, manifested deliveries
without loading credentials, contacting IPUMS or resubmitting extracts. Pass the
intended root explicitly, particularly in a worktree:

```sh
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data acs core --convert-only --data-dir /Users/lowell/Projects/embedding-data/data
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data cps monthly --convert-only --data-dir /Users/lowell/Projects/embedding-data/data
```

Select one or more existing sets. Omitting sets selects ACS `core`, or both CPS
sets (`monthly` and `asec`). To recover all ACS sets, explicitly pass
`core vintage five_year` before `--convert-only`.
Recovery preflights every selected raw triple and manifest identity before writing.
Existing final Parquets are retained; occupied `.part` paths and symlinks fail.
A unique decompression scratch directory and exclusive `.part` output precede
validated, no-replacement publication. Only owned scratch/partial files are cleaned
on failure. `--dry-run` and CPS `--start` cannot be combined with recovery.
Normal acquisition still submits a new immutable delivery. Recovery was fixture
tested; the Stage 7 production verification used all five existing Parquets.

Public references have a closed registry. Explicit acquisition/import is separate
from offline measurement:

```sh
uv run --locked embedding-data ipums acquire-references NEW_REFERENCE_ID --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data ipums import-reference NEW_REFERENCE_ID KIND /path/to/exact-official-original --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data ipums measure NEW_RUN_ID --references COMPLETE_REFERENCE_ID --selection /path/to/selection.json --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data ipums verify NEW_RUN_ID --outputs-sha256 PRINTED_OUTPUTS_SHA256 --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data ipums measure NEW_REPLAY_ID --references COMPLETE_REFERENCE_ID --selection /path/to/selection.json --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data ipums compare-runs NEW_RUN_ID NEW_REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data
```

The public command `acquire-references` verifies a complete cache without network;
missing originals require explicit acquisition. Only the two registered ACS1
queries use Census credentials (see Public ACS reference access). Other identities
are unauthenticated. The v3 registry contains 27 originals; the exact BLS POST body
is the 28th receipt input, and the generated receipt is the 29th separately
manifested file. Imports preserve original bytes and record local import time as
a retrieval-time proxy. Do not resave workbooks or import HTML challenge pages.

Selection JSON maps all five profile keys to `delivery` and root-relative `parquet`:
`{"acs/core":{"delivery":"usa_00001","parquet":"derived/acs/core/usa_00001.parquet"}}`
is one entry; measurement requires all five. The selected complete example is
`data/derived/ipums/stage7-selection.json`. The finding records both selected r2
runs and their actual detached pins. Verify each run with its own printed pin;
comparison alone does not establish external detached trust.

`measure` checks raw manifest provenance, full delivered schema/value parity,
required names, every numbered replicate, sample/flag coverage, exact decimal
weights, industry membership and published employment gaps. It writes eight
aggregate Parquets and four JSON files in a fresh immutable verification directory.
A full-file mismatch fails publication; failed measurement staging remains for
inspection. Occupied final/staging IDs require a fresh ID, never historical repair.
Changed relevant software or reference schema requires a new snapshot/run selection.
`verify` reports integrity separately from the measurement's `pass`, `fail` or
`unresolved` interpretation status. Do not translate unresolved metadata into success.

For these deliveries, use literal CSV weights without applying DDI decimal
exponents again. ASEC IND/INDLY use the verified 2022 industry scheme in both
2025 and 2026, with 9890 retained outside official lists and its 2026 meaning
unresolved. Raw short codes and Parquet zero-padding, unknown legacy API versions,
QMIGRAT1 gaps/types, guard NIU categories and missing linkage weights remain
explicit. The finding supplies source-backed interpretation; parsers, concordance
mapping, linkage rates, SEs, PUMA allocation and new targets remain later work.

## Classification references and canonical ITA bundles

Use the three registered commands with an explicit data root:

```bash
uv run --locked embedding-data codes acquire --data-dir /Users/lowell/Projects/embedding-data/data
uv run --locked embedding-data codes import-reference soc_2018 /path/to/soc_structure_2018.xlsx --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data codes build NEW_RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked embedding-data audit --data-dir /Users/lowell/Projects/embedding-data/data
```

`acquire` verifies cached originals and downloads only missing references. Missing
BLS originals require `BLS_CONTACT_EMAIL` for the contact-bearing User-Agent.
If Census/BLS/GovInfo blocks access, save the complete official original from its
public download and use `import-reference KIND FILE`; preserve its bytes rather
than resaving a workbook or importing a challenge page. Imports record the official
URL, hash and local import time, flagged as a retrieval-time proxy. Reference
identities and expected counts are registered in `code_references.REGISTRY`.

`build` runs offline from manifested originals and the existing Stage 2 summary.
It refuses stale source/raw parity, malformed codes, corrupt or incomplete
references, and an occupied final or `.part` run name. Choose a fresh ID; never
replace an earlier bundle. Publication under `data/derived/codes/NEW_RUN_ID/`
follows validation in staging. Failed staging remains available for investigation.
Neither the source summary nor Stage 3 verification artifacts are rewritten.
In a restricted workspace prefix commands with
`UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache`; `--offline` prevents uv
resolution downloads and is appropriate once dependencies and originals exist.

The measured `stage4_v11_20261013_r2` bundle uses schema `codes-ita-v1` and retains
all 3,206,055 source rows and original columns, in source order. It remeasures
reviewed code `ccd138f` after a CLI workbook-error diagnostic fix; the earlier
`stage4_v11_20261013` bundle remains byte-identical. Its 69,035
unresolved rows remain explicit; 373 unknown-vintage rows have supported
candidate unions, which never assert a canonical scalar even when singleton.
Crosswalk flags persist for singleton mappings. Nullable filing flags retain
candidate disagreement; rule-reference ambiguity and legacy-label provenance
remain independent of the final outcome. Filing periods use the nominal year-plus-one
cycle because actual submission dates are unavailable. These diagnostics describe
the filing universe and do not establish that an observed filing was improper.

`inputs.json` pins raw/source/code/lock provenance and dependency versions;
`report.json` provides aggregate diagnostics and exact schemas; `outputs.json`
checksums all twelve Parquet tables and both other JSON files, excluding itself.
The [finding](specs/findings/v11-ita-naics-mapping.md) lists every filename,
checksum, mapping state and limitation. Relatedness remains observed: no targets
are inferred from classification edges, and this ITA source exception does not
relax ACS/CPS parsing or later headline-target inclusion requirements.

## Geography reference bundles

`geography acquire` verifies every registered destination before downloading missing
official Census originals. HUD 2025Q4 is imported separately when absent:

```bash
uv run embedding-data geography import-reference hud_2025q4 ZIP-COUNTY_122025.xlsx --data-dir data
uv run embedding-data geography acquire --data-dir data
uv run --offline --locked embedding-data geography build NEW_RUN_ID --data-dir data
```

Use the intended data root explicitly when running from a worktree. Existing originals,
final run names and `.part` names are immutable. Cached acquisition makes no HTTP request;
build is offline and refuses missing or changed manifested inputs. Changed original bytes
require a distinct source identity and recorded decision.

Each `derived/geography/<run_id>/` bundle contains six Parquets: `geography_nodes`,
`geography_edges`, `county_reference`, `cbsa_reference`, `hud_zip_county`, and
`hud_zip_lookup`, plus `inputs.json`, `report.json`, and detached `outputs.json`.
Select a complete run explicitly and verify its inventories; there is no latest alias.
The [production finding](specs/findings/stage-5-geography-reference-build.md) records
the selected run, original hashes, schemas, counts and limitations.

Administrative nodes use the 2025 frame. Both July 2023 metropolitan and micropolitan
CBSA memberships are present; counties outside all CBSAs remain in the county reference.
Administrative edges and county-to-CBSA edges are separate typed relationships. HUD
2025Q4 retains all candidates and ZIPs, including zero-business ZIPs. Only an original,
compatible positive singleton is eligible for fallback; a dominant share is diagnostic.
Missing ZIPs differ from present all-zero ZIPs. The Stage 6 commands below use these references for assignment; PUMA
allocation remains planned; these references do not assert historical address geography.

## ITA assignment and 2023 area-mix targets

The reviewed command surface separates offline preparation, explicit public Census
acquisition and offline target construction. Always name the real root in a worktree:

```bash
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data targets prepare-ita stage6_ita_assignment_20261014_1000_csv --codes-run stage4_v11_20261013_r2 --geography-run stage5_geography_20261014 --data-dir /Users/lowell/Projects/embedding-data/data
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data targets acquire-ita stage6_ita_assignment_20261014_1000_csv --data-dir /Users/lowell/Projects/embedding-data/data
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data targets build-ita stage6_ita_assignment_20261014_1000_csv stage6_ita_area_mix_20261014_1000_csv --year 2023 --data-dir /Users/lowell/Projects/embedding-data/data
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked embedding-data targets build-ita stage6_ita_assignment_20261014_1000_csv stage6_ita_area_mix_20261014_1000_csv_replay --year 2023 --data-dir /Users/lowell/Projects/embedding-data/data
```

`uv --offline` prevents package fetching; `acquire-ita` still deliberately makes
Census HTTP calls. Preparation and build make no downloads and use no credentials.
One preparation freezes the full 2016–2025 source-row index, distinct submitted
address requests and software inventories under
`derived/osha/assignment-inputs/<assignment_run_id>/`. Acquisition is sequential,
with the existing 600-second client timeout. It stores catalogs, raw responses and
receipts under `raw/references/census-geocoder/ita-assignment/<assignment_run_id>/`.
After a transport or validation failure, inspect the failure and explicitly rerun
the same acquisition command to resume from verified completed batches. Do not
alter requests, substitute frames or add blind retries. Changed preparation or
assignment software/dependencies require a new preparation selection.

Stage 6 preparation partitions requests into batches of at most 1,000 records;
Stage 3's default and the Census service maximum remain 10,000. Execution correction
D5 adds backslash escaping to Stage 6's headerless UTF-8 CSV while retaining doubled
quotes and field order (ID, street, city, state, ZIP). Logical submitted strings,
request IDs and source-row mappings are unchanged. The wire bytes double literal
backslashes; requests without them remain byte-identical. The measured prior request
inventory contains 42 literal backslashes across 29 batches.

The selected production run uses the fresh `_1000_csv` preparation above.
These are the commands that produced it; the existing immutable run names must not
be overwritten or rerun as new preparations. Preserve both
`stage6_ita_assignment_20261014` and
`stage6_ita_assignment_20261014_1000`, including the latter's 283 completed raw batches,
with their original software and bytes. Never edit or reinterpret those frozen runs,
or import cached or diagnostic responses into the new acquisition. The measured
1,113,538 distinct requests produced 1,114 completed fresh batches (1,113 of 1,000
plus 538); these are batch counts, not total HTTP calls. Sequential execution,
Current options, the 600-second timeout and explicit verified resume are unchanged.
The [measured finding](specs/findings/stage-6-ita-area-mix-build.md) records the exact
preparation/first/replay detached pins, source and software inventories, 3,206,055
preserved source rows, 126,958 target cells and 324,191 eligible 2023 records.
Both public verifiers and exact ordered four-table replay passed; the 3,069 county
denominators include four zero-eligible counties with no target cells. Final
repository checks and reviews are tracked separately in that finding.

Run IDs are immutable: occupied final or `.part` names fail. Inspect interrupted
staging and choose an explicit fresh ID; never overwrite an existing run. Selected
upstream runs have pinned detached `outputs.json` hashes. Alternate upstream runs
require `--codes-outputs-sha256 SHA256` and/or
`--geography-outputs-sha256 SHA256` on `prepare-ita`, paired with their explicit
`--codes-run` and `--geography-run` IDs. Never rebuild the source summary, run
verification `sample`, or change earlier bundles to prepare these commands.

Each target bundle under `derived/targets/<target_run_id>/` has exactly seven files:
`ita_county_assignments.parquet`, `ita_area_mix.parquet`,
`county_denominators.parquet`, `target_flag_counts.parquet`, `inputs.json`,
`report.json` and `outputs.json`. Assignments preserve the 38 canonical columns,
source order and every submitted record, including duplicates and repeated IDs.
The unique grain is `source_row`; an ID is not a confirmed unique establishment.
The common administrative county frame is 2025; CBSA membership is July 2023,
HUD is 2025Q4, and Census Current address data remain mutable across batches.
These frames do not reconstruct historical geography.

Only `--year 2023` is supported for targets. Each eligible submitted record counts
one, using a valid native six-digit NAICS 2022 industry and an adopted compatible
county assignment. Census exact assignment takes precedence; compatible HUD
original positive singletons are allowed and flagged. Crosswalked, unresolved or
ambiguous industry values and unassigned geography are excluded. Employment,
hours and nullable filing-rule flags remain diagnostics, never target filters.

The 16-column `targets-v1` schema carries typed county/industry units, metadata,
`value`, null `se`, `se_method='none'`, support counts and sorted flags. Observed
cell shares divide eligible cell counts by eligible county counts; no synthetic
zero cells or minimum count gate is applied. `n_unweighted` and `n_weighted` are
cell supports. County denominators retain assigned, eligible and excluded-industry
counts, including counties with zero eligible records. Flag counts record positive
true/null support for each numerator and denominator; labels such as
`numerator:flag_assignment_hud:true` indicate some support, not that all records
carry the flag. Every target keeps `size_gate_pending`. The V9 headline minimum for
this family is in `specs/findings/v9-ita-naics-minimum-counts.md`.

This is conditional on a program-selected filing universe with unvalidated
reported employment and preserved duplicate multiplicity. Coverage establishes
neither county accuracy nor representativeness of all establishments. Inputs and
reports record citations, hashes, versions and disjoint coverage alongside
overlapping diagnostics. `outputs.json` hashes the other six files; its checksum
is detached. Cached replay must match ordered logical rows and canonical JSON
apart from documented run IDs, creation times and consequential inventories.
Physical Parquet hashes describe each particular serialization.

Reads of the 2023 area mix follow [the evaluation protocol](specs/evaluation-protocol.md),
Section 4. It may train only naics-embedder's relatedness embedding, never judges or
selects it, and trains only after R8.4 is amended.

## ITA establishment targets (Stage 10)

Stage 10 builds three products from data that is already on disk. The
establishment-link table links establishment records across filing years. The
text–code pair tables pair each employer's own industry text with every candidate
NAICS 2022 code path. The co-ownership target measures how often one EIN operates
establishments in two NAICS 2022 industries in the same year. It is the only
`targets-v1` family in this stage. The [stage spec](specs/completed/ita-establishment-targets.md)
defines all three.

The standalone module `embedding_data.ita_establishment_targets` has five commands.
It is separate from the top-level `embedding-data` CLI. Every command requires an
explicit `--data-dir`. Only `acquire-references` uses the network. The other four
commands load no `.env` file, read no credentials and construct no HTTP client.
No command runs an upstream builder or rewrites an earlier bundle.

| Command | Network | Purpose |
| --- | --- | --- |
| `acquire-references` | Yes | Download the missing Census NAICS index originals |
| `import-reference KIND FILE` | No | Register an index original that the owner downloaded |
| `build RUN_ID --codes-run ID --codes-outputs-sha256 PIN` | No | Build one immutable bundle |
| `verify RUN_ID --outputs-sha256 PIN` | No | Authenticate the detached pin, then recompute and compare every table |
| `compare-runs FIRST SECOND` | No | Compare two bundles exactly, table by table and report by report |

The production commands select the Stage 4 codes run `stage4_v11_20261013_r2` and its
detached `outputs.json` pin. Replace `RUN_ID` and `REPLAY_ID` with fresh run IDs.
Replace `RUN_PIN` and `REPLAY_PIN` with the `outputs_sha256` values that the two
builds print:

```bash
uv run --locked python -m embedding_data.ita_establishment_targets acquire-references --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets import-reference KIND /path/to/exact-official-original --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets build RUN_ID --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets build REPLAY_ID --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets verify RUN_ID --outputs-sha256 RUN_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets verify REPLAY_ID --outputs-sha256 REPLAY_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.ita_establishment_targets compare-runs RUN_ID REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data
```

`KIND` is `naics_index_2012`, `naics_index_2017` or `naics_index_2022`. In a
restricted workspace, put `UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache` before
each command. `uv --offline` stops only package downloads. It does not stop the Census
requests of `acquire-references`.

The registry pins the size and SHA-256 of each index original.
`acquire-references` downloads only the missing originals into `raw/references/naics/`,
beside the NAICS structure files, and records each one in the raw manifest. If Census
refuses the download, save the official original by hand and register it with
`import-reference`. The import keeps the exact bytes and records the local import time
as a flagged retrieval-time proxy. Existing originals are never downloaded again or
replaced. Changed Census bytes or a failed parse stop the command and need an owner
decision. Each index file ends with 25 cross-reference rows whose code is `******`
(decision D2). The parser keeps them with the delivered code and counts them. Their
entries take part in the copied-index flags.

Success prints one JSON line with sorted keys and exits 0. `acquire-references` prints
the data-relative paths of the three originals. `import-reference` prints the
data-relative path of one original. `build` prints the run ID, the run directory and
the detached `outputs_sha256`. Save that output outside the bundle. `compare-runs`
exits 1 when the bundles differ. Any failure prints one fixed line to stderr and
exits 2:

```text
ITA establishment <command> failed: <reason>; run <run_id>; path <path>
```

The reason is `validation`, `filesystem`, `network` or `unexpected`. For
`acquire-references` and `import-reference`, the run ID is `-` and the path is
`raw/references/naics`. For `compare-runs`, the line names both run IDs and both run
directories, separated by a comma. The line never holds exception text, EINs, names
or addresses.

Each run lives in `data/derived/osha/establishment-targets/<RUN_ID>/`. A bundle holds
eight Parquet tables and three JSON files:

| File | Contents |
| --- | --- |
| `ita_establishment_links.parquet` | Link table |
| `ita_text_pairs.parquet` | Text–code pairs |
| `ita_text_pair_codes.parquet` | Codes of each pair |
| `ita_text_pair_members.parquet` | Record-to-pair membership |
| `naics_2022_paths.parquet` | Stage 4 code paths that the pair codes reference |
| `ita_co_ownership.parquet` | `targets-v1` rows, written by the shared target writer |
| `co_ownership_marginals.parquet` | Industry marginals |
| `co_ownership_support.parquet` | Support of each directed cell |
| `inputs.json` | Selection and provenance |
| `report.json` | Accounting, reproductions, distributions and limits |
| `outputs.json` | Detached inventory of the other ten files |

`outputs.json` records the byte size, SHA-256, row count and exact schema of each
Parquet and the hash of both other JSON files. It excludes itself, so its checksum is
the detached pin. `inputs.json` records the codes run and its pin, the source hashes,
the raw citations, the five contract versions and the software identity. `verify`
requires the executing software to equal the recorded software. `compare-runs` shows
exact replay only. It does not establish trust, so verify each run with its own pin.

`build` stages into an exclusive `<RUN_ID>.part` directory. Its scratch files stay in
`<RUN_ID>.part/.scratch/`. A build writes nothing under the data root outside its own
run. The source check (`check_source`) and `verify` write their work files to system
temporary directories. `build` rechecks its pinned inputs and its software just before
publication, then renames the directory. An existing final or `.part` name fails the
run. A later run never reuses, overwrites or deletes it. A failed build removes only
its own staging directory. A killed build can leave a `<RUN_ID>.part` directory.
Choose a fresh run ID, and get the owner's go-ahead before you clean up any leftover
staging (gate 4).

The build reproduces the adopted V1 and V2 tables of the
[V1–V3 finding](specs/findings/v1-v3-ita-verification.md) exactly. V1 holds the
record and description counts by filing year. V2 holds the link counts before conflict
handling, for all ten year pairs. The expected values are integer constants in
`ita_establishment_expected`, and a unit test checks them against the finding's
tables. A mismatch fails the build. The gate applies when the Stage 4 bundle cites the
adopted Stage 2 summary, `derived/osha/ita_300a_summary.parquet` with SHA-256
`6335cda7adb40a41c4a11d57d22048999449ac8d078a2ec0291f0198cd9136a8`. Then the V1 and V2
constants and all 3,206,055 source records are mandatory, and the build also requires
the production index registry. Any other source needs explicit expectations through
the Python API, which only tests use. The command group therefore cannot build a
bundle from a different source. `report.json` records the basis.

Four steps write to the production data root. Each one needs the owner's go-ahead
first:

1. The index acquisition or import.
2. The first full-data build.
3. The replay build.
4. Any cleanup of a failed run's leftover staging.

Each time, the owner confirms that no Stage 9 freeze window is open. Stage 9
full-data acceptance shares this host and this data root. Its preservation check
fails on a new file under `data/raw` or `data/derived` that appears after its freeze,
and Stage 10 cannot see that window. Before each commit, full test run and full-data
command, run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`.
If it prints anything, stop. Stage 10 never reads or writes Stage 9 paths, plans,
probes or evidence. Code, tests and fixture runs use temporary data roots and need no
go-ahead.

ITA is a program-selected filing population, so no product here represents all
establishments or firms. Codes are self-reported and unvalidated, so a pair is a noisy
label. Copied-text flags catch exact normalized identity only. `report.json` lists all
the limits of the stage spec. Under R8.4, no Stage 10 output may feed embedder
training, curriculum, hard-negative mining or model selection. The owner's amendment
of 2026-11-18 to the stage spec makes one exception. Selection may read the validation
part of the text–code pairs, which are split by `description_key`. The sealed part
only judges, and no pair trains. Reads of the text–code pairs follow
[the evaluation protocol](specs/evaluation-protocol.md), Section 1. A family with no
section there is not scored. Selection for naics-embedder's relatedness artifact may
also read the validation part of co-ownership, split by anchor industry (owner,
2026-11-23). Reads of co-ownership follow Section 3 of the protocol. The link table keeps
the full exclusion.

The tests and the fixture chain show software readiness only. Fixture results are
never benchmarks. The measured production runs are
`stage10_ita_establishment_20261116_r1` (the first run) and
`stage10_ita_establishment_20261116_r1_replay`. Their detached pins, which `verify` needs
as `--outputs-sha256`, are
`e19b0d58f61f106c3994aa6fe51f4fb71244188145dd90f8cccaa8dc8a8b09df` and
`e38e820b6e999f751687918d8f578b0f9d69ce145bbcb672b966a19a78d536a4`. Both pass `verify`
with the basis `adopted_v1_v3_finding`, and `compare-runs` finds them equal. The
[Stage 10 finding](specs/findings/stage-10-ita-establishment-targets.md) records the exact
commands, the counts, the cost and what is not claimed.

## TRI parent links (roadmap Stage 5)

Stage 5 builds two evidence tables from the EPA Toxics Release Inventory (TRI). TRI is
a program-selected list of facilities that meet EPA's reporting criteria. It is not a
frame of all establishments or firms. Each facility reports one primary NAICS 2022
code. EPA also names the standardized highest-level U.S. parent of each facility. A
facility with no parent is its own owner. The window is reporting years 2022 to 2024.
Federal facilities stay out of the headline cells.

- **O7** is the use "peer and competitor detection". It reads the parent-link target
  table. For two industries, that table gives the share of owners in one industry that
  also run a facility in the other in the same year. Its rows use the shared
  `targets-v1` contract.
- **O8** is the use "holding-company classification". It reads the parent-industry
  table. That table lists the NAICS 2022 industries of each parent's facilities.

The [stage spec](specs/completed/tri-parent-links.md) defines both tables.

The standalone module `embedding_data.tri_parent_links` has five commands. It is
separate from the top-level `embedding-data` CLI. Every command requires an explicit
`--data-dir`.

| Command | Network | Purpose |
| --- | --- | --- |
| `acquire` | Yes | Download the window's U.S. basic data files |
| `import-file YEAR FILE --processed-as-of DATE` | No | Register an owner-downloaded file |
| `build RUN_ID --codes-run ID --codes-outputs-sha256 PIN --processed-as-of DATE` | No | Build one immutable bundle |
| `verify RUN_ID --outputs-sha256 PIN` | No | Authenticate the pin, then recompute and compare every table |
| `compare-runs FIRST SECOND` | No | Exact logical comparison of two bundles, omitting run ID and time |

Only `acquire` uses the network. The other four commands load no `.env` file, read no
credentials and construct no HTTP client. They run no upstream builder and rewrite no
earlier bundle. `DATE` is the "processed as of" date that EPA states for its files. Write
`DATE` in ISO form, `YYYY-MM-DD`, for example `2025-11-05`. Each raw file lives in
`raw/epa_tri/basic/<RY>/<DATE>/`, where `<RY>` is the reporting year. So a later EPA
snapshot lands beside the earlier one. `YEAR` is 2022, 2023 or 2024.

EPA's current endpoint sends no `Content-Length` header, so `acquire` refuses every EPA
file. Download each file in a browser and register it with `import-file`. A refused
`acquire` can leave an empty `raw/epa_tri/basic/<RY>/<DATE>/` directory. `import-file`
fills it.

Success prints one JSON line with sorted keys and exits 0. `acquire` prints the
data-relative paths of the raw files. `import-file` prints the data-relative path of one
raw file. `build` prints the run ID, the data-relative run directory and the detached
`outputs_sha256`. That value is the SHA-256 of the bundle's `outputs.json`. Save it
outside the bundle. `compare-runs` exits 1 when the bundles differ. Any failure prints
one fixed line to stderr and exits 2:

```text
TRI parent links <command> failed: <reason>; run <run_id>; path <path>
```

The reason is `validation`, `filesystem`, `network` or `unexpected`. For `acquire` and
`import-file`, the run ID is `-` and the path is `raw/epa_tri/basic`. For `build` and
`verify`, the path is `derived/epa_tri/parent-links/<run_id>`. For `compare-runs`, the
line names both run IDs and both paths, separated by a comma. Every path is relative to
`--data-dir`. The line never holds exception text or row content.

The production commands select the Stage 4 codes run `stage4_v11_20261013_r2` and its
detached `outputs.json` pin. Replace `RUN_ID` with a fresh run ID. It must match
`[A-Za-z0-9][A-Za-z0-9_-]*`. Replace `DATE` with the snapshot date of the raw files.
Replace `RUN_PIN` with the `outputs_sha256` value that `build` prints. Replace
`OTHER_RUN_ID` with the ID of a second published run.

1. Get the three raw files. Download them:

   ```bash
   uv run --locked python -m embedding_data.tri_parent_links acquire --data-dir /Users/lowell/Projects/embedding-data/data
   ```

   Or register each file that the owner downloaded in a browser. `import-file` keeps the
   exact bytes and records the local import time as a flagged retrieval-time proxy:

   ```bash
   uv run --locked python -m embedding_data.tri_parent_links import-file YEAR /path/to/exact-epa-file --processed-as-of DATE --data-dir /Users/lowell/Projects/embedding-data/data
   ```

2. Build one bundle:

   ```bash
   uv run --locked python -m embedding_data.tri_parent_links build RUN_ID --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --processed-as-of DATE --data-dir /Users/lowell/Projects/embedding-data/data
   ```

3. Verify it with its detached pin:

   ```bash
   uv run --locked python -m embedding_data.tri_parent_links verify RUN_ID --outputs-sha256 RUN_PIN --data-dir /Users/lowell/Projects/embedding-data/data
   ```

4. Compare two published runs exactly:

   ```bash
   uv run --locked python -m embedding_data.tri_parent_links compare-runs RUN_ID OTHER_RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data
   ```

Existing raw files are never downloaded again or replaced. Each run lives in
`data/derived/epa_tri/parent-links/<RUN_ID>/`. A bundle holds five Parquet tables and
three JSON files:

| File | Contents |
| --- | --- |
| `tri_parent_links.parquet` | O7 rows, written by the shared target writer |
| `tri_parent_link_marginals.parquet` | Owner counts of each industry |
| `tri_parent_link_support.parquet` | Owner counts of each target cell |
| `tri_parent_industries.parquet` | O8 rows |
| `tri_facility_years.parquet` | One row per facility-year |
| `inputs.json` | Selection and provenance |
| `report.json` | Accounting, distributions and limits |
| `outputs.json` | Detached inventory of the other seven files |

`outputs.json` records the byte size, SHA-256, row count and exact schema of each
Parquet and the hash of both other JSON files. It excludes itself, so its checksum is
the detached pin. `verify` requires the executing software to equal the recorded
software. `compare-runs` shows exact replay only. It does not establish trust, so verify
each run with its own pin.

`build` stages into an exclusive `<RUN_ID>.part` directory. Its scratch files hold
transcoded copies of the raw files. They stay in `<RUN_ID>.part/.scratch/` and are
removed before publication. `build` rechecks its pinned inputs and its software just
before it renames the directory. An existing final or `.part` name fails the run. A later
run never reuses, overwrites or deletes it. A failed build removes only its own staging
directory. A killed build can leave a `<RUN_ID>.part` directory. Choose a fresh run ID.
Get the owner's go-ahead before you clean up any leftover staging.

Production writes share this host and this data root with other stages. The host rule
has five parts:

1. Run one acquisition at a time, because the manifest append has no lock. Run one
   full-data build at a time.
2. Before each acquisition and each full-data build, run
   `pgrep -fl 'embedding_data|embedding-data'` and show the owner its full output. It can
   match editors or agents whose command line holds the project path. The owner judges.
   Stop if it shows another acquisition or build.
3. Also run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`.
   Stop if it prints anything.
4. The owner confirms that no other stage's acquisition or build is running. The owner
   also confirms that no Stage 9 freeze window is open. That window is a time when Stage 9
   acceptance holds a frozen inventory of `data/raw` and `data/derived`. Its preservation
   check fails on a new file there that no manifest append explains. A recorded TRI raw
   file passes it. A TRI bundle or a leftover `.part` directory fails it.
5. Each production write needs the owner's go-ahead first. That covers each file fetch or
   import, the build, and any cleanup of a failed run's staging.

Code, tests and fixture runs use temporary data roots and need no go-ahead.

TRI is a program-selected population, mostly industrial, so no table here represents all
establishments or firms. Codes are self-reported and unvalidated. `report.json` lists
all the limits of the stage spec. R8.4 is the source-spec rule that benchmark tables
never become embedder training data. Under R8.4, no TRI table may feed embedder training,
curriculum, hard-negative mining or model selection. One exception (owner, 2026-11-23):
selection for naics-embedder's relatedness artifact may read the validation part of the
parent links, split by anchor industry. Reads follow
[the evaluation protocol](specs/evaluation-protocol.md), Section 6, and none is allowed until
the owner names there the relatedness spec's commit that admits TRI. TRI parent links and ITA
co-ownership measure close relations, so neither should judge an embedding that the
other trained.

The tests and the fixture chain show software readiness only. Fixture results are never
benchmarks. The measured production runs are `stage5_tri_parent_links_20261121_r1` (the
first run) and `stage5_tri_parent_links_20261121_r1_replay`. Their detached pins, which
`verify` needs as `--outputs-sha256`, are
`65159b8374d36beec136ae6a7779a5763bf8ced9360e2a365b67b138e10b7f8b` and
`555f6b58099da43c054d828d27048f31a9e992ee32719c7e1462c59b30919cfc`. Both
pass `verify`, and `compare-runs` finds them equal. The first run's counts are in
`specs/findings/naics-evaluation-data-stage-5-findings.md`. The
[Stage 5 finding](specs/findings/stage-5-tri-parent-links.md) records the replay, the exact
commands, the cost and what is not claimed.
[The V9 TRI decision](specs/findings/v9-tri-minimum-counts.md) sets the headline minimum count
for `tri_parent_links` (O13). A row meets the gate when its `n_unweighted` is at least the
minimum. The published targets keep `size_gate_pending`.

## ACS wage microdata (Stage 17)

Stage 17 builds one person-level analysis file from the selected Stage 8 core table. It is
not a target family. Each row is a person in ACS 2023 or 2024 with `INCWAGE > 0`, in Stage 8
source order. The file carries 120 Stage 8 columns and adds 10: `log_wage_2010`
(the natural log of `INCWAGE_CPIU_2010`), `industry_node_code`,
`industry_delivered_node_code`, `industry_node_level` and six flags. `industry_node_level` is
the level of the join node in `industry_node_code`, not the level of the delivered node
(owner, 2026-11-19). `flag_headline` marks the
rows that a panel reads: no allocated value in the nine headline fields, full time and full
year, a wage or salary employee, and no shared industry node. The file keeps the rows that are
not headline, so a panel can report what each exclusion does. The [stage
spec](specs/completed/acs-wage-microdata.md) defines every column and rule.

The standalone module `embedding_data.acs_wage_microdata` has three commands. It is
separate from the top-level `embedding-data` CLI. Every command requires an explicit
`--data-dir` and runs offline. No command loads a `.env` file, reads a credential,
constructs an HTTP client or runs an upstream builder. No command rewrites a Stage 8 or an
earlier bundle.

| Command | Purpose |
| --- | --- |
| `build RUN_ID --mapping-run ID --mapping-outputs-sha256 PIN --codes-run ID --codes-outputs-sha256 PIN` | Build one immutable bundle |
| `verify RUN_ID --outputs-sha256 PIN` | Authenticate the detached pin, then recompute and compare the table |
| `compare-runs FIRST SECOND` | Compare two bundles exactly, table by table and report by report |

The production commands select the Stage 8 run `stage8_acs_mapping_20261018_r7` and the
Stage 4 codes run `stage4_v11_20261013_r2`, each by its detached `outputs.json` pin. Replace
`RUN_ID` and `REPLAY_ID` with fresh run IDs. Replace `RUN_PIN` and `REPLAY_PIN` with the
`outputs_sha256` values that the two builds print:

```bash
uv run --offline --locked python -m embedding_data.acs_wage_microdata build RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a
uv run --offline --locked python -m embedding_data.acs_wage_microdata verify RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data --outputs-sha256 RUN_PIN
uv run --offline --locked python -m embedding_data.acs_wage_microdata build REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a
uv run --offline --locked python -m embedding_data.acs_wage_microdata verify REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data --outputs-sha256 REPLAY_PIN
uv run --offline --locked python -m embedding_data.acs_wage_microdata compare-runs RUN_ID REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data
```

Success prints one JSON line with sorted keys and exits 0. `build` prints the run ID, the run
directory and the detached `outputs_sha256`. Save that output outside the bundle. `verify`
prints the run ID, both upstream run IDs, the row and headline-row counts and the pin.
`compare-runs` prints `equal`, `report_equal`, a table block and `trust_established`. It
exits 1 when the bundles differ. It shows exact replay only, so verify each run with its own
pin. Any failure prints one fixed line to stderr and exits 2:

```text
ACS wage microdata <command> failed: <reason>; run <run_id>; path <path>
```

The reason is `validation`, `filesystem` or `unexpected`. For `compare-runs`, the line names
both run IDs and both run directories, separated by a comma. The line never holds exception
text, wage values or person rows. A wage that is zero, negative, not finite or null after
the CPI adjustment, and an `INCWAGE` code of 999998 or 999999 on an earner row, fail the
build with `validation` and publish nothing.

Each run lives in `data/derived/acs/wage-microdata/<RUN_ID>/`. A bundle holds one Parquet
table and three JSON files:

| File | Contents |
| --- | --- |
| `acs_wage_persons.parquet` | The person-level table, 130 columns |
| `inputs.json` | Selection, upstream pins, rules and software identity |
| `report.json` | Aggregate counts only: the funnel, each category and year, the flags |
| `outputs.json` | Detached inventory of the other three files |

`outputs.json` excludes itself, so its checksum is the detached pin. `verify` requires the
executing software to equal the recorded software. A change to any file in
`acs_wage_inputs.SOFTWARE_FILES`, `pyproject.toml` or `uv.lock` makes `verify` refuse the
run, and a new run needs a fresh run ID. `build` reads the Stage 8 core table in place,
through a lazy scan, and stages into an exclusive `<RUN_ID>.part` directory. An existing
final or `.part` name fails the run. A later run never reuses, overwrites or deletes it. A
failed build removes only its own staging directory. A killed build can leave a
`<RUN_ID>.part` directory. Choose a fresh run ID, and get the owner's go-ahead before you
clean up any leftover staging.

The independent script `scripts/reconcile_stage17.py` imports no `embedding_data` module.
`reconcile --data-dir ROOT --run RUN_ID --outputs-sha256 PIN` joins every row to its Stage 8
row through `source_row`, compares every carried column, recomputes the ten new columns and
checks the node rule against the Stage 4 tables. `freeze --data-dir ROOT --control-dir DIR`
and `preservation --data-dir ROOT --control-dir DIR --freeze-sha256 PIN --runs FIRST,REPLAY`
show that the runs wrote nothing outside their own directories. The control directory is
`derived/acs/wage-microdata-controls/<FIRST_RUN_ID>`.

Three steps write to the production data root. Each one needs the owner's go-ahead first:

1. The freeze and the first full-data build.
2. The replay build.
3. Any cleanup of a failed run's leftover staging.

Each time, the owner confirms that no Stage 9 freeze window is open and that no other
stage's acquisition or full-data build is running. Stage 17's own preservation window opens
at the freeze and closes at the preservation check. Before each commit, full test run and
full-data command, run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`.
If it prints anything, stop. Code, tests and fixture runs use temporary data roots and need
no go-ahead.

The file is a person-level analysis file. Person rows never leave the machine that built it
and never enter a repository. naics-embedder may read the file in place on that machine
under its detached pin (R8.1). The reader's results for single persons are bound by the same
rule. Only aggregate scores and decisions are shared. Under R8.4 the file only judges and
never trains, with one exception (owner, 2026-11-23): its selecting part may select which
embedder candidate goes forward. The tests and the fixture chain show software readiness
only. Fixture results are never benchmarks. [The V9 ACS wage decision](specs/findings/v9-acs-wage-minimum-earners.md)
sets the minimum number of headline earners for each category (O23). Reads of the file follow
[the evaluation protocol](specs/evaluation-protocol.md), Section 2 (O24). No read is allowed
until the owner names naics-embedder's wage panel spec there (W7).

The measured production runs are `stage17_acs_wage_microdata_20261119_r1` (the first run)
and `stage17_acs_wage_microdata_20261119_r1_replay`. Their detached pins, which `verify`
needs as `--outputs-sha256`, are
`6cb253e2e5c2e48a5b31d2790a0378636d3b6ef9197cfb2d33cca2813ac201d1` and
`f4e47d9c2e0d3274bc047372d440d73276df56b627d1d4c7c6da9a939a0658e8`. Both pass `verify`, and
`compare-runs` finds them equal. The
[Stage 17 finding](specs/findings/naics-evaluation-data-stage-17-findings.md) records the exact
commands, the counts, the cost and what is not claimed.

## USAspending vendor links (roadmap Stage 14)

Stage 14 builds the evidence for use case O6, KYB (know your business) and anomaly detection.
It relates NAICS 2022 industries as supplier and buyer through federal contract subawards.
A federal prime contractor reports each subcontract that it awards. USAspending.gov publishes
those reports. The build joins each firm to its SAM.gov registration by the UEI, the
12-character Unique Entity ID of a registrant. The firm's primary NAICS 2022 code in SAM.gov
gives its industry. The [stage spec](specs/completed/usaspending-vendor-links.md) defines every rule.

The one `targets-v1` family is `vendor_links`. Each cell is a supplier industry and a buyer
industry. `supplier_share` is the share of subcontractor firms in the supplier industry that
work for a prime in the buyer industry. `buyer_share` is the share of prime firms in the buyer
industry that use a subcontractor in the supplier industry. Each firm counts once. The window
is federal fiscal years 2024 to 2026, by subaward action date. Only contract subawards count.
Links inside one corporate group do not count. A bundle holds four Parquet tables,
`inputs.json`, `report.json` and the detached `outputs.json`.

The standalone module `embedding_data.usaspending_vendor_links` has seven commands. It is
separate from the top-level `embedding-data` CLI. Every command requires an explicit
`--data-dir`.

| Command | Network | Key | Purpose |
| --- | --- | --- | --- |
| `acquire-subawards FY --snapshot DATE` | Yes | No | Download one fiscal year of contract subawards |
| `acquire-sam-extract --month YYYY-MM` | Yes | Yes | Download one public monthly extract |
| `import-subawards FY FILE --snapshot DATE` | No | No | Register a subaward file that the owner downloaded |
| `import-sam-extract FILE --month YYYY-MM` | No | No | Register an extract that the owner downloaded |
| `build RUN_ID --codes-run ID --codes-outputs-sha256 PIN --snapshot DATE --sam-month YYYY-MM` | No | No | Build one immutable bundle |
| `verify RUN_ID --outputs-sha256 PIN` | No | No | Authenticate the detached pin, then recompute and compare every table |
| `compare-runs FIRST SECOND` | No | No | Compare two bundles exactly, table by table and report by report |

Two commands use the network. `acquire-subawards` needs no key. `acquire-sam-extract` is the
only command that reads the SAM.gov key. The other five commands load no `.env` file, read no
credential, construct no HTTP client and run no upstream builder. Never run either
acquisition command unless the owner asks.

Success prints one sorted JSON line. A failure prints one fixed line to stderr and exits 2:

```text
USAspending vendor links <command> failed: <reason>; run <run_id>; path <path>
```

The reason is `validation`, `filesystem`, `network` or `unexpected`. The path is relative to
the data root. The line never holds exception text, row content, a URL or the key.
`compare-runs` prints both run IDs and both paths, joined by a comma. It exits 1 when the two
bundles differ.

Only `acquire-sam-extract` needs the SAM.gov key. It takes the key from one of three places:

- The environment variable `SAM_API_KEY`.
- An explicit `--env-file`. The command reads the file and never loads it into the environment.
- A hidden `--prompt` in a local terminal.

The command adds the key to the first request URL only, as `api_key`. It mutes transport
logging while it uses the key. It refuses a response body or a redirect that holds the key.
The key never reaches a file, a log, a manifest entry or a printed line. The SAM.gov terms
require a new key every 90 days. Before an acquisition, the owner makes a new key if the
current key is older than 90 days. The owner gets the key at
`https://sam.gov/workspace/profile/account-details` and keeps it outside the repository.

The production commands select the Stage 4 codes run `stage4_v11_20261013_r2` and its
detached `outputs.json` pin. Replace `FY` with 2024, 2025 or 2026. Replace `DATE` with the
snapshot date, as YYYY-MM-DD. Replace `YYYY-MM` with the extract month. Replace `RUN_ID` and
`REPLAY_ID` with fresh run IDs. Replace `RUN_PIN` and `REPLAY_PIN` with the `outputs_sha256`
values that the two builds print:

```bash
uv run --locked python -m embedding_data.usaspending_vendor_links acquire-subawards FY --snapshot DATE --data-dir /Users/lowell/Projects/embedding-data/data
uv run --locked python -m embedding_data.usaspending_vendor_links acquire-sam-extract --month YYYY-MM --prompt --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links import-subawards FY /path/to/original.zip --snapshot DATE --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links import-sam-extract /path/to/original.ZIP --month YYYY-MM --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links build RUN_ID --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --snapshot DATE --sam-month YYYY-MM --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links build REPLAY_ID --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --snapshot DATE --sam-month YYYY-MM --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links verify RUN_ID --outputs-sha256 RUN_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links verify REPLAY_ID --outputs-sha256 REPLAY_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.usaspending_vendor_links compare-runs RUN_ID REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data
```

`acquire-sam-extract` also takes `--env-file PATH` in place of `--prompt`. Raw subaward files
go to `raw/usaspending/subcontracts/<snapshot>/FY<YYYY>/`. The raw extract goes to
`raw/sam/entity-extract/public-monthly-v2/<YYYY-MM>/`. Each raw file gets one manifest entry.
When a browser download is a ZIP around the extract ZIP, import the inner ZIP, because
`import-sam-extract` refuses the wrapped form.
A bundle goes to `derived/usaspending/vendor-links/<RUN_ID>/`. An existing run or `.part`
directory fails the run. A later run never reuses, overwrites or deletes it. A killed download
leaves a `.part` directory that blocks every retry. Its removal needs the owner's go-ahead.
In a restricted workspace, put `UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache` before
each command.

Each production write needs the owner's go-ahead first. That covers each file fetch or
import, the build and any cleanup of a failed run's staging. Run one acquisition at a time,
because `manifest.append_entries` checks and then appends with no lock. Run one full-data
build at a time. Before each acquisition and each full-data build:

1. Run `pgrep -fl 'embedding_data|embedding-data'`. Show the owner its full output. The run
   stops if it shows another acquisition or build.
2. Run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`.
   Stop if it prints anything.
3. The owner confirms that no other stage's acquisition or build is running. The owner also
   confirms that no Stage 9 freeze window is open.

Code, tests and fixture runs use temporary data roots and need no go-ahead.

Under R8.4, no table from this stage feeds embedder training, curriculum, hard-negative
mining or model selection. The tables only judge. `vendor_link_pairs.parquet` holds UEIs and
amounts. Whether any table leaves the machine follows the E6 terms check of the stage spec.
The tests and the fixture chain show software readiness only. Fixture results are never
benchmarks. The measured production runs are `stage14_vendor_links_20261122_r2` (the first
run) and `stage14_vendor_links_20261122_r2_replay`. Their detached pins, which `verify` needs
as `--outputs-sha256`, are
`248943dc5603f8e035b0f1c49bf624a36ed702b70eb6b961a35b64ee97c7a2be` and `d08ed4cb396fae172ebde8be65fe6dfc492cb4c2731ad4308cfcf7cd55fd6055`. Both
pass `verify`, and `compare-runs` finds them equal. The
[Stage 14 finding](specs/findings/stage-14-usaspending-vendor-links.md) records the exact
commands, the cost and what is not claimed. The superseded `stage14_vendor_links_20261121_r1`
stays on disk and is not cited.
[The V9 USAspending decision](specs/findings/v9-usaspending-minimum-counts.md) sets one
headline minimum count for `supplier_share` and one for `buyer_share` (O26). A row meets its
gate when its `n_unweighted` is at least its measure's minimum. The published targets keep
`size_gate_pending`. Reads of the vendor links follow
[the evaluation protocol](specs/evaluation-protocol.md), Section 5: they judge only, with the
reference and the margin set inside one opening, and no read is allowed until the owner names
the consuming spec there.

## BEA input-output tables (roadmap Stage 15)

Stage 15 uses the 2017 BEA benchmark detail Use table before redefinitions at producer
prices. For each buying industry, supply-chain dependency (O9) measures the share of its
intermediate inputs that comes from each commodity. For each commodity, look-alike
prospecting (O10) measures the share of its intermediate use that goes to each buying
industry. Both use the same table and BEA's published intermediate totals.
[BEA input-output tables spec](specs/completed/bea-input-output-tables.md)

Run the commands with `uv run python -m embedding_data.bea_io_tables`. Each requires an
explicit `--data-dir`.

| Command | Network | Purpose |
|---|---|---|
| `acquire --snapshot DATE` | Yes | Download the Use table and the concordance. |
| `import-file KIND FILE --snapshot DATE` | No | Register an owner-downloaded file. |
| `build RUN_ID --codes-run ID --codes-outputs-sha256 PIN --snapshot DATE` | No | Build one immutable bundle. |
| `verify RUN_ID --outputs-sha256 PIN` | No | Authenticate the detached pin, then recompute and compare every table. |
| `compare-runs FIRST SECOND` | No | Compare two bundles exactly, omitting run identity and execution metadata. |

Only `acquire` uses the network. Offline commands load no environment file, read no
credentials, construct no HTTP client and run no upstream builder. Success prints one
sorted JSON line. Operational failures print the following line to stderr and exit 2.
The reason is one of `validation`, `filesystem`, `network` or `unexpected`. An unequal
comparison prints its JSON result and exits 1.

```text
BEA input-output <command> failed: <reason>; run <run_id>; path <path>
```

Before each production acquisition, import or full-data build, run both checks and show
the owner the full, unfiltered output of the first. Review any second-check hit with
the owner before proceeding. The owner confirms that no other stage is acquiring or
building and that no Stage 9 freeze window is open. Run one acquisition and one
full-data build at a time. Fixture runs use temporary data roots.

```bash
pgrep -fl 'embedding_data|embedding-data'
pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
```

Use an ISO snapshot date for `DATE`. Acquisition requires today's date. If acquisition
reports that a file needs browser download, use `import-file` with the matching
`use-detail` or `concordance` kind and the original file.

```bash
uv run --locked python -m embedding_data.bea_io_tables acquire --snapshot DATE \
  --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.bea_io_tables import-file KIND FILE \
  --snapshot DATE --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.bea_io_tables build RUN_ID \
  --codes-run stage4_v11_20261013_r2 \
  --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a \
  --snapshot DATE --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.bea_io_tables verify RUN_ID \
  --outputs-sha256 RUN_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.bea_io_tables compare-runs RUN_ID REPLAY_ID \
  --data-dir /Users/lowell/Projects/embedding-data/data
```

Use the detached `outputs_sha256` from the build as `RUN_PIN`. Selected production run
pins await the owner's decision on hardening. This evidence family is non-headline.
Under R8.4, no table feeds embedder training, curriculum, hard-negative mining or model
selection. Fixture results show software readiness.

## CPS job-change flows (roadmap Stage 11)

Stage 11 builds the evidence for use case O16, job-change flows. A flow runs from one
Census industry category to another, or from one Census occupation category to another.
The monthly CPS (Current Population Survey) panel gives two products. `monthly_ee` links
a person who is employed in two adjacent months. `monthly_ue` links a person who is
unemployed and then employed. The ASEC (Annual Social and Economic Supplement) gives the
product `asec_retro`. It runs from last year's longest job to the current job and is
unguarded, so it is an upper bound on job change. Each category keeps its Census code and
its official NAICS 2022 or SOC 2018 candidate set. The codes `9890` and `9840` are the
Armed Forces special categories. They have no candidates and never enter a headline
product. The [stage spec](specs/completed/cps-job-change-flows.md) defines every rule.

The one `targets-v1` family is `cps_job_flows`. The measures are `average_total` and
`forward_share`, under the policies `strict` (monthly only) and `sensitivity`. Standard
errors come from 200 bootstrap draws (monthly) or the 160 `REPWTP` replicates (ASEC). The
weights are the literal CSV values at factor 1.

The standalone module `embedding_data.cps_job_flows` has five commands. It is separate
from the top-level `embedding-data` CLI. Every command requires an explicit `--data-dir`.

| Command | Network | Purpose |
| --- | --- | --- |
| `acquire-references REFERENCE_ID` | Yes | Download the seven Stage 11 reference originals |
| `import-reference REFERENCE_ID KIND FILE` | No | Register an original that the owner downloaded |
| `build RUN_ID` and twelve pin options | No | Build one immutable bundle |
| `verify RUN_ID --outputs-sha256 PIN` | No | Authenticate the pin, then recompute and compare every table |
| `compare-runs FIRST SECOND` | No | Exact logical comparison of two bundles, omitting run ID and time |

Only `acquire-references` uses the network. No command reads `IPUMS_API_KEY`, loads a
`.env` file or constructs an IPUMS client. The four offline commands also construct no
HTTP client and run no upstream builder. Importing the module loads the `dotenv` and
`ipumspy` packages, because the reused Stage 7 and Stage 8 modules import them. Loading
a package reads no file and builds no client. A test proves that no offline command calls
`dotenv.load_dotenv` or constructs a client.

`build` takes six pairs of options. Each pair names an upstream run or receipt and the
SHA-256 pin of its `outputs.json` or `receipt.json`:

| Upstream | Options |
| --- | --- |
| Stage 7 run | `--stage7-run`, `--stage7-outputs-sha256` |
| Stage 7 receipt | `--stage7-receipt`, `--stage7-receipt-sha256` |
| Stage 8 receipt | `--stage8-receipt`, `--stage8-receipt-sha256` |
| Stage 8 mapping run | `--stage8-mapping-run`, `--stage8-mapping-outputs-sha256` |
| Stage 4 codes run | `--codes-run`, `--codes-outputs-sha256` |
| Stage 11 receipt | `--cps-receipt`, `--cps-receipt-sha256` |

Success prints one JSON line with sorted keys and exits 0. `acquire-references` and
`import-reference` print the data-relative path of the snapshot directory. That path ends
in `.part` until all seven originals are staged. `build` prints the run ID, the
data-relative run directory and the detached `outputs_sha256`. That value is the SHA-256
of the bundle's `outputs.json`. Save it outside the bundle. `compare-runs` exits 1 when
the bundles differ. Any failure prints one fixed line to stderr and exits 2:

```text
CPS job flows <command> failed: <reason>; run <run_id>; path <path>
```

The reason is `validation`, `filesystem`, `network` or `unexpected`. For
`acquire-references` and `import-reference`, the run ID is `-` and the path is
`raw/references/cps-job-flows`. For `build` and `verify`, the path is
`derived/cps/job-flows/<run_id>`. For `compare-runs`, the line names both run IDs and both
paths, separated by a comma. Every path is relative to `--data-dir`. The line never holds
exception text or row content.

The production commands select the five upstream runs and receipts below. Replace
`REFERENCE_ID` with a fresh reference ID and `KIND` with one of the seven kinds. Replace
`RUN_ID` and `REPLAY_ID` with fresh run IDs. Both IDs and `REFERENCE_ID` must match
`[A-Za-z0-9][A-Za-z0-9_-]*`. The Stage 11 references snapshot is
`stage11_cps_references_20261124_r1`. It was acquired on 2026-11-24 with the owner's
go-ahead. Five kinds came from the network, and the owner imported the two BLS workbooks
from a browser download. Its `receipt.json` SHA-256 is
`89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d`, and the build command
below uses that ID and pin. Replace `RUN_PIN` and `REPLAY_PIN` with the `outputs_sha256`
values that the two builds print.

1. Get the seven reference originals. Download them:

   ```bash
   uv run --locked python -m embedding_data.cps_job_flows acquire-references REFERENCE_ID --data-dir /Users/lowell/Projects/embedding-data/data
   ```

   BLS refuses non-browser clients. A refused kind stays missing in `<REFERENCE_ID>.part`.
   Register each missing original that the owner downloaded in a browser. `import-reference`
   keeps the exact bytes and records the local import time as a flagged retrieval-time proxy:

   ```bash
   uv run --offline --locked python -m embedding_data.cps_job_flows import-reference REFERENCE_ID KIND /path/to/exact-original --data-dir /Users/lowell/Projects/embedding-data/data
   ```

2. Build one bundle, and a second one for the replay:

   ```bash
   uv run --offline --locked python -m embedding_data.cps_job_flows build RUN_ID --stage7-run stage7_ipums_verification_20261015_r2 --stage7-outputs-sha256 db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc --stage7-receipt stage7_ipums_references_20261015_r2 --stage7-receipt-sha256 3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c --stage8-receipt stage8_acs_references_20261018_r4 --stage8-receipt-sha256 052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5 --stage8-mapping-run stage8_acs_mapping_20261018_r7 --stage8-mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --cps-receipt stage11_cps_references_20261124_r1 --cps-receipt-sha256 89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d --data-dir /Users/lowell/Projects/embedding-data/data
   ```

   Run the same command with `REPLAY_ID` in place of `RUN_ID` for the replay.

3. Verify each run with its detached pin:

   ```bash
   uv run --offline --locked python -m embedding_data.cps_job_flows verify RUN_ID --outputs-sha256 RUN_PIN --data-dir /Users/lowell/Projects/embedding-data/data
   uv run --offline --locked python -m embedding_data.cps_job_flows verify REPLAY_ID --outputs-sha256 REPLAY_PIN --data-dir /Users/lowell/Projects/embedding-data/data
   ```

4. Compare the two published runs exactly:

   ```bash
   uv run --offline --locked python -m embedding_data.cps_job_flows compare-runs RUN_ID REPLAY_ID --data-dir /Users/lowell/Projects/embedding-data/data
   ```

Raw reference files live in `raw/references/cps-job-flows/<REFERENCE_ID>/`, with one
manifest entry for each original and one for `receipt.json`. A completed snapshot is
immutable. Each run lives in `data/derived/cps/job-flows/<RUN_ID>/`. A bundle holds six
Parquet tables and three JSON files:

| File | Contents |
| --- | --- |
| `cps_job_flows.parquet` | `targets-v1` rows, written by the shared target writer |
| `cps_category_units.parquet` | One row for each category unit, with its candidates and specials |
| `cps_flow_support.parquet` | Cell and denominator counts and masses |
| `cps_flow_replicates.parquet` | Every bootstrap and ASEC replicate value |
| `cps_flow_diagnostics.parquet` | Aggregate funnels, guard states and flag evidence |
| `cps_linked_pairs.parquet` | Person-level monthly links. IPUMS microdata |
| `inputs.json` | Selection, rules and provenance |
| `report.json` | Counts, shares and distributions |
| `outputs.json` | Detached inventory of the other eight files |

`outputs.json` records the byte size and SHA-256 of each file and the row count and exact
schema of each Parquet. It excludes itself, so its checksum is the detached pin. `verify`
requires the executing software to equal the recorded software. A change to any file in
`cps_flow_bundle.SOFTWARE_FILES` (this includes `pyproject.toml` and `uv.lock`) makes
`verify` refuse the run. `compare-runs` shows exact replay only. It does not establish
trust, so verify each run with its own pin.

`cps_linked_pairs.parquet` is IPUMS microdata. It stays on this machine and never enters
git. Every other file is aggregate. `report.json`, logs and failure lines hold counts and
shares, never a `CPSIDV`, a `CPSID`, a household or a row.

`build` stages into an exclusive `<RUN_ID>.part` directory. Its scratch files hold
decompressed copies of the raw CSV files. They stay in `<RUN_ID>.part/.scratch/` and are
removed before the JSON files are written. `build` rechecks its pinned inputs and its
software just before it renames the directory. An existing final or `.part` name fails the
run. A later run never reuses, overwrites or deletes it. A failed build removes only its own
staging directory. A killed build can leave a `<RUN_ID>.part` directory. Choose a fresh run
ID. Get the owner's go-ahead before you clean up any leftover staging.

Production writes share this host and this data root with other stages. The host rule has
five parts:

1. Run one acquisition at a time, because the manifest append has no lock. Run one
   full-data build at a time.
2. Before each acquisition, each import and each full-data build, run
   `pgrep -fl 'embedding_data|embedding-data'` and show the owner its full output. It can
   match editors or agents whose command line holds the project path. The owner judges.
   Stop if it shows another acquisition or build.
3. Also run `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'`.
   Stop if it prints anything, after you read the hit. Another session's shell wrapper can
   match.
4. The owner confirms that no other stage's acquisition or build is running. The owner
   also confirms that no Stage 9 freeze window is open.
5. Each production write needs the owner's go-ahead first. That covers each reference
   acquisition or import, the build, and any cleanup of a failed run's staging.

Code, tests and fixture runs use temporary data roots and need no go-ahead.

Under R8.4, no table from this stage feeds embedder training, curriculum, hard-negative
mining or model selection. Every target keeps `size_gate_pending`. The tests and the
fixture chain show software readiness only. Fixture results are never benchmarks.

Both selected CPS runs passed detached verification. The replay matches the original's
six tables in schema, values and row order, and their reports match apart from the run ID.
All 12 independent checks passed on the replay. The owner adopted descriptive-only use for
all ten groups of these two runs after the recurrence rule yielded no headline minimum.
[CPS replay and acceptance finding](specs/findings/stage-11-cps-job-change-flows.md) · [CPS headline-use decision](specs/naics-evaluation-data-stage-29-findings.md#1-decision)

Descriptive reads follow the [CPS job-change flows protocol](specs/evaluation-protocol.md#cps-job-change-flows).

| Run ID | Detached `outputs.json` SHA-256 |
| --- | --- |
| `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `stage11_cps_job_flows_20261124_r1_replay` | `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe` |

## Data sources

| Source | Samples or coverage | Purpose |
| --- | --- | --- |
| [OSHA Injury Tracking Application](https://www.osha.gov/itadata), Form 300A summaries | 2016–2025 | Establishment employment, hours, location, NAICS codes, employer descriptions, and firm structure |
| IPUMS USA / ACS | 2023–2024 core; optional 2022 comparator and 2020–2024 five-year sample | Staffing patterns, worker profiles, area mixes, commuting, and migration |
| IPUMS CPS | Monthly samples from January 2025; ASEC samples from 2025 | Job transitions, earnings profiles, and state migration |

OSHA ITA is a program-selected set of establishments. Targets built from it must
describe that filing universe rather than claim to represent every establishment.
Actual CPS sample availability comes from the IPUMS catalog at runtime.

## Setup

Install [uv](https://docs.astral.sh/uv/) and use Python **3.14 or later** for the
project environment. Run commands from the repository root:

```bash
uv sync --locked
```

The repository's `.python-version` selects Python 3.14 for this environment.

The main libraries are `ipumspy` for IPUMS requests, `httpx` (with HTTP/2) for
OSHA downloads, Polars for conversion, Typer for the CLI, and `python-dotenv` for
credential loading.

Register for both IPUMS USA and IPUMS CPS, then create an
[IPUMS API key](https://account.ipums.org/api_keys). The same key is used for
both collections once the account has access to them.

Create `.env` at the repository root, for example
`~/Projects/embedding-data/.env`:

```dotenv
IPUMS_API_KEY=your-api-key
```

Use the root `.env`, even if another `.env` exists under `src/embedding_data/`.
Both commands load the root file with `python-dotenv`; an exported
`IPUMS_API_KEY` takes precedence.

## Public ACS reference access

Stage 7's two public aggregate queries need a Census API key, separate from the
IPUMS key. Use the [official Census key registration page](https://api.census.gov/data/key_signup.html)
and follow the activation instructions sent by Census. Keep the value out of
chat, shell command arguments, shell history and saved command output.

After the D3 security review, run the public-original preflight in a local
terminal. An existing local `.env` containing `CENSUS_API_KEY` can be supplied
explicitly; this helper reads only that field with interpolation disabled and
never modifies or copies the file. An exported `CENSUS_API_KEY` takes precedence.
There is no automatic root `.env` discovery. Use a fresh private temporary output
directory; the directory must not exist yet and its parent must already exist:

```sh
UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked \
  python -m embedding_data.ipums_census_access \
  --env-file /Users/lowell/Projects/embedding-data/.env \
  --output-dir /private/tmp/stage7-acs-originals-review
```

Alternatively, replace `--env-file ...` with `--prompt` to enter the key through
hidden terminal input. If hidden input is unavailable or cancelled, the command
fails without accepting echoed input. Do not supply a key value as an argument.

This explicit command makes exactly the registered 2023 and 2024 ACS1
`NAME,B23025_004E` / `state:*` requests. It saves the unmodified response bytes
and credential-free URL, hash, size and retrieval time in the new directory.
It prints only output paths and public-original hashes. Redirects are refused;
a response echoing the credential is rejected before its bytes are written.
An interrupted output directory remains occupied: inspect it and choose a fresh
path for another attempt. A preflight download provides evidence for actual
layout inspection; full-registry reference readiness and production acceptance
remain separate gates. ACS level parsing now validates the inspected official
response layout; the selected complete v3 snapshot and actual delivery verification are now
recorded in the [Stage 7 finding](specs/findings/stage-7-ipums-extract-verification.md).

Normal explicit reference acquisition accepts the same existing local file via
`ipums acquire-references REFERENCE_ID --census-env-file /path/to/existing.env`
(or `acquire(data_dir, reference_id, census_env_file=Path(...))`). Only uncached
acquisition of the two ACS query identities resolves Census credentials.
Imports, cached checks, offline measurement and module imports never read that
file or the Census environment key. Other public references remain unauthenticated.
`uv --offline` controls dependency fetching; the explicit preflight still makes
HTTP requests.

## ITA verification commands

Audit the raw manifest without changing files:

```sh
uv run embedding-data audit --data-dir data
```

`audit` is read-only and exits 1 on a discrepancy. The manifest's `entry_for`
verifies file bytes against recorded hashes; `recorded_entry_for` only looks up
records for restoration and existence diagnostics.

Run the separate verification module with an explicit data directory:

```sh
uv run python -m embedding_data.ita_verification_run references --data-dir data
uv run python -m embedding_data.ita_verification_run import-hud /path/ZIP-COUNTY.xlsx 2025Q4 --data-dir data
uv run python -m embedding_data.ita_verification_run sample data/raw/references/hud/2025Q4/ZIP-COUNTY.xlsx run-1 --data-dir data
uv run python -m embedding_data.ita_verification_run geocode run-1 --data-dir data
uv run python -m embedding_data.ita_verification_run measure run-1 --data-dir data
```

`references` and `geocode` acquire public data. `import-hud` copies a manually
downloaded official HUD ZIP-to-county workbook into immutable raw references;
its `retrieved_at` is the local import time, flagged as a proxy, rather than the
original browser download time. `sample` and `measure` run offline. `sample`
rebuilds the source table once using the Stage 2 source/hash contract and records
raw provenance, sample/table/request hashes, dependency versions, and code hashes.
`measure` never rebuilds the table or recontacts Census; changed sample, table,
or request bytes fail, as do changed code or dependencies.

Each run lives in `derived/osha/verification/<run_id>/`, containing
`sample.parquet`, headerless batch `requests/*.csv`, `inputs.json`,
`geocoding.json`, `reports.json`, V1 and quality Parquets by year, V2 JSON,
V3 strata Parquet, and `finding.md`. Census catalogs and batch responses remain
under `raw/references/`, covered by the raw manifest. Current Census address data
can change between batches or resumed acquisitions; recorded catalogs identify
request options rather than a frozen address-source snapshot. Reports are
measurements, not target tables; fixture results do not establish benchmarks or
adopt verification decisions.

The owner adopted the actual [V1–V3 finding](specs/findings/v1-v3-ita-verification.md)
on 2026-10-13. Matching preserves delivered text and uses NFKC, Unicode casefold
and collapsed whitespace, with exact placeholder/title flags and explicit employer
fallback/reconstructed-EIN flags. Establishment IDs are candidates in every year;
confirmation requires unique IDs, the same usable unreconstructed EIN and complete
normalized address. County assignment uses an exact cached Census match in ACS2025
first, then a compatible HUD county only when exactly one has positive business
share (reviewed reference: 2025Q4). Assignment checks the chosen returned county
and excludes territory prefixes 60/66/69/72/74/78 as well as excluded delivered
states; comparison checks both returned counties. Scope diagnostics remain
separate from coverage. The corrected evidence run is `v1_v3_20261013_scopefix`,
replaying the original cached responses with their original receipts.
Ambiguous, unmatched, scope and vintage results
remain flagged. The finding reports raw and weighted sample evidence, not county
accuracy or a full-table assignment. The separate [Stage 6 production finding](specs/findings/stage-6-ita-area-mix-build.md)
records the later full-table assignment and conditional 2023 target.

## ACS extracts

| Name | IPUMS sample IDs | Use |
| --- | --- | --- |
| `core` | `us2023a`, `us2024a` | Default, pooled 2023–2024 ACS |
| `vintage` | `us2022a` | Optional industry-classification vintage comparator |
| `five_year` | `us2024c` | Larger 2020–2024 sample; this sample ID still needs live confirmation |

All extracts select employed persons using general `EMPSTAT` code 1, request
data-quality flags, and include the inflation-adjusted wage
`INCWAGE_CPIU_2010`. The general employed category includes armed forces;
the civilian-only universe described in the specification requires a later
filter. The five-year extract additionally requests `MULTYEAR`.

Write definitions without credentials or a network request:

```bash
uv run embedding-data acs core --dry-run
```

Submit the core extract, wait for completion, download it, and convert it:

```bash
uv run embedding-data acs core
```

Request all three sets:

```bash
uv run embedding-data acs core vintage five_year
```

A dry run writes each definition to `data/preview/acs/<set>/extract.json` and
touches nothing under `data/raw`. A real run gives each extract its own
directory, `data/raw/acs/<set>/usa_<number>/`, holding the submitted
`extract.json`, the delivered `.csv.gz` data and the `.xml` DDI codebook. It
records each file's SHA-256, extract number, sample IDs, retrieval time and
ipumspy version in `data/raw/manifest.jsonl`, and writes the converted Parquet
to `data/derived/acs/<set>/usa_<number>.parquet`. A re-run submits a new
extract into a new directory, so an earlier delivery is never overwritten or
reconverted. `--data-dir PATH` moves the whole data root (default
`<project-root>/data`). Conversion preserves `INDNAICS` and `OCCSOC` as
strings, including aggregated codes such as `31M` and `1110XX`.

## CPS extracts

| Name | Selection | Universe |
| --- | --- | --- |
| `monthly` | Catalog samples from `--start`, default and earliest `2025-01` (an earlier start is refused); excludes ASEC and prefers a basic sample when both variants exist | Labor-force members, `LABFORCE` = 2 |
| `asec` | ASEC catalog samples from 2025 onward; unaffected by `--start` | All persons |

With no extract names, both sets are requested. CPS dry runs **require the API
key and network access** because they retrieve the sample catalog; they write
definitions without submitting extracts.

```bash
# Inspect the CLI without contacting IPUMS.
uv run embedding-data cps --help

# Retrieve the catalog and write definitions for monthly and ASEC.
uv run embedding-data cps --dry-run

# Preview only monthly samples from August 2026 onward.
uv run embedding-data cps monthly --start 2026-08 --dry-run

# Submit, wait, download, and convert both sets.
uv run embedding-data cps

# Download only monthly samples from August 2026 onward.
uv run embedding-data cps monthly --start 2026-08
```

Files follow the ACS layout. Dry-run definitions go to
`data/preview/cps/<set>/extract.json`. Each delivered extract gets its own
`data/raw/cps/<set>/cps_<number>/` and is recorded in `data/raw/manifest.jsonl`,
and Parquet goes to `data/derived/cps/<set>/`. `--data-dir PATH` moves the whole
data root. CPS stores industry and occupation as Census codes; conversion pads
`IND`, `OCC`, `INDLY`, and `OCCLY` to four-character strings. Mapping them to
NAICS and SOC remains a later step.

## OSHA Form 300A summaries

`uv run embedding-data osha summary` reads the [ITA data page](https://www.osha.gov/itadata)
and downloads every file it lists as `<year> Summary Data` from 2016 on, plus the two
summary data dictionaries, over HTTP/2:

| Path | Contents |
| --- | --- |
| `raw/osha/summary/<year>/<OSHA's file name>` | That year's summary file as delivered: a zip holding one CSV through 2024, a CSV for the current year |
| `raw/osha/summary/summary_data_dictionary.pdf`, `ITA_Data_Dictionary.pdf` | OSHA's field definitions (2024 on; 2016–2023) |
| `derived/osha/ita_300a_summary.parquet` | One row per establishment-year, all years stacked |

The current year's file name carries its submission through-date
(`..._2025_through_08-31-2026.csv`). OSHA renames the file as it grows, so a later
release is downloaded beside the earlier one and recorded as a new manifest entry with
its `through_date`; the earlier file and entry are untouched. The run refuses a page
that lists a year twice, skips a year, names a through-date that is not a real date, or
gives the current year's file no through-date; a summary file found on disk but missing
from the manifest; and, before downloading anything, a year whose files would leave no
single latest release (an undated file beside another, or two with one through-date). A
file OSHA replaces under an unchanged name is not detected.

The table is rebuilt on every run from each year's latest release. It keeps the
specification's R2.4 columns plus OSHA's record `id`, the raw file it came from
(`source_file`, the manifest path), and these harmonized columns:

- `size_class`: the split of size code `2` (20–249 employees) into `21` and `22` is
  documented from the 2023 data, but the 2022 file already carries 227 rows of `21` and
  65 of `22`, and later files still use `2` for some establishments. `size` keeps the
  native code; `size_class` merges `21` and `22` back into `2`.
- `naics_year`: files before 2023 lack it; OSHA's dictionary says those years use 2012
  NAICS, so they get 2012 with `naics_year_from_dictionary` set. A delivered vintage
  other than 2012, 2017, or 2022 (the 2024 file carries `0`, the 2025 file `0` and
  `2025`) becomes null; the code is kept.
- `flag_employment`, `flag_hours_per_employee` (outside 500–4,000 hours per average
  employee), and `flag_below_filing_size` (under 20 employees). Flagged rows are kept.
  `flag_naics_year_unknown` marks a NAICS code left without a vintage; it records
  provenance, not implausibility.

Codes, names, addresses, ZIP codes, and EINs stay as delivered, except that an
`establishment_type` with no digit (one 2019 row holds an industry title) becomes null
and `total_hours_worked` in scientific notation (four rows in the 2024 and 2025 files,
such as `8.62847E+11`) is read as the whole number it spells. A file the harmonization
does not cover stops the build rather than being guessed at, as does a raw file whose
SHA-256 differs from its manifest entry. After the build the command prints rows per
year beside OSHA's published submission counts. A full first run downloads about 258 MB.

## OSHA case-detail download

`uv run embedding-data osha case-detail` needs no account or key. It downloads two files from osha.gov
over HTTP/2 into `data/raw/osha/`, records each in `data/raw/manifest.jsonl`
with its URL, retrieval time, SHA-256, and `httpx` version, and converts the CSV
to Parquet in `data/derived/osha/`:

| File | Contents |
| --- | --- |
| `raw/osha/ITA_Case_Detail_Data_2025_through_08-31-2026.csv` | One row per recordable injury or illness filed for 2025 (`year_of_filing`) and submitted through 2026-08-31; some incident dates fall in 2024 |
| `raw/osha/case_detail_data_dictionary_2026.pdf` | OSHA's field definitions for the CSV |
| `derived/osha/ITA_Case_Detail_Data_2025_through_08-31-2026.parquet` | The CSV with typed columns |

```bash
uv run embedding-data osha case-detail
uv run embedding-data osha case-detail --data-dir /tmp/osha-data
```

A raw file that already exists is kept as delivered and not downloaded again,
and one missing from the manifest is reported on stderr, not recorded. A raw
file that is absent but still recorded in the manifest is not downloaded again
either: the command exits with an error, before any request, so the original
can be restored.
The Parquet is built only when it is absent; delete it to rebuild.
Downloads are written to a `.part` file and renamed only when complete.
osha.gov refuses non-browser user agents with HTTP 403, so the command sends a
browser `User-Agent`.

The CSV mixes encodings: most non-ASCII text is Windows-1252, and a few rows are
UTF-8. Conversion decodes both into UTF-8 Parquet. Code columns (`zip_code`,
`ein`, `naics_code`, `SOC_code`, `case_number`) stay strings even where the
dictionary calls them numeric. `zip_code` arrives without leading zeros (for
example `2134`); conversion does not restore them. Counts become `Int64`, the
three date columns `Date`, and the two time columns `Time`. A value that does not
parse stops the conversion.

These are case-detail records from Forms 300 and 301; they feed no target. The delivered file
differs from its dictionary: the dictionary lists `created_timestamp` and the
OIICS `*_pred` columns, while the CSV has `date_submitted` and no OIICS columns;
unassigned SOC codes read `00-9900` rather than `00-9999`; and
`Unexpected_NAICS_SOC_Combo` also takes the value `Y?`.

## Files and planned outputs

All commands share one data root, `data/` by default (`--data-dir`):

| Path | Contents |
| --- | --- |
| `raw/manifest.jsonl` | One JSON line per raw file: path, SHA-256, size, retrieval time, client and version, and either the source URL or the IPUMS collection, extract number, and sample IDs |
| `raw/acs/<set>/usa_<number>/`, `raw/cps/<set>/cps_<number>/` | One delivered IPUMS extract: the submitted `extract.json`, the `.csv.gz` data, and the `.xml` DDI codebook |
| `raw/osha/` | OSHA downloads as delivered; summaries under `raw/osha/summary/<year>/` |
| `derived/<source>/` | Parquet converted from raw files |
| `preview/<source>/<set>/extract.json` | Dry-run definitions, overwritten by the next dry run |

Raw files are never edited, overwritten, or re-downloaded, and each path is
recorded once. Files delivered before the manifest existed were moved into this
layout by `uv run --locked python -m embedding_data.raw_backfill`. Their entries
use the file modification time and the `uv.lock` client version, both flagged in
`proxies`. An IPUMS delivery is staged in `<set>/<name>.part/` and renamed to
`<set>/<name>/` only when its `extract.json`, `.csv.gz` and `.xml` are all
there, so a `.part` directory is an interrupted delivery: it is not recorded
and is not a delivery. Only those three files are recorded; anything else in
the directory is not. Downloads are not resumable: re-running an IPUMS command
submits a new extract.

The specification calls for aggregate Parquet targets covering staffing
patterns, area mixes, worker profiles, job-change flows, commuting, migration,
employer text–code pairs, and industry co-ownership. It also calls for NAICS
2022 and SOC 2018 mappings, typed geography edges, allocation flags, uncertainty
estimates, cell counts, and input hashes. The ITA area-mix command is implemented;
production acceptance is recorded separately. The other families remain planned.

Benchmark data stay separate from embedder training and model selection.
IPUMS microdata remain local and must not be committed or redistributed as
project outputs. Share aggregate targets and cite the collections under the
[IPUMS USA terms](https://usa.ipums.org/usa/terms.shtml) and
[IPUMS CPS terms](https://cps.ipums.org/cps/terms.shtml). `.env` and `data/` are
ignored by Git.
The specification permits establishment-level rows in ITA-derived outputs.

## Checks

`uv sync --locked` installs the development dependencies, including
[Hypothesis](https://hypothesis.readthedocs.io/en/latest/quickstart.html) for
generated-input property tests and
[Behave](https://behave.readthedocs.io/en/stable/tutorial/) for Given/When/Then
acceptance scenarios. The unit and property tests use
[pytest](https://docs.pytest.org/en/stable/).

Run the CPS fixture and property tests without network access or real credentials:

```bash
uv run --locked pytest tests/test_cps_benchmark_extract.py tests/test_cps_properties.py -v
```

Run the Behave scenarios for default and monthly-only CPS dry-runs:

```bash
uv run --locked behave
```

Install the hooks once per clone from the primary checkout. Linked worktrees share
its `.git/hooks` directory. Each commit runs file checks and Ruff with autofix.
To run these checks across the whole tree, use the second command.

```bash
uv run --locked pre-commit install
uv run --locked pre-commit run --all-files
```

During a task, run the focused tests for the change and any affected regressions,
including affected slow cases. For subagent-driven work, the controller independently
reruns the affected focused tests and checks that the recorded mutations triggered
the intended failures before task review.

### Integration and production

From a clean checkout of the integration candidate, run the full offline pytest
suite under coverage, including slow tests. Record the exact command, Git tree and
result once. Run the acceptance scenarios above and the lockfile check separately.

```bash
uv run --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose
uv lock --check
```

The verbose command shows the Git tree, the successful receipt path and whether the
suite ran or reused a previous pass. Receipts live under
`integration-test-gate/<sha256>.json` in the Git common directory shared by linked
worktrees. The push hook checks the proposed ref. The merge hook checks the staged
merge tree. Both reuse a successful run when the tree, dependencies and test settings
match. Changing any of these requires a fresh pass. For a fast-forward, run the
pre-push command on the incoming tree before merging. On a multi-ref push,
pre-commit supplies one ref to the hook. Gate each candidate in its matching
checkout or push branches separately.

For a conflict resolution, `git merge --no-commit`, or `git merge --squash`, stage
the final changes with `git add` and run the following command before committing them.

```bash
uv run --locked pre-commit run coverage-check-merge --hook-stage pre-merge-commit --all-files --verbose
```

Before a production write, present the matching full-suite evidence and the plan's
host checks for the owner's go-ahead. The stage's detached file pins, verifiers and
independent reconciliation govern acceptance of production results.

The gate uses pytest-xdist with seven workers (`PYTEST_WORKERS`) and two Polars
threads per worker (`POLARS_MAX_THREADS`) by default. `COVERAGE_THRESHOLD`
sets the minimum coverage percentage and defaults to 0. The Hypothesis `parallel`
profile disables per-example deadlines because workers share CPUs. uv loads xdist
from `tests/xdist-requirements.txt` as an overlay. Stages 4–9 record the lockfile
hash, Stages 6–9 also hash `pyproject.toml`, and Stages 7–9 record every installed
distribution. Initial download of the overlay requires network access once per
uv cache, including a custom `UV_CACHE_DIR`.

For a focused run of the full-chain tests marked `slow` in `tests/conftest.py`,
use the first command below. The live OSHA page canary has its own opt-in command
and is excluded from the offline gate.

```bash
uv run --locked pytest -m slow
uv run --locked pytest -m network
```

The CPS checks cover CLI defaults, credential loading, catalog selection,
dry-run behavior, and Parquet conversion. The property tests generate valid
months and sample catalogs to check date boundaries, chronological ordering,
basic-sample preference, and the ASEC year cutoff. Behave runs the real CLI
against a fixture catalog and temporary output files, replacing the IPUMS client
so it cannot make live requests. The starter test strategy is recorded in
[specs/cps-test-strategy.md](specs/cps-test-strategy.md).

The ACS tests cover the same CLI defaults, credential loading, offline dry
runs, and conversion. Fixture checks do not confirm live IPUMS variable
acceptance or survey totals.

## Project layout

```text
specs/embedding-evaluation-data-spec.md      Full data requirements and verification tasks
src/embedding_data/acs_benchmark_extract.py  ACS extract definitions and downloader
src/embedding_data/cps_benchmark_extract.py  CPS catalog selection and downloader
src/embedding_data/osha_benchmark_download.py The osha command: Form 300A and case-detail downloads
src/embedding_data/ita_catalog.py            Form 300A releases listed on the ITA data page
src/embedding_data/ita_summary.py            Stacked, harmonized, flagged Form 300A table
src/embedding_data/osha_encoding.py          Mixed UTF-8 / Windows-1252 line decoding
src/embedding_data/cli.py                    embedding-data console entry point
src/embedding_data/paths.py                  Data root layout: raw/, derived/, preview/
src/embedding_data/manifest.py               Append-only raw-file manifest (SHA-256 and provenance)
src/embedding_data/ipums_delivery.py         Shared IPUMS preview, submission, download, and recording
src/embedding_data/raw_backfill.py           One-off migration of pre-manifest raw files
tests/                                       Offline unit, property, and conversion checks
features/                                    Behave CPS dry-run acceptance scenarios
data/raw/                                    Raw downloads as delivered, and manifest.jsonl
data/derived/                                Parquet converted from raw files
data/preview/                                Dry-run extract definitions
pyproject.toml                               Project dependencies and Python requirement
uv.lock                                      Project dependency lockfile
```


### ACS classification and population allocation (Stage 8 software)

The separate module commands use explicit run IDs, an explicit local data root and
external control pins. They consume selected Stage 4, 5 and 7 bundles in place.
Only `acquire-references` retrieves public originals; `import-reference` registers
local public original bytes. A complete cached reference snapshot is checked without
constructing an HTTP client. Build, verification and comparison are offline; none
loads `.env`, requests credentials or constructs an IPUMS API client.

```bash
uv run --offline --locked python -m embedding_data.acs_mapping acquire-references REFERENCE_ID --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.acs_mapping import-reference REFERENCE_ID KIND ORIGINAL --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.acs_mapping build RUN_ID --references REFERENCE_ID --references-sha256 RECEIPT_PIN --codes-run CODES_ID --codes-outputs-sha256 CODES_PIN --geography-run GEOGRAPHY_ID --geography-outputs-sha256 GEOGRAPHY_PIN --ipums-run IPUMS_ID --ipums-outputs-sha256 IPUMS_PIN --ipums-references-sha256 IPUMS_RECEIPT_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.acs_mapping verify RUN_ID --outputs-sha256 EXTERNAL_PIN --data-dir /Users/lowell/Projects/embedding-data/data
uv run --offline --locked python -m embedding_data.acs_mapping compare-runs FIRST_ID SECOND_ID --data-dir /Users/lowell/Projects/embedding-data/data
```

Uppercase tokens are required explicit selections for a new run. `uv --offline`
restricts package fetching; the acquisition command itself can
retrieve public references. Reference receipts and upstream `outputs.json` files need
independently captured pins. Build emits JSON with `run_id`, `directory` and
`outputs_sha256`; save this response outside the bundle in a gitignored control
receipt. Verification requires that external output pin before trusting local records.
Owner decision D5 preserves the selected historical Stage 5 creator CLI record only
for `stage5_geography_20261014` and its exact approved detached output pin. The
current CLI hash must also agree with strictly verified Stage 7 and frozen
Stage 8 executing software. The original upstream inventory
is retained with explicit compatibility diagnostics; every other software,
dependency, Python/lock, source/reference and table check stays strict.
Comparison checks ordered logical contents of all eight tables and substantive report
content; it does not establish trust. Verify both runs separately before adopting a
replay. Exit codes are 0 for success, 1 for logical mismatch and 2 for validation or
acquisition failure, with metadata-only error output.

Each run under `data/derived/acs/mapping/RUN_ID/` has eight Parquets plus
`inputs.json`, `report.json` and `outputs.json`. The inventory covers the other ten
files. The three companions preserve original columns, strings, delivery-specific
Q flags, types, duplicate multiplicity and person row order, followed by a typed
annotation suffix. Reference tables retain sorted distinct unweighted classification
possibilities, root-to-leaf candidate paths and cited geography statuses. Factors use
2020 population and PUMA definitions, 2022 county composition, the 2025 county inventory
and July 2023 MSA delineations as separate frames. Geographic allocation and fractional
splits remain explicit; allocation does not infer an individual's county or MSA.

Existing final or `.part` names are refused. Inspect caller-owned interrupted paths
and choose a fresh explicit run ID; do not overwrite an earlier bundle or repair it
in place. Failed builds clean only their owned staging. The public verifier reconstructs
mappings, factors and all companion annotations from pinned originals and selected
sources, and checks current executing software and dependencies.

Fixture software readiness is separate from Stage 8 full-data science. The
raw-to-converter-to-authenticated-upstreams fixture exercises replay, preservation and
integrity gates; it does not establish V9 or complete eight-family V12 acceptance.
The selected full-data runs are `stage8_acs_mapping_20261018_r7` and
`stage8_acs_mapping_20261018_r7_replay`, under control
`stage8_acceptance_20261018_r7`. Their external `outputs.json` pins are
`1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4`
and `a115c5f7e2691ecbffe763bd1b6b9780fb6a71bc512a2691cf4014f9857b3565`.
At executing source `1542f8d8f1db2e55f28b9cfec4b1306739589ce8`, both detached
verifiers, eight-table/report replay and both full independent reconciliations passed
for 12,238,491 source rows. The immutable external science seal is
`b09d1a56308f09d6e99f97070c02ffbbc0523d6c595f7901bb0e01a999bd3ddf`;
its 880-file control inventory has SHA-256
`7af71e3b57c6c07867224259f49563c20e0cd3b75e1d99f54b4cea4f92cc221a`.
The [measured Stage 8 finding](specs/findings/stage-8-acs-codes-area-allocation.md)
keeps the first-build timing-wrapper limit and distinguishes the immutable
seal's historical `adoption=false` from completed repository adoption. Mapping
outputs are evaluation inputs, never embedder training or model-selection data.
Stage 9 provides the offline target software described below. Four full builds failed before
publication. The fifth, `stage9_acs_targets_20261126_r5`, built and passed its guarded
`verify`. Scientific acceptance remains incomplete, as recorded in the
[Stage 9 findings](specs/findings/naics-evaluation-data-stage-9-findings.md).

### ACS target families (Stage 9 software)

The standalone `python -m embedding_data.acs_targets` module has exactly `build`,
`verify` and `compare-runs`. All run offline against an explicit `--data-dir`; they
consume authenticated Stage 8 mapping and Stage 4/5/7 selections in place. They do
not acquire data, load environment files, rebuild upstreams or refresh selections.
Stage 9 software readiness uses a tiny synthetic manifested raw CSV/DDI chain,
unchanged conversion and real builders/selectors through four ACS families plus
independent detached verification and exact replay. The first four full-data builds
(`r1` to `r4`) failed with no final bundle. Their causes, and the fix of the `r4` report
step, are in the [Stage 9 findings](specs/findings/naics-evaluation-data-stage-9-findings.md). The
guarded build `stage9_acs_targets_20261126_r5` (commit `b42a8de`) has detached pin
`674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`, took 23.3 h with a
peak footprint of 21.15 GiB, and published 11 files (9,216,276,423 bytes). Its guarded
`verify` returned `verified` in 19.3 h. No replay, `compare-runs` or independent
reconciliation ran, and every target keeps `size_gate_pending`. Fixtures are software
checks, never scientific acceptance or microdata publications.

The explicit selected upstream identities are:

| Selection | Run | External SHA-256 |
| --- | --- | --- |
| Mapping | `stage8_acs_mapping_20261018_r7` | `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` |
| Codes | `stage4_v11_20261013_r2` | `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a` |
| Geography | `stage5_geography_20261014` | `5584b122d45a3617e731f7179d53e9625eb67fd15515d0cd7a5dab366132290d` |
| IPUMS verification | `stage7_ipums_verification_20261015_r2` | `db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc` |
| IPUMS reference receipt | `stage7_ipums_references_20261015_r2` | `3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c` |

These commands describe the software interface. Run a full-data build and verify through
`scripts/stage9_guard.py` (`build RUN_ID` and `verify RUN_ID` take the options below, and
`post-checks RUN_ID --data-dir ROOT` follows). Preserve the failed attempt paths and use
fresh IDs/controls for subsequent reviewed execution. Substitute the recorded
identities above for uppercase
upstream tokens, fresh explicit target IDs, and independently saved target pins:

```bash
uv run --offline --locked python -m embedding_data.acs_targets build RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run MAPPING_ID --mapping-outputs-sha256 MAPPING_PIN --codes-run CODES_ID --codes-outputs-sha256 CODES_PIN --geography-run GEOGRAPHY_ID --geography-outputs-sha256 GEOGRAPHY_PIN --ipums-run IPUMS_ID --ipums-outputs-sha256 IPUMS_PIN --ipums-references-sha256 IPUMS_RECEIPT_PIN
uv run --offline --locked python -m embedding_data.acs_targets verify RUN_ID --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run MAPPING_ID --mapping-outputs-sha256 MAPPING_PIN --outputs-sha256 TARGET_EXTERNAL_PIN
uv run --offline --locked python -m embedding_data.acs_targets compare-runs FIRST_ID SECOND_ID --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run MAPPING_ID --mapping-outputs-sha256 MAPPING_PIN
```

A full-data build or verify runs through the guard, from a clean dedicated worktree, and
takes the same options after the run ID. The guard stops the child at 24 GiB of physical
footprint and on low disk or an expired wall-clock limit (48 h by default), and it writes
`result.json` into `data/derived/acs/target-controls/RUN_ID-guard/`. Each production write
needs the owner's go-ahead, and the guard refuses a dirty worktree and under 350 GiB of free
disk. The two guarded commands of the selected run were:

```bash
.venv/bin/python scripts/stage9_guard.py build stage9_acs_targets_20261126_r5 --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --codes-run stage4_v11_20261013_r2 --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a --geography-run stage5_geography_20261014 --geography-outputs-sha256 5584b122d45a3617e731f7179d53e9625eb67fd15515d0cd7a5dab366132290d --ipums-run stage7_ipums_verification_20261015_r2 --ipums-outputs-sha256 db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc --ipums-references-sha256 3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c --deadline-seconds 345600
.venv/bin/python scripts/stage9_guard.py verify stage9_acs_targets_20261126_r5 --data-dir /Users/lowell/Projects/embedding-data/data --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26
```

Build emits aggregate success JSON with the detached `outputs_sha256`; save it outside
the bundle. Verify authenticates that external target inventory pin before trusting
bundle content and rederives all eight ordered tables. Compare checks exact ordered
logical tables and substantive reports, excluding only top-level run ID/time; it does
not establish trust. Verify both runs with their own detached pins first. Success
exits 0, unequal comparison exits 1 and validation failure exits 2 with the fixed
`ACS target validation failed.` diagnostic. No exception row values are printed.

Each fresh `data/derived/acs/targets/RUN_ID/` contains eight Parquets:
`targets_observed`, `targets_canonical`, `targets_allocated_area_mix`, `target_units`,
`target_support`, `replicate_estimates`, `eligibility_diagnostics` and
`allocation_residuals`, plus `inputs.json`, `report.json` and `outputs.json`. Only the
first three use the unchanged ordered `targets-v1` contract. Evidence is aggregate;
person/household identifiers and source-position audit rows are never published.
Occupied final/partial names, symlinks, unsafe IDs, mixed selections, stale executing
software, unpinned inputs and changed sources are refused. Failed builds publish no
new final and clean only their exclusively owned temporary paths.

Native observed products retain delivered categories. Strict evidence requires each
family's documented nonallocation/applicability; sensitivity retains applicable
allocated, edited or unavailable evidence with flags. Civilian employment is exactly
EMPSTATD10/12; private wage/salary additionally requires CLASSWKRD22/23. Staffing
retains temporarily absent workers. Workplace mixes and commuting require at-work,
applicable domestic endpoints and applicable non-home transport (NIU is excluded).
Migration requires domestic movers MIGRATE1 2/3, from prior work/migration PUMA to
current residence PUMA; this is geographic movement, not prior-job or job-related
movement. Strict migration and matched sensitivity use annual 2024 (k=1); pooled
migration sensitivity uses 2023–2024 (k=2). Other products use 2023–2024 (k=2).

Canonical staffing and workplace mixes require frozen supported NAICS six-digit/SOC
detailed scalar leaves and recompute supported-subset denominators. Prefixes,
candidates and common ancestors cannot supply leaves; crosswalk/imputation provenance
cannot enter strict canonical products. County/MSA products allocate only observed
workplace mixes using work/migration population factors followed by typed county/CBSA
membership. They provide no allocated flows or canonical allocated products. Keep
2020 population/PUMAs, 2022 county composition, the 2025 county inventory (including
all nine Connecticut planning regions) and July 2023 delineations distinct.
Micropolitan and no-CBSA residual mass remain separate; MSA mass is not renormalized.

PERWT supplies point estimates; exactly REPWTP1–80 supply sampling variance at literal
CSV factor 1. Native weighted masses aggregate in Decimal before Float64 publication;
annual-average totals divide by k once. Signed replicate weights and ratios are
retained. Only `annual_average_total` and `forward_share` are published, for positive
full-weight cells. Shares condition on identified eligible pairs and denominators
use each numerator's exact restrictions. Allocation-conditional sampling SEs quantify
neither allocation error nor mapping uncertainty. All targets retain
`size_gate_pending`; no minimum count is chosen. Evaluation inputs must never be used
for embedder training, mining or model selection.

### Stage 26: sampled independent reconciliation of the ACS targets

`scripts/reconcile_stage9_sample.py` recomputes a seeded sample of denominator groups of every
product of `stage9_acs_targets_20261126_r5` from the Stage 8 persons, with the unchanged independent
calculation, and compares them with r5 in both directions. It also compares the set of group keys
of each product. It imports no `embedding_data` module and writes nothing into r5's run directory.
It loads no `.env`, reads no credential and builds no HTTP client. The one command is `reconcile`:

```bash
uv run --offline --locked python scripts/reconcile_stage9_sample.py reconcile stage9_acs_targets_20261126_r5 --data-dir /Users/lowell/Projects/embedding-data/data --control-dir /Users/lowell/Projects/embedding-data/data/derived/acs/target-controls/stage26_acs_sampled_reconciliation_<YYYYMMDD>_rN --outputs-sha256 674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26 --mapping-run stage8_acs_mapping_20261018_r7 --mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 --request specs/findings/stage-26-r5-request.json --seed 20261128 --random-groups 30
```

Add `--products ID,ID` for a pilot on named products (`scope: pilot`). Each run needs a new control
directory, which the script creates. An occupied or symlinked control directory is refused, and
nothing is written. Scratch goes to `<control_dir>.scratch/` and is removed on every exit. A
supervising parent stops the child at 16 GiB of physical footprint (`--memory-limit-gib`) or after
4 h. Exit 0 means equal, 1 unequal and 2 refused. A refusal prints only `Stage 26 sampled
reconciliation failed: <reason>; run <run_id>; path <path>` to stderr and leaves one `result.json`
with `status: refused`. `result.json` holds counts, keys and times, never a cell value. The values
of any mismatch go to `mismatch-values.json`, which stays under `data/`. Run one full-data job at a
time, and run the Stage 9 `pgrep` check first. Each real-data run needs the owner's go-ahead. The
[acceptance finding](specs/findings/stage-26-acs-targets-sampled-reconciliation.md) records the
selected run, its counts and its limits.

### Stage 12 worker profiles and CPS cross-sections

Both commands read pinned local inputs and publish aggregate evidence. Supply the intended
data root explicitly. Use a separate new run ID for each bundle and save its returned
`outputs_sha256` independently. The ACS output is under `derived/acs/worker-profiles/`.
The CPS output is under `derived/cps/cross-sections/`. The host checks and owner approval
for production writes apply to these runs.

```sh
uv run --offline --locked python scripts/stage12_guard.py pilot acs PILOT_RUN --data-dir ROOT --selection ACS_SELECTION.json --control-dir CONTROL/acs-pilot
uv run --offline --locked python scripts/stage12_guard.py build acs ACS_RUN --data-dir ROOT --selection ACS_SELECTION.json --control-dir CONTROL/acs-build
uv run --offline --locked python scripts/stage12_guard.py verify acs ACS_RUN --data-dir ROOT --selection ACS_SELECTION.json --outputs-sha256 ACS_PIN --control-dir CONTROL/acs-verify
uv run --offline --locked python scripts/stage12_guard.py reconcile acs ACS_RUN --data-dir ROOT --selection ACS_SELECTION.json --outputs-sha256 ACS_PIN --control-dir CONTROL/acs-audit
uv run --offline --locked python -m embedding_data.worker_profiles cps build CPS_RUN --data-dir ROOT --selection CPS_SELECTION.json
uv run --offline --locked python -m embedding_data.worker_profiles cps verify CPS_RUN --data-dir ROOT --selection CPS_SELECTION.json --outputs-sha256 CPS_PIN
```

Before each production operation, show the owner both host process listings and obtain
approval for that specific write and confirmation that the Stage 9 freeze window is closed.
Use one production job at a time. Each control directory must be new, under an existing
parent outside raw deliveries, selected inputs and both output roots. A local sibling such
as `data/derived/stage12-controls/` is suitable. Controls inside the execution checkout must
be Git-ignored so that they preserve its clean status. Use physical paths. The child uses
the control volume for its actual Polars, SQLite and replay temporaries.

The ACS pilot checks up to 50,000 evenly spaced original positions per year and the
complete wage groups with the largest eligible and distinct-value counts. Its private
aggregates go through normal final serialization, validation and reporting. The independent
source calculation compares the same domains. Inspect `response.json` for the two comparisons,
cardinalities, spill and buffer measurements, and `result.json` for sampled phase peaks,
disk lows, resource projections and admission. Each phase records full-source and complete-group
scratch, slice-dependent workspace and native temporary bytes. The guard expands sample work
using the source and output cardinalities and checks the simultaneous allocations on each
device for build, replay and independent reconciliation. A build looks for the successful matching
pilot in its sibling `acs-pilot` directory. Supply `--pilot-control` for a differently named
pilot. A repeated pilot and each retry require fresh control paths and owner approval.

The ACS guard checks the clean commit, selection bytes and software identity. It requires
350 GiB free on the build volume at launch, watches both volumes throughout each operation,
and enforces the 24 GiB child physical-footprint limit, 50/20 GiB soft/hard disk floors,
48-hour deadline and two-hour soft-stop grace. The child prepares an owned staging directory.
The child authenticates each staged member against the detached inventory and records its
filesystem identity before and after reading. The supervisor rechecks those identities and
available space after a successful monitored exit, then publishes by exclusive rename. Inspect the guard result after a stop. Any remaining `.part`
or private scratch needs the owner's separate cleanup approval.

Each selection is a JSON object. Each entry uses the form
`"codes": {"id": "RUN_ID", "sha256": "DETACHED_SHA256"}`. ACS requires `codes`, `ipums`
and `mapping`. CPS requires `codes`, `ipums`, `geography`, `acs_staffing`, `cps_units`
and `earnings`. The earnings ID names the registered snapshot under
`raw/references/stage12-cps-earnings/` and its SHA-256 authenticates `receipt.json`.
All other input pins authenticate the named run's `outputs.json`. The receipt records the
registered public pages, their original-byte hashes, and the source locators for the selected
earnings rules. Use the approved upstream identities in the Stage 12 plan.

### Stage 13 core verification

The offline interface accepts an eight-run Stage 13 selector and checks the selected historical publications. Use a new directory for each control command. Adopt V9 decisions against the detached calibration digest before freezing the comparator selection.

```sh
python -m embedding_data.stage13 calibrate --data-dir ROOT --selection SELECTOR --control-dir NEW_CAL
python -m embedding_data.stage13 select --data-dir ROOT --selection SELECTOR --control-dir NEW_SELECTION --calibration CAL --calibration-sha256 CAL_PIN --decisions DECISIONS --decisions-sha256 DECISIONS_PIN
python -m embedding_data.stage13 build RUN --data-dir ROOT --selection SELECTOR --control-dir CONTROLS --controls-sha256 CONTROLS_PIN
python -m embedding_data.stage13 verify RUN --data-dir ROOT --outputs-sha256 OUTPUTS_PIN
```

The selector is a JSON object with `"schema_version": "stage13-selection-v1"` and a `runs` object. The eight required keys in `runs` are `ita_area`, `ita_establishment`, `ipums`, `mapping`, `acs_r5`, `cps_flows`, `acs_profiles` and `cps_sections`. Each value is `{"id": "RUN_ID", "sha256": "OUTPUTS_PIN"}` using its accepted run ID and detached `outputs.json` digest. The `APPROVED` mapping records all eight pairs. [Accepted parent runs](src/embedding_data/stage13_inputs.py)

Write `v12.json` from the credential-stripped offline fixture run on the exact clean build checkout. The receipt requires the following fields. The bundle module defines the complete `V12_COMMAND` argument array and the eight keys in `FAMILIES`. [Fixture command and receipt validation](src/embedding_data/stage13_bundle.py)

| Field | Required value |
| --- | --- |
| `schema` | `stage13-v12-v1` |
| `checkout` | Object with `commit` and `tree` containing the Git IDs of `HEAD` and `HEAD^{tree}`. |
| `command`, `passes` | The exact `V12_COMMAND` array and integer `5`. |
| `credential_stripped`, `environment`, `elapsed_seconds` | Boolean `true`, a nonempty object recording the execution environment, and the measured positive duration in seconds. |
| `external_attempts` | `{"network": 0, "environment_file": 0, "live_client": 0}` |
| `family_counts` | Object with a positive integer count for each of `text_code_pairs`, `co_ownership`, `area_mix`, `staffing_pattern`, `commuting_flow`, `migration_flow`, `job_change_flow` and `worker_profile`. |

Place the calibration, adopted decisions, frozen selection, applicability receipt and exact-checkout V12 receipt together. The detached digest covers the exact bytes of `controls.json`, a JSON object keyed by sorted filenames. Each entry contains `sha256` and byte `size`.

Stage 13 uses IPUMS USA version 16.0 for ACS and IPUMS CPS version 13.0 for monthly CPS and ASEC. The Census Bureau provides the underlying ACS data. The Census Bureau and Bureau of Labor Statistics provide the underlying CPS data. The release records the citation text from each authenticated delivery and identifies the contributing samples for each use. [IPUMS USA 16.0](https://doi.org/10.18128/D010.V16.0) · [IPUMS CPS 13.0](https://doi.org/10.18128/D030.V13.0)

The five control filenames are `r32_applicability.json`, `selection.parquet`, `v12.json`, `v9_calibration.json` and `v9_decisions.json`. In the decisions file, record the owner's adoption in the nonempty top-level `approval_reference`, name the exact calibration in `calibration_sha256`, and retain the scope-specific `decision_id` and `evidence_sha256` for every native disposition.
