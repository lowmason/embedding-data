# New York DBE NAICS description pilot implementation plan

**Status: COMPLETE (2026-12-05)** — executed via executing-plans. See specs/deferred_items.md for the Stage 36 Hold.

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 34

**Goal:** Measure the text-only exact rate and verified pair yield for one New York State Unified Certification Program snapshot, report observed per-code coverage, and record the owner's disposition for the specified use.

**Architecture:** A local pipeline pins and profiles one directory export, then gives qualified reviewers a description-only queue. Frozen review decisions and copy evidence feed an offline certification join. The measured bundle is replayable and an independent script reconciles it against the pinned observations and decisions.

**Tech Stack:** Repository-locked Python 3.14, standard-library CSV and JSON, existing Polars and pytest, and Markdown.

**Spec:** [Stage 34 design](../../completed/new-york-dbe-naics-description-pilot.md), approved by the owner on 2026-12-05, revision `8314bcd`.

## Global Constraints

- Use Open NY product `pfeu-dsx6` with the default all-row scope. Include firms based outside New York. Use the U.S. six-digit NAICS 2022 universe. Keep native codes as strings and edition and authority evidence at its documented scope. Unknown edition never supplies an exact certified mapping.
- Review every distinct nonempty description key with Unicode NFKC, case folding, whitespace collapse and trim. The independent second pass covers every proposed exact item and a seeded 10% sample of each other outcome, with at least 20 items per outcome when available. A confirmed missed exact label expands the second review to the entire affected first-pass outcome.
- Apply Stage 33's copy screen at character-trigram Jaccard `>= 0.80` for normalized texts of at least eight characters on both sides. Equal nonempty keys after the second normalization also match at shorter lengths. Freeze the rubric, thresholds and review evidence before certification reconciliation. [Stage 33 group and text rules](../../completed/code-text-corpus.md#group-and-text-rules)
- Keep originals, linkage, reviewer evidence, and the candidate inventory local. Use the code and public reference tables only. Stage 36 owns release and protected-source clearance. Follow the approved field-use scope for each action. An unresolved permission holds that use. [Stage 33 admission rules](../../completed/code-text-corpus.md#admission-and-provenance)
- Work in an isolated execution checkout. Run tasks in order. Use synthetic fixtures through Task 4. Keep the top-level CLI, dependencies, lockfile, protected inputs and upstream bundles intact. `T` is the exact offline pytest invocation in each task. Run `T` for red and green, and record the failure and passing result at each checkpoint.
- Follow the repository host checks and owner's production go-ahead, including the full-suite receipt and closed Stage 9 freeze window, before controlled writes. Serialize acquisitions and full-data commands. Reuse a receipt only for an identical integration candidate and settings. [Repository production rules](../../../CLAUDE.md#task-checks-and-integration) · [Host checks](../../../README.md#cps-job-change-flows-roadmap-stage-11)

## Review Focus

1. A quoted multiline description and mixed commodity field must keep their row locator and all entry fragments, including work-code and unknown fragments. Assert this at intake in Task 1.
2. A recurrent description may expose source identity or a literal NAICS code. Assert that the blind packet retains activity wording and omits identifiers, embedded codes and private columns in Task 2.
3. A missed exact label can require independent review of an entire first-pass outcome. Assert that a partially expanded review cannot produce a freeze receipt in Task 2.
4. A familiar six-digit code with unknown edition or a historical split can agree with a blind label by coincidence. Assert the measured text-only and verified totals separately in Task 3.
5. Duplicated rows and descriptions across firms can distort the shared denominator and per-code coverage. Assert explicit reconstructed counts and a zero-coverage code in Task 4.

## Decisions

- **D1** (owner, plan review, 2026-12-05): Approved Plan 36 for inline execution via executing-plans, with fixture-backed work first and a stop before production acquisition for staffing and budget approval. Applied in: Task 5 gate.
- **D2** (owner, execution, 2026-12-05): Authorized acquisition and Task 5, confirmed the Stage 9 freeze window was closed, and directed Codex to operate the offline review workflow at $0 direct spend. Applied in: Task 5 Steps 1–4.
- **D3** (owner, execution, 2026-12-05): Approved Hold for Stage 36 pending applicable certification edition evidence and resolution of fitting and field redistribution rights. Applied in: Task 5 Step 5.

---

## File and data layout

Use `src/embedding_data/dbe_pilot.py` for the offline module CLI, `dbe_pilot_source.py` for receipt and directory intake, `dbe_pilot_review.py` for grouping and blind review, and `dbe_pilot_measure.py` for certification, copy screening and aggregation. The independent reconciliation script reads documented formats directly. The finding contains permitted aggregate evidence and references to pinned local artifacts.

The CLI is `python -m embedding_data.dbe_pilot COMMAND --data-dir ROOT …`. All commands are offline. The operator acquires public originals through the documented export route and imports them without reserializing. Commands refuse occupied output paths, invalid IDs, and bad pins. Use `manifest.sha256_file`, `target_io.relative_file`, `target_io.stage`, and `target_io.verify_inventory` where their contracts fit. Use stable record orders and sorted JSON. A refusal returns exit 2 with a reason and an artifact role or ID. Keep names, descriptions, addresses, tokens and evidence excerpts out of diagnostics.

| Location under explicit `ROOT` | Artifacts |
| --- | --- |
| `raw/ny_dbe/<snapshot_id>/` | Authorized originals, including `directory.csv`, the distribution schema and dictionary, plus `snapshot.json` with the source, reference, rights and raw-manifest pins. |
| `derived/ny_dbe/pilot-work/<review_id>/` | Local `rows.jsonl`, `entries.jsonl`, `linkage.jsonl`, `assignments.jsonl`, `blind.csv`, and `prepare.json`. Place operator-reviewed files and blind packets for each reviewer in separate role-scoped directories. |
| `derived/ny_dbe/pilot-work/<review_id>/frozen/` | Immutable `annotations.jsonl` and `review.json` with hashes of the review inputs, the frozen decisions and the completed coverage check. |
| `derived/ny_dbe/pilot/<run_id>/` | Local `units.jsonl`, `per_code.csv`, `report.json`, `inputs.json` and detached `outputs.json`. `units.jsonl` is the frozen candidate inventory and records eligibility and evidence. |

### Task 1. Pin and parse a directory snapshot

**Files:**

- Create: `src/embedding_data/dbe_pilot.py`, `src/embedding_data/dbe_pilot_source.py`
- Test: `tests/test_dbe_pilot_source.py`

**Interfaces:**

- `import_snapshot(data_dir: Path, snapshot_id: str, intake_file: Path) -> str` returns the SHA-256 of `snapshot.json`. `intake_file` is an operator JSON receipt with artifact roles, local originals, URLs, retrieval and reference dates, export scope, size and hash, and dated permission decisions with evidence. The receipt includes the expected export row count when independently documented for that publisher revision, and a reason when unknown. Each permission records `action`, `fields`, `status` (`supported`, `prohibited`, `unresolved`), `evidence`, and `attribution`. Acquisition, local retention and annotation, aggregate publication, fitting and field redistribution are distinct actions. Known date gaps carry a reason.
- `load_snapshot(data_dir: Path, snapshot_id: str, snapshot_sha256: str) -> Snapshot` authenticates the detached pin before projected reads. `Snapshot.rows` contains `row_id`, original description, legal name and principal address, optional documented firm ID, and raw commodity field. `Snapshot.entries` contains `row_id`, `ordinal`, `raw_entry`, `kind` (`naics`, `ny_work`, `unrecognized`, `malformed`), nullable `native_code`, `source_title`, `native_edition`, `authority` and evidence locators. `Snapshot.receipt` exposes the pinned scope and rights.
- CLI `import-snapshot SNAPSHOT_ID --intake FILE` prints `snapshot_sha256=<hash>` and also records the raw artifacts through the existing manifest. Intake and read operations share the receipt validator.

- [x] **Step 1. Write intake tests.** Use fake downloads and redirects represented by exact local bytes. Include:

  ```python
  assert [row.row_id for row in snapshot.rows] == ['test-snapshot:1', 'test-snapshot:2']
  assert snapshot.rows[0].description == 'Long-distance freight, refrigerated\nPrimary work.'
  assert [(e.kind, e.native_code) for e in snapshot.entries] == [
      ('naics', '484230'), ('ny_work', '050C'), ('unrecognized', None),
  ]
  assert snapshot.entries[0].native_edition is None
  ```

  Also assert exit `2` and no published receipt for duplicate headers, schema drift, truncated CSV, a header masquerading as a whole export with a mismatching stated row count, supported acquisition paired with unresolved retention, and altered bytes under a valid receipt pin. A structurally valid header-only fixture with zero expected rows is accepted. A refused publication or fitting decision must preserve the local pilot when local permissions are supported.
- [x] **Step 2. Run red.** `T`: `uv run --offline --locked pytest tests/test_dbe_pilot_source.py -q`. Expect missing intake interfaces.
- [x] **Step 3. Implement intake and decoding.** Validate the pinned export schema and exact field map before using data. Current publisher column metadata identifies `Business Description` and `Commodity Code(s)` (`business_description`, `commodity_codes`). Register the consolidated layout and use strict CSV parsing including multiline fields. Split the documented commodity list in source order and split each fragment's code from its title once. Use pinned NAICS/NYSDOT references and layout evidence to distinguish work codes and NAICS, leave namespace collisions unresolved, and retain shorter confirmed NAICS as broader entries. Blank commodity fields have zero entries. Preserve undocumented edition as null. Use published partner authority for a confirmed NAICS entry and a specific certifier only where supported. Freeze and record the exact header, parser version, count evidence and raw manifest entries. Keep failed staging out of the readable namespace. [Publisher column metadata](https://data.ny.gov/api/views/pfeu-dsx6/columns.json)
- [x] **Step 4. Run green and inspect the projected schema.** Run `T`. Expect pass and complete row and fragment accounting, including the zero-row fixture.
- [x] **Step 5. Commit the Task 1 files.** Commit message `feat: pin New York DBE directory snapshots`.

### Task 2. Build and freeze the blind review

**Files:**

- Create: `src/embedding_data/dbe_pilot_review.py`, `specs/new-york-dbe-naics-review-rubric.md`
- Modify: `src/embedding_data/dbe_pilot.py`
- Test: `tests/test_dbe_pilot_review.py`

**Interfaces:**

- `prepare_review(snapshot: Snapshot, work_dir: Path, link_evidence: Path | None) -> str` writes the work files and returns the SHA-256 of `prepare.json`. `linkage.jsonl` has one row per raw row with `row_id`, `firm_group_id`, `status` (`confirmed`, `possible`, `unavailable`), and linkage evidence. `assignments.jsonl` connects `row_id`, `description_key`, and optional `item_id`, including blanks. `blind.csv` has exactly `item_id,description`. `load_prepared(work_dir: Path, prepare_sha256: str) -> PreparedReview` verifies and exposes those artifacts plus the private observation rows and entries.
- `second_queue(work_dir: Path, prepare_sha256: str, primary_file: Path, adjudication_file: Path | None) -> list[str]` returns required item IDs ordered by ID. `freeze_review(work_dir: Path, prepare_sha256: str, review_inputs: Path) -> str` returns the SHA-256 of `review.json`. The inputs name pinned primary, second, adjudication, reference and time-ledger files, role IDs and rubric version. The reviewer reference index supplies `reference_id`, `code`, and locator for each admissible citation, including broader nodes. Each decision has `item_id`, `reviewer_id`, `outcome`, nullable `code`, `candidates`, `reference`, and `reason`. An adjudication adds the reason for the final choice or an unresolved result. `load_frozen(work_dir: Path, review_sha256: str) -> FrozenReview` authenticates and reads the frozen annotation map, review diagnostics and preparation pin.
- CLI `prepare REVIEW_ID --snapshot-id ID --snapshot-sha256 PIN [--link-evidence FILE]`, `assign-second REVIEW_ID --prepare-sha256 PIN --primary FILE [--adjudication FILE] --out FILE`, `freeze REVIEW_ID --prepare-sha256 PIN --review-inputs FILE`. `prepare` and `freeze` print the corresponding detached pin. `assign-second` writes the blind columns only.

- [x] **Step 1. Write blind review and freeze tests.** Use text with a repeated name, a literal NAICS code, a six-digit quantity, and a code-only description. Assert that the firm name and explicit code disappear from the packet, the quantity and activity remain, and the code-only item is retained as `unmapped` in the frozen results. Include exact duplicate descriptions across two firms and a potential firm link. Use 25 first-pass `broader` decisions, one confirmed miss among the 20 initially checked, and a missing decision after expansion.

  ```python
  assert blind.fieldnames == ['item_id', 'description']
  assert 'NAICS 484230' not in reviewer_text
  assert '123456 pounds' in reviewer_text
  assert initial_broader_ids <= set(expanded_queue)
  assert len(initial_broader_ids) == 20
  assert len(expanded_broader_ids) == 25
  with pytest.raises(ValueError, match='missing second review'):
      freeze_review(work_dir, prepare_pin, incomplete_inputs)
  ```

  Also assert that repeated normalized descriptions have one item ID, possible links stay provisional, identical role IDs are refused for the primary and second review, and an unresolved exact-code disagreement stays `ambiguous`.
- [x] **Step 2. Run red.** `T`: `uv run --offline --locked pytest tests/test_dbe_pilot_review.py -q`. Expect missing blind review interfaces.
- [x] **Step 3. Implement grouping, the rubric and the review checkpoints.** Use an authoritative firm ID where documented. Otherwise match normalized legal name plus complete principal address within the snapshot, and send same-name address conflicts and same-address plausible name variants to the local linker. Complete, unique groups without a plausible conflict count as confirmed. Resolve a possible link only from ledger evidence. Use opaque sequential item IDs assigned after stable sorting by the SHA-256 of the exact text key, with the key as tie-breaker. Choose wording from the lowest row ordinal before redaction. Mask known firm identifiers appearing in that wording and explicitly marked NAICS code tokens. Inspect bare digit-only or work-code-like fragments during blind preparation while preserving ordinary quantities. When identifiers differ across rows sharing a key, mask the union of evidenced identifiers. Store redaction counts and reasons locally.
- [x] **Step 4. Implement review validation and freezing.** Version the rubric `ny-dbe-naics-review-v1`, include the approved outcome definitions and synthetic cases, and fix the sampling seed to `20261205`. For each first-pass outcome other than exact, rank items by SHA-256 of `seed:outcome:item_id`, then take `min(n, max(20, ceil(0.10*n)))`. For exact, take all. Require an independent second decision and blind adjudication for disagreements, with decisions and timing logged before the certified join. Validate codes and references against the pinned reviewer reference inventory. Recompute the expanded queue from adjudicated misses before publishing `review.json`. Keep prior versions for audit and reject changed bytes under a pin.
- [x] **Step 5. Run green and inspect packets.** Run `T` and the Task 1 tests. Expect pass and identical blind columns for both reviewers. Confirm that each required item has a final decision before freeze.
- [x] **Step 6. Commit the Task 2 files.** Commit message `feat: freeze blinded DBE description reviews`.

### Task 3. Resolve certification and independent wording

**Files:**

- Create: `src/embedding_data/dbe_pilot_measure.py`
- Modify: `src/embedding_data/dbe_pilot.py`
- Test: `tests/test_dbe_pilot_measure.py`

**Interfaces:**

- `select_references(data_dir: Path, references_file: Path, references_sha256: str) -> References` verifies the reference receipt and returns canonical and native nodes, official concordance evidence, and reference entries with `reference_id`, `vintage`, `kind`, `code`, `text`, `source_locator`. The receipt names each reference's path, size, hash, source locator, edition and use scope. The local `naics_reference_entries.jsonl` projection uses the same entry fields as `References` and is pinned with its original inputs and extraction procedure.
- `copy_review_queue(prepared: PreparedReview, frozen: FrozenReview, references: References) -> list[CopyHit]` returns `item_id`, matching text, score and reference or template evidence with opaque locators. `verify_units(prepared: PreparedReview, frozen: FrozenReview, references: References, evidence_file: Path) -> list[Unit]` returns one unit per denominator key. Each `Unit` carries description key, optional confirmed firm group ID, source row IDs, text outcome, optional exact code, verification status, supporting entry locators, copy status, all flags, and optional primary failure reason. `evidence_file` pins copy dispositions and any edition/assignment clarification with cited scope.
- CLI `copy-review REVIEW_ID --review-sha256 PIN --references FILE --references-sha256 PIN --out FILE` writes local reviewer input. Verify the frozen review before any operation joins a text decision with directory certification evidence.

- [x] **Step 1. Write certification and copy-screen tests.** Use proposed exact `484230` for five units: verified native 2022 with multiple certified codes, unknown edition with the same digits, a documented historical split, an exact taxonomy copy, and an unresolved near copy. Include a sixth unit with a frozen broader label and a single exact certified code. Assert:

  ```python
  assert [unit.outcome for unit in units] == ['exact'] * 5 + ['broader']
  assert [unit.verified for unit in units] == [True, False, False, False, False, False]
  assert [unit.primary_failure for unit in units[1:5]] == [
      'edition_unresolved', 'mapping_unsupported', 'reference_copy', 'copy_unresolved',
  ]
  ```

  Add a supported single-destination full-native historical mapping, missing same-row evidence, a provisional row with sufficient same-row evidence, and text whose punctuation-normalized key matches despite short length. Assert trigram results at and immediately below `0.80`, and compare the optimized positive-threshold matching to exhaustive results on a synthetic corpus. Tamper with the frozen review receipt and expect refusal before the certified join.
- [x] **Step 2. Run red.** `T`: `uv run --offline --locked pytest tests/test_dbe_pilot_measure.py -q`. Expect missing reference, copy and verification interfaces.
- [x] **Step 3. Implement reference selection and certification mapping.** Use `stage4_v11_20261013_r2` with detached pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`. Authenticate `outputs.json`, validate the run and `codes-ita-v1`, and verify only the declared NAICS node and relation members used by the pilot (`naics_nodes.parquet`, `naics_native_nodes.parquet`, `naics_concordance.parquet`). Reuse the existing reference/index parser where it accepts a verified public-original projection. Use the Census NAICS 2022 manual and index, with a pinned structured definition projection linked to chapter or page, compared against the canonical code inventory. Preserve code, reference type and source location. For earlier editions, compose official links only where every traversed leg covers the complete source industry and has one target. Require scope evidence for partial or complex links; preserve their candidate sets when exactness is unproved. A current code is exact only when the source edition is documented and the code is a national industry. Use certification entries from rows carrying the exact reviewed description key. [Stage 4 inventory](../../findings/v11-ita-naics-mapping.md#bundle-inventory-and-exact-schemas) · [Census manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf) · [Public index pin](../../findings/stage-10-ita-establishment-targets.md)
- [x] **Step 4. Implement copy review and unit eligibility.** Index normalized reference entries and within-source descriptions by trigrams. Compare candidate pairs from shared postings and compute exact set Jaccard. Test the secondary normalized equality rule separately. Direct exact matches to reference wording are copies. On other eligible reference matches, keep the reviewer decision and supporting text locator. Review recurring wording across confirmed or provisional records for syndicated templates and retain the template evidence. Treat unresolved flags as ineligible wording. Give the copy reviewer only the description, matched text and opaque locators, with certification results hidden. Preserve overlapping flags. For text-exact failures, use this primary-reason order: `reference_copy`, `template`, `copy_unresolved`, `certification_conflict`, `mapping_unsupported`, `edition_unresolved`, `certification_absent`. Unresolved authority also uses `mapping_unsupported` with its own flag. Provisional linkage is an orthogonal flag. Check that every exact-but-unverified unit has one primary reason.
- [x] **Step 5. Run green.** Run `T` and the Task 2 tests. Expect pass, a certified join that preserves frozen outcomes, and full accounting of copy dispositions.
- [x] **Step 6. Commit the Task 3 files.** Commit message `feat: verify DBE description pairs against certified codes`.

### Task 4. Aggregate, replay and reconcile independently

**Files:**

- Modify: `src/embedding_data/dbe_pilot.py`, `src/embedding_data/dbe_pilot_measure.py`
- Create: `scripts/reconcile_dbe_pilot.py`, `tests/test_dbe_pilot_report.py`

**Interfaces:**

- `summarize(units: list[Unit], references: References, diagnostics: dict) -> tuple[dict, list[dict]]` produces the report and per-code rows in canonical code order. The report includes raw row, blank, collapsed and provisional counts, both numerators and their common denominator, confirmed-only equivalents, quality/review/loss counts, and measured cost. Each per-code row contains `code`, `exact_units`, `verified_units`, `exact_texts`, `verified_texts`, `exact_confirmed_firms`, `verified_confirmed_firms`, `exact_provisional_units`, `verified_provisional_units`.
- `measure(data_dir: Path, run_id: str, run_inputs: Path) -> str` returns the detached `outputs.json` hash. `run_inputs` pins the snapshot, review work, freeze, references, copy/edition evidence and cost records. The output `inputs.json` adds runtime, software/lock hashes and input pins. `verify(data_dir: Path, run_id: str, outputs_sha256: str) -> None` verifies pins and replays the deterministic output members against the original bundle. Cost replay reads the pinned cost inputs.
- CLI `measure RUN_ID --run-inputs FILE`, `verify RUN_ID --outputs-sha256 PIN`, and `scripts/reconcile_dbe_pilot.py RUN_ID --data-dir ROOT --outputs-sha256 PIN`. Both checks print `equal` and exit 0 on agreement. Independent reconciliation exits 1 on aggregate mismatch and 2 on missing or unauthenticated inputs.

- [x] **Step 1. Write end-to-end counter and tamper tests.** Use seven source rows. Two equal rows are one A firm-description unit. B and provisional C share that description. A has a second exact text for the same code. A blank row and D's broader text complete the fixture. Let only B fail certified verification among the exact units. Include an unused canonical code. Assert:

  ```python
  assert summary['denominator'] == 5
  assert (summary['text_only_exact_n'], summary['verified_pair_n']) == (4, 3)
  assert (summary['confirmed_denominator'], summary['confirmed_verified_n']) == (4, 2)
  assert (used['exact_texts'], used['verified_texts']) == (2, 2)
  assert (used['exact_confirmed_firms'], used['verified_confirmed_firms']) == (2, 1)
  assert (used['exact_provisional_units'], used['verified_provisional_units']) == (1, 1)
  assert unused['exact_units'] == unused['verified_units'] == 0
  assert empty_summary['text_only_exact_rate'] is None
  assert empty_summary['verified_pair_yield'] is None
  ```

  Test normal CLI entry points, detached pin refusal, and an internally consistent rehashed report with a false numerator. The independent script must exit `1` on the false numerator after authenticating the new detached hash. A report with publication rights unresolved stays local even when replay passes.
- [x] **Step 2. Run red.** `T`: `uv run --offline --locked pytest tests/test_dbe_pilot_report.py -q`. Expect missing report and replay interfaces.
- [x] **Step 3. Implement report and detached replay.** Compute both rates as numerator divided by the same number of nonempty units, use JSON `null` for an empty denominator, and include the provisional counts and confirmed-only rates. Include all observed outcomes, exact/reference/near-copy and template diagnostics, text and firm duplication concentration, unknowns and primary losses. Emit every canonical national industry, including zeroes. Pin and verify every output member before publication, and replay schema, member content and order. Use clean-run software and lock hashes and deterministic inputs for the replay. Record elapsed time, reviewer and adjudicator hours, compute time, storage bytes, and direct spend with units.
- [x] **Step 4. Implement independent reconciliation.** Use the standard library and Polars with no `embedding_data` imports. Verify detached and upstream pins. Read the pinned CSV, link decisions, row-to-item projection, annotation, copy and certification evidence, and frozen units. Independently reconstruct raw row, nonblank, collapsed and provisional counts, both numerators and rates, primary loss totals and all per-code count columns. Check every verified unit has a same-description row entry with matching mapped code and reviewer-supported independent wording. Check exact and verified unit totals sum across codes, with distinct text and firm counts validated inside each code. Echo aggregate differences only.
- [x] **Step 5. Run green and the fixture chain.** Run `T`, then `uv run --offline --locked pytest tests/test_dbe_pilot_source.py tests/test_dbe_pilot_review.py tests/test_dbe_pilot_measure.py tests/test_dbe_pilot_report.py -q`. Expect pass, exact replay and independent reconciliation on the fixture, and diagnostic refusal for the tampered outputs.
- [x] **Step 6. Commit the Task 4 files.** Commit message `feat: report and independently reconcile DBE pilot yield`.

### Task 5. Run the measured pilot and record the disposition

**Files:**

- Create: `specs/findings/stage-34-new-york-dbe-naics-description-pilot.md`

**Interfaces:**

- Consumes the Task 1–4 CLI and receipts at a clean integration candidate, plus the execution owner's approval and agreed staffing. Produces a pinned finding and an admit, hold, or reject disposition scoped to the release, fields, and uses. Stage 36 receives the candidate inventory locator and hash only through approved access and only when the source is admitted.

- [x] **Step 1. Qualify software and reviewer capacity.** Run the repository process checks, then `uv run --offline --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose`, `uv run --offline --locked behave`, and `uv lock --check`. Record each result and the candidate tree. Assign a local intake/linkage operator, a primary NAICS reviewer, an independent second NAICS reviewer, a blind adjudicator and a copy reviewer. The operator assigns access by role. Calibrate on the rubric's synthetic set, including codes `484230` and `484`, copy boundaries and ambiguous wording. Capture minutes per item and revise the proposed planning envelope of **320 reviewer person-hours and $0 in direct spend** before acquisition with the owner's agreement. Budget for the full primary pass and a possible full second pass. A review exceeding the agreed budget remains incomplete until the owner reauthorizes capacity. A partial review cannot be reported as the full snapshot.

  > Deviation: Codex filled the operational roles. The primary and second passes, adjudicator and copy reviewer used separate local requests with shared model weights. Final calibration selected Gemma 4 26B-A4B after timed trials. The finding reports offline process time. No human review hours were incurred.

- [x] **Step 2. Establish rights and import one snapshot.** Review publisher terms and field notices, prepare the intake record, and obtain the repository's production go-ahead. Take the unfiltered CSV distribution for `pfeu-dsx6` as documented by the catalog, with the matching schema, dictionary and terms. Preserve response provenance and validate the count/header against the same publisher version when available. Pin Stage 4, Census originals and structured projections, and documented NYSDOT work-code evidence. Notify the owner of any refusal or edition evidence gap. Where the publisher's clarification is material, record the exact question for the owner to route or explicitly authorize. The pilot can measure blind text support when edition evidence is unresolved and local analysis is permitted. If rights prevent acquisition or annotation, record that obstacle for the disposition and mark both measurements as unavailable. [Export catalog](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) · [Open NY terms](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52)

  > Deviation: The NYSDOT guide substantiated its explicit examples. Other unrecognized work entries remained unresolved. The source documentation established no certification edition for the pinned export.

- [x] **Step 3. Run intake and freeze the full review.** Use locally chosen IDs and receipt paths in the following commands, checking the repository host gate for each production write. Save `SNAPSHOT_PIN`, `PREPARE_PIN` and `REVIEW_PIN` from output. Resolve linkage separately from review. Give the primary and second reviewers only their permitted packets, repeat `assign-second` after recorded missed-exact adjudications, validate the full expanded queue, and freeze decisions before reconciliation.

  ```bash
  uv run --offline --locked python -m embedding_data.dbe_pilot import-snapshot "$SNAPSHOT_ID" --data-dir "$DATA_DIR" --intake "$INTAKE"
  uv run --offline --locked python -m embedding_data.dbe_pilot prepare "$REVIEW_ID" --data-dir "$DATA_DIR" --snapshot-id "$SNAPSHOT_ID" --snapshot-sha256 "$SNAPSHOT_PIN" --link-evidence "$LINK_EVIDENCE"
  uv run --offline --locked python -m embedding_data.dbe_pilot assign-second "$REVIEW_ID" --data-dir "$DATA_DIR" --prepare-sha256 "$PREPARE_PIN" --primary "$PRIMARY_FILE" --out "$SECOND_PACKET"
  uv run --offline --locked python -m embedding_data.dbe_pilot freeze "$REVIEW_ID" --data-dir "$DATA_DIR" --prepare-sha256 "$PREPARE_PIN" --review-inputs "$REVIEW_INPUTS"
  ```

  For an expanded queue, rerun `assign-second` with `--adjudication "$ADJUDICATION_FILE"` and a fresh `--out` path. The operator combines the newly required decisions with the first second-pass return in the pinned second-review file. Freeze only after every item in the expanded queue has a decision.

- [x] **Step 4. Freeze copy and edition evidence and run the measurement.** Record complete copy dispositions, edition evidence and confirmed authority scope in the pinned run inputs. Freeze the costs measured through annotation as report inputs. Time measurement and replay separately and add those actual costs to the finding. Save the detached `OUTPUTS_PIN`. Verify both forms of replay with the same authorized inputs and record zero differences.

  ```bash
  uv run --offline --locked python -m embedding_data.dbe_pilot copy-review "$REVIEW_ID" --data-dir "$DATA_DIR" --review-sha256 "$REVIEW_PIN" --references "$REFERENCES" --references-sha256 "$REFERENCES_PIN" --out "$COPY_PACKET"
  uv run --offline --locked python -m embedding_data.dbe_pilot measure "$RUN_ID" --data-dir "$DATA_DIR" --run-inputs "$RUN_INPUTS"
  uv run --offline --locked python -m embedding_data.dbe_pilot verify "$RUN_ID" --data-dir "$DATA_DIR" --outputs-sha256 "$OUTPUTS_PIN"
  uv run --offline --locked python scripts/reconcile_dbe_pilot.py "$RUN_ID" --data-dir "$DATA_DIR" --outputs-sha256 "$OUTPUTS_PIN"
  ```

- [x] **Step 5. Record the finding and obtain the disposition.** Include source/edition evidence, field-use decisions, pins, aggregate numerators and denominator, both rates, observed per-code counts including zero coverage, review agreement, ambiguity and unmapped counts, taxonomy/template and duplicate counts, provisional linkage and cost. Keep any results whose aggregate publication rights are unresolved in the local report, and record the gap at the permitted level in the finding. Recommend and record the owner's disposition with reasons and permitted uses. An edition or rights hold remains usable pilot evidence where the underlying measurement and reporting were permitted. It supplies no admission to Stage 36. Run `git diff --check`, resolve document links, and reconcile transcribed aggregates to `report.json` and `per_code.csv`.
- [x] **Step 6. Commit the permitted aggregate finding.** Commit message `docs: record measured Stage 34 DBE source decision`. Then apply the writing-plans completion protocol, including the Stage 34 roadmap stamp and Stage 36 handoff. Keep the outcome-specific admission and the later clearance receipt distinct.

## Handoff to later stages

- **Stage 36** receives both rates, the per-code aggregate locator, and the
  approved Hold for the pinned Open NY export. Certification edition evidence
  is missing, and fitting and field redistribution rights remain unresolved.
  The candidate inventory stays local on Hold. The Plan 36 backlog item
  defines when to reconsider, and Stage 36 protected-source clearance applies
  separately if a source is admitted. → item: 36-new-york-dbe-naics-description-pilot
  [Stage 34 finding](../../findings/stage-34-new-york-dbe-naics-description-pilot.md) ·
  [Backlog item](../../deferred_items.md#36-new-york-dbe-naics-description-pilot--2026-12-05)
