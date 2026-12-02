# Public Data for Evaluating and Training NAICS, SOC, and Geography Embeddings

**Public-access review:** December 1, 2026

**Target classifications:** U.S. NAICS 2022 and detailed SOC 2018, with source classifications and editions preserved.

## Executive assessment

The project should retain its separation of observed economic relationships, text-to-code retrieval, and economic prediction. Taxonomy structure is useful input, but it is not independent evidence that an embedding recovers practical economic relationships. Likewise, public availability does not establish label quality, population coverage, or suitability for a particular evaluation.

This revision limits recommendations to **specific public products**. A program that releases tables does not thereby release its underlying establishment, person, or business records. The source inventories distinguish published aggregates, public-use microdata, public administrative disclosures, reference material, and public interfaces requiring registration. Official access and documentation links accompany the retained sources.

The principal access corrections are:

- **QCEW and OEWS:** retain their published aggregate statistics and estimates only. Their establishment microdata are restricted. ORS requires the same distinction: published occupational estimates are public; sampled-job microdata are restricted. See [BLS restricted-data documentation][bls-restricted].
- **ATUS:** retain the public-use microdata. BLS explicitly provides these files free of charge, including respondent and activity records. This is a public release with disclosure protections, not access to confidential identifying records. See the [ATUS FAQ][atus-faq] and [2025 files][atus-files].
- **LEHD:** retain public J2J and LODES tabulations. Underlying linked employer–employee microdata are excluded. [Census documents the distinction][lehd].
- **SAM:** retain only the Public data tier. Do not rely on EIN/TIN or restricted hierarchy fields in a public-data workflow. [GSA documents separate Public, FOUO, and Sensitive tiers][sam-entity].
- **Australia's ABR industry data:** remove from the candidate sources and rollout. The required ANZSIC codes/descriptions and business geocodes are nonpublic. [ABR's field-access list][abr-fields] establishes this restriction.
- **CareerOneStop/NLx:** remove from the ready-to-use training recommendations. Public listings and API documentation exist, but the API agreement requires a separate license grant for the declared purpose. It is not a confirmed available training corpus for this project. [The registration agreement][cos-registration] governs this distinction.

**Verification boundary.** This review checked official publisher documentation, download listings, API descriptions, and relevant field definitions. It did not download every full dataset, authenticate every API, measure record counts, or establish complete historical recoverability. A public search interface is not treated as proof of a reproducible national corpus. The former document's unnecessary, unverified release dates and corpus-size assertions have been removed.

## 1. Public-access and admission rules

| Access class | What qualifies | Boundary |
| --- | --- | --- |
| Public aggregate | Published statistical tables, flow matrices, or model estimates with a documented download or public query route. | Does not provide the underlying confidential records or identifiers. |
| Public-use microdata | A deliberately released, disclosure-protected sample or file of person, household, or activity records. | Only released variables and supported linkage keys are available. |
| Public administrative disclosure | Released establishment, facility, award, application, or loan records. | Includes only disclosed fields and the selected program population. |
| Public reference material | Taxonomies, coding indexes, crosswalks, curated profiles, and editorial descriptions. | Does not count as independent employer- or respondent-authored text. |
| Public access with registration | A public-data service requiring a free account, API key, or acceptance of documented terms. | Record the requirements; access does not imply unrestricted redistribution. |
| Public search or export pilot | Public records are visible, but nationwide extraction, historical coverage, or text suitability remains unresolved. | Keep out of the committed bulk-acquisition plan until those requirements are demonstrated. |

Confidential research-center data, privileged agency tiers, and unpublished application fields are outside this specification. Access requiring an independently granted, purpose-specific agreement must be resolved before that source enters the acquisition plan. Ordinary registration for a documented public product is recorded explicitly rather than confused with confidential microdata access.

For every source, separate four questions:

1. Can the public obtain the specified product?
2. Does that product actually include the required fields and classification detail?
3. Can the required historical corpus be recovered and reproduced?
4. What do the applicable terms permit for analysis, training, and redistribution?

An affirmative answer to one question does not answer the others.

## 2. Public sources for evaluation

### 2.1. Published aggregate statistics and flow tables

These sources can supply evaluation targets without access to their confidential underlying microdata. Preserve the published aggregation level, suppression flags, geography, reference period, and classification edition.

| Source and official access | Public product | Proposed evaluation use | Important limitation |
| --- | --- | --- | --- |
| [BLS QCEW][qcew] | Downloadable quarterly and annual industry/geography statistics. | Industry–place concentration, employment and wage profiles, establishment density, temporal stability. | Aggregate cells only. No public establishment roster, employer identifiers, or firm-linkage file. |
| [BLS OEWS][oews] | Published occupational employment and wage estimates, including national industry staffing tables and geographic estimates. | Occupation–industry affinity, staffing patterns, occupation–place and wage profiles. | Model-based estimates, not employer records. National industry tables and subnational cross-industry tables do not form a complete local industry–occupation cube. |
| [2022 Economic Census][economic-census] | Public industry/geography tables and downloadable table files. | Industry profiles based on establishments, employment, payroll, receipts, and sales where published. | Confidential establishment responses are excluded. Sector coverage and available measures vary. |
| [LEHD J2J and LODES][lehd] | Published job-flow and residence/workplace tabulations. | Worker-mobility relationships and commuting connections. | No identifiable worker-transition panel or employer–employee matches. Industry detail and geographic resolution depend on the product. |
| [J2J subsector research release][j2j-subsector] | Public experimental tables at three-digit NAICS subsector level. | Coarser industry-to-industry job-flow benchmarks. | The documented special release accompanies R2024Q1. It is not six-digit NAICS data or evidence of a continuously updated detailed flow series. |
| [IRS migration][irs-migration] | County/state migration aggregates based on changes in tax-return addresses. | Residential migration and income-weighted geographic connections. | No individual tax returns or linkable taxpayer panel. Returns, exemptions, and people are different units. |
| [Census commuting flows][commuting] | Published county commuting tables, including the 2016–2020 ACS product. | A benchmark independent of the project's PUMA-allocation implementation. | Shares the ACS source with ACS-derived benchmarks; it is not independent survey evidence. |
| [Census county migration flows][migration] | Published county-to-county migration estimates and documentation. | Residential-flow comparisons and validation of geography processing. | The county-to-county series is available through 2016–2020. Newer products with different geography are not interchangeable. |
| [BLS National Employment Matrix][employment-matrix] | Public industry–occupation matrix, directories, and crosswalks. | Staffing-pattern replication and robustness. | Base-year values are constructed survey-based estimates. Future values are projections and require a separate target type. |
| [BLS ORS][ors] | Published occupation-level requirements estimates in downloadable files. | Physical, cognitive, education, and work-environment profiles. | Sampled-job microdata are restricted. Detailed SOC estimates are available only where publishable. |
| [BEA Input–Output Accounts][bea-io] | Public supply, use, and related industry accounts. | Directional industry supply/use relationships and economic dependence. | National-accounts estimates, not observed firm-to-firm transactions. BEA industry definitions require documented concordances. |

**QCEW and OEWS remain useful because the proposed targets can be formed from public tables.** They cannot support experiments requiring individual establishments, business descriptions, ownership links, or custom tabulations below published cells. Define the target at the publicly supported resolution before choosing an embedding method. QCEW's download archive and rolling [Open Data CSV service][qcew-open] are different access products; retain the exact downloaded vintage.

QCEW implemented [NAICS 2022 with the full first-quarter 2022 release][qcew-naics]. Preserve BLS-specific industry codes and unclassified categories rather than forcing them into canonical six-digit categories.

For OEWS, preserve the release's methodology and classification documentation. The [May 2025 technical notes][oews-technical] specify SOC 2018, NAICS 2022, and six semiannual panels spanning three years. Do not treat those estimates as a single year's directly observed employer responses. Mark estimates as `survey_model_estimate` when appropriate. Public [OEWS research estimates][oews-research] can supplement the standard tables, but their availability does not imply access to confidential survey responses.

The previous statement that ORS is limited to three-digit occupations was incorrect. The [ORS FAQ][ors-faq] documents publishable six-digit SOC estimates as well as broader groups. Missing detailed estimates are missing evidence; do not manufacture them by allocating a broad estimate across its detailed occupations.

### 2.2. Public-use household and person records

| Source and official access | Public product | Proposed evaluation use | Important limitation |
| --- | --- | --- | --- |
| [Census ACS PUMS][acs-pums] | Disclosure-protected person and housing-unit records. | Industry/occupation worker profiles, earnings, and geographic composition. | PUMAs are the finest generally identified geography. County allocations are derived, not universally observed county identifiers. |
| [Census CPS][cps] | Public monthly microdata and documentation. | Worker profiles and supported matched-record analyses. | Use only released identifiers and documented matching rules. This is not a linked employer–employee administrative panel. |
| [Census SIPP][sipp] | Public-use person records and employment/job-history variables, with dictionaries and weights. | Job transitions, multiple-job relationships, earnings, and household profiles. | Census industry/occupation categories are not universally exact six-digit NAICS/SOC. Preserve candidate mappings. |
| [BLS ATUS][atus-files] | Public-use respondent, coded activity, roster, ATUS-CPS, and related files. | Occupation/activity and industry/work-schedule profiles. | Coded diaries, not a raw job-description corpus. Sparse cells, disclosure protection, and Census code mappings limit detail. |
| [IPUMS USA/ACS][ipums-usa] and [IPUMS CPS][ipums-cps] | Harmonized extracts of public-use data, accessed through registration. | Convenient harmonization and documented variables for the corresponding surveys. | [USA terms][ipums-usa-terms] and [CPS terms][ipums-cps-terms] restrict redistribution. Prefer Census-direct files when building an openly distributable acquisition workflow. |

The [2024 SIPP User's Guide][sipp-guide] specifies the 2022 Census Industry Code List and 2018 Census Occupation Code List. These editions support documented mappings to the target taxonomies, but do not make every public-use category an exact detailed-code label.

#### ATUS: the public industry and occupation fields

The [2025 ATUS Interview Data Dictionary][atus-dictionary] documents detailed Census codes in the public Respondent file; access is not limited to the broad occupational recodes.

| Variable | Public-use content |
| --- | --- |
| `TEIO1ICD` | Main-job industry code; the 2025 ATUS uses the 2022 Census Industry Classification. |
| `TEIO1OCD` | Main-job occupation code; ATUS has used the 2018 Census Occupation Classification since 2020. |
| `TXIO1ICD`, `TXIO1OCD` | Corresponding allocation flags. |
| `TRDTIND1`, `TRDTOCC1` | Broader industry and occupation recodes, distinct from the more detailed variables above. |

These are Census categories, not universally one-to-one NAICS 2022 or SOC 2018 labels. The separate [ATUS-CPS dictionary][atus-cps-dictionary] covers observations collected two to five months earlier. Preserve that interview timing and classification edition separately. Public geography is also subject to suppression; public availability does not make fine-area estimates reliable. [BLS explains the geographic limitations][atus-faq].

### 2.3. Additional public aggregate comparators

| Source and official access | Public product and use | Boundary |
| --- | --- | --- |
| [County Business Patterns][cbp] | Industry/geography establishment counts, employment, and payroll in public CSV tables. | Aggregate only. The [2023 product uses NAICS 2017][cbp-2023-fields]; preserve one-to-many mappings to NAICS 2022. Do not infer edition from reference year. |
| [Nonemployer Statistics][nes] | Public counts and receipts for businesses without paid employees. | A separate universe from employer-establishment statistics. Do not pool the universes without an explicit definition. |
| [Business Dynamics Statistics][bds] | Public business-demography and job-creation/destruction tables. | Does not provide the underlying confidential Longitudinal Business Database records. |
| [Statistics of U.S. Businesses][susb] | Public industry/geography tables by enterprise size. | Does not release the underlying establishment–enterprise linkage records. |
| [Freight Analysis Framework][faf] | Downloadable modeled origin–destination freight tables. | Goods movement, FAF geography, and model estimates form a separate target family from commuting or migration. |

These products remain eligible because their published tables are public. Their suitability depends on the intended relationship and resolution. Census API access may require a key; the [Nonemployer Statistics API documentation][nes] explicitly states that requirement. Public downloadable files remain the preferred starting point where available.

## 3. Public real-world code–text sources

The training objective requires text provenance as well as codes. Distinguish respondent/employer/official-authored observations from curated descriptions, taxonomy synonyms, and generated templates. A public government website can host third-party text; public access alone does not settle all downstream reuse rights.

### 3.1. Census ACS industry and occupation write-in samples

Census links public-use write-in samples for **2009, 2019, and 2024** on its [industry and occupation indexes page][acs-writeins]. Retain these released samples, not the full confidential collection of ACS write-ins. Census's [occupation documentation][census-occupation] explains the collection of job-title and duty responses and their coding.

The samples can support respondent-language retrieval tasks. Household respondents' business descriptions should not be relabeled as establishment owners' descriptions. Keep source Census codes and use the [official code lists and crosswalks][census-codes]. Create a single detailed SOC or NAICS label only when the applicable mapping is unambiguous; otherwise retain the candidate set or the supported broader category.

A possible design is to reserve one release for final text evaluation and another for training/development, with cross-release near-duplicate checks. Release separation alone does not prove independence. Measure record counts, nonmissing text, code coverage, and duplicates after acquisition rather than repeating unverified corpus-size claims.

### 3.2. State DBE/UCP directories

Named state directories are public sources of certified business records. Their interfaces, text provenance, exports, and terms differ, so retain a separate source manifest for each jurisdiction.

The [New York directory metadata][ny-dbe] explicitly identifies public access and downloadable distributions. Its [data dictionary][ny-dbe-dictionary] describes the Business Description field as the firm's stated primary business activity and lists certified NAICS fields. A firm can have several certified codes. Do not automatically pair its general narrative with every code as if each were an exact label.

| Jurisdiction | Verified public route | Acquisition qualification |
| --- | --- | --- |
| [New York][ny-dbe] | Public open-data listing with CSV/JSON exports. | Preserve the dictionary, firm description, and full certified-code set. |
| [Massachusetts][ma-dbe] | Public DBE directory with Excel export. | Distinguish primary-code and all-code export options. |
| [Arizona][az-dbe] | Public searchable directory; official documentation describes downloadable formats. | Record the actual export format, fields, and extraction date. |
| [Maryland][md-dbe] | Public certified-business directory. | Public lookup verified; a reproducible bulk/API route was not established in this review. |
| [North Dakota][nd-dbe] | Official guidance describes public directory access and full-directory download. | The documented download process includes CAPTCHA; no unattended extraction is assumed. |
| [South Carolina][sc-dbe] | Public directory and complete/search-result downloads. | Record which certification population and filters were exported. |

Only a source whose export and text/code fields have been demonstrated should enter a bulk training build. Record field-level authorship as `firm_stated`, `certifier_supplied`, or `unknown`. Public directory access is not evidence of a uniform nationwide API or recoverable historical snapshots.

### 3.3. DOL OFLC disclosure files

[OFLC's performance-data page][oflc] provides public quarterly/annual case disclosures and record layouts for labor-certification programs. These are selected fields from case systems, not complete applications. The release excludes some personal identifiers and large open-text fields, including job duties and temporary-need narratives.

Use disclosed employer/application job titles and associated occupational-code fields where supported by the specific LCA, PERM, or H-2B layout. A [PERM layout][perm-layout], for example, distinguishes `JOB_TITLE` from prevailing-wage SOC fields. Field names and content change across releases; preserve the exact layout and original code strings.

Treat `SOC_TITLE` or equivalent reference-title fields as taxonomy text. Do not assume the disclosure files provide a duties corpus. When a code uses an O*NET-SOC format, apply the [documented O*NET-to-SOC crosswalk][onet-crosswalks] for the correct edition. Do not infer classification vintage from the download year or truncate suffixes without checking the mapping.

These files represent a selected immigration-program population. Employer identifiers must come from released fields; OFLC's public disclosures do not provide a general entitlement to FEIN or confidential applicant information.

### 3.4. USAJOBS public announcements

The [USAJOBS API][usajobs-api] exposes public job-announcement content. The current [API terms][usajobs-terms] explicitly allow copying, storage, adaptation, analysis, publication, and redistribution of Public Data, subject to separately identified restrictions. Registration governs access to the service. Applicant profiles, applications, and nonpublic account data are excluded.

Federal occupational series are not SOC codes. Retain a detailed SOC label only when an official mapping, including any relevant position distinctions, supports it. Preserve ambiguous mappings as candidate sets. The source supports federal-job language and does not establish performance on private-sector employer descriptions. Document whether acquisition uses current announcements or a historical endpoint; do not infer complete historical coverage from a working current-search API.

### 3.5. SAM contract opportunities and USAspending transactions

The [SAM Contract Opportunities Public API][sam-opportunities] provides public procurement records with NAICS and description information, subject to a public account/API key and documented query limits. Use only public notices and attachments. Missing descriptions, current-version records, and date-window limits affect corpus completeness.

[USAspending's official API][usaspending-api] supports public award, transaction, and subaward downloads. Its [analyst guide][usaspending-guide] documents NAICS in contract transaction and award-summary downloads. Procurement descriptions are activity/requirement text written in a contracting context; they are not establishment-owner business descriptions. The prime award's NAICS does not automatically identify every subrecipient's industry.

Keep `transaction_description` or the relevant narrative separate from `naics_description`, which is reference text. Deduplicate related notices, awards, modifications, and repeated requirements across both systems. Preserve recipient, award, and transaction identifiers at their actual levels rather than treating every transaction as a separate business.

### 3.6. Public pilots: SBA Small Business Search and TCEQ

**SBA Small Business Search.** The [public search interface][sbs] supports narrative/keyword queries, NAICS filtering, and an Export control. Public profiles contain capabilities narratives and code lists. Retain it as a public-search pilot. A documented nationwide corpus endpoint, complete historical coverage, export limits, and the intended mass-reuse terms were not established here. Public visibility does not justify claiming a reproducible bulk training corpus.

**TCEQ Central Registry.** The [Texas open-data portal][tceq] expressly offers downloadable regional records without a public-information request. Its [regional schema][tceq-dataset] includes `reg_ent_desc_txt` for the primary business description and `indus_type_cd_name` for NAICS. Retain it as a public-record/text-quality pilot. Verify narrative authorship, nonmissing and informative text, taxonomy copying, duplicates, and classification vintage before treating it as independent business-language supervision.

### 3.7. Public reference material

| Source | Appropriate use | Excluded claim |
| --- | --- | --- |
| [O*NET database][onet] and [crosswalks][onet-crosswalks] | Curated occupational profiles, task/skill information, auxiliary supervision, and taxonomy mapping. Preserve release and [license conditions][onet-license]. | A large independent employer job-description corpus. |
| [BLS Occupational Outlook Handbook][ooh] | Public editorial descriptions and downloadable XML text. | Independent observed descriptions of individual jobs. Photographs have separate rights. |
| [SOC coding/title resources][soc-titles] | Reference vocabulary, label checks, and taxonomy-copy detection. | Empirical evidence of performance on employer language. |
| [Census industry/occupation indexes][acs-writeins] | Coding dictionaries, synonyms, and contamination checks. | Independent observations, apart from the separately identified public-use write-in samples. |

### 3.8. Revised training and evaluation priorities

| Source family | Proposed role | Admission requirement |
| --- | --- | --- |
| Verified DBE/UCP exports | NAICS business-text training pilot. | Demonstrated text/code alignment, field provenance, edition, and permitted extraction. |
| OFLC LCA/PERM/H-2B disclosures | SOC job-title training pilot. | Exact release layout and documented occupational mapping. |
| ACS public-use write-ins | SOC and mixed-depth NAICS text training or held-out evaluation. | Release/entity/duplicate separation and candidate mappings. |
| USAJOBS public announcements | Supplemental federal-role text. | Supported mapping from federal series and relevant job context. |
| SAM public opportunities and USAspending contract transactions | Supplemental procurement-activity text for NAICS. | Keep the input genre distinct; deduplicate procurement lineages. |
| OSHA ITA | Retain as an establishment-description evaluation source. | Keep evaluation employers and duplicate clusters out of training. |
| SBS and TCEQ | Public pilots. | Resolve bulk reproducibility or text-quality questions before promotion. |
| O*NET, OOH, and coding indexes | Auxiliary reference material. | Separate curated/reference content from independent text observations. |

CareerOneStop/NLx is not in this acquisition shortlist. It may be reconsidered only after the required access/license grant and the intended use are confirmed; the present document does not assume either.

## 4. Public administrative records and establishment linkages

These sources release record-level data, but their records belong to selected reporting, lending, procurement, or regulatory populations. They are not general establishment frames.

| Source and official access | Public product and proposed use | Boundary |
| --- | --- | --- |
| [OSHA ITA][ita] | Released establishment summary records; text/code evaluation and selected establishment linkages. The [dictionary][ita-dictionary] includes establishment IDs, company/EIN fields, NAICS, code vintage, and industry description. | Preserve filing-rule selection and missing/invalid identifiers. Linkage does not establish complete corporate ownership. |
| [OSHA inspections/citations][osha-data] | Published inspection and violation data for regulatory-profile diagnostics. | Complete investigation files and all internal enforcement material are not implied. Targeted inspections do not estimate industry-wide hazard prevalence. |
| [EPA TRI][tri] | Public facility records, industry codes, and reported parent-company fields. | Regulatory selection, revisions, and the definition of reported parent relationships constrain interpretation. |
| [EPA FRS][frs] | Public state/national CSV packages for facility identity, geography, industry, and program linkage. | Use the public downloads. Internal FLA tools and restricted services are excluded. FRS is not an independent business-narrative source. |
| [EPA GHGRP][ghgrp] | Public facility data, reported-parent files, ownership percentages, and crosswalks. | Only publicly releasable fields; confidential business information is excluded. Link overlapping facilities before assigning evaluation splits. |
| [SBA PPP][ppp] | Public loan-level CSV disclosures and dictionary. | Pandemic-program finance relationships only; not a general employer frame or reliable employment-count source. |
| [SBA 7(a)/504][sba-loans] | Public loan-level CSV disclosures and dictionary. | Selected borrowers and credit relationships. Do not treat reported jobs supported as literal measured employment. |
| [SAM Public Entity API][sam-entity] and [Public extracts][sam-extracts] | Public registered-entity identifiers, addresses, NAICS, and related disclosed registration fields. | Registration/key required. Exclude FOUO/Sensitive data, opted-out entities, restricted hierarchy, and EIN/TIN. No independent narrative is assumed. |

TRI/GHGRP/FRS can support facility and reported-parent linkage tests; those relationships do not establish competition or supply-chain dependence. Loan data can support lender–industry and program-participation profiles; those relationships do not describe the whole industry population. Preserve those distinctions in target names and scoring.

The SBA loan datasets carry the publisher's U.S. Government Works designation. For other public records, record the specific release terms instead of applying a blanket public-domain label to every narrative or attachment hosted by a government agency.

## 5. International public products

International comparisons remain a separate suite. Preserve each country's classification, entity unit, geography, license, and official mapping limitations.

| Source and official access | Public product | Limitation |
| --- | --- | --- |
| [Mexico DENUE][denue] | INEGI's public establishment directory and [download services][denue-download]. | SCIAN is not U.S. NAICS. Preserve the release, employment-size bands, and documented coverage. |
| [Canada Open Database of Businesses (ODBus)][odbus] | Downloadable compilation of business names, locations, and industry information where supplied. | Incomplete coverage. This is separate from Statistics Canada's confidential Business Register. Preserve source licenses and Canadian classification editions. |
| [U.K. Companies House][companies-house] | [Free bulk company snapshots][companies-house-download] with registered-office and SIC information. | Legal companies are not establishments; U.K. SIC is not NAICS. |

Australia's ABR industry/activity recommendation has been removed. Public ABN identity lookup does not substitute for the nonpublic ANZSIC and geocoded business fields needed for that proposed use.

## 6. Exclusions and changes to the previous source list

| Removed or narrowed item | Reason and resulting treatment |
| --- | --- |
| Australia's ABR industry/activity and geocoded bulk data | [ANZSIC codes/descriptions, business addresses, and geocodes are nonpublic][abr-fields]; the relevant [agency products require eligible government-agency access][abr-products]. Removed from candidates and rollout. |
| CareerOneStop/NLx as an available training corpus | The [agreement][cos-registration] requires notification granting a license, restricts use to the declared purpose, and prohibits modifying the data. Public advertisements remain visible, but project access/reuse is not established. Removed from the training shortlist. |
| QCEW, OEWS, and ORS underlying microdata | Restricted according to [BLS][bls-restricted]. Only their named public aggregate products remain. |
| Underlying LEHD employer–employee microdata | [Confidential microdata require approved restricted access][lehd]. Only public tabulations remain. |
| SAM FOUO/Sensitive fields | [GSA distinguishes these from Public data][sam-entity]. Removed from public linkage assumptions. |
| Full OFLC applications and undisclosed narratives/identifiers | The [disclosure product omits these fields][oflc]. Retain released title/code records only where the layout supports them. |
| Synthetic LBD | Remains excluded: it is synthetic and [application-mediated][synlbd-access], not the proposed directly observed public establishment evidence. This does not imply that synthetic-data access and confidential LBD access are the same. |
| Unspecified state corporation registries | No named product was established for audit. Removed as a usable source category; this is not a claim that all state registries are nonpublic. |

Public Census business tables and IRS migration aggregates remain in the inventory, but their inclusion does not authorize or require confidential establishment or taxpayer data.

## 7. Specification structure and provenance

Keep evaluation evidence and code–text training in separate specifications.

| Specification | Purpose | Core rule |
| --- | --- | --- |
| Evaluation evidence | Empirical relationships and held-out text/code tests. | Final-test observations, entities, and derivative text must not influence fitting or model selection. |
| Code–text training | Text paired with a source-assigned code. | Record author, assignment authority, classification edition, mapping uncertainty, access, terms, and split group for every observation. |

Classify text provenance into at least four categories:

1. **Independent observation:** respondent-, employer-, or official-authored text attached to an actual case, job, business, or procurement record.
2. **Curated description:** expert or editorial occupational/industry descriptions.
3. **Taxonomy/index text:** titles, code descriptions, synonyms, and coding dictionaries.
4. **Generated or templated text:** system-generated labels and repeated templates.

Only the first category can contribute to the objective of many independently authored real-world texts per code, and it still requires duplicate/template checks. Public access does not change that requirement.

### 7.1. Acquisition manifest

For every retained product, record:

- Publisher, product name, public access class, exact URL, and any account/key requirement.
- Reference period, release date when documented, retrieval timestamp, classification system/edition, and geographic vintage.
- Requested filters, sort order, pagination, returned counts, and known truncation or export limits.
- Unmodified source files or permitted API responses, SHA-256 hashes, and dictionary/layout versions.
- Terms or license, redistribution status, training-use status, and third-party restrictions where identified.
- Verification status: publisher-documented access, successful sample retrieval, complete acquisition, and measured field coverage as separate milestones.

Use only publicly released identifiers. An identifier collected by the agency is not necessarily present in the public product. Record explicitly when an expected linkage key is unavailable.

### 7.2. Text observation manifest

```text
source_id, source_product, source_record_id
raw_text, text_role, author_class, assignment_authority
native_code, native_code_system, native_vintage
canonical_exact_code, canonical_candidate_set
entity_key, location_key, observation_date, retrieval_date
access_class, license_id, redistribution_allowed, ml_training_status
template_flag, taxonomy_copy_flag
cross_source_duplicate_cluster, split_group_id
```

Assignment authority should distinguish, for example, Census coding, employer application, DBE certification, contracting-official assignment, and unknown provenance. A source-assigned code is not automatically an expert-validated label. Keep missing or ambiguous authority explicit.

## 8. Leakage controls and evaluation design

### 8.1. Proposed replacement for R8.4

> No final-test observation, text derivative, natural entity cluster, or near-duplicate cluster may be used for training, curriculum construction, hard-negative mining, prompt/example construction, threshold setting, hyperparameter tuning, representation selection, or model selection. Establish exclusion groups and assign splits before model-dependent feature construction or sampling. Use cross-source entity and duplicate information to prevent any group from straddling splits.

For ITA, use released, usable EIN/company/establishment information and documented fallbacks. For procurement and directory sources, use public UEIs or other released identifiers and maintain linkage uncertainty. Do not assume SAM or OFLC supplies public EINs. For facilities, preserve FRS and program identifiers and group by the relevant reported parent where parent links are evaluated.

| Holdout | Purpose | Implementation |
| --- | --- | --- |
| Group/entity | Prevent memorization of a business, person, facility, or posting lineage. | Assign the entire relevant linked cluster to one partition. |
| Source | Test transfer beyond one institution's language and coding process. | Reserve an entire source family, such as a write-in release, for evaluation. |
| Time | Test prospective performance and classification drift. | Training information must precede the evaluation information cutoff. |
| Geography, when appropriate | Test transfer across directory practices or regional language. | Reserve states or other explicitly defined regions. |

Source holdouts do not automatically establish statistical independence. ACS-derived products share a survey source, and different regulatory or procurement systems can contain the same firms, facilities, and text. Record those overlaps.

### 8.2. Duplicate and taxonomy-copy checks

Preserve original text, then compute deterministic normalized versions for exact duplicate detection. Use character/word shingles and a reproducible near-duplicate method across sources. An optional semantic duplicate detector should be separate from the embedding candidate under evaluation.

Entity linkage and text similarity serve different purposes: related entities can use different wording, and unrelated identifiers can carry identical syndicated text. Use both when defining exclusion groups. Freeze the final-test partition before model-driven example selection.

Compare candidate text against canonical and historical NAICS/SOC titles, Census indexes, O*NET alternate titles, OOH titles, and source-provided code descriptions. Flag exact and near copies separately. In particular, distinguish:

- USAspending narrative descriptions from its `naics_description` reference field.
- OFLC application `JOB_TITLE` from `SOC_TITLE` and equivalent reference fields.
- Respondent write-ins from Census coding-index entries.
- Employer/business narratives from generated directory labels or copied taxonomy definitions.

### 8.3. Measurement and uncertainty

Keep measurement type separate from public-access class. A public administrative table, survey estimate, modeled flow, and national-account estimate have different uncertainty properties. [LEHD explicitly describes its products as tabulated/modeled administrative data][lehd]; the absence of a probability-sample standard error is not zero uncertainty.

Use a schema such as:

```text
measurement_type:
  direct_admin_tabulation
  survey_estimate
  survey_model_estimate
  national_accounts_estimate
  modeled_flow_estimate
  program_record
  curated_reference

uncertainty_type:
  replicate_se
  bootstrap_se
  published_moe
  model_uncertainty
  disclosure_perturbation
  not_applicable
  unknown
```

Preserve suppression, imputation, allocation, and revision flags. A cell that is unpublished or lacks adequate sample support must not become an apparently observed detailed target through an undocumented allocation.

## 9. Revised rollout

1. **First evaluation wave:** acquire public QCEW aggregates, OEWS published estimates, Economic Census tables, IRS migration aggregates, Census published flow tables, and BEA input–output accounts. Define each target at its released resolution and verify the classification edition.
2. **Text pilot:** acquire an ACS write-in sample, a small number of verified DBE exports, OFLC title/code disclosures, USAJOBS public announcements, and public procurement descriptions. Measure actual text completeness, duplicate rates, and exact detailed-code coverage before adopting a source.
3. **Second evaluation wave:** add SIPP and ATUS public-use files; public J2J/LODES tabulations; ORS published estimates; and disclosed OSHA, TRI/GHGRP/FRS, SBA loan, and SAM Public records where they answer a defined target question.
4. **Public pilots:** keep SBS outside the committed bulk pipeline until extraction is reproducible. Keep TCEQ text in pilot status until authorship and informative text/code coverage are established. Current public visibility alone does not establish a historical corpus.
5. **International suite:** consider DENUE, ODBus, and Companies House only after the U.S. benchmark is stable. Keep foreign classifications and mapping uncertainty explicit. ABR industry data are excluded.

Retain ITA text as evaluation-only unless its role is deliberately reassigned before any training or model selection. Source acquisition and access checks do not establish performance: each relatedness, retrieval, and prediction use still requires its own evaluation and adoption rule.

[bls-restricted]: https://www.bls.gov/rda/data/restricted-data.htm
[qcew]: https://www.bls.gov/cew/downloadable-data-files.htm
[qcew-open]: https://www.bls.gov/cew/additional-resources/open-data/home.htm
[qcew-naics]: https://www.bls.gov/cew/classifications/industry/naics-2022.htm
[oews]: https://www.bls.gov/oes/tables.htm
[oews-research]: https://www.bls.gov/oes/oessrcres.htm
[oews-technical]: https://www.bls.gov/oes/current/oes_tec.htm
[ors]: https://www.bls.gov/ors/data.htm
[ors-faq]: https://www.bls.gov/ors/questions-and-answers.htm
[employment-matrix]: https://www.bls.gov/emp/data/occupational-data.htm
[atus-faq]: https://www.bls.gov/tus/questions-and-answers.htm
[atus-files]: https://www.bls.gov/tus/data/datafiles-2025.htm
[atus-dictionary]: https://www.bls.gov/tus/dictionaries/atusintcodebk25.pdf
[atus-cps-dictionary]: https://www.bls.gov/tus/dictionaries/atuscpscodebk25.pdf
[acs-pums]: https://www.census.gov/programs-surveys/acs/microdata.html
[cps]: https://www.census.gov/data/datasets/time-series/demo/cps/cps-basic.html
[sipp]: https://www.census.gov/data/datasets/2024/demo/sipp/2024-data.html
[sipp-guide]: https://www2.census.gov/programs-surveys/sipp/tech-documentation/methodology/2024_SIPP_Users_Guide.pdf
[ipums-usa]: https://usa.ipums.org/usa/data.shtml
[ipums-usa-terms]: https://usa.ipums.org/usa/terms.shtml
[ipums-cps]: https://cps.ipums.org/cps/data.shtml
[ipums-cps-terms]: https://cps.ipums.org/cps/terms.shtml
[economic-census]: https://www.census.gov/programs-surveys/economic-census/data.html
[lehd]: https://lehd.ces.census.gov/data/
[j2j-subsector]: https://lehd.ces.census.gov/data/j2j_subsector_research.html
[irs-migration]: https://www.irs.gov/statistics/soi-tax-stats-migration-data-2023-2024
[commuting]: https://www.census.gov/topics/employment/commuting/guidance/flows.html
[migration]: https://www.census.gov/topics/population/migration/guidance/county-to-county-migration-flows.html
[bea-io]: https://www.bea.gov/data/industries/input-output-accounts-data
[cbp]: https://www.census.gov/programs-surveys/cbp/data/datasets.html
[cbp-2023-fields]: https://api.census.gov/data/2023/cbp/variables.html
[nes]: https://www.census.gov/data/developers/data-sets/nonemp-api.html
[bds]: https://www.census.gov/programs-surveys/bds.html
[susb]: https://www.census.gov/programs-surveys/susb/data/datasets.html
[faf]: https://www.bts.gov/faf
[acs-writeins]: https://www.census.gov/topics/employment/industry-occupation/guidance/indexes.html
[census-occupation]: https://www.census.gov/topics/employment/industry-occupation/about/occupation.html
[census-codes]: https://www.census.gov/topics/employment/industry-occupation/guidance/code-lists.html
[ny-dbe]: https://catalog.data.gov/dataset/certified-disadvantaged-business-enterprises-dbes-in-the-nys-unified-certification-program
[ny-dbe-dictionary]: https://data.ny.gov/api/views/pfeu-dsx6/files/52vKjRAxlugQptjoFJOKk7wAQjlIGLiDR9FliVBfRw4?download=true&filename=NYSDOT_Certified_DBEs_DataDictionary.pdf
[ma-dbe]: https://www.diversitycertification.mass.gov/BusinessDirectory/BusinessDirectoryDBEDownload.aspx
[az-dbe]: https://azdot.gov/business/adot-business-coach-demand/preparing-bid/supplier/dbe-suppliers
[md-dbe]: https://economicmobility.maryland.gov/what-we-provide/certified-business-directory
[nd-dbe]: https://www.dot.nd.gov/sites/www/files/documents/civil-rights/ND-DBE-FAQs.pdf
[sc-dbe]: https://dbesearch.apps.scdot.org/
[oflc]: https://www.dol.gov/agencies/eta/foreign-labor/performance
[perm-layout]: https://www.dol.gov/sites/dolgov/files/ETA/oflc/pdfs/PERM_Record_Layout_FY2026_Q2.pdf
[usajobs-api]: https://developer.usajobs.gov/api-reference/get-api-search
[usajobs-terms]: https://developer.usajobs.gov/apirequest/index
[sam-opportunities]: https://open.gsa.gov/api/get-opportunities-public-api/
[sam-entity]: https://open.gsa.gov/api/entity-api/
[sam-extracts]: https://open.gsa.gov/api/sam-entity-extracts-api/
[usaspending-api]: https://api.usaspending.gov/docs/endpoints
[usaspending-guide]: https://www.usaspending.gov/federal-spending-guide
[sbs]: https://search.certifications.sba.gov/advanced
[tceq]: https://data.texas.gov/stories/s/Texas-Commission-on-Environmental-Quality-Central-/6cbq-tcyi/
[tceq-dataset]: https://data.texas.gov/dataset/Texas-Commission-on-Environmental-Quality-Central-/t34q-qzi3
[onet]: https://www.onetcenter.org/database.html
[onet-crosswalks]: https://www.onetcenter.org/crosswalks.html
[onet-license]: https://www.onetcenter.org/license_db.html
[ooh]: https://www.bls.gov/ooh/about/ooh-developer-info.htm
[soc-titles]: https://www.bls.gov/ors/factsheet/classifying-jobs.htm
[ita]: https://www.osha.gov/itadata
[ita-dictionary]: https://www.osha.gov/sites/default/files/summary_data_dictionary.pdf
[osha-data]: https://www.osha.gov/data
[tri]: https://www.epa.gov/toxics-release-inventory-tri-program/tri-basic-data-files-calendar-years-1987-present
[frs]: https://www.epa.gov/frs/frs-data-download-options
[ghgrp]: https://www.epa.gov/ghgreporting/data-sets
[ppp]: https://data.sba.gov/dataset/ppp-foia
[sba-loans]: https://data.sba.gov/dataset/7a-504-foia
[denue]: https://www.inegi.org.mx/app/mapa/denue/
[denue-download]: https://www.inegi.org.mx/app/descarga/
[odbus]: https://www150.statcan.gc.ca/n1/pub/21-26-0003/212600032023001-eng.htm
[companies-house]: https://www.gov.uk/guidance/companies-house-data-products
[companies-house-download]: https://download.companieshouse.gov.uk/en_output.html
[abr-fields]: https://www.abr.gov.au/business-super-funds-charities/applying-abn/your-abn-details-abr
[abr-products]: https://www.abr.gov.au/government-agencies/accessing-abr-data/abr-data-products-and-services
[cos-registration]: https://cloudfront.careeronestop.org/Developers/WebAPI/registration.aspx
[synlbd-access]: https://www.census.gov/programs-surveys/ces/data/public-use-data/synthetic-longitudinal-business-database/access-the-synlbd.html
