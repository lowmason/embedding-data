# Stage 34a DBE source qualification implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 34a

**Goal:** Record an owner-approved disposition for one alternative DBE export, using a bounded local pilot only if the export clears the documentation gate.

**Architecture:** Start with a release-specific evidence record and an owner checkpoint that can close the stage on Hold or Reject. A documented export allows a narrowly scoped offline adapter and a deterministic review sample. Reuse the Stage 34 review and measurement contracts, then verify the sample and yield against the pinned original by detached replay and independent reconciliation.

**Tech Stack:** Repository-locked Python 3.14, standard library, existing Polars and pytest, and Markdown.

**Spec:** [Owner-approved Stage 34a design](../stage-34a-dbe-source-qualification.md).

## Global Constraints

- Start with Arizona. Hold for material gaps that may be resolved. Switch focused screening to North Dakota if evidence shows Arizona has no eligible export or applicable terms prohibit the required use. Screen each candidate independently. [Design approaches](../stage-34a-dbe-source-qualification.md#approaches)
- Clear one export, DBE population, field scope and proposed use before pilot acquisition. Obtain support for acquisition and retention of all delivered bytes, and record separate decisions for local analysis and annotation, aggregate publication, fitting and field redistribution. Bind the description's authorship and the certification entries' assignment and native edition to the same export and eligible records. [Documentation gate](../stage-34a-dbe-source-qualification.md#documentation-gate)
- Publisher questions go to the owner for routing. Pause before contacting a publisher and before any production acquisition. The current design approval grants neither. Follow the repository process checks before commits and full test runs. Later operational approval requires a full-suite receipt on the candidate tree, both README process checks, a confirmed closed Stage 9 freeze window and separate go-ahead for each controlled production write. Serialize acquisition, imports and full-data builds. [Production rules](../../CLAUDE.md#task-checks-and-integration) · [Host rule](../../README.md#cps-job-change-flows-roadmap-stage-11)
- Review at most 200 eligible nonblank units, using reproducible sampling before annotation and without stratifying by certified code. Use the Stage 34 code-blind rubric, including second review of all first-pass exacts and a seeded 10% of each other outcome, with a minimum of 20 or the full outcome if smaller. Expand if adjudication finds a missed exact. Staff for a possible full second pass, with zero direct spend.
- Use exact and near-copy rules from Stage 34. Character-trigram Jaccard uses `>= 0.80` with eight or more normalized characters on both sides. Equal nonempty normalized keys also match below that length. Preserve original code strings and edition evidence. A verified pair needs an independently supported six-digit NAICS 2022 label and a matching certified entry, with official whole-industry evidence for any historical mapping. [Stage 34 rubric](../new-york-dbe-naics-review-rubric.md) · [Stage 33 wording rules](../completed/code-text-corpus.md#group-and-text-rules)
- Use synthetic fixtures until the controlled production gate. Keep raw text, linkage, annotations and the candidate inventory local. Use permitted classification references only. Stage 36 owns protected-source clearance and release. Stage 35 scheduling and the pinned New York Hold are outside this plan. [Source-role register](../completed/code-text-corpus.md#source-role-register) · [Admission and provenance](../completed/code-text-corpus.md#admission-and-provenance)

## Review Focus

1. A downloadable file whose terms omit a delivered contact field leads to documentation Hold or a publisher-supported restricted export. Verify this at the Task 1 checkpoint and at the Task 2 import entry point.
2. A reordered export can provide the same documented fields, but a renamed or missing field can change their meaning. Prove the Task 2 importer accepts only layouts the selected revision documents and publishes no receipt on drift.
3. Repeated rows and identical descriptions across firms can distort sampling and expose company names. Assert the sampled unit count and the blind packet content in Task 3, including masks drawn from rows sharing the key.
4. A provisional row needs its own qualifying certification. Unknown editions, unsupported mappings or templates found against an unsampled description leave text-only counts intact and can prevent a verified pair. Assert both rates and per-code firm counts in Task 4.
5. A rehashed run can carry a plausible but incorrect sample or per-code report. The independent Task 5 entry point must reject disagreements even if the detached inventory authenticates.

## Decisions

- **D1** (owner, brief, 2026-12-05). Added Stage 34a before Stage 36 and authorized the documentation screen. Recorded in the [roadmap](../naics-evaluation-data-roadmap.md#stage-34a). Applied in Task 1.
- **D2** (owner, design review, 2026-12-05). Arizona first, with Hold for unresolved material gaps and North Dakota as fallback if the export or required uses are ruled out. Applied in Task 1.
- **D3** (owner, design review, 2026-12-05). Take exact publisher questions to the owner for routing and obtain separate authorization for outreach. Applied in Task 1.
- **D4** (owner, design review, 2026-12-05). One export must clear the documentation gate before acquisition. Approved the 200-unit cap, blind review and separate production gates. Applied in Global constraints and Tasks 1–6. D2–D4 are recorded in the [design](../stage-34a-dbe-source-qualification.md#disposition-and-owner-decisions).
- **D5** (owner, plan review, 2026-12-05). Approved Plan 37 and inline execution of the Arizona documentation screen through the owner checkpoint, where work pauses before publisher outreach or acquisition. Applied in Task 1.
- **D6** (owner, execution, 2026-12-05). Authorized synthetic fixture implementation of the Arizona pilot using the working field assumption. A synthetic workbook contract supplies Tasks 2–5. A production intake still requires a qualifying export under Task 1. Stop before publisher outreach or real-data acquisition.

---

## File and data layout

| File | Responsibility |
| --- | --- |
| `specs/findings/stage-34a-dbe-source-qualification.md` | Record the documentation evidence, exact gaps, owner checkpoints, permitted pilot aggregates and disposition. |
| `src/embedding_data/dbe_qualification_source.py` | Import the one documented layout and project it into the existing `Snapshot`, `Row` and `Entry` shapes. |
| `src/embedding_data/dbe_qualification_review.py` | Group, sample and write compatible blind packets and frozen sample evidence. |
| `src/embedding_data/dbe_qualification_measure.py` | Compare wording, match frozen exact judgments to certified entries, summarize and replay. |
| `src/embedding_data/dbe_qualification.py` | Expose one offline module CLI with an explicit `--data-dir` on every command. |
| `scripts/reconcile_dbe_qualification.py` | Independently reconstruct the sample and the measured claims from original bytes and pinned evidence. |

Use `ROOT/raw/dbe-qualification/<snapshot_id>/` for originals and
`snapshot.json`, `ROOT/derived/dbe-qualification/work/<review_id>/` for
private preparation and review artifacts, and
`ROOT/derived/dbe-qualification/runs/<run_id>/` for measured bundles.
Use existing manifest and inventory utilities. Restrict private directories
and review packets to assigned local roles. Use sorted JSON and stable record
order. Refuse occupied paths and bad pins. Commands print the
corresponding pin or count on success. On refusal, exit 2 with a reason and
artifact role or run ID, keeping firm details and local evidence out of logs.
Preserve existing Stage 34 files and command behavior.

## Synthetic workbook contract

D6 uses layout `synthetic-az-utracs-v1` and one worksheet named
`Synthetic AZ UTRACS DBE`. Its ordered headers are `Firm ID`, `Firm Name`,
`Street`, `City`, `State`, `Business Description`, `DBE Status`,
`Certified NAICS`, `NAICS Edition`, `Certifier`, and `Certification Title`.
An `Active DBE` row carries its description and at most one certification
entry. Multiple entries can repeat the same firm-description observation.
Use text cells throughout, including for identifiers, codes and editions.
The source locator is the snapshot ID and worksheet row number. A blank
edition stays unknown. The intake receipt records the layout, generated
workbook hash and byte size, expected row count, creation time, and
field-level fixture permissions. Fixture files and reference runs live in
temporary data roots. The fixture manifest lives inside each snapshot, so
workbook, receipt and provenance publish in a single directory rename.
The pinned review time ledger starts with
`review_mode: synthetic`, `shared_model_weights: false` and a nonnegative
`elapsed_seconds`.

The module CLI is `python -m embedding_data.dbe_qualification`. Exercise
the full workflow and independent verification with
`uv run --offline --locked pytest tests/test_dbe_qualification_reconcile.py -q`.
The test generates its own workbook and classification references, runs the
commands, and checks both a valid result and deliberately rehashed changes.

### Task 1. Screen the documented export and obtain the owner's disposition or clearance to plan its intake

**Files**

- Create: `specs/findings/stage-34a-dbe-source-qualification.md`

**Interfaces**

- Consumes the [initial screen](../findings/stage-34a-alternative-dbe-source-screen.md#what-would-advance-a-candidate), the design and publisher documents. Produces a release and field evidence table and an owner-recorded branch decision. No row-level record or raw export is needed.
- A candidate that clears the screen produces an intake contract listing exact product, route, format, release definition, eligible population and filters, source header or schema, grain, association keys, code entry encoding, grouping and masking fields, permission scope and supporting document locators. Record which source columns supply each internal field, plus any selector and how the selected export exposes it. Accept input naming and formatting only as documented for that export.

- [ ] **Step 1. Complete the Arizona release and field evidence table.** Use the design's publisher questions as the index. For each claim record the applicable product, export, population, field, date, document locator and conditions. Check that the authority and vintage rule covers legacy or interstate entries or identifies a permitted subset. Record which use is supported, unresolved or prohibited for each field. Pin the applicable documentation or response when permitted. Leave export bytes and their pin pending.
- [ ] **Step 2. Apply the documentation decision.** For example, if access and retention cover the description but omit one delivered contact field, record Hold for that export unless the publisher documents a restricted export and permissions for all delivered bytes. If evidence leaves a material gap, record its exact question, proposed owner routing, and reopening criterion. Pause before outreach. If evidence rules Arizona out, apply the gate to North Dakota before closing the stage or proposing the one qualifying export. A stage-level Hold or Reject goes directly to Task 6, Step 5.
- [ ] **Step 3. Review the intake contract.** For an export that clears the gate, compare its documented schema and value formats with `dbe_pilot_source.py` and the workflow in Plan 36, Task 5. Record exact column and locator mappings, source filters and count or count-gap reason. Obtain owner approval of the role, fields and supported uses. Freeze the contract before Task 2. A schema gap returns to Step 2. [Plan 36 workflow](completed/36-new-york-dbe-naics-description-pilot.md#task-5-run-the-measured-pilot-and-record-the-disposition)
- [ ] **Step 4. Verify and commit the permitted documentation.** Run `git diff --check` and resolve local links. Check every supported claim against its cited scope. Check that a documentation Hold records both pilot measurements as unavailable. Commit as `docs: record Stage 34a export qualification evidence`.

### Task 2. Import one documented layout with pinned provenance

**Files**

- Create: `src/embedding_data/dbe_qualification_source.py`, `src/embedding_data/dbe_qualification.py`
- Test: `tests/test_dbe_qualification_source.py`

**Interfaces**

- `import_snapshot(data_dir: Path, snapshot_id: str, intake_file: Path) -> str` returns the detached SHA-256 of `snapshot.json`.
- `load_snapshot(data_dir: Path, snapshot_id: str, snapshot_sha256: str) -> Snapshot` returns the existing Stage 34 projection shapes and the qualification receipt. Rows preserve exact wording and a release-scoped source locator. Entries preserve source code as a string, its raw representation, ordinal, kind, source title when available, and dated authority and edition evidence. For a multi-sheet or linked layout use the documented join and preserve all original observation and code locators.
- The local intake JSON records the approved source scope, pinned contract and evidence, permission decisions, all delivered fields, authorized projection, original files and artifact hashes, byte counts, publisher and retrieval metadata, and documented expected row count or gap rationale. CLI `import-snapshot SNAPSHOT_ID --intake FILE` imports already-authorized bytes offline.

- [ ] **Step 1. Write failing import tests.** `test_import_projected_rows` asserts original wording and source locations survive strict decoding, including multiple certification entries and a carried-forward entry with its own documented vintage. `test_import_refuses_unapproved_delivered_field` and `test_import_refuses_schema_drift` assert exit 2 and no final snapshot for the missing permission or undocumented layout. Exercise the contract's actual column-order policy. `test_load_refuses_bad_snapshot_pin` asserts refusal before reading the source projection.

  ```python
  assert snapshot.rows[0].description == original_description
  assert [(entry.native_code, entry.native_edition) for entry in snapshot.entries] == [
      ('484230', 2022), ('484230', 2017),
  ]
  assert refused.returncode == 2
  assert not (snapshot_dir / 'snapshot.json').exists()
  ```

- [ ] **Step 2. Run red.** `uv run --offline --locked pytest tests/test_dbe_qualification_source.py -q`. Expect missing intake module or CLI.
- [ ] **Step 3. Implement the selected layout and its CLI.** Use one layout keyed by the Task 1 contract. Validate acquisition and retention for all delivered fields and scope before importing the original bytes. Validate role, remaining required uses, source identity, schema, population selectors and count evidence. Preserve approved original artifacts and pins under the exclusive snapshot path and register them in the raw manifest. Preserve unrecognized or malformed entries and unresolved native edition without promoting them. Require documented join validity before projecting a certification onto a description. Use only parser dependencies already available to the repository.
- [ ] **Step 4. Run green.** Repeat the red command. Expect pass, complete fixture row and entry accounting, and no published receipt on refusal.
- [ ] **Step 5. Commit.** Commit the Task 2 files as `feat: pin the qualified DBE directory export`.

### Task 3. Freeze the sample and run the blind review workflow on fixtures

**Files**

- Create: `src/embedding_data/dbe_qualification_review.py`
- Modify: `src/embedding_data/dbe_qualification.py`
- Test: `tests/test_dbe_qualification_review.py`

**Interfaces**

- `prepare_review(snapshot: Snapshot, snapshot_sha256: str, work_dir: Path, link_evidence: Path | None) -> str` returns the SHA-256 of `prepare.json`. The receipt binds the snapshot, grouping evidence, sampled unit IDs, algorithm, seed and cap. `sample.json` records eligible counts and sampled unit keys with constituent row locators. Pin it in `prepare.json` separately from the Stage 34 compatible review inventory.
- The compatible inventory contains `rows.jsonl`, `entries.jsonl`, `linkage.jsonl`, `assignments.jsonl` and `blind.csv` for the sampled units. A separate private full eligible inventory supports copy comparisons in Task 4. Reuse `load_prepared`, `second_queue`, `freeze_review` and `load_frozen` from `dbe_pilot_review.py` against the compatible inventory.
- CLI `prepare REVIEW_ID --snapshot-id ID --snapshot-sha256 PIN [--link-evidence FILE]`, `assign-second REVIEW_ID --prepare-sha256 PIN --primary FILE [--adjudication FILE] --out FILE`, and `freeze REVIEW_ID --prepare-sha256 PIN --review-inputs FILE`.

- [ ] **Step 1. Write failing sample and review tests.** `test_sample_cap_and_blind_projection` uses more than 200 units, including duplicated rows and shared wording across firm groups. Assert exactly 200 units, identical ordered membership on repeat, one review item per sampled description key and exactly `item_id,description` in reviewer packets. Assert identifiers and explicit code tokens are masked and ordinary activity wording survives. `test_freeze_requires_expanded_second_pass` asserts refusal after a missed exact when even one newly required decision is missing.

  ```python
  assert len(sampled_keys) == 200
  assert sampled_keys == repeated_sampled_keys
  assert packet.fieldnames == ['item_id', 'description']
  assert freeze_with_incomplete_expansion.returncode == 2
  ```

- [ ] **Step 2. Run red.** `uv run --offline --locked pytest tests/test_dbe_qualification_review.py -q`. Expect missing sample and qualification CLI.
- [ ] **Step 3. Implement sample preparation.** Group using documented stable IDs within namespace, otherwise use permitted corroborating linkage evidence. Use Stage 34 exact keys. A unit key is `(kind, identity, description_key)`. Use `confirmed` with the group ID or `provisional` with the original row locator. Collapse confirmed repeats before selection. Rank ascending by SHA-256 of the UTF-8 JSON array `[20261205, snapshot_id, kind, identity, description_key]` serialized without spaces or ASCII escaping, with the unit key as a tie-breaker. Take the first `min(200, eligible_units)`. Mask using the applicable identifier set across eligible rows with the same description key. Omit source fields, certified codes and unsampled items from annotation packets. Preserve the full eligible copy comparison inputs separately.
- [ ] **Step 4. Wire review checkpoints.** Validate the qualification preparation receipt and snapshot binding before opening Stage 34 compatible inventories. Keep primary, second, adjudicator and copy-review access and decisions separate. Apply the existing second queue and blind adjudication rules and record review mode, any shared model weights and elapsed time in the pinned inputs. Freeze outcomes before certification reconciliation.
- [ ] **Step 5. Run green.** `uv run --offline --locked pytest tests/test_dbe_qualification_review.py tests/test_dbe_pilot_review.py -q`. Expect pass, seeded membership, and refusal of incomplete review.
- [ ] **Step 6. Commit.** Commit the Task 3 files as `feat: freeze the bounded DBE qualification review`.

### Task 4. Verify candidate pairs and replay the measured bundle

**Files**

- Create: `src/embedding_data/dbe_qualification_measure.py`
- Modify: `src/embedding_data/dbe_qualification.py`
- Test: `tests/test_dbe_qualification_measure.py`

**Interfaces**

- `copy_queue(data_dir: Path, review_id: str, review_sha256: str, references_file: Path, references_sha256: str) -> list[CopyHit]` uses the existing Stage 34 hit shape. Query only sampled descriptions. Use the authorized full eligible description inventory and allowed reference, certification-title and template evidence as comparators.
- `measure(data_dir: Path, run_id: str, run_inputs: Path) -> str` and `verify(data_dir: Path, run_id: str, outputs_sha256: str) -> None` publish and replay `units.jsonl`, `per_code.csv`, `report.json`, `inputs.json` and detached `outputs.json`. The inputs bind snapshot, prepare and review pins, classification and publisher artifacts, copy dispositions and cost inputs. The local unit inventory carries sampled key, original observation and certificate locators, outcome, eligibility and reasons, permitted scope, and mapping evidence.
- CLI `copy-review REVIEW_ID --review-sha256 PIN --references FILE --references-sha256 PIN --out FILE`, `measure RUN_ID --run-inputs FILE`, and `verify RUN_ID --outputs-sha256 PIN`.

- [ ] **Step 1. Write failing measurement tests.** In the measurement-layer fixture for `test_text_support_and_verified_yield`, supply seven sampled units with exact blind support and a separate eligible copy comparator. Only a confirmed valid match and a provisional row with its own valid match verify. The remaining five are an unknown vintage, a historical split, certification found only on another provisional row, an exact reference copy and a template detected via the extra comparator. Assert `denominator == 7`, `text_only_exact_n == 7`, `verified_pair_n == 2`, the target code has two verified units and one confirmed verified firm, and an unused canonical code has zero coverage. Also verify that a valid whole-industry historical link can qualify and that an empty sample yields JSON `null` for both rates. `test_verify_refuses_altered_bundle` asserts exit 2 when a member changes under the recorded pin.

  ```python
  assert (report['denominator'], report['text_only_exact_n'], report['verified_pair_n']) == (7, 7, 2)
  assert per_code['484230']['verified_units'] == 2
  assert per_code['484230']['verified_confirmed_firms'] == 1
  assert per_code[unused_code]['exact_units'] == 0
  ```

- [ ] **Step 2. Run red.** `uv run --offline --locked pytest tests/test_dbe_qualification_measure.py -q`. Expect missing measure and replay entry points.
- [ ] **Step 3. Implement copy and certification reconciliation.** Use Stage 34's reference loader, copy matching and native mapping behavior. Authenticate frozen annotation before joining certification. Use pinned Stage 4 `stage4_v11_20261013_r2` with detached pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`, the 2022 manual and index, and official full-coverage evidence for each historical leg. Compare full eligible wording at the approved cutoff, while keeping the copy packet limited to the relevant masked text and matches. Record dispositions for template, near-copy and other unresolved wording. Join entries only to the sampled firm-description unit. Allow a provisional row to support its own pair and count zero confirmed firms for it. Keep alternative certified work types as evidence without turning them into extra labels. Exclude documented contradictory assignment, invalid or unsupported mappings, reference copies and templates from verified pairs. Leave blind decisions unchanged.
- [ ] **Step 4. Implement reporting and detached replay.** Reuse the Stage 34 unit and summary contracts for loss order and both numerators. Account for eligible rows, blanks, collapsed repeats, sample omissions, reviewed units, duplicate concentration, confirmed and provisional results, reviewer coverage and costs. Include every canonical six-digit code and label coverage as sample-based. Authenticate detached inventory before reading other members. Recompute projected sample membership and replay the report, units and per-code table against pinned inputs and frozen software. Publish only after inventories validate.
- [ ] **Step 5. Run green.** `uv run --offline --locked pytest tests/test_dbe_qualification_measure.py tests/test_dbe_pilot_measure.py tests/test_dbe_pilot_report.py -q`. Expect pass, exact fixture replay and tamper refusal.
- [ ] **Step 6. Commit.** Commit the Task 4 files as `feat: measure and replay alternative DBE pair yield`.

### Task 5. Independently reconcile the fixture chain and check production readiness

**Files**

- Create: `scripts/reconcile_dbe_qualification.py`
- Test: `tests/test_dbe_qualification_reconcile.py`

**Interfaces**

- `reconcile(data_dir: Path, run_id: str, outputs_sha256: str) -> None` authenticates pins and raises a mismatch for unequal results. The script accepts `RUN_ID --data-dir ROOT --outputs-sha256 PIN`, returns 0 and prints `equal` on equality, and returns 1 on disagreement. It imports no `embedding_data` module.

- [ ] **Step 1. Write failing chain tests.** `test_independent_reconcile_detects_consistent_rehash` runs the CLI on a synthetic original with 201 eligible units and expects `equal` on the valid bundle. In separate cases, replace a sampled unit with the eligible unsampled unit or change a per-code numerator, then rebuild the affected hashes and detached inventory. Assert the independent CLI returns 1 on each altered bundle.

  ```python
  assert (original_result.returncode, original_result.stdout.strip()) == (0, 'equal')
  assert swapped_sample_result.returncode == 1
  assert incorrect_count_result.returncode == 1
  ```

- [ ] **Step 2. Run red.** `uv run --offline --locked pytest tests/test_dbe_qualification_reconcile.py -q`. Expect the independent script to be missing.
- [ ] **Step 3. Implement independent reconstruction.** Read and authenticate the detached bundle, original export, documentation, classification, sample and frozen review inputs. Parse the one layout independently. Reconstruct eligible rows, grouping, description keys, deterministic selection, certification evidence, word-copy dispositions, both numerators and common denominator, losses, and per-code distinct and provisional counts. Compare the reconstructed sample and all published counts. Print only aggregate differences.
- [ ] **Step 4. Run green.** `uv run --offline --locked pytest tests/test_dbe_qualification_source.py tests/test_dbe_qualification_review.py tests/test_dbe_qualification_measure.py tests/test_dbe_qualification_reconcile.py -q`. Expect pass, valid-chain equality and rehash refusal.
- [ ] **Step 5. Commit.** Commit the Task 5 files as `feat: independently reconcile Stage 34a pilot evidence`.
- [ ] **Step 6. Run the integration checks on the clean candidate.** Follow the repository process checks. Run `uv run --offline --locked pre-commit run coverage-check-full --hook-stage pre-push --all-files --verbose`, `uv run --offline --locked behave`, and `uv lock --check` as separate checks. Record the tree, receipt and outputs. Use fixture references and temporary data roots through this checkpoint.

### Task 6. Record the outcome or conduct the separately authorized pilot

**Files**

- Modify: `specs/findings/stage-34a-dbe-source-qualification.md`

**Interfaces**

- Consumes Task 1's evidence record and, only on the cleared route, Task 5's verified software candidate and the approved release, fields, staffing and permissions. Produces the owner's release-specific disposition. Only Admit hands Stage 36 the frozen candidate subset locator, hash and approved use scope.

- [ ] **Step 1. Review readiness before any acquisition.** Calibrate the independent review roles on Stage 34's synthetic cases with pinned references. Present elapsed time, capacity for the expanded second pass, the zero-direct-spend budget, the qualifying export and scope, and the clean candidate's integration receipt. For each controlled operation present `pgrep -fl 'embedding_data|embedding-data'` and `pgrep -fl 'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'` and obtain owner confirmation and go-ahead under the host rule. Pause before any publisher access that requires outreach and before any actual export acquisition. [Production rules](../../CLAUDE.md#task-checks-and-integration) · [Host rule](../../README.md#cps-job-change-flows-roadmap-stage-11)
- [ ] **Step 2. Import one authorized snapshot.** After the separate go-ahead, use the publisher-supported manual route to obtain the one approved export. Record its original bytes, documented filters, dates and provenance in the intake. Use the Task 2 CLI under its own approved production write. Hold on material revision, layout or permission drift.
- [ ] **Step 3. Run the frozen review.** Use Task 3's CLI and design staffing, with full review of the sample and necessary expansion. Keep scope, timings and access in the ledger. If the budget or coverage is incomplete, record Hold and let the owner decide on additional capacity.
- [ ] **Step 4. Measure and reconcile.** Freeze copy and edition decisions, run Task 4's `measure` and `verify`, and run Task 5's independent script with the same detached pin. Require exact replay and independent equality. Record actual elapsed, reviewer, adjudicator, compute and storage costs and direct spend, including measurement and verification.
- [ ] **Step 5. Record the owner disposition.** A documentation Hold or Reject can arrive here directly from Task 1. For Hold, identify the material gap and reopening condition, distinguish unavailable measures from observed zero, and state whether review was incomplete. A completed sample with zero and unreviewed eligible units is Hold. Reserve Reject for established ineligibility or zero verified pairs across a complete eligible review. For Admit, record the owner's acceptance of usefulness, fields, conditions and grouping limits. Under the production gate, freeze a local admission manifest with the measured inventory pin, the approved verified unit keys and fields, and the approved destination and conditions. Record its locator and digest for authorized handoff. Record verified aggregates only within documented publication authority.
- [ ] **Step 6. Verify and commit the finding.** Run `git diff --check` and check document links. For a pilot, reconcile reported aggregates against the authenticated bundle. Commit the permitted finding. Run the writing-plans completion protocol after the owner records the disposition. Only an admitted subset supplies a Stage 36 handoff; later clearance belongs to that stage.
