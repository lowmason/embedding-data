# Stage 34a alternative DBE source qualification

**Owner approved 2026-12-05 · Stage 34a · O34a**

Qualify one alternative state DBE export for independently worded,
verifiable NAICS 2022 training pairs. Start with publisher documentation.
Run a bounded local pilot only when the evidence supports the same export,
fields, eligible population and proposed uses. A documentation Hold is a
valid stage outcome. The roadmap records the owner's approval to add Stage
34a and start screening. This design records the subsequent approvals for
candidate order, question routing and the conditional pilot.
[Stage 34a roadmap and owner decision](naics-evaluation-data-roadmap.md#stage-34a) ·
[Initial screen](findings/stage-34a-alternative-dbe-source-screen.md#what-would-advance-a-candidate)

## Approaches

| Approach | Trade-off |
| --- | --- |
| **Owner approved: Arizona first, North Dakota as fallback** | ADOT describes firm contacts editing the public profile, a Business Description search separate from the certified-NAICS search, and certifiers handling corrections to certification details. This gives a direct question about whether those fields are exported together. The AZ UTRACS search-results export requires sign-in and a manual CAPTCHA. The manual mentions account terms, and ADOT's website disclaimer reserves distribution rights. The applicable export and field terms remain open. |
| North Dakota first | The publisher documents a full-directory download, and the screen identifies CSV or Excel export with a manual security prompt. Business Description can contain standard work categories, so qualification also depends on whether the export distinguishes firm-submitted prose from those categories. Native edition, assignment evidence and use rights also need confirmation. |

Follow up on Arizona's documentation first. If it leaves material gaps,
bring the questions below to the owner and record a Hold while the evidence
is pending. If Arizona has no eligible export or applicable terms prohibit
the required use, record the reason, recommend Reject for that scope and
switch focused screening to North Dakota. Apply the same gate to North Dakota.
Ohio's applicant lookup and Maryland's legacy catalog terms are leads for
their own scopes. [AZ UTRACS manual, pp. 11–13 and 19–21](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=11) ·
[ADOT directory download guidance](https://azdot.gov/business/adot-business-coach-demand/preparing-bid/supplier/dbe-suppliers) ·
[ADOT disclaimer](https://azdot.gov/disclaimer) ·
[NDDOT FAQ, question 16](https://www.dot.nd.gov/sites/www/files/documents/civil-rights/DBE-FAQs.pdf#page=8) ·
[NDDOT search and export guide](https://www.dot.nd.gov/sites/www/files/documents/civil-rights/ND-Directory-Search-Tips.pdf#page=1) ·
[State comparison](findings/stage-34a-alternative-dbe-source-screen.md)

## Documentation gate

Prepare a proposed source-role entry for the exact product and release as a
NAICS training pilot candidate. Name the publisher, certifying authorities,
export route and format, revision or snapshot definition, filters, population,
record grain, and fields in scope. Scope the pilot to DBE records, with any further
restriction defined by publisher-documented fields before selection. Freeze
the expected schema and export settings. Leave the byte hash and retrieval
time pending until authorized acquisition. A different export or revision
requires its own evidence and recorded role.
[Source-role register](completed/code-text-corpus.md#source-role-register) ·
[Admission and provenance](completed/code-text-corpus.md#admission-and-provenance)

Bind each claim to that same product, release, eligible population, and
field or record type. Record the publisher artifact or response, date,
locator, scope, and applicable conditions. If evidence covers only a
documented subset identifiable in the export, assess only that subset.
Require acquisition and retention rights for every delivered field and
record. When those rights cover only part of the file, qualify a
publisher-supported export restricted to the permitted fields and records
or record a Hold if the gap is unresolved. Local filters govern later use
within bytes the project is already authorized to obtain and retain.

| Required evidence | What clears the gate |
| --- | --- |
| Export and linkage | Publisher schema or equivalent confirmation identifies the description, certification entries, their association to the same firm and observation, and the fields available for grouping and masking. Document any firm ID's namespace and stability. A search control identifies an interface feature. Its export column and semantics require evidence of their own. |
| Firm authorship | The publisher traces the exported description to registrant-authored prose and documents what it describes, any certifier edits, and any generated titles, categories, or templates. The evidence identifies which text is independently authored if the field is mixed. |
| Assignment and native edition | The publisher identifies who assigns or confirms the certified NAICS entries and their relationship to the description's firm and activity scope. The applicable edition is explicit or follows from a documented migration rule and exported fields that identify covered entries, including legacy or interstate certifications. A lookup recommendation or the printed code alone cannot establish an entry's vintage. |
| Use-specific permissions | Record supported, prohibited, or unresolved for access or extraction, retention, local analysis and annotation, aggregate publication, fitting, and redistribution. Require support for export access and retention, local review and aggregate reporting, and the proposed fitting and redistribution of the firm wording with the authorized label and provenance fields. Record the terms, attribution and restrictions for each use, including any terms at sign-in or export and any rights in underlying firm text. |

### Publisher questions for owner routing

For ADOT/AZ UTRACS, request documentation or written confirmation about the
DBE-only search-results export and any other publisher-supported DBE export
route that could deliver the same fields. Ask for a dictionary or empty
schema. The owner routes these questions or separately authorizes outreach.

1. Which export format, route, settings and column names deliver the
   registrant-entered Business Description together with certified NAICS?
   What are the row grain, coverage date, and firm and certification keys?
   Which certifiers and certification statuses does a DBE-only export include?
2. Is that exported text the firm contact's own wording? Does it describe
   the firm generally, its primary activity, or a particular certified work
   entry? Can a certifier edit it, or can the system populate it from a
   title, work category, or template? If so, how can the exported fields
   identify the firm-authored portion or affected records?
3. Who assigns or confirms each exported NAICS entry? Which edition governs
   each current and carried-forward entry, including interstate certifications?
   If the directory migrated editions, which policy, effective date and
   exported fields determine which entries migrated and which retained an
   earlier edition?
4. Which dated terms cover this export, including account and export
   terms, and the underlying firm-authored text? May the project obtain and
   retain the export, annotate the fields locally, report aggregate findings,
   fit an embedder on eligible descriptions, and redistribute the descriptions
   verbatim in a dataset paired with NAICS labels and approved provenance
   fields? What field restrictions, third-party conditions and attribution
   apply to each use?

If screening switches to North Dakota, ask the equivalent questions for its
DBE/ACDBE export and request the exact column or marker that separates
firm-submitted text from standard work categories and identifies DBE records.

## Existing workflow and candidate fit

Plan 36 Task 5 provides the workflow for intake, grouping, blind review,
copy and edition reconciliation, measurement and two forms of verification.
Reuse those contracts where the export supports them. The existing commands
also encode New York's product, paths and layout, so direct reuse of its
intake and replay entry points is unproven.
[Plan 36, Task 5](plans/completed/36-new-york-dbe-naics-description-pilot.md#task-5-run-the-measured-pilot-and-record-the-disposition)

| Stage 34 component | Arizona fit and open requirement |
| --- | --- |
| Intake and code parsing | The New York intake expects a pinned CSV and Socrata-style column schema, a single delimited commodity field, and NYSDOT work-code handling. ADOT documents separate search controls for Business Description, NAICS and work categories and lets users customize displayed columns. The export format, column set, number of rows per firm or certification, code encoding and edition fields remain open. Confirm these before deciding whether a candidate-specific intake projection is sufficient. |
| Firm grouping and blind packets | Stage 34 supports a documented stable firm ID or corroborated linkage and exposes only item ID and masked description to reviewers. The manual lists AZ UTRACS Number as a search option. Confirm that it is exported, stable, and scoped to the entity described. Confirm any permissible corroborating or masking fields. Keep unresolved linkage provisional and report it separately. |
| Measurement, replay and reconciliation | The rubric, same-description certification check, copy rules and aggregate measures are reusable in design. Bind them to the new export's authority, namespace, fields, and permitted reference inputs. The independent reconciler also reads New York's raw layout and paths, so establish independent reconstruction for the selected export from its pinned original bytes. |

[AZ UTRACS manual, pp. 11–12](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=11) ·
[Stage 34 intake](../src/embedding_data/dbe_pilot_source.py) ·
[Review tooling](../src/embedding_data/dbe_pilot_review.py) ·
[Measurement](../src/embedding_data/dbe_pilot_measure.py) ·
[Independent reconciler](../scripts/reconcile_dbe_pilot.py)

## Conditional pilot

The pinned New York export remains on its owner-approved Hold. Its offline
review found **708 of 2,176 text-only exact units (32.54%)** and **0 of 2,176
verified pairs**. Unknown certification edition and unresolved fitting and
redistribution rights matter to that release. The rubric and the expansion
to a full second pass inform review design and capacity. Shared model
weights and the absence of independent human validation limit what its
agreement can establish. [New York finding](findings/stage-34-new-york-dbe-naics-description-pilot.md) ·
[Stage 34 rubric](new-york-dbe-naics-review-rubric.md)

1. **Authorize and pin one export.** Following the documentation gate and
   owner approval of the release's role, fields, permissions and pilot
   limits, obtain separate production go-ahead. Use the publisher's
   supported manual route if required. Pin the original bytes, schema,
   filters, available dates, terms, assignment and vintage evidence, and
   allowed references. Reconcile delivered format, scope and header with
   the documentation, and check the row count against the same revision
   when available. Hold on a material discrepancy.
2. **Freeze a bounded sample.** Profile the one export within authorized
   fields. Use each nonblank normalized description within a confirmed
   firm as a unit, collapsing repeated firm-description rows. Retain
   unresolved firm links in provisional row-level units. Approved review
   cap: 200 units, or all eligible nonblank units if fewer. Freeze a
   seeded, reproducible draw over those units before annotation, with no
   selection by certified code. Count each distinct sampled description
   once for review and project its decision back to its sampled units.
   Record exclusions, sample size and confirmed versus provisional counts.
   Per-code results describe the reviewed sample.
3. **Review wording blind.** Calibrate on the Stage 34 synthetic cases
   with the pinned NAICS 2022 manual and index. Mask identifiers and
   explicit code tokens. Reviewers see only the masked text, opaque item
   ID and permitted references. Ask which single six-digit industry the
   wording independently supports as the primary activity. Record exact,
   broader, ambiguous or unmapped with rationale. Use the Stage 34 second
   pass on all first-pass exacts and a seeded 10% of each other outcome
   with a minimum of 20 or the whole outcome if smaller. Adjudicate
   disagreements blind. A confirmed missed exact expands second review to
   the full affected outcome. Keep review passes independent and record
   reviewer mode and any shared model weights. Freeze the review before
   certification reconciliation.
4. **Verify pairs.** Screen for reference/title copies, near copies,
   templates, and repeated or near-duplicate text within the candidate
   source. Reuse the Stage 34 wording rules and record the copy dispositions.
   An independently worded exact result needs at least one documented
   certifier-assigned entry carried by a row with the same firm-description
   unit. Preserve native code, edition, assignment and mapping evidence.
   Require a valid native 2022 six-digit code or a documented whole-industry
   mapping to a single 2022 six-digit destination matching the blind result.
   A provisional unit can qualify on the evidence of its own row, with
   linkage uncertainty retained and zero contribution to confirmed firm
   counts. Combining evidence across rows requires confirmed linkage.
   A list of eligible work types supplies neither a primary label nor a
   basis to fan the description out into multiple pairs. Leave unsupported
   mappings, assignment conflicts and unresolved wording outside the
   verified subset.
5. **Measure and replay.** Report text-only exact and verified pair counts
   and rates over the same sampled nonblank units. Use no rate for an empty
   denominator. Report confirmed-only rates, observed per-code exact and
   verified counts, distinct texts and confirmed firms, zero coverage,
   agreement and adjudication, ambiguity, mapping and other losses,
   copies, and duplication. Record elapsed time, reviewer and adjudicator
   hours, compute, storage and direct spend. Authenticate detached output
   pins, replay and independently reconcile sample membership, both
   numerators, denominator and per-code counts. Release only aggregates
   within the recorded authority. Keep raw rows, review records and the
   local candidate inventory under approved access.

Before acquisition, agree on reviewer staffing and a time budget that
allows a full second pass, using timed calibration. Budget zero direct
spend. If the review exceeds the agreed envelope, record it as incomplete
and seek an owner decision on additional capacity. A partial review cannot
support admission under this design.

## Disposition and owner decisions

| Outcome | Evidence and handoff |
| --- | --- |
| **Hold** | A material schema, provenance or permission gap persists, authorized review or verification is incomplete, or the completed sample yields zero verified pairs with eligible units still unreviewed. Record the exact scope, missing evidence, question, and what would reopen it. For a documentation Hold, pilot measurements are unavailable. Hold supplies no Stage 36 input. |
| **Reject** | Evidence establishes that the export is unsuitable for the specified use, for example it lacks a usable firm-authored field, terms prohibit the use, or a complete review of the eligible population yields zero verified pairs. Record the basis and limits. Reject supplies no Stage 36 input. |
| **Admit** | The owner accepts the verified pairs as useful for the proposed purpose and approves the exact pinned subset, fields, rights conditions and grouping limits. Freeze the candidate inventory and its digest. Give Stage 36 the authorized locator and pin, scope, conditions and aggregate finding. Stage 36 separately governs protected-source clearance and any corpus release. |

The eventual finding records the owner disposition and the evidence that
supports it. This stage's design and pilot operate on candidate material
and permitted classification references. Stage 35 scheduling, the New York
Hold, Stage 36 release and protected benchmark access remain outside its scope.
[Roadmap from Stage 34a](naics-evaluation-data-roadmap.md#stage-34a) ·
[Protected-source audit contract](completed/code-text-corpus.md#read-authority-and-outputs)

| Decision | Approved scope | Approval |
| --- | --- | --- |
| D2. First focused follow-up and fallback | Arizona first. Hold for clarifiable material evidence gaps. Switch to North Dakota if Arizona has no eligible export or applicable terms prohibit the use. | Owner, 2026-12-05 |
| D3. Publisher question routing | Bring the exact questions and affected fields to the owner. Any publisher contact requires separate authorization. | Owner, 2026-12-05 |
| D4. Evidence gate and pilot | Require the same-export evidence above before pilot acquisition. Use one pinned export, a reproducible cap of 200 units and the blind review and verification rules above. Confirm staffing, time and the zero-direct-spend budget before acquisition. | Owner, 2026-12-05 |

The owner approved moving to implementation planning on 2026-12-05.
The later production gate requires a passing full-suite receipt for the
candidate, the README host process
checks, confirmation that no other acquisition or full build is running and
that the Stage 9 freeze window is closed, and the owner's go-ahead for
each acquisition, import, production write or staging cleanup. Source-role
and use approvals are recorded separately from that operational go-ahead.
[Production gate](../CLAUDE.md#task-checks-and-integration) ·
[README host rule](../README.md#cps-job-change-flows-roadmap-stage-11) ·
[Implementation plan](plans/37-stage-34a-dbe-source-qualification.md)
