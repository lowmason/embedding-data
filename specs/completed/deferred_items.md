# Deferred items

## 1-raw-provenance — 2026-10-12
- [x] ACS and CPS convert-if-absent (manifest audit sibling, final review Minor): if
      `csv_to_parquet` fails after `ipums_delivery.deliver()` has recorded a delivery (a Polars
      error, out of memory on the five-year extract), the only recovery is to resubmit, which
      can take hours; `osha` converts when the Parquet is absent, ACS and CPS do not. Their
      `csv_to_parquet` (`src/embedding_data/acs_benchmark_extract.py`,
      `src/embedding_data/cps_benchmark_extract.py`) also write the Parquet directly, with no
      `.part` file, unlike `osha_benchmark_download.csv_to_parquet`. See
      specs/plans/completed/1-raw-provenance.md. Size: quick-fix. Done when: both modules write
      Parquet through a `.part` rename and a re-run converts any delivered `.csv.gz` that lacks
      its Parquet without submitting a new extract. Target: Stage 7. → done in [plan 7](plans/completed/7-ipums-extract-verification.md):
      explicit offline `--convert-only` verifies all selected raw triples, retains existing
      Parquets and publishes validated exclusive `.part` output with no-replacement hard
      linking (stronger than overwriting rename). `tests/test_ipums_conversion.py` covers
      repeatability, offline credentials/client boundaries, failure cleanup and occupied
      paths. The [actual finding](findings/stage-7-ipums-extract-verification.md) measures
      existing Parquets; no production recovery was necessary.
- [x] Manifest audit (final review recommendation) → done in plan 3: nothing checks that every file under
      `data/raw` has an entry or that each entry's hash still matches its file, and
      `manifest.entry_for` (`src/embedding_data/manifest.py`) returns an entry without
      re-hashing the file it cites. Several failure paths (a crash between the staging rename
      and the append in `ipums_delivery.deliver`, a hand-edited raw file) are only caught by
      such an audit. Size: plan. Done when: an audit command or function lists unrecorded raw
      files and hash mismatches, and `entry_for` (or the output-manifest writer) verifies the
      hash before citing it. Target: Stage 3.
- [x] Legacy `extract.json` version (final review Minor): the five backfilled
      `data/raw/*/*/*/extract.json` files carry `"version": null` because they were written
      before submission, while deliveries made after Stage 1 carry the API version. Size:
      quick-fix. Revisit if: a stage reads the `version` field of `extract.json`; until then
      readers must not rely on it. Target: Stage 7. → done in [plan 7](plans/completed/7-ipums-extract-verification.md):
      `ipums_ddi.read_definition` explicitly preserves null/absent versions, covered by
      `tests/test_ipums_ddi.py`; the [actual finding](findings/stage-7-ipums-extract-verification.md)
      records all five API versions as unknown, independently of citation/DDI/client
      versions. Immutable historical definitions were not rewritten.

## 2-ita-300a-summaries — 2026-10-13
- [x] Industry half of the R2.9 filing-rule flag (plan D2, P8): `flag_below_filing_size`
      covers the size half only. The rule's industry lists (29 CFR 1904 Subpart E App. A and
      Subpart B App. A) use fixed NAICS vintages and no concordance exists yet, so prefix
      matching now would mis-flag establishments. See
      specs/plans/completed/2-ita-300a-summaries.md (P8); touches `add_flags` in
      `src/embedding_data/ita_summary.py`. Size: plan. Done when: R2.9's industry half is
      evaluated with concordance candidate sets. Target: Stage 4. → done in plan 4.
      Delivered separately by `filing_rules` in `ita_300a_canonical.parquet`, with
      candidate unanimity and independent legacy/reference provenance flags;
      `ita_summary.add_flags` and Stage 2 source bytes remain unchanged.
