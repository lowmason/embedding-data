# New York DBE business descriptions and six-digit NAICS

**Status: COMPLETE (2026-12-05)** · Stage 34 · O34 · [Measured finding](../findings/stage-34-new-york-dbe-naics-description-pilot.md)

## Intent

Measure how often a firm's description of its primary activity supports one
U.S. six-digit NAICS 2022 industry and how often that description forms a
verified, independently worded pair with a certified work type. Report both
rates and observed per-code counts for one snapshot of the New York State
Unified Certification Program (NYSUCP) directory. Use the findings to decide
whether to admit, hold, or reject the source for the proposed Stage 36 use.
[Roadmap](../naics-evaluation-data-roadmap.md#december-1-stage-entries) ·
[Stage 33 admission and provenance](code-text-corpus.md#admission-and-provenance)

The snapshot includes every directory row, including firms based outside New
York. The findings describe that certification population at the selected
snapshot. Stage 36 owns corpus release and protected-source clearance. Stage 34
uses public references and the DBE directory for the pilot. Using certification
order, code membership, or copied taxonomy wording as proof of a usable label
would overstate the yield.

## Approaches and owner decision

| Approach | Trade-off |
| --- | --- |
| Full code-blind review of distinct descriptions | Observes text support and verified yield throughout the snapshot and produces per-code counts. Requires substantial reviewer time and a frozen rubric. |
| Full export profile with stratified review | Estimates the two rates with less review time. Observed per-code coverage is limited to the sample and can miss rare industries. |

The owner chose full code-blind review and requested observed per-code counts
and both rates. The common denominator, review checks, and conservative firm
linkage rules below are proposed design choices.

## Pin and profile the source

1. Use the public CSV distribution for Open NY product `pfeu-dsx6` with the
   default all-row scope. Pin the exact export bytes and schema, the dictionary,
   terms and field notices, and the relevant NAICS references. Record SHA-256,
   artifact locators, export parameters, retrieval time, publisher update and
   reference dates where documented, and the rationale for any missing dates.
   Record the scope and outcomes of the rights review for acquisition and
   retention, local annotation, aggregate publication, fitting, and each
   field's redistribution. An unresolved permission holds that use. Follow the
   repository's host and owner gates for any production acquisition or write.
   [Export catalog](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) ·
   [Open NY terms](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52) ·
   [Repository production rules](../../CLAUDE.md#task-checks-and-integration)
2. Validate the delivered header and layout before parsing. `Business
   Description` comes from the firm's certification application. The older
   dictionary describes numbered certification slots. Current column metadata
   describes a single field for NAICS and NYSDOT work codes. Preserve the
   original certification field, parse the entire list into typed entries,
   and account for every entry, including malformed or unrecognized entries.
   Keep code strings and published labels. Code order supplies no evidence of
   primary activity. Record the edition and certifying authority at the scope
   supported by the source. An export date and a valid-looking six-digit
   string supply neither edition nor assignment evidence.
   [Publisher schema](https://data.ny.gov/api/views/pfeu-dsx6/columns.json) ·
   [Data dictionary](https://data.ny.gov/api/views/pfeu-dsx6/files/52vKjRAxlugQptjoFJOKk7wAQjlIGLiDR9FliVBfRw4?download=true&filename=NYSDOT_Certified_DBEs_DataDictionary.pdf)
3. Preserve the release-scoped row locator and the raw description in the local
   inventory. Use documented stable firm IDs if available. Otherwise group on
   normalized legal name and complete principal address after checking for
   plausible links across records. A singleton with both fields and no plausible
   conflicting link counts as a confirmed group for this snapshot. This is an
   operational count of directory firms. Resolve uncertain links manually where
   corroborating evidence is available. Keep unresolved plausible links and
   incomplete linkage fields visible as provisional. Restrict identifying
   fields to local linkage work.

## Review and reconcile

### Freeze the blind review

Make one review item for every distinct nonempty description key. Use Stage
33's exact normalization (Unicode NFKC, case folding, whitespace collapse and
trim) for grouping and retain the original wording for the reviewer. Give the
reviewer the description, an opaque item ID, and pinned NAICS 2022 definitions,
inclusions, exclusions, and index entries. Hide directory identifiers, certified
codes and titles, certifiers, and copy flags. Mask explicit NAICS code tokens
within the text while preserving activity details. Report how many texts need
masking and how many have no activity wording left. Keep those items in scope
and record them as unmapped when the remaining text supplies no label.
[Stage 33 text rules](code-text-corpus.md#group-and-text-rules) ·
[NAICS 2022 manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf)

| Text outcome | Evidence required |
| --- | --- |
| Exact | The description identifies the primary activity with enough detail to distinguish one six-digit industry from plausible alternatives. Record the decisive wording, code, and reference. |
| Broader | The primary activity is clear at a higher NAICS level, and the wording leaves finer distinctions open. Record the most specific supported ancestor. |
| Ambiguous | Distinct activities compete for primacy or the description supports competing interpretations. Record the plausible codes or branches and the unresolved distinction. |
| Unmapped | The description supplies no sufficient activity evidence for a supported NAICS category. Record why. |

For example, explicit long-distance refrigerated freight trucking identifies
`484230` when it describes the primary activity. “Trucking services” supports
the `484` subsector because it leaves both cargo and distance unspecified. A
list of unrelated activities without a stated primary activity is ambiguous.
[NAICS 2022 manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf)

Calibrate the rubric on synthetic cases before reviewing the snapshot. A
primary reviewer codes every item. An independent second reviewer codes every
proposed exact item and a seeded 10% sample of each other outcome, with at
least 20 items per outcome when available. The second reviewer sees the same
blind materials and records a decision before seeing the first. Resolve
disagreements with blind adjudication and retain both decisions and the reason
for the resolution. An unresolved disagreement stays ambiguous. If the second
review finds a confirmed missed exact label in a sampled outcome, review all
remaining items in that first-pass outcome independently. Report the review
coverage, disagreements, changes, and reviewer time. Freeze and hash the full
adjudication before exposing certification evidence.

### Verify each proposed pair

Join the frozen text decision back to the release-scoped observations. Use
the pinned Stage 4 NAICS nodes and official concordances for documented
editions. A certified code supports an exact pair when it is a documented
2022 six-digit code or an earlier code with an official mapping that covers
the entire native industry and yields one six-digit 2022 destination. Keep
the native code, vintage evidence, mapping evidence and certified work type
provenance together. Preserve split or complex mappings as candidates when
the crosswalk leaves more than one destination or part of the native industry
unresolved. Unknown editions, malformed codes, and absent certification
remain visible reasons for a missing verified pair. Obtain edition or
assignment clarification from publisher documentation or a documented
publisher response where needed. [Stage 4 code bundle](../../README.md#classification-references-and-canonical-ita-bundles) ·
[Census code lists and concordances](https://www.census.gov/naics/)

For a multi-code record, the frozen blind judgment provides independent
text evidence for the primary activity. One supported certification match
is sufficient when that judgment itself identifies a unique industry and the
certified record and mapping substantiate it. Match evidence comes from a
directory row carrying this description for this firm. The publisher's schema
establishes NYSUCP certifying partners as the assignment authority for entries
confirmed to be NAICS. Record the specific partner where published and keep
it unknown otherwise. A provisional linkage row can qualify for a verified
pair on its own certification evidence. An exact text judgment with no
supported certification match is a text-only success and a verified pair
failure. A certified code never upgrades a frozen text decision.

Apply Stage 33's frozen exact and near-copy rules to the candidate text, pinned
reference titles, definitions and index entries, and published certification
titles. Identify syndicated templates and within-source exact and near
duplicates across firms and codes. Treat an exact reference match under the
Stage 33 normalization rules as a reference copy. For other reference matches
at the near-copy cutoff, a reviewer compares the wording with the matching
reference and records whether the overlap comes from copied wording or shared
industry terms. The reviewer also records evidence for each classified
template. Exclude classified copies, classified templates, and unresolved
copy or template flags from verified yield while preserving the text outcome.
Record within-source duplication separately and show its concentration in the
totals. The copy review uses the description and matched text evidence, with
the certification result hidden.
[Stage 33 reference-copy rules](code-text-corpus.md#group-and-text-rules)

## Measurements and decision

Use the same denominator for both rates. Each unit is a nonempty description
key within a confirmed firm group. Collapse repeated rows with the same group
and key. Keep rows with unresolved firm linkage as provisional row-level
units and report their contribution to each rate, plus the rates for confirmed
groups alone. A unit can contribute at most once to each numerator. Use the
same frozen text outcome for all units sharing a key. Account separately for
raw rows, blank descriptions, links, and repeated rows so the denominator can
be reconstructed from the export.

| Output | Definition |
| --- | --- |
| Text-only exact rate | Units with a frozen exact text outcome divided by all in-scope nonempty units. |
| Verified pair yield | Units counted as text-only exact with at least one supported certification match and usable independent wording, divided by the same units. |
| Per-code coverage | For each six-digit NAICS 2022 code, including zero-coverage codes, report observed exact and verified unit counts, distinct normalized texts, and confirmed distinct firms. Report provisional linkage units separately from confirmed firm counts. A firm with several descriptions for the same code counts once in that firm column. |
| Loss and quality counts | Report all frozen outcomes and the reason a text-only exact unit fails pair verification. Show overlapping flags for copy, template, unresolved edition, unsupported mapping, conflict, absent certification, and linkage, with a fixed primary-reason order documented before aggregation. Show distinct texts and exact and near-duplicate concentration. |
| Cost | Record wall time, reviewer and adjudicator hours, storage and compute, and any direct spend. |

Report the counts with both rates. A zero denominator yields an undefined
rate. These are observed snapshot rates. Reviewer agreement and unresolved
linkage quantify limits on their interpretation. A source can have positive
text-only yield and zero verified yield if edition or certification evidence
is unavailable. A finding must distinguish missing evidence from evidence
against use.

The finding records a release-specific recommendation. **Admit** when the
owner accepts observed verified coverage for the stated use and the required
edition, provenance, mapping and field-level rights are supported. **Hold**
when missing evidence or an unresolved use decision prevents admission.
**Reject** when supported terms prohibit the proposed use or observed evidence
shows the source is unsuitable. State the evidence and the affected fields
and uses. The owner makes the disposition. Stage 36 still requires its own
applicable protected-source clearance on the admitted subset.
[Stage 33 benchmark exclusions](code-text-corpus.md#benchmark-exclusion-rules)

## Deliverables and acceptance

- Pinned local source and reference artifacts, an observation and annotation
  inventory with release-scoped IDs, and the frozen candidate inventory with
  its digest, grouping rules, evidence and use scope. Keep individual firm
  records and reviewer evidence local. Publish permitted aggregate results
  and provenance in `specs/findings/`.
- A replay from the pinned artifacts and frozen annotations reproduces the
  denominators, numerators, per-code counts and diagnostics. Reconcile row
  coverage and outcome totals independently. Check that verified units are a
  subset of text-exact units, each verified unit has source and mapping
  evidence, and the per-code unit totals close to the two numerators. Check
  firm and text counts within each code because those counts can overlap
  across codes.
- Fixtures exercise hidden certification fields, descriptions with embedded
  code tokens, repeated descriptions across firms, uncertain firm links,
  mixed work-code fields, both documented and unknown editions, split
  concordances, code disagreements, copies, and empty inputs. Verify coverage
  of the full pinned inventory and all required second reviews. Record
  permission, edition, and linkage gaps even when the report can replay.

The implementation plan can choose local file formats, the reviewer interface,
the layout-specific parser and the duplicate search method. It must identify
the reviewer roles and review budget before acquisition or annotation begins,
and specify the versioned rubric, sampling seed, inventory layout, and
independent reconciliation procedure before the measured run.
