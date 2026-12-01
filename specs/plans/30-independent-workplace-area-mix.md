# Independent ACS Workplace Area-Mix Judges Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: implement this plan task-by-task via subagent-driven-development (the default) or executing-plans when the owner chooses inline execution. Steps use checkboxes for tracking. This draft stops at plan review.

**Goal:** Build a fixture-tested judge for the two observed ACS workplace area-mix comparisons, with an independent admission and opening for each panel.

**Architecture:** Qualify the industry and occupation inputs independently. Share a judging function and opening workflow in `embedding-data` that run on typed synthetic inputs. Add a read-only adapter for the pinned ACS target contract after a panel's actual inputs are frozen, and require separate shared-protocol admission for each r5 opening.

**Tech Stack:** The existing `embedding-data` Python 3.14 environment, Polars and pytest from `uv.lock`, with Ruff for lint.

**Spec:** [Independent ACS workplace area-mix judge](../independent-workplace-area-mix.md) at `2adece6e4b62ed9977649396a8eec79f05700a03`. Read pinned [O20 §Read conditions for all four families][o20-read], [§Staffing pattern and workplace area mix][o20-workplace] and [§Owner review and decision homes][o20-homes], [shared protocol at the O20 review][protocol] and [Stage 28][stage28] at `03def79cda114d4a661083e91286e8a1ef7e1192`.

## Global Constraints

- Judge only `acs` / `area_mix` / `observed` / `civilian_employed:strict` / `annual-core-2023-2024` / `forward_share`, at native 2020 `work_migration_puma` in the workplace role. Keep the published denominator, omitted cells as missing, pooled ratios and `size_gate_pending`.
- Industry uses `62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48`, `acs_industry_category`, `acs-naics2022-puma2020`. Occupation uses `ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9`, `acs_occupation_category`, `acs-soc2018-puma2020`.
- Apply Stage 28 at stored precision to defined positive shares with `n_unweighted ≥ 1`, positive replicate SE and `se / value ≤ 0.30`. Each panel needs at least 904 of all 1,004 published PUMAs with a common mapped pair and at least 904 with a resolved pair.
- Compare the same unordered pairs in both arms, use all 80 matched replicates, and resolve a nonzero observed difference only when `abs(D) > 1.96 × SE(D)`. Weight resolved pairs equally within PUMA and contributing PUMAs equally. Report the contrast as candidate minus reference.
- R8.4 keeps judging and overlapping ACS evidence out of artifact or decoder training, features, curriculum, hard-negative mining, validation, and selection. Check both arms and their ancestors. AM4 excludes ITA-area-mix-trained signal across both dimensions, code views and splits. Keep embedding spaces within their own domains and versions.
- The relevant entry approved by the shared protocol owner in `specs/evaluation-protocol.md` must identify the consuming spec, exact admitting commit, panel, judge-only role, run and permitted members before the first r5 read, including discovery or mapped-coverage preflight. Freeze the arms, maps, coverage and order rules, and reporting decision first. The method pin in this plan identifies the design used for planning.
- Keep one judging-only opening per ready panel on the entire evaluated frame. Restrict detailed coverage, score results and overlapping descriptive results to the judge operator while the other panel's arm and mapping decisions remain unfrozen. If separation cannot be documented, the later panel needs new independent judging evidence.
- Report each panel separately. A coverage-passing panel supports a directional advantage only when the point contrast and all 80 replicate contrasts exceed zero. Describe the replicate range as fixed-support sensitivity without a confidence-level interpretation. The per-pair precision criterion is nominal. Describe dependence from reused categories, shared geographic and input footprints, and overlapping workers. An IID pair or PUMA bootstrap is outside the method. Publish only aggregates, cite IPUMS USA, and observe the cross-panel disclosure rule.
- Keep the pinned O20 design, shared protocol, Stage 28 eligibility code and decision, r5 bundle, other consumers, ACS wage section, O21 and production scoring outside this change. Add judge code in separate modules. Preserve the Stage 9 entries in `acs_target_inputs.SOFTWARE_FILES`, the top-level CLI, `pyproject.toml` and `uv.lock`. A later gated opening is a read-only judge operation for the exact admitted panel.

## Review Focus

- Substituting a sibling panel's approval, product, or member list stops before any r5 access, including on an attempted replay.
- Same PUMA numbers in another state, vintage or role and a one-leaf collision between distinct observed categories all leave published PUMAs and shares intact while removing the affected alternatives from common support.
- Numbered replicate rows presented out of order give the same result as sorted rows. A missing, duplicate or undefined required replicate halts that panel's opening.
- A coverage miss at either floor closes the opening without agreement scores. A separately admitted sibling can still run.
- When both preflights exist, intersections use saved typed PUMA sets, including from a valid preflight that missed a floor. The intersection step leaves finished openings unread at the source.

## Decisions

None.

---

## Plan review and checkpoints

The moved consumer spec at `2adece6e` records the owner’s repository decision and supersedes the workplace method location in pinned O20. Pinned O20 still governs roles and read conditions. In this checkout, the consumer spec owns the judge method and the shared protocol still owns admission. The brief supplied no further decisions.

### Defaults proposed for review

1. **Qualification first.** Tasks 1 and 2 start with committed receipts and independently authorized evidence. Each can conclude `waiting`, `development-ready` (sufficient evidence for an approved development comparison), or `qualified` (owner accepted the frozen inputs). Tasks 3 and 4 proceed on synthetic data under any of these dispositions. If both wait, the deliverables are the two documented qualification results and the shared fixture path. Tasks 5–8 remain conditional by panel.
2. **Judge modules in `embedding-data`.** Put the judge, opening workflow and conditional r5 reader in the existing flat `src/embedding_data/` package, with pytest fixtures in `tests/`. Reuse the Stage 9 contracts and low-level read helpers listed below. The committed contract supplies the needed ACS fields. No change to the producer interface is identified. At review, surface any need for a different producer interface, new evidence entry, additional member or new run as separate scope before advancing the affected panel.

### Panel readiness at plan review

| Panel | Known from committed evidence | Still needed before the panel can qualify |
| --- | --- | --- |
| Industry | D9 records a frozen NAICS text-only table with file SHA-256 `f4fb4f574f880c940ee8cf44c7f86615638e59f113b527d0b86973cd45ba32ff`, MiniLM encoder revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, text inputs and pooling. This is a representation lead. The approved reference uses place covariates, category effects and NAICS hierarchy interactions. Stage 28 shows 1,004/1,004 PUMAs with two screened alternatives, before mapping and order resolution. | Verified table, exact six-digit NAICS 2022 vocabulary and complete ancestor/selection lineage. An authorized comparable workplace-PUMA-by-industry development outcome and place covariates. Frozen predictor and matched reference with a finite per-key output contract. Independently documented observed category equivalents or direct keys, and exact native workplace keys, for both arms. |
| Occupation | The committed review proposes SOC definition text or content from O*NET. It distinguishes detailed SOC 2018 from the finer O*NET-SOC taxonomy. The approved reference uses place covariates, category effects and SOC hierarchy interactions. Stage 28 shows 971/1,004 PUMAs with two screened alternatives, before mapping and order resolution. | One exact artifact, source release, recipe, vocabulary, hash and complete lineage. If using O*NET, pin the taxonomy, database release, fields and independently documented O*NET-SOC to detailed SOC treatment. An authorized comparable workplace-PUMA-by-occupation development outcome and place covariates. A frozen matched predictor pair, accepted output contract, independently documented observed category equivalents or direct keys, and exact native workplace keys. |

See the [D9 provenance receipt][d9], [occupation content review][occupation-review], and [Stage 28 aggregate receipt][receipt]. Mapped and resolved coverage and the intersection are unknown. Each panel also needs a later entry approved by the shared protocol owner naming its exact admitting commit, the pinned r5 evidence and its permitted members. The pinned shared protocol contains no admitting entry for either panel.

At this review, surface any concrete source, outcome or population choice, lineage gap, mapping exception, predictor/training choice, input precision or interface choice that would change the approved method. Leave the affected route pending until the owner decides. Inspect independently documented mapping evidence against the published Stage 9 identity contract first. Verify it against the actual r5 registry only in the admitted preflight. If the required evidence cannot be assembled independently, keep the panel waiting and bring that dependency to review. The real score and mapping encodings and the exact receipt linking the approved protocol entry to the frozen arm manifests remain open by panel. The fixture types below allow coding the shared path while those decisions wait.

Record later plan-level decisions in this plan's **Decisions**. Record qualification evidence and consumer approvals per panel in [the consumer spec's decision home](../independent-workplace-area-mix.md#owner-review-and-decision-homes). A method change needs explicit owner approval of exact wording, followed by a consumer spec amendment in execution. Assignments, evidence pins, read conditions and admitting commits go in [the shared protocol](../evaluation-protocol.md) in separate owner-approved work. Qualification receipts do not confer that admission. Stage 28 continues to own eligibility. See [O20's decision homes][o20-homes].

### File map

| Path | Responsibility |
| --- | --- |
| `specs/findings/workplace-area-mix-industry-qualification.md`, `specs/findings/workplace-area-mix-occupation-qualification.md` | Independent qualification results, committed evidence links and remaining inputs. Record only material cleared for the repository. |
| `src/embedding_data/acs_workplace_area_mix.py`, `tests/test_acs_workplace_area_mix.py` | Typed in-memory screen, common support, pair construction, coverage and scoring with synthetic fixtures. |
| `src/embedding_data/acs_workplace_area_mix_opening.py`, `tests/test_acs_workplace_area_mix_opening.py` | Admission checks, restricted opening journal, guarded scoring, aggregate release and saved-set intersections. |
| `src/embedding_data/acs_workplace_area_mix_r5.py`, `tests/test_acs_workplace_area_mix_r5.py` | Conditional read-only r5 adapter and operator entry point. Exercise the adapter with generated fixture members. |

### Existing contracts and helpers

| Existing path | How this plan uses it |
| --- | --- |
| `src/embedding_data/acs_target_contract.py`, `src/embedding_data/target_contract.py` | Import `PRODUCTS`, `SCHEMA_VERSION`, `STAT_KEY_COLUMNS`, `REPLICATES`, `SUPPORT_SCHEMA`, `UNIT_SCHEMA`, `REPLICATE_SCHEMA` and `TARGET_SCHEMA`. Check both pinned product definitions against the registry. Share typed keys, ordered schemas and the numbered-replicate roster with the producer. |
| `src/embedding_data/acs_mapping_inputs.py`, `src/embedding_data/acs_mapping_io.py`, `src/embedding_data/manifest.py` | Reuse `require_detached`, `safe_path` and `sha256_file` from the new reader, after admission. Use the fixed Stage 9 run path and check the five authorized members before parsing their contents. |
| `scripts/measure_acs_headline_minimum_count.py`, `scripts/measure_acs_headline_eligibility.py` | Use the implemented pooled-support join, file-identity recheck and aggregate reconciliation as reference behavior. The Stage 28 reader authenticates and loads canonical targets, and the Stage 9 verifier uses the full producer bundle and reconstruction. The judge needs its own selected-member reader to preserve the panel’s authorized scope. |
| `tests/acs_target_fixtures.py`, `tests/acs_mapping_fixtures.py`, `src/embedding_data/target_io.py` | Reuse `minimal_target` with explicit workplace overrides, `forbid_external_access(monkeypatch)`, and `inventory` / `write_json` to generate fixture members and pins in pytest's `tmp_path`. Build only the small in-memory rows and Parquets the tests need. The whole-inventory verifier enumerates other files and is unsuitable for the judge's live reader. |

Use `uv run --offline --locked` for execution checks from this worktree. Before a commit, a full pytest run or a full-data command, run the concurrent-activity checks in [CLAUDE.md](../../CLAUDE.md). Use the repository's documented full fixture suite when the fixture or adapter implementation is ready for review.

## Stage 1. Qualify the panels independently

### Task 1. Industry qualification

- Create: `specs/findings/workplace-area-mix-industry-qualification.md`.

**Consumes** the industry lead, Stage 28 aggregates and independently permitted materials. **Produces** a dated industry disposition and an indexed inventory of reviewed evidence, omissions and owner decisions required.

- [ ] Compare the D9 receipt with any independently available artifact, frozen NAICS 2022 codebook, encoder and text inputs. Check the actual table digest if supplied, its leaf vocabulary, complete lineage of artifact and comparison arms, including pretrained ancestors and prior selection, and R8.4 and AM4. Record unknown material lineage as pending.
- [ ] Identify the actual authorized development outcome and covariate snapshots and verify industry meaning, population, period, native workplace-PUMA footprint and exclusions. Inventory direct observed industry keys or independently documented one-to-one NAICS 2022 leaf equivalents. Include source scheme, paired Census code and source token, taxonomy and map pins, and check one-arm-only coverage, overlaps and collisions. Inventory exact native workplace coverage for both arms without using r5.
- [ ] Apply the qualification checklist below. Record the disposition and remaining evidence. Commit the finding after the evidence review. Link the evidence from the consumer decision home when it qualifies.

### Task 2. Occupation qualification

- Create: `specs/findings/workplace-area-mix-occupation-qualification.md`.

**Consumes** the SOC content leads, Stage 28 aggregates and independently permitted materials. **Produces** a dated occupation disposition and an indexed inventory of reviewed evidence, omissions and owner decisions required.

- [ ] Identify an exact frozen SOC 2018 representation if available. For SOC-definition text, capture the release, fields, transformations and encoder. For O*NET, capture the exact database release, taxonomy, fields and provenance, treatment of its finer records and audited support at detailed SOC 2018 resolution. Check the actual digest if supplied, complete lineage and R8.4 and AM4. An occupation content review alone leaves the artifact pending.
- [ ] Identify the actual authorized development outcome and covariate snapshots and verify occupation meaning, population, period, native workplace-PUMA footprint and exclusions. Inventory the direct observed occupation keys or independently documented one-to-one SOC 2018 leaf equivalents. Include source scheme, paired Census code and source token, map pins, residual and special categories, one-arm-only support and collisions. Candidate lists alone cannot establish an equivalence. Inventory exact native workplace coverage for both arms without using r5.
- [ ] Apply the qualification checklist below. Record the disposition and remaining evidence. Commit the finding after the evidence review. Link the evidence from the consumer decision home when it qualifies.

**Qualification checklist for both findings.** For each material input and derived feature, record authorization, immutable source/snapshot and digest, population, dates, geographic footprint, upstream derivation and evidence of independence from judging and overlapping ACS signals. Check the development source and features, pretrained ancestors, category and geography mapping, hierarchy, validation and selection, and both arms' code/configuration/checkpoints and output contract. A different file, date or place split is insufficient. Record an evidence link or a specific missing item for each check. A `development-ready` finding states which source and methods the owner accepted for the fit and what remains to freeze. A `qualified` finding points to the owner-approved immutable manifest with both arms, exact scoring and prediction contracts and maps. For each panel, stage only its finding, run `git diff --cached --check` and check the staged finding against this checklist. Expected result is one documented disposition and no claim of measured mapped coverage.

## Stage 2. Build and verify the shared judge on fixtures

### Task 3. Screen, map, resolve and score a typed panel

- Create: `src/embedding_data/acs_workplace_area_mix.py`.
- Test: `tests/test_acs_workplace_area_mix.py`.

**Interfaces**

- `Panel` has values `industry` and `occupation` with the identities in Global Constraints. `PumaKey` holds state FIPS, area code, definition type, vintage and role. `CategoryKey` holds unit type and full observed unit ID. `CellKey` identifies the product and logical statistic, including the two typed keys and the scope in Global Constraints. Use the existing `STAT_KEY_COLUMNS` for the wire identity and `REPLICATES` for the expected numbers.
- `PanelFrame` carries the selected panel, all published PUMA keys, normalized joined target/support/registry cells, and a callable `replicates_for(keys: frozenset[CellKey]) -> Iterable[ReplicateRow]`. `ReplicateRow` carries the full key, number, value and defined status. A normalized cell carries point value, SE and method, count, denominator, status, flags and observed category registry identity.
- `FrozenInputs` carries verified place and category map entries and both arms' typed score lookups. Map entries carry expected registry identity, direct or leaf path, independent equivalence evidence and fallback reason where applicable. Score keys combine the exact native place and mapped category. Arm manifests supply the comparison precision, hierarchy and candidate-feature coverage.
- `preflight(frame: PanelFrame, frozen: FrozenInputs) -> Preflight` returns private coverage aggregates, typed mapped and resolved PUMA sets, and resolved pair keys with point and 80 replicate directions. `score(result: Preflight, frozen: FrozenInputs) -> PanelScore` returns the two PUMA-macro arm means, paired contrast, all 80 contrasts in number order, their range and positive count, the aggregate pair distribution and the directional-advantage flag. Task 4 controls when it calls `score`.

- [ ] Write the failing fixture tests. Use synthetic in-memory frames. Test the stored-precision screen at `0.30` and immediately above, count 0 versus 1, zero or absent replicate SE, absent cells and an all-screened-out published PUMA. Assert original denominators and flags survive and the all-frame count stays fixed. Test native state/type/vintage/role mismatches, supported direct special and aggregate keys, authoritative one-to-one leaves, a non-equivalent leaf collision, a candidate list without equivalence, a missing candidate feature, a one-arm-only score and nonfinite scores. Assert the common pair population, exclusions and counts by reason. A joined registry identity that contradicts a supposedly exact mapping halts the panel if it indicates malformed evidence. Legitimate noncoverage follows the frozen fallback rule.
- [ ] Add the following assertions to `test_pair_order_and_macro_score`. Give the first PUMA three resolved pairs, candidate correct on all and reference reversed on all. Give the second one resolved pair with a candidate tie and correct reference. For the second PUMA use point difference `0.125`, one same-numbered replicate difference of zero and one of `-0.125`, with all other differences unchanged. Use a common per-replicate shift where needed for positive marginal SE. Use intentionally shuffled rows. Also test exact point ties, equality at the 1.96 threshold, a verified nonzero difference with zero difference SE, and one below-threshold order. For missing, duplicate, undefined or wrong-statistic required replicates, assert panel failure. Assert a point or replicate contrast equal to zero prevents the directional claim.

```python
assert result.candidate == 0.75
assert result.reference == 0.5
assert result.contrast == 0.25
assert len(result.replicate_contrasts) == 80
assert (result.replicate_min, result.replicate_max) == (0.25, 0.75)
assert result.replicate_positive == 80
assert result.pair_count_histogram == {1: 1, 3: 1}
```

- [ ] Run `uv run --offline --locked pytest tests/test_acs_workplace_area_mix.py -q`. Expect failure on the missing judge module or behavior.
- [ ] Implement the types and functions in `src/embedding_data/acs_workplace_area_mix.py`. Screen then apply the exact native place and direct/equivalent category paths on common finite prediction support. Exclude ambiguous, aggregated, partial, special or unmatched category keys unless a verified supported direct key applies. Preserve distinct observed keys and exclude non-equivalent collisions. Form every unordered pair once in stable typed-key order. Keep counts of mapped alternatives and pairs, place/category and prediction losses by state and fallback, exact observed ties and unresolved pairs, and mapped/resolved PUMA sets.
- [ ] Match each common pair's cells on full statistic keys and replicate numbers `1…80`. Halt the panel for missing, duplicate or undefined required numbers for a Stage 28-retained cell. Compute `D = a − b`, `D_r = a_r − b_r`, and `SE(D) = sqrt((4/80) × sum_r((D_r − D)^2))`. Use stored precision and the strict resolution boundary. Apply credits 1, 0 or 0.5 to the same resolved pairs, with 0.5 to each arm on a replicate observed tie. Reuse the full-estimate support in every aligned replicate. Recompute paired contrasts with the same PUMA weights. Calculate the positive count and range and apply the strict directional rule.
- [ ] Re-run the judge test command and run `uv run --offline --locked ruff check src/embedding_data/acs_workplace_area_mix.py tests/test_acs_workplace_area_mix.py`. Expect passing tests and no Ruff findings. Stage those two paths, run `git diff --cached --check` and commit as `feat: add fixture-tested workplace pair judge`.

### Task 4. Guard the opening and retain restricted coverage records

- Create: `src/embedding_data/acs_workplace_area_mix_opening.py`.
- Test: `tests/test_acs_workplace_area_mix_opening.py`.

**Interfaces**

- `Admission` records the panel and product, shared protocol owner’s approved commit and entry, consuming spec and exact admitting commit, run, detached inventory pin and member allowlist, and the exact frozen comparison fingerprint. The fingerprint binds the arms, maps and frozen judge configuration. Its approval provenance comes from the reviewed committed entry and owner-reviewed consumer evidence. A receipt by itself cannot confer approval.
- `open_panel(admission: Admission, frozen: FrozenInputs, store: OpeningStore, load: Callable[[Admission], LoadedPanel]) -> OpeningRecord` checks the admission and the fingerprint of the actual immutable inputs before invoking `load`. `LoadedPanel` holds a `PanelFrame`, verified member names, byte counts and hashes, and a `verify_unchanged: Callable[[], None]`. Call the latter after preflight and before persisting valid coverage or scoring so lazy replicate reads stay inside the identity check. The fixture loader supplies a spy or synthetic frame. The operator entry point uses Task 6's gated adapter.
- `OpeningStore` uses an operator-designated private directory outside the repository. `OpeningRecord` carries identity and attempts, coverage disposition, restricted typed mapped and resolved PUMA sets after complete preflight, any `PanelScore`, and disclosure state. `shared_coverage(industry: OpeningRecord, occupation: OpeningRecord) -> SharedCounts | None` yields only mapped and resolved intersection counts when both preflights are valid. `publish_aggregates(store: OpeningStore, panel: Panel) -> PanelReport` checks the disclosure rules, releases only aggregate report fields and marks the opening spent on disclosure.

- [ ] Write fixture tests with loader/scorer spies. In `test_refusal_never_visits_loader`, cover an absent approval, approval for the sibling panel, a wrong consumer commit, run, allowlist or comparison pin, and refusal of a second opening, including when pins changed. Check `assert loader.call_count == 0` for each refusal. Test one admitted panel with the other waiting. In `test_both_coverage_floors_precede_agreement`, give the 1,004-PUMA fixture mapped/resolved counts of `(903, 902)`, `(904, 903)` and `(904, 904)`. Check `assert scorer.call_count == int((mapped, resolved) == (904, 904))` for each fresh opening and check the saved sets in both stopped records.
- [ ] Add tests for failure/replay with the same frozen inputs and before disclosure, rejection of changed-pin or post-disclosure replays, and concurrent claims on the same opening. Use saved sets `{p1, p2}` and `{p2, p3}` with different state or role keys among near matches. Verify the mapped intersection is 1, the resolved intersection can be 0, and no loader is called to produce those counts. Test disclosure withheld for an unfrozen sibling and only aggregate release after documented separation. Test that missing separation requires new independent evidence for that later panel.
- [ ] Run `uv run --offline --locked pytest tests/test_acs_workplace_area_mix_opening.py -q`. Expect failure on the missing opening module or behavior.
- [ ] Implement the opening journal and release functions in `src/embedding_data/acs_workplace_area_mix_opening.py`. Check panel admission before any loader visit to the data root. Claim one opening per panel on this run, exclusively and independently of comparison fingerprint, before reading. Store the frozen fingerprint and verified identities, attempt status, coverage checks, disposition and a disclosure marker atomically in the operator-only store. A valid preflight saves both typed sets before any agreement and closes without scores on a floor failure. Use the saved records for reporting only, and require the same run/frame and approved panel identities for an intersection.
- [ ] Record input or software failure and any authorized same-fingerprint replay in the same opening before disclosure. Log the software used per attempt. A changed pin or method returns to owner review. Keep detailed coverage, scores, derived material and any overlapping descriptive results from developers, selectors and approvers of the other panel while its decisions remain unfrozen. Publish only permitted aggregates with IPUMS USA attribution. Include published, screened, mapped and resolved PUMA counts, mapped alternatives, pairs, ties, unresolved orders, loss and state/fallback summaries, pair-count distribution, both arm means, contrast and replicate sensitivity where scoring was allowed. State the frozen conditional claim on its scored frame. A joint estimand or common-set score needs separate owner review.
- [ ] Run `uv run --offline --locked pytest tests/test_acs_workplace_area_mix.py tests/test_acs_workplace_area_mix_opening.py -q` and `uv run --offline --locked ruff check src/embedding_data/acs_workplace_area_mix_opening.py tests/test_acs_workplace_area_mix_opening.py`. Expect passing tests and no Ruff findings. Stage the opening module and its tests, run `git diff --cached --check` and commit as `feat: guard workplace judging openings`.

**Stage checkpoint.** Review the two qualification findings and the fixture results as software evidence. Each panel that remains pending stops at its own qualification gate. Fixture tests use synthetic inputs and run independently of both panels’ readiness. After the repository’s concurrent-activity checks, run `uv run --offline --locked pytest` and `uv run --offline --locked behave`. Expect the existing suites and both new fixture test files to pass.

## Stage 3. Freeze actual development inputs and connect the admitted interface

### Task 5. Freeze each eligible panel's matched predictor pair

Run independently for each panel whose candidate lineage, development source and mapping evidence can be approved. If an already frozen pair qualifies, verify and record it. Otherwise fit only after the owner accepts the development comparison, before any judge read. The exact development adapter, files and command are defined from the approved contracts for that panel. Tighten this task at review when that evidence exists.

- Modify once qualified: `specs/independent-workplace-area-mix.md`, **Owner review and decision homes**, and the corresponding Task 1 or 2 finding.

- [ ] Freeze the actual population, outcome and snapshots, training and validation partitions, transformations, fixed place covariates, category dictionary, audited nonterminal hierarchy levels and encoding, objective, regularization and model settings. Verify the matched reference uses category intercepts and place-by-hierarchy interactions. Fit the arms separately on the same development evidence and procedure. Give the candidate the same reference features plus place-by-frozen-code-vector interactions. Keep lineage, code/configuration, checkpoint and selection evidence for both arms.
- [ ] Freeze one finite score per supported typed `(workplace PUMA, observed category)` per arm, or an equivalent pinned inference bundle that supplies exactly those scores via the frozen maps. Record the score encoding/precision, availability, output and artifact hashes, map evidence and fallback rules. Verify one-to-one keys and common support independently of ACS. Test the frozen interface on synthetic rows for a duplicate score, a reference-only category, a wrong place role and score equality at the declared inference precision. Record the exact verification command and result in the manifest.
- [ ] Record owner acceptance and the exact consumer evidence revision for each qualified panel in the consumer spec's named home and link the corresponding qualification finding. Keep source artifacts and protected detail in their approved storage. If there is no defensible source, map, comparison or isolation record, record what remains pending and stop that panel here.

### Task 6. Read the pinned interface through the consumer adapter

Implement after at least one panel has an owner-reviewed exact frozen input contract. Add adapter coverage for the second panel when its own contract qualifies. Use synthetic Parquets and JSON until Task 7 or 8 admits the corresponding real opening.

- Create: `src/embedding_data/acs_workplace_area_mix_r5.py`.
- Test: `tests/test_acs_workplace_area_mix_r5.py`.

**Interfaces**

- `open_r5_panel(admission: Admission, data_root: Path, operator_store: Path, frozen: FrozenInputs) -> OpeningRecord` takes an explicit root and verifies the independent frozen manifest and approval record before calling Task 4's opening function. Its private loader returns a `LoadedPanel` with the verified member identities, normalized `PanelFrame` and an identity callback covering the inventory and all five members.
- Use the explicit path `derived/acs/targets/stage9_acs_targets_20261126_r5` under the designated data root. Authenticate detached `outputs.json` SHA-256 `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` before parsing it. Check the bytes and SHA-256 of all five admitted members against the authenticated inventory and these O20 pins where listed.

| Member | O20 SHA-256 |
| --- | --- |
| `report.json` | `28be9855a917167e9ef0a7b57f98ac042f3850e327f3645c3398e31a17bb588e` |
| `targets_observed.parquet` | `172dbb991f8d83c4133a218ea1e70d70864d72c0f9fc0ee99f7e69495869ba14` |
| `target_support.parquet` | `765bec4eb6033ea1d04ba1eb69b5f0483ceae349355b9fc89fba12686d28dde4` |
| `target_units.parquet` | Authenticated inventory entry |
| `replicate_estimates.parquet` | Authenticated inventory entry |

- [ ] Write failing adapter tests with generated members matching the pinned schema and separate fixture digests and expected counts. Use the existing fixture helpers and keep fixture pins and counts in the harness. In `test_changed_member_refuses_before_parse`, inject one byte change in the inventory and each member in turn. Check `assert member_parser.call_count == 0` for report and Parquet parsing for each refusal, and `assert inventory_parser.call_count == 0` for the detached-pin mismatch. Supply an unlisted member and assert the loader never accesses it. Cover missing/extra member authorization, a report-scope mismatch, duplicate/missing pooled support, wrong unit role, symlinks and a member replacement during the scan. In `test_scope_comes_from_full_product_and_measure`, add sibling, view and measure collisions, set report product `target_rows` to 4 and select two forward shares. Check `assert len(frame.cells) == 2` and that the full keys identify the approved stratum. Include shuffled replicate numbers and a wrong-stratum replicate.
- [ ] Run `uv run --offline --locked pytest tests/test_acs_workplace_area_mix_r5.py -q`. Expect failure on the missing adapter or behavior. Use the existing Polars pin and pytest configuration. Surface any concrete incompatibility at owner review before changing the frozen interface or environment.
- [ ] Implement the allowed-member loader. Use `safe_path` and ordinary-file checks on the inventory and each selected member, then `require_detached` before parsing the inventory and `sha256_file` and byte size before parsing the five members. Recheck file identity after authentication and after the scoped scans, including lazy replicate consumption, before saving preflight or scoring. Compare the authenticated ordered Parquet schemas with the existing contract constants. Read `report.json` by `products[].product.product_id` and compare the full product metadata with `PRODUCTS`. Check the product-level `target_rows` against the committed [Stage 9 product totals][roster] (322,956 industry and 553,028 occupation). Only the `forward_share` measure enters the row selection and Stage 28 reconciliation.
- [ ] Add literal `view=observed` to the selected target rows and attach product identity through the admitted report entry. Join only defined pooled support (`component_year=0`, `record_kind=cell`, `point_status=defined`) one-to-one using `STAT_KEY_COLUMNS` plus `product_id`. Validate the join in both directions and match count and estimate/SE status. Check registry joins on `(unit_type, unit)`, including source scheme, paired Census code and source token, and state, code, definition type, vintage and workplace role. An upstream residence or migration role alone cannot establish a workplace key. See the pinned [Stage 9 definitions][targets] and [column contract][columns].
- [ ] Scan only the allowed members with an explicit panel filter and a bounded read of required numbered estimates, using projection and predicate pushdown where possible. Select replicates by product, full statistic key and `replicate` with defined finite `estimate`. Keep signed replicate values and exact numbers. Initialize from every published typed workplace PUMA before screening. Reconcile the selected published/retained cell and support totals and retained-category histogram with the corresponding [Stage 28 receipt][receipt] before mapping or scoring. The full replicate table has over 1.4 billion rows. Avoid loading the full table into memory or reopening a completed panel for reconciliation.
- [ ] Run `uv run --offline --locked pytest tests/test_acs_workplace_area_mix*.py tests/test_acs_target_contract.py tests/test_target_io.py tests/test_measure_acs_headline_eligibility.py -q` and `uv run --offline --locked ruff check src/embedding_data/acs_workplace_area_mix_r5.py tests/test_acs_workplace_area_mix_r5.py`. Expect passing tests, including one complete synthetic opening and one stop before parsing, and no Ruff findings. Stage the adapter and its tests, run `git diff --cached --check` and commit as `feat: read admitted workplace judge evidence`.

## Stage 4. Open each authorized panel and report saved-set coverage

### Task 7. Industry opening

- [ ] Verify the industry finding is `qualified`. Verify the shared protocol owner’s approved industry entry in `specs/evaluation-protocol.md` names the exact consumer spec and admitting commit, product, judge-only scope, pinned run and all five permitted members. Confirm frozen hashes, rules, operator and separation controls. If anything is pending, record industry as waiting without locating or reading r5.
- [ ] After the repository’s concurrent-activity checks, invoke `open_r5_panel` for industry with the owner-approved inputs and explicit root. Check the restricted result records one industry opening and verified member identities. Reconcile `161,478` published shares, `22,207` screened shares, published/retained support `1,974,424 / 1,381,269`, and `1,004 / 1,004` published PUMAs with at least two screened categories before mapping. Both actual mapped and resolved counts must reach 904 for a score. Save sets and disposition in the restricted record.

### Task 8. Occupation opening

- [ ] Verify the occupation finding is `qualified`. Verify the shared protocol owner’s approved occupation entry in `specs/evaluation-protocol.md` names the exact consumer spec and admitting commit, product, judge-only scope, pinned run and all five permitted members. Confirm frozen hashes, rules, operator and separation controls. If anything is pending, record occupation as waiting without locating or reading r5.
- [ ] After the repository’s concurrent-activity checks, invoke `open_r5_panel` for occupation with the owner-approved inputs and explicit root. Check the restricted result records one occupation opening and verified member identities. Reconcile `276,514` published shares, `24,999` screened shares, published/retained support `1,974,424 / 1,067,871`, and `971 / 1,004` published PUMAs with at least two screened categories before mapping. Both actual mapped and resolved counts must reach 904 for a score. Save sets and disposition in the restricted record.

### Task 9. Close out and report when disclosure permits

- [ ] After either valid preflight yields an opening record, verify its published, screened, mapped and resolved coverage and disposition. Release authorized per-panel aggregates through `publish_aggregates` under documented cross-panel separation. If separation cannot be documented, record that the later panel requires new independent judging evidence and keep its r5 route closed. A floor miss has coverage and disposition without agreement scores. A pre-disclosure failure can use the logged same-input replay path. Verify the opening is spent upon disclosure.
- [ ] If both panels have valid saved preflights, call `shared_coverage` on their restricted records. Verify both mapped and resolved counts are exact typed intersections and no larger than the corresponding smaller panel set. Report the counts under the disclosure rules from those records. If one panel has yet to reach preflight, leave shared coverage pending. Keep any joint inference or common-set comparison for a separately approved design.

[o20-read]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#read-conditions-for-all-four-families
[o20-workplace]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#staffing-pattern-and-workplace-area-mix
[o20-homes]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#owner-review-and-decision-homes
[protocol]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol.md
[stage28]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage
[receipt]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/findings/stage-28-acs-headline-eligibility-result.json
[targets]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/acs-targets.md#outputs-identities-and-publication
[roster]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/naics-evaluation-data-stage-9-findings.md#L451-L480
[columns]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/src/embedding_data/acs_target_contract.py
[d9]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/reference-configuration.md
[occupation-review]: https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/occupation/occupational-relatedness-review-chatgpt.md
