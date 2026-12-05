# Stage 34a Arizona DBE documentation checkpoint

**2026-12-05 · Documentation Hold for the AZ UTRACS DBE search-results export**

ADOT documents an Excel export route and the Arizona Unified Certification
Program (AZUCP) documents how certification records reach the directory.
The public documentation leaves material gaps in the delivered schema,
firm authorship, per-entry NAICS edition and terms for the proposed uses.
The pilot gate remains closed. Text-only exact rate and verified pair yield
are both **unavailable**. Arizona remains the candidate on Hold under the
approved gate. The owner directed the screen to proceed without outreach.
[Approved design](../stage-34a-dbe-source-qualification.md#documentation-gate) ·
[Plan 37, Task 1](../plans/37-stage-34a-dbe-source-qualification.md#task-1-screen-the-documented-export-and-obtain-the-owners-disposition-or-clearance-to-plan-its-intake)

**Owner working assumption, 2026-12-05.** Proceed on the assumption
that one AZ UTRACS DBE export contains firm-entered business descriptions
and the corresponding certifier-assigned NAICS entries linked to the
same firm. Use that assumption to focus the publisher questions. The
export's field provenance, native code edition and use permissions
still require evidence under the documentation gate.

## Export and field evidence

The candidate is the Excel export of DBE search results from ADOT's Arizona
Unified Transportation Registration and Certification System (AZ UTRACS).
The proposed role is a NAICS training pilot candidate for a single release.
Its scope is active AZUCP DBEs, with further limits only through documented
fields or publisher-supported filters. The wider portal also
lists other firms. The exact release or as-of definition, format extension,
settings, coverage and expected row count remain pending. Export bytes,
retrieval timestamp and SHA-256 are pending authorized acquisition.

| Requirement | Public evidence and its scope | Gap for the proposed export |
| --- | --- | --- |
| Export and population | The May 2026 manual documents a DBE quick search, an Excel search-results export, and sign-in and CAPTCHA requirements. It describes customizing the columns displayed on screen. ADOT's July 2026 guidance describes active DBE listings following Arizona reevaluation. The October 26 notice describes revised federal reevaluation deadlines. [Manual, pp. 10–13](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=10) · [ADOT reevaluation guidance](https://azdot.gov/business/small-business-and-workforce-development/dbe-final-rule-ifr-information) · [AZUCP October notice](https://azdot.gov/sites/default/files/2026-11/ADOT%20Final%20Rule%20%26%20FAQ%20Updates%20_%20AZUCP%20DBE%20Certification%20Notification.pdf#page=1) | No published schema or equivalent confirmation for the DBE Excel file was located. Need the exact DBE/status filter, coverage and as-of semantics, row grain, delivered columns, and whether display customization also restricts the file. |
| Field linkage and scope | The May 2026 manual shows separate Business Description, AZ UTRACS Number, certified-NAICS and work-category search options. The signed 2024 AZUCP operating procedures say ADOT maintains the directory, B2GNow supplies directory information, and the directory includes applicable NAICS codes. Its minimum directory fields include firm and contact information. [Manual, pp. 11–12](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=11) · [Operating procedures, Directory Maintenance](https://azdot.gov/sites/default/files/2025-01/CompleteAZUCP_12_09_24.pdf#page=11) | Need the export headers and association between description, firm and certification. Confirm which identifiers are stable within their namespace, which fields are available for grouping and masking, and whether a restricted export can omit unneeded contact fields. |
| Description authorship | ADOT's undated registration quick tips describe a searchable free-text Firm Description that companies complete during registration. The May 2026 manual documents the separate Business Description search and directs certification corrections to the certifier. Federal rules also provide for a certifier-supplied description of certified work in certain cases. [Registration quick tips, items 1 and 5](https://apps.azdot.gov/files/beco/AZUTRACS/az-utracs-quick-tips-registration.pdf#page=1) · [Manual, pp. 11 and 19–20](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=11) · [49 CFR 26.31(b)](https://www.ecfr.gov/current/title-49/subtitle-A/part-26/subpart-B/section-26.31) · [49 CFR 26.73(a)(2)](https://www.ecfr.gov/current/title-49/subtitle-A/part-26/subpart-D/section-26.73) | The registration guide strengthens the lead. Need evidence linking that input to the delivered wording and identifying its scope, any agency edits, generated labels or inserted narratives. Mixed fields need a documented discriminator. |
| Code assignment | The signed 2024 procedures identify ADOT, Phoenix and Tucson as certifiers. For interstate applications, they describe verification of active certification in the jurisdiction of original certification. Federal rules tie certified codes to specific work types and allow multiple codes. These sources establish the program-level assignment path. [Operating procedures, agency jurisdictions and application process](https://azdot.gov/sites/default/files/2025-01/CompleteAZUCP_12_09_24.pdf#page=1) · [49 CFR 26.73(a)](https://www.ecfr.gov/current/title-49/subtitle-A/part-26/subpart-D/section-26.73) | Confirm the export fields that identify certified entries and distinguish them from search, registration and work-category values. Need the authority and observation link for each eligible entry, including how Arizona receives or confirms interstate entries. |
| Native NAICS edition | Section 26.73(a)(3) calls for codes to be kept current. The Arizona documentation describes certification maintenance and reevaluation. Neither supplies an edition or an edition-migration rule for the Excel export. Daily directory updates describe publication cadence. [49 CFR 26.73(a)(3)](https://www.ecfr.gov/current/title-49/subtitle-A/part-26/subpart-D/section-26.73) · [Operating procedures, Directory Maintenance](https://azdot.gov/sites/default/files/2025-01/CompleteAZUCP_12_09_24.pdf#page=11) · [ADOT reevaluation guidance](https://azdot.gov/business/small-business-and-workforce-development/dbe-final-rule-ifr-information) | Need the applicable edition, or a documented migration rule with an exported marker that identifies covered codes, older entries still in use and interstate entries. An evidence-cleared subset would need an explicit selector. |

ADOT also lists a certified-firm report by work category under its special
reports. The page describes access through specific administrative or
compliance roles. The screen found no eligible alternative export on that
page. Its report listing supplies no evidence about the Excel delivery.
[AZ UTRACS special reports](https://azdot.gov/az-utracs-reports)

The follow-up checked ADOT's contract resources as a possible source of a
release specification. The resource labeled 2025 DBE Program Plan
redirects to a guides page that lists the 2017 plan. The 2017 plan
describes assignment of certified NAICS codes and use of the Census
lookup. It supplies historical context for assignment, with the edition
and layout of the current export still open.
[ADOT resources](https://azdot.gov/business/small-business-and-workforce-development/lpasubrecipient/resources-guidelines-and-policies) ·
[ADOT guides and policies](https://azdot.gov/business/small-business-and-workforce-development/dbe-contract-compliance/guides-and-policies-dbe-management) ·
[2017 DBE Program Plan](https://azdot.gov/sites/default/files/2019/06/dbe-program-plan.pdf#page=63)

## Use-specific permissions

The May 2026 manual documents agreement to account terms and a manual
export path. The applicable account and export terms were not available
in the public documentation reviewed. ADOT's undated website disclaimer
reserves rights, including distribution, for information provided by that
site. Its general privacy statement discusses disclosure of public records.
Applicability of either page to the exported fields and underlying firm
text remains unresolved. The available evidence supplies no confirmed
prohibition for this exact export and proposed use.
[Manual, pp. 11–13](https://apps.azdot.gov/files/beco/AZUTRACS/arizona-utracs-user-manual.pdf#page=11) ·
[ADOT disclaimer](https://azdot.gov/disclaimer) ·
[ADOT privacy statement, Information You Provide](https://azdot.gov/privacy-statement)

| Proposed use | Fields or outputs | Decision |
| --- | --- | --- |
| Access and extraction | Every delivered field and record | Unresolved for this scope. The export route is documented, but its account or export conditions and full delivered projection need confirmation. |
| Retention | Every delivered field and record, including any included contact fields | Unresolved. Need applicable retention conditions for all bytes or a publisher-supported restricted file with its own terms. |
| Local analysis and annotation | Firm description, certified entries and the minimum authorized grouping and masking fields | Unresolved. Need field use and reviewer-access conditions. |
| Aggregate publication | Counts, rates, coverage, losses and cost | Unresolved. Need publication and attribution terms for the planned aggregates. |
| Fitting | Eligible firm-authored wording paired with verified labels | Unresolved. Need fitting permission applicable to the underlying text. |
| Redistribution | Eligible verbatim descriptions, NAICS labels and approved provenance fields | Unresolved. Need permission for each proposed released field and any third-party terms and attribution. |

The screen records public documents by publisher URL, version or checked
date, and section. It retains no publisher artifact copies in the repository.
Export terms and response artifacts can be pinned when received and retention
is supported. No raw directory rows were part of the screen.

## Intake checkpoint

The documented Excel route cannot yet be mapped to the Stage 34 intake.
That intake expects a pinned CSV, a Socrata-style column schema and a
delimited New York commodity field. The Arizona manual establishes no
equivalent delivered layout, join, or code encoding. Keep the intake contract
pending the documentation decision. The Stage 34 blind review and measurement
contracts remain available if a later export clears the gate.
[Stage 34 intake](../../src/embedding_data/dbe_pilot_source.py) ·
[Plan 36, Task 5](../plans/completed/36-new-york-dbe-naics-description-pilot.md#task-5-run-the-measured-pilot-and-record-the-disposition)

The owner subsequently authorized implementing the pilot with synthetic
fixtures under the working field assumption. The fixture implementation
uses its own worksheet and layout identity. It exercises the documented
sampling and review rules, detached replay, and independent reconciliation
from the synthetic workbook. One test generates 201 eligible units, reviews
200, and confirms 200 verified pairs against synthetic references. It also
checks that the independent reconciler rejects rehashed changes to the
sample and per-code counts. These checks measure software behavior.
[Plan 37 synthetic workbook contract](../plans/37-stage-34a-dbe-source-qualification.md#synthetic-workbook-contract)

## Questions for owner routing

Proposed routing is ADOT AZ UTRACS Technology Support for the delivery
schema, and the ADOT DBE Certification team for certification interpretation.
Ask ADOT to identify the authority for the export terms and permission in
underlying firm-authored text. Request documentation or an empty schema for
the same export throughout. [ADOT Small Business and Workforce Development contacts](https://azdot.gov/business/small-business-and-workforce-development/contact-us)

1. Which current publisher-supported Excel route and exact settings export
   active AZUCP DBEs, including status handling under the July and October
   2026 guidance? Can you provide an empty header or data dictionary showing
   the format, grain, as-of date, coverage, certification status and firm
   and certification keys? Does this route deliver Business Description and
   certified NAICS together, and can the delivered file omit contact fields?
2. What source field populates the exported Business Description? Is the
   wording submitted by a firm contact, and does it describe the firm,
   its primary activity, or a certified work entry? If any wording is
   edited by a certifier, supplied as a certified-work narrative, or
   generated from a code, category or template, which exported field or
   marker identifies the affected text or record?
3. Which export fields identify the assigning or confirming certifier and
   the native edition of each certified NAICS entry? How do the rules cover
   carried-forward, reevaluated, expanded and interstate certifications?
   If editions vary, what dated migration policy and exported selector
   identify a fully supported subset?
4. Which dated account, export and field terms apply to this delivery?
   For all delivered bytes, may the project extract and retain the file?
   For the proposed fields, may it annotate locally, publish aggregate
   results, fit an embedder and redistribute a dataset containing verbatim
   firm descriptions paired with NAICS labels and approved provenance?
   Which conditions, attributions or third-party permissions apply to
   each use? If scope is narrower, is there a publisher-supported
   restricted export that fits it?

Reopen when the publisher's documentation or written response supports
the exact eligible export, field provenance, assignment and edition, and
required uses. An established lack of an eligible export or terms that
rule out the required use triggers the North Dakota fallback. The Hold
supplies no Stage 36 input. Pilot acquisition requires separate
authorization after the gate clears. [Owner decisions](../stage-34a-dbe-source-qualification.md#disposition-and-owner-decisions)
