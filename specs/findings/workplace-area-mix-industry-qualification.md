# Independent ACS workplace industry area-mix qualification

**2026-12-01 · `waiting`.** The frozen D9 text table matches its receipt and
covers all 1,012 official U.S. NAICS 2022 leaves. Qualification still needs
complete encoder and selection lineage, an authorized independent workplace
development outcome and covariates, a frozen predictor and matched reference,
and approved category and workplace mappings. The reviewed shared protocol
has no entry admitting this industry panel. The r5 bundle stayed unopened.
[Consumer decision home][consumer] · [Pinned O20 read conditions][o20] ·
[Shared protocol][protocol]

## Scope and published evidence

The industry product is
`62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48`
(`acs` / `area_mix` / `observed` / `civilian_employed:strict` /
`annual-core-2023-2024` / `forward_share`). It compares
`acs_industry_category` in `acs-naics2022-puma2020` within each native
2020 `work_migration_puma` in the workplace role. The observed numerator
and denominator concern at-work civilians with a usable observed industry,
an applicable domestic workplace and valid non-home transportation, under
the strict source-allocation policy. Temporarily absent workers, home
workers, unavailable workplace and transportation, and required allocation
evidence failing the strict policy fall outside this comparison. Shares
remain ratios of pooled masses with their published denominators and
`size_gate_pending`. Omitted cells remain missing.
[Consumer scope][scope] · [Stage 9 product contract][targets]

The committed IPUMS USA ACS Stage 28 aggregates give 161,478 published shares
and 22,207 retained shares, with 1,974,424 published and 1,381,269 retained
unweighted supporting records counted with multiplicity. The screen requires
a defined positive share, `n_unweighted ≥ 1`, positive replicate SE and
`se / value ≤ 0.30` at stored precision. Before mapping and order resolution,
1,004 of 1,004 workplace PUMAs have two or more retained alternatives. The
consumer requires 904 of all 1,004 published PUMAs at each of the common
mapped-pair and resolved-pair checks. Those two counts, finite common score
support and agreement are unknown. The public aggregate informed the
qualification review only. [Stage 28 finding][stage28] ·
[Committed aggregate receipt][receipt]

## Representation and lineage

| Evidence | Reviewed result or outstanding check |
| --- | --- |
| Frozen D9 export | The local `checkpoints/plan9_exit/text_only.parquet` file is 4,108,773 bytes with SHA-256 `f4fb4f574f880c940ee8cf44c7f86615638e59f113b527d0b86973cd45ba32ff`. Its recomputed matrix fingerprint is `8941df995d7f1bfe39a79b0349a1771e73083e2cdda131b16344845210a1cbda`. The 2,125 unique string codes have 384 finite Float64 coordinates each. The sidecar hash `bd21c628d06b96c8a0ffe1318c18f81199cb00ca8862560dbdb8dc57887ea05e` also matches the economic read's separate receipt. [D9 receipt][d9] · [Economic receipt][economic] |
| Frozen codebook | The exact public-taxonomy member `naics_codebook.parquet` of `301cce28-539c-42ea-8781-496bbdcf511c` hashes to `0f9e61343e673540e1e18ecc5581618be099c5d79531b68153496bf982d6e96d`. Ordered code-ID/code fingerprint `4662b826d0166eab27b20890ce7463edc60f34082297772bdcebb3d04c6d3f04` matches the committed record. Exactly the same code set appears in D9 and its descriptions. All 1,012 official 2022 leaves match with no extras or omissions. The only differing strings across the entire hierarchy use the embedder's sector keys `31`, `44` and `48` for the official ranges `31-33`, `44-45` and `48-49`. The official structure workbook rehashes to `217c9e0d4d74e7517bc288f5f308b73aa0de5ee787976a6dd222412be28ada22`. [Codebook receipt][book] · [Official NAICS structure][structure] |
| Text and transformations | Local `data/naics_descriptions.parquet` rehashes to `fe8c54e36efb7470e46122c0071e16c03c3dba1c909073c84c91ec998a0fdc36`. The committed index roles and window summaries rehash to `05099381db725244b54ee263222933568f82fd5b212064697e8c7b2cfa6e8a3a` and `dd425eb5ef9a7fa2be1b2e821c02f1b036f74f6ec503ff2fa70256ea7808a9a0`. Their documented inputs are the Census 2022 U.S. codes and titles, descriptions, cross-references and index examples. The historical receipt pins all four originals. Local Downloads access blocked fresh byte checks of those originals. The pinned export reads unmarked title, description, exclusion and example channels, substituting extractive summaries for over-window channels at 128 tokens. It pools tokens under an attention mask, then averages the present channels. The codebook inputs are national taxonomy text with no worker cohort or place footprint. [Text provenance][texts] · [Summary recipe][summaries] · [Export code][export] |
| Encoder and tokenizer | The D9 sidecar records `sentence-transformers/all-MiniLM-L6-v2` at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The local snapshot at that revision has weights SHA-256 `53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db` and tokenizer JSON SHA-256 `be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037`. These hashes identify the inspected cache files. The export uses frozen CPU inference without a fitted adapter. Neither the encoder nor the exporter was run for this review. [D9 receipt][d9] · [Pinned model card][minilm] · [Export code][export] |
| Pretrained ancestry | The pinned MiniLM card documents contrastive fine-tuning on a heterogeneous corpus of more than a billion sentence pairs, starting from `nreimers/MiniLM-L6-H384-uncased`. That card identifies it as a layer subset of `microsoft/MiniLM-L12-H384-uncased`, whose release documents an in-house UniLMv2 teacher. The historical ancestor revisions, training and validation snapshots, geographic and temporal footprints, and selection records needed to assess indirect ACS or ITA area-mix signal are incomplete. Model identity and source names alone leave R8.4 and AM4 clearance pending. [Pinned model card][minilm] · [Six-layer ancestor][sixminilm] · [Microsoft release][microsoft] |
| Prior use and selection | The D9 file is the unreduced code-text table. The reference campaign used it as a comparator with downstream PCA and evaluated separately trained configurations. The economic campaign compared reduced text-only, other embeddings and hierarchy features on national QCEW validation outcomes. The relatedness design names the unchanged D9 file as a reference and separately proposes ITA area mix as training for a derived model. Evidence reviewed here supports the documented text-only export recipe. It leaves open whether prior model, checkpoint, transformation or reference selection for this workplace panel used overlapping ACS evidence or whether either proposed workplace arm inherits an AM4-excluded signal. Any representation trained on ITA area mix, or predictor inheriting it, is inadmissible across both code views, both workplace dimensions and all splits. [D9 receipt][d9] · [Economic receipt][economic] · [Relatedness design][relatedness] · [R8.4][r84] · [AM4][protocol] |

## Development and prediction evidence

| Required item | Status and evidence needed |
| --- | --- |
| Workplace-by-industry development outcome | The consumer owner has yet to accept a workplace-by-industry development outcome. The QCEW evidence in the embedder receipts concerns disclosed national private-sector establishment, employment and wage statistics and a year-ahead outcome over 2022–2025. That national series leaves workplace geography and population comparability open. The [public county feasibility check](#public-county-qcew-feasibility) measures a separate 2024 source. The owner still needs to accept a source with documented industry meaning and granularity, unit of observation, worker or establishment population, dates, native workplace footprint, exclusions, upstream derivations and evidence of independence. [QCEW receipt][qcew] · [Consumer development contract][arms] |
| Place covariates and derived features | No authorized independent place-feature snapshot, release, input digest or feature recipe was identified. Before approval, document meanings, source populations, dates, native place keys, exclusion rules, transformations and any upstream ACS or ITA area-mix derivations for every covariate and interaction in both arms. Earlier releases and alternate products also need overlap review. [Consumer development contract][arms] |
| Matched fit and output contract | The design uses a shared development population and vocabulary, category effects, and fixed place features interacted with pinned nonterminal NAICS hierarchy indicators. The candidate adds interactions with its frozen code vectors. Both arms need the same training objective and predeclared regularization and validation procedure. Neither arm has a reviewed immutable manifest specifying the actual hierarchy levels and encodings, model code and configuration, fitting and validation partitions, transformations, checkpoints and hashes, prior selection evidence, or finite per-key score output and precision. [Consumer development contract][arms] |

## Category and workplace mapping

The Stage 9 observed identity is
`(acs_industry_category, feature:acs_industry_category:<code_lookup_id>)`.
Stage 8 hashes the natural key `(naics, source_scheme, paired_census_code,
source_token)` as compact UTF-8 JSON. The producer contract assigns the
`naics2022` delivered scheme to the 2023 and 2024 core samples. The paired
Census `IND` and IPUMS `INDNAICS` values are lexical strings. An observed
category can express a group, partial scope or an exception. An equally
spelled code, prefix expansion or singleton candidate list alone cannot
certify equivalence. [Stage 9 registry contract][units] · [Stage 8 rules][rules] ·
[Stage 8 frozen documentary evidence][stage8]

The public 2023 PUMS industry list and both 2024 PUMS code-list documents
agree on all 265 four-digit Census keys and their paired tokens and scope
expressions, after retaining the identical duplicate Construction and
Management assertions as one key each. Cross-checking the full 2022
Census industry list and its expansion against the frozen NAICS structure
gives 70 Census keys with one candidate leaf. Five of those keys
explicitly pair the same bare six-digit token and full scope. Four have
a unique exact claim and no competing partial or prefix claim. The
fifth, `1190 / 311811`, overlaps the partial claims of Census `1290`
and `3990`. It remains outside this documentary inventory of
unambiguous equivalents pending an authoritative ruling on the overlap.
The list's excluded nonworking key `9920 / 999920` supplies no leaf.
No public mappings were inferred for other aggregates, partial claims,
special categories, or singleton expansions. These source-only checks
show which categories can be taken to registry review.
[2023 PUMS industry list][pums23] · [2024 annual PUMS list][pums24] ·
[2024 five-year PUMS list][pums245] · [Full 2022 Census industry list][censusind] ·
[IPUMS paired documentation][ipums]

| Source scheme | Census `IND` | Source token `INDNAICS` / NAICS 2022 leaf | Public PUMS locator | Derived Stage 8 `code_lookup_id` |
| --- | --- | --- | --- | --- |
| `naics2022` | `6680` | `517111` | ACS C:E row 218 | `fbfebc547ea60da583a2f6dcf8a4517aba3418da77f8a565ea09dd294d95f5d8` |
| `naics2022` | `8780` | `811192` | ACS C:E row 324 | `c627ed090af0c741747b84c573e84d86d10a472e4fbb74d526ee292c87e0d05a` |
| `naics2022` | `8970` | `812111` | ACS C:E row 328 | `84764d9416725020d14291e59640ce49568104b9ac31ae392746d30bb7759130` |
| `naics2022` | `8980` | `812112` | ACS C:E row 329 | `a96bffa568e28aecd031b43ee8a71fd0b4d2bb45a0d615c7a832a13a9ef7baad` |

The four entries have distinct source keys and leaves present in D9, and
the public IPUMS 2023–2027 paired table corroborates their tokens. SHA-256
pins for the reviewed sources are below. The expected observed IDs have
yet to be checked against the actual registry. Neither arm supplied a
training dictionary or score inventory, so direct observed-key support,
one-arm-only exclusions, actual overlaps and collisions in the proposed
map, and finite common predictions remain unknown. A frozen map must
record supporting authority and exclusion reasons before the panel opens.
A direct key for an aggregate or special category requires support in
both arms and an admissible frozen candidate feature. Distinct observed
keys and published denominators remain intact. [Category map rules][mapping]

| Public source checked | SHA-256 |
| --- | --- |
| 2023 PUMS industry body (`pums_industry_2022.xlsx`) | `e6f9ec64ed2519c667a032d9766b460e50cf0ac085b7dd00ae97a98dc588816d` |
| 2024 annual PUMS list (`pums_annual_2024.xls`) | `f8c945c383322f123b5d409fd1cd1352f23ace3c0ffff5de0bc1cf414886d40d` |
| 2024 five-year PUMS list (`pums_five_year_2024.xlsx`) | `634fdd565249d72f09a8f75d82fe4193b20a09d898ef64a4b8e8039348d52994` |
| Full Census 2022 Industry Code List workbook | `c9d2e004b2735c3975f0768e7dac704df6d2e0b36b24d33f5dbc7109cab5628c` |
| IPUMS paired code and token documentation (`industry_pairs_html.html`) | `9826b6e0319402ea21b56ba124aafd7d4452efab8aef831db6643a44e1107b94` |
| IPUMS token legend (`industry_tokens_html.html`) | `673f5883dc3db6402d050a2a7970b8aa2aadfee9babc6560668297142b133591` |
| Local classification-codes normalized Census industry list | `dfb2cc3199dd1161661c71c7daa7e784ad664bd60d8e8ec3a25f4fa82648a9f6` |
| Local classification-codes expansion to NAICS 2022 leaves | `ce0d688d61a9f663fa5ff71ebbf60be4e1b26fb9c4e6bb3ef46d38bb444a3206` |
| Local classification-codes normalized NAICS 2022 structure | `8e25f91fba014dc4993ed76d940cdfe126ff958b5795059fcf65f8f97c13ab04` |

For geography, the exact key is state FIPS, area code, 2020
`work_migration_puma` definition and workplace role, all with documented
native footprint. The candidate workplace roster, reference workplace
roster and their intersection are unknown. Neither arm supplied typed
keys or an independent geography snapshot with its digest, extent, time
and role. Review each arm's duplicates, exclusions and coverage by exact
key and apply common availability before the authorized preflight.
A county, MSA, residence PUMA, migration role or another vintage needs
separately approved geographic mapping with documented uncertainty.
[Workplace mapping rules][mapping] · [Stage 9 registry contract][units]

## Public county QCEW feasibility

The 2024 annual QCEW private payroll job records give complete geographic
alignment and sparse employment coverage for the four documented category
equivalents above. The IPUMS composition workbook maps 3,144 whole 2022
counties or equivalents to all 1,004 native 2020 workplace PUMAs in the 50
states and DC. The 2024 QCEW all-industry county slice matches 3,143 reporting
areas after counting the combined Maui and Kalawao area once. Both counties
belong to workplace PUMA `15/00100`. All nine Connecticut planning regions
match. The check uses whole-area sums and excludes unknown-county records.
Wired telecommunications alone has 43,530 disclosed private jobs reported with
an unknown county, 9.7% of its published national private count.
[IPUMS workplace PUMA definitions][qcew-puma] ·
[BLS Connecticut geography][qcew-ct] · [BLS Hawaii reporting][qcew-hi] ·
[BLS area codes][qcew-areas]

The industry slices use 2024 annual-average employment, private ownership
(`5`), all establishment sizes (`0`), and six-digit county detail (`78`).
A complete PUMA-industry count requires a row with disclosed
`annual_avg_emplvl` for every component reporting area. BLS marks suppressed
rows `N` and zero-fills their withheld employment field. The main check treats
both suppressed counts and absent county-industry rows as unavailable.
[BLS annual file layout][qcew-layout] · [BLS disclosure rules][qcew-disclosure]

| Census IND / NAICS 2022 | Industry | PUMAs with all component rows present | PUMAs with all component counts disclosed | PUMAs with positive disclosed employment under the absent-row sensitivity |
| --- | --- | ---: | ---: | ---: |
| `6680 / 517111` | Wired Telecommunications Carriers | 726 | 244 | 252 |
| `8780 / 811192` | Car Washes | 640 | 386 | 423 |
| `8970 / 812111` | Barber Shops | 468 | 251 | 272 |
| `8980 / 812112` | Beauty Salons | 706 | 464 | 497 |
| **At least two categories** | | **691** | **412** | **438** |

Of 1,004 workplace PUMAs, 691 (68.8%) have every required county row for at
least two categories before filtering on disclosure. Suppression removes 279
of those PUMAs, leaving 412 (41.0%) with complete counts for at least two
categories. The sensitivity lets absent county rows contribute zero, requires
positive disclosed employment, and still excludes a category wherever a
component county has a suppressed count. It reaches 438 PUMAs (43.6%).
Independent Python and SQL counts reproduced the results from the public
files.

These four mappings yield limited direct development support. QCEW measures
covered private payroll jobs at establishments. The consumer uses the strict
at-work civilian population described above. The consumer owner still needs
to accept the outcome population, independent covariates and mapping evidence.
Plan 30 Tasks 5–9 remain pending. The consumer measures its 904-PUMA
mapped-pair and resolved-pair floors during authorized preflight.
[Consumer development contract][arms] · [Consumer coverage and opening][opening]

The following SHA-256 values pin the public inputs for this check.

| Public input | SHA-256 |
| --- | --- |
| [IPUMS 2020 workplace PUMA composition by 2022 county][qcew-county-map] | `bd42f18ee36a10d91404be78106e60c613b6ec8ce53e9bc5860753af497ffadf` |
| [2024 all-industry slice][qcew-10] | `e73da8f6b2b415180b1910351327faa51183589021357535fd880f8761e12a12` |
| [2024 NAICS 517111 slice][qcew-517111] | `72d7dee987e626726d347b9a9a2afbb8b5164d141e23e47f4c2508fcab89b1c0` |
| [2024 NAICS 811192 slice][qcew-811192] | `3a06e2daa1737ece3294ad295e0b04f8718603f4c99fd3e5c74045494e2a2cdf` |
| [2024 NAICS 812111 slice][qcew-812111] | `7b8d1527be8f81852cfc0aaefcc0356f3a6bc1af7c2273a51ecc2926ca38e7ce` |
| [2024 NAICS 812112 slice][qcew-812112] | `5ebd2ac95ed0f0cfc284d10ed3157b65cb8f3c058c5de0b2afbfe126bc773fd7` |

## Remaining decisions

1. The consumer owner needs to accept an authorized outcome and place
   covariates, and review their population, dates, category and place
   semantics, exclusions, and derivation and overlap evidence before
   approving the development comparison.
2. Advancement to `qualified` requires consumer owner acceptance of the
   representation and complete ancestry and selection evidence under R8.4
   and AM4, plus the independently fitted candidate and matched reference,
   their immutable code, inputs, configurations, checkpoints and score
   contracts, and the exact category and workplace maps and support rules.
   Record the approved manifests in the consumer decision home.
3. Before the first industry r5 read, the shared protocol owner must
   separately approve the industry judge-only entry naming the consumer
   spec, exact admitting commit, run and permitted members
   (`report.json`, `targets_observed.parquet`, `target_support.parquet`,
   `target_units.parquet` and `replicate_estimates.parquet`). Freeze the
   arms, maps, coverage and order rules, reporting decision, operator and
   cross-panel disclosure controls for the authorized opening.
   [Consumer coverage and opening][opening] · [Pinned O20 read conditions][o20] ·
   [Shared protocol][protocol]

[consumer]: ../independent-workplace-area-mix.md#owner-review-and-decision-homes
[scope]: ../independent-workplace-area-mix.md#panel-scope-and-measured-coverage
[arms]: ../independent-workplace-area-mix.md#artifact-and-prediction-admission
[mapping]: ../independent-workplace-area-mix.md#frozen-prediction-mappings
[opening]: ../independent-workplace-area-mix.md#coverage-and-authorized-opening
[o20]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#read-conditions-for-all-four-families
[protocol]: ../evaluation-protocol.md#section-4-2023-ita-area-mix
[r84]: ../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage
[stage28]: ../naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage
[receipt]: stage-28-acs-headline-eligibility-result.json
[stage8]: stage-8-acs-codes-area-allocation.md
[targets]: ../acs-targets.md#family-definitions-and-measures
[units]: ../acs-targets.md#unit-and-target-metadata
[rules]: ../../src/embedding_data/acs_code_mapping.py
[d9]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/reference-configuration.md
[book]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/shared-encoder-first-reading.md
[economic]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/economic-decision.md
[texts]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/supervision-target-and-text.md
[summaries]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/window-fitting-summaries.md
[export]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/src/naics_embedder/panels/text_only.py
[qcew-puma]: https://usa.ipums.org/usa/volii/20pwpuma.shtml
[qcew-county-map]: https://usa.ipums.org/usa/resources/volii/county_migpuma_pwpuma_2022.xls
[qcew-ct]: https://www.bls.gov/cew/classifications/areas/new-2024-connecticut-counties.htm
[qcew-hi]: https://www.bls.gov/regions/west/news-release/2025/countyemploymentandwages_hawaii_20250617.htm
[qcew-areas]: https://www.bls.gov/cew/classifications/areas/qcew-area-titles.htm
[qcew-layout]: https://www.bls.gov/cew/about-data/downloadable-file-layouts/annual/naics-based-annual-layout.htm
[qcew-disclosure]: https://www.bls.gov/cew/questions-and-answers.htm
[qcew-10]: https://data.bls.gov/cew/data/api/2024/a/industry/10.csv
[qcew-517111]: https://data.bls.gov/cew/data/api/2024/a/industry/517111.csv
[qcew-811192]: https://data.bls.gov/cew/data/api/2024/a/industry/811192.csv
[qcew-812111]: https://data.bls.gov/cew/data/api/2024/a/industry/812111.csv
[qcew-812112]: https://data.bls.gov/cew/data/api/2024/a/industry/812112.csv
[qcew]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/findings/regressor-panel-splits.md
[relatedness]: https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/relatedness-artifact.md#41-families-and-roles
[minilm]: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/README.md
[sixminilm]: https://huggingface.co/nreimers/MiniLM-L6-H384-uncased
[microsoft]: https://github.com/microsoft/unilm/tree/master/minilm#english-pre-trained-models
[structure]: https://www.census.gov/naics/2022NAICS/2022_NAICS_Structure.xlsx
[pums23]: https://www2.census.gov/programs-surveys/demo/guidance/industry-occupation/2023-ACS-PUMS-and-2024-SIPP-Public-Use-Industry-Code-List.xlsx
[pums24]: https://www2.census.gov/programs-surveys/acs/tech_docs/pums/code_lists/ACSPUMS2024CodeLists.xls
[pums245]: https://www2.census.gov/programs-surveys/acs/tech_docs/pums/code_lists/ACSPUMS2020_2024CodeLists.xlsx
[censusind]: https://www2.census.gov/programs-surveys/demo/guidance/industry-occupation/2022-Census-Industry-Code-List-with-Crosswalk.xlsx
[ipums]: https://usa.ipums.org/usa/volii/indtoindnaics.shtml
