# ffc-agent-workspace

A workspace for measured, logged micro-optimization of two float parsers:
[ffc.h](https://github.com/kolemannix/ffc.h), a C99 single-header port of fast_float (worked on
through the fork [redis-performance/ffc.h](https://github.com/redis-performance/ffc.h)), and
[fast_float](https://github.com/fastfloat/fast_float), the C++ reference. Each experiment changes
one of them, the other is the control, and every experiment is logged, including the ones that
failed.

The rules for agents are in [AGENTS.md](AGENTS.md). They are the same for Codex and for Claude
Code. If you are not a maintainer, start with [docs/PARTICIPANTS.md](docs/PARTICIPANTS.md).

---

## The optimization loop

Defined once, in [AGENTS.md](AGENTS.md#the-optimization-loop). In short:

```
idea ─► coordinator ─► population of N proposers (N odd, default 3)
                              │
                            vote ── no agreement ──► revise (at most twice)
                              │ agreed
                    correctness gate, then benchmark
                    (baseline and candidate interleaved, against the A/A noise floor)
                              │
                 improvement? ── no ──► discard, log REJECT, new round
                              │ yes
                 second empirical verification (profile or top-down breakdown)
                              │
                  confirmed? ── no ──► back to the population once, then PARK
                              │ yes
                            ACCEPT
```

The thresholds, the vote rule and the records each round must leave are in that section and
nowhere else. The coordinator's procedure is the `optimize` skill
(`.claude/skills/optimize/SKILL.md`; Codex finds the same file through `.agents/skills`).

**How much of this has been run.** The loop in this form was written down on 2026-12-03.
Experiments EXP-001 to EXP-064 predate it: each was run by one agent session, with a benchmark
and, for some, a profile note. An earlier design in this repository (three proposers, a single
"chair" agent, three implementers, driven by scripts that called a model API) was never
executed and has been removed. Population rounds that have actually been run are the ones with
an `experiments/<EXP>/population/` folder. There is one: `EXP-CX-01` (2026-12-03), coordinated by
Codex with three sub-agent proposers on a laptop without hardware counters. Its verdict was
REJECT, and it never reached the second verification, so steps 8 and 9 of the loop have not
yet been exercised by any round.

---

## What is measured, and what is not

The benchmark is [simple_fastfloat_benchmark](https://github.com/lemire/simple_fastfloat_benchmark)
with ffc added by one patch. For each dataset (`random`, `canada`, `mesh`) it times several
parsers in turn and prints one row per parser. A result is the changed parser's own row, in
MB/s, against the same row of the baseline binary.

The harness as a whole is the wrong yardstick: **ffc is about 3% of the harness's parsing
time** on each dataset; the rest goes to strtod, abseil, fast_float and the others. A profile or
a top-down breakdown of the whole process barely moves when ffc alone changes, so read the
parser's symbols and the parser's row.

---

## Upstream pull requests merged

Checked against GitHub on 2026-12-03.

| Project | Merged | Pull requests |
|---------|:------:|------|
| [fastfloat/fast_float](https://github.com/fastfloat/fast_float) | **5** | [#381](https://github.com/fastfloat/fast_float/pull/381) integer-scan unroll · [#382](https://github.com/fastfloat/fast_float/pull/382) 4-digit SWAR follow-up (clang) · [#383](https://github.com/fastfloat/fast_float/pull/383) parallel exhaustive sweeps · [#387](https://github.com/fastfloat/fast_float/pull/387) lazy spans on the hot path, written by the maintainer as a variant of this workspace's [#386](https://github.com/fastfloat/fast_float/pull/386), which was closed unmerged · [#398](https://github.com/fastfloat/fast_float/pull/398) 4-digit SWAR on GCC and rounding-probe reorder |
| [kolemannix/ffc.h](https://github.com/kolemannix/ffc.h) | **4** | [#23](https://github.com/kolemannix/ffc.h/pull/23) 4-digit SWAR follow-up · [#24](https://github.com/kolemannix/ffc.h/pull/24) nine micro-optimizations · [#25](https://github.com/kolemannix/ffc.h/pull/25) AArch64 shift-add and 2x unroll · [#26](https://github.com/kolemannix/ffc.h/pull/26) float slow-path value-kind fix |
| [redis/hiredis](https://github.com/redis/hiredis) | **1** | [#1328](https://github.com/redis/hiredis/pull/1328) ffc as the RESP3 double parser |

**10 merged**: 9 written in this workspace, plus fast_float #387. Closed without merging:
fast_float #386 (superseded by #387) and ffc.h
[#31](https://github.com/kolemannix/ffc.h/pull/31). fast_float
[#384](https://github.com/fastfloat/fast_float/issues/384) is an issue, not a pull request.

hiredis #1328: with the same copy and NUL-termination on both paths, the double parse is about
4x faster than glibc `strtod` (x86 +306% to +344%, ARM +251% to +411%;
[experiments/HIREDIS-FFC.md](experiments/HIREDIS-FFC.md)). Earlier figures of 7x to 10x in that
file are from a prototype that skipped the copy and are not the merged change.

---

## Measured results

All of these were measured by the maintainers on dedicated bare-metal servers, with the
commands in this repository. They are not comparable with a laptop or with each other across
machines. The full history, with every round, is in [experiments/RACE.md](experiments/RACE.md).

### Most recent: x86, 2026-07-03, at the current pins

ffc `ff899f5`, fast_float `46b2fba`; GCC, pinned core, median of 7 interleaved runs, MB/s.
The two columns come from different binaries of the same session: the fast_float number is
from the binary built with EXP-062 and EXP-063, the ffc number from the binary built without
them (ffc is identical in both).

| Machine | Dataset | ffc | fast_float | Leader |
|---|---|---:|---:|---|
| Ice Lake | random | 1290.8 | 1398.1 | fast_float +8.3% |
| Ice Lake | canada | 1123.4 | 1140.7 | fast_float +1.5% |
| Ice Lake | mesh | 1023.6 | 917.1 | ffc +11.6% |
| Granite Rapids | random | 2146.0 | 2433.4 | fast_float +13.4% |
| Granite Rapids | canada | 1862.3 | 1955.9 | fast_float +5.0% |
| Granite Rapids | mesh | 1547.5 | 1427.0 | ffc +8.4% |
| Cascade Lake | random | 1127.7 | 1392.3 | fast_float +23.5% |
| Cascade Lake | canada | 1064.5 | 1226.5 | fast_float +15.2% |
| Cascade Lake | mesh | 893.5 | 837.0 | ffc +6.8% |

Source: the table of that date in `experiments/RACE.md` (which also has the clang cells); raw
runs in `experiments/EXP-062/bench-results/*COMBO*`.
No ARM measurement exists at the current pins.

### Earlier: 2026-05-27, ffc after EXP-033/EXP-034, GCC 13

Before fast_float received this workspace's changes, so these gaps no longer hold.

| Machine | Dataset | ffc MB/s | fast_float MB/s | ffc vs fast_float |
|---|---|---:|---:|---|
| x86 Sapphire Rapids | random | 2018 | 2018 | 0% |
| x86 Sapphire Rapids | canada | 1676 | 1416 | +18% |
| x86 Sapphire Rapids | mesh | 1741 | 1134 | +54% |
| ARM Neoverse-V2 | random | 1927 | 1088 | +77% |
| ARM Neoverse-V2 | canada | 1737 | 889 | +95% |
| ARM Neoverse-V2 | mesh | 1726 | 501 | +244% |

Sources: `experiments/EXP-033/bench-results/20260527-160000-metal-x86-m7i.metal-24xl.txt` (the
file does not record the compiler or its flags) and
`experiments/EXP-034/bench-results/20260527-110759-variant-gcc-march-arm-m8g.metal-24xl.txt`.

---

## Experiments

[experiments/EXPERIMENTS.md](experiments/EXPERIMENTS.md) is the log, newest entry first.
[experiments/SUMMARY.md](experiments/SUMMARY.md) has one row per numbered experiment.

| Status | Count |
|--------|------:|
| Accepted | 19 |
| Rejected | 43 |
| Parked | 2 |
| Total (EXP-001 to EXP-064) | 64 |

All 64 predate the loop in `AGENTS.md`. Of the 19 accepted, one (EXP-059) has retained profile
files and a top-down capture; the others were accepted on timing, most with the benchmark's own
instruction and cycle counts and no retained profile. `experiments/SUMMARY.md` says which is
which. Some headline numbers in older entries were later corrected in place (EXP-050, EXP-001);
the corrections are in the entries.

---

## Layout

```
AGENTS.md                       The rules, including the optimization loop
.claude/CLAUDE.md               Imports AGENTS.md for Claude Code
.claude/skills/<name>/SKILL.md  Skills: optimize, bench, profile, review-fastfloat
.agents/skills                  Symbolic link to .claude/skills, for Codex
.claude/program.md              Catalogue of techniques and known non-starters
.mcp.json, .codex/config.toml   The four MCP servers, for Claude Code and for Codex
ffc/                            Submodule, pinned. Edit src/*.h; `make -C ffc ffc.h` regenerates ffc.h
fast_float/                     Submodule, pinned. Edit include/fast_float/*.h
simple_fastfloat_benchmark/     Submodule: the benchmark harness, pinned to a public commit
  data/                         canada.txt, mesh.txt
patches/
  simple_fastfloat_benchmark-ffc.patch   The only change to the harness; applied and verified
                                by scripts/harness-prepare.sh, never edited
experiments/
  EXPERIMENTS.md                The log, newest first
  SUMMARY.md                    Status of each numbered experiment
  RACE.md                       Head-to-head history
  TEMPLATE.md                   Template for a new log entry
  <EXP>/population/             brief, proposals and votes of a population round
  <EXP>/bench-results/          Result files written by scripts/run-bench.sh
scripts/
  harness-prepare.sh            Patch the harness and verify its content hash (--check: verify only)
  build-bench.sh                Regenerate ffc.h and build the benchmark
  run-bench.sh                  Time the three datasets, write a result file
  bench-compare.py              A/A noise floor; baseline against candidate
  run-profile.sh                perf stat and perf record of the benchmark binary
  test-fast_float.sh            Correctness gate for a fast_float change
  mcp-serve.sh                  Starts the MCP servers at pinned versions
  pyroscope.py, topdown_shared.py   Clients for the two optional shared services
docs/                           PARTICIPANTS, MCP-SETUP, PERFORMANCE-MCP, TMA-REPORTING,
                                BASELINES, PYROSCOPE, TOPDOWN-SHARED
hiredis/, redis-clients/        Submodules and scripts of the downstream hiredis work
.workspace-memory/              Notes left by earlier maintainer sessions; background, not rules
```

---

## Quick start

```bash
git clone --recurse-submodules https://github.com/redis-performance/ffc-agent-workspace.git
cd ffc-agent-workspace

scripts/build-bench.sh          # patches and verifies the harness, then builds
make -C ffc test                # correctness gate, before any measurement
EXP=EXP-XY-01 scripts/run-bench.sh
```

Then follow [docs/PARTICIPANTS.md](docs/PARTICIPANTS.md) for the noise floor, the interleaved
comparison and what to do without `perf` access. [docs/BASELINES.md](docs/BASELINES.md) has
reference top-down runs to compare a capture against.

---

## Background

The single-agent form of the loop used for EXP-001 to EXP-064 (an unedited benchmark harness,
correctness before measurement, the repository history as the ledger, a catalogue of
techniques) follows AutoKernel: Jaber & Jaber,
[Autonomous GPU Kernel Optimization via Iterative Agent-Driven Search](https://arxiv.org/abs/2603.21331),
arXiv, 2026.

- Daniel Lemire, [Number Parsing at a Gigabyte per Second](https://arxiv.org/abs/2101.11408), SPE 51(8), 2021
- Noble Mushtak, Daniel Lemire, [Fast Number Parsing Without Fallback](https://arxiv.org/abs/2212.06644), SPE 53(7), 2023
- [fast_float](https://github.com/fastfloat/fast_float)
- [simple_fastfloat_benchmark](https://github.com/lemire/simple_fastfloat_benchmark)
