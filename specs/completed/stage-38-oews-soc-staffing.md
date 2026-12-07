# Stage 38 OEWS staffing evidence for SOC

**Status: COMPLETE (2026-12-07) · Stage 38 · O38**

The owner adopted the pinned published three-digit panel for evaluation. The
[adoption finding](../findings/stage-38-oews-soc-staffing.md#adopted-evaluation-panel)
records the bundle and scope.

Qualify one national OEWS release as a potential evaluation source for
occupation-to-occupation retrieval. The proposed claim is that a ranking
recovers occupations with similar distributions of jobs across industries.
The qualification concerns national wage and salary employment in the OEWS
universe. Work content, substitutability, local staffing and forecasting
are outside this claim. [Stage 38 roadmap](../naics-evaluation-data-roadmap.md)

## Approach

The owner chose **four digits first**, with published three-digit groups as
the fallback. Four-digit NAICS groups preserve distinctions within a
subsector but can lose profile support to unavailable industry groups and
suppressed occupation cells. Three-digit groups provide a coarser comparison
from BLS's own estimates. Profile both levels separately in the same release
and recommend one level for the entire panel. Keep the same population and
mapping rules at both levels. A three-digit panel uses published three-digit
cells throughout.

## Source and population

Use the May 2025 National Industry-Specific and by Ownership release as the
candidate source under R1.1. The download locator is `oesm25in4.zip`.
Pin the exact archive and workbook member, retrieval time, SHA-256, layout
and legend, release and revision evidence, and the methodology used to
interpret the tables. The archive's worksheet and field names are pending
inspection. Use BLS's public-domain policy for the published tables and cite
BLS. The proposed project role is evaluation qualification under R8.4.
Keep the exact cells and their derivatives outside training, curriculum,
hard-negative mining, tuning and model selection. Check each future
candidate's exposure to the judging cells and derivatives before admission.
[BLS release index](https://www.bls.gov/oes/tables.htm) ·
[BLS archive locator](https://www.bls.gov/oes/special-requests/oesm25in4.zip) ·
[BLS public-domain policy](https://www.bls.gov/bls/linksite.htm)

Use the default published national industry scope for each eligible group,
including combined ownership where BLS defines it for that group. Verify its
meaning in release documentation. Exclude ownership breakouts and
ownership-only aggregates. Withhold groups from eligibility where only a
narrower ownership cell is available or the scope cannot be resolved. Record
which groups that affects and the survey exclusions, including most
agriculture, private households, and the limits on federal employment.
Count employment as estimated jobs. May 2025 estimates combine six survey
panels under the MB3 method, with QCEW employment controls. Describe this
lineage in the finding and in any later comparison of source independence.
[May 2025 technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)

## Published cells and code identity

Keep native industry, occupation and ownership identifiers and their row
types. Resolve industry groups against the pinned NAICS 2022 reference and
occupations against the pinned SOC 2018 reference. Confirm the publisher's
reporting level and meaning before mapping padded industry codes. Record
totals, special combinations, partial groups, unmapped codes and identity
collisions explicitly. The eligible panel at each level contains exact,
nonoverlapping industry identities and exact detailed SOC identities.
Special combinations and broader SOC groups stay available to explain
coverage loss. Use publisher release evidence and code references to verify
identity. Stop on duplicate eligible cells or unrecognized status tokens.
[Stage 4 reference findings](../findings/v11-ita-naics-mapping.md) ·
[BLS industry index](https://www.bls.gov/oes/2025/may/oessrci.htm)

Under R7.5, use published employment estimates as the point values and
retain available employment percent relative standard errors as BLS reports
them. Apply `targets-published-v1` to a qualified panel and document the
field mapping with the finding. Write eligible numeric employment cells to
the target table. Use a companion inventory to preserve native cell statuses
and account for absent combinations. Set unavailable standard errors and
counts to null with flags. Preserve the publisher's model-error measure
separately with its unit and method.
Distinguish released zero, suppressed or unavailable value, and absent row.
Carry published totals for reconciliation or coverage diagnostics when their
universe matches. Avoid filling any cell from another grain or treating
unpublished employment as zero. Report precision coverage, including
missing RSE and the observed RSE distribution. Cell RSE describes model
error. Precision for a whole profile or a pairwise profile comparison would
require additional evidence about dependence between cells.
[R7.5](../embedding-evaluation-data-spec.md#r7--benchmark-targets-and-outputs) ·
[BLS Handbook of Methods](https://www.bls.gov/opub/hom/oews/presentation.htm)

## Qualification and exit

At each grain, report coverage starting from the canonical code inventories
and BLS's documented scope. Break down losses due to out-of-scope codes,
missing industry groups, ownership, mapping, absent or suppressed cells,
and missing precision. Report released cells and distinct industries per
occupation, released occupations per industry, and the distribution of the
number of industries with numeric employment in common across occupation
pairs. Count every unordered pair of detailed SOC codes that remains in
scope after documented survey exclusions, including occupations with zero
eligible numeric cells. Where the exact publishing scope of a code is
unclear, retain it in the coverage denominator and report that uncertainty.
Report how support varies by occupation size using comparable published
totals if available in the candidate archive. Quantify the employment represented by
eligible released cells against comparable published totals where that can
be verified within that archive. Report the scope of any denominator and
leave uncovered mass unknown when a comparable total is unavailable.
Use these diagnostics to
show how coverage limits the population of any later profile comparison.

The finding records the source-role recommendation, pins, field-level
availability, scope and mapping decisions, coverage at both grains, and
measured acquisition and processing cost, including wall time, peak RSS and
artifact sizes. Replay from pinned inputs and independently reconcile
published keys, values, status and coverage. Return either a verified
candidate panel at one published level for owner disposition, or a finding
that identifies the unsupported comparison and its evidence gaps. Bring the
coverage and uncertainty trade-off to the owner before adopting a level.

A later family-specific protocol freezes the evaluation population,
common-support rule, profile normalization and similarity, candidate and
reference identities, and scoring procedure before scoring. Qualification
reports the coverage needed to make those decisions. It uses no embedding
scores. The plan should reuse the repository's published-aggregate writer
and verification conventions where their contracts fit. Production
commands follow the repository's integration and owner gates.

## Rollout

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 38

After owner approval, use writing-plans in a fresh session for Stage 38.
