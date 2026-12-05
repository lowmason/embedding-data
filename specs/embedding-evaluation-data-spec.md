# Embedding evaluation data

> For agentic workers: REQUIRED NEXT SKILL: derive-roadmap — do not plan this
> spec directly and do not split it into per-subsystem plans.

This specification defines the evaluation data for industry (NAICS),
occupation (SOC), and U.S. geography embeddings. Its benchmark targets measure
how industries, occupations, and places relate in practice. It covers three
core sources — OSHA Injury Tracking Application establishment summaries,
American Community Survey microdata through IPUMS USA, and Current Population
Survey microdata through IPUMS CPS — plus the code harmonization, geography
hierarchy, and output tables they share. Evidence
sources admitted by [the evidence-sources spec](uncovered-uses-evidence-sources.md)
add further families, each adopted by its own roadmap stage. The
*evaluation protocol* that scores embeddings against these targets is
deliberately excluded and belongs to a successor spec (see Out of scope), which
is [evaluation-protocol.md](evaluation-protocol.md) *(owner, 2026-11-18)*. Its Sections 3
and 4 cover ITA co-ownership and the 2023 ITA area mix *(owner, 2026-11-23)*. Its Section 5
covers the USAspending vendor links *(owner, 2026-11-23)*. Its Section 6 covers the TRI
parent links *(owner, 2026-11-23)*. Sections 7 and 8 cover BEA input–output
tables and descriptive CPS job-change flows. R1.2 governs free access. R8.1
limits shared IPUMS outputs to aggregates, and R8.3 covers the public
record-level outputs.

## Design provenance

This spec synthesizes one design session, held 2026-10-12, which selected the
sources, samples, and variables, and the extract scripts and variable sheets
that session produced. Facts about each source were checked against its
documentation during the session.

**Locator scheme.** Requirements cite their basis by locator:

| Locator | Source | Standing |
| --- | --- | --- |
| **D** | Design session, 2026-10-12 | Binding for the choices made there: sources, samples, variables, universes. |
| **XA** | `acs_benchmark_extract.py`, with `acs_benchmark_samples_variables.xlsx` | Executable ACS extract definition. First submitted 2026-10-12; actual three-delivery sample/variable and full-file parity verification recorded 2026-10-15 in the [Stage 7 finding](findings/stage-7-ipums-extract-verification.md), including flag/metadata limits. *(owner, plan 1, 2026-10-12; verified, plan 7, 2026-10-15)*. |
| **XC** | `cps_benchmark_extract.py`, with `cps_benchmark_samples_variables.xlsx` | Executable CPS extract definition. First submitted 2026-10-12; actual monthly/ASEC variable and full-file parity verification recorded 2026-10-15 in the [Stage 7 finding](findings/stage-7-ipums-extract-verification.md), including source-scheme and flag/metadata limits. *(owner, plan 1, 2026-10-12; verified, plan 7, 2026-10-15)*. |
| **ITA** | OSHA ITA data page and Summary Data Dictionary (`osha.gov/itadata`) | Primary documentation for R2. |
| **USA** | IPUMS USA variable, geography, and terms pages (`usa.ipums.org`) | Primary documentation for R3. |
| **CPS** | IPUMS CPS variable and code pages (`cps.ipums.org`) | Primary documentation for R4. |
| **BLS** | BLS CPS technical documentation; Census CPS industry and occupation classification page | Classification change dates and code lists. |

**Provenance markers.** *(chosen; D)* marks a decision from the session.
*(verified; …)* marks a documented fact checked on 2026-10-12. *(implemented;
…)* marks a requirement already encoded in a script. *(added at synthesis)*
marks a requirement proposed while writing this spec and not discussed in the
session; treat these as proposals to accept or strike. *(open — …)* marks a fact
or number that only verification or measurement can settle.

**Adjudication status.** The session's choices were made interactively with the
project owner; there were no external reviews to adjudicate. The design
environment could not reach the IPUMS API, so every fact that only a live
request can confirm carries an *(open)* marker discharged in Verification.

**Scripts and spec.** XA and XC implement R3.5 and R4.5. Where a script and this
spec disagree, this spec governs and the script is corrected.

**Relationship to training corpora.** On 2026-12-01 the owner restored all three
evaluation domains to the active roadmap and added independently sourced text
paired with NAICS or SOC codes as a training-data deliverable. The
[corpus specification](completed/code-text-corpus.md) governs source admission, permitted uses, and the
exclusion of held-out entities and duplicate evaluation text from training. The sources
inventory supplies candidates for that work. R8.4 governs the evaluation
tables and ITA descriptions in this specification. [Current scope and work](naics-evaluation-data-roadmap.md#current-scope-and-work) ·
[Candidate sources](embedding-eval-training-sources.md)

**Naming.** Filed as `embedding-evaluation-data.md` rather than
`naics-benchmark.md`: the same tables evaluate the SOC and geography embedders,
and the file defines data, not the benchmark protocol.

## Problem

`naics-embedder` is built to respect the NAICS hierarchy — a Lorentz hyperboloid
projection and a structure-aware curriculum — so scoring it only against that
hierarchy rewards reproducing its own training signal. Two industries can sit
far apart in the tree and close together in practice: they hire the same
occupations, locate in the same places, and trade workers. The same holds for
occupations and places. Measuring that requires microdata, and four gaps stand
in the way:

- **No free establishment universe.** The closest public U.S. file, the Census
  synthetic Longitudinal Business Database, carries 3-digit SIC codes, no
  geography, and synthetic values, and is available only by application. Every
  free establishment file with real employment is the byproduct of a program
  with its own selection rule (D).
- **Codes arrive at mixed depth and mixed vintage.** ACS reports some industries
  and occupations only at aggregated levels; CPS reports Census codes with no
  NAICS or SOC strings; ITA has mixed three NAICS vintages since its 2023 data
  (USA, CPS, ITA).
- **Geography is not a tree.** Metropolitan areas cross state lines, non-metro
  counties belong to none, and the worker microdata identify PUMAs rather than
  counties (D, USA).
- **Imputed values look like observed ones.** The Census Bureau allocates
  missing codes, crosswalks older respondents' industry codes in multi-year
  files, and assigns 2020 PUMAs to pre-2022 respondents; CPS carries codes
  forward under dependent interviewing. Left unflagged, each manufactures
  relatedness (USA, CPS).

## Core principle

**Relatedness is observed, never assumed.** Every benchmark target is computed
from records in the admitted sources (R1.1), or taken as published from an admitted
published aggregate (R7.5). No target is derived from the NAICS, SOC, or
geographic code structure, because that structure is what the embeddings are
trained on; the formal trees enter only as node and edge tables, used by tasks
that say they test hierarchy consistency. Values a source imputed — Census
allocations, crosswalked codes, allocated PUMAs, dependent-coded carry-forwards
— are flagged at ingestion and excluded from headline targets unless a
requirement says otherwise.

This principle governs code parsing (R5), geography (R6), and every target
family (R7).

## Requirements

### R1 — Sources and access

**R1.1** The required path draws on three core sources:

| Source | Unit | Years | Role |
| --- | --- | --- | --- |
| OSHA Injury Tracking Application (ITA), Form 300A summaries | Establishment-year | 2016–2025 | Employment, hours, NAICS, address, and employer-written industry text |
| American Community Survey (ACS) PUMS, via IPUMS USA | Person (worker) | 2023–2024 core | Staffing patterns, area mixes, worker profiles, commuting and migration flows |
| Current Population Survey (CPS), via IPUMS CPS | Person-month panel and ASEC | 2025 on | Job-change flows, last-year versus current job, job-related state migration |
| EPA Toxics Release Inventory (TRI) basic data files | Facility-year | Reporting years 2022–2024 | Industries that one U.S. parent operates together, and each parent's industries |
| USAspending.gov contract subawards, joined by UEI to the SAM.gov public entity extract | Prime–subcontractor firm pair | Fiscal years 2024–2026, one SAM.gov monthly snapshot | Industries linked as supplier and buyer through federal subcontracts |
| BEA benchmark input–output accounts, detail Use table | BEA detail commodity × industry | 2017 benchmark | Published commodity flows to buying industries (non-headline) |

ITA supplies establishments; ACS and CPS supply the workers behind
establishments' industries and occupations. *(chosen; D)*

**R1.2** All sources are free. A free account or API key is allowed. Its key is handled
like `IPUMS_API_KEY`. ITA files are U.S. government works
published for public use. IPUMS requires an account registered for each
collection and an API key, read from `IPUMS_API_KEY`; the key is never written
to a file, a log, or a manifest. *(verified; ITA, USA — key handling added at
synthesis)*

**R1.3** Register IPUMS USA with the statement agreed in the session (539
characters), and reuse it for IPUMS CPS with CPS named as the source:

> I am developing an evaluation benchmark for embeddings of industry (NAICS),
> occupation (SOC), and geographic hierarchies. Such embeddings are usually
> tested only against the formal code trees. From ACS PUMS industry and
> occupation codes, geography (PUMAs crosswalked to counties and metro areas),
> and worker characteristics, I will build aggregate measures of how industries,
> occupations, and places relate in practice and test whether embedding
> distances track them. Outputs are aggregate only; I will not attempt to
> identify individuals.

*(chosen; D)* Both collections approved the registration, and the account's
first extracts were delivered on 2026-10-12 (see Rollout). *(owner, plan 1,
2026-10-12)*

**R1.4** Raw downloads are immutable and kept as delivered: ITA zip and CSV
files; IPUMS `.csv.gz` data with its `.xml` DDI codebook and the submitted
definition (`extract.json`). A manifest records each raw file's source URL or
IPUMS sample IDs, extract number, retrieval time, SHA-256, and client version.
Transformations read raw files and write derived Parquet; nothing edits a raw
file. *(added at synthesis; `extract.json` implemented in XA, XC)* Files
delivered before the manifest existed are recorded with their modification time
and the `uv.lock` client version, each flagged as a proxy. *(owner, plan 1,
2026-10-12)*

### R2 — OSHA ITA establishment summaries

**R2.1** Acquire every Form 300A summary file from 2016 through the current year
from the ITA data page. The current-year file grows while submissions continue —
the 2025 file covers submissions through 2026-08-31 — so record its through-date
and re-acquire until OSHA moves it to the historical list. *(verified; ITA)* The
2025 case-detail file (Forms 300 and 301) is also acquired and converted; it feeds
no target. *(owner, plan 2, 2026-10-12)*

**R2.2** **ITA is a program-selected subset, not a frame.** Filing is required
of establishments with 250 or more employees outside the partially exempt
industries and of those with 20–249 employees in a designated industry list;
about 385,000 establishments filed for 2023. OSHA retains filings from
establishments that were not required to submit and does not validate employee
counts. Every ITA target states this universe, and none is described as
representative of all establishments. *(verified; ITA)*

**R2.3** Stack all years into one establishment-year table keyed on
`year_filing_for`, harmonizing delivered-format and dictionary changes:
`establishment_id`, present from 2016 and documented as the summary-to-case
link from the 2023 data; the split of size code `2` into `21` and `22` from
the 2023 data; and NAICS codes that may be 2012, 2017, or 2022 vintage from
the 2023 data, identified by `naics_year`. *(verified; ITA;
specs/findings/v1-v3-ita-verification.md — owner, plan 3, 2026-10-13)*

The delivered files differ from that account. `establishment_id` is present
in every year from 2016; the 2016–2023 dictionary defines it per user account, and
OSHA assigns a new one when a profile is re-created. The 2023 and later files still
carry code `2` for some establishments, so a harmonized size class merges `21` and
`22` into `2` beside the native code, and `2` is never split. Files before 2023
carry no `naics_year`; the dictionary states that data through 2022 use 2012 NAICS,
so those rows take 2012, marked as supplied by the dictionary. *(owner, plan 2,
2026-10-12)* A delivered `naics_year` other than 2012, 2017, or 2022 (blank
beside a code in the 2023 file; `0` in the 2024 and 2025 files, and `2025` on
three 2025 rows) is stored as null and marked by `flag_naics_year_unknown`; the
code and the row are kept. An `establishment_type` with no digit in it becomes
null, and `total_hours_worked` written in scientific notation is read as the
whole number it spells; every other non-integer value fails the build.
*(owner, plan 2, 2026-10-12)*

**R2.4** Retain `establishment_name`, `establishment_id`, `ein`, `company_name`,
`street_address`, `city`, `state`, `zip_code`, `naics_code`, `naics_year`,
`industry_description`, `establishment_type`, `size`,
`annual_average_employees`, `total_hours_worked`, and `year_filing_for`. Injury
and illness counts stay in the raw files; they are not benchmark inputs.
*(chosen; D)*

**R2.5** Map supported NAICS codes to the 2022 vintage under R5.4, keeping the
native code and vintage. Missing stays missing and is never imputed from the
description. Six-digit format does not establish official code membership:
the delivered files include codes absent from their recorded vintage and from
all three supported structures. Retain these rows and unknown-vintage rows
with explicit mapping-status and unresolved flags; assert a canonical node or
candidate set only when official reference relationships support it. Never
correct a native code or infer its vintage from another structure or the
description. Malformed input and invalid reference structure still fail the
build. Record mapping-state and unresolved counts in V11 (ITA), rather than
requiring zero unresolved source codes. This exception applies to ITA source
defects; other sources retain R5.3/V11's parsing requirements. *(owner, Stage 4
design, 2026-10-13; specs/findings/stage-4-ita-code-preflight.md)*

**R2.6** `industry_description` is the employer's own free text from the 300A
form, up to 300 characters. Keep the original string and add a normalized
matching key (Unicode and whitespace normalized, case folded). Flag empty and
placeholder entries, and entries identical to an official NAICS title, since a
copied title is not independent text. Deduplicate on employer (`ein`, else
`company_name`) and normalized description before building pairs, because
multi-unit filers can stamp one description on every establishment. Expect
descriptions coarser than their codes — one posted 300A pairs "Healthcare" with
621610 — so every pair carries the full 2022 code path (R5.2) and can be scored
at each level. *(chosen; D)* V1 measured the field's content by year; its results
and denominators are
recorded in `specs/findings/v1-v3-ita-verification.md`. The matching key
uses NFKC, Unicode casefold and collapsed/trimmed whitespace, preserving
punctuation and the original delivered string. Empty keys and exact
placeholder keys `n/a`, `na`, `none`, `unknown`, `not applicable`,
`not specified`, `-`, `--`, and `.` are flagged. Identity to any official
2012, 2017 or 2022 NAICS title at levels 2–6, or to any official 2012, 2017
or 2022 NAICS index entry, is flagged as copied text. Titles and index
entries are flagged separately. Native-vintage identity is also reported,
with unknown vintage kept unknown. *(owner, Stage 10 design, 2026-11-13;
[stage spec](completed/ita-establishment-targets.md))* Suspected mojibake is flagged
rather than automatically repaired.
Employer grouping uses a usable EIN, else a non-empty normalized company
name, with name fallback and reconstructed EIN marked separately; blank
employer fields never form a shared employer. Unknown-employer rows
retain that flag and do not participate in employer deduplication.
*(verified; specs/findings/v1-v3-ita-verification.md — owner, plan 3,
2026-10-13)*

**R2.7** Link establishments across years using `establishment_id` as a
candidate in every delivered year. A confirmed link requires a unique ID
in each year, the same usable unreconstructed EIN, and the same normalized
full address. Exact duplicate rows collapse for linkage only; competing
same-ID records remain ambiguous. A changed-ID fallback requires a unique
match on usable unreconstructed EIN plus normalized establishment name
and full address in both years. Missing or reconstructed EINs, incomplete
addresses and conflicting keys are reported separately as weaker or
unresolved evidence, not counted as confirmed links. The required
2023→2024 and 2023→2025 persistence/address comparisons and earlier-year
diagnostics are recorded in `specs/findings/v1-v3-ita-verification.md`.
`ein` with `company_name` also supports multi-unit firm diagnostics for
R7.2; company-name fallback does not establish EIN-based co-ownership.
*(verified; specs/findings/v1-v3-ita-verification.md — owner, plan 3,
2026-10-13)*

**R2.8** Assign each establishment a county from its address, then derive
state, CBSA, division and region under R6. Use a cached Census exact
street-address geography match in the common ACS2025 county frame first;
otherwise use a HUD ZIP–county fallback only when exactly one county has
positive business-address share and its county geography is compatible.
Unmatched, non-exact, ambiguous, zero-business-share, out-of-scope and
incompatible-vintage results are retained with flags; no largest-share
county or old-Connecticut-county shortcut supplies a headline assignment.
The stratified comparison, reference quarter, Census benchmark/vintage,
conditional county agreement and limitations are recorded in
`specs/findings/v1-v3-ita-verification.md`. Stage 6 applies this adopted
rule to the full establishment table; Stage 3's sample is verification
evidence only. *(verified; specs/findings/v1-v3-ita-verification.md —
owner, plan 3, 2026-10-13)*

**R2.9** Flag, never drop, implausible records: hours per employee outside a
plausible annual range, zero or missing employment, and establishments whose
size and industry place them outside the filing rule. *(added at synthesis)*

### R3 — ACS microdata through IPUMS USA

**R3.1** **Core samples: 2023 ACS (`us2023a`) and 2024 ACS (`us2024a`),
pooled.** Both are natively coded on all three layers: industry on 2022 NAICS,
occupation on 2018 SOC, and geography on 2020 PUMAs, in use from 2022 responses
on. Add the 2025 ACS when IPUMS posts it. *(chosen; D; verified USA)*

**R3.2** **Large-n alternative: the 2020–2024 ACS 5-year sample.** It is about
2.5 times the size of the pooled core, but its consistency is partly imputed:
the Census Bureau crosswalks earlier respondents' industry codes into the final
year's scheme, and since the 2023 5-year file it assigns pre-2022 respondents a
2020 PUMA by an undocumented method. Use it only for cells the core cannot
support, keep `MULTYEAR`, and report every result built on it next to the same
result on its 2023–2024 records. *(chosen; D; verified USA)* The IPUMS sample
ID is `us2024c`, with delivered SAMPLE=202403, YEAR=2024 and all five
MULTYEAR components. *(verified V4, plan 7, 2026-10-15;
[measured finding](findings/stage-7-ipums-extract-verification.md#v4-and-v5-observed-sample-and-variable-acceptance))*

Stage 13 measured both panels for all 748,995 frozen annual shortfall keys.
The release keeps the separate annual evidence, both panels' component support,
and paired uncertainty from the same 80 signed draws.
[Five-year results](findings/stage-13-remaining-core-evaluation-verification.md#r32-targeted-five-year-comparison)

**R3.3** **Vintage comparator, optional: 2022 ACS (`us2022a`).** It shares the
core's SOC and PUMA vintages but uses 2017 NAICS, which makes it a test of
whether NAICS embeddings hold up across a vintage change. *(chosen; D)*
Stage 13 recorded 112 applicable and 100 inapplicable scopes under the
owner-approved applicability-only design. The disposition gives endpoint
mapping, support and period qualifications for each scope.
[2022 disposition](findings/stage-13-remaining-core-evaluation-verification.md#r33-optional-2022-comparator)

**R3.4** Exclude Puerto Rico Community Survey samples; Puerto Rico is not in a
census region or division. *(chosen; D)*

**R3.5** The extract is employed persons (general `EMPSTAT` code 1), delivered
as CSV with IPUMS data quality flags and an inflation-adjusted wage,
`INCWAGE_CPIU_2010`:

| Role | Variables |
| --- | --- |
| Weights | `PERWT`, `REPWTP`; `MULTYEAR` in the 5-year sample only |
| Industry | `INDNAICS`, `IND` |
| Occupation | `OCCSOC`, `OCC` |
| Universe | `EMPSTAT`, `CLASSWKR`, `GQ` |
| Worker profile | `EDUC`, `DEGFIELD`, `DEGFIELD2`, `INCWAGE`, `INCEARN`, `UHRSWORK`, `WKSWORK2`, `AGE`, `SEX` |
| Residence geography | `STATEFIP`, `REGION`, `PUMA`, `COUNTYFIP`, `MET2023`, `MET2023ERR` |
| Workplace geography | `PWSTATE2`, `PWPUMA00`, `PWMET23`, `PWMET23ERR`, `TRANWORK`, `TRANTIME` |
| Migration geography | `MIGRATE1`, `MIGPLAC1`, `MIGPUMA1`, `MIGMET23` |

*(chosen; D; implemented XA)* API acceptance of every requested name,
including the replicate-weight request, is verified for the three measured ACS
deliveries: every requested name and all 80 numbered replicates are present.
*(verified V5, plan 7, 2026-10-15;
[measured finding](findings/stage-7-ipums-extract-verification.md#v4-and-v5-observed-sample-and-variable-acceptance))*

**R3.6** The headline universe is civilian employed persons at their current
job, all classes of worker; `EMPSTATD` removes the armed forces, which general
code 1 includes. A second universe, private wage and salary workers
(`CLASSWKRD`), is built for comparison with establishment-based statistics.
*(chosen; D — second universe added at synthesis)*

**R3.7** When pooling *k* one-year samples, divide `PERWT` and
`REPWTP1`–`REPWTP80` by *k* for annual-average totals; shares are unaffected.
Standard errors use the replicate weights with the successive-difference factor
4/80. *(chosen; D)*

**R3.8** Exclude records whose `IND` or `OCC` was allocated by the Census
Bureau, as marked by the Q-prefixed flags, from headline targets, and build each
target a second time with them included as a sensitivity check. *(chosen; D —
Core principle)*

**R3.9** Parse `INDNAICS` and `OCCSOC` under R5.3, reading both as strings.
*(chosen; D; implemented XA)*

**R3.10** Keep three geographic roles distinct: residence (`STATEFIP` with
`PUMA`), workplace (`PWSTATE2` with `PWPUMA00`), and residence one year ago
(`MIGPLAC1` with `MIGPUMA1`). Area-by-industry and area-by-occupation mixes use
workplace geography, because that is where establishments are. A worker whose
`TRANWORK` is work-from-home has a workplace coded as home and is excluded from
workplace mixes by default. *(chosen; D)*

**R3.11** Never assign metros with `MET2023` alone. It names a metro only where
that metro holds a majority of the PUMA's population, and it omits MSAs whose
combined match error reaches 15%. Allocate with the IPUMS crosswalks of every
PUMA–MSA intersection and its population, and with population-weighted
PUMA-to-county factors (Geocorr 2022) for counties. *(verified; USA)*

### R4 — CPS microdata through IPUMS CPS

**R4.1** **Monthly panel: every basic monthly sample from January 2025.**
January 2025 is the first month on the 2022 Census industry codes, and
occupation has used the 2018 Census codes since January 2020, so the window
matches the ACS core's vintages. Sample IDs come from the IPUMS sample catalog,
never a hardcoded list: monthly IDs end in `b` or `s` depending on whether a
supplement ran, and October 2025 was never collected and will not be. *(chosen;
D; verified BLS, CPS; implemented XC)*

**R4.2** **ASEC: every ASEC from 2025 on.** The 2026 ASEC enters when IPUMS
posts it. *(chosen; D; implemented XC)*

**R4.3** Exclude monthly samples before January 2025, and never form a
transition spanning December 2024 to January 2025; it crosses the industry code
change. *(verified; BLS)*

**R4.4** CPS geography is consistent at the state level throughout. Metro codes
are mid-transition: rotation groups entering from May 2025 carry 2020-based CBSA
codes and the rest 2010-based codes until the phase-in completes in August 2026,
and Connecticut now uses planning-region CBSAs. Metro-level CPS targets use
August 2026 and later months, or only households whose entry month — the first
six digits of `CPSIDP` — is May 2025 or later. *(verified; CPS)*

**R4.5** Two extracts, delivered as CSV with IPUMS data quality flags:

| Role | `monthly`: labor force members (`LABFORCE` = 2) | `asec`: all persons |
| --- | --- | --- |
| Panel | `CPSIDP`, `CPSIDV`, `MISH` | `CPSIDP`, `CPSIDV` |
| Weights | `WTFINL`, `LNKFW1MWT`, `EARNWT` | `ASECWT`, `REPWTP` |
| Jobs | `IND`, `OCC`, `CLASSWKR`, `EMPSAME`, `ACTSAME` | `IND`, `OCC`, `CLASSWKR`, `INDLY`, `OCCLY`, `CLASSWLY` |
| Labor force | `LABFORCE`, `EMPSTAT`, `UHRSWORK1` | `LABFORCE`, `EMPSTAT`, `WKSWORK1`, `UHRSWORKLY` |
| Earnings | `EARNWEEK2`, `HOURWAGE2`, `PAIDHOUR`, `ELIGORG` | `INCWAGE`, with `INCWAGE_CPIU_2010` |
| Worker profile | `AGE`, `SEX`, `EDUC` | `AGE`, `SEX`, `EDUC` |
| Geography | `STATEFIP`, `REGION`, `METFIPS`, `COUNTY` | `STATEFIP`, `REGION`, `METFIPS`, `COUNTY` |
| Migration | — | `MIGRATE1`, `MIGSTA1`, `WHYMOVE` |

*(chosen; D; implemented XC)* API acceptance of `CLASSWLY` and `REGION`,
the two names not previously confirmed in the CPS documentation, is verified:
CLASSWLY is delivered in ASEC and REGION in both CPS extracts, with all required
names and 160 ASEC replicates. *(verified V5, plan 7, 2026-10-15;
[measured finding](findings/stage-7-ipums-extract-verification.md#v4-and-v5-observed-sample-and-variable-acceptance))*

**R4.6** IPUMS CPS carries Census codes, not NAICS or SOC strings. Store `IND`,
`OCC`, `INDLY`, and `OCCLY` as zero-padded four-character strings and map them
through the Census code lists for the 2022 industry and 2018 occupation
classifications, which give each category's NAICS or SOC equivalent. Do not
reuse the IPUMS USA `IND`-to-`INDNAICS` crosswalk for CPS codes: it reflects ACS
PUMS codes, which differ slightly from the full Census lists. *(verified; BLS,
USA; padding implemented XC)*

**R4.7** Link person-months on `CPSIDV`, which joins only records whose sex and
race match and whose age changes plausibly; keep `CPSIDP` for a linkage-rate
comparison, and order each person's records by `MISH`. September-to-November
2025 pairs are two-month links: flag them and keep them out of month-to-month
rates. `LNKFW1MWT` is missing for September 2025 months-in-sample 1–7.
*(verified; CPS)* `LNKFW1MWT` sits on the earlier month of a link. September
2025 has none, so September-to-November 2025 links are unweighted and enter no
weighted flow. *(owner, Stage 11 design, 2026-11-23;
[stage spec](completed/cps-job-change-flows.md))*

**R4.8** **A code change is a transition only when the respondent says the job
changed.** Under dependent interviewing, last month's industry and occupation
are carried forward when the respondent reports the same employer and unchanged
duties. Count an employment-to-employment transition only when `EMPSAME` reports
a different employer or `ACTSAME` reports changed duties; code differences
without either are flagged as coding noise and excluded. An industry move
counts only when `EMPSAME` reports a different employer. A same-employer duty
change admits an occupation move only. *(owner, Stage 11 design, 2026-11-23;
[stage spec](completed/cps-job-change-flows.md))* `EMPSAME` is undefined
in months-in-sample 1 and 5 and has documented not-in-universe gaps, so every
transition target reports the share of linked pairs with a usable flag.
Unemployment-to-employment transitions use the industry and occupation the
unemployed report for their last job. *(verified; CPS)*

**R4.9** ASEC transitions run from the longest job in the previous calendar year
(`INDLY`, `OCCLY`) to the current job (`IND`, `OCC`) among the currently
employed. `INDLY` uses the same 2022 scheme as `IND` in both measured ASEC years,
2025 and 2026;
source documentation, original-code retention and 33 discriminators per field/year
support the 2022 scheme. `9890` is the CPS Armed Forces code. Census settles it
for the 2026 basic monthly files. No 2026 ASEC document defines it, so its ASEC
2026 meaning stays unresolved by owner decision. *(verified V6, plan 7, 2026-10-15;
[measured field/year matrix](findings/stage-7-ipums-extract-verification.md#v6-field--and-year-specific-asec-industry-evidence);
owner, Stage 11 design, 2026-11-23; [stage spec](completed/cps-job-change-flows.md))*

**R4.10** Migration targets are state-to-state flows from `MIGSTA1` to
`STATEFIP`, with a job-related subset defined by `WHYMOVE`: new job or transfer,
looking for work, easier commute, and other job-related reasons. *(verified;
CPS)*

**R4.11** Use `WTFINL` for monthly cross-sections, `LNKFW1MWT` for
adjacent-month links, `EARNWT` with `ELIGORG` imposed for earner-study
variables, and `ASECWT` for the ASEC. Replicate weights exist only for the ASEC:
160 of them, with successive-difference factor 4/160. Basic monthly files carry
no design variables, so monthly standard errors come from a household-cluster
bootstrap and are labeled approximate. *(verified; CPS — bootstrap added at
synthesis)* CSV storage for weights that carry implied decimals in the
DDI is verified as literal numeric values (factor 1) for every delivered
weight family and numbered replicate; do not apply the fixed-width exponent a
second time. *(verified V7, plan 7, 2026-10-15;
[measured storage rule](findings/stage-7-ipums-extract-verification.md#v7-csvddiparquet-weight-interpretation))*

**R4.12** Earnings after March 2023 are released only rounded, so use
`EARNWEEK2` and `HOURWAGE2` throughout. `HOURWAGE2` topcodes change monthly;
apply the lowest topcode across the months analyzed. *(verified; CPS)*

### R5 — Industry and occupation codes

**R5.1** The canonical vintages are NAICS 2022 and SOC 2018. Every record keeps
its source-native code beside the canonical mapping. *(chosen; D)*

**R5.2** Build node and edge tables for each system from the official structure
files. NAICS has five levels, with the multi-code sectors 31–33, 44–45, and
48–49 each represented as one sector node; SOC has major group, minor group,
broad occupation, and detailed occupation. *(added at synthesis)*

**R5.3** **Mixed-depth codes are parsed, never truncated or guessed.** Each
parsed code carries its deepest resolved node, the set of finest-level codes it
can stand for, and an aggregation type. For `INDNAICS` the types follow the
IPUMS legend: multiple NAICS codes (`M`), part of a NAICS code (`P`), not
specified within a sector (`S`), and exception (`Z`). For `OCCSOC`, a code
aggregated with `X` records which of two reasons applies — no exact match to a
Census occupation code, or fewer than 10,000 people nationwide — because the
first reflects Census category design and the second disclosure. An unparseable
code fails the build. *(verified; USA)*
When the official references do not identify a particular aggregated OCCSOC code's
reason, retain an explicit unknown reason with provenance rather than inferring
one; supported candidate membership is still required. *(owner, Stage 8 design,
2026-10-16; [stage spec](completed/acs-codes-area-allocation.md))*
A CPS occupation category whose SOC entry is an X token takes as candidates the
detailed codes matching the token minus those that other list rows and narrower
X rows claim. Each set must be a subset of the ACS PUMS member list, whose extra
members other Census rows claim. A failed check fails the build. *(owner,
Stage 11 design, 2026-11-23; [stage spec](completed/cps-job-change-flows.md))*

**R5.4** Vintage concordances — ITA's 2012 and 2017 codes, and the 2022 ACS
comparator's 2017-based codes — carry one-to-many and many-to-many relationships
as flagged candidate sets. No relationship is resolved by picking one side.
*(added at synthesis)*

### R6 — Geography hierarchy

**R6.1** **Geography is two paths, not one chain.** Counties nest strictly in
states, census divisions, and census regions. Counties also belong to metropolitan
or micropolitan CBSAs under the 2023 OMB delineations, which can cross state
lines. Preserve the two CBSA types; counties outside both have no CBSA
membership. *(owner, Stage 5 design, 2026-10-13)* Represent geography as node and edge
tables with typed edges, never as a single tree. The non-tree structure is
deliberate: it stress-tests hyperbolic embeddings that assume tree-like
geometry. *(chosen; D)*

**R6.2** Connecticut's planning regions are its county-equivalents throughout,
matching the 2023 delineations. *(added at synthesis; consistent with CPS)*

**R6.3** Microdata areas map to counties through population-weighted allocation
factors, never through majority assignment alone. Residence PUMAs split large
counties and pool small ones. Place-of-work PUMAs follow county lines under the
standards introduced with the 2010 vintage, and 2020 place-of-work PUMAs are
identical to 2020 migration PUMAs, so commuting and migration flows share one
set of county-based units. *(verified; USA)* The selected 2020 definitions
satisfy the whole-county rule under the full-source county-to-group and
population reconciliation checks. *(verified; V8; [measured Stage 8
finding](findings/stage-8-acs-codes-area-allocation.md))*.

**R6.4** Exclude Puerto Rico and the island areas from the hierarchy. *(chosen;
D)*

### R7 — Benchmark targets and outputs

**R7.1** Every target is an aggregate carrying a point estimate, a standard
error and its method (replicate, bootstrap, or none), unweighted and weighted
counts, and its source, sample set, code vintage, and universe. *(chosen; D)*

**R7.2** Target families:

| Family | Built from | Units | Evaluates |
| --- | --- | --- | --- |
| Staffing pattern | ACS; CPS as a check | industry × occupation shares | NAICS, SOC |
| Area mix | ACS workplace geography; ITA | area × industry, area × occupation | NAICS, SOC, geography |
| Worker profile | ACS; CPS earner study | code × education, field of degree, wage quantiles, hours, weeks, age, sex | NAICS, SOC |
| Job-change flows | CPS monthly panel; ASEC | occupation → occupation, industry → industry | NAICS, SOC |
| Commuting flows | ACS | residence PUMA → workplace PUMA | geography |
| Migration flows | ACS; CPS ASEC | PUMA → PUMA; state → state, with a job-related subset | geography |
| Text–code pairs | ITA | employer description → NAICS code path | NAICS |
| Co-ownership | ITA | industry × industry within an employer (`ein`) | NAICS |
| TRI parent links | EPA TRI | industry × industry within a U.S. parent, and parent × industry | NAICS |
| Vendor links | USAspending subcontracts; SAM.gov entity NAICS | supplier industry → buyer industry, as firm shares | NAICS |
| Input–output use | BEA 2017 benchmark Use table | commodity → buying industry, as input and customer shares | NAICS (non-headline) |

The co-ownership family is *(added at synthesis)*; the TRI parent links family is *(owner, Stage 5 design, 2026-11-18; [stage spec](completed/tri-parent-links.md))*; the vendor links family is *(owner, Stage 14 design, 2026-11-18; [stage spec](completed/usaspending-vendor-links.md))*; the input–output use family is *(owner, Stage 15 design, 2026-11-23; [stage spec](completed/bea-input-output-tables.md))*; the others are *(chosen; D)*.

The ACS wage microdata are a person-level analysis file, not a target family. The
worker-profile family above is unchanged. *(owner, plan 14, 2026-11-19)*

**R7.3** Every target reports its unweighted count. The minimum count for
headline use is set for each family from its observed distributions, not picked
here. The [V9 ITA NAICS decision](findings/v9-ita-naics-minimum-counts.md) sets
it for ITA co-ownership, the 2023 ITA area mix and ITA text–code pairs. That
decision left other families for later measured V9 decisions.
*(owner, plan 12, 2026-11-17)*
The matched-month recurrence rule yielded no headline minimum for the selected
Stage 11 CPS job-change flows. This bundle supports descriptive reporting only.
[CPS headline-use decision](naics-evaluation-data-stage-29-findings.md#1-decision) *(owner, plan 27, 2026-11-30)*
The [V9 USAspending decision](findings/v9-usaspending-minimum-counts.md) sets it for the
USAspending vendor-link family, with one value for `supplier_share` and one for
`buyer_share`. That family is no longer among the families whose minimum stays open.
*(owner, plan 19, 2026-11-22)*
The ACS wage microdata are not a target family. The
[V9 ACS wage decision](findings/v9-acs-wage-minimum-earners.md) sets their minimum
number of headline earners for each category. *(owner, plan 17, 2026-11-22)*
The [V9 TRI decision](findings/v9-tri-minimum-counts.md) sets it for the TRI parent-link
family. That family is no longer among the families whose minimum stays open.
*(owner, plan 20, 2026-11-23)*
For the selected Stage 9 r5 ACS targets, the owner may adopt a count minimum
or a direct precision screen for the exact products, measures and use. Either
requires measured coverage. The owner may also explicitly defer headline use
with a reason and evidence.
The adopted commuting minimum is `n_unweighted ≥ 32` for strict observed
2023–2024 flows. The adopted migration screen applies only to the restricted
secondary panel of strict observed 2024 domestic flows. A cell qualifies when
its replicate SE is positive and `se / value ≤ 0.30` at stored precision.
Both decisions cover `annual_average_total` and `forward_share` in both worker
universes. Nationwide migration remains deferred for headline use. *(owner, 2026-11-30)*
[Stage 28 ACS decisions](naics-evaluation-data-stage-28-findings.md#1-decision) · [Restricted migration panel](findings/acs-migration-secondary-panel.md#owner-decision)

For strict 2023–2024 `civilian_employed` `forward_share`, the owner adopted
the same cell precision screen for observed and supported-canonical staffing,
observed workplace industry mix, and observed and supported-canonical
workplace occupation mix. Canonical staffing covers its five published
industries. Canonical workplace industry mix and the staffing and workplace
scopes outside this measurement are deferred for headline use. Each retained
share uses its published denominator. *(owner, 2026-12-01)*
[Product decisions and measured coverage](naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage)

Stage 13 adopts `n_unweighted ≥ 20` for 12 strict native ACS worker-profile
share scopes covering age bands, sex and educational attainment in both worker
universes and on both native axes. The other 168 Stage 12 native scopes have
a recorded numerical-rule deferral. Shared `sector_major` staffing remains
descriptive. The eligibility disposition preserves each original publication's
flags, and scoring still requires an approved protocol entry.
[Stage 13 V9 decisions](findings/stage-13-remaining-core-evaluation-verification.md#v9-decisions-and-coverage)

**R7.4** Outputs are Parquet. Pairwise families share one long schema —
`source`, `family`, `unit_a_type`, `unit_a`, `unit_b_type`, `unit_b`, `measure`,
`value`, `se`, `se_method`, `n_unweighted`, `n_weighted`, `sample_set`,
`vintage`, `universe`, `flags` — and profiles use the same schema with a feature
in place of `unit_b`. Hierarchies (R5.2, R6.1) and ITA pairs are separate
tables. Each output has a manifest listing its raw inputs by hash and its code,
crosswalk, and transformation versions. *(added at synthesis)*

The ACS wage microdata have their own schema, outside the long schema above.
*(owner, plan 14, 2026-11-19)*

**R7.5** A target taken from a published aggregate table keeps the published value.
It names each R7.1 or R7.3 field the publisher does not supply, sets it to null and
flags it. It never fills or models that field. *(owner, Stage 2 default 3,
2026-11-16)* Such targets use the R7.4 columns under schema version
`targets-published-v1`. *(owner, Stage 15 design, 2026-11-23)*

### R8 — Licensing, disclosure, and leakage

**R8.1** IPUMS terms prohibit redistributing the data without permission, apart
from subsets published to meet a journal's data requirements. Only aggregate
targets leave the machine they were built on, and IPUMS microdata are never
committed to a repository. If microdata-level release is ever needed, build from
the Census Bureau's own public-domain PUMS files instead. *(verified; USA)*

One person-level analysis file, the ACS wage microdata, may be read in place on the
machine that built it, under its detached pin, to judge an economic candidate of
naics-embedder or, on its selecting part, to select one *(owner, 2026-11-23)*. The
file never leaves that machine and never enters a repository. The reader's results for
single persons, such as predictions, residuals, cached folds and debug output, are bound
by the same rule. Only aggregate scores and decisions are shared. *(owner, plan 14,
2026-11-19)*

**R8.2** Cite IPUMS USA and IPUMS CPS as their terms require. Stage 13 verified
both collections' delivery citations and provider acknowledgments. The README
cites IPUMS USA 16.0 and IPUMS CPS 13.0, and the pinned aggregate manifest ties
each use to the authenticated delivery, contributing samples and source run.
[Citation evidence](findings/stage-13-remaining-core-evaluation-verification.md#provenance-inventory-and-citations)

**R8.3** ITA files are public, so ITA-derived tables may contain
establishment-level rows. *(verified; ITA)* TRI files are EPA data, in the public domain by default under EPA's data license. TRI-derived tables may contain facility-year and parent rows. They publish no Dun & Bradstreet number. USAspending subaward data and the SAM.gov public entity extract are public. Tables derived from them may contain UEI pairs. They read no Dun & Bradstreet Open Data field, use no SAM.gov record last updated before 2022-04-04, and publish no name or address. BEA input–output tables are public under BEA's own statement. Tables derived from them may contain every published cell. They cite BEA.

**R8.4** **Benchmark tables are never training data.** No target and no ITA
description enters training, curriculum construction, hard-negative mining, or
model selection for an embedder it evaluates. A family used for tuning is split
first, and only its held-out part is reported as evaluation. *(added at
synthesis)*

The ACS wage microdata only judge and never train. Their section in the evaluation
protocol states which part selects and which part judges. *(owner, plan 14, 2026-11-19)*
One exception: the selecting part of the ACS wage microdata may select which embedder
candidate goes forward. No row trains, builds a curriculum or mines examples. The section
is [Section 2 of the evaluation protocol](evaluation-protocol.md). *(owner, 2026-11-23)*

### R9 — Pipeline conventions

**R9.1** Extracts are defined in code with ipumspy against IPUMS API version 2
and requested as CSV; ipumspy's readers return pandas and are not used.
Ingestion streams each CSV to Parquet with polars, keeping alphanumeric code
columns as strings. Transformations are lazy polars with method-style
expressions. Each extract runs as a command of the package's console entry point
(`uv run embedding-data acs`, `uv run embedding-data cps`), with dependencies
declared in `pyproject.toml`. *(implemented; XA, XC)* ITA acquisition runs the same
way, as `uv run embedding-data osha`. *(owner, plan 2, 2026-10-12)*

**R9.2** Every transformation is deterministic and runs offline from raw files.
Tests use fixtures, with no network and no credentials. *(added at synthesis)*

## Verification

Observable outcomes. Each `(open)` marker above is discharged by exactly one
bullet here.

- **V1 — ITA description content** *(discharges R2.6)*. For each year, report
  the length distribution of `industry_description`, its empty and placeholder
  shares, the share identical to a NAICS title, and repetition within employer.
  Adopt the cleaning rules in a recorded decision.
- **V2 — ITA establishment ID persistence** *(discharges R2.7)*. For
  establishments in the 2023 data, measure the share whose `establishment_id`
  reappears in 2024 and 2025 with the same `ein` and address, and the share of
  address matches carrying a different ID.
- **V3 — ITA county assignment** *(discharges R2.8)*. On a stratified sample,
  compare a ZIP-to-county crosswalk with address geocoding; record match rates
  and county agreement, and adopt the method in a recorded decision.
- **V4 — ACS 5-year sample ID** *(discharges R3.2)*. List the IPUMS USA catalog
  and confirm the ID and description of the 2020–2024 5-year sample; correct XA
  if it is not `us2024c`.
- **V5 — IPUMS variable acceptance** *(discharges R3.5 and R4.5)*. Submit the
  core ACS extract and both CPS extracts. Record any rejected name — the
  replicate-weight requests, `CLASSWLY`, and `REGION` are the likeliest — and
  correct the scripts.
- **V6 — ASEC industry-last-year scheme** *(discharges R4.9)*. Compare `INDLY`
  code frequencies in the 2025 ASEC with the 2022 Census industry code list.
  Codes outside the list mean the ASEC transition target needs a concordance
  under R5.4.
- **V7 — weight storage in CSV** *(discharges R4.11)*. For each weight the DDI
  defines with implied decimals, confirm how the CSV stores it and that weighted
  totals land near published levels before any target uses it.
- **V8 — 2020 place-of-work PUMA boundaries** *(discharges R6.3)*. Check the
  2020 place-of-work PUMA definitions against county boundaries. Any split
  county gets allocation factors, as residence PUMAs do. The selected full-source
  check found zero of 3,222 counties assigned to multiple composition groups
  and zero of 4,689 accepted PUMA–county group mismatches; see the
  [measured Stage 8 finding](findings/stage-8-acs-codes-area-allocation.md).
- **V9 — minimum cell counts** *(discharges R7.3 family by family)*. After each
  family's first full build, report its unweighted-count distribution and set its
  headline minimum in a recorded decision. Until a family's decision exists, none
  of its targets is described as passing or failing a size gate. The
  [V9 ITA NAICS decision](findings/v9-ita-naics-minimum-counts.md) covers ITA
  co-ownership, the 2023 ITA area mix and ITA text–code pairs. *(owner, plan 12,
  2026-11-17)*
  The matched-month recurrence rule yielded no headline minimum for the selected
  Stage 11 CPS job-change flows. This bundle supports descriptive reporting only.
  [CPS headline-use decision](naics-evaluation-data-stage-29-findings.md#1-decision) *(owner, plan 27, 2026-11-30)*
  The [V9 USAspending decision](findings/v9-usaspending-minimum-counts.md) covers the
  USAspending vendor-link family after its first full build. *(owner, plan 19, 2026-11-22)*
  The [V9 ACS wage decision](findings/v9-acs-wage-minimum-earners.md) covers the ACS
  wage microdata after their first full build. *(owner, plan 17, 2026-11-22)*
  The [V9 TRI decision](findings/v9-tri-minimum-counts.md) covers the TRI parent-link family
  after its first full build. *(owner, plan 20, 2026-11-23)*
  Stage 28 records all four ACS families in the selected Stage 9 r5 bundle by
  product, measure, universe, view and period. Five strict civilian-employed
  forward-share products use the direct precision screen adopted under R7.3.
  Canonical workplace industry mix reached 563 of 1,004 groups (56.08%) and
  is deferred. The other unmeasured staffing and workplace scopes are also
  deferred. A direct screen or deferral has a null count minimum. Commuting
  uses 32 for strict observed 2023–2024 flows in both worker universes and
  measures. Nationwide migration headline use is deferred. Its screen applies
  to the restricted secondary panel of strict observed 2024 domestic flows in
  both universes and measures. *(owner, 2026-11-30 and 2026-12-01)*
  [Stage 28 ACS decisions](naics-evaluation-data-stage-28-findings.md#1-decision) · [Screen coverage by product](naics-evaluation-data-stage-28-findings.md#11-direct-screen-coverage) · [Measured migration coverage](findings/acs-migration-secondary-panel.md#measured-coverage)
  Stage 13 calibrated all 180 native Stage 12 scopes and eight descriptive
  shared-staffing scopes. The 20-record floor retains 26,109 of 38,795 defined
  shares in the 12 adopted scopes. Each retains weight of at least 98.681% and
  at least two alternatives for 90.286% or more of its origins.
  [Calibration and dispositions](findings/stage-13-remaining-core-evaluation-verification.md#v9-decisions-and-coverage)
- **V10 — totals reproduction**. Compare ITA rows per year with OSHA's published
  submission counts, ACS pooled employment by state with published ACS
  estimates, and CPS monthly employment with BLS levels. CPS totals use
  `WTFINL`, not the composite weight behind official estimates, so record the
  gap rather than tuning it away.
- **V11 — code parsing completeness**. Every `INDNAICS`, `OCCSOC`, and mapped
  CPS code in the extracts parses to a node or a candidate set; an unparseable
  code fails the build.
  ACS OCCSOC `559830` is the narrow documented-special exception: preserve the
  original value and every row, leave canonical candidates empty and nodes null,
  and report it separately from both mapped and unparseable codes. It asserts
  no canonical occupation and admits no other unsupported value. *(owner,
  Stage 8 design, 2026-10-16; [stage spec](completed/acs-codes-area-allocation.md))*
  CPS industry `9890` and occupation `9840` are the narrow documented
  armed-forces specials. Preserve the original values and every row, leave
  candidates empty and nodes null, and report them separately from mapped and
  unparseable codes. They enter no headline product and admit no other
  unsupported value. *(owner, Stage 11 design, 2026-11-23;
  [stage spec](completed/cps-job-change-flows.md))*
- **V12 — offline contract test**. From fixture raw files through Parquet
  conversion, code parsing, geography allocation, one target per family, and the
  manifest, with no network and no credentials. On the reviewed Stage 13 tree,
  five credential-stripped fixture paths covered all eight original families
  and recorded zero network, environment-file or live-client attempts.
  [V12 results](findings/stage-13-remaining-core-evaluation-verification.md#v12-offline-contract)

## Out of scope

- **Embedder training and methods.** Each embedder owns its architecture,
  curriculum, hard-negative mining, and model fitting. Preparing independent
  NAICS and SOC training corpora belongs to the
  [corpus specification](completed/code-text-corpus.md).
- **Evaluation protocol.** Distance measures, rank correlations, hierarchical
  scoring of text–code pairs, data splits, and acceptance thresholds are a
  distinct subsystem. **Successor spec required before any embedder is scored.**
  R7 delivers the targets it consumes. The successor spec is
  [evaluation-protocol.md](evaluation-protocol.md). It covers the ITA text–code
  pairs. Every other family waits for its own section there. *(owner,
  2026-11-18)* Section 2 covers the ACS wage microdata. *(owner, 2026-11-23)*
  Sections 3 and 4 cover ITA co-ownership and the 2023 ITA area mix. *(owner,
  2026-11-23)* Section 5 covers the USAspending vendor links. *(owner,
  2026-11-23)* Section 6 covers the TRI parent links. *(owner, 2026-11-23)*
  The [CPS job-change flows section](evaluation-protocol.md#cps-job-change-flows)
  governs descriptive reporting for the selected Stage 11 bundle and replay.
  *(owner, O21, 2026-12-01)*
- **Sources considered and not adopted** (D):
  - SBA Paycheck Protection Program loans: borrower-level, a 2020–21 snapshot,
    with applicant-reported job counts.
  - OSHA enforcement inspections: selected on being inspected.
  - SBA 7(a) and 504 loans: "jobs supported" is a program metric, not a
    headcount.
  - Mexico's DENUE: banded employment and SCIAN codes, outside the U.S.
    geography.
  - The Census synthetic LBD: 3-digit SIC, no geography, synthetic values,
    access by application.
  - Statistics Canada's Open Database of Businesses: municipal categories, not
    employer text.
  - SBA Small Business Search: firm-written narratives, but no bulk download
    found.
  - H-1B LCA and PERM disclosure files: filer-chosen 4- to 6-digit NAICS codes;
    candidates for a later mixed-depth extension.
- **Puerto Rico and the island areas** (R3.4, R6.4).
- **Microdata release** (R8.1).

## Rollout

**IPUMS registration is complete.** Both collections approved the account, and
five extracts were submitted and delivered on 2026-10-12: ACS `usa_00001`
(core), `usa_00002` (vintage), and `usa_00003` (five-year), and CPS `cps_00001`
(monthly) and `cps_00002` (ASEC). *(owner, plan 1, 2026-10-12)*

ITA needs no account, so it goes first and carries the vertical slice that
proves this spec: one ITA year through R2 harmonization, R5 code mapping, R6
county assignment, one area-mix target, and its manifest. The ACS core follows,
with V4 and V5 run before any download is trusted, and then CPS. CPS metro-level
targets need August 2026 and later months (R4.4); the rest of R4 runs on the
current window.

V9 sets each family's cell-count gate after that family's first full build and
before any embedder is scored on that family. *(owner, plan 12, 2026-11-17)*
V9 sets the ACS wage microdata's minimum number of headline earners before any
embedder is scored on that file. *(owner, plan 17, 2026-11-22)*

For the selected Stage 9 r5 ACS targets, an owner-adopted direct precision
screen with measured coverage also meets the count prerequisite within the
scope of the V9 decision. Deferred headline scopes remain unscored. Scoring
within an eligible scope requires its own approved O20 section, authenticated
evidence and the role R8.4 permits. *(owner, 2026-11-30)*
[Stage 28 ACS decisions](naics-evaluation-data-stage-28-findings.md#1-decision) · [Restricted migration panel](findings/acs-migration-secondary-panel.md#owner-decision) · [Protocol rule 5](evaluation-protocol.md#rules-for-every-family)

XA and XC were tested offline (dry runs, a mocked sample catalog, and synthetic
conversions) before their first live submissions on 2026-10-12. Those
submissions supplied V5's evidence. The five complete deliveries were measured
on 2026-10-15; [Stage 7's finding](findings/stage-7-ipums-extract-verification.md)
records V4/V5 acceptance, full ordered parity, V6/V7 source interpretation and
the ACS/CPS V10 gaps, with missing metadata/flags and special codes retained.
*(owner, plan 1, 2026-10-12; verified, plan 7, 2026-10-15)* Planned targets are
never described as built, and no result from a
fixture or a partial extract is reported as a benchmark.
