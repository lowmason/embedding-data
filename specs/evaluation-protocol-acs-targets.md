# O20 ACS target protocol proposal

**Owner review complete, 2026-12-01.** The owner approved the comparisons,
panel roles, method assignments and Rule 2 layout below. The protocol entries
await a later edit. The design uses Stage 28 closeout commit
`428fbd1a6610568dbff333bdb02e67dcd17c9584`, and the dated finding governs
eligibility. [Plan 28 handoff](plans/completed/28-acs-headline-minimum-count.md#handoff-to-later-stages) · [Stage 28 owner decisions](naics-evaluation-data-stage-28-findings.md#1-decision)

## Where the method belongs

| Approach | Scope and trade-off |
| --- | --- |
| **Owner selected delegation** | The shared protocol names the consuming specification, pins evidence and sets panel roles and read conditions. The consumer defines any split and its unit, candidate and reference, mappings, scores, uncertainty and decision rule. Each rule has one home. A reader consults both specs. |
| Considered defining a method in O20 | The shared protocol would own an explicitly agreed split and scoring method for a named use. Consumers could refer to a common method there. This approach would also put artifact-specific decisions about reference, mapping and scoring in the shared protocol. |

Follow the text-to-code assignment and the later gate that requires the owner to
name an admitting commit. The owner assigned a judging role on a frozen artifact
for four comparisons. Each consuming spec defines whether its use needs a split
and, if so, how it handles reused origins, destinations, codes and other dependencies.
[Text-to-code precedent](evaluation-protocol.md#approaches) · [Admitting-commit precedent](evaluation-protocol.md#section-6-tri-parent-links)

## Read conditions for all four families

1. **Approve the family and its role.** Each family needs its own approved
   entry in the shared protocol before scoring. Name the exact panels and
   measures assigned to judging or descriptive checks. Open
   a real scoring read only after the owner names the approved consuming
   spec and its admitting commit in that entry. Freeze the candidate,
   reference, prediction mapping and decision rules before judging. Log the
   opening and report fixture results as software checks. Descriptive checks
   report aggregates without artifact scores. Keep those results out of
   candidate and reference decisions for any judge using overlapping cells.
   Cite IPUMS USA when reporting ACS evidence. [Rules 1–3](evaluation-protocol.md#rules-for-every-family) · [Source spec R8](embedding-evaluation-data-spec.md#r8--licensing-disclosure-and-leakage)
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
4. **Apply R8.4 and AM4 together.** The approved roles grant no training,
   curriculum construction, hard-negative mining or model selection for
   the embedder evaluated. This includes target-derived inputs and a
   decoder fit on the judging evidence. A role requiring an R8.4 amendment
   is a separate owner decision. The wage section's selection exception is
   specific to that file. AM4 bars ACS workplace area mix from judging an
   embedding trained on ITA area mix, including either workplace dimension,
   either code view and any split. Staffing and the flows measure distinct
   relations as scoped below. Revisit AM4 if a consumer derives an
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

Use comparisons of two retained observed alternatives within a group. For staffing,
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

| Product and group | ≥1 | ≥2 | ≥3 | ≥5 | ≥10 | Owner decision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Observed staffing `52407c90`, industry | 257/257 | 255/257 | 252/257 | 249/257 | 229/257 | Judge-only at two alternatives, subject to a compatible consumer |
| Supported-canonical staffing `8e01bf27`, industry | 5/5 | 5/5 | 5/5 | 4/5 | 3/5 | Aggregate descriptive check for these five industries |
| Observed workplace industry `62dc8d65`, PUMA | 1,004/1,004 | 1,004/1,004 | 1,004/1,004 | 970/1,004 | 645/1,004 | Judge-only at two alternatives, subject to AM4 and a compatible consumer |
| Supported-canonical workplace industry `b5e02fb1`, PUMA | 563/1,004 | 71/1,004 | 20/1,004 | 4/1,004 | 0/1,004 | Headline deferred, no score |
| Observed workplace occupation `ae8af693`, PUMA | 997/1,004 | 971/1,004 | 930/1,004 | 829/1,004 | 566/1,004 | Judge-only at two alternatives, subject to AM4 and a compatible consumer |
| Supported-canonical workplace occupation `03c4e852`, PUMA | 934/1,004 | 839/1,004 | 749/1,004 | 571/1,004 | 341/1,004 | Aggregate descriptive check for the supported-worker subset |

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

**Assigned method homes.** The [staffing relatedness spec](staffing-relatedness.md)
in embedding-data owns the staffing split and score. The independent workplace
area-mix spec in labor-market-embeddings owns the split and score for both workplace
panels. Each needs an owner-named admitting commit and a compatible prediction mapping
that respects the separate industry, occupation and geography embedding
spaces. Direct cross-domain vector similarity would conflict with that
contract. The existing NAICS relatedness spec leaves staffing unassigned
and treats workplace mix as a possible future training family through a
separate amendment. Its planned
ITA-area-mix-trained artifact is ineligible for ACS workplace judging.
[NAICS relatedness assignments](https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/relatedness-artifact.md#41-families-and-roles) · [Domain-space ADR](https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/specs/adr/0001-keep-embedding-spaces-separate-by-domain.md)

## Commuting and restricted secondary migration

Judge agreement between a frozen geography artifact's predictions and r5
civilian-employed commuting forward shares, compared with a frozen reference
on the same retained directed origin–destination cells. One retained destination
lets an origin contribute. The other eligible commuting strata remain unassigned.
Restricted migration serves as aggregate descriptive evidence.

| Panel | Measure | Origins with ≥1 retained destination | Retained cells | Owner decision |
| --- | --- | ---: | ---: | --- |
| Commuting civilian employed `8d38d5d4` | Forward share | 2,462/2,462 | 6,449/45,273 | Judge-only, subject to a compatible consumer |
| Commuting civilian employed `8d38d5d4` | Annual average total | 2,462/2,462 | 6,449/45,273 | Unassigned |
| Commuting private wage and salary `150b962c` | Forward share | 2,462/2,462 | 5,640/39,608 | Unassigned |
| Commuting private wage and salary `150b962c` | Annual average total | 2,462/2,462 | 5,640/39,608 | Unassigned |
| Migration civilian employed `6dba2820` | Forward share | 897/1,004 | 1,964/31,652 | Restricted aggregate description |
| Migration civilian employed `6dba2820` | Annual average total | 718/1,004 | 1,720/31,652 | Restricted aggregate description |
| Migration private wage and salary `9c1a4689` | Forward share | 820/1,004 | 1,630/27,027 | Restricted aggregate description |
| Migration private wage and salary `9c1a4689` | Annual average total | 556/1,004 | 1,300/27,027 | Restricted aggregate description |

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

**Destination ranking is deferred.** The committed aggregates give no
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

**Assigned method home.** The geography flow spec in labor-market-embeddings
will own the native-PUMA predictions, any split and scoring for the commuting
judge. The consumer is prospective. Name the approved spec and its admitting
commit in the commuting entry when the owner approves it.
[Labor-market-embeddings scope](https://github.com/lowmason/labor-market-embeddings/blob/832b0312c69fc3f83f0a3a3c33e997b9558d7a49/README.md)

## Rule 2 organization

The owner chose three peer family sections for staffing, commuting and migration,
plus a distinctly scoped ACS workplace subsection in the Area mix family
section. R7.2 groups ITA and ACS workplace evidence under Area mix. Scope
the existing ITA conditions, including AM3, to the ITA subsection and
retain the AM4 restriction on later families. Preserve incoming links
to the existing ITA section and AM4 conditions if headings move. Give
industry and occupation their own panel entries within ACS workplace mix.
All four ACS entries can point to the common r5 evidence and read conditions.
The review also considered four peer ACS sections, with the ACS and ITA
Area mix sections distinguished by source. Before the protocol change, check
O21 for concurrent edits and reconcile numbering and cross-references.
[Source family roster](embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs) · [Rule 2](evaluation-protocol.md#rules-for-every-family) · [O20 and O21 roadmap](naics-evaluation-data-roadmap.md#ranked-list--track-f)

## Owner review and decision homes

The owner selected all four recommendations in interactive review on 2026-12-01.
Later that day, the owner moved the staffing consumer and its implementation
planning to embedding-data.

| Decision | Owner ruling | Home for the eventual rule |
| --- | --- | --- |
| Comparisons | Carry forward four comparisons. Compare two retained alternatives for observed staffing, observed workplace industry and observed workplace occupation. Compare retained civilian-employed commuting forward shares by cell agreement. Defer flow destination ranking. | Family entries in `specs/evaluation-protocol.md`. If the owner later asks to measure a gap, record the result in a dated finding linked there. |
| Panel roles | The four comparisons are judge-only under the read conditions above. Use supported-canonical staffing and workplace occupation and restricted migration for aggregate descriptive checks. The other eligible commuting strata remain unassigned. | Family assignments and read conditions in `specs/evaluation-protocol.md`. Any role needing an R8.4 amendment requires a separate owner decision in `specs/embedding-evaluation-data-spec.md`. |
| Split and scoring ownership | [Staffing relatedness](staffing-relatedness.md) in embedding-data owns staffing. Independent workplace area mix and geography flow in labor-market-embeddings own the workplace panels and commuting, respectively. Each judging read waits for an approved consumer and its admitting commit. | `specs/evaluation-protocol.md` owns the assignments, roles and read conditions. Each admitting consumer owns the split and score for its use. |
| Rule 2 layout | Give staffing, commuting and migration peer sections. Give ACS workplace a distinct subsection in Area mix with industry and occupation panel entries. Preserve the ITA conditions and links. | Headings and family entries in `specs/evaluation-protocol.md`. |

The Stage 28 finding remains the home for the eligibility decisions. The roadmap
records O20 completion when the approved protocol entries are in place.
