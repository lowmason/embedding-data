# Workplace area-mix occupation qualification

**2026-12-01 · `waiting`.** The committed evidence identifies two SOC content
leads and a pinned hierarchy. Qualification needs a frozen detailed SOC 2018
representation, an authorized workplace-by-occupation development outcome and
place covariates, complete lineage for both prediction arms, and independently
documented category and native workplace coverage. The shared protocol has no
admitting entry for this panel. [Consumer decision home] · [Shared protocol]

## Panel and evidence reviewed

The panel is IPUMS USA ACS `acs` / `area_mix` / `observed` /
`civilian_employed:strict` / `annual-core-2023-2024` / `forward_share`, product
`ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9`, with
`acs_occupation_category` and vintage `acs-soc2018-puma2020`. Its population is
eligible at-work civilians with a usable occupation, an applicable domestic
workplace, and valid non-home transportation. The measure is a ratio of pooled
masses within native 2020 `work_migration_puma` in the workplace role. Keep the
original share denominator, omitted alternatives as missing, and
`size_gate_pending`. [Panel definition] · [O20 workplace roles] · [Stage 9 universe and measures]

Stage 28 applied its direct screen at stored precision to defined positive
shares with `n_unweighted ≥ 1`, positive replicate SE, and `se / value ≤ 0.30`.
Its committed receipt records 997 of 1,004 published workplace PUMAs with at least
one screened occupation and 971 with at least two. The screen retained 24,999
of 276,514 published shares and 1,067,871 of 1,974,424 units of published
unweighted support, counted with multiplicity. These are pre-mapping counts.
The panel still needs at least 904 of all 1,004 published PUMAs with a common
mapped pair and at least 904 with
a resolved pair. Both counts are pending authenticated preflight. This review
used committed documents and source code, including the Stage 28 aggregate
receipt. No r5 discovery, reads, registry access, or new scoring took place.
[Stage 28 decision] · [Aggregate receipt] · [Coverage gate]

## Representation and development evidence

| Check | Reviewed evidence and missing item |
| --- | --- |
| SOC definition text | The committed content review identifies official SOC 2018 titles and definitions as a lead. The BLS definitions and Direct Match Title File are distinct inputs. Evidence is missing for an approved, immutable definition or title file and digest, chosen fields, exact text transformations and record ordering, encoder revision and pooling or normalization, and a frozen table with digest, audited detailed-SOC vocabulary and omissions. [Occupation review, source roles] · [Official description sources] |
| O*NET content | The same review identifies O\*NET-SOC 2019 with 1,016 occupational titles and 923 data-level occupations, and proposes database release 31.0 as an option. Evidence is missing for an approved exact release and digests, selected fields and their source populations, periods and derivations, and a pinned refinement-to-parent map. The transform needs documented treatment of child records, weights or aggregation rules, missingness, scaling, and an audit of supported and excluded SOC 2018 detailed leaves with a digest for the result. Where a field relies on modeled inputs, document those ancestors and their provenance. [Occupation review, classification and releases] · [Official description sources] |
| Classification hierarchy | The Stage 4 receipt records the BLS 2018 structure original `soc_structure_2018.xlsx` at SHA-256 `ade08af40923266f3a854842e888ca3e93c15b26a147c20a2b12a61f4c4f4077` and a hierarchy with 867 detailed codes and 23 roots. The source workbook and node and edge pins supply classification provenance. The arm manifest still needs the selected hierarchy and path inputs with digests, exact nonterminal levels and feature encoding, and the handling of categories without an audited encoding. [Stage 4 hierarchy source] · [Stage 4 output pins] · [Stage 4 graph checks] · [Approved comparison] |
| Development outcome | No independently authorized workplace-by-occupation training snapshot was supplied. The occupation review discusses OEWS and the National Employment Matrix as staffing-composition leads. It supplies no approved workplace outcome at the required resolution. Document source authorization, snapshot and digest, upstream derivation, occupation semantics and exclusions, worker and job population, dates, and exact workplace geography and coverage. Establish comparability with the panel and independence from judging and overlapping ACS evidence. [Occupation review, source roles] · [Approved comparison] |
| Place covariates and derived features | No authorized place-covariate snapshot or feature inventory was supplied. For each input, record the authority, snapshot and digest, measured population and dates, full geographic footprint, source and upstream derivation, joins, transformations, missingness, and exact workplace coverage. Include any shared geographic or survey inputs in the overlap review. [Approved comparison] |
| Artifact and arm lineage | The reviewed material supplies no frozen candidate artifact bytes or artifact digest to verify and no complete lineage for either arm. Each material input, derived feature and pretrained ancestor still needs its authorized role, immutable source or revision and digest, source population and dates, geographic footprint, upstream derivation and evidence of independence. Check overlapping ACS exposure through earlier releases, other products, features and pretrained ancestors. Audit training, curriculum, hard-negative mining, validation and selection for both arms and all material ancestors. R8.4 reserves the panel for judging. AM4 excludes ITA-area-mix-trained signal carried by either arm, across both dimensions, both code views and all splits. Record unknown material lineage as pending. Keep the representation in the occupation embedding space for the selected version. [Approved comparison] · [R8.4] · [AM4] · [Domain-space decision] |
| Model fit, validation and outputs | The approved matched design uses common category main effects and place-by-SOC-hierarchy interactions. The candidate adds place-by-code-vector interactions. Evidence is missing for the independent fitting and validation partition manifests, objective, predeclared regularization and selection procedure, code, configurations, checkpoints and digests for both arms. The frozen manifest must define the score scale, the availability and exclusion rules, and one finite score per supported typed `(workplace PUMA, observed occupation)` in each arm. [Approved comparison] · [Consumer decision home] |

## Category and workplace mapping evidence

Use the complete typed observed unit `feature:acs_occupation_category:<code_lookup_id>`.
The Stage 8 lookup ID hashes the canonical JSON key `(system, source_scheme,
paired_census_code, source_token)`. For this panel the identifying tuple uses
`soc`, `soc2018`, zero-padded four-character Census `OCC`, and the lexical
IPUMS `OCCSOC` token. The Stage 9 contract carries the tuple, reference locators
and mapping flags through to the unit identity. Check the exact key against either both
predictors' direct observed-category dictionaries or an authoritative,
independently documented one-to-one equivalent to a supported detailed SOC 2018
leaf in the pinned artifact and development vocabulary. The underlying
reference tables document candidate membership. Require independent equivalence
evidence and predictor support even for a singleton or scalar lookup.
[Stage 8 lookup contract] · [Stage 9 unit contract] · [Unit encoding] · [Mapping rules]

The Stage 8 public reference receipt `stage8_acs_references_20261018_r4` at
SHA-256 `052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5`
records these source pins. The source references and hashes are published in the
committed finding. A future predictor map needs its own snapshot and digest.
[Stage 8 public reference inventory]

| Public source identity | Recorded SHA-256 |
| --- | --- |
| Census 2018 occupation code list and crosswalk (`census_occupation_2018`) | `fca2818d691c32777a4cd733a9ab77c8c5bd47adcacd7ac3aa149bebd45b5f7f` |
| 2018 PUMS public use occupation code list (`pums_occupation_2018`) | `20cc7112cf96c7a3648b579cc0b2af239bea1c9094885a0d986959888695fe0a` |
| IPUMS OCC/OCCSOC workbook (`ipums_occ_pairs`) | `f95672c481af85302bc2f445888e2f5e493afffa6d88a5ca042b66a39cfc34f1` |
| IPUMS delivered occupation pairs (`occupation_pairs_html`) | `61862b9ac0e7bfc4500cc28c3664c50adfc8dc51517c7d81f0192fa37e73725c` |
| IPUMS SOC 2018 tokens (`soc_tokens_html`) | `9e6411ca71a2800d3506ad44ab310ac3fd9d481551bd8077d7a6f74a4350ab5b` |
| IPUMS 2020 Census PUMA composition (`puma_composition_2020`) | `022e4784cb08dcf01acfa4f680564cd26ba79e867f6643ee683577fde0b37a5d` |

- **Occupation coverage awaits a per-arm inventory.** There is no frozen list
  of direct observed keys, admitted leaf equivalents, or the reference and
  candidate's supported categories. Inventory residual, aggregate, partial,
  ambiguous, unmapped and special cases and record any unsupported leaf,
  non-equivalent collision, or one-arm-only key as an exclusion from common
  support. An aggregate or special can enter through a verified direct key if
  both arms support it and the candidate has an admissible frozen feature.
  Stage 8 documents `OCC=9830` / `OCCSOC=559830` (Military, Rank Not Specified)
  with empty candidates. Evidence for a direct key in both arms is missing,
  and its presence in the eligible panel is unverified. Stage 8 also excludes
  the reference pair `9920` / `999920` (unemployed, no work experience). Keep
  distinct observed keys and their original denominators. [Stage 8 lookup contract] ·
  [Reference exclusions and special] · [Stage 9 eligibility] · [Mapping rules]
- **Native workplace coverage awaits a per-arm inventory.** Match state FIPS,
  area code, the `work_migration` physical definition, 2020 vintage, and the
  `workplace` role. The Stage 9 unit type is `work_migration_puma`, with the
  workplace role carried separately from the physical unit. The source workplace
  fields are `PWSTATE2` and `PWPUMA00`. Evidence is missing for the two arms'
  independently derived typed place lists, snapshot and digest, provenance,
  overlap, collisions, and exact common support. A missing or mismatched key
  excludes the comparison for both arms. A county, MSA, residence, migration-role
  or different-vintage substitution needs separate owner approval and an
  independently sourced map with direction, vintage, footprint and uncertainty.
  [Stage 9 unit contract] · [Unit encoding] · [Geography roles] · [Mapping rules]

## Owner decisions and admission

1. The consumer owner needs an exact representation and an independently
   authorized workplace-by-occupation outcome and covariate snapshots. Review
   their comparability, lineage and proposed common fit before recording
   `development-ready` with the accepted sources, methods and remaining freezes.
2. Qualification requires owner acceptance of an immutable manifest for both
   arms. Pin the actual code, settings, checkpoints, prediction and scoring
   contracts, independently documented category and geography maps, support and
   exclusion rules, and lineage. Record the approved evidence in the consumer
   decision home. Review the map against the published unit contract now and
   check it against the actual registry only at an admitted opening.
3. Before discovery or any other r5 access, freeze both arms, maps, coverage
   and order rules, and the reporting decision. The shared protocol owner must
   approve the occupation panel's judge-only entry naming the consumer spec,
   exact admitting commit, run and allowed members. If either panel opens
   first, restrict its detailed coverage, scores and overlapping descriptive
   results to the judge operator until the other panel's arms and mappings are
   frozen. Document that separation. If it cannot be documented, the later
   panel needs new independent judging evidence. [Consumer decision home] ·
   [Coverage gate] · [Read conditions] · [Shared protocol] · [Cross-panel controls]

[Consumer decision home]: ../independent-workplace-area-mix.md#owner-review-and-decision-homes
[Panel definition]: ../independent-workplace-area-mix.md#panel-scope-and-measured-coverage
[Approved comparison]: ../independent-workplace-area-mix.md#artifact-and-prediction-admission
[Mapping rules]: ../independent-workplace-area-mix.md#frozen-prediction-mappings
[Coverage gate]: ../independent-workplace-area-mix.md#coverage-and-authorized-opening
[Read conditions]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#read-conditions-for-all-four-families
[O20 workplace roles]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/evaluation-protocol-acs-targets.md#staffing-pattern-and-workplace-area-mix
[Shared protocol]: ../evaluation-protocol.md#families-with-no-section
[Cross-panel controls]: ../independent-workplace-area-mix.md#claim-and-approaches
[AM4]: ../evaluation-protocol.md#section-4-2023-ita-area-mix
[R8.4]: ../embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage
[Occupation review, classification and releases]: https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/occupation/occupational-relatedness-review-chatgpt.md#L53-L93
[Occupation review, source roles]: https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/occupation/occupational-relatedness-review-chatgpt.md#L95-L103
[Official description sources]: ../naics-soc-descriptions-sources.md#4-official-descriptions-of-classification-categories
[Domain-space decision]: https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/adr/0001-keep-embedding-spaces-separate-by-domain.md#decision
[Stage 4 hierarchy source]: v11-ita-naics-mapping.md#input-provenance-and-software
[Stage 4 output pins]: v11-ita-naics-mapping.md#bundle-inventory-and-exact-schemas
[Stage 4 graph checks]: v11-ita-naics-mapping.md#reference-graph-and-rule-measurements
[Stage 8 public reference inventory]: stage-8-acs-codes-area-allocation.md#selected-delivery-and-reference-provenance
[Stage 8 lookup contract]: stage-8-acs-codes-area-allocation.md#stage-9-acs-target-construction
[Stage 9 universe and measures]: ../acs-targets.md#family-definitions-and-measures
[Stage 9 eligibility]: ../acs-targets.md#required-source-allocation-evidence
[Stage 9 unit contract]: ../acs-targets.md#unit-and-target-metadata
[Unit encoding]: ../../src/embedding_data/acs_target_units.py#L14-L23
[Reference exclusions and special]: ../../src/embedding_data/acs_code_references.py#L1047-L1065
[Geography roles]: ../../src/embedding_data/acs_area_references.py#L564-L567
[Stage 28 decision]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage
[Aggregate receipt]: https://github.com/lowmason/embedding-data/blob/03def79cda114d4a661083e91286e8a1ef7e1192/specs/findings/stage-28-acs-headline-eligibility-result.json
