# Agent rules: ffc-agent-workspace

The rules for every agent session in this workspace, whichever tool runs it. Codex reads this
file directly; Claude Code reads it through the import in `.claude/CLAUDE.md`. There is no
second rule file: if another document disagrees with this one, this one is right and the other
is a bug.

## What this workspace is

Two float parsers are measured against each other and improved one experiment at a time:

- `ffc`: a C99 single-header port of fast_float (submodule `ffc/`, edit `ffc/src/*.h`).
- `fast_float`: the C++ reference (submodule `fast_float/`, edit `fast_float/include/fast_float/*.h`).

One experiment changes exactly one of them; the other is the control. The benchmark harness
(`simple_fastfloat_benchmark/` plus `patches/simple_fastfloat_benchmark-ffc.patch`) is the
referee and is never edited.

What is measured is the parser's own row in the benchmark output (`ffc`, or the first
`fastfloat` row), per dataset. It is not the harness as a whole: the harness times strtod,
abseil, fast_float, ffc and others in turn, and ffc is about 3% of its parsing time. A profile
or a top-down breakdown of the whole process therefore barely moves when ffc alone changes.

| Path | Purpose |
|------|---------|
| `ffc/src/parse.h` | ffc parsing hot path |
| `ffc/src/ffc.h`, `common.h`, `digit_comparison.h`, `bigint.h`, `api.h` | ffc algorithm, helpers, slow path, public types |
| `ffc/ffc.h` | Generated amalgam. Never edit it; `make -C ffc ffc.h` regenerates it |
| `fast_float/include/fast_float/*.h` | fast_float source; the benchmark uses these headers directly |
| `simple_fastfloat_benchmark/benchmarks/benchmark.cpp` | Double benchmark, both parsers wired in. Never edit |
| `experiments/EXPERIMENTS.md` | The experiment log, newest entry first |
| `experiments/SUMMARY.md` | One row per numbered experiment, with its status |
| `experiments/RACE.md` | Head-to-head history between the two parsers |
| `.claude/program.md` | Catalogue of techniques and of things already known not to work |
| `docs/` | Machine setup, MCP servers, TMA and profile reporting, reference baselines |

### The submodule pins are fixed

The pins are part of the reference baselines and are not moved by an experiment.

- `ffc` is pinned at `ff899f5` (the fork `redis-performance/ffc.h`). The original repository,
  `kolemannix/ffc.h`, has merged since then: integer `from_chars` functions (#29), fixed
  formatting (#30), consolidated API force-inlining with opt-in float inlining (#32), and two
  releases.
- `fast_float` is pinned at `46b2fba` (the fork `redis-performance/fast_float`, version 8.2.7
  plus this workspace's EXP-062 and EXP-063). It does not track upstream. `fastfloat/fast_float`
  has since reached 9.0.0 and merged, among others: this workspace's #398 (the same two
  changes), a `FASTFLOAT_ROUNDS_TO_NEAREST` macro (#432), performance hints (#434), a single
  SWAR step for integers of up to 7 digits (#438), uninitialised bigint buffers (#440),
  hexadecimal floats (#441) and full-length decimal exponents (#442).

Everything in those two lists is **off-limits as a new experiment**: it already exists upstream.
Check the upstream history before proposing a change (the lists were checked on 2026-12-03).

## The optimization loop

This section is the only definition of the loop and of the accept rule. Other files point here.

1. **Idea.** A target path plus evidence that it matters (a profile, a top-down breakdown, or a
   baseline row). A person or an agent may bring it. One idea per round.
2. **Coordinator.** The agent session that runs the round. It writes the brief (target, baseline
   numbers, the measured A/A noise floor, constraints, what the experiment log already tried),
   starts the population, tallies the vote and runs the gates. The coordinator never writes a
   proposal and never votes.
3. **Population.** N independent proposer agents, N odd, default 3. Each gets only the brief
   and read access to the source, works without seeing the others, and returns exactly one proposal: hypothesis (one
   falsifiable sentence), the change, the expected effect and where, the risk, and how to prove
   it wrong. Subagents where the tool has them; separate non-interactive runs of the same agent
   otherwise.
4. **Vote.** Every population member ranks all proposals except its own, best first, and may
   raise one blocking objection (correctness or measurement validity) against any proposal.
   Aggregate by rank sum (lowest wins). With the default three members each proposal gets two
   ballots.
5. **Agree?** Yes when one proposal has the lowest rank sum outright and carries no blocking
   objection. Otherwise the proposals go back to the population with the ranks and objections
   for revision. At most two revision rounds; after that the round ends as "no agreement" and
   is logged.
6. **Benchmark.** The correctness gate first, then baseline and candidate interleaved in one
   session, judged against the A/A noise floor measured the same day on the same machine.
7. **Improvement?** Yes when the targeted row improves by at least 2% and by more than the noise
   floor, and no other row regresses by more than 1% beyond the noise floor. No: discard (revert
   the change), log REJECT, and the coordinator starts a new round.
8. **Second empirical verification.** Independent evidence that the mechanism is the one the
   hypothesis named: a sampling profile (the target symbol's share dropped) or a top-down
   breakdown (the predicted bucket moved), collected from the same binaries that were timed.
9. **Confirmed improvement?** Yes: ACCEPT (commit in the target repository, log it). No, the
   timing gain is unexplained or the mechanism is different: it goes back to the population
   with that evidence, once; if still unconfirmed, log PARK. Where hardware counters are
   unavailable the strongest verdict is PARK.
10. **Record.** Every round leaves `experiments/<EXP>/population/` with `brief.md`, one
    `proposal-<n>.md` per member, `votes.md` (each ballot, the aggregate, objections, revision
    rounds) and the verdict in the log entry. A round without these files did not happen.

The verdicts are ACCEPT, REJECT and PARK, exactly as defined in steps 7 and 9; "no agreement"
(step 5) ends a round without a verdict on any change. There are no other thresholds.

How this repository carries out each step:

| Step | Here |
|---|---|
| Rows | `random`, `canada` and `mesh`, each with an `ffc` row and a first `fastfloat` row. All three are always reported |
| Correctness gate, ffc | `make -C ffc ffc.h && make -C ffc test`, then `make -C ffc supplemental_tests` (after `make -C ffc fetch-supplemental-data`, once). `make -C ffc exhaustive` as well for a change to the digit or mantissa loop; it loads every core for a long time, so say so before starting it on a shared machine |
| Correctness gate, fast_float | `scripts/test-fast_float.sh`; `EXHAUSTIVE=1 scripts/test-fast_float.sh` for a change to the digit or mantissa loop |
| Build | `scripts/build-bench.sh` (`COMPILER=gcc` or `clang` for a specific toolchain) |
| A/A noise floor | The saved baseline binary timed at least 3 times with `BENCH_BIN=… TAG=aa<i> scripts/run-bench.sh`, then `scripts/bench-compare.py --aa …` |
| Interleaved benchmark | Baseline and candidate binaries alternated at least 3 times each, then `scripts/bench-compare.py --baseline … --candidate …` |
| Second verification | A sampling profile (`scripts/run-profile.sh`, or the `perf record` sequence in [docs/PARTICIPANTS.md](docs/PARTICIPANTS.md)) or a top-down breakdown ([docs/TMA-REPORTING.md](docs/TMA-REPORTING.md)). Read the target parser's symbols, not the process total |
| Discard | `git -C ffc checkout -- .` or `git -C fast_float checkout -- .` |
| Accept | `git -C <ffc or fast_float> commit`, in the submodule's own history. The workspace pin stays where it is; a maintainer moves it |
| Log | A new entry at the top of `experiments/EXPERIMENTS.md`, written from `experiments/TEMPLATE.md`; a row in `experiments/SUMMARY.md` for a maintainer experiment |

The exact command sequence, with times, is in [docs/PARTICIPANTS.md](docs/PARTICIPANTS.md)
("The loop, start to finish"). The coordinator's procedure is the `optimize` skill.

Never benchmark code that failed the gate. Never edit the harness or its patch.

### What the log shows about this loop

The loop above was written down on 2026-12-03. The experiments numbered EXP-001 to EXP-064 were
run before it, by one agent session at a time, under an earlier and looser rule (benchmark, then
a profile note). None of them has population records, most accepted ones have no retained
profile, and none has a TMA classification from topdown-profiler. `experiments/SUMMARY.md`
labels each accepted experiment with the evidence that was retained. They are history, not
examples of the loop. The first round run under this loop is `EXP-CX-01` (REJECT at step 7, on a
laptop without hardware counters); no round has yet reached steps 8 and 9.

## Before going upstream

Nothing is proposed to an upstream repository unless a maintainer of this workspace asks for it.
When one does, a `fast_float` change is first checked with the `review-fastfloat` skill, which
is a checklist of upstream's own continuous-integration gates and review habits. It is a
separate step after ACCEPT and is not part of the loop.

## Mandatory performance MCP use, every session

Every investigation or optimization session, whether run by Codex or Claude, must use the
`cpu-perf` MCP server from
[usamahz/cpu-performance-engineering](https://github.com/usamahz/cpu-performance-engineering).

At session start, discover the server's tools and check `library_status`; before proposing a
change or interpreting a measurement, call `ask` with the actual question and the measured
counters, assembly or compiler output. Record the calls, the source and version information,
the findings, the limits and the resulting decisions in the experiment record. Follow
[docs/PERFORMANCE-MCP.md](docs/PERFORMANCE-MCP.md). If the server is unavailable, record the
attempted connection and the concrete blocker, use the linked primary sources as a disclosed
fallback, and never claim a consultation that did not happen. Keep indexing and retrieval off
the machine while it is timing a benchmark.

Four servers are wired for both tools: `cpu-perf`, `topdown`, `pyroscope` and `topdown-shared`.
[docs/MCP-SETUP.md](docs/MCP-SETUP.md) says how they start and where topdown stores runs;
[docs/PYROSCOPE.md](docs/PYROSCOPE.md) and [docs/TOPDOWN-SHARED.md](docs/TOPDOWN-SHARED.md)
cover the two shared services, which are optional.

## Required TMA classification, every experiment

Every experiment report written from now on contains a **TMA classification** collected with
[topdown-profiler](https://github.com/redis-performance/topdown-profiler): Frontend_Bound,
Bad_Speculation, Backend_Bound and Retiring as measured shares of pipeline slots, plus the
measured child categories, baseline and candidate shown separately, with the raw captures, tool
revision, binary, CPU and collector scope, workload, run ids and collection quality. Follow
[docs/TMA-REPORTING.md](docs/TMA-REPORTING.md). Never substitute hotspot shares, IPC,
instruction counts, another machine's numbers or illustrative numbers. If the machine cannot
collect it, show all four categories as unavailable and state the blocker. TMA describes where
the pipeline slots went; it is one of the two forms of second verification (step 8) and never
replaces the timing gate (step 7). Reports written before this rule (2026-11-19) are not
rewritten and do not contain it.

## Machines

- The loop runs on any Linux machine with the tools below. A result is claimed for the machine
  it was measured on, with that machine's own A/A noise floor, and for no other.
- The numbers in `README.md` and `experiments/RACE.md` were measured by the maintainers on
  dedicated bare-metal servers that are not reachable from this repository. A maintainer's
  scored result comes from such a machine; a laptop result is never entered in those tables.
- On a workstation someone is using, keep to one pinned core. The exhaustive tests load every
  core.
- Without hardware-counter access (`kernel.perf_event_paranoid` above 2 and no root, most
  virtual machines and containers) there is no profile and no TMA, so the strongest verdict is
  PARK. [docs/PARTICIPANTS.md](docs/PARTICIPANTS.md) says what to record instead.

Requirements: `gcc` or `clang` for the benchmark, `clang` for the ffc tests, `make`,
CMake 3.15 or later, `python3` 3.10 or later, [uv](https://docs.astral.sh/uv/) for the MCP
servers, and Linux `perf` for profiles. No script requires `sudo`.

Secrets: none are needed to build, test or benchmark. The agent tool needs its own login. The
two shared services need credentials that are handed out separately and live in a private file
outside the repository ([docs/MCP-SETUP.md](docs/MCP-SETUP.md)).

## Rules

- Edit `ffc/src/*.h`, never `ffc/ffc.h`; regenerate with `make -C ffc ffc.h`, then rebuild with
  `scripts/build-bench.sh`.
- One experiment changes one parser. The other parser's row is the control and should not move.
- Run the benchmark as `EXP=<EXP> scripts/run-bench.sh` so the results land in
  `experiments/<EXP>/bench-results/`. Maintainers number experiments `EXP-001`, `EXP-002`, …;
  everyone else uses `EXP-<initials>-01` and never `EXP-000`.
- Keep the baseline binary and time it in the same session as the candidate. A comparison
  against a number from another session or another machine is not a result.
- Log every round, including rejections and rounds that ended without agreement.
- After a maintainer experiment, update the row in `experiments/SUMMARY.md` and the counts in
  `README.md` in the same commit.
- A technique that is a permanent dead end goes into "Known Non-Starters" in
  `.claude/program.md`.
- Endpoints, credentials, private addresses, host names and e-mail addresses never go into this
  repository, an experiment report or a log. `scripts/run-bench.sh` writes a generic
  `HOST_LABEL`, never the host name.
- Never force-push. Never rewrite the history of `main`.

## Skills

The same skills are available to both tools: `.claude/skills/<name>/SKILL.md` for Claude Code,
and `.agents/skills`, a relative symbolic link to that directory, for Codex.

| Skill | Use |
|---|---|
| `optimize` | The coordinator's procedure for one round of the loop |
| `bench` | Build, A/A noise floor, interleaved baseline and candidate |
| `profile` | The second verification: sampling profile or top-down breakdown, or how to record that it is unavailable |
| `review-fastfloat` | The check before a `fast_float` change is proposed upstream |

## Maintainer notes

`.workspace-memory/` holds notes the maintainers' earlier sessions left (the race set-up, the
upstream pull requests, the hiredis work). They are background, not rules, and parts are dated.
If you are not a maintainer, skip them.
