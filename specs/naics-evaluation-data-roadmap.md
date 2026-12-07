# Embedding data roadmap for NAICS, SOC and U.S. geography

> For agentic workers: REQUIRED SKILL: derive-roadmap — resume via its
> reconcile step; route each unticked stage per its ROUTING line; never plan
> this document wholesale.

## Current scope and work

**Owner decision, 2026-12-01.** Evaluate industry, occupation and geography embeddings. Build
training code–text pairs for NAICS 2022 and SOC 2018 from independently sourced public text.
This supersedes the November 16 NAICS-only priority and the November 18 limitation of SOC and
geography to two tracks. The filename stays stable because completed plans, findings and the
ongoing ACS work cite it. The earlier decisions and all 24 completion stamps follow below.

The evaluation specification and family protocol govern existing evidence, including ITA's
reserved text. The source review supplies candidate products, access routes and field definitions.
Each product needs its own admission decision. This repository prepares corpora for the NAICS and
SOC embedders. The consuming projects fit those models. Geography evaluation uses observed
relationships between places with explicit types and vintages.
[Evaluation specification](embedding-evaluation-data-spec.md) · [Family protocol](evaluation-protocol.md) · [Source review](embedding-eval-training-sources.md)

### Starting point on December 1

| Work to carry forward | Evidence on hand | Consequence for the next stage |
| --- | --- | --- |
| Shared codes and places | The parked roadmap delivered Stages 1–8, including the NAICS 2022 and SOC 2018 graphs, county inventory, CBSA membership, and ACS code and area mapping. [Foundation stamps](completed/embedding-evaluation-data-spec-roadmap.md#stages) | Reuse the pinned references. Keep residence, workplace and prior-residence PUMAs typed. Preserve geographic vintages and ambiguous classification mappings. |
| NAICS evaluation | ITA text pairs, co-ownership and area mix, TRI parent links, USAspending/SAM vendor links and BEA use tables are built. The ACS wage file is a pinned, local person-level judging input. [Family protocol](evaluation-protocol.md) | Preserve each family's assignment, validation and sealed roles. BEA is partial, non-headline evidence. Its next dependency is the consuming-spec commit under BEA5. ITA descriptions stay evaluation-only. |
| ACS evidence across the three domains | Stage 9 r5 produced 50 products across staffing, workplace composition, commuting and migration. Stage 26 independently reconciled 1,492 sampled groups. Stage 28 admitted five forward-share products under a direct screen, a commuting floor of 32 and restricted secondary migration. [Reconciliation](findings/stage-26-acs-targets-sampled-reconciliation.md) · [Eligibility decisions](naics-evaluation-data-stage-28-findings.md#1-decision) | Keep nationwide migration deferred. O20 still needs its shared protocol entries for the four approved judging comparisons. Supported-canonical checks and restricted migration have descriptive roles. [O20 owner decisions](evaluation-protocol-acs-targets.md#owner-review-and-decision-homes) |
| CPS industry and occupation flows | Stage 11 delivered linked monthly/ASEC evidence, Stage 27 replayed it and Stage 29 found no headline cutoff. O21 is complete for all ten descriptive groups. [CPS protocol](evaluation-protocol.md#cps-job-change-flows) | Reuse the mapping, weights and estimator work for the distinct worker-profile, staffing-check and ASEC state-migration gaps. The job-change groups provide no model score. |
| O20 consumers | Staffing fixtures are on main. Workplace plan 30 Tasks 1–4 and its county QCEW feasibility finding are on main. Geography plan 32 has a fixture implementation at `08ca428` on `codex/o20-geography-flow-fixtures`. The owner reported its session was waiting on the pre-push hook at this reconciliation. [Staffing](staffing-relatedness.md) · [Workplace](independent-workplace-area-mix.md) · [Commuting](geography-flow.md) | Let that session own its PR and reconcile its merged result once. Each live opening still needs its own frozen candidate and reference, independent development evidence, compatible mappings and exact admission in the shared protocol. Workplace Tasks 5–9 depend on panel qualification and admission at their respective steps. |
| Training pairs | ITA already provides a NAICS retrieval benchmark. The source review identifies public text products for both codes. No independently sourced training release for either axis is recorded. [Text-source inventory](embedding-eval-training-sources.md#3-public-real-world-codetext-sources) | Measure the usable texts, entities and exact labels in real releases. Keep each source's native code, vintage, text author and assignment authority. |

### Stage order

The owner approved this stage order for publication on 2026-12-01.
Stage 33 is the first step for training. Its source-role decision opens the two pilots
in parallel. The O20 protocol update, worker profiles and the public SOC and geography comparisons
can proceed independently of the training work. The full verification stage waits for the missing core
families. This order brings forward the requested training work from the source review's §9
rollout and reuses the measured ACS, CPS, BEA and QCEW work. Existing rules still serialize
raw-manifest acquisition and full-data builds. Separate worktrees can progress on design and fixtures.

| Outcome | Deliverable | Dependency |
| --- | --- | --- |
| O20 · [Stage 41](#stage-41) | Shared ACS family entries reflecting the four approved comparisons | Approved O20 design and current consumer specs. Each operational read has its own later admission. |
| O31 · Stage 12 | Worker profiles for industry and occupation, CPS staffing check and ASEC migration between states | Selected Stage 9 and 11 helpers available |
| O32 · Stage 13 | Remaining core-family eligibility, comparators, citations and eight-family offline verification | Stage 12 and existing family decisions |
| O33 · Stage 33 | Corpus specification, source roles and exclusion contract for both classifications | Existing protocols, public release layouts and terms |
| O34/O35 · Stages 34/35 | Separate measured decisions on NAICS business descriptions and SOC job titles | Stage 33, then parallel source pilots |
| O34a · Stage 34a | Qualification and source decision for an alternative state DBE release | Stage 34 finding and Stage 33 admission rules |
| O36/O37 · Stages 36/37 | Reproducible NAICS and SOC training pairs with per-code coverage | Each axis's admitted source and cross-source overlap audit |
| O38 · Stage 38 | Public SOC staffing evidence at published industry and occupation resolution | OEWS release and eligible mappings |
| O39 · Stage 39 | Independent geographic-flow evidence at published county/state resolution | IRS migration release and compatible geography |
| O40 · Stage 40 | Held-out, respondent-language retrieval evidence for NAICS and SOC | Reserved release and frozen cross-source exclusions |
| O41 · [Stage 42](#stage-42) | Synthetic NAICS description–area pairs weighted by QCEW establishment counts | Completed synthetic scale run in `labor-market-embeddings` and pinned QCEW counts at the selected geographic level |

**Source choices.** Start with the New York Disadvantaged Business Enterprise (DBE) directory and one U.S. Department of Labor (DOL) disclosure because
their dictionaries identify both the text field and its associated codes. Pilot Census public-use
write-in samples as a common source of respondent language. Reserve a whole release for testing before example selection. A different release can supply
training pairs where the mapping, terms and cross-release duplicate checks support it. Additional state DBE exports,
OFLC programs, USAJOBS announcements and public procurement narratives are fallback or expansion
candidates. For USAJOBS, federal series require a documented SOC mapping. For procurement,
the unit is the requirement or transaction and related modifications travel together. O*NET,
OOH and coding indexes supply reference language for copy checks. SBS and TCEQ still need
evidence on export, rights or authorship. [Source review §§3 and 7–8](embedding-eval-training-sources.md)

### December 1 stage entries

Stages 12 and 13 retain the reserved numbers from the parked roadmap. New work starts at 33
so plan 32 and its geography fixture handoff remain easy to identify. Stages 12–13 continue the
core evaluation track, Stages 33–37 and 40 cover text, and Stages 38–39 are independent evaluation
investigations. If a primary text pilot fails, use its finding to select an alternative for that
axis from the source review. A permitted development write-in release can be tested in the same
pilot, with its own respondent authorship, native Census codes and separate coverage counts.
The bounded pilots measure cost before bulk acquisition. The two production releases can proceed
separately once each has an admitted source and its exclusions are verified.
Each proposed evaluation family from a new publisher needs a source decision under R1.1 and a
record of which published fields are available under R7.5. A source used to fit a predictor
must have its overlap assessed before it can serve as evidence for judging that predictor.

- [x] Stage 12: Worker profiles, staffing check and state migration
      Objective: Fill the remaining worker-profile and CPS cross-sectional gaps in R7.2.
      Outcomes: O31
      Consumes: The selected ACS and CPS helpers. [Plan 24 handoff](plans/completed/24-acs-targets-first-build.md#handoff-to-later-stages) · [Plan 23 handoff](plans/completed/23-cps-job-change-flows.md#handoff-to-later-stages)
      Produces: ACS and CPS worker profiles by industry and occupation, the CPS staffing check and ASEC state-to-state migration with its job-related subset.
      Exit: Verified real-data profiles and flows follow the R4 earnings, weights, geography and uncertainty rules. Report their universes and support.
      Leaves out: Remaining family eligibility decisions and cross-family verification go to Stage 13.
      ROUTING: brainstorming

> Stage 12: COMPLETE (2026-12-04) — implemented by plan 33 (specs/plans/completed/33-worker-profiles-cps-cross-sections.md). Its Handoff section names what Stage 13 consumes.
> Next: resume the roadmap.

- [x] Stage 13: Verify the remaining core evaluation families
      Objective: Close the remaining verification obligations of the original eight-family specification.
      Outcomes: O32
      Consumes: Stage 12, existing pinned targets and family decisions. [Original stage](completed/embedding-evaluation-data-spec-roadmap.md#stages) · [Remaining items](deferred_items.md)
      Produces: V9 decisions for the remaining families, eight-family offline V12, R3.2 five-year comparisons, an R3.3 vintage-comparator disposition and R8.2 citations.
      Exit: All eight families pass the offline contract, comparators have a measured result or documented applicability decision, and output manifests and README carry IPUMS citations.
      Leaves out: Each new public evaluation family has its own admission and protocol.
      ROUTING: brainstorming

> Stage 13: COMPLETE (2026-12-05) — implemented by plan 34 (specs/plans/completed/34-remaining-core-evaluation-verification.md). [Measured finding](findings/stage-13-remaining-core-evaluation-verification.md)
> Next: resume the roadmap.

- [x] Stage 33: Decide source roles and protect the text benchmarks
      Objective: Establish which public observations can enter training, development and held-out evaluation.
      Outcomes: O33
      Consumes: R5, R8, the existing protocol, publisher terms and the [Census public write-in releases](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html).
      Produces: A sibling corpus specification and a register of products, releases, roles, rights, entity groups, duplicate rules and cutoffs. Consider the 2009, 2019 and 2024 public write-in samples independently of the five IPUMS extracts.
      Exit: The register assigns roles before example selection. The specification defines how to verify protected-entity and exact/near-copy exclusions under existing read permissions, and how to handle unknown rights, vintage or linkage. Held-out groups are excluded from fitting, prompt examples, negative mining, tuning and selection.
      Leaves out: Actual per-code yield is measured in Stages 34 and 35.
      ROUTING: brainstorming

> Stage 33: COMPLETE (2026-12-05) — implemented by plan 35 (specs/plans/completed/35-code-text-corpus.md). Its Handoff section names what Stages 34–37 and 40 consume.
> Next: resume the roadmap.

- [x] Stage 34: Measure NAICS business-description pairs
      Objective: Establish how often a firm's own description supports an exact six-digit NAICS 2022 label.
      Outcomes: O34
      Consumes: Stage 33's [source-role register](completed/code-text-corpus.md#source-role-register) and [admission requirements](completed/code-text-corpus.md#admission-and-provenance), including the New York DBE export route and dictionary. [New York directory and distributions](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) · [plan 35, Handoff](plans/completed/35-code-text-corpus.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05).
      Produces: A pinned export and a pilot finding that separates the firm's description of its primary activity from the full set of certified work types. Multiple certified codes require independent evidence for any exact pair. [Measured finding](findings/stage-34-new-york-dbe-naics-description-pilot.md)
      Exit: Record the source hash, edition, permitted uses, usable texts and distinct firms per code, ambiguous and unmapped counts, taxonomy copies, near duplicates and run cost. Admit the source, hold it for missing evidence, or reject it.
      Leaves out: The training release is Stage 36.
      ROUTING: brainstorming

> Stage 34: COMPLETE (2026-12-05) — implemented by plan 36 (specs/plans/completed/36-new-york-dbe-naics-description-pilot.md). Its Handoff section names what Stage 36 consumes.
> Next: resume the roadmap.

<a name="stage-34a"></a>

- [ ] Stage 34a: Qualify an alternative state DBE directory for NAICS
      Objective: Establish whether an alternative state DBE release can supply independently worded, verifiable NAICS training pairs.
      Outcomes: O34a
      Consumes: Stage 33's [admission requirements](completed/code-text-corpus.md#admission-and-provenance), the [Stage 34 finding](findings/stage-34-new-york-dbe-naics-description-pilot.md) and [plan 36, Handoff](plans/completed/36-new-york-dbe-naics-description-pilot.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05), and the [state directory inventory](embedding-eval-training-sources.md#32-state-dbeucp-directories).
      Produces: Publisher evidence for the exact release and fields, followed where supported by a bounded code-blind pilot with verified pair yield, per-code coverage and cost. [Initial publisher-document screen](findings/stage-34a-alternative-dbe-source-screen.md)
      Exit: Record an owner-approved source disposition. Admission requires a documented native NAICS edition, field-level firm authorship and code assignment evidence, fitting and redistribution rights, and verified pair evidence for the proposed subset. A Hold or Reject supplies no release input.
      Leaves out: The production corpus and its protected-source clearance belong to Stage 36. The pinned New York export remains on its approved Hold.
      ROUTING: brainstorming

> Owner approved Stage 34a on 2026-12-05 as the NAICS path to Stage 36. Stage 35 can proceed independently.

- [ ] Stage 35: Measure SOC job-title pairs
      Objective: Establish coverage of detailed SOC 2018 by employer or representative job titles.
      Outcomes: O35
      Consumes: Stage 33's [source-role register](completed/code-text-corpus.md#source-role-register) and [admission requirements](completed/code-text-corpus.md#admission-and-provenance), plus the public OFLC LCA disclosure route and matching layout. [DOL releases](https://www.dol.gov/agencies/eta/foreign-labor/performance) · [FY2025 LCA layout](https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Record_Layout_FY2025_Q4.pdf) · [plan 35, Handoff](plans/completed/35-code-text-corpus.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05).
      Produces: A pinned release and a pilot finding pairing application `JOB_TITLE` with `SOC_CODE`. Use `SOC_TITLE` for copy checks. Retain the original code and establish its edition, including the appropriate crosswalk for O*NET-SOC codes.
      Exit: Record the Stage 34 coverage, rights, duplication and cost measures for this visa-program population, including concentration by case and employer. Admit, hold or reject this product.
      Leaves out: The training release is Stage 37.
      ROUTING: brainstorming

- [ ] Stage 36: Release NAICS training pairs
      Objective: Deliver a reproducible corpus of independently sourced NAICS text.
      Outcomes: O36
      Consumes: Stage 33's [protected-source register](completed/code-text-corpus.md#source-role-register), [audit read and receipt contract](completed/code-text-corpus.md#read-authority-and-outputs) and [group and text rules](completed/code-text-corpus.md#group-and-text-rules), plus an admitted NAICS source from Stage 34a or a later admission of the pinned Stage 34 source. [plan 35, Handoff](plans/completed/35-code-text-corpus.md#handoff-to-later-stages) · [plan 36, Handoff](plans/completed/36-new-york-dbe-naics-description-pilot.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05). The New York export remains on Hold, and Stage 36 stays open pending an admitted source.
      Produces: Versioned pairs with original text and codes, canonical exact or candidate labels, source and assignment provenance, permitted use and split groups. Count distinct texts per code and firms where identifiable. Count respondent write-ins in their released units and record unresolved entity linkage.
      Exit: Replay verifies the deliverable. The audit accounts for cross-source entity and duplicate conflicts, including ITA, and reports excluded, broader and ambiguous observations. The distributable fields match source terms.
      Leaves out: Model fitting belongs to the consuming project. Held-out retrieval evidence goes to Stage 40.
      ROUTING: writing-plans

- [ ] Stage 37: Release SOC training pairs
      Objective: Deliver a reproducible corpus of independently sourced SOC text.
      Outcomes: O37
      Consumes: Stage 33's [protected-source register](completed/code-text-corpus.md#source-role-register), [audit read and receipt contract](completed/code-text-corpus.md#read-authority-and-outputs) and [group and text rules](completed/code-text-corpus.md#group-and-text-rules), plus an admitted Stage 35 source. Each corpus release can proceed independently. [plan 35, Handoff](plans/completed/35-code-text-corpus.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05).
      Produces: Versioned pairs with text type and authorship, native system and edition, exact or candidate SOC labels, frozen splits and per-code coverage. Report identifiable cases and employers for OFLC. Report respondent observations and available exclusion groups for write-ins, including unresolved entity linkage.
      Exit: Replay verifies the deliverable. The audit accounts for entity and text overlap with protected sources, including reserved write-ins, and reports mapping and exclusion losses. The distributable fields match source terms.
      Leaves out: Model fitting belongs to the consuming project. Held-out retrieval evidence goes to Stage 40.
      ROUTING: writing-plans

- [x] Stage 38: Evaluate SOC staffing with a public industry table
      Objective: Test whether one published OEWS release supports a benchmark for occupations' observed industry staffing patterns.
      Outcomes: O38
      Consumes: A national industry-by-occupation release, its methodology and compatible code mappings. [BLS OEWS tables](https://www.bls.gov/oes/tables.htm)
      Produces: A verified panel under R7.5 or a finding identifying the unsupported comparison.
      Exit: Specify source role, period, population, model-based uncertainty, suppression, published resolution, measured coverage and cost. An adopted evaluation panel needs a family-specific protocol before scoring.
      Leaves out: The open workplace-PUMA occupation panel requires its own development evidence.
      ROUTING: brainstorming

> Stage 38: COMPLETE (2026-12-07) — implemented by [Plan 39](plans/completed/39-stage-38-oews-soc-staffing.md). The owner adopted the pinned May 2025 OEWS three-digit panel for evaluation only under R7.5. The [finding](findings/stage-38-oews-soc-staffing.md#adopted-evaluation-panel) records the pin, scope, coverage and independent reconciliation. The [handoff](plans/completed/39-stage-38-oews-soc-staffing.md#handoff-to-later-stages) supplies the evidence for the required family-specific protocol before scoring.
> Next: resume the roadmap.

- [ ] Stage 39: Evaluate geography with published migration flows
      Objective: Establish independent evidence on links between places at the resolution the IRS publishes.
      Outcomes: O39
      Consumes: One IRS county-to-county or state-to-state release and compatible geography references. [IRS migration files](https://www.irs.gov/statistics/soi-tax-stats-migration-data-2023-2024)
      Produces: A verified directed flow table or a finding identifying the unsupported comparison.
      Exit: Report years, return and exemption units, suppression, unmatched county vintages including Connecticut, observed coverage and cost. Name the supported geographic claim and its protocol before scoring.
      Leaves out: Plan 32 owns the native-PUMA commuting judge. LODES is a possible later commuting source. Census published ACS flows share survey provenance with r5.
      ROUTING: brainstorming

- [ ] Stage 40: Establish held-out text retrieval evidence
      Objective: Measure transfer to respondent language for each axis with a release reserved before model development.
      Outcomes: O40
      Consumes: Stage 33's [2024 reservation](completed/code-text-corpus.md#source-role-register) and [frozen comparison lineage contract](completed/code-text-corpus.md#prior-exposure-and-the-2024-evaluation-panel), the relevant corpus exclusion manifest and audit receipt from Stage 36 or 37, and [official Census code lists](https://www.census.gov/topics/employment/industry-occupation/guidance/code-lists.html). A comparison involving a synthetic-trained NAICS model also consumes the exact synthetic corpus and its grounding lineage for clearance against the reserved 2024 inventory. [plan 35, Handoff](plans/completed/35-code-text-corpus.md#handoff-to-later-stages) (Resolved at resume, 2026-12-05).
      Produces: A sealed panel for each supported axis with native Census labels, verified exact mappings and a mixed-depth or candidate stratum.
      Exit: Report independent texts, supported codes, release overlap, mapping losses and cost. Record the evaluation-only read and reporting unit, or a finding on insufficient support.
      Leaves out: The consuming project scores its frozen model.
      ROUTING: brainstorming

<a name="stage-41"></a>

- [ ] Stage 41: Publish the approved ACS evaluation protocol
      Objective: Record the approved ACS comparisons and read conditions in the shared protocol.
      Outcomes: O20
      Track: F
      Consumes: The [approved O20 design](evaluation-protocol-acs-targets.md#owner-review-and-decision-homes), the current [staffing](staffing-relatedness.md), [workplace](independent-workplace-area-mix.md) and [commuting](geography-flow.md) specs, and the selected r5 evidence and eligibility decisions ([plan 24, Handoff](plans/completed/24-acs-targets-first-build.md#handoff-to-later-stages) · [plan 25, Handoff](plans/completed/25-acs-targets-sampled-reconciliation.md#handoff-to-later-stages) · [plan 28, Handoff](plans/completed/28-acs-headline-minimum-count.md#handoff-to-later-stages)) (Resolved at resume, 2026-12-01).
      Produces: The ACS family entries in `specs/evaluation-protocol.md` and `specs/findings/naics-evaluation-data-stage-41-findings.md`.
      Exit: The entries match the approved comparisons, roles and layout, link to the current consumer specs, preserve the ITA rules and links, and require separate admission for each operational read. Record the documentation checks and their cost in the finding.
      Leaves out: Consumer qualification, operational admission, r5 reads and scoring.
      ROUTING: writing-plans

**Workplace area mix (2026-12-01).** [Plan 30](plans/30-independent-workplace-area-mix.md)
Tasks 1–4 merged in [PR #93](https://github.com/lowmason/embedding-data/pull/93).
The fixture checks passed, and both panels await qualified development evidence.
[PR #95](https://github.com/lowmason/embedding-data/pull/95) records the 2024 county QCEW
feasibility check. All 1,004 workplace PUMAs aligned geographically. For at least two of the four
mapped industries, 691 PUMAs had every required county row, 412 had fully disclosed counts, and
438 met the sensitivity rule that lets absent rows contribute zero while excluding suppressed counts.
The [industry](findings/workplace-area-mix-industry-qualification.md) and
[occupation](findings/workplace-area-mix-occupation-qualification.md) findings record the next evidence needed.

Tasks 5–9 remain pending. Task 5 needs consumer-owner acceptance of each panel's representation
lineage, independent development outcome and place covariates, and mapping evidence before fitting.
Tasks 7 and 8 each require panel qualification and separate shared-protocol owner admission naming
the exact admitting commit before locating or reading r5.
[Consumer decision home](independent-workplace-area-mix.md#owner-review-and-decision-homes)

### December 6 follow-on

The owner approved O41 on 2026-12-06.

<a name="stage-42"></a>

- [ ] Stage 42: Expand synthetic NAICS descriptions to states or counties
      Objective: Assign synthetic establishment locations to the geography-free NAICS descriptions using the geographic distribution of QCEW establishments within each six-digit industry.
      Outcomes: O41
      Consumes: The completed local corpus, pinned receipt and findings from the active [synthetic NAICS scale run](https://github.com/lowmason/labor-market-embeddings/blob/1dc0d4d/specs/plans/4-synthetic-naics-2022-pairs.md), and pinned QCEW `n_estabs` with compatible NAICS and geography vintages and an explicit ownership scope.
      Produces: A reproducible subset of description–area pairs. Repeat descriptions across eligible `state_fips` or `county_fips` within their NAICS code and retain pairs using QCEW establishment counts as weights. Carry the original `example_id` and mark geography as synthetically assigned.
      Exit: Replay reproduces the retained pairs, the report shows coverage and gaps by industry and area, and copies of an original example share one split group. Record the selected geographic level, measured coverage and run cost.
      Leaves out: Model fitting and independent geographic evaluation. Stage 36 owns the independently authored NAICS corpus.
      ROUTING: brainstorming

## Outcomes

The following records the earlier partition, decisions and measured exits. Use the
[current scope and work](#current-scope-and-work) for the December 1 priorities.

Source: the owner, 2026-11-16: "I need NAICS evaluation data only for now: the
targets that evaluate the NAICS embedder. SOC and geography targets can wait."
(`specs/redo-roadmap-prompt.md`), with the owner's Phase 3 and ranking answers of
the same day. Background: `specs/embedding-evaluation-data-spec.md` (old spec),
`specs/evaluation-targets-methodology.md` (its methodology; no critique file
exists), `specs/completed/embedding-evaluation-data-spec-roadmap.md` (old roadmap, parked),
`specs/findings/naics-evaluation-data-reset-review.md` (reset review).

Amended 2026-11-18 (owner: "Yes, re-stage", then "Approve"): the roadmap runs parallel tracks and
reinstates the ACS and CPS work. That widens the Source beyond NAICS evaluation data. Old Stage 9
also covers commuting and migration targets, and old Stage 11 covers occupation flows. Geography
and SOC work therefore returns for those two tracks.

Amended again 2026-11-18 (owner: "Approve as drafted"): Track H adds the ACS wage microdata of the
approved spec `specs/completed/acs-wage-microdata.md`. It is a person-level input for naics-embedder's
wage panel, not a target family (that spec, "Amendments to the source spec", item 2).

Choices made:
- First answer: the ITA NAICS targets O1–O3. The 2023 ITA area mix and the NAICS 2022 graph are already built and delivered with it (owner, 2026-11-16).
- Smallest usable standard: plan 11 as specified. That is the pooled 2023–2025 native-2022 window, SE `none`, every target `size_gate_pending` and `verify` passing, with no minimum-count gate in the first answer.
- Target for the first answer: one session.
- Built inputs, cited and never rebuilt: `derived/osha/ita_300a_summary.parquet`, codes `stage4_v11_20261013_r2`, geography `stage5_geography_20261014`, Stage 6 `stage6_ita_area_mix_20261014_1000_csv` and its preparation, Stage 7 `stage7_ipums_verification_20261015_r2`, Stage 8 `stage8_acs_mapping_20261018_r7`, plan 11's merged software (PR #11, `118b231`) and its Gate 1 NAICS index files.
- Stage 1 process (owner, 2026-11-16): lighter. Stage 1 runs the first build, `verify`, the existing reconciliation script and the preservation checks, and writes a one-screen findings file. The exact replay check, the long-form acceptance finding, the README and CLAUDE.md run pins and plan 11's retirement move to Stage 4.
- Plans: plan 11 finishes in this roadmap (Stages 1 and 4). Plans 9 and 10 (ACS targets) stay on hold outside any roadmap, with their files and branch `codex/acs-targets-design` unchanged. (Amended, owner, 2026-11-18: plans 9 and 10 return as Stage 9 of this roadmap. Their files and the branch stay unchanged until that stage's session reads them.)
- Old roadmap: parked (the roadmap file only). Its Stages 9, 11, 12 and 13 are deferred items. Old Stage 10 continues here through plan 11. The spec and the methodology stay in place, because `CLAUDE.md` names the spec as the source of truth and plan 11 cites it. (Amended, owner, 2026-11-18: old Stages 9 and 11 return here as Stages 9 and 11. Old Stages 12 and 13 stay deferred until both tick.)
- Repository: `embedding-data` continues the work. No sibling repository builds this system.
- Track B defaults (owner, 2026-11-16): free data only. A new spec that states how it amends R1.1 and the other three-source lines. Published aggregates admitted under a stated exception, with missing fields named and flagged, never filled.
- Parallel tracks (owner, 2026-11-18): Track B splits by source into Tracks B, C and D, and Tracks E, F and G are added. Each resume hands off the first ready stage of each track, each in its own session and worktree. A stage is ready when its `Consumes` are met. Each tick lands in its own PR. Resumes run one at a time, because each edits this file.
- Stage numbers (owner, 2026-11-18): Stages 9 and 11 keep their old numbers, because code, run IDs and findings cite them. New stages start at 14. Numbers 6 to 8, 10, 12 and 13 are unused here. Stage 14 comes before Stage 15, which follows the owner's 2026-11-16 ranking of O6 before O9 and O10. No dependency orders the tracks.
- Promoted from `specs/deferred_items.md` (owner, 2026-11-18): ACS targets (old Stage 9), CPS panel linkage and job-change flows (old Stage 11), and the `9890` item in section `7-ipums-extract-verification`, which Stage 11 settles first.
- Shared amendments (owner, 2026-11-18): whichever of Stages 5, 14 and 15 merges first applies items 1, 2 and 7 of the Stage 2 spec's amendment and the wording change in item 3. Each of the three adds its own rows under items 3 and 6. Stage 14 adds item 4 and Stage 15 adds item 5.
- Shared resources (owner, 2026-11-18): run one acquisition at a time, because `manifest.append_entries` checks and then appends with no lock. Run one full-data build at a time, because the Stage 9 build was killed with exit 137 (`specs/findings/stage-9-acs-targets.md`). Every session passes the production `--data-dir`.
- Frozen code (owner, 2026-11-18): frozen modules stay frozen, and new families add modules only. A family that needs a new dependency builds as a nested project with its own `pyproject.toml` and `uv.lock`. The selected runs record the root `pyproject.toml`, the root `uv.lock` and every installed distribution. A throwaway project showed that `uv` keeps a nested project out of the root lock. That test has not run in this repository.
- Protocol sections (owner, 2026-11-18): each new family needs its own section in `specs/evaluation-protocol.md` before it is scored. It is the last Ranked-list item of its track (O17 to O21, and O24) and is written after that track's first real build. Stage 16 frames its section like Section 1 of the protocol: evidence, assignment and the conditions this repository keeps. The scores may stay with naics-embedder, because the protocol lists them under "What this repository does not decide".
- Track H (owner, 2026-11-18): the "Roadmap placement" section of `specs/completed/acs-wage-microdata.md`, approved on 2026-11-18, proposed the track. Track H reads Stage 8 in place and does not wait for Stage 9. Stage 17 goes to writing-plans against that spec, as its header says. Stage 17 keeps the replay check of the spec's Verification item 1, which the owner approved with the spec. Stages 1, 5, 14 and 15 left replay to a later stage or item.
- Resume after Stages 5 and 17 (owner, 2026-11-22, "Approve"): Tracks B and H keep their rankings. O12 becomes Stage 18 and O23 becomes Stage 19. O12 goes first in Track B because a change to a file in `tri_bundle.SOFTWARE_FILES` (it includes `pyproject.toml`, `uv.lock` and the shared Stage 4 to 6 modules) makes `verify` refuse Stage 5's run, so the replay can no longer be compared with it (plan 13, Handoff). Both Stage 17 gate readings stand (Stage 19, Consumes).
- Resume after Stage 14 (owner, 2026-11-22, "Approve as drafted"): Stage 14's Leaves out becomes O25 (USAspending hardening) and O26 (USAspending headline minimum count). Track C ranks O25, O26, O18, as Track B does. O25 becomes Stage 20. It goes first for the reason O12 did: a change to a file in `vendor_link_bundle.SOFTWARE_FILES` (26 files, among them `pyproject.toml`, `uv.lock` and `sam_raw.py`) makes `verify` refuse Stage 14's run (plan 15, Handoff). D2 stays: a blank or invalid last update date makes a firm `dnb_era_record`, so 6,403 firms get no industry (`specs/findings/naics-evaluation-data-stage-14-findings.md`, "The cost of D2"). The live `acquire-sam-extract` request stays deferred (`specs/deferred_items.md`, section `15-usaspending-vendor-links`).
- Resume after Stage 20 (owner, 2026-11-22, "Approve"): Track C keeps its ranking, O26 then O18. O26 becomes Stage 21. Stage 20 found the replay equal to Stage 14's run, with both `verify` runs passing. Its replay build took 25.83 s and 966 MB (`specs/findings/stage-14-usaspending-vendor-links.md`, "Measured cost").
- Resume after Stage 18 (owner, 2026-11-22, "Approve as drafted"): Track B keeps its ranking, O13 then O17. O13 becomes Stage 22. Stage 18 found the replay equal to Stage 5's run, with both `verify` runs passing. Its replay build took 4.83 s and 1,475 MB, and another session's test run may have loaded it. Only the replay's `verify` (3.14 s, 1,509 MB) started on an idle host (`specs/findings/stage-5-tri-parent-links.md`, "Measured cost"). No other stage entry changed: plan 18's Handoff names only O13, O17 and its traps.
- Resume after Stages 19 and 21 (owner, 2026-11-23, "Approve as drafted"): Tracks C and H keep their rankings. O18 becomes Stage 23 and O24 becomes Stage 24, so both Ranked lists are empty. Stage 21 set two minimums, 4 for `supplier_share` and 3 for `buyer_share`, in 0.36 s and 0.28 GB per run. Stage 19 set a minimum of 400 headline earners per category in 3.27 s and 3.06 GB per run (both decision records, "Run"). Stage 23 consumes Stage 16's section. The two USAspending shares are directional relatedness shares like ITA co-ownership, and Stage 16 settles the open questions for that shape (protocol, "Families with no section"). Stage 23 is therefore not ready until Stage 16 ticks. Stage 24 is ready, and naics-embedder's wage panel spec is not among its Consumes. Stages 16, 23 and 24 all edit `specs/evaluation-protocol.md`, so parallel sessions on them can conflict in that file. Plans 17 and 19 name only O24 and O18 in their Handoffs, so no other stage entry changed.
- Resume after Stage 22 (owner, 2026-11-23, "Approve as drafted"): Track B keeps its ranking. O17 becomes Stage 25, so Track B's Ranked list is empty. Stage 22 set a minimum of 1 for `owner_share`. All 14,204 rows (7,102 industry pairs) and all 22,686 of the support meet it. Run 1 took 0.18 s and 0.19 GB (`specs/findings/v9-tri-minimum-counts.md`, sections 1 and 4). Stage 25 consumes Stage 16's section. TRI's `owner_share` is a directional relatedness share like ITA co-ownership (`specs/completed/tri-parent-links.md:27-29`), and Stage 16 settles the open questions for that shape (protocol, "Families with no section"). Stage 25 is therefore not ready until Stage 16 ticks. Stages 16, 23, 24 and 25 all edit `specs/evaluation-protocol.md`, so parallel sessions on them can conflict in that file. Plan 20 names only O17 in its Handoff, so no other stage entry changed.
- Resume after Stages 16 and 24 (owner, 2026-11-23, "Approve"): neither stage has a plan, so no Handoff amends a later stage. Stage 16's section for ITA co-ownership is Section 3 of the protocol, so Stages 23 and 25 are ready. At naics-embedder `2b2029c` the relatedness spec lists USAspending subawards as unassigned (Stage 16 stamp). That spec is not a Stage 23 Consumes, as Stage 24 settled for the wage panel spec: Stage 23's section names it as the place that will assign and score the family, which stays unscored until the owner names that spec at a commit. The protocol now has Sections 1 to 4. Stages 23 and 25 each add one, and whichever merges later renumbers its section (Stage 24 findings, "For later work"). Tracks A, E and H are complete.
- Resume after Stages 23 and 25 (owner, 2026-11-23, "Approve as drafted"): neither stage has a plan, so no Handoff amends a later stage. The protocol now has Sections 1 to 6. Section 5 judges only (P10). It allows no read until the owner names its consuming spec there (VL4, `specs/evaluation-protocol.md:626`). Section 6's validation part selects for the relatedness artifact only (P8). It allows no read until the owner names there the commit of naics-embedder's relatedness spec that admits TRI (TR8, `specs/evaluation-protocol.md:768-771`, P12). Both gates are naics-embedder's work, not stages of this roadmap. Line 54 of the Stage 23 findings still calls the TRI section Section 5. The protocol numbers it Section 6 (`specs/evaluation-protocol.md:659`). Tracks A, B, C, E and H are complete. Stages 9, 11 and 15 now have owner-approved specs of 2026-11-23, and each spec names writing-plans as its next step. Their entries cite the specs in Consumes and keep their ROUTING lines, as the entries of Stages 5, 14, 19, 21 and 22 did. Stage 9's spec moves replay, `compare-runs`, the independent reconciliation and the freeze and preservation gate out of the stage (its owner decision 1). They become O27, ranked before O20 in Track F (`specs/completed/acs-targets-first-build.md:371-373`). The Stage 11 and Stage 15 specs also leave hardening to a later outcome (each spec, "Out of scope"). The resume after each of those stages decides it, so nothing is staged for it now.
- Resume after the Stage 15 stop (owner, 2026-11-24, "Approve"): Track D stops. O19 parks as one deferred item (`specs/deferred_items.md`, section `naics-evaluation-data-roadmap — 2026-11-24`), so Track D's Ranked list is empty. Stage 15 stays open with its STOPPED stamp. Branch `feat/stage-15-bea-io`, its worktree and plan 22 stay as they are until the owner decides on an amendment of plan 22. No stage has a COMPLETE stamp since the last resume, so no Handoff amends a later entry. Plan 24 (Stage 9, PR #72) and plan 23 (Stage 11) are merged. The `ROUTING` lines of Stages 9 and 11 stay, and their receivers run those plans and do not brainstorm. Stage 11 already runs in its own execution session, so Stage 9 is the one stage handed off. Stage 9's guarded build (plan 24, Task 8) must not overlap Stage 11's acquisition or full-data build (plan 23, Tasks 15 and 16), because "Shared resources" allows one of each at a time.
- Resume after Stages 9 and 11 (owner, 2026-11-28, "Yes, redefine O27"): no stage entry changes, because plans 23 and 24 name only Ranked-list and deferred items in their Handoffs, and Stage 15 is the only unticked stage. O27 is redefined. Stage 9's `verify` rebuilt all eight tables from the same inputs and matched them in order (`src/embedding_data/acs_target_bundle.py:384-391`), so a full replay would add little for its cost of about 2 days. O27 becomes a sampled independent reconciliation and an acceptance finding. The full replay and `compare-runs` stay deferred (`specs/deferred_items.md`, section `24-acs-targets-first-build`). Stage 11's Leaves out becomes O28 (CPS hardening with a true replay, because its build took 19.4 s). The V9 minimum counts for the ACS targets and the CPS flows come out of the old Stage 13 item as O29 and O30, so each family's minimum count comes before its protocol section, as O13, O23 and O26 did. Track F ranks O27, O29, O20, and Track G ranks O28, O30, O21. O27 becomes Stage 26 and O28 becomes Stage 27. Old Stage 12 and the rest of old Stage 13 stay deferred: their condition (Stages 9 and 11 ticked) is met, but no outcome here asks for them. Numbers 12 and 13 stay reserved for them. Stage 15 stays open and stopped, and its branch and worktree stay. Stages 26 and 27 are both full-data work, so they run one at a time. O20 and O21 will both add sections to `specs/evaluation-protocol.md`, so their sessions can conflict in that file.
- At the resume after Stage 26 (2026-11-30), the owner approved promoting O29 to Stage 28 ahead of O20. Stage 26 matched 1,492 sampled groups across all 50 r5 products with zero mismatches in 2,232.8 s at a peak of 13.9 GiB (`specs/findings/stage-26-acs-targets-sampled-reconciliation.md`, Cost). O20 reads r5's report and support counts and may cite that finding as sampled independent evidence (plan 25, Handoff).
- At the resume after Stage 27 (2026-11-30), the owner approved promoting O30 to Stage 29 ahead of O21 ("Approve as proposed"). Stage 27 matched all six CPS tables and passed all 12 independent checks. Its replay build took 23.68 s and peaked at 3.97 GB (`specs/findings/stage-11-cps-job-change-flows.md`, Measured cost).
- Resume after Stage 15 (owner, 2026-12-01, "Confirmed"). O19 is promoted to Stage 30. The verified first BEA bundle resolves Track D's missing input. O9 and O10 have partial, non-headline evidence from the same bundle. [Plan 22, Handoff](plans/completed/22-bea-input-output-tables.md#handoff-to-later-stages) identifies the evidence and conditions Stage 30 takes into design.

| # | Outcome | Track | Rank | Cost (estimate; basis) |
|---|---|---|---|---|
| O1 | Text–code pairs: each employer's own industry text with each candidate NAICS 2022 code path, pooled 2023–2025 native-2022 window, on real ITA data | A | 1 | One plan-11 build gives O1–O3. Peak memory 5–8 GB, estimated by the Stage 10 final review, on a 36 GiB host. Run time measured by Stage 1 |
| O2 | Co-ownership: for two NAICS 2022 industries, the directional share of EINs with establishments in both | A | 2 | Same build as O1 |
| O3 | Cross-year links between ITA establishments under the adopted R2.7 rules | A | 3 | Same build as O1 |
| O4 | A minimum cell count for headline use of the NAICS targets, set from their observed counts (from spec V9, R7.3) | A | 4 | Small: one pass over the built `n_unweighted` counts. Measured by Stage 3 |
| O5 | For each of the six uses in Decision 2, a named free evidence source, or a recorded reason that none exists | B | 1 | Design sessions only. Nothing is downloaded |
| O6 | Evidence for KYB and anomaly detection | C | 1 | USAspending subawards with SAM.gov entity NAICS. Needs a SAM.gov account that the owner creates. Terms risk E6. Size unknown (`specs/uncovered-uses-evidence-sources.md`) |
| O7 | Evidence for peer and competitor detection | B | 2 | EPA TRI parent links: one CSV per year, no account. One build gives O7 and O8. Size unknown (`specs/uncovered-uses-evidence-sources.md`) |
| O8 | Evidence for holding-company classification | B | 3 | Same build as O7 |
| O9 | Evidence for supply-chain dependency | D | 1 | Covered, partial and non-headline. Stage 15 verified the published BEA input shares. |
| O10 | Evidence for look-alike prospecting | D | 2 | Covered, partial and non-headline. Stage 15 verified the published BEA customer shares from the same bundle as O9. |
| O11 | Evidence for co-visitation | B | parked | None: uncovered, no free source (`specs/uncovered-uses-evidence-sources.md`). No build |
| O12 | TRI hardening: Stage 5's TRI bundle gets an exact replay check and a long-form acceptance finding (owner, 2026-11-16) | B | 4 | One replay build plus `compare-runs`. Estimate from Stage 5's measured run cost |
| O13 | A headline minimum count for the TRI family, set from its observed counts (owner, 2026-11-16) | B | 5 | Small: one pass over the TRI family's `n_unweighted` counts, like O4 |
| O14 | A scoring section in the evaluation protocol for ITA co-ownership and the 2023 ITA area mix, so that both can be scored (owner, 2026-11-18) | E | 1 | Design sessions only. No build and no download. Estimate; basis: Stage 2 had the same shape |
| O15 | ACS targets on real data: staffing patterns, workplace area mix, and commuting and migration flows in the shared schema (owner, 2026-11-18) | F | 1 | Unknown. Three full builds failed and their cause is unproven. Peak memory is the open question (`specs/findings/stage-9-acs-targets.md`). Measured by Stage 9 |
| O16 | CPS job-change flows on real data: linked person-months with CPS codes mapped to NAICS and SOC, then industry and occupation flows (owner, 2026-11-18) | G | 1 | Unknown: not started. The `9890` question comes first. Measured by Stage 11 |
| O17 | A protocol section for the TRI parent links (owner, 2026-11-18) | B | 6 | Design sessions only, after Stage 5's real build |
| O18 | A protocol section for the USAspending family (owner, 2026-11-18) | C | 4 | Design sessions only, after Stage 14's real build |
| O19 | A protocol section for the BEA family (owner, 2026-11-18) | D | 3 | Stage 30 complete. [Section 7](evaluation-protocol.md#section-7-bea-inputoutput-tables) sets the rules for the verified Stage 15 bundle. |
| O20 | A protocol section for the ACS targets (owner, 2026-11-18) | F | 4 | Documentation only, using the approved design and measured r5 evidence. |
| O21 | A protocol section for the CPS job-change flows (owner, 2026-11-18) | G | 4 | Design sessions only, after Stage 11's real build |
| O22 | A person-level file of ACS 2023–2024 wage earners for naics-embedder's wage panel: the wage outcome, person covariates, survey weights, each person's NAICS node, flags and a headline column (owner, 2026-11-18) | H | 1 | Moderate (estimate): a lazy scan of 3,035,086 rows and about 120 of the 261 columns of the 910 MB Stage 8 core table, run twice for the replay. Stage 8's `verify_bundle` took about 6 minutes for each run in Stage 9. Peak memory measured by Stage 17 |
| O23 | A minimum number of headline earners for each category, set from the built counts, as O4 did for the ITA targets (owner, 2026-11-18) | H | 2 | Small: one pass over Stage 17's counts, like O4 |
| O24 | A protocol section for the ACS wage microdata (owner, 2026-11-18) | H | 3 | Design sessions only, after Stage 17's real build and O23 |
| O25 | USAspending hardening: Stage 14's bundle gets an exact replay check, a long-form acceptance finding and README and CLAUDE.md run pins (owner, 2026-11-22) | C | 2 | Small: one replay build plus `compare-runs`. Stage 14's build took 29.6 s and 961 MB (plan 15, Handoff) |
| O26 | A headline minimum count for the USAspending family, set from its observed counts (owner, 2026-11-22) | C | 3 | Small: one pass over the family's `n_unweighted` counts, like O4 and O13 |
| O27 | ACS targets hardening: Stage 9's bundle gets a sampled independent reconciliation, which recomputes a seeded sample of cells from every product without `embedding_data` code, and a long-form acceptance finding (owner, 2026-11-23; redefined, owner, 2026-11-28) | F | 2 | Estimate: minutes to about an hour and a few GB, because the sample reads only the persons of its cells. Basis: Stage 8's core table has 3,206,859 rows. The full replay it replaced was measured by Stage 9: about 23.3 h at a 21.15 GiB peak, plus about 19.3 h for each `verify` |
| O28 | CPS hardening: Stage 11's bundle gets an exact replay check, a long-form acceptance finding and README and CLAUDE.md run pins (owner, 2026-11-28) | G | 2 | Small: Stage 11's build took 19.4 s at 6.97 GB and its `verify` 17.9 s at 7.19 GB (`specs/findings/naics-evaluation-data-stage-11-findings.md`, "Cost") |
| O29 | Record an owner decision on headline use for each of the four ACS families in the selected r5 bundle. [Owner amendment, 2026-11-30](completed/acs-headline-eligibility.md#approved-amendments) | F | 3 | Initial count calibration took 27.73 s. Direct-screen measurement took 46.01 s and its independent check took 6.19 s. [Stage 28 runs](naics-evaluation-data-stage-28-findings.md#4-run) |
| O30 | A recorded decision on headline use of the selected CPS job-change flows, based on their observed unweighted counts and the approved recurrence rule (O30 completed under the owner amendment of 2026-11-30) | G | 3 | Small: one pass over `n_unweighted_distribution` and `cps_flow_support.parquet`, like O4 |

Tracks: A — ITA NAICS targets (known progression, complete). B — EPA TRI parent
links (research). C — USAspending subawards with SAM.gov (research). D — BEA
input–output tables (research). E — ITA evaluation-protocol section (research: the
choice of scores is open). F — ACS targets (research: the cause of the failed builds
is open). G — CPS job-change flows (research: the meaning of `9890` is open). H — ACS
wage microdata (research: O23 and O24 depend on the counts of the first build).

B, C and D were one track until 2026-11-18. They split because each answer stands
without the other, and the Stage 2 spec says the six uses give at most three
independent new families. E answers how to score a family, not what the data hold,
so it is split from A and from B to D. F and G split from each other and from A to
E. The ACS targets need no CPS helper, and the old Stage 12 that needs both stays
deferred. H splits from F because it reads Stage 8 in place and needs no Stage 9 output.
The person-level file stands without the ACS targets, and the targets stand without it.
Track order: none (owner, 2026-11-18). The owner's ranking of 2026-11-16 within the
old Track B (O7 and O8 first, then O6, then O9 and O10, then O12 and O13) holds
inside each track and sets the numbers of Stages 14 and 15. Ranks restart within each
track, and their relative order is unchanged.
O11 is uncovered and parked in `specs/deferred_items.md`. Stage 15 supplied its verified
first bundle on 2026-12-01, and O19 entered Stage 30.

## Stages

Order: the two core stages come first, in the owner's track order. Track A's later
stages follow in its ranking. No dependency changes this order. Stage 2 consumes
nothing from Stage 1. The order diverges from the old spec's Rollout, which put
ACS before the remaining ITA targets. The owner chose the ITA NAICS targets as the
first answer. The owner approved this partition on 2026-11-16. Stage 5, the first
promoted Track B item, follows Track A's Stages 3 and 4 (owner, 2026-11-16). From
2026-11-18 the tracks run in parallel (see Choices made). Stage numbers name stages and
do not set an order. Stages 18 and 19 were promoted from the Ranked lists of Tracks B and H
on 2026-11-22, Stages 20 and 21 from Track C's later that day, and Stage 22 from Track B's
after Stage 18. Stages 23 and 24 came from the Ranked lists of Tracks C and H on 2026-11-23,
and Stage 25 from Track B's after Stage 22 (see Choices made). Stages 26 and 27 came from the
Ranked lists of Tracks F and G on 2026-11-28. Stages 28 and 29 came from Tracks F and G,
respectively, on 2026-11-30.

- [x] Stage 1: ITA NAICS targets, first build
      Objective: Plan 11's bundle is built once on real ITA data and verified.
      Outcomes: O1, O2, O3
      Track: A
      Consumes: plan 11 (`specs/plans/11-ita-establishment-targets.md`) with Tasks 1–10 merged in PR #11 (`118b231`) and Task 11 Step 2 (Gate 1) done on 2026-11-16: three NAICS index files in `raw/references/naics/` and their three manifest lines (3,010 lines in all). Its spec `specs/ita-establishment-targets.md`. Codes run `stage4_v11_20261013_r2` with detached pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a` and the adopted Stage 2 summary (SHA-256 `6335cda7adb40a41c4a11d57d22048999449ac8d078a2ec0291f0198cd9136a8`). The plan 11 execution ledger, 44 rulings, in the gitignored `.sdd/11-ita-establishment-targets/` of worktree `.claude/worktrees/vigilant-mirzakhani-bee453`. The owner's go-ahead for each production write and a confirmed closed Stage 9 freeze window (`CLAUDE.md`, Stage 10)
      Produces: one verified Stage 10 bundle in `data/derived/osha/establishment-targets/<RUN_ID>/` with its detached `outputs.json` pin. `specs/findings/naics-evaluation-data-stage-1-findings.md`
      Exit: O1: the bundle's text–code pair tables exist, `verify` with the detached pin passes, and pair records sum to 3,206,055 and to each year's V1 `n_rows` (plan 11 Task 11 Step 7). O2: the bundle's co-ownership `targets-v1` rows exist, each `size_gate_pending`, and `scripts/reconcile_stage10.py co-ownership` reports equal. O3: the bundle's establishment-link table exists and `scripts/reconcile_stage10.py stage3` reports equal. Plan 11 Task 11 Step 8 (preservation) passes (owner, 2026-11-16). The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: exact replay check (Task 11 Steps 5–6: replay build and `compare-runs`) → Stage 4. Long-form acceptance finding (Step 9) → Stage 4. README and CLAUDE.md run pins (Step 9) → Stage 4. Plan 11 retirement → Stage 4. Headline minimum count → Stage 3 (O4)
      ROUTING: writing-plans
> Stage 1: COMPLETE (2026-11-16) — implemented by plan 11 (specs/plans/11-ita-establishment-targets.md), Task 11 first build; findings in specs/findings/naics-evaluation-data-stage-1-findings.md.

- [x] Stage 2: Evidence sources for six uncovered uses
      Objective: For each of the six uses, decide which free source could supply the missing evidence, or record that none exists.
      Outcomes: O5
      Track: B
      Consumes: source: Decision 2 in `specs/redo-roadmap-prompt.md` (section Uncovered uses). The brainstorming session receives that section's "Handoff for the design stage", with its Constraints and traps, Owner gates and Leave alone lists. The old spec at `147802f`. The owner's answers on the three Defaults to flag (2026-11-16): (1) free data only, and a use with no free source is recorded as uncovered, with the sources considered and why each fails; (2) a new spec under `specs/` that states how it amends R1.1 and the other three-source lines; (3) published aggregates admitted under a stated exception, with missing fields named and flagged, never filled
      Produces: an owner-approved, committed design spec under `specs/`. `specs/findings/naics-evaluation-data-stage-2-findings.md`
      Exit: O5: the committed spec gives each of the six uses a named free source or an uncovered verdict with the sources considered. The findings file records each verdict and the stage's measured cost in sessions. No file was downloaded
      Leaves out: fetching or building any source → Ranked list items O6–O11. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming
> Stage 2: COMPLETE (2026-11-16) — implemented by spec specs/uncovered-uses-evidence-sources.md, approved by the owner (no plan). Findings in specs/findings/naics-evaluation-data-stage-2-findings.md.

- [x] Stage 3: Headline minimum count for NAICS targets
      Objective: A minimum cell count for headline use of the NAICS targets is set from their observed counts.
      Outcomes: O4
      Track: A
      Consumes: Stage 1's verified bundle and findings file, including the bundle's text–code pair counts (plan 11's `headline_pair_record_distribution` report key, "the V9 handoff") (Resolved at resume, 2026-11-16: owner; spec R7.2). The 2023 ITA area mix `stage6_ita_area_mix_20261014_1000_csv`. Spec R7.3 and V9 in `specs/embedding-evaluation-data-spec.md`
      Produces: a committed minimum-count decision for the NAICS targets
      Exit: O4: a committed decision sets the minimum count from the observed `n_unweighted` distributions of the Stage 1 co-ownership target and the 2023 ITA area mix, and from the observed `n_records` distribution of Stage 1's headline text–code pairs (Resolved at resume, 2026-11-16: owner; spec R7.2, plan 11). It reports for each family how many cells, or headline pairs, meet it. Cross-year links are a support table, not an R7.2 family, and get no minimum count
      Leaves out: the minimum count for SOC, geography, ACS and CPS families → the deferred item for old Stage 13. The minimum count for each new Track B family → that family's own stages, O13 for TRI (Resolved at resume, 2026-11-16: Stage 2 spec, "Rules for every new family")
      ROUTING: brainstorming

> Stage 3: COMPLETE (2026-11-17) — implemented by plan 12 (specs/plans/completed/12-ita-naics-minimum-counts.md); decision in specs/findings/v9-ita-naics-minimum-counts.md. The text-pair gate counts `n_headline_records`, not the Exit's `n_records`, per that plan's Deviation note.
> Next: resume the roadmap.

- [x] Stage 4: ITA NAICS targets, hardening
      Objective: Stage 1's bundle gets its exact replay check, long-form acceptance finding and README and CLAUDE.md run pins, and plan 11 retires.
      Outcomes: O1, O2, O3 (hardening)
      Track: A
      Consumes: Stage 1's bundle, pin and findings file. Plan 11 Task 11 Steps 5, 6, 9 and 10. The plan 11 ledger's 47 rulings, 3 of them `Ruling (unclear):`, from the backup that the Stage 1 findings file names, for the Plan Completion Protocol (Resolved at resume, 2026-11-16: owner; Stage 1 findings, "For Stages 3 and 4")
      Produces: exact replay check: a replay bundle and its `compare-runs` result. Long-form acceptance finding: `specs/findings/stage-10-ita-establishment-targets.md`. README and CLAUDE.md run pins. Plan 11 in `specs/plans/completed/`
      Exit: `verify` of Stage 1's run with its detached pin passes from Stage 4's checkout and venv, because `compare-runs` does not check software identity (Resolved at resume, 2026-11-16: owner; Stage 1 findings, "For Stages 3 and 4"). The replay bundle's `verify` passes and `compare-runs` against Stage 1's run reports `"equal": true`. The long-form acceptance finding is committed. README and CLAUDE.md name the selected runs and pins. Plan 11 retires through the Plan Completion Protocol
      Leaves out: nothing
      ROUTING: writing-plans

> Stage 4: COMPLETE (2026-11-18) — implemented by plan 11 (specs/plans/completed/11-ita-establishment-targets.md).
> Next: resume the roadmap.

- [x] Stage 5: TRI parent links, first build
      Objective: EPA TRI facility parent links are built once on real data as a new evidence family and verified.
      Outcomes: O7, O8
      Track: B
      Consumes: the Stage 2 spec `specs/uncovered-uses-evidence-sources.md` (Source 3, Rules for every new family, Source spec amendment) and `specs/findings/naics-evaluation-data-stage-2-findings.md`. The official NAICS concordances of codes run `stage4_v11_20261013_r2`, for reporting years coded in NAICS 2017. The owner's go-ahead for each file fetch
      Produces: one verified TRI parent-link bundle under `data/derived/` with its detached pin. `specs/findings/naics-evaluation-data-stage-5-findings.md`
      Exit: Preflight: open checks E7–E9 are settled before any data is trusted. A failed check stops the stage for an owner decision (Stage 2 spec, Rules for every new family). O7: the bundle relates two NAICS 2022 industries through facilities that report one parent, grouped by a parent identifier or EPA's standardized parent name and never by a name match of this project's own, and `verify` with the detached pin passes. O8: for each parent, the bundle lists its facilities' NAICS 2022 industries. Stage 5 adds its own rows under the Stage 2 spec's amendment items 3 (R1.1 "three core sources" and the TRI row) and 6 (the TRI R7.2 row). If Stage 5 merges first of Stages 5, 14 and 15, it also applies items 1 (introduction), 2 (Core principle) and 7 (`CLAUDE.md`) and the wording change in item 3 (Resolved at resume, 2026-11-18: owner). Items 4 (R1.2 free account) and 5 (R7.5 published aggregates) wait for Stages 14 and 15. The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: TRI hardening (replay check, long-form acceptance finding) → O12. Headline minimum count for the TRI family → O13. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 5: COMPLETE (2026-11-21) — implemented by plan 13 (specs/plans/completed/13-tri-parent-links.md). Its Handoff section names what O12, O13 and O17 consume. Stage 5 read only `naics_nodes.parquet` of the Stage 4 bundle. It did not read the Stage 4 concordance that its Consumes line names.
> Next: resume the roadmap.

- [x] Stage 9: ACS targets, first full build
      Objective: One ACS target bundle is built on real data and verified, after the cause of the three failed full builds is written down.
      Outcomes: O15
      Track: F
      Consumes: plan 9 (`specs/plans/9-acs-targets.md`) with Tasks 1–9 merged at `3c3ccd0`. The Stage 9 finding `specs/findings/stage-9-acs-targets.md`, with the three failed runs (`stage9_acs_targets_20261019_r1`, `_20261021_r2`, `_20261021_r3`, each `.part` only) and eight probes. Plan 10 (untracked, only in the worktree `/Users/lowell/.codex/worktrees/acs-targets-design/embedding-data`) and the 12 unpushed commits on branch `codex/acs-targets-design`. The selected Stage 8 run `stage8_acs_mapping_20261018_r7` with its pins (`CLAUDE.md`, Stage 8). The owner's go-ahead for each production write. The owner-approved stage spec `specs/completed/acs-targets-first-build.md`, whose next step is writing-plans (Resolved at resume, 2026-11-23: owner)
      Produces: one verified ACS target bundle under `data/derived/` with its detached pin, or the owner's decision to retire plan 9. `specs/findings/naics-evaluation-data-stage-9-findings.md`
      Exit: O15: the cause of the three failed full builds is written down with its evidence. Then one ACS target bundle exists and `verify` with its detached pin passes, or the owner retires plan 9 and the findings file says so. The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: worker profiles and CPS cross-sections (old Stage 12), and the full build, size gate and comparators (old Stage 13) → deferred items, parked until Stages 9 and 11 tick. The ACS protocol section → O20. Replay, `compare-runs`, the six-group independent reconciliation and the freeze and preservation gate → O27 (Stage 9 spec, owner decision 1)
      ROUTING: brainstorming

> Stage 9: COMPLETE (2026-11-28) — implemented by plan 24 (specs/plans/completed/24-acs-targets-first-build.md). Its Handoff section names what O20, O27 and the parked old Stages 12 and 13 consume.
> Next: resume the roadmap.

- [x] Stage 11: CPS job-change flows, first build
      Objective: CPS codes are mapped, person-months are linked and job-change flows are built once on real data and verified, after the 2026 meaning of ASEC industry code `9890` is settled.
      Outcomes: O16
      Track: G
      Consumes: the IPUMS deliveries verified by Stage 7 (`stage7_ipums_verification_20261015_r2`, `specs/findings/stage-7-ipums-extract-verification.md`, V6) and the Handoff to Stage 11 of `specs/plans/completed/7-ipums-extract-verification.md`. The `9890` item in `specs/deferred_items.md`, section `7-ipums-extract-verification`, and the deferred item for old Stage 11. Spec R4.3, R4.6–R4.9, R4.11, R5.1 and V11 for CPS in `specs/embedding-evaluation-data-spec.md`. The official concordances of codes run `stage4_v11_20261013_r2`. The owner's go-ahead for each production write. The owner-approved stage spec `specs/completed/cps-job-change-flows.md`, whose next step is writing-plans (Resolved at resume, 2026-11-23: owner)
      Produces: one verified CPS job-change bundle under `data/derived/` with its detached pin, and the settled meaning of `9890`. `specs/findings/naics-evaluation-data-stage-11-findings.md`
      Exit: O16: the 2026 meaning of `9890` is settled from an authoritative source, or recorded as unresolved with the owner's decision on its mapping, with no silent leaf assignment and no headline inclusion (the `9890` item's Done when). Then CPS codes are mapped to NAICS and SOC as candidate sets, linked person-month pairs and the CPS weight and SE helpers exist, the job-change flows are built on real data, and `verify` with the detached pin passes. The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: worker profiles and CPS cross-sections (old Stage 12), and the full build, size gate and comparators (old Stage 13) → deferred items, parked until Stages 9 and 11 tick. The CPS protocol section → O21. Replay check and long-form acceptance finding → not staged. The owner decides at the resume after this stage reports (Stage 11 spec, "Out of scope")
      ROUTING: brainstorming
> Stage 11: COMPLETE (2026-11-24) — implemented by plan 23 (specs/plans/completed/23-cps-job-change-flows.md). Its Handoff section names what O21, the V9 headline minimum and old Stage 12 consume. Findings in specs/findings/naics-evaluation-data-stage-11-findings.md.
> Next: resume the roadmap.

- [x] Stage 14: USAspending subawards with SAM.gov NAICS, first build
      Objective: USAspending subawards with SAM.gov entity NAICS are built once on real data as a new evidence family and verified.
      Outcomes: O6
      Track: C
      Consumes: the Stage 2 spec `specs/uncovered-uses-evidence-sources.md` (Source 2, Rules for every new family, Source spec amendment) and `specs/findings/naics-evaluation-data-stage-2-findings.md`. The SAM.gov account that the owner creates, and its key, handled as Source 2, Owner gates, says. The account exists (Resolved at resume, 2026-11-18: owner). The official NAICS concordances of codes run `stage4_v11_20261013_r2`. The owner's go-ahead for each file fetch
      Produces: one verified USAspending bundle under `data/derived/` with its detached pin. `specs/findings/naics-evaluation-data-stage-14-findings.md`
      Exit: Preflight: open checks E4–E6 are settled before any data is trusted. A failed check stops the stage for an owner decision (Stage 2 spec, Rules for every new family). O6: the bundle holds the evidence that Source 2 of the Stage 2 spec names, and `verify` with the detached pin passes. The stage adds amendment item 4 (R1.2 free account) and its rows under items 3 and 6. The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: replay check, long-form acceptance finding and headline minimum count → not staged. The owner decides at the resume after this stage reports, as for O12 and O13 in Track B. The USAspending protocol section → O18. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 14: COMPLETE (2026-11-22) — implemented by plan 15 (specs/plans/completed/15-usaspending-vendor-links.md). Its Handoff section names what O18 and the resume after Stage 14 consume. Stage 14 read only `naics_nodes.parquet` of the Stage 4 bundle. It did not read the Stage 4 concordance that its Consumes line names. The O6 row in this roadmap still says that the family needs an owner-created account and that its size is unknown. The family is now built, E6 is closed and the browser path needed no key. The O6 row is not edited. The USAspending row of `specs/deliverable-map.md` was updated at the owner's request (2026-11-22).
> Next: resume the roadmap.

- [x] Stage 15: BEA input–output tables, first build
      Objective: BEA benchmark input–output tables are built once on real data as a new non-headline evidence family and verified.
      Outcomes: O9, O10
      Track: D
      Consumes: the Stage 2 spec `specs/uncovered-uses-evidence-sources.md` (Source 1, Rules for every new family, Source spec amendment) and `specs/findings/naics-evaluation-data-stage-2-findings.md`. The official NAICS concordances of codes run `stage4_v11_20261013_r2`. The owner's go-ahead for each file fetch. The owner-approved stage spec `specs/completed/bea-input-output-tables.md` (Resolved at resume, 2026-11-23: owner)
      Produces: one verified BEA bundle under `data/derived/` with its detached pin. `specs/findings/naics-evaluation-data-stage-15-findings.md`
      Exit: Preflight: open checks E1–E3 are settled before any data is trusted. A failed check stops the stage for an owner decision (Stage 2 spec, Rules for every new family). O9 and O10: the bundle holds the evidence that Source 1 of the Stage 2 spec names for supply chain and look-alike. Each BEA value is taken as published, with the fields BEA does not supply null and flagged. `verify` with the detached pin passes. The stage adds amendment item 5 (R7.5 published aggregates) and its rows under items 3 and 6. The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: replay check, long-form acceptance finding and headline minimum count → not staged. BEA evidence stays non-headline. The owner decides at the resume after this stage reports, as for O12 and O13 in Track B. The BEA protocol section → O19. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 15 reopened on 2026-12-01. The owner adopted decision D2 in plan 22 and
> reopened Task 5 on `feat/stage-15-bea-io`. The [Stage 15 finding](findings/naics-evaluation-data-stage-15-findings.md)
> records the November 23 stop and the passing December 1 preflight.

> Stage 15: COMPLETE (2026-12-01) — implemented by plan 22 (specs/plans/completed/22-bea-input-output-tables.md). Its Handoff section names what O19 and the resume after Stage 15 consume.
> Next: resume the roadmap.

- [x] Stage 16: Evaluation-protocol section for ITA co-ownership and the 2023 area mix
      Objective: The evaluation protocol gets a section for ITA co-ownership and the 2023 ITA area mix, framed like Section 1.
      Outcomes: O14
      Track: E
      Consumes: `specs/evaluation-protocol.md`, approved 2026-11-18 (Section 1 as the model, "Families with no section", "What this repository does not decide"). The Stage 10 acceptance finding `specs/findings/stage-10-ita-establishment-targets.md` and the Stage 6 finding `specs/findings/stage-6-ita-area-mix-build.md`, with the runs and pins they record. The V9 decision `specs/findings/v9-ita-naics-minimum-counts.md`. Methodology K5 and K6 in `specs/evaluation-targets-methodology.md`. The Stage 10 spec `specs/completed/ita-establishment-targets.md` (Out of scope)
      Produces: an owner-approved, committed section in `specs/evaluation-protocol.md` for each of the two families. `specs/findings/naics-evaluation-data-stage-16-findings.md`
      Exit: O14: the committed protocol has a section for each family that states the evidence (which run and pin to read), the assignment (who decides the split) and the conditions this repository keeps, as Section 1 does. It names who decides the scores. The findings file records the stage's measured cost in sessions. No source file, test or data file changed
      Leaves out: the scores, their intervals, the margin and the adoption decision, if they stay with naics-embedder (protocol, "What this repository does not decide"). Sections for the ACS and CPS families and each new evidence family → O17 to O21. The section for the ACS wage microdata → O24
      ROUTING: brainstorming
> Stage 16: COMPLETE (2026-11-23) — implemented by spec specs/completed/evaluation-protocol-ita-relatedness.md, approved by the owner (no plan). Its sections are Sections 3 and 4 of specs/evaluation-protocol.md. Findings in specs/findings/naics-evaluation-data-stage-16-findings.md. Selection for naics-embedder's relatedness artifact may read co-ownership's validation part (G6). R8.4 is unchanged, so the area mix trains nothing until the owner's separate R8.4 decision (G1). Stages 23 and 25 consume Section 3. At naics-embedder 2b2029c the relatedness spec lists USAspending subawards as unassigned, so Stage 23 finds no consuming spec yet.
> Next: resume the roadmap.

- [x] Stage 17: ACS wage microdata, first build
      Objective: One person-level file of ACS 2023–2024 wage earners is built from Stage 8 on real data, verified and replayed.
      Outcomes: O22
      Track: H
      Consumes: the approved spec `specs/completed/acs-wage-microdata.md` (Owner decisions, Design, Amendments to the source spec, Constraints, Verification). The selected Stage 8 run `stage8_acs_mapping_20261018_r7` with its detached pin `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` (`CLAUDE.md`, Stage 8). The NAICS 2022 node table of codes run `stage4_v11_20261013_r2`, with detached pin `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`. The owner's go-ahead for each production write
      Produces: one verified bundle in `data/derived/acs/wage-microdata/<RUN_ID>/` with its detached pin. A replay bundle and its `compare-runs` result. `specs/findings/naics-evaluation-data-stage-17-findings.md`
      Exit: O22: items 1 to 9 of the spec's "Verification: observable outcomes" hold. The stage applies items 1 to 4 of the spec's "Amendments to the source spec". The findings file records the run ID, the pin, and the wall time, maximum RSS and bundle size of the real run
      Leaves out: the minimum number of headline earners for each category → O23. The protocol section for the file → O24. The wage panel itself → naics-embedder's panel spec (spec, Non-goals and "Handoff to naics-embedder"). New IPUMS variables, CPS and ACS 2025 → not staged (spec, Non-goals)
      ROUTING: writing-plans
> Stage 17: COMPLETE (2026-11-19) — implemented by plan 14 (specs/plans/completed/14-acs-wage-microdata.md). Its Handoff section names what O23 and O24 consume.
> Next: resume the roadmap.

- [x] Stage 18: TRI parent links, hardening
      Objective: Stage 5's TRI bundle gets its exact replay check, a long-form acceptance finding and README and CLAUDE.md run pins.
      Outcomes: O12
      Track: B
      Consumes: Stage 5's run `stage5_tri_parent_links_20261121_r1`, detached pin `65159b8374d36beec136ae6a7779a5763bf8ced9360e2a365b67b138e10b7f8b`, snapshot 2025-11-05, built at `786ebcc` with `dirty: false`, and its build arguments: codes run `stage4_v11_20261013_r2`, its Stage 4 pin and `--processed-as-of 2025-11-05` (plan 13, Handoff). A checkout in which every file of `tri_bundle.SOFTWARE_FILES` is byte-identical to the one that built Stage 5's run (Resolved at resume, 2026-11-22: owner; plan 13, Handoff). `specs/findings/naics-evaluation-data-stage-5-findings.md` and the spec `specs/completed/tri-parent-links.md`. The owner's go-ahead for each production write under the Host rule of plan 13 (`specs/plans/completed/13-tri-parent-links.md`, Owner Checkpoints item 5). Recorded at resume, 2026-11-22, for the acceptance finding: the independent reconciler's "equal" does not cover the report fields that the findings file's Limits ("Reconciler coverage") names. The findings file's "Partial owners" limit (line 201) predates the owner's reading at spec lines 472–480 *(owner, plan 13, 2026-11-21)*. The docstring of `scripts/reconcile_tri_parent_links.py` (line 3) names the old spec path, and the script is not in `tri_bundle.SOFTWARE_FILES`
      Produces: a replay bundle under a new run ID and its `compare-runs` result. A committed long-form acceptance finding under `specs/findings/`. README and CLAUDE.md run pins (Resolved at resume, 2026-11-22: owner; `specs/completed/tri-parent-links.md:70-71` and `:755-756`)
      Exit: O12: `verify` of Stage 5's run with its detached pin passes from Stage 18's checkout and venv. The replay bundle's `verify` with its own detached pin passes, and `compare-runs` against Stage 5's run reports equal. The acceptance finding is committed and records the replay run ID, its pin, and the wall time, maximum RSS and bundle size of the replay. README and CLAUDE.md name the selected TRI runs and their pins
      Leaves out: the TRI headline minimum count → O13. The TRI protocol section → O17. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: writing-plans
> Stage 18: COMPLETE (2026-11-22) — implemented by plan 18 (specs/plans/completed/18-tri-parent-links.md). Its Handoff section names what O13 and O17 consume.
> Next: resume the roadmap.

- [x] Stage 19: Minimum headline earners for the ACS wage microdata
      Objective: A minimum number of headline earners for each category is set from Stage 17's built counts.
      Outcomes: O23
      Track: H
      Consumes: `report.json` of `stage17_acs_wage_microdata_20261119_r1` (detached pin `6cb253e2e5c2e48a5b31d2790a0378636d3b6ef9197cfb2d33cca2813ac201d1`), with its `categories`, `headline_categories`, `funnel`, `flags`, `node_levels` and `shared_nodes` keys, and `specs/findings/naics-evaluation-data-stage-17-findings.md` (plan 14, Handoff). The O4 decision `specs/findings/v9-ita-naics-minimum-counts.md` as the model. Both Stage 17 gate readings stand: `industry_node_level` is the level of the join node, and spec item 8 reads "no file from `data/` and none added by this stage" (Resolved at resume, 2026-11-22: owner; `specs/history.md`, plan 14 Gate answer). Traps: the `INDNAICS` strings in `categories` are space-padded, the counts are unweighted rows, a category that shares a node is not headline, and headline rows join at mixed depths (plan 14, Handoff)
      Produces: a committed minimum-count decision for the headline earners of the ACS wage microdata
      Exit: O23: a committed decision sets the minimum number of headline earners for each category from the observed `headline_rows` counts of Stage 17's run. The minimum applies to each category, not to each node (plan 14, Handoff). The decision reports, for each year, how many categories meet it
      Leaves out: the protocol section for the file → O24. The wage panel itself → naics-embedder's panel spec
      ROUTING: brainstorming
> Stage 19: COMPLETE (2026-11-23) — implemented by plan 17 (specs/plans/completed/17-acs-wage-minimum-earners.md); decision in specs/findings/v9-acs-wage-minimum-earners.md. Its Handoff section names what O24 consumes. The measurement also read `acs_wage_persons.parquet`, which the Consumes line and the O23 cost cell do not name, per that plan's Deviation note.
> Next: resume the roadmap.

- [x] Stage 20: USAspending vendor links, hardening
      Objective: Stage 14's USAspending bundle gets its exact replay check, a long-form acceptance finding and README and CLAUDE.md run pins.
      Outcomes: O25
      Track: C
      Consumes: Stage 14's run `stage14_vendor_links_20261122_r2`, detached pin `248943dc5603f8e035b0f1c49bf624a36ed702b70eb6b961a35b64ee97c7a2be`, snapshot `2026-11-19`, extract month `2026-10`, built at `1eddb3e` with `dirty: false`, and its build arguments: codes run `stage4_v11_20261013_r2`, its Stage 4 pin, `--snapshot 2026-11-19` and `--sam-month 2026-10` (plan 15, Handoff). A checkout in which every file of `vendor_link_bundle.SOFTWARE_FILES` is byte-identical to the one that built Stage 14's run (plan 15, Handoff). D2 stays (Resolved at resume, 2026-11-22: owner). `specs/findings/naics-evaluation-data-stage-14-findings.md` and the spec `specs/completed/usaspending-vendor-links.md`. The owner's go-ahead for each production write and the owner's confirmation that no Stage 9 freeze window is open. Recorded at resume, 2026-11-22, for the acceptance finding: `compare-runs` skips `inputs.json` (D3), so it does not compare the software record. The independent reconciler ran on `r2` only. `r1` is superseded and stays on disk, and nothing cites it. The findings file's Status line (line 3) still says "Stage 14 in progress". The docstring of `scripts/reconcile_usaspending_vendor_links.py` (line 6) names the old spec path. Its fix rides with the next change to the script (`specs/deferred_items.md`, section `15-usaspending-vendor-links`)
      Produces: a replay bundle under a new run ID and its `compare-runs` result. A committed long-form acceptance finding under `specs/findings/`. README and CLAUDE.md run pins. README has no Stage 14 pin yet, and CLAUDE.md names `r2` only
      Exit: O25: `verify` of Stage 14's run with its detached pin passes from Stage 20's checkout and venv, because `compare-runs` does not check software identity. The replay bundle's `verify` with its own detached pin passes, and `compare-runs` against Stage 14's run reports equal. The acceptance finding is committed and records the replay run ID, its pin, and the wall time, maximum RSS and bundle size of the replay. README and CLAUDE.md name the selected USAspending runs and their pins
      Leaves out: the USAspending headline minimum count → O26. The USAspending protocol section → O18. A changed D2 rule and the live `acquire-sam-extract` request → `specs/deferred_items.md`. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: writing-plans

> Stage 20: COMPLETE (2026-11-22) — implemented by plan 16 (specs/plans/completed/16-usaspending-vendor-links.md). Its Handoff section names what O26 and O18 consume.
> Next: resume the roadmap.

- [x] Stage 21: Headline minimum count for the USAspending family
      Objective: A headline minimum count for the USAspending vendor-link targets is set from their observed counts.
      Outcomes: O26
      Track: C
      Consumes: `report.json` of `stage14_vendor_links_20261122_r2` (detached pin `248943dc5603f8e035b0f1c49bf624a36ed702b70eb6b961a35b64ee97c7a2be`), whose bytes equal those of the replay `stage14_vendor_links_20261122_r2_replay` (detached pin `d08ed4cb396fae172ebde8be65fe6dfc492cb4c2731ad4308cfcf7cd55fd6055`), with its `n_unweighted_distribution` (plan 16, Handoff; plan 15, Handoff). The sections "Full-data build" and "For the resume and O18" of `specs/findings/naics-evaluation-data-stage-14-findings.md`. The Stage 20 finding `specs/findings/stage-14-usaspending-vendor-links.md` holds no counts. The O4 decision `specs/findings/v9-ita-naics-minimum-counts.md` as the model, and "Rules for every new family" of the Stage 2 spec `specs/uncovered-uses-evidence-sources.md`. Trap: a change to any file in `vendor_link_bundle.SOFTWARE_FILES` makes `verify` refuse both runs (plan 16, Handoff)
      Produces: a committed minimum-count decision for the USAspending family
      Exit: O26: a committed decision sets the headline minimum count from the observed `n_unweighted` distributions of the family's buyer-share and supplier-share targets. It reports for each target how many cells meet it. The published bundles keep `size_gate_pending`
      Leaves out: the USAspending protocol section → O18. A changed D2 rule and the live `acquire-sam-extract` request → `specs/deferred_items.md`. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 21: COMPLETE (2026-11-23) — implemented by plan 19 (specs/plans/completed/19-usaspending-minimum-counts.md). Its two Deviation notes record the wider Consumes and cost and the two minimums. Its Handoff section names what O18 consumes.
> Next: resume the roadmap.

- [x] Stage 22: Headline minimum count for the TRI family
      Objective: A headline minimum count for the TRI parent-link targets is set from their observed counts.
      Outcomes: O13
      Track: B
      Consumes: `report.json` of `stage5_tri_parent_links_20261121_r1` (detached pin `65159b8374d36beec136ae6a7779a5763bf8ced9360e2a365b67b138e10b7f8b`), whose bytes equal those of the replay `stage5_tri_parent_links_20261121_r1_replay` (detached pin `555f6b58099da43c054d828d27048f31a9e992ee32719c7e1462c59b30919cfc`), with its `n_unweighted_distribution` (plan 18, Handoff; plan 13, Handoff). That key summarizes the 14,204 cells of the one target table, `tri_parent_links`, by quantiles and thresholds only. The per-cell counts are the `n_unweighted` column of that table. The sections "Counts" and "For O12, O13 and O17" of `specs/findings/naics-evaluation-data-stage-5-findings.md`. The Stage 18 finding `specs/findings/stage-5-tri-parent-links.md` adds no counts. The O4 decision `specs/findings/v9-ita-naics-minimum-counts.md` as the model, and "Rules for every new family" of the Stage 2 spec `specs/uncovered-uses-evidence-sources.md`. Not measured: how many `naics_*` facility-years name more than one parent (plan 18, Handoff). Traps: a change to any of the 24 files in `tri_bundle.SOFTWARE_FILES`, the Python build or the installed distributions makes `verify` refuse both runs. `verify` costs about 1.5 GB and counts as a full-data command under the Host rule (plan 18, Handoff)
      Produces: a committed minimum-count decision for the TRI family
      Exit: O13: a committed decision sets the headline minimum count from the observed `n_unweighted` distribution of the `tri_parent_links` target. It reports how many cells meet it. The published bundles keep `size_gate_pending`
      Leaves out: the TRI protocol section → O17. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 22: COMPLETE (2026-11-23) — implemented by plan 20 (specs/plans/completed/20-tri-minimum-counts.md). Its Deviation note records the wider Consumes and cost. Its Handoff section names what O17 consumes.
> Next: resume the roadmap.

- [x] Stage 23: Evaluation-protocol section for the USAspending vendor links
      Objective: The evaluation protocol gets a section for the USAspending vendor links, framed like Stage 16's section for ITA co-ownership.
      Outcomes: O18
      Track: C
      Consumes: Stage 16's owner-approved section for ITA co-ownership in `specs/evaluation-protocol.md`, as the model for a directional relatedness share (Resolved at resume, 2026-11-23: owner). The decision record `specs/findings/v9-usaspending-minimum-counts.md`, the amended R7.3 and V9 of `specs/embedding-evaluation-data-spec.md`, and the rule commit and traps that plan 19's Handoff names (plan 19, Handoff). Stage 14's runs `stage14_vendor_links_20261122_r2` and `stage14_vendor_links_20261122_r2_replay` with their detached pins, the Stage 20 acceptance finding `specs/findings/stage-14-usaspending-vendor-links.md`, and "For the resume and O18" of `specs/findings/naics-evaluation-data-stage-14-findings.md` (plan 16, Handoff; plan 15, Handoff). `specs/evaluation-protocol.md` (Section 1, "Families with no section", "What this repository does not decide"). "Rules for every new family" of the Stage 2 spec `specs/uncovered-uses-evidence-sources.md`. naics-embedder's relatedness spec is not a Consumes. At `2b2029c` it lists USAspending subawards as unassigned, and the section names it as the place that decides the split and the scores (Resolved at resume, 2026-11-23: owner; Stage 16 stamp)
      Produces: an owner-approved, committed section in `specs/evaluation-protocol.md` for the USAspending family. `specs/findings/naics-evaluation-data-stage-23-findings.md`
      Exit: O18: the committed protocol has a section for the USAspending family that states the evidence (which runs, pins and Stage 21 minimums to read), the assignment (who decides the split) and the conditions this repository keeps, as Section 1 and Stage 16's section do. It names who decides the scores. The findings file records the stage's measured cost in sessions. No source file, test or data file changed
      Leaves out: the scores, their intervals, the margin and the adoption decision, if they stay with naics-embedder (protocol, "What this repository does not decide"). A changed D2 rule and the live `acquire-sam-extract` request → `specs/deferred_items.md`. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 23: COMPLETE (2026-11-23) — implemented by spec specs/completed/evaluation-protocol-usaspending-vendor-links.md, approved by the owner (no plan). Its section is Section 5 of specs/evaluation-protocol.md. Findings in specs/findings/naics-evaluation-data-stage-23-findings.md. The family judges only (P10), and the reference and the margin are set inside its one opening (P11). No read is allowed until the owner names the consuming spec in the section (VL4). Track C has no later stage.
> Next: resume the roadmap.

- [x] Stage 24: Evaluation-protocol section for the ACS wage microdata
      Objective: The evaluation protocol gets a section for the ACS wage microdata, framed like Section 1.
      Outcomes: O24
      Track: H
      Consumes: the decision record `specs/findings/v9-acs-wage-minimum-earners.md`, with its published column and the traps that plan 17's Handoff names (plan 17, Handoff). Stage 17's runs `stage17_acs_wage_microdata_20261119_r1` and `stage17_acs_wage_microdata_20261119_r1_replay` with their detached pins, `specs/findings/naics-evaluation-data-stage-17-findings.md`, the four owner-tagged paragraphs of `specs/embedding-evaluation-data-spec.md` (R7.2, R7.4, R8.1, R8.4) and their traps (plan 14, Handoff). The spec `specs/completed/acs-wage-microdata.md` (Non-goals, "Handoff to naics-embedder"). `specs/evaluation-protocol.md`, approved 2026-11-18 (Section 1, "Families with no section", "What this repository does not decide"). naics-embedder's wage panel spec is not a Consumes: the section names it as the place that decides the scores (Resolved at resume, 2026-11-23: owner)
      Produces: an owner-approved, committed section in `specs/evaluation-protocol.md` for the ACS wage microdata. `specs/findings/naics-evaluation-data-stage-24-findings.md`
      Exit: O24: the committed protocol has a section for the ACS wage microdata that states the evidence (which runs, pins and Stage 19 minimum to read), the assignment (which part selects and which part judges, R8.4) and the conditions this repository keeps, including the in-place read under R8.1, as Section 1 does. It names who decides the scores. The findings file records the stage's measured cost in sessions. No source file, test or data file changed
      Leaves out: the wage panel and its scores → naics-embedder's panel spec (spec `specs/completed/acs-wage-microdata.md`, Non-goals and "Handoff to naics-embedder")
      ROUTING: brainstorming

> Stage 24: COMPLETE (2026-11-23) — implemented by spec specs/completed/acs-wage-protocol-section.md, approved by the owner (no plan). Its section is Section 2 of specs/evaluation-protocol.md. Findings in specs/findings/naics-evaluation-data-stage-24-findings.md. The owner also recorded an exception in R8.1 and R8.4: the file's selecting part may select which embedder candidate goes forward (Q4). Track H has no later stage.
> Next: resume the roadmap.

- [x] Stage 25: Evaluation-protocol section for the TRI parent links
      Objective: The evaluation protocol gets a section for the TRI parent links, framed like Stage 16's section for ITA co-ownership.
      Outcomes: O17
      Track: B
      Consumes: Stage 16's owner-approved section for ITA co-ownership in `specs/evaluation-protocol.md`, as the model for a directional relatedness share. TRI's `owner_share` is one (`specs/completed/tri-parent-links.md:27-29`) (Resolved at resume, 2026-11-23: owner). The decision record `specs/findings/v9-tri-minimum-counts.md`, the amended R7.3 and V9 of `specs/embedding-evaluation-data-spec.md`, and the rule commit and traps that plan 20's Handoff names (plan 20, Handoff). Stage 5's runs `stage5_tri_parent_links_20261121_r1` and `stage5_tri_parent_links_20261121_r1_replay` with their detached pins, the Stage 18 acceptance finding `specs/findings/stage-5-tri-parent-links.md`, and "For O12, O13 and O17" of `specs/findings/naics-evaluation-data-stage-5-findings.md`, with the traps that both Handoffs name (plan 18, Handoff; plan 13, Handoff). The spec `specs/completed/tri-parent-links.md`, including its rule that TRI parent links and ITA co-ownership measure close relations, so neither judges an embedding that the other trained (lines 705–706). `specs/evaluation-protocol.md` (Section 1, "Families with no section", "What this repository does not decide"). "Rules for every new family" of the Stage 2 spec `specs/uncovered-uses-evidence-sources.md`
      Produces: an owner-approved, committed section in `specs/evaluation-protocol.md` for the TRI family. `specs/findings/naics-evaluation-data-stage-25-findings.md`
      Exit: O17: the committed protocol has a section for the TRI family that states the evidence (which runs, pins and Stage 22 minimum to read), the assignment (who decides the split) and the conditions this repository keeps, as Section 1 and Stage 16's section do. It names who decides the scores. The findings file records the stage's measured cost in sessions. No source file, test or data file changed
      Leaves out: the scores, their intervals, the margin and the adoption decision, if they stay with naics-embedder (protocol, "What this repository does not decide"). The deferred docstring and `python -OO` items of the frozen measurement script and the reconciler docstring and stale TRI row of `specs/deliverable-map.md` → `specs/deferred_items.md`, sections `20-tri-minimum-counts` and `18-tri-parent-links`. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 25: COMPLETE (2026-11-23) — implemented by spec specs/completed/evaluation-protocol-tri-parent-links.md, approved by the owner (no plan). Its section is Section 6 of specs/evaluation-protocol.md. Findings in specs/findings/naics-evaluation-data-stage-25-findings.md. The validation part selects for the relatedness artifact only (P8). No read is allowed until the owner names in the section the relatedness spec's commit that admits TRI (TR8). Track B has no later stage.
> Next: resume the roadmap.

- [x] Stage 26: ACS targets, sampled independent reconciliation
      Objective: Stage 9's ACS bundle gets a sampled independent reconciliation and a long-form acceptance finding, with no second full build.
      Outcomes: O27
      Track: F
      Consumes: Stage 9's run `stage9_acs_targets_20261126_r5`, detached pin `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`, built at `b42a8de` from the Stage 8 run `stage8_acs_mapping_20261018_r7` (pin `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4`), with its 50 products in `report.json` (plan 24, Handoff). `specs/findings/naics-evaluation-data-stage-9-findings.md` and the spec `specs/completed/acs-targets-first-build.md`. Stage 9's `verify` already rebuilt all eight tables and matched them in order (`src/embedding_data/acs_target_bundle.py:384-391`), so this stage adds independent code, not a replay (Resolved at resume, 2026-11-28: owner). The full-data reconciler `scripts/reconcile_stage9.py` with `scripts/stage9_independent_estimates.py` and `scripts/stage9_independent_io.py` may be reused, but it needs a replay run and has no subset option. A change to any file in `acs_target_inputs.SOFTWARE_FILES` (this includes `pyproject.toml` and `uv.lock`) makes `verify` refuse r5 (plan 24, Handoff). Files under `scripts/` are not in that list. On 2026-11-28 all 66 recorded software files matched r5's `inputs.json`. The owner's go-ahead for each production write and the host rule of `CLAUDE.md` (Stage 9 `pgrep` checks)
      Produces: a committed sampled reconciliation script under `scripts/` that imports no `embedding_data` module, and its result for r5. A committed long-form acceptance finding under `specs/findings/`. README and CLAUDE.md already name r5 and its pin
      Exit: O27: the script recomputes a seeded sample of cells from Stage 8's core table, with cells from each of the 50 products, and reports equal against r5's point values, all 80 replicates, standard errors and support counts. The finding records the sample design, the seed, the number of cells checked per product, the wall time and the maximum RSS. Every file in `acs_target_inputs.SOFTWARE_FILES` still matches r5's record
      Leaves out: the full replay build and `compare-runs` → `specs/deferred_items.md`, section `24-acs-targets-first-build`, because `verify` already rebuilds every table. The ACS headline minimum count → O29. The ACS protocol section → O20. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: brainstorming

> Stage 26: COMPLETE (2026-11-29) — implemented by plan 25 (specs/plans/completed/25-acs-targets-sampled-reconciliation.md). Its Handoff section names what O29, O20 and Stage 27 consume.
> Next: resume the roadmap.

- [x] Stage 27: CPS job-change flows, hardening
      Objective: Stage 11's CPS bundle gets its exact replay check, a long-form acceptance finding and README and CLAUDE.md run pins.
      Outcomes: O28
      Track: G
      Consumes: Stage 11's run `stage11_cps_job_flows_20261124_r1`, detached pin `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e`, built at `2fdf373` from references snapshot `stage11_cps_references_20261124_r1` (receipt pin `89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d`), and its build arguments in README's CPS `build` invocation (plan 23, Handoff). A checkout in which every file of `cps_flow_bundle.SOFTWARE_FILES` is byte-identical to the one that built Stage 11's run. On 2026-11-28 all 51 recorded files matched (Resolved at resume, 2026-11-28). `specs/findings/naics-evaluation-data-stage-11-findings.md` and the spec `specs/completed/cps-job-change-flows.md`. Deferred into it: the reconciler's reach and the `_refuse_outside` subset check (`specs/deferred_items.md`, section `23-cps-job-change-flows`; plan 23, Handoff). The owner's go-ahead for each production write and the host rule of `CLAUDE.md`. See plan 25, Handoff for the one-job limit, the Stage 9 process check before full-data work, and optional reuse of the supervisor and its memory profile (Resolved at resume, 2026-11-30).
      Produces: exact replay `stage11_cps_job_flows_20261124_r1_replay`, detached pin `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe`. Both detached verifiers and all 12 independent checks passed, and all six tables and the report matched. The [acceptance finding](findings/stage-11-cps-job-change-flows.md) records the selected runs and measured evidence. README and CLAUDE.md carry both run pins.
      Exit: O28: `verify` of Stage 11's run with its detached pin passes from Stage 27's checkout and venv, because `compare-runs` does not check software identity. The replay bundle's `verify` with its own detached pin passes, and `compare-runs` against Stage 11's run reports equal. The acceptance finding is committed and records the replay run ID, its pin, and the wall time, maximum RSS and bundle size of the replay. README and CLAUDE.md name the selected CPS runs and their pins
      Leaves out: the CPS headline minimum count → O30. The CPS protocol section → O21. Per-period funnels → `specs/deferred_items.md`, section `23-cps-job-change-flows`. The R8.4 training-role amendment → a separate owner decision after naics-embedder's spec (reset prompt, Leave alone)
      ROUTING: writing-plans

> Stage 27: COMPLETE (2026-11-30) — implemented by plan 26 (specs/plans/completed/26-cps-job-change-flows.md). Its Handoff section names what O30 and O21 consume.
> Next: resume the roadmap.

<a name="stage-28"></a>

- [x] Stage 28: Headline minimum count for the ACS targets
      Objective: Record an owner decision on headline use for each of the four ACS families in the selected r5 bundle.
      Outcomes: O29
      Track: F
      Consumes: `report.json` and `target_support.parquet` from Stage 9's pinned r5 bundle (Stage 26 inputs and Plan 24 handoff). The `size_gate_pending` ruling for zero-person component-year support rows (Plan 25 handoff, resolved at resume on 2026-11-30). R7.3 and V9 of `specs/embedding-evaluation-data-spec.md` and the decision format in `specs/findings/v9-ita-naics-minimum-counts.md`. The staffing and area-mix follow-up approved on 2026-11-30 also uses the pinned observed and canonical target tables. [Stage 28 input pins](naics-evaluation-data-stage-28-findings.md#3-inputs) · [Count calibration design](completed/acs-headline-minimum-count.md) · [Follow-up design](completed/acs-headline-eligibility.md)
      Produces: a committed V9 decision and measured cost in `specs/naics-evaluation-data-stage-28-findings.md`, linked from R7.3 and V9.
      Exit: O29: The owner adopted the direct precision screen for five strict civilian-employed 2023–2024 forward-share products. These cover observed and supported-canonical staffing, observed workplace industry, and observed and supported-canonical workplace occupation. Headline use remains deferred for supported-canonical workplace industry and the unmeasured staffing and workplace scopes. Strict observed 2023–2024 commuting retains its minimum count of 32. Strict observed 2024 domestic migration has a restricted secondary panel under the direct precision screen. The nationwide migration headline remains deferred. R7.3 and V9 link to the finding with the decisions, coverage, count distributions and measured costs. [Stage 28 decisions](naics-evaluation-data-stage-28-findings.md#1-decision) · [Six-product coverage](naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage)
      Leaves out: the ACS protocol section → O20. Full replay and `compare-runs` → `specs/deferred_items.md`, section `24-acs-targets-first-build`.
      ROUTING: brainstorming

> Stage 28: COMPLETE (2026-12-01) — implemented by plan 28 (specs/plans/completed/28-acs-headline-minimum-count.md). Its Handoff section names what O20 consumes.
> Next: resume the roadmap.

- [x] Stage 29: Headline minimum count for CPS job-change flows
      Objective: Determine whether the selected Stage 11 bundle supports a headline minimum for strict monthly flows.
      Outcomes: O30
      Track: G
      Consumes: `report.json` (`n_unweighted_distribution`) and `cps_flow_support.parquet` from Stage 11's pinned original run (Stage 27, Consumes). The replay matched the original, and independent reconciliation confirmed the count distributions. All published targets carry `size_gate_pending` (plan 26, Handoff) (Resolved at resume, 2026-11-30). R7.3 and V9 of `specs/embedding-evaluation-data-spec.md` and the decision format in `specs/findings/v9-ita-naics-minimum-counts.md`.
      Produces: a committed V9 decision and measured cost in `specs/naics-evaluation-data-stage-29-findings.md`, linked from R7.3 and V9.
      Exit: O30: the finding records the observed count distributions, recurrence by group, wall time and peak memory. For an adopted cutoff, it gives the minimum and the resulting pooled coverage. For a reproducible `no_cutoff` on authenticated inputs, the owner may adopt descriptive-only use for the bundle. The finding then records the stop reason and supporting band counts, with `cutoff` and `coverage` both null. The owner adopted descriptive-only use for all ten groups of the selected original and its verified replay on 2026-11-30. [Stage 29 decision](naics-evaluation-data-stage-29-findings.md#1-decision)
      Leaves out: the CPS protocol section → O21.
      ROUTING: brainstorming

> Stage 29: COMPLETE (2026-11-30) — implemented by plan 27 (specs/plans/completed/27-cps-headline-minimum-count.md). Its Handoff section names what O21 consumes.
> Next: resume the roadmap.

<a name="stage-30"></a>

- [x] Stage 30: Evaluation-protocol section for BEA input–output tables
      Objective: Specify the evidence, assignment and conditions for judging NAICS relatedness with the BEA input–output family.
      Outcomes: O19
      Track: D
      Consumes: Stage 15's verified first run `stage15_bea_io_20261201_r1`, the pin and snapshot in [Stage 15 findings](findings/naics-evaluation-data-stage-15-findings.md#first-verified-bundle), and the report, totals and universe identified in [plan 22, Handoff](plans/completed/22-bea-input-output-tables.md#handoff-to-later-stages) (Resolved at resume, 2026-12-01). The evaluation protocol's Rules for every family and Section 5, VL6.
      Produces: an owner-approved BEA section and updated VL6 in `specs/evaluation-protocol.md`.
      Exit: O19: the approved section names the authenticated evidence, the directed shares and the universe. It sets the conditions on mapping eligibility, judging, admission of the consuming spec and reporting for one non-headline family under R8.4.
      Leaves out: BEA rebuild or hardening, a headline count gate and changes to R8.4. Implementation and execution of scores belong to the consuming spec.
      ROUTING: brainstorming

> Stage 30: COMPLETE (2026-12-01) — implemented by [the approved design](completed/evaluation-protocol-bea-input-output.md) (owner, "Yes"). [Section 7](evaluation-protocol.md#section-7-bea-inputoutput-tables) records the non-headline BEA rules and the consuming-spec admission gate.
> The protocol is on `main`. The next BEA work is the consuming spec amendment
> in `naics-embedder` and the owner's admission of its exact commit under BEA5.
> [PR #97](https://github.com/lowmason/embedding-data/pull/97)
> Next: resume the roadmap.

## Ranked list — Track B

Owner's order after Stage 2 (2026-11-16), with ranks restarted on 2026-11-18. O7 and O8
left the list as Stage 5, O12 as Stage 18 and O13 as Stage 22 (owner, 2026-11-22). O17 left
it as Stage 25 (owner, 2026-11-23). The list is empty. O11 is uncovered and parked in
`specs/deferred_items.md`.

## Ranked list — Track C

Owner's order at the resume after Stage 14 (2026-11-22). O25 left the list as Stage 20, and O26
as Stage 21 (owner, 2026-11-22). O18 left it as Stage 23 (owner, 2026-11-23). The list is empty.

## Ranked list — Track D

O19 parked at the resume after the Stage 15 stop (owner, 2026-11-24).
The [verified first bundle](findings/naics-evaluation-data-stage-15-findings.md#first-verified-bundle)
met its prerequisite, and the owner promoted O19 to Stage 30 on 2026-12-01.
The approved section completes O19. The list is empty.

## Ranked list — Track F

O27 joined the list ahead of O20 at the resume after Stages 23 and 25 (owner, 2026-11-23).
At the resume after Stages 9 and 11 (owner, 2026-11-28), O27 was redefined and left the list as
Stage 26, and O29 joined it ahead of O20. O29 left the list as Stage 28 (owner, 2026-11-30).
At the resume after Stage 28 (2026-12-01, "Yes"), the owner kept O20 at rank 1 among the
remaining items and promoted it to [Stage 41](#stage-41). The list is empty.

## Ranked list — Track G

At the resume after Stages 9 and 11 (owner, 2026-11-28), O28 joined the list and left it as
Stage 27, and O30 joined it ahead of O21. O30 left the list as Stage 29 (owner, 2026-11-30).

O21 is complete (owner, 2026-12-01). The [CPS job-change flows section](evaluation-protocol.md#cps-job-change-flows)
applies Stage 29’s descriptive-only decision to the selected Stage 11 run and its verified
replay. [Approved design](completed/evaluation-protocol-cps-job-change-flows.md)

The ranked list is empty.

## Ranked list — Track H

The order that `specs/completed/acs-wage-microdata.md` ("Roadmap placement") proposed, ranked by the
owner on 2026-11-18. O23 left the list as Stage 19 (owner, 2026-11-22), and O24 as Stage 24
(owner, 2026-11-23). The list is empty.

Track E has no Ranked list. Its one outcome is Stage 16.

## Stage-spec stamp

Each stage spec's Rollout note carries this line, and writing-plans copies it
verbatim into the stage plan's header (for a writing-plans stage, the plan
header carries it directly):

> Roadmap: specs/naics-evaluation-data-roadmap.md, Stage N — on plan
> completion, tick the stage and re-validate later stages against what shipped.

Plan 11 carries Stages 1 and 4. Stage 1 is ticked when its Exit holds. Plan 11's
completion ticks Stage 4.

## Completion

Retire this roadmap only after a conformance audit of the accumulated system. Re-run
the gap rubric over O1–O41 and O34a, with evidence for each verdict (implementing
stage and plan, `> Deviation:` notes, `specs/deferred_items.md` entries). Ranked-list
items that the owner never promoted park as deferred items. Each unmet outcome either
becomes a new stage, keeping this roadmap live, or is deferred consciously with a
written why. Then move this file to `specs/completed/`.
