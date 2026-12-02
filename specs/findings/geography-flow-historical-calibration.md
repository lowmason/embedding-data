# Historical calibration proposal for the geography flow judge

**2026-12-01 · Proposed for owner review.** The proposed fit uses the distance-and-jobs reference and
the directed predictor with published 2015 LODES primary-job flows and 2014
covered payroll employment as the historical measure of destination size. Keep all
1,004 domestic workplace PUMAs available to each included origin. The public jobs
inputs provide complete counts for 1,003 destinations. A national fit awaits the
last count, validation of the national flow mapping and review of the concrete
prediction package. The approved 2024 QCEW measure applies when predicting for the
2023–2024 judging panel. [Consumer spec](../geography-flow.md#artifact-endpoint-map-and-prediction)

## Historical flows and eligible destinations

Use the LODES7 `JT01` origin–destination files for 2015. For each of the 50
workplace states and DC, `main` covers in-state residences and `aux` covers
out-of-state residences. The archive lists all 102 files with an August 28,
2019 modification date. The publisher's checksums identify the **uncompressed**
CSVs. Both Connecticut payloads matched. The other 100 have published
checksums and still require payload verification. A missing file or failed
checksum stops the national fit. [File checksums](geography-flow-2015-lodes-od.sha256) ·
[Census archive and release notes][archive] · [File layout][layout]

Use the independently defined 2020 workplace registry for every origin, including
within-area destinations. Map 2010 home and work blocks through **all** relevant
2010–2020 block intersections, including pieces in neighboring states. Accept
an endpoint when the pieces cover the old block and agree on the typed 2020
residence or workplace PUMA for that role. Count each unique published block
pair once using `S000`. Reconcile input jobs to mapped and unresolved jobs by
partition, state and reason. Report unknown-origin mass separately and
destination mapping losses by known origin. National mapping loss and its
concentration still need measurement and owner review. The Connecticut pilot
covers workplaces in that state. [Block relationships][blocks] · [Connecticut pilot][pilot]

For the proposed conditional likelihood, a mapped cell contributes its released
job count times the log of its predicted share. Keep the entire choice set in
each model denominator even where a covered file contributes no positive count.
Count unresolved jobs in the mapping audit. Fit the reference
first, hold its coefficients fixed, then fit the shared directed term on the same
data. Freeze feature preprocessing and the treatment of rank deficiency or an
unbounded fit before estimation. The later ACS evaluation keeps its own published
denominators and missing-cell rules. [LODES tabulation, §6.2][methods] ·
[Approved prediction and denominator](../geography-flow.md#original-denominator)

## Historical jobs coverage

Use the same QCEW concept as the approved prediction input, measured in 2014.
The preceding year's jobs give a retrospective size measure. BLS lists the
source file with a February 2018 modification date. This proposal makes no
claim that those exact bytes were available at the start of the second quarter
of 2015. [2014 BLS county file][bls14] · [BLS publication history][publication]

| Public source check | Result on the candidate registry |
| --- | --- |
| 2014 QCEW county totals, all industries and ownerships | Disclosed, positive totals for all 999 PUMAs outside Connecticut. Use the historical codes for Kusilvak and Oglala Lakota, the former Valdez-Cordova area wholly within one workplace PUMA, and combined Maui and Kalawao once. Exclude unknown counties. |
| 2014 Connecticut QCEW town totals | The state's published all-industry series has positive totals for 168 of 169 towns. Mapping whole towns through planning regions completes four of the five Connecticut workplace PUMAs. Exclude unknown-town entries. |
| Remaining destination | Colebrook belongs to workplace PUMA `09/20100`. Its all-industry count is absent from the state series and explicitly withheld in the archived workbook. A public, disclosure-cleared 2014 aggregate covering the PUMA, or disjoint component areas covering it, would close this gap. |
| Same-year alternative | The 2015 BLS county file also withholds Adams County, Iowa, a component of `19/01800`. Switching to 2015 leaves a second missing destination after the Connecticut town check. |

These availability counts use historical reporting codes and whole-area
composition. The package still needs to audit historical boundary changes
that could move workplaces across PUMAs. The 2014 BLS CSV SHA-256 is
`3b0793bc5a047804899d6b6c06e9efd88491845fd4193632fdfc420df6578e13`.
The 2014 Connecticut town extract below has SHA-256
`2a20c3c323d24480c93dd9aa8e53248bde50bd17a7faa823468798faac22ec79`.
Select `naics2=00` and read `annavgemp`. The state extract supplies the town
counts above. It publishes a Warren total. The archived workbook marks both
Warren and Colebrook as withheld. The state portal dates its last row update
to May 2017 and its view update to August 2024. [Release metadata][ct-meta]
[State extract][towns] · [Archived workbook][workbook] · [Census town crosswalk][town-map] ·
[IPUMS workplace composition][ipums] · [2015 BLS county file][bls15]

## Population and owner decision

A LODES primary job links one worker's residence to the employer worksite
associated with their highest-earning job. The program cannot identify who
traveled to that worksite, so deleting within-area flows would also delete
genuine commutes and would leave some remote workers in cross-area flows.
Retain within-area jobs and describe the calibration outcome as employer-linked
primary jobs. The ACS judge concerns at-work civilian non-home commuters.
Self-employment coverage, federal occupation suppressions in 2015, residence
synthesis and workplace imputation also affect the comparison. QCEW and LODES
share employer-record inputs. Source independence from the ACS judge requires
review of the full artifact, covariate and calibration lineage. [Census methods][methods] ·
[Federal employment exclusions][federal] · [Census commuting FAQ][faq]

**Recommendation.** Carry the full-frame design and the stated population
difference forward for qualification. Obtain a published, disclosure-cleared
aggregate for `09/20100` before a full-frame fit. Keep withheld employment
unavailable. A fallback for separate approval would condition the historical fit
on destinations among the 1,003 with complete jobs counts, excluding the other
destination from both historical counts and normalization. That estimates shares
conditional on that restriction and would require justification for applying
the fitted coefficients to all 1,004 judging destinations. The native artifact,
endpoint features, representative points, fit and upstream admission still
require their respective reviews. [Owner decision home](../geography-flow.md#owner-review-and-decision-homes)

[archive]: https://lehd.ces.census.gov/applications/help/onthemap/data_notices.html
[layout]: https://lehd.ces.census.gov/data/lodes/LODES7/LODESTechDoc7.5.pdf
[blocks]: https://www2.census.gov/geo/docs/maps-data/data/rel2020/t10t20/
[pilot]: ../geography-flow.md#public-sources-for-the-prediction-package
[methods]: https://www2.census.gov/library/working-papers/2025/adrm/ces/CES-WP-25-52.pdf
[bls14]: https://data.bls.gov/cew/data/api/2014/a/industry/10.csv
[ct-meta]: https://data.ct.gov/api/views/7zu6-8dcr
[publication]: https://www.bls.gov/news.release/archives/cewqtr_09072016.htm
[towns]: https://data.ct.gov/resource/7zu6-8dcr.csv?year4=2014&naics2=00&%24limit=1000&%24order=towncode
[workbook]: https://github.com/CT-Data-Collaborative/employment-by-industry/blob/85549724695782d3757c036e48fed69989c84049/raw/town/TownEmp2014_NAICS2.xls
[town-map]: https://www2.census.gov/geo/docs/reference/ct_change/ct_cou_to_cousub_crosswalk.txt
[ipums]: https://usa.ipums.org/usa/volii/20pwpuma.shtml
[bls15]: https://data.bls.gov/cew/data/api/2015/a/industry/10.csv
[federal]: https://lehd.ces.census.gov/doc/help/onthemap/LODESDataNote-FedEmp2015.pdf
[faq]: https://lehd.ces.census.gov/applications/help/onthemap/faqs.html
