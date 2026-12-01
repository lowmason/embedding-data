# NAICS evaluation data — Stage 15 findings: BEA input-output tables

Task 5 passed on December 1, 2026, after the owner adopted decision D2 in
[plan 22](plans/22-bea-input-output-tables.md). The evidence for O9 and O10
awaits a first verified bundle.

Stage 15 of `specs/naics-evaluation-data-roadmap.md` builds O9 and O10 from
`specs/bea-input-output-tables.md` under `specs/plans/22-bea-input-output-tables.md`.

## November 23 preflight

### Preservation baseline

Before the fetch, on 2026-11-23:

- `data/raw/manifest.jsonl`: 1,552,347 bytes, SHA-256
  `72232204e21ee406134e2fb3a6d8d5b50d26295af94116fcaa46d8cdaed20efe`.
- `embedding-data audit --data-dir /Users/lowell/Projects/embedding-data/data` printed
  `0 raw provenance discrepancies`.

### Raw files

The owner approved the fetch. `bea_io_tables acquire --snapshot 2026-11-23` downloaded both
files. It needed no browser import. The host-rule checks showed no other acquisition, build
or Stage 9 job.

| File | Path under the data root | Bytes | SHA-256 | Source |
|---|---|---|---|---|
| Use tables | `raw/bea/input-output/2026-11-23/AllTablesIO.zip` | 16,335,444 | `ab316fa88157f8a96270334b1a6afa664fcf39a6c94f9c8e4ad061d930e81918` | `https://apps.bea.gov/industry/iTables%20Static%20Files/AllTablesIO.zip` |
| Concordance | `raw/bea/input-output/2026-11-23/BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx` | 61,081 | `6e25267ff60ccedc0808c14153b0cdeb566a7f5e9097536c70c2b9694ef5ff47` | `https://www.bea.gov/sites/default/files/2023-10/BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx` |

### The Use table

One workbook holds the 2017 detail Use table before redefinitions at producers' value:
member `IOUse_Before_Redefinitions_PRO_2017_Detail.xlsx`, sheet `2017` (414 rows, 427
columns). Its title row reads "Use Table, Before Redefinitions, Producers' Value, 2017". The
After-Redefinitions and PUR members are other tables and were not chosen.

- Header: three text rows and one blank row. Code row 5, title row 4, first value row 6,
  first value column 2. Code column 0, title column 1.
- 408 row codes and 423 column codes. 406 are Use codes. Value-added rows are `V00100`,
  `V00200`, `V00300`. Total rows are `T005`, `T006`, `T008`. The intermediate total column
  is `T001`. There are 20 final-demand columns, `F01000` to `F10S00`.
- Cell forms: 59,643 numbers, 112,941 empty cells, 0 other texts. No text zero marker
  exists.
- 7 negative interior cells.

### The concordance

Sheet `NAICS Codes`, 510 rows. The header text and the column title read "2017 NAICS". The
sheet holds one NAICS token on each row, so no separator occurs in any cell. Detail code
column 6, NAICS column 11, first row 5.

- NAICS codes by digit count: 2 digits, 2; 3 digits, 39; 4 digits, 128; 5 digits, 138;
  6 digits, 164.
- `n.a.` marks 16 BEA codes with no NAICS member. The rate is 0.0394, below the 5% ask
  threshold.
- Partial marker `*` follows `23` on 12 construction codes. `23` and `531` are each listed
  under more than one BEA code.
- Every NAICS token is in `nodes_2017` of codes run `stage4_v11_20261013_r2` (pin
  `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a`).
- Every Use code is in the concordance, and every concordance code is in the Use table.

### Measured stops and ask

`measure` exited 1 on a draft layout (member, sheet, positions and roles as above, `n.a.` as
no-member text, `*` as partial marker). The draft is local only (`.sdd` is not committed).

| Item | Count | What the real file shows |
|---|---|---|
| Stop: `concordance_repeated_codes` | 93 | A detail code with several NAICS codes repeats on each row. The layout models only a blank code cell on a continuation row. |
| Stop: `use_cells_right_of_block` | 802 | Two columns after `F10S00` have titles and blank codes. The count includes the two headers and 800 amounts (399 final-use and 401 commodity-output amounts). |
| Stop: `line_outside_gap_bound` | 1 | Commodity `448000`: published total 24, gap 4, 3 cells. The bound `0.5 × (3 + 1)` is 2. |
| Ask: `several_zero_forms` | 112,941 empty, 5,720 numeric `0` | Zero appears as an empty cell and as the number 0. |

For scale, the largest other commodity gap is 25 on a total of 10,172 (`333318`, 133 cells).
The largest industry gap is -15 on a total of 356,474 (`GSLGO`, 243 cells). Both are inside
the bound.

On November 23 the owner stopped the stage and recorded O9 and O10 as uncovered.
The retained findings above describe that original run. The December amendment
preserves its nonzero-only rounding check for review.

## December 1 preflight

The resumed run uses the same two manifested files. The pre-acquisition manifest
prefix still matches its original SHA-256. The two BEA entries follow that prefix,
followed by eight later entries from other sources. At reopening the manifest was
1,557,141 bytes, SHA-256
`a4a4b5bd75b95f097d26cdf4daf87266dddec034bf7d05f4e0e3c9c9a3a234bd`.
The read-only audit returned `0 raw provenance discrepancies`.

### Measured result

`measure` exited 0 with `ok: true`, `stops: []` and `asks: []`. Two offline runs
against the registered layout produced byte-identical JSON with SHA-256
`e61210b662c09e564ecd4f5451aacdd67e2b7533b907d43b9944cdb9b4c8d796`.
The packaged layout has SHA-256
`854a259703d3e51ad7a12bb67a7f4ba4e5e54c6e2164b9587571c8b0a8ee101a`.
An independent read of the workbook XML matched the strict reader on all 173,400
value cells, including blank versus numeric form, and every one of the 483 NAICS
memberships. The source dollar amounts and published intermediate totals supply the
inputs to the future build.

| Check | Result for the pinned 2017 detail sheet |
| --- | --- |
| Commodity and industry axes | 402 × 402, with 406 distinct BEA detail codes across both axes |
| Concordance | 499 detail rows form 406 groups and 483 memberships. Every published NAICS token is in the 2017 nodes. All 406 Use codes are represented. |
| No NAICS member | 16 of 406 (3.94%). `4200ID`, `531HSO`, `GSLGE`, `GSLGH`, `GSLGO`, `S00101`, `S00102`, `S00201`, `S00202`, `S00203`, `S00300`, `S00401`, `S00402`, `S00500`, `S00600`, `S00900` |
| Trailing totals | `T004` and `T007` account for 800 amounts and two header titles. Both source code cells are blank. The registry names each corroborating workbook and cell. |
| Interior cell forms | 49,404 positive, 7 negative, 5,667 numeric zeros, 106,526 blanks, 0 unknowns |
| Entire block including the trailing columns | 60,443 numeric cells (5,720 zero), 112,957 blanks, 0 unknowns |
| Rounding | All 804 lines pass the numeric-cell bound. The nonzero-only check lists one commodity and zero industries for review. |

The reviewed commodity is `448000`. The 3 nonzero cells sum to $20m. Its 269 printed
zeros bring the numeric count to 272. Its published intermediate total is $24m, also
confirmed by subtracting final uses from total commodity output on the same row.
Keep the $4m residual and the published denominator. The visible customer shares sum
to 83⅓%.

Run the preflight from the Stage 15 worktree with the following command.

```sh
uv run --offline --locked python scripts/preflight_bea.py measure \
  --data-dir /Users/lowell/Projects/embedding-data/data --snapshot 2026-11-23 \
  --layout src/embedding_data/bea_io_layout.json \
  --codes-run stage4_v11_20261013_r2 \
  --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a
```

### Documentary checks

- **E1, edition.** The pinned concordance names its column “Related 2017 NAICS
  Codes”. BEA’s benchmark article says the classification “now follows the 2017
  North American Industry Classification System”. Its input-output page links the
  concordance used for this snapshot. Read December 1, 2026.
  [Benchmark description](https://apps.bea.gov/scb/issues/2023/11-november/1123-nea-comprehensive-update.htm) · [BEA concordance listing](https://www.bea.gov/itable/input-output)
- **E2, reuse.** BEA’s January 17, 2006 FAQ permits material to be “used or
  reproduced without specific permission” unless otherwise stated. The table and
  concordance carry no separate restriction. E2 passes on BEA’s explicit statement.
  Cite the U.S. Bureau of Economic Analysis, the table, its URL and the access date.
  Read December 1, 2026. [BEA reuse terms](https://www.bea.gov/help/faq/147) · [Citation guidance](https://www.bea.gov/help/guidelines-for-citing-bea)
- **E3, release.** Acquisition commit `8042e2e` records the November 23 check.
  The pinned detail member contains 2007, 2012 and 2017. BEA called 2017 “the most
  recent year available for detailed data” on May 4, 2026. On December 1 its exact
  producer-price detail selector linked one workbook without listing its years.
  The 2026 and 2027 schedules named no 2022 detail benchmark release. No public
  release or announced date was found. [BEA Director’s article](https://www.bea.gov/news/blog/2026-05-04/looking-supply-chain-intel-explore-beas-supply-and-use-tables) · [Detail selector](https://apps.bea.gov/iTable/?reqid=1602&isuri=1&step=8&categories=Core#eyJhcHBpZCI6MTYwMiwic3RlcHMiOlsxLDIsMyw1XSwiZGF0YSI6W1siY2F0ZWdvcmllcyIsIkNvcmUiXSxbIlRhYmxlX0xpc3QiLCJVc2VCUlBybyJdLFsiUmJEZXRhaWxMdmwiLCJERVQiXV19) · [2026 schedule](https://www.bea.gov/news/schedule) · [2027 schedule](https://www.bea.gov/news/schedule/next-year)

The [validation report](findings/stage-15-bea-feasibility/validation_report.md)
gives the companion-workbook checks and the published cells behind the rounding review.

## R8.4

No table of this stage feeds embedder training, curriculum, hard-negative mining or model
selection. This file holds counts only.
