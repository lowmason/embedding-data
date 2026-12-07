# Development history

## 12-ita-naics-minimum-counts — 2026-11-17
Plan: specs/plans/completed/12-ita-naics-minimum-counts.md · Spec: specs/completed/ita-naics-minimum-counts.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 3

Differences from the design:
- Ruling (Task 1): (unclear) Task 1 merged band low starts at the raw band index (1) even when leading raw bands are empty — plan test test_band_rate_and_wilson pins low=1 and spec line 183 'A merged band starts at its lowest count' reads either way — if wrong, only a band label changes when counts 1..k are empty, which real ITA data (many count-1 cells) will not produce. Owner kept it at the gate, 2026-11-17.
- Ruling (Task 4): Task 4 check_co_ownership refuses a targets table with a repeated cell (stricter than 'set') — fail-closed, and published targets are unique under the targets-v1 contract — if wrong, a real run refuses with exit 2 and OC3 stops for the owner, no wrong number is published.
- Ruling (Task 5): Task 5 check_area_mix treats a missing partition_by_year year as eligible 0 and takes the last of duplicate entries — the frozen _report builds entries by group_by (no duplicates), and a missing year with eligible rows still refuses because the recount is nonzero — if wrong, only a year with zero eligible rows and no entry passes, which changes no count.
- Ruling (Task 7): argparse usage errors exit 2 with empty stdout, same code as a refusal — the Task 8 command line is fixed and empty stdout distinguishes the two — if wrong, a typo in the command reads as a refusal and stops for the owner, never as a result.
- Deviation: the text-pair gate counts `n_headline_records`, not the Stage 3 Exit's `n_records`. Source: plan, header.
- Deviation (Task 8): one unrelated Hypothesis deadline flake in the full pytest run; the file passed alone. Source: plan, Task 8.
- Deviation (Task 9): the owner approved two extra docs fixes, so `README.md` also changes. Source: plan, Task 9.
- Decision D1 (spec amendment): a text pair is testable only when a linked eligible successor belongs to the same pair. Source: plan, `## Decisions`.

## 11-ita-establishment-targets — 2026-11-18
Plan: specs/plans/completed/11-ita-establishment-targets.md · Spec: specs/completed/ita-establishment-targets.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 4

Differences from the design:
- Ruling: keyed_records requires exactly CANONICAL_SCHEMA and text_keys exactly INDEX_SCHEMA, and text_keys also refuses a null vintage — the brief implies the schemas; Task 8 passes frames straight from the pinned bundle and Task 2's parser, so no caller supplies others — cost if wrong: a stricter refusal surfaces as a fixed ValueError in Task 8; whole-branch review re-checks.
- Ruling: paths follow the candidate/scalar reading — spec "`naics_2022_paths.parquet`: the exact Stage 4 `code_paths` rows for every node that any pair-code row references, as a candidate or as a scalar node." decides it; "Unresolved rows reference no path." is read as rows whose candidate list is empty (the plan test says an unresolved row with empty candidates yields none), because Stage 4 retains unknown-vintage candidate lists on purpose (CLAUDE.md: unknown-vintage unions retain uncertainty; candidate lists retain every official possibility) and the validator requires referenced node set == path set, so the flag reading would leave candidate node IDs dangling — cost if wrong: if the owner reads the sentence by flag, unknown-vintage candidate paths must be dropped from naics_2022_paths and from the referenced set (small change in _referenced plus the new pinning test).
- Ruling: n_employers_partial counts only same-ein_key, unpadded, industry_ineligible records — spec sentence "An EIN that filed ineligible records (crosswalked, ambiguous, unresolved or otherwise not native 2022) in the same year as its eligible records may own industries that the target cannot see." decides that "ineligible" means industry-ineligible; padded and unusable-EIN records carry no usable EIN identity — cost if wrong: partial counts would rise by EINs with padded siblings (a sensitivity concern only).
- Ruling: verify_bundle also requires outputs.json records to equal target_io.inventory(FILES) (rows and schema present) — spec :619 says outputs.json holds rows and schema and verify_inventory alone accepts an inventory without them; the extra check is stricter than the brief — cost if wrong: a bundle with an inventory lacking rows/schema is refused by verify though the brief would pass it; Task 9/11 builds always write the full inventory.
- Ruling (Task 10): Task 10 Step 5 full-suite checkpoint runs behave, then the project's documented full parallel hook (`pre-commit run coverage-check-full --hook-stage pre-push --all-files`, the same suite the pre-push hook runs, xdist overlay) instead of serial `uv run --locked pytest` — the serial run is far longer and the push hook will run this exact command anyway — cost if wrong: none for coverage of tests, since the selection is the whole suite; only the coverage-threshold side check is added.
- Ruling (final review): final review Declined 1 (the build and verify use system-temp directories for check_source and records.parquet, while README:381 says "a build writes nothing outside its own run") — the plan's Task 3 step 7 requires tempfile.TemporaryDirectory and the files are outside the data root that Stage 9 watches, so the code stays and the README sentence is narrowed to the data root — cost if wrong: a few hundred MB of system temp per build.
- Deviation (Task 2): the index workbook fixture helper `write_index_workbook` rewrites the sheet XML with `xml:space="preserve"`. Source: plan, Task 2.
- Deviation (Task 2): the final review's fix commit `5426170` narrowed `acquire-references` stdout to one JSON line. Source: plan, Task 2.
- Deviation (Task 3): the module adds one public helper, `merge_citations`, beyond the plan. Source: plan, Task 3.
- Deviation (Task 10): behave plus the parallel `coverage-check-full` hook replaced the serial `pytest`. Source: plan, Task 10.
- Deviation (Task 11, Steps 1, 3, 4, 6 (first run), 7, 8, 8a): Stage 1 ran these steps under D5 and D6. Step 2 was Gate 1 on 2026-11-16, before Stage 1. Source: plan, Task 11.
- Deviation (Task 11, Steps 4a, 4b, 6a, 9a, 11, 12): added for Stage 4. Stage 4 also ran Step 5 (the replay build) and Step 6's replay `verify` and `compare-runs`. Source: plan, Task 11.
- Decision D2 (spec amendment): the 25 `******` cross-reference rows in each index file stay as a counted class with the delivered code. Source: plan, `## Decisions`.
- Decision D8 (spec amendment): `n_multi_industry_employers` counts EINs with `a` and at least one other industry in the same year. Source: plan, `## Decisions`.
- Decision D9 (spec amendment): `later_row` is the confirmed successor for confirmed rows and null for `conflict`, and an ambiguous later ID sets only `reason_later_id_ambiguous`. Source: plan, `## Decisions`.
- Decision D10 (spec amendment): only a pair-code row with an empty candidate list references no path. Source: plan, `## Decisions`.

## 14-acs-wage-microdata — 2026-11-19
Plan: specs/plans/completed/14-acs-wage-microdata.md · Spec: specs/completed/acs-wage-microdata.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 17

Differences from the design:
- Ruling: (unclear) industry_node_level is the level of the common (join) node's ID, as plan test specs/plans/14-acs-wage-microdata.md:283-286 and check_nodes (plan:413-414) pin it — spec :234-235 says "the level part of the same ID", which follows the delivered-code bullet, but the Columns table (spec :212) puts industry_node_level next to industry_node_code, and no sentence decides — keep the plan's reading; Tasks 2, 4 and 7 use the common node's level; Task 10 README and the finding state it — if wrong, a panel reading industry_node_level sees the join node's level, not the delivered code's level, and the fix is a documentation line plus a one-column change before the first production build.
- Ruling, contradicts spec (Task 1): RULES['industry_node_level'] in acs_wage_rules.py:134 follows the same reading as the node-level ruling above (the level of industry_canonical_common_node_id, e.g. national_industry), so its wording may depart from spec :234; the plan says RULES is copied from the spec, and this ruling covers that departure — if wrong, inputs.json carries a sentence that disagrees with the spec's bullet; fix is wording only.
- Ruling: Task 7 concern 1 — mismatches carries three fixed non-column keys (funnel, unknown_node, delivered_node_chain) for brief steps 6 and 7, which name no output place; a wrong schema or row sequence is a refusal with a fixed reason (as the brief's missing/extra-row test expects); extra safe-ID checks and a catch-all 'reconciliation failed' are stricter than the Stage 10 model and print fixed text — keep; if wrong, Task 9 reads an empty `mismatches` as 'equal' either way.
- Ruling: Task 8 concern 1 — preservation refusals print {check, reason, status: refused} and exit 1 (like Task 7 reconcile); the brief fixes only 0 for preserved and 1 for changed, and spec :277's exit 2 belongs to the Typer command group, not this script — keep exit 1; if wrong, a script refusal exits 1 where the group would exit 2.
- Ruling: Task 8 Important 1 reverses my concern-2 ruling above — `freeze` records every regular file except raw/manifest.jsonl (no tree exclusions), and `preservation` leaves free only the named runs (minus runs frozen) and its own control directory — deciding sentence, plan Global Constraints "Stage 17's own preservation window (D2)": "no file appears outside the two runs and the control directory"; the plan's Task 8 text (plan :1026-1028, :1036-1039) excludes both stage trees, which leaves a byte change in a run present at the freeze, a file added in another control directory, and a stray file under wage-microdata-controls/ reported as preserved; contradicts the plan's Task 8 mechanism text (plan markup at completion must update :1026-1028 and :1036-1039), not the spec; if wrong, a retry freeze records an earlier attempt's runs and a stricter tool can report `changed` where the plan's would not (a leftover r1 `.part` already reports `added` either way).
- Ruling: (unclear) Step 10 data-file check — the literal plan command prints 24 pre-existing Stage 8 fixture paths; spec :363 says only "git ls-files lists no data file" and no sentence says whether committed test fixtures count as data files — I record the literal result and the finer facts (none under data/, none added by this stage) in the finding and do not claim "no output"; it is the owner's question whether the check should exclude tests/fixtures/ — if wrong, item 8's first half reads as met on the finer facts while the literal command still prints 24 lines, which Stage 8 or an earlier plan's fixtures caused.
- Gate answer (owner, 2026-11-19): both `(unclear)` rulings above stand. `industry_node_level` stays the level of the join node. Spec item 8 is met on the reading "no file from `data/` and none added by this stage".
- Deviation (Task 8): the plan test `test_preserved_after_a_fixture_build` takes a new fixture `frozen` in place of `chain`, so that it has a freeze to compare with. No plan test was loosened. Source: plan, Task 8.
- Deviation (Task 8): `freeze` records every regular file except the manifest, and `preservation` frees only the named new runs and its own control directory, which supersedes the plan text that excluded both stage trees. Source: plan, Task 8.
- Deviation (Task 9): `main` was merged before Step 1 (merge commit `a800dd5`, documentation only), not in Task 10. Source: plan, Task 9.
- Deviation (Task 9): the literal `git ls-files` line printed 24 Stage 8 fixture paths, and the owner ruled that item 8 reads "no file from `data/` and none added by this stage". Source: plan, Task 9.
- Decision D9 (spec amendment): the exact wording of amendments 2 to 4 in Task 10, plus a README section and a Stage 17 paragraph in `CLAUDE.md`. Source: plan, `## Decisions`.

## 13-tri-parent-links — 2026-11-21
Plan: specs/plans/completed/13-tri-parent-links.md · Spec: specs/completed/tri-parent-links.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 5

Differences from the design:
- Ruling (Task 5): use pl.scan_csv(..., empty_string_is_null=False) instead of the brief missing_utf8_is_empty_string=True — the locked Polars 2.0.0 has no such keyword (TypeError) and the replacement gives the same empty strings, no nulls (mutant 21 pins it) — if wrong: blank cells would read null, which a test catches.
- Ruling (Task 5): the added cell-count check in the csv.reader pass raises ValueError(row count differs) for a ragged or blank-line record (no fourth message) — Polars 2.0 pads a short row and raises ComputeError on a long one, so the brief row-count rule cannot see ragged rows otherwise — if wrong: a ragged file would fail with a different message; no data loss.
- Ruling (Task 7): the dropped .unique() in _presence stays — measured sum F^2 is below 0.72 million rows per year per variant (about 5 million pair rows over three years and three variants), so the self-join is no memory risk — if wrong: Task 13 memory is higher than measured; restore .unique() after the select in _presence, output unchanged.
- Ruling (Task 7, unclear, settled at the gate): partial owners keep every _membership_keys entry for all four partial reasons (the plan rule, plan line 909), and the test at tests/test_tri_parent_link_targets.py:316 stays — spec 471-472 says "An excluded facility-year belongs to the owner key it would have had: its one standardized parent name, else `facility:<TRIFD>`." and names only parent_conflict as belonging to each named parent, so no sentence decides a naics_* row that names several parents; the marginal-table definition (owners that "also had a facility-year excluded as naics_missing, naics_conflict, naics_not_2022 or parent_conflict") fits the broad reading, and the count is diagnostic: no target value or label depends on it — if wrong: n_owners_partial and report.partial_owners count somewhat more owners than the literal spec reading. The owner chose to clarify spec line 472 to this reading at the gate (2026-11-21), and the build and the real run stay as they are.
- Ruling (Task 8): parent_report counts facilities per parent exactly (distinct TRIFDs over the eligible parent facility-years, all years), so it takes the facility-year frame as a second argument: parent_report(table, frame) — spec line 587 asks for "the distributions of facilities and industries per parent" and the O8 table has no TRIFDs, so the table-only signature gives an inflated figure under a key that claims distinct facilities; the spec governs the plan — if wrong: Task 9 and the README must call parent_report(table, frame); no data risk.
- Ruling (Task 12): decode each line as UTF-8 and only the rejected bytes as Windows-1252 — spec 267-268 says the build uses decode_line unchanged, whose contract is that; the five undefined bytes stay a refusal — if wrong: a reconciler refusal on a real file at Task 13.
- Ruling (Task 12): a facility-year excluded for any of the four partial reasons belongs to each parent name it lists, else facility:<TRIFD> — quote of spec 471-472: "An excluded facility-year belongs to the owner key it would have had" and "a parent_conflict facility-year belongs to each of its named parents"; the reason order only classifies it, same as the Task 7 (unclear) ruling — if wrong: n_owners_partial, a diagnostic that never inflates a target.
- Deviation (Task 4): `acquire` refused, because EPA's endpoint sends no `Content-Length`, so the owner downloaded the three files in a browser and `import-file` recorded them, under EPA's own name `{year}_us.csv` (owner, 2026-11-19). Source: plan, Task 4.
- Deviation (Task 6): the first build left `UM` out of the territory set, against Settled Default 13. The final review found it, and commit `786ebcc` added it before the full-data run. Source: plan, Task 6.
- Deviation (Task 13): the Task 4 manifest baseline copy was gone, so check 1 hashed the first 1,549,274 manifest bytes against the SHA-256 that the ledger recorded. Source: plan, Task 13.
- Decision D1 (spec amendment): acquisition and the preflight run before the reader and V12, so that V12 uses the header layout that E7 records. Source: plan, `## Decisions`.

## 15-usaspending-vendor-links — 2026-11-22
Plan: specs/plans/completed/15-usaspending-vendor-links.md · Spec: specs/completed/usaspending-vendor-links.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 14

Differences from the design:
- Ruling, contradicts spec (Task 9): the tests that assert ValueError(wrong field count) for an extract line (test_vendor_link_readers short_line and long_line cases, test_preflight_usaspending_sam wrong field count cases) change to skip-and-count — owner decision 2026-11-19 "Skip and count them" overrides spec line 392 "A changed layout version or a row with the wrong field count fails the build." for the field-count rule — none if wrong
- Ruling: strict csv parsing now rejects non-standard quoting that the default reader accepted (a space after a closing quote, unescaped inner quotes) — fail closed is the spec rule for a changed or malformed file — if the real FY2024-2026 files carry such quoting the build raises malformed subaward CSV and the owner decides at Task 9 (preflight shows it)
- Ruling: REPLACES the (unclear) trigger ruling — trigger gains by_fiscal_year (pooled keys unchanged) — Default 14 and spec:747 both say by fiscal year and one added key satisfies both while Task 8 still reads trigger.share — Task 14 reconciler must not compare the whole trigger dict as a literal 3-key dict
- Ruling, contradicts spec: spec line 392 stays unamended until Task 16 Step 6 (owner decision 2026-11-19 recorded in the ledger)
- Ruling, contradicts spec: compare_runs skips inputs.json entirely — owner decision D3 (plan line 222, 2026-11-18) "Skip inputs.json" binds; spec line 709 says "omitting run ID and time" and Task 16 records D3 in the spec amendment list — a later reader of the spec alone expects inputs.json compared minus run ID and time
- Ruling, contradicts spec: spec 795-797 says a malformed code in a firm's other codes is "only counted", but vendor_link_pairs.firms drops such an entry with no count — kept — measured on the real extract by a read-only throwaway script (registered position 35 only, counts and shapes only): 3,181,441 code-string entries, every entry has six digits, 0 entries with a digit run other than six, 1,225,609 entries (38.5%) carry no flag letter (layout says a Y, N or E flag follows each code; the build ignores the flag) — a malformed other code on a later extract would be dropped without a count, no failure and no wrong target
- Ruling, contradicts spec: no build test for a wrong-field-count extract line — owner decision 2026-11-19 skip-and-count; spec 774-777 still lists "a wrong field count" and Task 16 amends it — none
- Ruling: V12 gets extra cases beyond the spec minimum (own fiscal year differs from file year, blank and unparsable last-update date per D2, EVS source D&B, agreeing rows and blank-plus-nonblank rows for one UEI, padded and lowercase UEI, equal malformed and equal blank parents) — spec 812-824 says "at least", these are the real-data paths (D2 alone covers about 13% of real firms) and Task 14 reconciler is written independently and needs a bundle that exercises them, V12 being the only full-chain fixture — one more fixture round; if skipped a reconciler bug on these paths would first show on the real run at Task 15
- Ruling: firms.code_not_in_string counts only firms whose status is naics_not_2022 or eligible, and checks the one primary code against the union of the code strings of all the firm's extract rows — spec 478-499 "Steps 3-5 cover every UEI on a usable report that is in the extract and is not a dnb_era_record" and spec 521-523 "The report counts firms whose primary code is missing from their own code string" — a dnb_era_record, naics_missing or naics_conflict firm has no read primary code, and the spec reads one code string for one firm; the implementer's any-status, per-row reading would differ from the build on 6,457 real D&B-era firms and fail Task 15 for a reason that is no build defect — if wrong, a handful of multi-row UEIs differ in count and Task 15 shows it
- Ruling: a code-string item holds a code when it is six digits followed by zero or more ASCII letters (flags optional) — spec 521-523 "its other codes, with any small-business flags" and the real-extract measurement above (3,181,441 entries, 1,225,609 (38.5%) carry no flag letter, none has a digit run other than six); the layout sentence "plus a Y, N or E flag" (findings:167) is a layout note and the real file departs from it — the strict reading would count the primary code as missing for every firm whose own item has no flag, making Task 15 unequal on a correct bundle — if wrong, a pathological item shape shows as a small count difference in Task 15
- Ruling, contradicts spec: the reconciler reads extract lines at LF and removes one CR directly before the LF (a CRLF file reads the same, a CR elsewhere stays in the field) — measured on the real extract: 905,713 LF bytes, 0 CRLF, 0 CR, so the layout note "Line terminator: \r\n" (findings:150, :268) does not hold for the delivered file; the build already reads this way (vendor_link_readers._framed) — the CRLF-only reading made the reconciler refuse the real file at the EOF framing check; if wrong, none: a file with an embedded bare LF in a field splits one record in the build and the reconciler alike
- Ruling: build and reconciler keep different code-string grammars (build: any six-digit run; reconciler: an item of six digits plus optional ASCII letters) — spec 521-523 says the code string is parsed for diagnostics only, the real extract has 0 digit runs other than six and the reconciler is equal on firms.code_not_in_string (0 = 0), and a future item such as X541511Y would show as an unequal count that the owner reads as a finding, not as a silent pass — changing either side breaks the independence of the check or invalidates the run for a count that is 0 — a code string with letters around the code would give a count difference on a later extract
- Ruling: add A~E to REGISTRATION_STATUSES — the brief set the domain to A, E, empty, but the findings record the measured real extract with one A~E row, so the closed domain would stop the preflight on the data it serves; A~E is a delivered code, not row text — if wrong, the preflight prints one fixed 3-character delivered code, or a drifted layout that happens to hold the text A~E at that position passes.
- Deviation (Task 1): the owner waived the live USAspending page read, so E6 stayed open until the owner closed it on 2026-11-19, before any download. Source: plan, Task 1.
- Deviation (Task 9): the browser path gave a ZIP around the extract ZIP, so the inner ZIP was imported and the member pattern was fitted to the real hex-suffixed name. Source: plan, Task 9.
- Deviation (Task 14): the reconciler reads the extract at LF and drops one CR, not at CRLF only, because the delivered extract has LF line ends (owner, 2026-11-22). Source: plan, Task 14.
- Deviation (Task 15): the build ran twice. Run `r1` is superseded by `stage14_vendor_links_20261122_r2` (pin `248943dc…`, commit `1eddb3e`), because the wrapped-ZIP fix changed the hashed `sam_raw.py`. Source: plan, Task 15.
- Deviation (Task 16): the findings file records the measured cost of D2 (6,403 firms), which the owner kept. Source: plan, Task 16.
- Deviation (Task 16): the final review led to a fix wave (a wrapped-ZIP check and closed preflight domains) before the protocol ran. Source: plan, Task 16.
- Decision D1 (spec amendment): Run the document checks, acquisition and the data checks (Tasks 1 and 9) before the targets, the bundle and V12, so that V12 uses the header layout that E4 records. The first build stays after V12. This amends the stage spec's Rollout bullet ("Approve"). Source: plan, `## Decisions`.
- Gate answer (owner, 2026-11-22): the key order of `SAM_API_KEY`, skip-and-count and both code-string readings stand as built. The untested live `acquire-sam-extract` request is deferred.
- Deferred: 3 items. Source: specs/deferred_items.md, § 15-usaspending-vendor-links.

## 16-usaspending-vendor-links — 2026-11-22
Plan: specs/plans/completed/16-usaspending-vendor-links.md · Spec: specs/completed/usaspending-vendor-links.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 20

Differences from the design:
- Ruling: no sdd-workspace/task-start/task-done/mutant-run scripts and no TDD or mutants — the plan has no code changes (Architecture) and its Clean tree constraint keeps every artifact out of W — if wrong, the ledger lacks script-made lines only; each task line reads mutants: none: no code.
- Ruling (final review): dispatched one read-only code-reviewer on commit 9633790, though the plan's Process line says no subagent is dispatched — that line covers the tasks (each an owner gate or a command), and executing-plans makes one whole-branch review the floor; transcription errors in the finding are this branch's main risk — if wrong, one extra read-only agent ran.
- Deviation (Task 1): `origin/main` was `3d0c63d` (the merge of PR 45, after this plan merged), so `W` and `REPLAY_COMMIT` are `3d0c63d`. Step 2 showed none of the 26 files changed. The ledger stayed in `E`, not in `W/.sdd/`, because `.sdd/` is not gitignored and would make the replay record `dirty: true`. Source: plan, Task 1.
- Deviation (Task 3): another session's pre-commit hook (7 pytest-xdist workers on temporary data directories) was on the host. It is not an acquisition or a build, and the owner said "don't wait, start the build now". The finding marks every Stage 20 wall time as loaded. Source: plan, Task 3.
- Deviation (Task 5): the merge of `origin/main` was a no-op. The final review found three claims in the finding that went past the evidence, and commit `91e3380` scoped them. It changes no value. Source: plan, Task 5.
- Decision D1: Approve plan 16 as committed at `0b30760`, with the five Settled Defaults unchanged ("Approve plan 16"). Source: plan, `## Decisions`.
- Owner gate (2026-11-22): "Go, window closed" for the replay build, then "don't wait, start the build now".
- Deferred: 1 item. Source: specs/deferred_items.md, § 16-usaspending-vendor-links.

## 18-tri-parent-links — 2026-11-22
Plan: specs/plans/completed/18-tri-parent-links.md · Spec: specs/completed/tri-parent-links.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 18

Differences from the design:
- Ruling: ledger at E/progress.md, not <repo>/.sdd/ — plan Global Constraints "Clean tree" puts the ledger in E and says .sdd/ is not gitignored — if wrong, W records dirty:true
- Ruling: test-driven-development loaded but not applicable — the plan changes no code; the Expected lines of each command are the gates — none
- Ruling: finding cites spec lines 474-479 for the settled partial-owner reading (plan says 472-480) — the owner-marked text is lines 474-479; 472-473 and 480 are neighbouring sentences — none
- Ruling (final review): dispatched one read-only code-reviewer (opus) and, with the owner's approval, one Codex run on fd43236..1db894f although the plan's Process line says no subagent is dispatched for a task — that line covers the tasks (each an owner gate or a command), and executing-plans makes one whole-branch review the floor; it found a claim past the evidence — if wrong, review tokens only; the reviewers were read-only
- Deviation (Task 2): the first `pgrep` list (another session's pre-commit hook) reached the owner late, at the Task 3 gate, after the `verify` had run. Source: plan, Task 2.
- Deviation (Task 3): the same hook was on the host at the gate. The owner chose "Go now (loaded)", so the build started without waiting. Source: plan, Task 3.
- Deviation (Task 5): `origin/main` (`fd43236`, one docs file) went in by fast-forward. The final review found load claims in the finding that went past the saved `pgrep` lists, and commit `f34a1af` reworded them. It changes no value. Source: plan, Task 5.
- Owner gates (2026-11-22): "Go now (loaded)" with the host check confirmed, for the replay build. "Run Codex", for the second review.
- Deferred: 2 items. Source: specs/deferred_items.md, § 18-tri-parent-links.

## 19-usaspending-minimum-counts — 2026-11-23
Plan: specs/plans/completed/19-usaspending-minimum-counts.md · Spec: specs/completed/usaspending-minimum-counts.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 21

Differences from the design:
- Deviation: the measurement reads the pair, support and target Parquets of the run, not only `report.json` as the roadmap's Consumes line says (owner, D1, 2026-11-22). Source: plan, header.
- Deviation: the decision gives two minimums (`supplier_share` 4, `buyer_share` 3), where the roadmap's Exit names one. Source: plan, header.
- Deviation (Task 1): a review fix round added mutants 31 to 33 and one test in a second commit `ce029e0`. Source: plan, Task 1.
- Deviation (Task 5): the full suite ran through the xdist overlay, not a bare `pytest`, because a serial run takes hours. Source: plan, Task 5.
- Deviation (Task 6): the deliverable map's Status cell keeps the Stage 20 text and adds the Stage 21 sentence, because `origin/main` had rewritten it. Source: plan, Task 6.
- Deviation (Task 6): a merge of `origin/main` (`bde4be0`) and a hand fix that states the measured leniency (`9fa10c0`) are extra commits. Source: plan, Task 6.
- Owner gate (2026-11-23): "Run Codex (Recommended)", for the second seat of the final review.
- Deferred: 1 item. Source: specs/deferred_items.md, § 19-usaspending-minimum-counts.

## 17-acs-wage-minimum-earners — 2026-11-23
Plan: specs/plans/completed/17-acs-wage-minimum-earners.md · Spec: specs/completed/acs-wage-minimum-earners.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 19

Differences from the design:
- Ruling: key check exempts the three UNDEFINED reason names (constant_wage contains wage) - spec :153 fixes the reason names and the plan shape :417 needs them as output keys - the intent (no mean wage or person value) still holds for every other key - none.
- Ruling: chain fixture wraps prepare_wage_delivery to make REPWTP37 an integer - the unchanged fixture delivers the text -2.5, which converts to Float64 and fails the column contract (spec :114 Int64) - the contract and Task 2 check 6 stay strict - Task 4 must read the real Parquet schema footer (names and dtypes only, no rows) before the first real run; a Float64 replicate column is an OC3 stop for the owner. Task 3 review must confirm the wrap changes nothing the test claims.
- Ruling (replaces the schema pre-check in the Task 3 chain-fixture ruling): Task 4 reads nothing of the real run beyond the plan step 3 hashes - plan step 3 says read nothing else of the run, and the script own check 6 already refuses a Float64 replicate column with a fixed reason - a Float64 column costs one refused run that goes to the owner under OC3, it cannot be fixed toward the written rule - none.
- Deviation: the measurement also reads `acs_wage_persons.parquet`, which the roadmap's Consumes line (`:248`) and O23 cost cell (`:71`) do not name. The Exit still holds (owner, D1, 2026-11-22). Source: plan, header.
- Deviation (Task 3): the chain fixture makes `REPWTP37` an integer, and the output-key test exempts the three reason names. See the two Rulings above. Source: plan, Task 3.
- Deviation (Task 3): the catch-all in `main` also catches `pl.exceptions.PanicException`, a `BaseException`, so a Polars panic cannot exit 1. Source: plan, Task 3.
- Deviation (Task 4): the full pytest run used the repo's xdist overlay, not a serial run. Source: plan, Task 4.
- Deviation (Task 5): the record has an unnumbered "Terms used in this record" list and states that the bands at 1, 50 and 100 merged into one band. Source: plan, Task 5.
- Owner gates: "Run Codex" for the final review (2026-11-22). At the finish (2026-11-23): "Push and open a PR", "Merge main in, resolve" for the conflicts in `specs/deferred_items.md`, `specs/deliverable-map.md` and `specs/history.md`, and "Wait for my approval". The PR opens with Auto-fix on and auto-merge off, and the owner approves it before it merges.
- Deferred: 1 item. Source: specs/deferred_items.md, § 17-acs-wage-minimum-earners.

## 20-tri-minimum-counts — 2026-11-23
Plan: specs/plans/completed/20-tri-minimum-counts.md · Spec: specs/completed/tri-minimum-counts.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 22

Differences from the design:
- Ruling: Pre-data reviewer declined: the JSON holds keys beyond the spec's output list (top-level complete, a recurring_cells total per year pair, published.dnb_rows and published.federal_rows) — the spec's list already names recurring cells per band and the kept rows among the rows with each sensitivity label (those row totals are the denominators), complete mirrors the exit code, the owner-approved plan fixes the Task 4 key set, and none holds an identifier — costs nothing: extra counts only.
- Deviation: the measurement reads the facility-year, support and target Parquets of the run, besides `report.json` as the roadmap's Consumes line says, and it recomputes per-year owner counts (owner, D1, 2026-11-22). Source: plan, header.
- Deviation (Task 1): a review fix round added one test and one mutant for untestable cells in the downward-merge threshold, in commit `92cec82`. Source: plan, Task 1.
- Deviation (Task 3): a review fix round added a test for a TRIFD that is eligible in one year and excluded in another, 14 mutants and an `Unreachable:` line, in commit `1674f16`. Source: plan, Task 3.
- Deviation (Task 4): `main` also catches a Polars panic (a `BaseException`) and prints only the reason with exit code 2, where it had leaked the message with exit code 1. The fix is the rule commit `b282dd7`. Source: plan, Task 4.
- Deviation (Task 5): the full suite ran through the xdist overlay, not a bare `pytest`, because a serial run takes close to an hour. Source: plan, Task 5.
- Deviation (Task 5): `$OUT` was written out as a literal path, because the worktree's shell guard refuses `$(git rev-parse ...)`. Source: plan, Task 5.
- Deviation (Task 6): a merge commit `31a90b0` of `origin/main` came before Step 2. The Stage 19 branch holds unmerged edits to the same shared files, so its later merge needs a manual join. Source: plan, Task 6.
- Deviation (Task 7): its steps stay unticked, because they run after the protocol. Source: plan, Task 7.
- Owner gate (2026-11-23): "Run Codex (Recommended)", for the second seat of the final review.
- Deferred: 2 items. Source: specs/deferred_items.md, § 20-tri-minimum-counts.

## 23-cps-job-change-flows — 2026-11-24
Plan: specs/plans/completed/23-cps-job-change-flows.md · Spec: specs/completed/cps-job-change-flows.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 11

Differences from the design:
- Ruling: network/DNS failures in acquire reported as ValueError('refused: <kinds>') — Task 12 CLI owns the validation/network reason split — cost if wrong: failure line says validation for a network fault. Superseded (final review, fix wave F1): a transport error now stops the acquisition and prints `network`.
- Ruling: crash between final.mkdir() and end of _publish leaves broken final needing a fresh reference ID — matches ipums_references lifecycle the brief says to copy — cost if wrong: one wasted reference ID.
- Ruling: Task 3 used tests/cps_flow_fixtures.write_workbook instead of code_fixtures.write_xlsx — write_xlsx drops cell padding so padding tests would be vacuous — cost if wrong: none, fixture-only.
- Ruling: membership_types raises on a non-node token (incl. intervals) — fails closed per spec 'unsupported expression fails the build'; no real row has one — cost if wrong: a build failure surfaced at Task 16.
- Ruling: membership_types refuses interval tokens that naics_candidates accepts — fail-closed, no real row has one — cost if wrong: build failure at Task 16.
- Ruling: special rows' list_locator uses '<kind>:<code>' (no list row exists) — cost if wrong: cosmetic locator form.
- Ruling: build_units' extra fail-closed checks (pums list repeats a code or carries 9890/9840; delivered no-equivalent code) accepted — consistent with spec 'delivered no-equivalent fails the build' — cost if wrong: an unexpected build failure at Task 16.
- Ruling: build_units._special raises KeyError on a missing evidence key — caller (Task 11) builds evidence from special_evidence — cost if wrong: unclear exception in a wiring bug.
- Ruling: EMPSTAT frozen with all 14 delivered DDI labels (not only the 4 in the plan) — spec says a delivered value outside the variable's DDI set fails, DDI set is the full category list — cost if wrong: none for the 4 values the data holds.
- Ruling: spec's ind_2025_codes is Stage 7 kind cps_industry_2025_codes (file ind_2025_codes.shtml); provenance keyed by kind — cost if wrong: citation key name only.
- Ruling: two-month link has no 4/8 exclusion — spec says only 'MISH rising by two' for Sep 2025 -> Nov 2025; a real 4->6 pair cannot occur and a pair would only be counted in diagnostics — cost if wrong: an over-counted diagnostic.
- Ruling: other_gap_matches counts failed CPSIDV matches only in candidate month pairs (adjacent months and Sep->Nov 2025) — matches spec 'No other gap forms a link' and the plan definition — cost if wrong: diagnostic count only.
- Ruling: count_value_classes does not check YEAR for null (ASEC/monthly YEAR never null; panel refuses null) — cost if wrong: a 'None' key in special_by_year.
- Ruling: CPSIDP duplicates not validated — CPSIDP is for the linkage-rate comparison only (spec line 417) — cost if wrong: a diagnostic count.
- Ruling: guard_source_exceptions keeps the plan signature over any frame with mish_b/empsame_b. A one-month link never has mish_b 1 or 5, so on real links it counts 0. Task 10/11 must pass the monthly panel rows renamed to mish_b/empsame_b (the 3 delivered rows) — cost if wrong: a diagnostic count of 0 instead of 3 (Task 16 sanity check shows it).
- Ruling: ASEC rows get no flag evidence entries, including QEMPSTAT (spec:483 'the flags give no allocation evidence for workers'; asec_flag_counts records the values) — cost if wrong: ASEC rows with allocated employment status land in sensitivity without a flag reason; asec_retro is sensitivity-only anyway.
- Ruling: undefined_share rows are per cell (unit_b set) with the cell's undivided mass and positive-weight count — plan Schemas says unit_b is null only for kind 'denominator', so an undefined_share row names its cell — cost if wrong: an origin-level mass would change the support bytes; Task 10/11 can adapt.
- Ruling: the Task 9 commits carry the Opus 5.5 Co-Authored-By line, not the Sonnet line the dispatch named (Opus did the work) — leave — history rewrite would cost more than it fixes — cost if wrong: attribution text only.
- Ruling: full-data memory of the monthly replicate join (eligible records x 200) — declined by the reviewer; the plan mandates the join and the peak-RSS gate is Task 16 — cost if wrong: Task 16 may need a chunked join; measure first under /usr/bin/time -l.
- Ruling, contradicts spec (Task 10): diagnostics funnel rows carry period 'all' and a null policy because Task 7's funnel() has no period — spec says 'by product, period and reason' but the plan Schemas let period be 'all' — cost if wrong: no per-period funnel in diagnostics; a later task could split frames per period.
- Ruling, contradicts spec (Task 10): usable-guard share is in report.json only (diagnostics count is UInt64; the plan report keys hold it) — cost if wrong: spec line 580 lists it among diagnostics; Task 17 finding notes it.
- Ruling: support and replicates tables carry bare codes in unit_a/unit_b while targets carry feature:<type>:<code> (plan Schemas say only String) — join by code — cost if wrong: a reconciler join needs the prefix; Task 14 must know.
- Ruling: ASEC replicate weights are collected only after a semi-join to eligible rows (memory); full-data memory is unmeasured until Task 16.
- Ruling (Task 11, provisional, confirmed by its review): `build` refuses a one-month link month outside the 18 frozen months and an ASEC year outside 2025 and 2026, and `inputs.json` divisors gain `asec_periods` — keeps k=18 and k=2 honest — cost if wrong: a real-data month outside the list fails the Task 16 build (it did not).
- Ruling (Task 11, provisional, confirmed by its review): a two-month link has `weight_a` null and weight status `not_linkable` in `cps_linked_pairs` (spec: such a link has no linking weight) — cost if wrong: a reconciler must expect a null `weight_a` for two-month rows.
- Ruling: noise_after_duty_change is asserted in cps_flow_diagnostics (topic guard, dimension industry), not report.json — build_report has no such key and the spec text does not place it in report.json — cost if wrong: none; Task 17 finding names the location.
- Ruling: ⚠️ Task 13 chain's Stage 8 receipt is v1 while production selects v2/46: checked cps_flow_inputs, it has no receipt-version check (only stage7 format_version and codes schema_version) — production v2 receipt is first exercised at the Task 16 build.
- Ruling: spec line 456 'three delivered EMPSAME values in MISH 1 or 5' read as monthly panel ROWS (any EMPSTAT, weight or link status) with MISH in (1,5) and EMPSAME in (1,2); the real-data count is 3 — matches the build (cps_flow_guards.guard_source_exceptions); reconciler counts the same independently — cost if wrong: a diagnostic count; Task 17 finding states the reading.
- Ruling: evidence and special diagnostics count over EVERY row of a product frame, whatever its funnel reason (a link excluded as origin_not_unemployed_21 still appears in monthly_ue evidence counts) — documented in the cps_flow_targets docstring (Task 10 contract); spec line 488 says only 'sensitivity inclusion reasons are counted separately' — cost if wrong: diagnostic counts overstate evidence among eligible links; Task 17 finding states the population; the final reviewer sees this line. Superseded (final review, fix wave F1): the diagnostics count eligible rows only; `report.json` `specials` still counts every row.
- Ruling: reconciler declined-to-judge items accepted: Stage 7 run pin and two receipt pins are not re-checked by the script (located through inputs.json; the build authenticates them); repeated CPSIDV within a month is checked by the build only; reconcile failure line differs from the command-group line (script is not a command group); evidence/special/asec_flags_by_empstat/industry candidate sets/n_unweighted_distribution are outside the seven checks — cost if wrong: Task 17 finding lists these as not independently reconciled.
- Ruling (Task 8): accept one guard test that covers all three counters (network, environment file, live client) in offline recovery — cost if wrong: an undetected client construction in an offline path; Task 12's offline-command test covers it again.
- Ruling (final review, fix wave F1): evidence and special diagnostics count eligible rows only (`reason == eligible`) — supersedes the earlier every-row ruling — cost if wrong: diagnostic counts would again include excluded links.
- Ruling (final review, fix wave F1): a transport error in `acquire` stops the acquisition at that kind and prints `network`; a 403 refusal still lets the other kinds proceed (SD6) — cost if wrong: an outage reads as a refusal.
- Deviation (Task 11): `test_software_files_equal_the_measured_import_closure` uses `<=` (Task 11 ruling), because Task 12 adds the command module to `SOFTWARE_FILES`. `build` also refuses a one-month link month outside the 18 frozen months and an ASEC year outside 2025 and 2026, and a two-month link has a null `weight_a`. The final review (fix wave F1, commits 40d24fb, 59dc5a6, 43c8ce3) changed the evidence and special diagnostics to count eligible rows only. Source: plan, Task 11.
- Deviation (Task 12): fix wave F1 made a transport failure in `acquire-references` stop the acquisition and print `network`, and replaced the patched-away network test with one that drives the real `acquire`. Source: plan, Task 12.
- Deviation (Task 13): `noise_after_duty_change` is asserted in `cps_flow_diagnostics`, because `report.json` has no such key. The chain's Stage 8 receipt is v1 and the selector does not check the receipt version. Source: plan, Task 13.
- Deviation (Task 14): follow-up commit `e082800` reconciled the guard source exceptions after the controller ruled how to count them (monthly panel rows with `MISH` 1 or 5 and `EMPSAME` 1 or 2). Source: plan, Task 14.
- Decision D1 (spec amendment): add the Stage 8 mapping run `stage8_acs_mapping_20261018_r7` (pin `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4`) as a fifth pinned input, read only for `acs_code_lookup.parquet`. Source: plan, `## Decisions`.
- Owner gate (2026-11-24): "Go ahead", given four times for the reference acquisition, the two BLS imports and the full-data build.
- Owner gate (2026-11-24): "Accept and defer", for the completion gate (the rulings accepted, the 4 declined items deferred).
- Deferred: 4 items. Source: specs/deferred_items.md, § 23-cps-job-change-flows.

Closed earlier deferred items:
- "Clarify the 2026 ASEC industry code `9890` before Stage 11 mapping. The" (deferred by 7-ipums-extract-verification).
- "CPS panel linkage and job-change flows (old Stage 11): CPS codes mapped" (deferred by embedding-evaluation-data-spec-roadmap).

## 24-acs-targets-first-build — 2026-11-28
Plan: specs/plans/completed/24-acs-targets-first-build.md · Spec: specs/completed/acs-targets-first-build.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 9

Differences from the design:
- Ruling (Task 2): the lost-path list covers only paths that the brief's named ledgers cite, and the file says so — a path with no cited ledger stays unlisted.
- Ruling (Task 4): a dump thread replaces `dump_traceback_later` (a measured hang), the child ignores SIGINT and SIGHUP, and `CHILD_TOKEN` is held in a file, not in argv — the token would show in a process listing if wrong.
- Ruling (Task 5): the footprint probe stops the child by an in-loop SIGTERM after 3 consecutive failures, not by a raise, so the footprint limit stays blind during that grace period. The findings name the limit.
- Deviation (Task 8): build r4 failed at the 24 GiB footprint limit in `_report`. The owner chose a reviewed fix and a new run. Task 8b changed `acs_target_bundle.py` (`86a761b`, `b42a8de`) and r5 built and verified. Source: plan, Task 8.
- Deferred: 5 items. Source: specs/deferred_items.md, § 24-acs-targets-first-build.

## 25-acs-targets-sampled-reconciliation — 2026-11-29
Plan: specs/plans/completed/25-acs-targets-sampled-reconciliation.md · Spec: specs/completed/acs-targets-sampled-reconciliation.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 26

Differences from the design:
- Ruling (Task 4): (unclear) the plan's V6 test "assert the fixture has a support row with n_unweighted == 1" cannot hold: the fixture's smallest n_unweighted is 3 (340 rows). Accept the implementer's change (smallest drawn native cell, n=3, with every value-rule assertion kept, plus a new fast test for the one-person case) — the spec rule (spec:258 result.json holds no value) is what V6 pins, and the one-person case is covered by a fast test — cost if wrong: the chain-level V6 does not exercise a one-person cell. The owner accepted it at the completion gate.
- Ruling (Task 5): supervisor file name scripts/reconcile_stage9_sample_supervisor.py (plan line 58 names scripts/stage26_sample_supervisor.py but the same sentence requires a name keeping reconcile_stage9/stage9_independent for pgrep; spec:267 requires pgrep visibility) — the pgrep rule governs; cost if wrong: none (file name only).
- Ruling (Task 5e): plan lines 76 and 280 (TABLES_COMPARED, read_r5_rows(..., origins)) are stale after Task 5e (per-group read, residual chunks of RESIDUAL_ORIGIN_CHUNK=50) — record as a deviation in the finding; plan not edited — cost if wrong: whole-branch review flags the plan/code mismatch; the finding names it.
- Deviation (Task 6): five pilot runs, not one. Memory stops of the first three produced new Tasks 5b (per-phase profile in `result.json`), 5c (core frame written as Parquet parts of 100,000 rows) and 5e (r5 rows read one group at a time, residuals in chunks of 50 origins). Source: plan, Task 6; finding `specs/findings/stage-26-acs-targets-sampled-reconciliation.md`.
- Decision (owner, 2026-11-29, pilot triage, kind 3): r5 is right: a zero-person component-year support row keeps `size_gate_pending`, and the reconciler expects it (Task 5d). The spec says every target keeps the flag and is silent on rows with no persons. Source: ledger, finding.
- Deviation (Task 7): the first full run was refused on memory (a reconciler defect, Task 5e); the selected run is `stage26_acs_sampled_reconciliation_20261129_r2` (rerun 1 of 3). Source: plan, Task 7.
- Deviation (final review): six findings fixed after the final review, among them a control directory confined to `derived/acs/target-controls` under the data root (it could sit inside r5's bundle) and `mkdir` errors turned into refusals. Source: ledger.

## 26-cps-job-change-flows — 2026-11-30
Plan: specs/plans/completed/26-cps-job-change-flows.md · Spec: specs/completed/cps-job-change-flows.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 27

Differences from the design:
- Ruling: Run the planned offline fixture and full pytest suites directly and skip only the shared xdist coverage hook on code commits. Task 1 initially invoked the overlay hook before it was interrupted. This protects the plan venv constraint. The consequence is absence of a completed hook coverage report.
- Deviation (Task 3): a Codex Desktop restart interrupted the initial pytest run. The complete detached rerun passed all 10,574 selected tests in the same checkout and venv. Both Behave scenarios passed. Source: plan, Task 3.

Closed earlier deferred items:
- "The independent reconciler `scripts/reconcile_cps_job_flows.py` does not compare the" (deferred by 23-cps-job-change-flows).

## 27-cps-headline-minimum-count — 2026-11-30
Plan: specs/plans/completed/27-cps-headline-minimum-count.md · Spec: specs/completed/cps-headline-minimum-count.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 29

Differences from the design:

- Deviation (Task 3): Plan 27 initially stopped at the owner handoff after two identical `no_cutoff` measurements. The owner then amended the Stage 29 exit. Source: plan, Task 3.
- Decision D2 (spec amendment): The owner adopted descriptive-only use for all ten groups of the selected Stage 11 original and verified replay. O30 closes with null cutoff and coverage. Source: plan, `## Decisions`.

## 28-acs-headline-minimum-count — 2026-12-01
Plan: specs/plans/completed/28-acs-headline-minimum-count.md · Spec: specs/completed/acs-headline-minimum-count.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 28

Differences from the design

- The initial count calibration ran at local commit `90e7444`. The script and tests in the published commit `fed87e7` are byte-identical. [Plan 28, Task 2](plans/completed/28-acs-headline-minimum-count.md#task-2-measure-precision-count-floors-and-coverage)
- The calibration supported no count floor for staffing or workplace area mix. D2 allowed Stage 28 to record a measured direct screen or an explicit headline deferral. Rule 5 now accepts an adopted screen only for the named scope and use. In D4 the owner adopted five screens and deferred the missed and unmeasured scopes. [Plan 28 decisions](plans/completed/28-acs-headline-minimum-count.md#decisions) · [Approved amendments](completed/acs-headline-eligibility.md#approved-amendments)

## 29-acs-headline-eligibility — 2026-12-01
Plan: specs/plans/completed/29-acs-headline-eligibility.md · Spec: specs/completed/acs-headline-eligibility.md (retired)

Differences from the design

- The primary measurement landed in `d25cbfc`. A separate regression test in `c499d33` checked that groups contributing to the same histogram bin are counted across partitions. [Plan 29, Task 1](plans/completed/29-acs-headline-eligibility.md#task-1-measure-per-product-coverage-from-authenticated-matched-cells)
- Before the production reads, review found that the independent checker could miss duplicate alternatives and skip invalid native measures. Fixes in `0d222e8` and `49bdfd9` closed both gaps. [Plan 29, Task 2](plans/completed/29-acs-headline-eligibility.md#task-2-reproduce-the-histogram-from-the-published-target-files)

## 22-bea-input-output-tables — 2026-12-01
Plan: specs/plans/completed/22-bea-input-output-tables.md · Spec: specs/completed/bea-input-output-tables.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 15

Differences from the design

- Decision D2 reopened the November preflight on the same manifested files. It records the contiguous concordance groups, trailing totals, blank and numeric zero forms, and numeric-cell rounding bound. The original rounding review remains in the published report. [Plan 22 decisions](plans/completed/22-bea-input-output-tables.md#decisions)
- The workbook reader uses a typed numeric pass alongside the original text pass and checks the shapes agree. A separate XML check refuses Excel errors and formulas that lack cached values. The two passes preserve the text signatures and stored numeric precision. [Plan 22, Task 3](plans/completed/22-bea-input-output-tables.md#task-3-layout-model-workbook-rows-and-readers)
- The code-table test uses `9999` as the missing short code because the Stage 4 fixture includes `3399`. [Plan 22, Task 7](plans/completed/22-bea-input-output-tables.md#task-7-code-table)
- The full suite passed 11,585 tests in an isolated checkout of the exact reconciler tree. [Plan 22, Task 12](plans/completed/22-bea-input-output-tables.md#task-12-independent-reconciler)
- Decision D3 accepts the existing bundle with a reviewed verifier replacement. Replay compares actual table contents and uses the authenticated published file records for its full report comparison. The successful verification and independent reconciliation used the original detached pin. macOS reported the first build wall time and denied its peak-memory reading. [Stage 15 findings](findings/naics-evaluation-data-stage-15-findings.md#first-verified-bundle)
- Plan 22 closed the earlier BEA evidence deferral for O9 and O10. [Deferred items](deferred_items.md#22-bea-input-output-tables--2026-11-23)

## 31-staffing-relatedness — 2026-12-01
Plan: specs/plans/completed/31-staffing-relatedness.md · Spec: specs/staffing-relatedness.md (live)

Differences from the design:
- Deviation (Tasks 1–4): The initial coverage hook was interrupted. Code commits used the standard file hooks and scripted verification. Source: plan, Tasks 1–4.
- Deviation (Task 4): The complete offline suite used the locked xdist overlay and a fresh bytecode cache for the relocated checkout. Source: plan, Task 4.

## 32-geography-flow — 2026-12-01
Plan: specs/plans/completed/32-geography-flow.md · Spec: specs/geography-flow.md (live)

Differences from the design:
- Deviation (Task 2): Read the ordered schema from the literal-path Parquet scan with `glob=False` to avoid glob expansion in the locked Polars version. Source: plan, Task 2.
- Deviation (Task 6): D4 switched verification to the documented parallel runner with the same selection. The final run passed 11,100 pytest tests and both Behave scenarios. Source: plan, Task 6.

## 33-worker-profiles-cps-cross-sections — 2026-12-04
Plan: specs/plans/completed/33-worker-profiles-cps-cross-sections.md · Spec: specs/completed/worker-profiles-cps-cross-sections.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 12

Differences from the design:
- Ruling (Task 4): Correct the Stage 12 Task 2 test that approved UHRSWORK1=100 and its shared rule. The specification says “Use source-specific feature IDs and keep released labels, pay units, periods and topcode information in the registry.” The approved Stage 12 reference snapshot requires uhrswork1.maximum_hours_band to say 99 represents 99 or more. The original IPUMS page confirms that band applies to all samples (https://cps.ipums.org/cps-action/variables/UHRSWORK1). The sparse DDI does not list each ordinary hour. Keep released 0–99, distinguish 997 and 999, classify other out-of-band values as unavailable. Changing the Stage 12-only test is necessary to implement the already-approved guidance; treating 100 as valid could bias monthly quantiles.
- Ruling (Task 7): The later pilot and Task 10 independent acceptance supply production evidence. Retiring plan/spec must preserve runtime verifier replay; documentary bytes can be identified from the approved commit independently of the mutable file layout.
- Ruling (Task 8): Maintain strict comparisons for weights. The approved plan says “Require exact agreement on counts, weights, keys, integer cents, quantile support values and statuses.” Divide exact monthly mass by 20 first and convert that scaled result once for the Float64 publication; use the same public convention across native and shared products and an independent calculation. Narrow Stage 12 producer edits within the execution branch are warranted because reproducing a false unequal requires correcting the public computation before any actual output pin. Production identities, full-data resource measurements and Stage 13 handoff remain owner-gated later work.
- Deviation (Task 1): Split source authentication and crash-safe reference registration across three commits. Source: plan, Task 1.
- Deviation (Task 2): Bound raw wage checks and validated sample identity against actual Stage 7 evidence. Source: plan, Task 2.
- Deviation (Task 3): Added source evidence to ACS membership diagnostics in a review fix. Source: plan, Task 3.
- Deviation (Task 4): Added fixtures and fixes for age, absent quality flags and released usual-hours values. Source: plan, Task 4.
- Deviation (Task 5): Added mover and signed-ratio discrimination fixtures after the ASEC feature commit. Source: plan, Task 5.
- Deviation (Task 6): Corrected exact staffing accumulation and verified reserved mapping evidence. Source: plan, Task 6.
- Deviation (Task 7): Closed JSON/registry replay checks and bound the approved design to its immutable Git identity. Source: plan, Task 7.
- Deviation (Task 8): Added independent sample-position, exact monthly weight and reference checks. Source: plan, Task 8.
- Deviation (Task 9): Strengthened staging and capacity checks. Separate owner-approved hook policy 791bfb0 moved full offline testing to each integration candidate. Source: plan, Task 9.
- Deviation (Task 10): Only pilot R4 admitted the full build after two input compatibility failures and R3’s refusal on projected memory and disk headroom. Source: plan, Task 10.
- Deviation (Task 10): The verified production candidate was 384db5a. Post-publication guard correction 359dd81 checks 19 ACS input leaves and their directories before promotion. Source: plan, Task 10.

Closed earlier deferred items:
- "Worker profiles and CPS cross-sections (old Stage 12): worker profiles," (deferred by embedding-evaluation-data-spec-roadmap).

## 34-remaining-core-evaluation-verification — 2026-12-05
Plan: specs/plans/completed/34-remaining-core-evaluation-verification.md · Spec: specs/completed/remaining-core-evaluation-verification.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 13

Differences from the design:
- Ruling: Task 1 may edit the ITA fixture helpers and two test nodes to address its explicit five-path acceptance. The design requires “Enforce the external-access guard from fixture setup through verification.” Existing counted guard plus minimal call-site coverage keeps the change in the approved fixture scope.
- Ruling: Permit narrow edits to the ACS mapping and CPS flow fixture helpers where the same setup overwrites a counted guard. This is required by the all-five-path offline fixture contract and preserves the archived production software.
- Deviation (Task 1): Scoped fixture helper changes restore the counted V12 guards during both ITA setups and the standalone ACS and CPS reference or population setup. Source: plan, Task 1.
- Deviation (Task 5): After independent parity checks, the five-year aligner streams both inputs in verified UInt64 ordinal order. Source: plan, Task 5.
- Deviation (Task 6): The Stage 13 profile adapter reuses Stage 12 disk-backed distribution blocks with scoped emission and materializes eligible membership once per panel. Source: plan, Task 6.
- Deviation (Task 10): A digest-bound companion records authenticated members and their logical column projections for the accepted release and audit. Source: plan, Task 10.

Closed earlier deferred items:
- "Full build, size gate and comparators (old Stage 13): the V9 headline" (deferred by embedding-evaluation-data-spec-roadmap).

## 35-code-text-corpus — 2026-12-05
Plan: specs/plans/completed/35-code-text-corpus.md · Spec: specs/completed/code-text-corpus.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 33

No differences from the design.

## 36-new-york-dbe-naics-description-pilot — 2026-12-05
Plan: specs/plans/completed/36-new-york-dbe-naics-description-pilot.md · Spec: specs/completed/new-york-dbe-naics-description-pilot.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 34

Differences from the design:
- Ruling (Task 4): require artifact-backed edition and whole-industry mapping claims, enforce full local field authorization, and reconcile losses from source evidence — the accepted design requires documented scope, field rights and independent checks — local receipts now require artifact roles and locator/scope text.
- Ruling (Task 5): use separately prompted offline passes and adjudication with the same Gemma 4 26B-A4B weights because the owner delegated the review roles and specified the offline workflow. The pilot measures the yield under this procedure and does not estimate human-reviewed label accuracy.
- Deviation (Task 5): Recalibrated the selected local model after timed trials. Source: plan, Task 5.
- Deviation (Task 5): Used the NYSDOT guide to identify its explicit work-code examples and retained other unrecognized entries. Source: plan, Task 5.
- Deferred: 1 item. Source: specs/deferred_items.md, § 36-new-york-dbe-naics-description-pilot.

## 39-stage-38-oews-soc-staffing — 2026-12-07
Plan: specs/plans/completed/39-stage-38-oews-soc-staffing.md · Spec: specs/completed/stage-38-oews-soc-staffing.md (retired) · Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 38

Differences from the design:
- Deviation (Task 2): Task 4's authorized production layout uses two registered workbook members, one per grain, and records workbook, sheet and row. Source: plan, Task 2.
- Deviation (Task 4): The initial request returned HTTP 403. The successful BLS request used owner-approved contact headers. The original archive pins two selected data workbooks and the publisher's file descriptions. Source: plan, Task 4.
- Deviation (Task 4): The reviewed layout contract and its fixture tests bind the two delivered workbooks and check the grain-specific worksheet, field and token rules. Source: plan, Task 4.
- Deviation (Task 6): The first independent check stopped on numeric RSE spellings. The approved checker fix compares exact parsed float values for numeric RSE tokens and compares status tokens literally. Independent reconciliation passed on rerun with both original pins preserved. Source: plan, Task 6.
