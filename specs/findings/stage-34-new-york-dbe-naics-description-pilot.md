# Stage 34 New York DBE description pilot

**Hold for Stage 36.** The owner approved the hold on December 5,
2026. The offline model review assigned an exact six-digit NAICS 2022
code based on text alone to **708 of 2,176 units (32.54%)**. The verified
pair yield was **0 of 2,176 (0.00%)**. The publisher evidence leaves the
certification entries' NAICS edition unresolved, and fitting rights for
firm-authored descriptions remain open.
[Approved design](../completed/new-york-dbe-naics-description-pilot.md)

## Snapshot rates and coverage

| Population | Units with a nonblank description | Text-only exact | Verified pair yield |
| --- | ---: | ---: | ---: |
| All measured units | 2,176 | 708 (32.54%) | 0 (0.00%) |
| Confirmed firm groups | 2,139 | 696 (32.54%) | 0 (0.00%) |
| Provisional row-level units | 37 | 12 (32.43%) | 0 (0.00%) |

The export contained 2,262 rows. Excluding 65 blank descriptions and
collapsing 21 repeated firm-description rows produced 2,176 units, with
2,089 distinct normalized descriptions and 2,130 confirmed firms. The export
provides no firm identifier. Confirmed groups use exact normalized legal name
and principal address, with 37 provisional rows reported separately. The
remaining text outcomes were 199 broader, 1,186 ambiguous, and 83 unmapped.

The local `per_code.csv` covers all 1,012 six-digit industries.
164 have text-only exact units, 848
have zero text-only exact units, and 0 have verified units.
The table shows the ten codes with the most text-only exact units, breaking
ties by ascending code. The same firms and text keys can contribute to more
than one code.

| NAICS 2022 | Title | Exact units | Distinct texts | Confirmed firms |
| --- | --- | ---: | ---: | ---: |
| 541330 | Engineering Services | 78 | 57 | 78 |
| 541611 | Administrative Management and General Management Consulting Services | 41 | 35 | 40 |
| 238210 | Electrical Contractors and Other Wiring Installation Contractors | 31 | 19 | 31 |
| 541620 | Environmental Consulting Services | 29 | 27 | 29 |
| 561612 | Security Guards and Patrol Services | 27 | 22 | 27 |
| 722513 | Limited-Service Restaurants | 20 | 20 | 19 |
| 238220 | Plumbing, Heating, and Air-Conditioning Contractors | 19 | 19 | 19 |
| 561720 | Janitorial Services | 15 | 14 | 15 |
| 541310 | Architectural Services | 14 | 9 | 14 |
| 541370 | Surveying and Mapping (except Geophysical) Services | 14 | 14 | 13 |

## Quality checks

The primary and second model passes each covered all 2,089 distinct
descriptions. They gave the same outcome, code, and candidate set for
788 descriptions (37.72%). Code-blind adjudication covered 1,301
disagreements and changed 834 primary decisions. The broader, ambiguous and
unmapped samples each produced an adjudicated missed exact label, triggering
the full second pass. Masking affected 79 descriptions. All 79 retained some
wording after masking.

By the simpler outcome-and-code comparison, the two passes agreed on
1,437 descriptions
(68.79%).
They assigned an exact label to 514
and 475 descriptions respectively, with
the same exact code on 295 descriptions.
These agreement diagnostics count descriptions before adjudication. The headline
rates count firm-description units after adjudication.

| Source or copy diagnostic | Count |
| --- | ---: |
| Recognized NAICS commodity fragments | 6,209 |
| Recognized NYSDOT work-code fragments | 41 |
| Unrecognized commodity fragments | 4,333 |
| Repeated description keys | 48 |
| Units sharing a repeated description key | 135 |
| Units with a within-source near-duplicate flag | 85 |
| Units with a reference-copy flag | 148 |
| Units with a template flag | 3 |
| Units with an unresolved wording flag | 8 |

The copy and duplication flags can overlap. The predeclared order assigns
one primary reason to every unverified text-exact unit. Unresolved edition
was the primary reason for 586 units. The others comprised 96 reference
copies, 3 templates, 6 unresolved wording cases, and 17 units without
recognized certification evidence. The certification-conflict and
unsupported-mapping categories each had zero units.

## Source and rights

The public, unfiltered CSV for New York State Unified Certification Program
product `pfeu-dsx6` was retrieved December 5, 2026. It has 2,262 records.
The publisher schema independently reports the same row count. The delivered
`Business Description` field reflects the firm's description of its primary
activity. `Commodity Code(s)` combines certified work entries. Its entry
order supplies no evidence of primary activity. The publisher view metadata
reports a December 2, 2016 row-update timestamp and an April 16, 2026 view
modification timestamp. The catalog describes the period as current. These
indicators do not establish when an entry's certification was coded or its
native NAICS edition. The pinned export defines the pilot population.
[New York directory and distributions](https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program) ·
[Publisher schema](https://data.ny.gov/api/views/pfeu-dsx6/columns.json) ·
[Publisher dictionary](https://data.ny.gov/api/views/pfeu-dsx6/files/52vKjRAxlugQptjoFJOKk7wAQjlIGLiDR9FliVBfRw4?download=true&filename=NYSDOT_Certified_DBEs_DataDictionary.pdf)

The contents of the pinned Open NY terms carry a March 8, 2013 modification
date. The Contract and Intellectual Property sections support use under the
portal's terms, subject to content-specific conditions and third-party rights.
The pilot recorded support for acquiring and retaining the published bytes,
analyzing the required fields locally, and reporting aggregate findings with
attribution. Fitting on firm-authored descriptions and field-level redistribution
remain unresolved. A printed NYSDOT guide separately identifies NAICS, NYSDOT,
and Port Authority commodity categories. The pilot recognized the NYSDOT
example codes it could establish from that guide and kept other unrecognized
entries unresolved. It retained the original text and each code fragment in
the local inventory. The parse recognized 5,952 six-digit NAICS code strings.
None of those entries carried independent edition evidence.
[Open NY terms](https://data.ny.gov/api/views/77gx-ii52/files/ef0c1840-ad54-4240-92fd-6397c49fde46?download=true&filename=OPEN-NY_20Terms_20of_20Use.pdf) ·
[NYSDOT contractor directory guide](https://www.dot.ny.gov/main/business-center/contractors/construction-division/construction-repository/Contractors_Solicitation_GFE_Guide.pdf)

## Review and classification

The local review received masked descriptions and reference excerpts from the
2022 Census manual, official index, and pinned Stage 4 national industry
inventory. The primary and second passes used separate requests and different
reference retrieval weights. The second reviewer received neither the primary
decisions nor the certification fields. The blind adjudicator saw both decisions
and the masked wording. Certification evidence was available for reconciliation
only after review freeze. The reference-copy screen then compared wording against
canonical references, published certification titles, and other descriptions.
[Review rubric](../new-york-dbe-naics-review-rubric.md) ·
[2022 NAICS Manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf)

The review used local model judgments and code-blind exact-reference matches.
A complete normalized official title or index phrase could establish a
text-only exact result when it pointed to a unique six-digit industry. Reference
copies were still subject to the independent-wording exclusion for verified
pairs. For other descriptions, the reviewers had targeted 2022 excerpts and
could use a valid 2022 code beyond the suggestions. Both passes and the
adjudicator shared the same model weights. Agreement measures consistency
under this procedure, and correlated classification errors are possible.
Eight synthetic cases checked the rubric. Directory judgments received no
independent human validation.

## Pins, replay, and cost

| Artifact | SHA-256 |
| --- | --- |
| Directory CSV | `dd1feaa45ac821825257d2ef54ef009113c06a33d8aa8b6b2fdaf12f9a3c28d3` |
| Publisher schema | `921b80880cbe0092f50bc444208d2b9067001fc828d5501121944bebba312b98` |
| Publisher dictionary | `e76bca8d103196e810a6d8e814938a93bc0042394818b88347d16589505f470e` |
| Open NY terms | `9437c849705d58df008f01fc23f404444becce6b86676adc3974f9160a4cb650` |
| Source receipt | `20536821c6141b6ba40c2b60b9dc5f68d67197aa6a63818c57597c5967c15196` |
| Preparation receipt | `db2b1348fa076c3ae47dd628a5eda35b275df95b60a6caa9f1bab896bce4d2c8` |
| Frozen review receipt | `608df677ce436d7ec582378d376f809730c3042ccf4e2b131afcac4a95b511d3` |
| Reference inputs | `2c05958c89952c9a92962ca4171c09b99ff201a06255c3a61491068709f8626e` |
| Copy and edition evidence | `e8290a59298ad6bba2db0260d7ebfb7f621e5bc2cf3c8572081dea7cf43518c2` |
| Detached measurement inventory | `527814ae2790caf2d3cbf3e9e260de51c3a8588187d355485c1532d3ad74e32a` |

The selected bundle lives at
`derived/ny_dbe/pilot/stage34_dbe_pilot_20261205_r1/` under the production data root. The frozen
software candidate was `603c831` at tree
`9f1bb53d5db926da346f70379f8d0efb860a2480`. The integration gate passed
12,794 tests. Both `verify` and the independent reconciliation returned
`equal` using the detached pin above. Replay took
155.8 seconds and independent reconciliation
took 28.3 seconds.

The operator selected the hash-pinned Gemma 4 26B-A4B model for
the offline review after timed trials. Its last synthetic calibration had
eight expected decisions in the primary role and seven in the second role. The second
role's disagreement concerned the depth of a broader food-service label.
Neither synthetic role proposed a false exact code. The selected local weights
have SHA-256 `d208665ab1cd3a69f7a9a4bc59430e8448c8093d9b06334f566ac59d6d504a03`.
Earlier model and
throughput trials are outside the frozen annotation ledger.
[Local model release](https://huggingface.co/ggml-org/gemma-4-26B-A4B-it-GGUF)

Direct spend was **$0**. Elapsed time from export retrieval to the cost
freeze was 67.6 minutes. Recorded offline processing took 0.87 hours,
including timed calibration, 0.68 hours across the primary, second, and
copy roles, and 0.19 hours for code-blind adjudication. These are process
times. Retained local storage before final measurement was 21.17 GiB,
including calibration weights and controls. Measurement took 156.7 seconds.

## Evidence needed to revisit the hold

The publisher question is whether NYSUCP can identify the NAICS edition for
each entry in the pinned export, or supply a documented revision policy and
a field that establishes the edition for each applicable record. The
rights question concerns local model fitting and subsequent release of
pairs that preserve firm-authored descriptions. → item: 36-new-york-dbe-naics-description-pilot
