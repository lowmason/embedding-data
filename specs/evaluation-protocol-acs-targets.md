# O20 ACS target protocol proposal

**Proposed for owner review, 2026-12-01.** Based on the Stage 28 closeout
at `428fbd1a6610568dbff333bdb02e67dcd17c9584`. The dated finding governs eligibility.
O20 decides which eligible panels can judge embeddings, what each reader can
claim, and which specification defines the method. [Plan 28 handoff](plans/completed/28-acs-headline-minimum-count.md#handoff-to-later-stages) · [Stage 28 owner decisions](naics-evaluation-data-stage-28-findings.md#1-decision)

## Where the method belongs

| Approach | Scope and trade-off |
| --- | --- |
| **Recommended — delegate the method** | The shared protocol names the consuming specification, pins evidence and sets panel roles and read conditions. The consumer defines any split and its unit, candidate and reference, mappings, scores, uncertainty and decision rule. Each rule has one home. A reader consults both specs. |
| **Alternative — define a named use's method in O20** | The shared protocol would own an explicitly agreed split and scoring method. Consumers could refer to a common method there. Review would need to settle the use and which parts of the split, scoring, reference and decision rule O20 would own. |

Follow the text-to-code assignment and the later gate that requires the owner to
name an admitting commit. The default here is a frozen judge with no selecting
part. The chosen spec defines whether that use needs a split at all and, if so,
how it handles reused origins, destinations, codes and other dependencies.
[Text-to-code precedent](evaluation-protocol.md#approaches) · [Admitting-commit precedent](evaluation-protocol.md#section-6-tri-parent-links)

## Read conditions for all four families

1. **Approve the family and its role.** Each family needs its own approved
   entry in the shared protocol before scoring. Name the exact panels and
   measures that may judge, serve as secondary checks, or be described. Open
   a real scoring read only after the owner names the approved consuming
   spec and its admitting commit in that entry. Freeze the candidate,
   reference, prediction mapping and decision rules before judging. Log the
   opening and report fixture results as software checks. Descriptive checks
   report aggregates without artifact scores. Keep those results out of
   candidate and reference decisions for any judge using overlapping cells.
   Cite IPUMS USA
   when reporting ACS evidence. [Rules 1–3](evaluation-protocol.md#rules-for-every-family) · [Source spec R8](embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)
2. **Authenticate r5.** Use `stage9_acs_targets_20261126_r5` under
   `derived/acs/targets/` in the designated data root. Match `outputs.json`
   to the detached SHA-256 below before trusting its inventory. Check the
   size and SHA-256 of every member used against that inventory and its
   pin below when listed. A mismatch stops the read. Name the members for
   the approved use, and amend the evidence entry before using a new run
   or another table for scoring. [Rule 4](evaluation-protocol.md#rules-for-every-family) · [Stage 28 input pins](naics-evaluation-data-stage-28-findings.md#3-inputs)
3. **Apply the adopted screen within its exact scope.** Match full product
   ID, view, policy, workforce universe, period and measure against the
   finding. Preserve published share denominators and `size_gate_pending`.
   Omitted cells remain missing. A direct screen satisfies Rule 5 only for
   its adopted scope. Deferred headline scopes stay unscored. Migration
   inherits only the restricted secondary-panel eligibility. [Rule 5](evaluation-protocol.md#rules-for-every-family) · [Product and eligibility roster](naics-evaluation-data-stage-28-findings.md#1-decision)
4. **Apply R8.4 and AM4 together.** The proposed roles grant no training,
   curriculum construction, hard-negative mining or model selection for
   the embedder evaluated. This includes target-derived inputs and a
   decoder fit on the judging evidence. A role requiring an R8.4 amendment
   is a separate owner decision. The wage section's selection exception is
   specific to that file. AM4 bars ACS workplace area mix from judging an
   embedding trained on ITA area mix, including either workplace dimension,
   either code view and any split. Staffing and the flows measure distinct
   relations as proposed below. Revisit AM4 if a consumer derives an
   area-mix judge from them. [R8.4](embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage) · [AM4](evaluation-protocol.md#section-4-2023-ita-area-mix)

| r5 input | SHA-256 |
| --- | --- |
| `outputs.json` (detached pin) | `674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26` |
| `report.json` | `28be9855a917167e9ef0a7b57f98ac042f3850e327f3645c3398e31a17bb588e` |
| `target_support.parquet` | `765bec4eb6033ea1d04ba1eb69b5f0483ceae349355b9fc89fba12686d28dde4` |
| `targets_observed.parquet` | `172dbb991f8d83c4133a218ea1e70d70864d72c0f9fc0ee99f7e69495869ba14` |
| `targets_canonical.parquet` | `2fd6fbfc6405b84b1437ad66ffc5e952466c873bb53fea1bc5a3496fecf0bd54` |

This proposal uses committed aggregates. Stage 26 independently reconciled
1,492 sampled groups across 50 r5 products with zero mismatches. The full
Stage 9 replay and `compare-runs` stay deferred. [Stage 26 finding](findings/stage-26-acs-targets-sampled-reconciliation.md) · [Plan 25 handoff](plans/completed/25-acs-targets-sampled-reconciliation.md#handoff-to-later-stages) · [Deferred hardening](deferred_items.md#24-acs-targets-first-build--2026-11-28)

## Staffing pattern and workplace area mix

Start with comparisons of two alternatives within a group. For staffing,
compare the relative ordering of two retained occupations within an industry.
For workplace mix, compare two retained industries or two retained occupations
within one workplace PUMA. Compare the frozen candidate's predictions with a
frozen reference on the same retained alternatives. Observed ACS categories
need an explicit prediction mapping. Supported-canonical products cover workers
assigned to supported leaves and have their own published denominators. In
canonical staffing that restriction leaves five published industries.

The adopted screen uses pooled 2023–2024 `forward_share` in strict
`civilian_employed`. Each retained share is defined and positive, has
`n_unweighted ≥ 1`, and has a positive replicate SE with
`se / value ≤ 0.30` at stored precision. Stage 28's adoption criterion
required at least one qualifying alternative in at least 90% of published
groups. For a comparison needing `k` alternatives, sum frequencies at or
above `k`. Every denominator below includes all published groups in that
product, including groups with zero retained alternatives. The columns
for three, five and ten alternatives show the cost in coverage of larger
comparisons. [Full product IDs and decisions](naics-evaluation-data-stage-28-findings.md#1-decision) · [Committed histograms](findings/stage-28-acs-headline-eligibility-result.json)

| Product and group | ≥1 | ≥2 | ≥3 | ≥5 | ≥10 | Proposed role |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Observed staffing `52407c90`, industry | 257/257 | 255/257 | 252/257 | 249/257 | 229/257 | First staffing judge, subject to compatible predictions |
| Supported-canonical staffing `8e01bf27`, industry | 5/5 | 5/5 | 5/5 | 4/5 | 3/5 | Scoped secondary check for these five industries |
| Observed workplace industry `62dc8d65`, PUMA | 1,004/1,004 | 1,004/1,004 | 1,004/1,004 | 970/1,004 | 645/1,004 | Workplace industry judge for an AM4-compatible artifact |
| Supported-canonical workplace industry `b5e02fb1`, PUMA | 563/1,004 | 71/1,004 | 20/1,004 | 4/1,004 | 0/1,004 | Headline deferred, no score |
| Observed workplace occupation `ae8af693`, PUMA | 997/1,004 | 971/1,004 | 930/1,004 | 829/1,004 | 566/1,004 | Workplace occupation judge for an AM4-compatible artifact |
| Supported-canonical workplace occupation `03c4e852`, PUMA | 934/1,004 | 839/1,004 | 749/1,004 | 571/1,004 | 341/1,004 | Scoped secondary check for the supported-worker subset |

Other deferred scopes include staffing and workplace totals, either measure
for private wage-and-salary workers, sensitivity products and population-allocated
workplace views. Each retained share keeps its original denominator. The
histograms give breadth before the consumer's vocabulary mapping, split
or exclusions. They also leave common retained dimensions for a
between-group profile comparison unknown. For those counts, use the
authenticated r5 product roster in `report.json`, matching target and
defined pooled support rows, and `target_units.parquet` if a mapping needs
the registry. Count shared retained alternatives for the actual candidate pairs
if the owner wants to pursue profile similarity. Cell SEs measure sampling
uncertainty conditional on construction. A precision claim for a difference or
ordering needs the same numbered replicates for both cells from authenticated
`replicate_estimates.parquet`. Classification and allocation uncertainty
need separate evidence. [Denominator definitions](acs-targets.md#family-definitions-and-measures) · [r5 member schema](acs-targets.md#outputs-identities-and-publication)

**Proposed method homes.** A staffing-relatedness panel spec in
labor-market-embeddings or an explicit amendment to naics-embedder's
`specs/completed/relatedness-artifact.md` would own the staffing method for
the artifact it admits. The latter leaves staffing unassigned at `2b2029c`.
For workplace mix, propose an independent workplace area-mix panel spec in
labor-market-embeddings. Each consumer needs a compatible prediction mapping
that respects the separate industry, occupation and geography embedding
spaces. Direct cross-domain vector similarity would conflict with that
contract. The existing NAICS relatedness spec treats workplace mix as a
possible future training family through a separate amendment. Its planned
ITA-area-mix-trained artifact is ineligible for ACS workplace judging.
[NAICS relatedness assignments](https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/relatedness-artifact.md#41-families-and-roles) · [Domain-space ADR](https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/adr/0001-keep-embedding-spaces-separate-by-domain.md)

## Commuting and restricted secondary migration

Start with agreement between a frozen geography artifact's predicted flow
values and matched r5 estimates, compared with a frozen reference on the
same retained directed origin–destination cells. One retained destination
lets an origin contribute. Recommend civilian-employed commuting forward
share as the first judge. Consider other eligible commuting strata
separately. Keep migration descriptive initially. If the owner wants a
restricted secondary judge, start with civilian-employed forward shares.

| Panel | Measure | Origins with ≥1 retained destination | Retained cells | Proposed role |
| --- | --- | ---: | ---: | --- |
| Commuting civilian employed `8d38d5d4` | Forward share | 2,462/2,462 | 6,449/45,273 | First geography judge |
| Commuting civilian employed `8d38d5d4` | Annual average total | 2,462/2,462 | 6,449/45,273 | Optional separate judge |
| Commuting private wage and salary `150b962c` | Forward share | 2,462/2,462 | 5,640/39,608 | Optional separate judge |
| Commuting private wage and salary `150b962c` | Annual average total | 2,462/2,462 | 5,640/39,608 | Optional separate judge |
| Migration civilian employed `6dba2820` | Forward share | 897/1,004 | 1,964/31,652 | Restricted description or first secondary judge |
| Migration civilian employed `6dba2820` | Annual average total | 718/1,004 | 1,720/31,652 | Restricted description or separate secondary judge |
| Migration private wage and salary `9c1a4689` | Forward share | 820/1,004 | 1,630/27,027 | Restricted description or separate secondary judge |
| Migration private wage and salary `9c1a4689` | Annual average total | 556/1,004 | 1,300/27,027 | Restricted description or separate secondary judge |

Commuting uses `n_unweighted ≥ 32` for both measures in strict observed
2023–2024. It retains 92.70% of unweighted support for civilian employed and
90.83% for private wage and salary. Migration uses positive replicate SE
and `se / value ≤ 0.30` at stored precision in strict observed 2024 domestic
flows. The nationwide migration headline stays deferred. Report strata
separately because worker universes overlap and the two measures describe
the same records. [Commuting floor coverage](naics-evaluation-data-stage-28-findings.md#55-coverage-at-a-floor-of-32) · [Restricted migration coverage](findings/acs-migration-secondary-panel.md#measured-coverage)

Use the native typed PUMA endpoints, with state, code and definition vintage.
Commuting is residence to workplace for eligible non-home workers. Migration
is prior migration PUMA to current residence PUMA for identifiable domestic
movers in the current-worker universe. A migration share describes destinations
of eligible identified moves in an origin. County or metro flows, overall
migration rates, stayer outcomes and prior jobs need other evidence.
[Flow and denominator definitions](acs-targets.md#family-definitions-and-measures)

**Evidence gap for destination ranking.** The committed aggregates give no
count of origins with two retained destinations in either flow family. They
also give no exact support for larger rankings, shared cells across strata,
or subsets based on endpoint mapping, a held-out split or exclusion of
within-area flows. For any selected comparison needing these counts, find the
exact product in authenticated r5 `report.json`, then join
`targets_observed.parquet` and defined pooled `target_support.parquet` rows by
typed cell and stratum. Apply the adopted screen and the proposed restrictions.
Count distinct typed destinations per typed origin and report coverage against
every published origin in the original stratum. Count the actual shared
typed cells for an intersection. Add authenticated `target_units.parquet`
if endpoint compatibility needs the registry. Verify post-mapping coverage
before opening a comparison. [Stage 28 input checks](naics-evaluation-data-stage-28-findings.md#3-inputs) · [r5 member schema](acs-targets.md#outputs-identities-and-publication)

**Proposed method home.** A geography-relatedness or directed-flow panel
spec in labor-market-embeddings would own the native-PUMA predictions, any
split and scoring. Name the approved spec and its admitting commit in each
family entry. The geography consumer is prospective.
[Labor-market-embeddings scope](https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/README.md)

## Rule 2 organization

Recommend three peer family sections for staffing, commuting and migration,
plus a distinctly scoped ACS workplace subsection in the Area mix family
section. R7.2 groups ITA and ACS workplace evidence under Area mix. Scope
the existing ITA conditions, including AM3, to the ITA subsection and
retain the AM4 restriction on later families. Preserve incoming links
to the existing ITA section and AM4 conditions if headings move. Give
industry and occupation their own panel entries within ACS workplace mix.
All four ACS entries can point to the common r5 evidence and read conditions.
The alternative is four peer ACS sections, with the ACS and ITA Area mix
sections distinguished by source. Record that interpretation of Rule 2
explicitly if the owner prefers it. Before a later protocol change, check
O21 for concurrent edits and reconcile numbering and cross-references.
[Source family roster](embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs) · [Rule 2](evaluation-protocol.md#rules-for-every-family) · [O20 and O21 roadmap](naics-evaluation-data-roadmap.md#ranked-list--track-f)

## Owner review and decision homes

| Decision for owner review | Recommended default | Home after decision |
| --- | --- | --- |
| Which comparisons should O20 carry forward, and which evidence gaps should be measured? | Two-alternative observed staffing and AM4-compatible observed workplace panels, plus cell agreement on civilian-employed commuting forward shares. Defer flow destination rankings pending support counts. | O20 design decision record and corresponding family entries in `specs/evaluation-protocol.md`. Record any newly measured support in a dated finding linked there. |
| What role may each eligible panel serve? | Judge for the proposed headline panels. Use supported-canonical staffing and occupation as descriptive secondary checks unless the owner admits separate judging. Keep restricted migration descriptive unless the owner approves secondary judging for named strata. Decide the other commuting strata separately. | Family assignments and read conditions in `specs/evaluation-protocol.md`. Any role needing an R8.4 amendment goes to a separate decision in `specs/embedding-evaluation-data-spec.md`. |
| Which specification owns each split and score? | The admitting domain panel spec or staffing amendment named above. If O20 should own the method for a use, agree on its scope at this review. | Protocol assignment for each use. The named consumer owns the method by default. An explicitly reassigned method belongs in the O20 family entry. |
| How should the four ACS families sit under Rule 2? | Three peer sections and a distinct ACS workplace subsection in Area mix. | O20 design decision record and protocol headings. |

Record the owner's choices after review. The Stage 28 finding remains the
home for the eligibility decisions. The roadmap records O20 completion
when the approved protocol entries are in place.
