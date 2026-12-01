# BEA input–output evaluation protocol design

**Status: COMPLETE (2026-12-01)**

The owner approved this design ("Yes"), and [Section 7](../evaluation-protocol.md#section-7-bea-inputoutput-tables)
applies it.

## Decision and provenance

On December 1, 2026, the owner approved candidate sets for the primary
design, one count per BEA cell, and separate reporting of the single-candidate
subset. This design implements that choice in Stage 30 (Track D, O19).
[Stage 30 roadmap entry](../naics-evaluation-data-roadmap.md#stage-30)

Stage 15 verified and independently reconciled the selected 2017 benchmark
bundle. The report, code table and published totals supply O19's design
inputs. [Stage 15 findings](../findings/naics-evaluation-data-stage-15-findings.md#for-the-resume-and-o19) ·
[Plan 22 handoff](../plans/completed/22-bea-input-output-tables.md#handoff-to-later-stages)

## Intent

Use the BEA Use table to judge how well the selected naics-embedder relatedness
artifact captures published commodity-to-buyer relationships. The input share gives
evidence for supply-chain dependency (O9). The customer share gives partial
evidence for look-alike prospecting (O10). Both views describe the same
published flows and belong to one non-headline evaluation family.
[Source 1](../uncovered-uses-evidence-sources.md#source-1-bea-inputoutput-tables-supply-chain-look-alike)

The section pins the evidence and governs its unit, eligibility, role and
reporting. The consuming spec will set the scoring method and run it after the
owner admits that spec. This design follows the evidence, assignment and
conditions structure of the existing protocol. [Evaluation protocol](../evaluation-protocol.md#rules-for-every-family)

## Approaches

| Approach | Consequence |
| --- | --- |
| Keep each directed BEA cell and use the official NAICS candidate sets | The tested bundle has 46,974 cells with candidates at both endpoints, before any downstream filter. This preserves the published observation and gives the consuming spec responsibility for combining model predictions across the sets. The owner selected this as the primary design on 2026-12-01. |
| Restrict the panel to one NAICS candidate at each endpoint | The tested bundle has 7,454 such cells, or 15.1% of the published nonzero cells. These cells project to 7,317 distinct directed NAICS pairs because multiple BEA cells can project to one pair. The owner selected this subset for separate reporting. |

## Approved protocol

### Evidence and universe

Use `stage15_bea_io_20261201_r1` under `data/derived/bea/input-output/` with
raw snapshot `2026-11-23`. The detached SHA-256 of `outputs.json` is
`e2e439206066f77b5591ee2ba6c7413ffa731c3f351813daba34a135ff44c377`.
The Stage 15 report and authenticated inventory give the table counts and
digests below. [Verified bundle](../findings/naics-evaluation-data-stage-15-findings.md#first-verified-bundle)

| Artifact | Role | Rows | SHA-256 |
| --- | --- | ---: | --- |
| `bea_io_use_targets.parquet` | Published Use values and the two share views | 148,233 | `344f7d693fb212d699c36576aa7168600fe0d18c8c12053861d1191c79c90cf6` |
| `bea_io_codes.parquet` | BEA units, official NAICS 2022 candidate sets and mapping flags | 406 | `698461d22edecbd88cbd49e779ab4c559c94e886a6c4584268061779aa325b6a` |
| `bea_io_totals.parquet` | Published denominators and context for predeclared references | 5,365 | `19d3273f9c96860ec2cd6cf903b0b191ae4eb260307501f22c2ff726ca1972f0` |
| `report.json` | Coverage, share distributions and universe for reporting | | `692cbf0557af6533d4f0d66a6094933626cb07cc1a78906aeb8fde7cc258f267` |

The universe is the 2017 BEA detail Use table before redefinitions at producer
prices. It covers the whole U.S. economy. The amounts are published millions of
dollars. BEA follows NAICS 2017, and its detail codes often cover several
industries. BEA supplies neither unweighted counts nor standard errors. The
protocol requires the bundle's full `universe` statement with every published
score. [Stage 15 universe and limits](../findings/naics-evaluation-data-stage-15-findings.md#for-the-resume-and-o19)

The table has 402 commodity rows and 402 buying industries. A BEA cell is the
ordered pair `(c, j)`, where `c` is the commodity and `j` is the buying
industry. The bundle's `(unit_a, unit_b)` columns preserve that order.
`input_share` divides the published Use value by industry `j`'s published
intermediate input total. `customer_share` divides the same value by commodity
`c`'s published intermediate use total. The published dollar amount and the
totals supply context. [Stage 15 estimand](bea-input-output-tables.md#estimand)

### Eligibility and coverage

- **Primary panel.** Use the official `naics_2022_candidates` from the
  commodity and industry records. Both sets must be nonempty. Keep the BEA
  cell as the observation and obtain one model prediction for that cell
  using the consuming spec's predeclared method. The observed flow and
  both shares stay at the BEA cell. Candidate-pair calculations produce
  an aggregate model prediction for the cell.
- **Separate single-candidate results.** Report the same selected share
  measures for the subset whose two official sets each contain one
  candidate. Apply the same predeclared scoring definitions and other
  eligibility rules. Carry the original BEA cell key through this report,
  including when distinct cells share a projected NAICS pair. Report the
  subset alongside the primary results with its own coverage. It remains
  part of the same evidence family.
- **One count per cell.** Each share view has one observation per BEA cell.
  When the consumer reports both views, count their shared cells once in
  the family coverage. A combined score requires a predeclared rule that
  gives each cell one contribution.
- **Report exclusions.** The consumer declares how it handles missing model
  embeddings, partial or shared membership, the diagonal, negative values
  and null shares before opening the panel. The official candidate lists
  determine whether an endpoint has one candidate. Report any subsequent
  coverage losses from the model or eligibility rule.
- **Sparse cells.** The target table emits published nonzero cells. Stage 15
  counts blank and printed zero cells separately in its report. A scoring
  rule involving absent cells must specify its treatment of that sparse
  representation before any read. [Stage 15 target rows](bea-input-output-tables.md#target-rows)

The two share measures have the same 49,411 directed cell keys. A read-only
coverage check on the authenticated keys and candidate lists gave these
counts before applying any scoring or model filters.

| Official NAICS candidate coverage | BEA cells |
| --- | ---: |
| One candidate at each endpoint | 7,454 |
| Candidates at both endpoints, with multiple at one or both | 39,520 |
| An empty set at one or both endpoints | 2,437 |

The last count agrees with the published report. The same report shows 343
diagonal cells and 7 negative cells. It records 5,667 printed zeros and
106,526 blanks outside the emitted support. Publish these bundle coverage
counts and the consumer's actual eligibility counts as separate quantities.
[Stage 15 coverage](../findings/naics-evaluation-data-stage-15-findings.md#first-verified-bundle)

### Assignment and opening

This family judges a candidate whose model and configuration are fixed
before the opening. The approved role is non-headline reporting, with
BEA results outside both candidate selection and release decisions.
R8.4 excludes this evidence from training, curriculum construction,
hard-negative mining and model selection. Both share views and the
single-candidate report belong to one logged opening. A later opening
requires an owner-recorded reason.
[R8.4](../embedding-evaluation-data-spec.md) · [Existing judging precedent](../evaluation-protocol.md#section-5-usaspending-vendor-links)

At `2b2029c`, naics-embedder's committed relatedness spec lists BEA as
unassigned. Its co-ownership reader uses symmetric pairs, and its
validation rule can affect which candidate advances. O19 therefore needs
an explicitly admitted directed BEA panel with post-selection reporting.
The owner names the consuming spec and its commit in the BEA section
before a model-facing read, following VL4. The consuming spec must fix
the share measures, candidate-set prediction rule, eligibility and coverage
denominators, null or reference comparisons, scoring and decision boundaries
before the opening. [Consumer family roles at 2b2029c](https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/relatedness-artifact.md#41-families-and-roles) ·
[Current input contract](https://github.com/lowmason/naics-embedder/blob/2b2029c9fb6c6a6b10b994ae9f1e99b2b6fc57e9/specs/completed/relatedness-artifact.md#42-inputs-and-code-mapping)

For planning, the consumer may cite the published Stage 15 findings and
the evidence metadata above. The authenticated opening is the first
model-facing access to BEA cell values, denominators and marginals. This
boundary covers equivalent raw or reconstructed values. References based
on BEA data are computed inside the opening after their rules are fixed.

### Conditions on reads and reports

- Check the detached `outputs.json` SHA-256 and the listed SHA-256 for
  every artifact the consumer opens. Halt on a mismatch. Owner approval
  is required to admit another bundle or table. Bundle replay belongs to
  Stage 15 verification.
- Keep BEA cells directed from commodity to buying industry. The
  consuming spec declares whether its prediction method can distinguish
  the two directions. It may evaluate a symmetric predictor against the
  ordered cells, with symmetry identified in the report. Report the two
  share definitions and published denominators.
- Report the run, detached pin, snapshot, universe and non-headline status
  with each result. Include the number of scored BEA cells and coverage
  losses for the primary and single-candidate reports and identify the
  approved consuming spec commit.
- Record the opening and the frozen candidate and reference identifiers.
  Report the reference and score rules as preregistered by that consuming spec.

## Applied edits

- The [evaluation protocol](../evaluation-protocol.md#section-7-bea-inputoutput-tables)
  now gives BEA its own Evidence, Assignment and Conditions in Section 7.
- VL6 links to the BEA protocol and retains the supplier-to-buyer leakage
  safeguard. **Families with no section** records the BEA admission gate.
- [The roadmap](../naics-evaluation-data-roadmap.md#stage-30) records Stage
  30 completion, and [the deferred register](../deferred_items.md#naics-evaluation-data-roadmap--2026-11-24)
  closes O19.

## Verification

- The protocol uses the authenticated Stage 15 run, pin and artifact
  digests. Its share definitions and universe agree with the bundle.
- The rules preserve one contribution per directed BEA cell in each share
  view, one held-out family, and a separately reported single-candidate
  subset. The coverage counts reconcile to 49,411 cells before consumer
  filters.
- The section records post-selection reporting, the owner-named consuming
  spec gate and first access at the logged opening. VL6 points to the
  verified BEA evidence. The family list and cross-references resolve to
  the resulting section.

## Left to the consuming spec

The consuming spec owns the candidate-set prediction function, the scores,
the null and reference comparisons, and any intervals it can justify under
the published aggregate. It fixes its report structure, treatment of flagged
cells, and opening log under the constraints above.

## Rollout

Roadmap: specs/naics-evaluation-data-roadmap.md, Stage 30 — on plan completion, tick the stage and re-validate later stages against what shipped.

Section 7 supplies the admission and reporting contract for a later
consuming spec amendment.
