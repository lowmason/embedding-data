# ACS targets — Stage 9 findings: the failed builds and the first guarded build

Status: the first guarded build r5 passed its guarded verify. Sections 1 to 3 were written before the build, and sections 4 to 6 record the run.

This file records why the three full Stage 9 builds failed, what followed, and the guarded build
of plan 24 (`specs/plans/completed/24-acs-targets-first-build.md`). The stage spec is
`specs/completed/acs-targets-first-build.md`. Sections 1 to 3 were written on 2026-11-24, before the build.
Sections 4 to 6 were written on 2026-11-28 from the r5 run. The old finding `specs/findings/stage-9-acs-targets.md` stays
unchanged.

Every figure in sections 1 to 3 comes from a source file and carries a citation `key:line`. The
figures in section 4 come from the `result.json` and `report.json` files of the runs, named in
each subsection. Where a source
differs from the spec's "Measured facts" table, this file uses the source value and says so. No
source row and no exception message appears here.

Terms used in this file:

- **r1, r2, r3**: the three full builds `stage9_acs_targets_20261019_r1`,
  `stage9_acs_targets_20261021_r2` and `stage9_acs_targets_20261021_r3`.
- **Guard**: a supervising process that samples the build's memory and kills it at a limit. r1
  had no guard.
- **Physical footprint**: the macOS per-process memory figure that the guards and probes sampled
  every 0.25 s. It is a different measure from RSS (resident set size).
- **Morsel size**: the Polars streaming chunk size, set by `POLARS_IDEAL_MORSEL_SIZE`. Its
  default in Polars 2.0.0 is 100,000 rows `ledger9:391`.
- **Probe**: a guarded real-data run of some products under `acceptance=false`, with its outputs
  under `/private/tmp`. A probe is a measurement, not a build.
- **Product C**: the observed industry area-mix product `62dc8d65…` (civilian employed, strict)
  with its allocated county child `1cf742bc…`.

## Sources

Git-tracked files, cited at this branch's HEAD:

| Key | File |
| --- | --- |
| `old-finding` | `specs/findings/stage-9-acs-targets.md` |
| `plan10` | `specs/plans/completed/10-acs-targets.md` |
| `spec` | `specs/completed/acs-targets-first-build.md` |

Gitignored ledgers in the Codex worktree, read only on 2026-11-24. The root is
`/Users/lowell/.codex/worktrees/acs-targets-design/embedding-data/.sdd/`. The SHA-256 is that of
the whole file at the time of reading (`shasum -a 256`).

| Key | File under the root | SHA-256 |
| --- | --- | --- |
| `ledger9` | `9-acs-targets/progress.md` | `e0da735a44eede880fa6f665171dc321403999e7b3b12218a9aad820a2bad1eb` |
| `ledger10` | `10-acs-targets/progress.md` | `e03b3202453e94cceae085cdd9f6cda46aa87248bb68178f6ebcac9631e2f3f5` |
| `alloc-design` | `9-acs-targets/allocated-path-design-proposal-20261021.md` | `e89904fec4ac005a02b22fe597e66fb6b8f579de57f45654994af3fcce31e031` |
| `selector-r1` | `9-acs-targets/execution-20261021-r2/selector-trace-preparation/selector-t1-trace-r1/receipt.json` | `3f1ecf6d5213a638b10a99a1623742480d5db3d05f0101379ba692f879f1bcbf` |
| `selector-m8192` | `9-acs-targets/execution-20261021-r2/selector-morsel8192-preparation/selector-m8192-r1/receipt.json` | `acb05beb7bcdfe49da4b586f032c935bee8735a8a11403327de8d71517f7f661` |
| `residual-fix` | `10-acs-targets/residual-sink-fix-proposal.md` | `1f784d9ac6dcc3dd520ad228ab7792bc4c0a4935b4a1b6ff05e620de35462913` |
| `probe3-proposal` | `10-acs-targets/probe3-launch-proposal.md` | `d19fa9fda2efb1fc627ab775e4701e238998ed94f4a6a415fe79443dd471009c` |
| `probe-auth` | `10-acs-targets/probe-launch-authorization.md` | `32c0586bdb36d439150e8ca375e88b2725bc1808242cd89b7aa3be3664954518` |
| `probe2-auth` | `10-acs-targets/probe2-launch-authorization.md` | `d39cd5207d7170cf8b25c68825e4823361184f0ff83f8f5b62212b7bb4c2d83c` |
| `probe3-auth` | `10-acs-targets/probe3-launch-authorization.md` | `731012b86946fefb9e378be3f9406f6be745d1863900bbf367ae995c9ef31f09` |
| `probe4-auth` | `10-acs-targets/probe4-launch-authorization.md` | `8433e7d42143c2117fbaeaa1bdbbf573d2309aef284fb9780bbb342a62f5a5eb` |
| `probe5-auth` | `10-acs-targets/probe5-launch-authorization.md` | `5c3396eec51831b3dfacee2ba7ec55e2df298ee4bf6c638607ffb044c1fe3544` |
| `probe6-auth` | `10-acs-targets/probe6-launch-authorization.md` | `dce3cc5ec99b8d419b8799128b908d4dd2c3dcdbd0fb0e9b157ff7ff233d2744` |
| `probe7-auth` | `10-acs-targets/probe7-launch-authorization.md` | `7560a372e0bb651b7f6e771a2e64bd541db36f028118e03029ce2e519f49428d` |
| `probe8-auth` | `10-acs-targets/probe8-launch-authorization.md` | `188479ab0c405e8dc3ac8bda4ec65bcfa48f0d93b0cb1bd0f0f5a71bb91cd5f1` |
| `probe-report` | `10-acs-targets/probe-report.md` | `0aab8fb0d708a6e9399cfab02d3c65531691dd1939d4eb8788eadac60432beec` |
| `probe4-result` | `10-acs-targets/probe4-result.md` | `b84d09d87beb5a4ba4db115b9d058e33d2245b6d0ab783d000009efb71ff8728` |
| `probe5-result` | `10-acs-targets/probe5-result.md` | `cd0d92e09c686a37d77a07c4a0c8e6c62c555bb879bf673528b7d6a9fedcaea2` |
| `probe6-result` | `10-acs-targets/probe6-result.md` | `80aabf35797beb963705e3e309ba2558d22db64bad4e06f8cca6b23ea51a23c8` |
| `probe7-result` | `10-acs-targets/probe7-result.md` | `a918d40a970dcd3a3bef54264e548f68ea17f1cf3d371fa664f3c5314f5c8116` |
| `first-launch` | `10-acs-targets/first-launch-proposal.md` | `a1a6f4bf997cb2e2aa5510472bed045b10b27cbca1d999b3a7c68cd41146fb25` |
| `disk-design` | `10-acs-targets/disk-design-proposal.md` | `04c25abcff8cf318c259ba4333ce44aaa8c4f8e33e9ba838f84f332f5a2db084` |
| `footer-design` | `10-acs-targets/footer-limit-proposal.md` | `ca01031ac67d9eb8ffe68f3a67f62fd2defaf0d241f26df283c6e8f3632b9463` |
| `assembly-design` | `10-acs-targets/assembly-cost-proposal.md` | `42cd4ec09620a3c064a0eb8b8df144dc3ef223003b5b3a425220e6705e26fae9` |
| `tail-design` | `10-acs-targets/tail-cost-proposal.md` | `947e0f4c259babd82d186d859989f52f15639e39a8dfe8f7e9915596cab40a0f` |

The probe 1 and probe 2 authorizations hold run profiles only. Their status lines still say
"NOT LAUNCHED", so they record no result. `probe-report` is a synthetic preparation report
(`probe-report:1`) and also records no probe result.

Control files under the data root, read only on 2026-11-24. They are not in git. The root is
`/Users/lowell/Projects/embedding-data/data/derived/acs/target-controls/`.

| Key | File under the root | SHA-256 |
| --- | --- | --- |
| `r1-receipt` | `stage9_acceptance_20261019_r1/execution-records/first-build.receipt.json` | `2db1e6e7ae7bf1aab1d36d8a9e0b739166ce5b6eb9c786766fc13cfdbb3ea352` |
| `r1-kernel` | `stage9_acceptance_20261019_r1/execution-records/termination-kernel.log` | `5569cb5e1a9f9d47a85016a619cb688117e135d0113cd72dc309293e52570666` |
| `r1-diag-500k` | `stage9_acceptance_20261019_r1/diagnostic-r2-r4-evidence/first_product_500k_r4-result.md` | `874de445387a11d33ee777077111ad5c7e903034e18d88e6e002e7c5260a0f15` |
| `r2-config` | `stage9_acceptance_20261021_r2/first-build-guardian/configuration.json` | `05b5d04fa200cea6ef203f46b1eb3f5199cba6b96ee672693f1629872ddac030` |
| `r2-guard` | `stage9_acceptance_20261021_r2/first-build-guardian/guardian-receipt.json` | `113ea8c20255edb9cfc9315e1a9643efd3e6f3b01db1cce811d98a5c67170f5e` |
| `r3-config` | `stage9_acceptance_20261021_r3/first-build-guardian/configuration.json` | `d3516b2d64b8dc614c78e1a999c7babac13714eb745253b6f701ebdb675b020a` |
| `r3-guard` | `stage9_acceptance_20261021_r3/first-build-guardian/guardian-receipt.json` | `d8f0a5f3b0fe0ef72f49bf114d5471fd8916d6da2ad8296819096230cf6827a8` |

## 1. Cause of the three failed builds

All three builds failed on memory, on 2026-10-20 and 2026-10-21. None published a bundle. The
kernel killed r1, which had no guard. A 24 GiB guard stopped r2 in input selection and r3 in an
output sink. The exact Polars operator that held the memory is unproven for each run.

### 1.1 r1: no guard, kernel memory kill

r1 ran on 2026-10-20 at commit `24cb1cc`, from the Codex worktree `old-finding:7`. It had no
guard and no process time limit `old-finding:32`. It started at 20:02:29Z and exited with status
137 `old-finding:53`. The macOS memorystatus mechanism (the kernel's low-memory killer) killed its
Python child, `python3.14` `old-finding:53`. No Python trace exists from the time of the kill
`old-finding:53`.

| Figure | Source value | Spec value | Source |
| --- | --- | --- | --- |
| Wall time to exit 137 | 5,084.622348209 s | 5,084.6 s | `r1-receipt:37`, `old-finding:3`, `ledger9:154` |
| Maximum child RSS | 26,600,947,712 bytes | 26,600,947,712 bytes | `r1-receipt:41`, `old-finding:53` |
| Kernel kill accounting | 52,441 MB, compressed-process measure | 52,441 MB | `r1-kernel:2`, `old-finding:53`, `ledger9:154` |
| 500,000-row diagnostic, sampled peak | 9,939,037,248 bytes, about 9.26 GiB | 9.26 GiB | `r1-diag-500k:37`, `old-finding:80` |

The RSS figure is the cumulative maximum over the completed children of the measuring process
`old-finding:53`. The kernel figure is a different measure, so the two do not agree in size
`old-finding:53`.

Evidence:

- **Kernel log.** A copy survives in the r1 control directory. It is 162 bytes, and its SHA-256
  `5569cb5e…` equals the hash in `old-finding:53`.
- **Small diagnostics.** Three bounded runs used the first N source rows under an 8 GiB
  footprint stop `old-finding:65`, `old-finding:75`. Two runs on 100,000 rows finished, at
  4.45 GiB and 5.43 GiB `old-finding:65`, `old-finding:79`. The run on 500,000 rows was stopped
  at 9.26 GiB `r1-diag-500k:37`. Its last phase was the two-plan native cell and denominator
  `pl.collect_all` in `aggregate_native` `r1-diag-500k:27`, `old-finding:96`.
- **Site.** That `collect_all` is at `acs_target_estimation.py:110` at r1's commit `24cb1cc`
  `old-finding:96`. On this branch's HEAD the same call is at `acs_target_estimation.py:219`.
- **Code since r1.** At `24cb1cc`, `derive_tables` called `aggregate_native` directly
  (`acs_target_tables.py:49` and `:58` at that commit). Commit `cae3293` (2026-10-20) added
  `_aggregate_native_spilled`. r2 and r3 ran at `cae3293` `ledger9:356`, `ledger9:525`. On the
  Codex tip `1a6377d`, `derive_tables` calls `_aggregate_native_spilled` at
  `acs_target_tables.py:911` and `:926`. On 2026-11-24 no module under `src/` or `scripts/`
  called `aggregate_native`. The `acs_target_*` modules are the same at `1a6377d` and at this
  branch's HEAD.
- **Probes.** Probes 1 to 6 ran the spilled native aggregation on real data under the 24 GiB
  guard. Every native aggregation phase they reached finished: probe 1 `ledger9:621`, probe 2
  `plan10:37`, probe 3 `ledger10:47`, probe 4 `probe4-result:43`, probe 5 `probe5-result:40`
  and probe 6 `probe6-result:34`. Probe 7 ran no compute `probe7-result:184`. The spec says
  "Probes 1 to 7", which differs from the source.

What stays unproven: the exact operator that held r1's memory is unproven. The diagnostics found a
source-level boundary on a 500,000-row slice. They do not show the fatal phase of the 84-minute
build, the full-source peak or linear scaling `old-finding:100`. No later build or probe ran r1's
in-memory `aggregate_native` path. Only the small diagnostics ran it again.

### 1.2 r2: guard stop in input selection

r2 ran on 2026-10-21 at commit `cae3293` under a guard `ledger9:349`, `ledger9:356`. The guard
killed the child 218.9 s after the start. The child was still in input selection
(`select_targets`). The empty `.part` and the scratch directory stay on disk `ledger9:354`, and
the scratch was empty `ledger9:360`.

| Figure | Source value | Spec value | Source |
| --- | --- | --- | --- |
| Guard profile | 24 GiB footprint, one thread, no morsel setting (default size), 0.25 s polls, 28,800 s (8 h) deadline | 24 GiB, one thread, default morsel size | `r2-config:31`, `r2-config:37`, `r2-config:39`, `r2-config:40`, `r2-config:41` |
| Crossing time | 218.905097750 s | 218.9 s | `ledger9:354` |
| Peak sampled footprint | 25,973,859,144 bytes, 24.19 GiB | 24.19 GiB | `r2-guard:31`, `ledger9:354` |

The spec's guard text leaves out the 8 h deadline, which the source records.

Evidence from three selector-only diagnostics, which ran `select_targets` alone under the same
24 GiB guard:

- **Default morsel size.** The child crossed 24.03 GiB (25,806,004,896 bytes) at 221.927 s,
  inside `select_targets` `selector-r1:27`, `ledger9:373`. A 30 s frame watchdog caught three
  complete stack dumps, all in the first mapping snapshot of `select_targets`: factor
  reconstruction and two Stage 8 companion checks. The fourth dump was cut off, so no frame is
  tied to the crossing `ledger9:373`, `ledger9:376`.
- **Second run at the default size.** A 5 s main-thread watchdog run crossed 24.03 GiB again, at
  497.4 s `ledger9:382`. Its stop receipt was not kept, because a parallel preparation test wrote
  into its run root `ledger9:382`, `ledger9:384`. The spec does not name this run.
- **Morsel size 8192.** With `POLARS_IDEAL_MORSEL_SIZE=8192`, `select_targets` returned. It took
  529.6 s by the selector clock and 530.2 s by the guard clock `ledger9:404`,
  `selector-m8192:28`. The sampled peak was 16.45 GiB (17,663,591,056 bytes)
  `selector-m8192:33`, `ledger9:399`. The guard then lost the child's exit status in a
  process-reaping race, so the run is an operational failure `ledger9:399`.

What stays unproven: the exact operator in `select_targets` is unproven. One lower peak at
morsel size 8192 does not prove cause and effect `ledger9:399`, `ledger9:391`. r3 and every probe
then used morsel size 8192 `r3-config:34`, `probe-auth:16`.

### 1.3 r3: guard stop in the replicate sink of product C

r3 ran on 2026-10-21 at commit `cae3293`, from 17:07:16Z `ledger9:455`, `ledger9:525`. The guard
killed the child at 21:56:00Z `ledger9:515`. The child was in the replicate sink of product C's
county child `ledger9:520`. The `.part` is empty and the scratch directory stays on disk
`ledger9:515`.

| Figure | Source value | Spec value | Source |
| --- | --- | --- | --- |
| Guard profile | 24 GiB footprint, one thread, morsel size 8192, 0.25 s polls, 28,800 s (8 h) deadline | 24 GiB, one thread, morsel 8192, 8 h | `r3-config:34`, `r3-config:43`, `r3-config:44`, `r3-config:46`, `r3-config:47`, `r3-config:48` |
| Crossing time | 17,316.027560666 s (4.81 h) | 17,316 s (4.8 h) | `ledger9:515` |
| Peak sampled footprint | 26,957,510,056 bytes, 25.106 GiB | 25.11 GiB | `r3-guard:41`, `ledger9:515` |
| Child life | 17,316.637938417 s | not stated | `r3-guard:8` |

The phases of product C come from file birth times and source reading, not from instrumentation
`alloc-design:21`. Minutes count from the guard start `alloc-design:21`.

| Phase of product C | Minutes | Basis in the source | Source |
| --- | ---: | --- | --- |
| Native binding and relation setup | 10.3 | Inferred | `alloc-design:25` |
| Wide stages | 6.4 | File births | `alloc-design:26` |
| Wide-to-long conversion, `_spill_projected_long` | 85.7 | File births and source | `alloc-design:27` |
| No files written. Candidate: `_validate_aggregate_denominators` | 23.6 | Source reading only, not proven | `alloc-design:28` |
| Estimator fragments | 15.1 | File births | `alloc-design:29` |
| Target and support compaction, then the replicate sink | 0.3 | File births and guard receipt | `alloc-design:30` |

The spec names the 23.6 min gap "a per-county validator about 24 min" as a fact. The source marks
the validator only as a candidate, not proven. Plan 10 also says the gap "matches" the validator
`plan10:48`.

Evidence: the stop came inside `_sink_table_fragment` for the replicate table, after 5,676
replicate fragments `ledger9:520`. `_spill_estimates` built a union of 5,676 scans and a sort of
the whole product `ledger9:520`. Plan 10 Tasks 1 to 5 targeted the slow phases above
`plan10:48`.

What stays unproven: the allocation that crossed the limit is unknown `ledger9:520`. A Polars
blocking-thread warning in the child's error stream has no time stamp and no proven link to the
stop `ledger9:515`.

## 2. What followed

After r3, the owner allowed no fourth full build without a new approval `plan10:29`. Plan 10
Tasks 1 to 5 targeted the slow phases of r3. On synthetic data they met their time bounds, with
one missed rate that the owner accepted (D8, below). The probes
and the design proposals then found more costs, and five more fixes followed: Task 7, O1, A1, C1
and D1. All this work ran on synthetic data or as real-data probes under `acceptance=false`. No
probe built a full bundle.

### 2.1 The fixes

The labels O1, A1, C1 and D1 name the options that the owner accepted in four Codex design
proposals: `footer-design:3`, `assembly-design:3`, `tail-design:3` and `disk-design:3`. The
table gives the plain meaning of each. D8 is a plan 10 owner decision.

| Item | Commit (author date) | Result | Source |
| --- | --- | --- | --- |
| Plan 10 Tasks 1–5: slice conversion, one-pass validator, vectorized reader, checked concatenation, shared native binding | `6a30106`, `7ece5e1`, `4dddb8e`, `2bfbdb2`, `f85d6bd` (2026-10-22) | Task 6 synthetic benchmarks: conversion 60.0 s (bound 180 s), validation 69.6 s (bound 300 s), reader 79.3 s (bound 80 s), merge 21.3 s (bound 240 s) | `ledger10:20`, `ledger9:613` |
| D8, the owner's Task 6 decision | — | The reader ran 1.47M rows/s against a 1.5M rows/s rate. The owner accepted it on the 80 s bound. D8 does not record the gate as passed | `plan10:34` |
| Plan 10 Task 7: ordered sink for `allocation_residuals` | `55921b5` (2026-10-27) | Fixes probe 2. Synthetic 20M rows: 9.66 GiB with the old sort, 0.52 GiB with the ordered sink | `ledger10:26`, `ledger10:32` |
| O1: footer bound, `GROUP_ROWS` 16,384 to 65,536 | `520d49f` (2026-10-28) | Fixes probe 4. Capacity about 245.6M rows at real row width | `ledger10:75`, `ledger10:76`, `ledger10:77` |
| A1: assembly by fragment row runs (offset slices for each prefix) | `65e7896` (2026-10-28) | Fixes probe 5 | `ledger10:88`, `ledger10:89` |
| C1: one ordered file for each assembled table | `6a6e14a` (2026-10-29) | Bounds the tail cost | `ledger10:98`, `ledger10:100` |
| D1: ZSTD level 1 compression of merged outputs | `4fb8868` (2026-10-30) | Synthetic 417.09 to 11.47 bytes per row, 36 times smaller. Real ratio unmeasured | `disk-design:81`, `disk-design:82`, `disk-design:87`, `ledger10:119` |
| Slow marker for one test | `1a6377d` (2026-11-14) | Test selection only | `git log` |

The spec's row for Tasks 1 to 5 says "Synthetic gates met". D8 shows that the reader met its time
bound but not its rate, and the owner accepted it on the bound `plan10:34`.

### 2.2 The probes

Probe 1 ran on 2026-10-23 and probe 7 on 2026-10-30. Each ran once, with no retry. The roadmap's
"eight probes" are probes 1 to 8, of which seven ran.

| Probe and ID | Commit | Scope | Outcome | Wall time | Peak footprint | Source |
| --- | --- | --- | --- | --- | --- | --- |
| 1, `stage9_probe_c_20261023_p1` | `f85d6bd` | Product C | Passed all four rules. Compute 44.0 min | 4,859.0 s | Compute 14.90 GiB in `_aggregate_native_spilled`. Global 17.78 GiB in `select_targets` | `ledger9:620`, `ledger9:621`, `plan10:35` |
| 2, `stage9_probe_units_20261023_p2` | `f85d6bd` | Four units | Guard kill in the `allocation_residuals` sink of unit 4's MSA child. A full sort ran there | 5,973 s | 24.54 GiB | `plan10:37`, `residual-fix:8`, `probe3-proposal:10` |
| 3, `stage9_probe_units_20261027_p3` | `55921b5` | The same four units | Passed rules 1–4 and 6 | 6,324.3 s | Compute 14.57–16.47 GiB. Global 17.27 GiB | `ledger10:46`, `ledger10:47`, `ledger10:50` |
| 4, `stage9_probe_units_20261027_p4` | `55921b5` | 11 light units and occupation group `ae8af693…` | Child exit 1: the footer-budget refusal at `acs_target_tables.py:381`, in the occupation county `replicate_estimates` merge | 14,019.8 s (spec: 14,020 s) | Compute 16.93 GiB. Global 18.66 GiB | `probe4-result:4`, `probe4-result:9`, `probe4-result:32`, `ledger10:72` |
| 5, `stage9_probe_units_20261028_p5` | `520d49f` | Occupation group `ae8af693…` and its assembly | Assembly deadline stop. Compute and all 12 merges passed. 3 of 7 tables assembled | 16,766 s | Compute 17.64 GiB | `probe5-result:3`, `probe5-result:6`, `probe5-result:8`, `probe5-result:31`, `probe5-result:32`, `probe5-result:51` |
| 6, `stage9_probe_units_20261029_p6` | `65e7896` | The same group, assembly, kept files | Passed rules 1–7. Assembly 1,460 s | 11,302 s | Compute 17.34 GiB | `probe6-result:3`, `probe6-result:7`, `probe6-result:35` |
| 7, `stage9_probe_tail_20261030_p7` | `6a6e14a` | Assembly and tail, offline, on probe 6's kept files | Passed all 14 rules. Assembly 2,258.4 s, tail 3,121.0 s | 5,464.8 s (spec: 5,465 s) | 3.18 GiB in `write_targets` | `probe7-result:7`, `probe7-result:17`, `probe7-result:20`, `probe7-result:21`, `probe7-result:22` |
| 8, `stage9_probe_units_20261101_p8` | `4fb8868` | Four occupation groups, 16 products | Approved 2026-10-31. Not launched | — | — | `probe8-auth:3`, `ledger10:123`, `ledger10:125`, `ledger10:128` |

Notes on the table:

- **Probe 2.** Neither ledger records the run itself. Its figures come from plan 10's decision
  D11 `plan10:37` and from two later proposals `residual-fix:8`, `probe3-proposal:10`. The
  guard files were in `/private/tmp/stage9-probe2` and are lost (section 3).
- **Probe 4.** The refusal reason is the fixed source constant `prospective-writer-footer-bytes`,
  which `acs_target_tables.py:381` passes to `_refuse` at `55921b5` `probe4-result:11`. It holds
  no delivered value.
- **Probe 6.** The kept set had 21 files of 96.79 GiB `probe6-result:98`. The 12 uncompressed
  merged files held 96.7 GiB of it `disk-design:33`, `disk-design:34`.
- **Probe 7.** The spec rounds 5,464.8 s to 5,465 s. The source value is 5,464.8 s
  `probe7-result:17`, `ledger10:109`.
- **Probe 8.** The owner approved it for 2026-11-01 `probe8-auth:3`, `ledger10:125`. At 08:35 on
  2026-11-01, pre-launch check 1 failed `ledger10:128`. Probe 4's tooling had 14 of 15 hashed
  files, with `tests/test_probe4.py` missing. Probe 3's `SHA256SUMS` file was missing.
  Check 4, the quiet-host check, also failed `ledger10:129`. The owner then said "Not now" to a
  new date `ledger10:130`. The spec names only the probe 4 loss.

Open risks that these probes left, as the ledgers estimate them:

- **Memory.** Six heavy groups never ran: three occupation and three industry groups of the
  `private_wage_salary` universe and the `sensitivity` policy `first-launch:66`. Probe 6 inferred
  about 20.8 GiB for a group 1.2 times its size `probe6-result:128`, `probe6-result:129`.
- **Disk.** Without D1, a full build needs about 725 GiB `first-launch:77`, `disk-design:102`.
  With 386 GiB free on 2026-10-30, D1 fits if real data compresses better than about 2 times
  `disk-design:104`, `disk-design:105`. The spec gives 409 GiB free on 2026-11-23
  `specs/completed/acs-targets-first-build.md:276`, a newer figure that no ledger holds.
- **Time.** One build is about 20.4–25.1 h, extrapolated from the probes `first-launch:102`.

## 3. Evidence that is lost

Every `/private/tmp` path that `old-finding` or the ledgers cite is gone. The citing files are
`old-finding`, `ledger9`, `ledger10`, the probe authorizations and results, `disk-design` and
`probe-report`. They cite 70 distinct entries directly under `/private/tmp`. On 2026-11-24 a
`test -e` check found none of the 70, so no deeper path under them exists either. Copies of the
r1 evidence and the r2 and r3 guard files survive under the data root.

### 3.1 When the files went

1. **2026-10-28, about 00:00 local.** An unidentified process deleted all probe 1 files and 6 of
   the 12 hashed probe 2 files `ledger10:69`, `ledger9:648`.
2. **2026-11-01, about 00:00 local.** Probe 4 lost `tests/test_probe4.py`, and probe 3 lost its
   `SHA256SUMS` file `ledger10:128`. The probe 5, 6, 7 and 8 tooling was still complete then
   `ledger10:128`.
3. **By the 2026-11-20 boot.** On 2026-11-24, `last reboot` showed boots at 2026-11-18 12:43
   and 2026-11-20 08:23 local, and its `wtmp` record starts on 2026-11-18.
   `sysctl kern.boottime` gave 2026-11-20 08:23:08. On the same day, no entry in `/private/tmp`
   was older than that boot. The spec's recon found every `/private/tmp/stage9*` directory gone on
   2026-11-23 `spec:38`.

The sources do not show which event removed the remaining files after 2026-11-01. They were gone
no later than the 2026-11-20 boot.

### 3.2 What survives

| Item | Location | Check on 2026-11-24 |
| --- | --- | --- |
| r1 attempt snapshot, 49 files | `stage9_acceptance_20261019_r1/` | `attempt-1-evidence-inventory.json` SHA-256 `31d4637b…` equals `old-finding:194` |
| r1 diagnostics, 47 files | `stage9_acceptance_20261019_r1/diagnostic-r2-r4-evidence/` | Inventory v2 SHA-256 `7714d272…` equals `old-finding:104` |
| r1 kernel log and build receipt | `stage9_acceptance_20261019_r1/execution-records/` | Kernel log SHA-256 `5569cb5e…` equals `old-finding:53` |
| r2 and r3 guard files | `stage9_acceptance_20261021_r2/first-build-guardian/`, `stage9_acceptance_20261021_r3/first-build-guardian/` | Hashes in the Sources table |
| Selector diagnostic receipts | Codex `.sdd/9-acs-targets/execution-20261021-r2/` | Hashes in the Sources table |
| r1, r2 and r3 `.part` and scratch directories | `data/derived/acs/targets/` | All three `.part` and three `-scratch-*` names exist |

The locations in the first five rows are under the control root or the Codex ledger root above.

### 3.3 The lost directories

| Path under `/private/tmp/` | What it held | Cited at |
| --- | --- | --- |
| `stage9-task10-20261020-r1` | r1 timing, status, full logs and checksums, the r1 build receipt, the first diagnostic slice evidence, memory-fix design notes and source copies from before each fix. Copies of the receipt and the diagnostics survive (3.2) | `old-finding:69`, `old-finding:196`, `ledger9:154` |
| `stage9-task10-ddi-fix-20261020` | Plan 9 Task 10 work on the independent DDI reader fix | `ledger9:248` |
| `stage9-probe` | Probe 1 tooling, run outputs and scratch | `ledger9:620`, `ledger9:623`, `probe-auth:11` |
| `stage9-probe-test-*` | Probe 1 test fixture directories. Their fixture removed them by design, so they held no evidence | `probe-report:654`, `probe-report:655` |
| `stage9-probe2` | Probe 2 tooling and guard files | `probe2-auth:25`, `probe2-auth:139` |
| `stage9-probe3` | Probe 3 tooling and run, 4,938 files of about 65 GB | `ledger10:52`, `ledger10:69` |
| `stage9-probe4` | Probe 4 tooling, `result.json`, guard telemetry and unit report | `probe4-result:57`, `ledger10:60` |
| `stage9-probe5` | Probe 5 tooling, run and evidence | `probe5-result:131`, `ledger10:78` |
| `stage9-probe6` | Probe 6 tooling, run and the kept set of 21 files (96.79 GiB) | `probe6-result:150`, `ledger10:92`, `ledger10:97` |
| `stage9-probe7` | Probe 7 tooling and run (6.75 GB) | `probe7-result:177`, `probe7-result:191` |
| `stage9-probe8` | Probe 8 tooling, 20 files | `ledger10:120`, `probe8-auth:65` |
| `stage9-probe4-argv`, `stage9-probe5-argv`, `stage9-probe6-argv`, `stage9-probe7-argv`, `stage9-probe8-argv` | Offline argument checks and launch scripts | `ledger10:64`, `probe5-auth:124`, `ledger10:93`, `ledger10:104`, `ledger10:123` |
| `stage9-readiness` | Plan 10 Task 6 benchmark results and its coverage log | `ledger10:19`, `ledger10:24`, `ledger9:613` |
| `stage9-task7` | Task 7 coverage logs and differential test | `ledger10:28`, `ledger10:34`, `ledger9:628` |
| `stage9-diag` | Synthetic repro scripts and an assembly timing log | `ledger10:32`, `ledger10:33` |
| `stage9-o1`, `stage9-a1`, `stage9-d1` | Test and coverage logs for O1, A1 and D1 | `ledger10:75`, `ledger10:88`, `ledger10:115` |
| `stage9-footer-design`, `stage9-assembly-cost`, `stage9-tail-cost`, `stage9-disk-design` | Synthetic measurements behind the four design proposals | `ledger10:73`, `ledger10:84`, `ledger10:98`, `ledger10:112` |
| `c1-review-scratch` | C1 reviewer scratch, 167 MiB | `ledger10:100` |

Lost guard telemetry means that the probe figures in section 2 rest on the ledger text and on
the hashes that the result files record. Nobody can measure them again from the raw samples.

### 3.4 The other lost entries

`ledger9` cites 43 more entries directly under `/private/tmp`, mostly single files. They held
plan 9 Task 1 to 10 test, hook and commit logs, review diffs and state captures. All 43 are gone:

- `acs-task4-commit.log` (`ledger9:47`), `acs-task5-commit.log` (`ledger9:56`),
  `acs-task5-fix1-commit.log` (`ledger9:59`), `acs-task6-commit.log` (`ledger9:69`),
  `acs-task6-fix1-commit.log` (`ledger9:71`)
- `acs-task7-red.log`, `acs-task7-first.log` (`ledger9:79`), `acs-task7-denominator-red.log`
  (`ledger9:82`), `acs-task7-final-complete-focused.log` (`ledger9:84`),
  `acs-task7-final-physical-temp-gate.log` (`ledger9:85`), `acs-task7-normal-commit.log`
  (`ledger9:88`)
- `task8-red.log`, `task8-green-3.log` (`ledger9:96`), `task8-final-focused.log`,
  `task8-final-repo-pytest.log` (`ledger9:97`), `task8-final-precommit-all-files.log`
  (`ledger9:98`), `task8-normal-commit.log` (`ledger9:100`)
- `task9-focused-green.log` (`ledger9:131`), `task9-stable-fixture-3`,
  `task9-stable-focused-3.log` (`ledger9:133`), `task9-final-full-coverage.log` (`ledger9:135`),
  `task9-fix1-full-coverage.log` (`ledger9:139`)
- `stage9-baseline-pytest.log` (`ledger9:7`), `stage9-task1-final-green.log`,
  `stage9-task1-verified-commit.log` (`ledger9:14`), `stage9-task1-fix1-commit.log`
  (`ledger9:19`), `stage9-task2-focused.log` (`ledger9:28`), `stage9-task2-hooks.log`
  (`ledger9:30`), `stage9-task3-delivered-rules.log` (`ledger9:37`), `stage9-task3-commit.log`
  (`ledger9:38`)
- `stage9-runtime-v12.log` (`ledger9:108`), `stage9-d2-commit.log` (`ledger9:109`),
  `stage9-guard-red.log`, `stage9-guard-focused-final.log`, `stage9-guard-after.prof`,
  `stage9-guard-tested-state.json` (`ledger9:112`), `stage9-guard-coverage.log` (`ledger9:113`)
- `assembly-spill-focused-final.log` (`ledger9:183`), `bundle-c-working.diff` (`ledger9:196`)
- `stage9-reconcile-review.diff`, `stage9-reconcile-frozen-state.json`,
  `stage9-reconcile-final-focused.log` (`ledger9:216`), `stage9-reconcile-r3-pytest`
  (`ledger9:232`)

None of these entries carries a figure in sections 1 and 2.

## 4. The run

### 4.1 r4: the fourth build failed in the report step

Run `stage9_acs_targets_20261125_r4` ran at commit `c20b3d8` and stopped with `stop_reason`
`footprint`. The guard sent SIGKILL after 81,815 s at a peak physical footprint of 24.16 GiB (25,939,607,472 B), 0.16 GiB
over the limit. `escalated` was false. The run also recorded a maximum RSS of 18.07 GiB
(19,401,457,664 B) and a disk low point of 367.2 GiB free (394,305,695,744 B). Source: the r4
`result.json` in `data/derived/acs/target-controls/stage9_acs_targets_20261125_r4-guard/`.

The `last_phase` field of its `result.json` named `compare_ordered`. That field comes from a
60-second phase dump, so it was stale. Two timestamps give the true site. `inputs.json` was
written at 10:09:42 EST and the kill came at 10:09:57 EST. The build died in `_report`, after
every table was written and checked. The three earlier failures in section 1 died in earlier
phases.

Probes on the leftover `.part` directory measured the cause. Both figures below are `ps -o rss`
readings, not physical footprint, and no log of them survives in the `diagnosis/` directory. They
are observations of the controller. `_public_mass_summaries` was killed at 25.1 GiB RSS within 8 s.
The residual running sum in `_allocation_conservation` (`cum_sum().over()` on the 90,293,708 rows
that remain after its filter, from a table of 264,353,868 rows) peaked at 15.4 GiB RSS in 270 s. Replaying the validation and all eight ordered
comparisons on the same `.part` passed at a peak of 2.1 GiB. `verify_bundle` also calls `_report`,
so a `verify` of r4 would have failed the same way.

The owner chose "Reviewed fix, new run" on 2026-11-26 after the failure report. Two commits changed `acs_target_bundle.py`:

- `86a761b` replaced the whole-table sort and window with bounded ordered batches.
- `b42a8de` fixed a second defect found during the work. The old residual partition used an
  unordered float sum, so its result could change between runs. It now uses fixed-order sums.

New tests (`tests/test_acs_target_report_bounded.py`, 19 items) compare the new sums bit for bit
with an oracle. The reviewer found no Critical or Important issue. The full suite passed on `b42a8de` (the run commit). The controller did not record its totals.
The full suite at the earlier commit `c20b3d8` had 10,401 passed (xdist, 18 min 46 s). On 2026-11-28,
at the documentation commit on top of `b42a8de`, `ruff check .` passed, `uv lock --check` passed,
Behave passed (2 scenarios, 10 steps), and `pyproject.toml` and `uv.lock` are unchanged against
`origin/main`. The r4 leftovers, `stage9_acs_targets_20261125_r4.part` (8.58 GiB, 9,212,651,597 B) and its
scratch directory (about 34.8 GiB), stay in place until the owner approves a cleanup.

### 4.2 r5: build and verify

Run ID `stage9_acs_targets_20261126_r5`, detached pin
`674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26`, commit `b42a8de` with a clean
worktree at launch and at exit for both commands. The pin that the supervisor computed equals the
`shasum -a 256` of `outputs.json` that the controller computed separately, and the verify used
that pin as its external input. The owner gave a go-ahead for the build and a second one for the
verify. Both ran in the guard with the 24 GiB footprint limit. The build used
`--deadline-seconds 345600`. The verify used the default 48 h.

| Figure | Build | Verify |
| --- | --- | --- |
| Result | `ok` true, exit 0 | `ok` true, `verify_status` `verified`, exit 0 |
| Wall time | 83,895 s (23.30 h) | 69,564 s (19.32 h) |
| Peak physical footprint | 21.15 GiB (22,706,437,368 B) | 20.71 GiB (22,236,629,672 B) |
| Maximum RSS | 18.68 GiB | 18.64 GiB |
| Disk low point, data and temp (one volume) | 322.2 GiB free | 316.9 GiB free |
| Footprint probe failures | 0 | 0 |

The footprint limit was 24 GiB. The margin at the peak was 2.85 GiB for the build and 3.29 GiB for
the verify. The phase of each peak is not recorded. The guard stores samples and 60-second phase
dumps, and a later reader can align them. The margin is small, so a later plan that reuses this limit should keep it.

The bundle holds 11 files and 9,216,276,423 bytes. Table row counts from `report.json` (aggregates
only):

| Table | Rows |
| --- | --- |
| `replicate_estimates` | 1,439,494,720 |
| `allocation_residuals` | 264,353,868 |
| `target_support` | 53,709,492 |
| `targets_allocated_area_mix` | 11,709,900 |
| `targets_observed` | 4,723,306 |
| `targets_canonical` | 1,560,478 |
| `target_units` | 8,443 |
| `eligibility_diagnostics` | 20,425 |

`report.json` lists 50 products. None has an `empty_reason`.

Target rows for each product, from `report.json` `products[]` (`product_id` is shortened to its
first 8 characters):

| # | Product | Family | Dimension | Evidence policy | View | Target rows |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `52407c90` | staffing_pattern | industry_occupation | strict | observed | 96,690 |
| 2 | `0def1be0` | staffing_pattern | industry_occupation | strict | observed | 86,502 |
| 3 | `fd42a6de` | staffing_pattern | industry_occupation | sensitivity | observed | 101,270 |
| 4 | `1e4e346d` | staffing_pattern | industry_occupation | sensitivity | observed | 91,018 |
| 5 | `62dc8d65` | area_mix | industry | strict | observed | 322,956 |
| 6 | `2e0b2c37` | area_mix | industry | strict | observed | 287,632 |
| 7 | `07adc49f` | area_mix | industry | sensitivity | observed | 357,096 |
| 8 | `7c7240c1` | area_mix | industry | sensitivity | observed | 323,530 |
| 9 | `ae8af693` | area_mix | occupation | strict | observed | 553,028 |
| 10 | `1d7f8131` | area_mix | occupation | strict | observed | 467,088 |
| 11 | `e5397795` | area_mix | occupation | sensitivity | observed | 613,194 |
| 12 | `59bc8c5a` | area_mix | occupation | sensitivity | observed | 528,184 |
| 13 | `8d38d5d4` | commuting_flow | flow | strict | observed | 90,546 |
| 14 | `150b962c` | commuting_flow | flow | strict | observed | 79,216 |
| 15 | `0642ada2` | commuting_flow | flow | sensitivity | observed | 99,072 |
| 16 | `58c92380` | commuting_flow | flow | sensitivity | observed | 88,038 |
| 17 | `8e01bf27` | staffing_pattern | industry_occupation | strict | canonical | 836 |
| 18 | `ab24c89a` | staffing_pattern | industry_occupation | strict | canonical | 778 |
| 19 | `54690d6c` | staffing_pattern | industry_occupation | sensitivity | canonical | 916 |
| 20 | `066ffda4` | staffing_pattern | industry_occupation | sensitivity | canonical | 846 |
| 21 | `b5e02fb1` | area_mix | industry | strict | canonical | 7,408 |
| 22 | `81caaebe` | area_mix | industry | strict | canonical | 6,280 |
| 23 | `3de1b026` | area_mix | industry | sensitivity | canonical | 8,092 |
| 24 | `9a678be6` | area_mix | industry | sensitivity | canonical | 7,188 |
| 25 | `03c4e852` | area_mix | occupation | strict | canonical | 391,910 |
| 26 | `68b87ba1` | area_mix | occupation | strict | canonical | 329,280 |
| 27 | `0cb6a144` | area_mix | occupation | sensitivity | canonical | 434,936 |
| 28 | `b1f18161` | area_mix | occupation | sensitivity | canonical | 372,008 |
| 29 | `1cf742bc` | area_mix | industry | strict | allocated_county | 960,078 |
| 30 | `7c132924` | area_mix | industry | strict | allocated_county | 840,272 |
| 31 | `84e8e357` | area_mix | industry | sensitivity | allocated_county | 1,071,596 |
| 32 | `808375a8` | area_mix | industry | sensitivity | allocated_county | 958,296 |
| 33 | `992f2e99` | area_mix | occupation | strict | allocated_county | 1,611,586 |
| 34 | `60c853c1` | area_mix | occupation | strict | allocated_county | 1,325,698 |
| 35 | `406d98d5` | area_mix | occupation | sensitivity | allocated_county | 1,800,716 |
| 36 | `40fc9397` | area_mix | occupation | sensitivity | allocated_county | 1,515,686 |
| 37 | `878a0c6d` | area_mix | industry | strict | allocated_msa | 146,918 |
| 38 | `192e239b` | area_mix | industry | strict | allocated_msa | 134,488 |
| 39 | `b21127f2` | area_mix | industry | sensitivity | allocated_msa | 157,180 |
| 40 | `9fd97973` | area_mix | industry | sensitivity | allocated_msa | 145,530 |
| 41 | `a5394408` | area_mix | occupation | strict | allocated_msa | 266,862 |
| 42 | `57803b68` | area_mix | occupation | strict | allocated_msa | 232,994 |
| 43 | `a59666bd` | area_mix | occupation | sensitivity | allocated_msa | 287,132 |
| 44 | `a01d7aeb` | area_mix | occupation | sensitivity | allocated_msa | 254,868 |
| 45 | `6dba2820` | migration_flow | flow | strict | observed | 63,304 |
| 46 | `9c1a4689` | migration_flow | flow | strict | observed | 54,054 |
| 47 | `746b9eae` | migration_flow | flow | sensitivity | observed | 82,698 |
| 48 | `0ab18ab3` | migration_flow | flow | sensitivity | observed | 71,504 |
| 49 | `46e6e74d` | migration_flow | flow | sensitivity | observed | 142,716 |
| 50 | `c24782eb` | migration_flow | flow | sensitivity | observed | 123,970 |

After the verify, the guard's `post-checks` printed `appended_lines` 0, `prefix_equal` true and
`preserved_equal` true. `embedding-data audit --data-dir data` reported 0 raw provenance
discrepancies. The two checks are structural. They show that the build and the verify wrote no
raw manifest line and changed no path of the preserved inventory (the r1 to r3 paths and the
manifest). The r4 paths are not in that inventory, so the checks say nothing about them. They are
not a protection against a write.

### 4.3 Timing and limits of the guard

- The 48 h limit is fixed at launch (`Limits.deadline_seconds`). The build ran 23.3 h and the
  verify 19.3 h, so both fit in the default. The longer limit for the build (`--deadline-seconds 345600`, 96 h) was a precaution. The owner
  said on 2026-11-26 that more time could be added, and gave a go-ahead for the r5 build with that
  limit on the same day.
- The footprint probe has a grace limit (N1). After 3 consecutive probe failures the supervisor
  sends SIGTERM and then waits. During that grace period the footprint limit is blind. The disk
  floors and the final kill still hold. Both r5 commands had 0 probe failures, so this limit did
  not act.
- Native (Rust and Polars) panic text goes straight to file descriptor 2. The Python hooks do not
  scrub it. The supervisor keeps it in `child.stderr` in the control directory. The controller
  reads that file before anyone shares it.

## 5. What is not claimed

- No replay build, no `compare-runs`, no independent reconciliation with
  `scripts/reconcile_stage9.py`, and no freeze or preservation gate of the old kind ran.
- No scientific acceptance. The `verify` shows that the published bytes match the detached pin and
  that the tables re-derive from the same inputs with the same software. It does not show that a
  target is correct or representative.
- Every target keeps `size_gate_pending`. No headline minimum count is set.
- No output may feed embedder training, curriculum, hard-negative mining or model selection
  (R8.4).
- The run took no Stage 9 freeze window.
- This finding does not tick the roadmap by itself. The roadmap tick follows the rule in the
  plan completion protocol.

## 6. Limits that bind every reader

Every reader is bound by the limits in `specs/acs-targets.md`, by reference, and by the `limits`
block of `report.json`. In short: population allocation applies to workplace mixes only and does
not infer individual location. Canonical products use supported scalar leaves with
supported-subset denominators. Migration is domestic geographic movement and not a prior-job
claim. Sampling standard errors are conditional on the allocation and exclude allocation and
mapping uncertainty. Shares condition on identified eligible pairs. Micropolitan and no-CBSA
residuals stay separate without renormalization. Only the core profile produces targets.
