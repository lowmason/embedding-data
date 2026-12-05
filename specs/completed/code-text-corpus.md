# NAICS and SOC code–text corpus

**Status: COMPLETE (2026-12-05)** · Stage 33 design approved by owner on 2026-12-05.

## Intent

Build independently sourced text pairs for training the NAICS 2022 and SOC 2018
embedders. Protect the existing ITA text benchmark and reserve a Census write-in
release to judge transfer to respondent language on both axes. The project
assigns release roles before selecting examples. The consuming projects fit and
score models under their own specifications.
[Roadmap](../naics-evaluation-data-roadmap.md#current-scope-and-work) ·
[Source review](../embedding-eval-training-sources.md)

The goals for this stage are a release register, a contract for text and code
provenance, and a reproducible exclusion policy that works within existing read
permissions. Production acquisition, per-code yield, corpus publication, model
fitting and benchmark scoring belong to later stages. The design fails if public
availability is treated as admission, if an uncertain code becomes an exact
label, or if protected text or a linked group influences model development.
[R5](../embedding-evaluation-data-spec.md#r5--industry-and-occupation-codes) ·
[R8](../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)

## Approaches and owner decision

| Approach | Trade-off |
| --- | --- |
| Reserve 2024 on both axes and make 2019 eligible for development | Keeps the newest of the three listed releases sealed and gives the pilots a route to development evidence in respondent language. Requires an overlap audit before admitting 2019. |
| Keep all Census releases reserved or on hold | Simplifies source separation and leaves the first respondent-language test to the final evaluation. Development relies on other sources and cannot directly check retrieval on that language. |

The owner chose the first approach on 2026-12-05 and kept 2009 on hold. The
reservation applies to the whole 2024 release across both axes, including records
later found ineligible for scoring. A held-out record on one axis cannot become
development input on the other. The role is fixed before example selection and
survives a Stage 40 finding of insufficient support.
[Census write-in releases](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html)

## Source-role register

The **role** controls what a release may be considered for. The **status** records
what the project has established for that use. A reservation takes effect with
the approved register. An eligible development source or training pilot still
needs a use-specific admission. Each status is scoped to a release, fields and
axis. `Hold` records a gap that could be resolved. `Reject` records a reason the
specified use fails. A release revision under the same product gets a new entry
and a decision before examples from the revision enter any split.

| Product and release | Assigned role and status | Published inputs and evidence needed | Grouping and cutoff |
| --- | --- | --- | --- |
| Census ACS public-use write-ins, **2024** workbook | **Held out** for NAICS and SOC. Reserved. Panel eligibility and evaluation read belong to Stage 40. | Respondent industry and occupation language with Census-assigned codes. Establish included fields, observation units, native editions, mapping, and applicable terms from the release and documentation. [Publisher](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html) · [Citation guidance](https://www.census.gov/about/policies/citation.html) | Protect the entire workbook and any documented linked groups. Pin the exact release before an authorized audit. Freeze panel eligibility before the scoring opening. |
| Census ACS public-use write-ins, **2019** workbook | **Development candidate** on both axes. Hold use pending rights, mappings and clearance against 2024 and other applicable protected sources. | Same evidence as for 2024, verified separately. A permitted, cleared subset may develop the retrieval procedure or select among candidates within its recorded use. Training would require a separate role decision. [Publisher](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html) | Use documented released grouping fields where available. Record unavailable links and apply the text rules below across releases and axes. Freeze admission before development access. |
| Census ACS public-use write-ins, **2009** workbook | **Hold** on both axes. | The publisher lists a separate release. Any future proposal needs its own rights and native-code evidence. [Publisher](https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html) | Keep on hold pending a recorded role decision. |
| NYS Unified Certification Program DBE directory, dataset `pfeu-dsx6` | **NAICS training pilot candidate.** Stage 34 selects and pins one export snapshot and decides admit, hold or reject. | The dictionary identifies the firm's primary-activity description and certified NAICS fields. Establish authorship evidence, vintage, association to an exact label, and field-level use rights. [Catalog and exports](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) · [Dictionary](https://data.ny.gov/api/views/pfeu-dsx6/files/52vKjRAxlugQptjoFJOKk7wAQjlIGLiDR9FliVBfRw4?download=true&filename=NYSDOT_Certified_DBEs_DataDictionary.pdf) · [Open NY terms](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52) | Group by firm across certifiers and work types where supported. Freeze export filters, snapshot identity and acquisition time before selection. Include the populated dates in the snapshot record where documented. |
| OFLC LCA public disclosure, **FY2025 Q4** reporting year-end workbook | **SOC training pilot candidate.** Stage 35 checks and pins the workbook and decides admit, hold or reject. The specific edition is a proposed starting point. | Use application `JOB_TITLE`, native `SOC_CODE`, and `SOC_TITLE` for reference-copy detection. Confirm code edition, permitted uses of application text, and released case and employer fields. [Publisher releases](https://www.dol.gov/agencies/eta/foreign-labor/performance) · [Matching layout](https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/LCA_Record_Layout_FY2025_Q4.pdf#page=1) · [DOL reuse guidance](https://beta.dol.gov/about/notices/website-content-and-publication-practices/public-domain-copyright-trademarks-patents) | Group case records and link employers where supported. Use the layout's October 1, 2024 through September 30, 2025 determination period. Keep overlapping quarterly versions together if a later proposal uses them. |
| OSHA ITA text benchmark, Stage 10 selected run | **Protected evaluation source.** Its existing validation and sealed scoring roles apply under Section 1 of the protocol. | Use the protocol's selected run and member hashes for its scoring read. An exclusion audit may need different fields and a wider universe. Apply the audit read rules below. [ITA protocol](../evaluation-protocol.md#section-1-ita-textcode-pairs) · [Stage 10 finding](../findings/stage-10-ita-establishment-targets.md) | Protect ITA descriptions under R8.4 and benchmark employer and establishment groups. Identify the exact ITA releases covered by the audit. A newly admitted benchmark revision requires a new clearance for subsequent use. |
| IPUMS USA and CPS, five selected deliveries, and other evaluation evidence under R8 | **Outside corpus admission.** Existing family-specific evaluation and selection permissions govern. | Keep the Census publisher's write-ins distinct from these deliveries. Use their own provenance, access and citation rules. [R8](../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage) · [Stage 7 finding](../findings/stage-7-ipums-extract-verification.md) | Preserve the existing split and use conditions. The corpus audit relies on approved protected projections and released identifiers, without linking to IPUMS person records. |
| Canonical and historical titles, coding indexes, and relevant manuals | **Reference for mapping and copy checks.** Register editions, fields and terms when used. | Pin the actual reference inputs. Include source-provided code titles where available. [Census code lists](https://www.census.gov/topics/employment/industry-occupation/guidance/code-lists.html) · [NAICS 2022 manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf) · [SOC 2018 reference material](https://www.bls.gov/soc/2018/) | Compare text using the frozen rule and log reference origin separately. |

If a primary pilot fails, any substitute from the source review needs a new
product and release entry, an assigned role, and evidence for admission before
example selection. A possible future experiment could generate examples from the
NAICS and SOC manuals to cover sparse codes and test distinctions between nearby
codes. Those examples would carry synthetic provenance, including manual edition,
source sections and generation configuration. A separate approval would govern
their use. They would contribute zero independent observations and would be
judged for benefit on real employer or respondent language. Only permitted inputs
could enter generation, and synthetic output would face the same benchmark
exclusions as any other training input.
[Source review](../embedding-eval-training-sources.md#7-specification-structure-and-provenance)

## Admission and provenance

1. **Record the intended use and terms.** Record access or extraction, local
   analysis, fitting or development where intended, publication of results, and
   redistribution of each released field as separate decisions. Use publisher
   terms and product or field notices with date and locator. Record each as
   supported, prohibited or unresolved and include required attribution. Public
   access supplies access evidence. An unresolved permission holds the affected
   use. A project decision to admit an input depends on that evidence and carries
   its conditions into the manifest.
2. **Pin the release.** Record publisher and product, exact artifact and layout
   locators, reference period and publication date where known, retrieval time,
   filters or export parameters, original hashes, and relevant terms and reference
   versions. Preserve original bytes when permitted. Unknown dates stay unknown.
   A release pin describes bytes. A role decision describes permitted uses. Each
   operational read names both, plus the authorized fields and the relevant
   protected inputs. Leave a missing pin pending until the authorized acquisition.
3. **Preserve the observation and the source code.** The internal observation
   record carries a release-scoped record ID, raw text, text field and genre,
   authorship, assignment authority, original code and code system and edition,
   mapping provenance, allowed uses, and grouping and exclusion status. A Census
   released row ID may be a row locator only. Published crosswalk evidence must
   support a unique detailed code and the text must describe the unit to which
   it applies. Preserve a supported candidate set or broader label distinctly.
   Unknown vintage or assignment and unmapped records stay out of exact pairs.
   Exact, broader, ambiguous and unmapped counts remain separate. Multiple DBE
   certified work types need independent evidence for an exact text pair.
4. **Freeze the candidate inventory before clearance.** Record the source snapshot
   and digest of candidate rows, the grouping and text rules, cutoff values and
   reference versions. Freeze the approved subset before any downstream use. Any
   temporal evaluation claim needs its own documented information cutoff and
   eligible inputs. Reserving 2024 establishes release-level separation only.
5. **Keep production and development admissions distinct.** A permitted pilot
   measures evidence under its recorded fields, limits and purposes. An admitted
   training source still needs the clearance below for its exact release subset.
   A development admission alone grants only the documented development use.

## Benchmark exclusion rules

### Read authority and outputs

The audit runs under repository control with a reader authorized for each
protected input. Record the purpose, operator, snapshots, verified hashes,
allowed fields and destinations before opening protected bytes. This specification
proposes the audit contract. It grants no new read of a protected input under the
existing [evaluation protocol](../evaluation-protocol.md#rules-for-every-family).
In particular, ITA's scoring read of its two named tables is insufficient
authority to use employer or establishment membership, raw descriptions, or a
sealed partition for this purpose. The minimum ITA audit inventory covers every
filing that contributed to the selected Stage 10 text bundle, including
non-headline filings, with the description and the fields needed to resolve or
flag employer and establishment groups. It also covers any further ITA text or
group inventory the applicable benchmark admits. Identify the selected bundle,
contributing releases and authenticated projection by their recorded hashes.

Before a development admission or corpus release that needs clearance, this
repository's owner records the audit reader and approves or confirms the
authorized protected inputs. The reader then authenticates those inputs and
records the minimum projection and its coverage. If the projection falls outside
current permissions, the affected use waits for explicit audit-only admission
from the authority for the affected data and protocol. This applies to the
reserved 2024 workbook as well. An approved reader can acquire and pin it for
exclusion before Stage 40 under that admission. This audit has no access to
scoring output. Stage 40 uses the same protected release pin for scoring.

Give downstream builders the cleared candidate subset and a receipt bound to the
input inventory, rule version and output digest. Publish aggregate exclusions and
limitations when allowed. Keep protected text, entity keys, text fingerprints,
similarity scores, and protected-side match identifiers within the authorized
audit. Match logs stay there. Run clearance on pinned candidates as a batch,
without an interactive query service or iterative candidate edits based on match
results. A missing input, failed pin, partial audit or incomplete receipt leaves
the requested subset uncleared.

### Group and text rules

- **Entity groups.** Link records with released stable identifiers only within
  their verified namespace, or with a documented cross-source match using
  corroborating fields at the same entity level. Use ITA's supported employer
  and establishment keys and flags under the approved projection. Preserve the
  distinction between an establishment and its employer. Names alone do not
  establish identity. Record `linked`, `possible`, `unlinked after check`, and
  `linkage unavailable` distinctly. Hold a candidate with an unresolved plausible
  link to a protected group. A source with no compatible released identifiers
  stays explicitly unassessed for that entity comparison. It can support a
  documented text-and-release claim if the text audit passes and the admission
  accepts the linkage limit. It cannot support an entity-disjoint claim. For
  Census write-ins, verify available grouping fields and use no inferred person
  links to the five IPUMS deliveries. Keep all fields from a documented shared
  observation group together, including across axes.
- **Exact duplicates.** Preserve raw text. Use Unicode NFKC, case folding and
  whitespace collapse and trimming for exact keys, as in the ITA description
  key. Ignore empty keys. Compare text across releases, axes and code labels.
- **Near duplicates.** The proposed first cutoff is Jaccard similarity of at
  least 0.80 on sets of character trigrams, for keys of at least eight normalized
  characters on both sides. Before making trigrams, replace each run of
  non-alphanumeric characters with one space and collapse and trim whitespace.
  Equal nonempty keys after this second normalization also count as matches,
  including short keys. Confirm boundaries and short-text behavior on synthetic
  fixtures and eligible development examples before any protected read. An
  optimized search must recover all pairs at the declared cutoff. Record the
  normalization and algorithm version. These choices specify an operational
  copy screen whose miss rate is unknown. Revise them only with development
  evidence, then freeze a new rule version and repeat clearance before use.
- **Reference copies.** Apply the exact and near-copy checks against the pinned
  title, definition and index entries. Record taxonomy and syndicated template
  flags. Exclude classified copies and templates from the independent-text
  corpus and report their counts. Preserve reference text provenance where the
  reference itself is legitimately used for mapping or defining label space.
- **Combined exclusions.** Form connected groups from confirmed entity links and
  text matches across the admitted candidate and protected inventories. Any
  group touching a protected record is excluded from development and training.
  An unresolved plausible protected-entity match holds the affected candidate
  group. Run protection against the entire in-scope protected release or audit
  inventory before selecting examples, including rows outside the final scoring
  panel. Keep the remaining groups together through splits and later sampling.
  Apply the exclusion to fitting, curriculum, prompt or example construction,
  hard-negative mining, thresholds, tuning and selection. Preserve the ITA
  validation use already assigned in its protocol. For new development of a
  model intended for the 2024 panel, apply the 2024 group exclusions before
  it sees any validation evidence.

Clear each independently released corpus against its applicable protected
inventory. Its receipt covers exactly those candidate inputs. Before a model
lineage, including a shared two-axis model, uses multiple cleared inputs for
training or development, clear their union against the protected inventory.
Include 2019 if it participates in that lineage. Links through another input can
reach a protected record even when each input passed separately. A change to the
union requires fresh clearance before joint use. Independent releases can still
proceed on their own receipts.

### Prior exposure and the 2024 evaluation panel

Stage 40 needs lineage for each frozen model and reference it will compare,
including documented fitting, prompt examples, tuning and selection inputs.
This includes existing authorized ITA validation and any taxonomy text that
served as input, where applicable. Check the full reserved inventory against
those inputs before an evaluation opening. For prior exposure that predates
clearance, exclude matching 2024 groups from the independent comparison for
every arm. Sharing a canonical label alone leaves the query eligible under this
check. An exact or near copy of taxonomy text that an arm used is grounds for
exclusion. A group excluded from scoring stays reserved. Record the effect on
eligible coverage with the frozen comparison.
Keep known limits of upstream model provenance explicit. If required project
lineage or the authorized comparison cannot be established, withhold the
affected independent claim. Use the resulting panel for the frozen comparison
only and keep its excluded groups and protected inputs away from model selection.

### Verification evidence

Record candidate and protected inventory identities, the audited fields and
coverage for each source comparison, normalization and rule versions, cutoffs,
aggregate counts by exclusion reason, linkage status and mapping outcome, and
the digest of the cleared output. The same pinned inputs and rule must yield
the same cleared candidate inventory in an independent replay. Verify zero
eligible groups intersect the protected groups under the measured checks.
Exercise exact matches across different IDs, linked employers with different
wording, a near-copy at the cutoff, short normalized text, a transitive chain
across axes, uncertain and unavailable linkage, and refusal on missing authority
or a changed pin using synthetic fixtures in the stage that implements each
check. State release and field limits with the result.

## Rollout

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 33 — on plan completion, tick the stage and re-validate later stages against what shipped.

Stage 33's exit is an approved corpus specification and source-role register with
the preselection and read-authority contract above. Stages 34 and 35 pin and
measure their respective candidates, with 2019 development considered only if
its separate admission and clearance pass. Before either development use or
production clearance, this repository's owner settles the needed ITA and 2024
audit-only access with the relevant authorities. Stages 36 and 37 enforce the
exclusion contract and publish the applicable audit receipt with their corpus
inventories. Stage 40 consumes those receipts and the frozen comparison lineage,
qualifies the reserved 2024 evidence for each supported axis, and records its
evaluation-only protocol and reporting unit before scoring. A gap in eligible
support produces a finding. The later builders choose storage formats and
implementation details within this contract.
