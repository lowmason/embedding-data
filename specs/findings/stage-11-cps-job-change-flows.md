# Stage 11 CPS job-change flows replay and acceptance

Roadmap Stage 27 reproduced the selected Stage 11 CPS bundle on 2026-11-30. Both runs passed
detached verification. All six tables matched in schema, values and physical row order, and the
independent reconciler passed all 12 checks on the replay. This is the measured acceptance
finding for O28. The first build records the product counts, data gates and methodological limits.
[Stage 11 first-build findings](../naics-evaluation-data-stage-11-findings.md)

## Selected runs

Both bundles live under `data/derived/cps/job-flows/`. Each has six Parquets and three JSON
files. The detached pin is the SHA-256 of `outputs.json`.

| Run ID | Detached SHA-256 |
| --- | --- |
| `stage11_cps_job_flows_20261124_r1` | `0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e` |
| `stage11_cps_job_flows_20261124_r1_replay` | `ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe` |

The build reused the Stage 7 monthly `cps_00001` and ASEC `cps_00002` Parquets and read
their raw deliveries in place. The six pins below identify the selected upstream inventories
and receipts.

| Input | ID | SHA-256 |
| --- | --- | --- |
| Stage 7 verification run | `stage7_ipums_verification_20261015_r2` | `db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc` |
| Stage 7 references | `stage7_ipums_references_20261015_r2` | `3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c` |
| Stage 8 references | `stage8_acs_references_20261018_r4` | `052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5` |
| Stage 8 ACS mapping run | `stage8_acs_mapping_20261018_r7` | `1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4` |
| Stage 4 codes run | `stage4_v11_20261013_r2` | `15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a` |
| Stage 11 CPS references | `stage11_cps_references_20261124_r1` | `89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d` |

## Execution identity

| Run | Commit | Recorded timestamp (UTC) | Dirty |
| --- | --- | --- | --- |
| Original | `2fdf37335640a2667021bab2cbaa253d7c8b09c0` | `2026-11-24T18:09:10.954450+00:00` | false |
| Replay | `e17cc4a52b9001f24deabbd14b7afc98cced968d` | `2026-11-30T18:51:21.085135+00:00` | false |

The Stage 27 worktree and its dedicated venv ran both verifiers and the replay build.
The live `cps_flow_bundle.freeze_software()` matched the original's record before its
verification, before the replay build and before replay verification. The record covers the
51 files in `cps_flow_bundle.SOFTWARE_FILES`, all 63
installed distributions, CPython `3.14.0 (main, Oct 14 2025, 21:10:22) [Clang 20.1.4 ]`
and `uv.lock` SHA-256 `f57c3280a7c8286711bf6804ca4c02f0a19619c9db52f33941b9c5b996cba8e5`.
`git diff --quiet 2fdf373 HEAD` over those 51 paths exited 0.

The full offline suite passed 10,574 selected pytest tests, with the network test deselected.
Behave passed two scenarios. Codex Desktop restarted during the initial pytest attempt. The
completed rerun used the same checkout and venv. The code commits skipped the shared xdist
coverage hook to keep the execution plan free of overlays. The direct suite supplied the
software readiness result.

## Measured cost

`/usr/bin/time -l` measured these commands. The replay's nine files total
87,105,585 bytes and `du -sk` reports 85,080 KiB.

| Command | Wall time | Maximum RSS |
| --- | ---: | ---: |
| Verify the original | 23.40 s | 3,629,645,824 bytes |
| Build the replay | 23.68 s | 3,969,253,376 bytes |
| Verify the replay | 22.77 s | 4,047,273,984 bytes |
| Compare the two runs | 2.81 s | 3,560,833,024 bytes |
| Independent reconciliation | 13.60 s | 1,739,292,672 bytes |

## Verified equality and provenance

Both detached verifiers exited 0 with the counts below. `compare-runs` exited 0 and
returned `equal: true`, `report_equal: true` and `trust_established: false`. It
compared the reports excluding `run_id`. Detached verification authenticated each bundle
against its own pin.

| Table | Rows in each run | Schema equal | Values and row order equal |
| --- | ---: | --- | --- |
| `cps_category_units.parquet` | 838 | Yes | Yes |
| `cps_flow_diagnostics.parquet` | 189 | Yes | Yes |
| `cps_flow_replicates.parquet` | 8,090,400 | Yes | Yes |
| `cps_flow_support.parquet` | 93,124 | Yes | Yes |
| `cps_job_flows.parquet` | 87,408 | Yes | Yes |
| `cps_linked_pairs.parquet` | 549,515 | Yes | Yes |

Every authenticated `inputs.json` field matched except `run_id` and `execution`.
The execution records both show `dirty: false` and identify the commits and timestamps above.

## Full link window

The replay report has exactly the 18 expected one-month pairs from the reconciler's
`LINK_MONTHS`. Each has a positive `CPSIDV` link count, for 530,017 links in total.
The sole two-month pair is September to November 2025, with 19,498 `CPSIDV` links.
It spans the October 2025 gap and contributes only to diagnostics. This assertion covers
the pinned delivery. A changed delivery remains the trigger for revisiting the builder's
`_refuse_outside` check. [Original linkage counts](../naics-evaluation-data-stage-11-findings.md#linkage-by-month-pair)

## Independent reconciliation

The reconciler exited 0 with `equal: true` and all 12 checks true. It authenticated the
Stage 7 run inventory and the Stage 7 and Stage 8 reference receipts, matched the two delivery
records, and checked uniqueness of `(month, CPSIDV)` before linkage.
[Reconciler](../../scripts/reconcile_cps_job_flows.py)

| Check | Evidence compared |
| --- | --- |
| `value_classes` | Delivered code classes, specials by year and registry rows |
| `x_residuals` | SOC candidates, X residual sets and the PUMS cross-check |
| `links` | One-month and two-month links, their codes, flags, weights and counts |
| `guards` | Industry and occupation guard states, counts and usable shares |
| `eligibility` | First-exclusion funnels and product memberships |
| `targets` | `average_total`, `forward_share`, weighted and unweighted counts, and support rows |
| `asec_se` | ASEC replicate standard errors, replicate rows and undefined-share rows |
| `industry_candidates` | NAICS candidate sets and node IDs for each Census industry code |
| `evidence` | Monthly flag reasons, counted once per reason on each eligible link |
| `special_diagnostics` | Eligible records with a special industry or occupation code at either end |
| `asec_flags` | Delivered flag counts by employment status in the report and diagnostics |
| `n_unweighted_distribution` | Independently computed support distributions across average-total cells |

The independent standard-error check covers ASEC replicate SEs. The detached verifiers
recomputed the seeded monthly bootstrap.

## Preservation

Before and after the replay, all 48 recorded file hashes and sizes matched. This covers the
raw manifest, the original bundle's nine files, six detached upstream inventories and receipts,
the selected upstream inventory entries and receipt originals, and both CPS raw triples and
Parquets. The manifest stayed at 1,557,141 bytes with SHA-256
`a4a4b5bd75b95f097d26cdf4daf87266dddec034bf7d05f4e0e3c9c9a3a234bd`. The replay was the sole addition to the CPS run directory.
The audit exited 0 and reported `0 raw provenance discrepancies`.

Both process scans returned no matches before the build. The owner approved a single offline
build and confirmed that no Stage 9 freeze window, competing acquisition or competing full-data
job was open. Command results, timings, process scans and both sets of preservation hashes are
in the local evidence directory `~/.cache/embedding-data/stage-27.g8Zaeifo/`.

## Commands

These are the commands used for the selected runs. They ran from the Stage 27 worktree.

```bash
unset UV_PROJECT_ENVIRONMENT
CPS_DATA=/Users/lowell/Projects/embedding-data/data
CPS_FIRST=stage11_cps_job_flows_20261124_r1
CPS_FIRST_PIN=0c815cbeb701bceeb3e1b13dac3678c8142e89bda4c48aa26d4524e79b77e69e
CPS_REPLAY=stage11_cps_job_flows_20261124_r1_replay
CPS_REPLAY_PIN=ded7bdf9db63ba2087d1baf617e903e51e4fd1d98b7e832818c8003a93814dbe
CPS_EVIDENCE="$HOME/.cache/embedding-data/stage-27.g8Zaeifo"

/usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
  verify "$CPS_FIRST" --outputs-sha256 "$CPS_FIRST_PIN" --data-dir "$CPS_DATA" \
  > "$CPS_EVIDENCE/verify-original.json" 2> "$CPS_EVIDENCE/verify-original.time"

/usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
  build "$CPS_REPLAY" --data-dir "$CPS_DATA" \
  --stage7-run stage7_ipums_verification_20261015_r2 \
  --stage7-outputs-sha256 db129a788daa312408f793df1b94fa3f211190a5541fc17ae87b96e84df913dc \
  --stage7-receipt stage7_ipums_references_20261015_r2 \
  --stage7-receipt-sha256 3163968dde603ba53f807976dd09b9e40d73235a98c6f36e4e02c67ec4239c9c \
  --stage8-receipt stage8_acs_references_20261018_r4 \
  --stage8-receipt-sha256 052135beb2e77d3cd14b4b800602be9ab36d54aaa43eaf05abffb4d5c14fd2d5 \
  --stage8-mapping-run stage8_acs_mapping_20261018_r7 \
  --stage8-mapping-outputs-sha256 1ec9701092f576b122b01464cdb6fa3fbee49db030e4ad3df7b64e621b8e75f4 \
  --codes-run stage4_v11_20261013_r2 \
  --codes-outputs-sha256 15b958467f22a06efcfa4fbd968e1e4c9a37ab490a3ec1d670709ca6fcfe9c3a \
  --cps-receipt stage11_cps_references_20261124_r1 \
  --cps-receipt-sha256 89c59cfa3fa8b4d70bc726b00628db23287b5cc998b05fc8ee71910fafff6c2d \
  > "$CPS_EVIDENCE/build-replay.json" 2> "$CPS_EVIDENCE/build-replay.time"

/usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
  verify "$CPS_REPLAY" --outputs-sha256 "$CPS_REPLAY_PIN" --data-dir "$CPS_DATA" \
  > "$CPS_EVIDENCE/verify-replay.json" 2> "$CPS_EVIDENCE/verify-replay.time"

/usr/bin/time -l uv run --offline --locked python -m embedding_data.cps_job_flows \
  compare-runs "$CPS_FIRST" "$CPS_REPLAY" --data-dir "$CPS_DATA" \
  > "$CPS_EVIDENCE/compare.json" 2> "$CPS_EVIDENCE/compare.time"

/usr/bin/time -l uv run --offline --locked python scripts/reconcile_cps_job_flows.py \
  --data-dir "$CPS_DATA" --run "$CPS_REPLAY" --outputs-sha256 "$CPS_REPLAY_PIN" \
  > "$CPS_EVIDENCE/reconcile.json" 2> "$CPS_EVIDENCE/reconcile.time"

uv run --offline --locked embedding-data audit --data-dir "$CPS_DATA" \
  > "$CPS_EVIDENCE/audit.log" 2> "$CPS_EVIDENCE/audit.stderr"
du -sk "$CPS_DATA/derived/cps/job-flows/$CPS_REPLAY"
```

## Methodological limits

The replay and independent checks establish reproducibility for the pinned CPS inputs. The
Stage 11 limits on coverage, guard error, coding, weights and standard errors still apply.
The meaning of `9890` in ASEC 2026 remains unresolved by owner decision. The 2026 basic
monthly list labels it Armed Forces, while the 2026 ASEC technical document lists other
military codes and omits `9890`. The BLS last-job classification supplies partial NAICS
evidence. The selected bundles retain `9890` and `9840` as sensitivity-only specials
with empty candidate sets. [Stage 11 source comparison](../completed/cps-job-change-flows.md#what-the-design-session-found)

Every target retains `size_gate_pending`. O30 sets the headline minimum and O21 sets the
protocol for scoring. R8.4 bars use in embedder training, curriculum, hard-negative mining
and model selection. The linked-pair table contains person-level IPUMS data and stays on this host.
