# Validation Report — Stage 15 BEA input–output feasibility

**December 1, 2026 · Analysis QA · PASS-WITH-WARNINGS for feasibility**

The November 23 snapshot supports a first build using the 2017 detail Use table before
redefinitions at producers’ prices. All 402 commodity rows and 402 industry columns
satisfy the amended rounding check. On December 1 the owner chose “Adopt the four rules
and reopen Task 5” on branch `feat/stage-15-bea-io`. This report records the
feasibility checkpoint. The first verified bundle is in the
[Stage 15 findings](../../naics-evaluation-data-stage-15-findings.md#first-verified-bundle) and
[completed plan 22](../../plans/completed/22-bea-input-output-tables.md).

## Amendment adopted by the owner

1. **Group a repeated BEA detail code only across consecutive rows.** Require its
   classification through the detail code and title (columns A–H) to agree and each
   row to supply a distinct published NAICS member. The finer gross-output codes in
   columns I–J can vary. Reject a reopened group, a duplicate member, a mixture of
   `n.a.` and members, or an unexplained row. Preserve partial and shared memberships
   as candidates. Keep each dollar flow on its BEA commodity and industry.
2. **Register the two trailing total columns by position, exact title and blank code.**
   The selected sheet leaves PJ6 and PK6 blank. Two companion detail tables give the
   same PJ5 and PK5 titles the identifiers `T004` (Total Final Uses (GDP)) and `T007`
   (Total Commodity Output). Record the blank source codes and the provenance of these
   identifiers in the layout. Retain the selected sheet’s nonblank amounts in the
   totals table. Reject a changed signature or further populated column.
3. **Preserve the distinction between a blank and a numeric zero.** Both contribute
   zero to the sum of the displayed flows and produce no target row. Count their forms
   separately. Only a numeric cell, including a printed zero, enters the rounding
   count. Retain the reader’s refusals for unknown markers, Excel errors and formulas
   without a cached result.
4. **Apply two rounding checks on both axes.** For values published in whole millions,
   stop if the absolute gap exceeds `0.5 × (number of numeric interior cells + 1)`
   million dollars. The extra half-million allows for rounding the published total.
   Also report every line exceeding the original, nonzero-only bound for review,
   including its published total, component sum, gap and cell counts. The measurements
   below explain the single such line on this snapshot. Use the published `T005`
   industry totals for O9 input shares and the published `T001` commodity totals for
   O10 customer shares. Keep the residual visible.

## 1. Schema & integrity

The 402 × 402 matrix contains 49,404 positive and 7 negative flows, 5,667 numeric zeros
and 106,526 blanks. All 49,411 nonzero commodity–industry pairs have positive
denominators for both shares. Under the three-measure spec they would produce 148,233
target rows. Across the original coded block, the zero counts are 5,720 numeric and
112,941 blank. The 802 cells flagged to its right comprise two titles, 399 final-use
amounts and 401 commodity-output amounts. Including them gives 5,365 nonblank cells
in the proposed totals table.

The concordance has 499 detail rows and 406 distinct BEA codes. Its 93 excess rows
form 51 contiguous multi-member groups. Every group passes rule 1. The 483 memberships
contain 471 distinct NAICS codes, all present in the pinned 2017 nodes. Sixteen BEA
codes have no NAICS member. The six rows following the detail records are explanatory
notes.

## 2. Reproducibility & determinism

| November 23 inputs | SHA-256 |
| --- | --- |
| `AllTablesIO.zip` | `ab316fa88157f8a96270334b1a6afa664fcf39a6c94f9c8e4ad061d930e81918` |
| `BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx` | `6e25267ff60ccedc0808c14153b0cdeb566a7f5e9097536c70c2b9694ef5ff47` |
| Stage 4 `stage4_v11_20261013_r2/outputs.json` | `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a` |

Two offline reruns at Stage 15 commit `09d6e3d` reproduced the saved preflight output
byte for byte, including exit 1, three stops and one request for a decision. Its SHA-256
is `1ab6a05b1160a9a402b65356f486b15356adb53a5a90c35f3c6195cf07479f1b`. All 435
Stage 15 tests at that commit passed. The following command reproduces the original
stop using that revision of the reader and its local draft layout.

```sh
uv run --offline --locked python scripts/preflight_bea.py measure \
  --data-dir /Users/lowell/Projects/embedding-data/data --snapshot 2026-11-23 \
  --layout .sdd/22-bea-input-output-tables/draft-layout.json \
  --codes-run stage4_v11_20261013_r2 \
  --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a
```

## 3. Accuracy

On sheet `2017` of `IOUse_Before_Redefinitions_PRO_2017_Detail.xlsx`, commodity
`448000` (clothing and clothing accessories stores) has three nonzero buyers. Cells
AK291, HQ291 and IB291 contain $5m, $6m and $9m. OO291 gives $24m of intermediate use.
The same row supplies a direct check on that denominator. Total commodity output of
$138,827m minus total final uses of $138,803m equals $24m.

There are 269 numeric zeros and 130 blanks in the row. The old bound uses three terms
and gives $2m. Counting all 272 numeric terms gives a worst-case bound of $136.5m.
The observed $4m gap warrants explanation even inside that bound.

The after-redefinitions Use table publishes the same three amounts and $24m total for
this commodity. In `CxI_DR_2017_Detail.xlsx`, 133 of the 269 printed-zero positions
have positive direct-requirements coefficients. None of the 130 blanks does. Joining
on the buyer code and multiplying those coefficients by the after-redefinitions
industry outputs (`T008`) gives $3.107m across the printed-zero positions. Across all
buyers the estimate is $23.802m, which rounds to $24m. This different accounting basis
corroborates the rounding explanation. All proposed target values come directly from
the selected before-redefinitions table. [BEA’s table families](https://www.bea.gov/industry/input-output-accounts-data)

Two additional controls reconcile on the selected sheet. On all 402 commodity rows,
intermediate use plus final uses agrees with commodity output to within $1m. On all
402 industry columns, intermediate inputs plus value added agrees with industry output
to within $1m. The two other workbooks establishing the PJ/PK identifiers are
`IOUse_Before_Redefinitions_PUR_2017_Detail.xlsx` and
`IOUse_After_Redefinitions_PRO_2017_Detail.xlsx`, sheet `2017`, cells PJ5–PK6.

## 4. Methodology & bias

For `448000`, the three visible customer shares sum to 20/24, or 83⅓%. Assigning the
remaining $4m to particular buyers would require an assumption. A blank or a zero at
the published precision gives insufficient evidence to rule out an economic
relationship. The 2017 BEA units support non-headline industry-level evaluation.
The concordance records shared membership, including `23*` for 12 construction groups
and `531` for two real-estate groups.

## 5. Fail-loud audit

The two-term accounting identities provide a tighter check on the published denominators
than the worst-case rounding bound. For example, the identities would detect a misread
of OO291 from 24 to 27 even though the $7m residual would still fit the wider bound.
An exact cell-by-cell check against the raw workbook remains necessary to catch a
dropped or moved flow. Record synthetic tests for both cases when amending Tasks 3–5,
8 and 11–12. The measured real-data counts above describe this snapshot only.

## Blocking issues

The owner reopened Task 5. Its finding records the amended preflight and documentary
checks. The first build, verification and independent reconciliation are needed to
adopt the evidence. The uncovered verdicts for O9 and O10 apply until acceptance.
[Stage 15 roadmap](../../naics-evaluation-data-roadmap.md)

## Warnings (non-blocking)

- The workbook header names “Related 2017 NAICS Codes”. BEA’s benchmark article also
  identifies the 2017 classification. Its reuse FAQ of January 17, 2006 permits reuse
  unless otherwise stated. The citation guidance calls for the table name, URL and
  access date. [BEA benchmark article](https://apps.bea.gov/scb/issues/2023/11-november/1123-nea-comprehensive-update.htm) · [BEA reuse terms](https://www.bea.gov/help/faq/147) · [Citation guidance](https://www.bea.gov/help/guidelines-for-citing-bea)
- Acquisition commit `8042e2e` records the November 23 benchmark check. The December 1
  review found no public 2022 detail release or announced date. BEA identified 2017
  as the latest detailed year in May, and the 2026 and 2027 schedules list no new
  benchmark. The current producer-price detail selector links one workbook without
  displaying its years. [BEA Director’s May article](https://www.bea.gov/news/blog/2026-05-04/looking-supply-chain-intel-explore-beas-supply-and-use-tables) · [2026 schedule](https://www.bea.gov/news/schedule) · [2027 schedule](https://www.bea.gov/news/schedule/next-year)
