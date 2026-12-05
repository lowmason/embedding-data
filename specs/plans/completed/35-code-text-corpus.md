# Stage 33 code–text corpus adoption implementation plan

**Status: COMPLETE (2026-12-05)** — executed via executing-plans; nothing deferred

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) — or executing-plans when your human partner chose inline execution at the handoff. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 33 — on plan completion, tick the stage and re-validate later stages against what shipped.

**Goal:** Publish the approved O33 corpus specification and source-role register as the policy for NAICS 2022 and SOC 2018 code–text corpora.

**Architecture:** Keep one source-role register in the corpus specification. Link to it from the project overview, evaluation specification, and deliverable map. Use the existing evaluation protocol to determine read authority and carry the corpus contract forward to the source pilots, corpus releases, and held-out retrieval stage.

**Tech Stack:** Markdown, Git, and the repository's pre-commit checks.

**Spec:** [NAICS and SOC code–text corpus](../../completed/code-text-corpus.md), approved by the owner on 2026-12-05 at `54297982c2f485923cb72220d237cd8a9ae80c46`. [Stage 33](../../naics-evaluation-data-roadmap.md#december-1-stage-entries)

## Global Constraints

- Use the specification's 2024 reservation on both axes, conditional 2019 development eligibility, and 2009 hold. Keep all three Census releases distinct from the five IPUMS deliveries. Assign roles before example selection.
- Use **NAICS 2022** and **SOC 2018** as the canonical editions. Separate release identity, role, use permissions, native code and edition, mapping certainty, entity linkage, and text authorship. Unresolved use rights hold the affected use.
- Carry forward the specification's Unicode NFKC, case folding and whitespace normalization, and the proposed near-copy cutoff of **at least 0.80** character-trigram Jaccard similarity with **at least eight normalized characters** on both sides. Both are contracts for later implementation and calibration on allowed inputs.
- The [evaluation protocol](../../evaluation-protocol.md#rules-for-every-family) and [R5 and R8](../../embedding-evaluation-data-spec.md#r5--industry-and-occupation-codes) govern use of protected evidence. This task works from tracked documentation and public metadata pages. Later authorized readers own protected-input acquisition, hash verification and audit reads. Run the review cases below as walkthroughs with invented inputs.
- Stage 33 adopts the contract. Stages 34 and 35 own per-code yield and use-specific pilot findings. Stages 36 and 37 own corpus builds and audit receipts. Stage 40 owns held-out panel qualification and its evaluation-only protocol. The manual-derived synthetic examples remain a possible future experiment under the approved design.

## Review Focus

1. A new publisher revision or an unsupported 2024 axis could be mistaken for a role change. Task 1 checks the whole-release reservation and the new-release decision rule.
2. A public 2019 file could be treated as admitted despite unknown terms, an unestablished code edition, or absent overlap clearance. Task 1 checks each gate independently.
3. ITA scoring permission could be mistaken for access to all descriptions and employer keys. Task 1 checks the earlier audit-admission checkpoint and protected audit outputs.
4. A missing entity key could be reported as proof of disjointness, or related rows could enter jointly through separate corpus receipts. Task 1 checks the unavailable-linkage outcome and union clearance.
5. An older frozen model could have used a matching ITA validation example. Task 1 checks the common Stage 40 comparison panel, the distinction between matched text and a shared code, and continued reservation of removed groups.

## Decisions

- **D1** (owner, plan review, 2026-12-05): Approved Plan 35 and chose inline execution via executing-plans. Applied in: Task 1 and stage completion.

---

### Task 1. Adopt and verify the corpus specification

**Files:**

- Modify: `specs/code-text-corpus.md` to record the approved status. The source-role register stays in this file.
- Modify: `README.md` and `CLAUDE.md` to point to the corpus policy from their opening descriptions of the repository.
- Modify: `specs/embedding-evaluation-data-spec.md` to link the corpus policy from **Relationship to training corpora** and **Out of scope**.
- Modify: `specs/deliverable-map.md` at the two independent training text rows and the shared corpus entry to reflect the adopted contract and future dependencies.

**Interfaces:**

- Consumes the approved design and register at `specs/code-text-corpus.md#source-role-register`, R5 and R8, and Section 1 of the evaluation protocol for the ITA scoring read.
- Produces one approved corpus policy with stable section anchors `#source-role-register`, `#admission-and-provenance`, `#benchmark-exclusion-rules`, and `#prior-exposure-and-the-2024-evaluation-panel`. On retirement those anchors resolve at `specs/completed/code-text-corpus.md`.

- [x] **Step 1. Check the approved register and publisher metadata.** Read the corpus spec, Stage 33 and its consumers, R5, R8 and ITA protocol conditions C1–C5. Check that the register identifies the three public Census workbooks separately, the New York DBE product `pfeu-dsx6`, and the proposed FY2025 Q4 LCA disclosure and matching layout. Use the linked official index, catalog, layout and terms evidence. Record the date and which locators and claims the check supports. A reachable catalog establishes access evidence. Keep missing pins and field-level rights, code editions and linkage evidence pending at their assigned downstream checkpoints. Treat a conflicting publisher fact as a finding for owner review before changing an approved role or requirement.

- [x] **Step 2. Update the discoverability documents.** Set the spec status to `**Stage 33 design · Approved by owner · 2026-12-05**`. Replace the future-tense references to the corpus specification in `README.md`, `CLAUDE.md`, and the evaluation spec introduction with a link to the adopted specification. Link the existing corpus mention in the evaluation spec's **Out of scope** section to the same file. Point the two training-text rows in `specs/deliverable-map.md` to the register, retaining DBE and OFLC as pilot candidates and removing the generic write-in-as-training-candidate wording. Replace the shared future-tense Stage 33 entry with its adopted rules and Stage 40's dependency on the reserved 2024 workbook and verified exclusions. Use paths relative to each document. Leave the substantive wording of the approved corpus spec at its approved revision and apply the existing evaluation requirements and protocol as written.

- [x] **Step 3. Walk through the acceptance cases.** Read each case from the perspective of the consuming stage. Record the expected outcome and the specification section that decides it in the task review evidence. Resolve incorrect status or links in the publication edits. A conflict in the approved policy goes to the owner.

  | Case | Required outcome |
  | --- | --- |
  | A revised 2024 workbook appears, or Stage 40 finds insufficient SOC coverage in the reserved version. | The existing reservation still covers the whole selected 2024 release on both axes. A revised release receives its own entry and decision before selection. Neither outcome admits reserved text to development. |
  | The 2019 workbook is publicly accessible, but one of rights, native edition and mapping, or overlap clearance is unresolved. | The affected development use stays on hold. When those gates pass, the admission is scoped to the cleared subset, fields, axis and documented development purpose. The 2009 hold still applies. |
  | A corpus builder has the ITA scoring hashes but requests all text or entity keys, or proposes opening 2024 for clearance without audit authority. | The affected use waits. The permitted audit scope covers the contributing ITA filings, including non-headline rows, and the reserved 2024 pin as applicable. Builder outputs carry the cleared candidate subset and receipt. Protected text and fingerprints stay inside the audit. |
  | A respondent identifier is unavailable, and two independent candidate sets can bridge to a protected group when combined. | Report the entity comparison as unassessed where the key is unavailable. A text-and-release claim can proceed only under the stated admission conditions. A lineage using both candidate sets needs union clearance, including 2019 if used. An affected connected group stays out. |
  | A frozen model's prior authorized ITA use matches a 2024 group. A different query independently shares only the same canonical code. | Before scoring, remove the matched group for every arm and keep it reserved. The same-code query remains eligible under this check. Withhold the independent claim if required lineage or the authorized comparison cannot be established. |

  Also trace the source and observation record requirements from the register through the audit receipt. Verify the exact and near-copy rules, reference-copy exclusion, all-group protection before selection, refusal on missing authority or changed pins, and the required independent replay and fixture cases. These are checks of the written contract. The later stages exercise them against fixtures and approved inputs.

- [x] **Step 4. Verify the documentation diff.** Resolve the corpus links from each edited document and verify the section links land on the listed headings. Run the targeted hooks. Expect each applicable hook to pass and whitespace checks to report no errors. Record the commands and results for review.

  ```bash
  git diff --check
  git diff --name-only
  git diff --exit-code HEAD -- specs/evaluation-protocol.md src tests pyproject.toml uv.lock
  UV_CACHE_DIR=/private/tmp/embedding-data-uv-cache uv run --offline --locked pre-commit run --files \
    README.md CLAUDE.md specs/code-text-corpus.md \
    specs/embedding-evaluation-data-spec.md specs/deliverable-map.md
  ```

  The task diff contains the five Markdown files named above. Inspect `git diff -- specs/code-text-corpus.md specs/embedding-evaluation-data-spec.md` for the corpus status line and sibling links, with R5 and R8 sections kept verbatim. Rehearse the role check with a deliberate 2019-to-training wording change in a scratch copy and record which case rejects it. Keep the otherwise approved text and the public metadata verification notes in the review evidence.

- [x] **Step 5. Commit the adoption edits.** Stage only the five files in the task and commit with `docs: adopt Stage 33 code-text corpus rules`. Record the commit and stop at the task review checkpoint.

### Stage completion

**Files:**

- Modify: `specs/naics-evaluation-data-roadmap.md` and `specs/history.md` for the Stage 33 completion record. Check `specs/deferred_items.md` under the completion protocol.
- Move: `specs/plans/35-code-text-corpus.md` to `specs/plans/completed/35-code-text-corpus.md` and `specs/code-text-corpus.md` to `specs/completed/code-text-corpus.md`.

- [x] **Run the writing-plans Plan Completion Protocol after review.** Record the actual checks and outcomes. Create handoff bullets for Stages 34 and 35 (register and source-specific admission evidence), Stages 36 and 37 (register, authorized audit inputs, exact subset and receipt contract), and Stage 40 (reserved release, overlap receipts, and prior-exposure comparison). Cite the adopted sections and record any actual discrepancies or blockers. Use the roadmap stamp for Stage 33 only. Later roadmap reconciliation owns changes to other stage entries.
- [x] **Verify the retired paths.** When retiring, move the corpus spec to `specs/completed/code-text-corpus.md` as prescribed for a spec with no other live implementing plan. In the retirement commit, update the inbound links in the four discovery files and the plan's spec link, and rebase the outbound relative links in both moved Markdown files. Verify each target and fragment, the Stage 33 stamp and handoff path, and the retirement diff with `git diff --check`. Run the applicable documentation hooks on the final files and follow the [repository's integration checks](../../../CLAUDE.md#task-checks-and-integration) at the integration checkpoint.

## Verification record

On 2026-12-05, the [Census index](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html) listed separate 2009, 2019 and 2024 public-use workbooks. The [New York DBE catalog](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) identified product `pfeu-dsx6` and its export routes. The [OFLC listing](https://www.dol.gov/agencies/eta/foreign-labor/performance) and [layout](https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Record_Layout_FY2025_Q4.pdf#page=1) identified the FY2025 Q4 disclosure and its title and code fields. Publisher metadata establishes these routes and field definitions. Field-level reuse decisions, code editions, artifact pins and linkage evidence remain at their downstream checkpoints.

All five walkthroughs resolved in the approved register and the admission, read authority, group and prior-exposure sections. The Task 1 diff passed the targeted pre-commit hooks and `git diff --check`. The link check resolved 19 local links. A scratch change from `Development candidate` to `Training candidate` for 2019 failed acceptance case 2. Independent review accepted `629599a`.

## Handoff to later stages

- **Stages 34 and 35.** Consume the [source-role register](../../completed/code-text-corpus.md#source-role-register) and [admission requirements](../../completed/code-text-corpus.md#admission-and-provenance). Record release-specific field rights, edition, mapping and pins before admission. Treat 2019 as conditional development evidence and retain the 2024 reservation.
- **Stages 36 and 37.** Consume the [audit read and receipt contract](../../completed/code-text-corpus.md#read-authority-and-outputs) and [group and text rules](../../completed/code-text-corpus.md#group-and-text-rules). Confirm the authorized ITA projection and 2024 pin before using protected inputs. Use the appropriate source admission and exact candidate-subset receipt for each release. Joint use requires union clearance.
- **Stage 40.** Consume the [2024 reservation](../../completed/code-text-corpus.md#source-role-register), the applicable corpus audit receipt and the [frozen comparison lineage contract](../../completed/code-text-corpus.md#prior-exposure-and-the-2024-evaluation-panel). Qualify each axis under the reserved release pin. Keep the entire release reserved even if some groups are ineligible for scoring.
