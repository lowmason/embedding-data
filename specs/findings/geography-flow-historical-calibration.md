# Historical calibration inputs for the geography flow judge

**Owner decision, 2026-12-01.** Qualify the 2015 public primary-job flows
and the 2014 destination jobs counts with all 1,004 domestic workplace PUMAs
available to every included origin. Use the previously selected 2024 QCEW
measure for predictions on the 2023–2024 judging panel. The historical flow
mapping reaches every destination. Published 2014 jobs counts cover 1,003.
The owner will review the concrete prediction package before fitting and
decide separately on admission to the judge. [Consumer spec](../geography-flow.md#public-sources-for-the-prediction-package)

## Historical flows and eligible destinations

Use the LODES7 `JT01` origin–destination files for 2015. For each of the
50 workplace states and DC, `main` covers same-state residences and `aux`
covers residences in other states. Every uncompressed CSV matched its
published SHA-256. Each row carries creation date 2019-08-26. The 102 files
contain 115,908,277 distinct home–work block pairs with positive primary
jobs in `S000`. Workplace state and residence partition were verified for
every row. [File checksums](geography-flow-2015-lodes-od.sha256) ·
[Census archive notes][archive] · [File layout][layout]

Trace each 2010 block through every listed 2010–2020 intersection, including
pieces across state lines. The 51 archives contain 12,603,381 intersections
for 11,078,297 distinct historical blocks. Land and water each reconcile
separately to the old block area. Map new blocks through their census tract
to a residence PUMA and through the IPUMS composition to a workplace PUMA.
Accept an endpoint when every piece agrees on a single PUMA for its role.
[Census block relationships][blocks] · [Tract to residence PUMA][tracts] ·
[Residence to workplace PUMA][roles] · [Geography checksums and counts](geography-flow-2015-block-map.json)

| Residence PUMA | Workplace PUMA | Block pairs | Primary jobs |
| --- | --- | ---: | ---: |
| Unique | Unique | 115,502,445 | 127,634,413 |
| Ambiguous | Unique | 293,985 | 340,050 |
| Unique | Ambiguous | 110,894 | 122,677 |
| Ambiguous | Ambiguous | 953 | 1,371 |
| Total | | 115,908,277 | 128,098,511 |

The uniquely mapped jobs (99.6377%) reach all 2,462 residence PUMAs and all
1,004 workplace PUMAs. All 464,098 unresolved jobs came from ambiguous
assignments. The residence is ambiguous for 341,421 jobs. Among jobs with
a known residence PUMA, 122,677 have an ambiguous workplace. That loss affects
2,337 origins. The largest share within a known origin is 2,212 of 54,822
jobs (4.035%) in North Carolina `37/01400`. Rhode Island has the lowest
share resolved at both ends when grouped by source residence state (98.675%)
or by source workplace state (98.770%). The Connecticut pilot counts were
reproduced in both partitions, with all 1,567 unresolved jobs ambiguous at
residence only. An independent calculation from the original compressed CSVs
reproduced the national joint statuses and state totals. Evaluate the
concentration of these losses when reviewing the proposed fit.
[National, state and partition counts](geography-flow-2015-coverage.json) ·
[Known-origin denominators and destination losses](geography-flow-2015-origin-loss.csv)

The coverage receipt uses the original block's state for each state total
and counts a job as mapped only when both ends resolve uniquely. In the
origin-loss CSV, `origin_id` is the two-digit state plus the five-digit
2020 residence PUMA, including leading zeroes. Its denominators include
every pair or job with that known origin, including those with an ambiguous
workplace. A zero loss indicates that every destination for that origin
resolved. Both receipts describe the public historical source.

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
source file with a February 2018 modification date. Availability of these
exact bytes at the start of the second quarter of 2015 is unverified. [2014 BLS county file][bls14] · [BLS publication history][publication]

| Public source check | Result on the candidate registry |
| --- | --- |
| 2014 QCEW county totals, all industries and ownerships | Disclosed, positive totals for all 999 PUMAs outside Connecticut. Use the historical codes for Kusilvak and Oglala Lakota, the former Valdez-Cordova area wholly within one workplace PUMA, and combined Maui and Kalawao once. Exclude unknown counties. |
| 2014 Connecticut QCEW town totals | The state's published all-industry series has positive totals for 168 of 169 towns. Mapping whole towns through planning regions completes four of the five Connecticut workplace PUMAs. Exclude unknown-town entries. |
| Remaining destination | Colebrook belongs to workplace PUMA `09/20100`. Its all-industry count is absent from the state series and explicitly withheld in the archived workbook. A public, disclosure-cleared 2014 aggregate covering the PUMA, or disjoint component areas covering it, would close this gap. |
| Same-year alternative | The 2015 BLS county file also withholds Adams County, Iowa, a component of `19/01800`. Switching to 2015 leaves a second missing destination after the Connecticut town check. |

These counts establish availability under the historical reporting codes.
The Alaska and South Dakota renames preserve assignment, the two successors
to Valdez-Cordova lie in the same workplace PUMA, and the earlier Petersburg
and Bedford reorganizations reconcile. One known cross-PUMA uncertainty is
the North Carolina–South Carolina boundary clarification, effective
2017-01-01. The law addresses businesses whose jurisdiction could change.
County totals do not identify how many 2014 jobs would move. The prediction
package needs to state its treatment of that uncertainty. [Census county changes][county-changes] ·
[South Carolina Act 270][carolinas]

The 2014 BLS CSV SHA-256 is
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

### Outstanding regional count and approval

Workplace PUMA `09/20100` matches the 21 towns of the Northwest Hills
Planning Region (FIPS `09160`). The regional council's 2016 profile includes
a 2014 town jobs chart and lists several economic sources. It gives neither
a region-wide QCEW total nor a chart-specific definition. The published
Torrington and Litchfield entries differ from the state's QCEW series.
The public sources reviewed therefore leave this region unresolved.
[State town crosswalk][town-map] · [Council profile, printed page 9][ct-profile] ·
[State release metadata][ct-meta]

**Owner decision, 2026-12-02.** The owner declined email outreach to the
Connecticut Department of Labor. The Northwest Hills count remains open.
A qualifying public source must establish the disclosure-cleared 2014
annual-average employment total across all industries and ownerships at
identified worksites in the 21 towns, and document its vintage and treatment
of unlocated jobs. Keep the suppressed town cell unavailable. The full-frame
fit awaits that source and review of mapping loss, geographic comparability,
artifact, endpoint features, representative points and calibration procedure.
Opening r5 remains a separate upstream decision. [Connecticut DOL Office of Research][ct-research] ·
[Owner decision home](../geography-flow.md#owner-review-and-decision-homes)

[archive]: https://lehd.ces.census.gov/applications/help/onthemap/data_notices.html
[layout]: https://lehd.ces.census.gov/data/lodes/LODES7/LODESTechDoc7.5.pdf
[blocks]: https://www2.census.gov/geo/docs/maps-data/data/rel2020/t10t20/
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
[tracts]: https://www2.census.gov/geo/docs/maps-data/data/rel2020/2020_Census_Tract_to_2020_PUMA.txt
[roles]: https://usa.ipums.org/usa/resources/volii/puma_migpuma1_pwpuma00_2020.xls
[county-changes]: https://www.census.gov/programs-surveys/geography/technical-documentation/county-changes.2010.html
[carolinas]: https://www.scstatehouse.gov/sess121_2015-2016/bills/667.htm
[ct-profile]: https://web.archive.org/web/20240731203630/https://northwesthillscog.org/wp-content/uploads/2016/11/NHCOG-Regional-Profile-11-8-16-online.pdf#page=7
[ct-research]: https://portal.ct.gov/dolresearch/about-us
