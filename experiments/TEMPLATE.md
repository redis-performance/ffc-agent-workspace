## EXP-NNN — YYYY-MM-DD — [target parser] short title — VERDICT

<!-- Copy this block to the top of the list in experiments/EXPERIMENTS.md (newest first).
     The loop, the accept rule and the verdicts are defined in AGENTS.md, "The optimization loop".
     Write "unavailable" or "not run" with the reason where something was not done. Never leave
     a number you did not measure. -->

**Verdict**: ACCEPT / REJECT / PARK / no agreement
**Target**: ffc | fast_float, and the row (dataset) the hypothesis is about
**Hypothesis**: one falsifiable sentence
**Files changed**: path and function
**Machine**: generic label, CPU model, architecture, compiler and version, pinned core, load
(`uptime`), frequency governor, `perf_event_paranoid`
**Commits**: workspace, ffc, fast_float, harness
**Agent**: tool, model and version of the coordinator and of the population

### Population round

| | |
|---|---|
| Members | N = 3, how they were started |
| Records | `experiments/EXP-NNN/population/` (`brief.md`, `proposal-<n>.md`, `votes.md`) |
| Vote | rank sum per proposal (lowest wins); blocking objections |
| Agreed | yes, proposal n / no, after k revision rounds |

### Correctness gate

The commands run and their result (pass / fail, with the failing output).

### Benchmark

A/A noise floor (same binary, k runs, `scripts/bench-compare.py --aa`):

| Dataset | Row | Median MB/s | Noise floor % |
|---------|-----|------------:|--------------:|
| random | ffc | | |
| random | fastfloat | | |
| canada | ffc | | |
| canada | fastfloat | | |
| mesh | ffc | | |
| mesh | fastfloat | | |

Baseline against candidate, interleaved, k runs each (`scripts/bench-compare.py --baseline … --candidate …`):

| Dataset | Row | Baseline MB/s | Candidate MB/s | Change % | Noise floor % | Outside the floor |
|---------|-----|--------------:|---------------:|---------:|--------------:|-------------------|
| random | ffc | | | | | |
| random | fastfloat | | | | | |
| canada | ffc | | | | | |
| canada | fastfloat | | | | | |
| mesh | ffc | | | | | |
| mesh | fastfloat | | | | | |

Say which parser is the target and which the control.

Result files: `experiments/EXP-NNN/bench-results/`

**Improvement (step 7)**: yes / no, and which clause decided it.

### Second verification

Sampling profile of the two timed binaries (share of the target parser's symbols, baseline and
candidate), or: `Profile: unavailable. <reason>. Needed: <what>.`

TMA classification, baseline and candidate separately, in the format of
`docs/TMA-REPORTING.md`, or the tree with every category `unavailable` and the reason.

**Confirmed (step 9)**: yes / no / not attempted, and why.

### cpu-perf consultation

Calls made (`library_status`, `ask`, …), source and version, what was learned, limits
(`docs/PERFORMANCE-MCP.md`). If the server was unavailable: the attempt and the blocker.

### Decision

The verdict, the reason in one or two sentences, what was reverted or committed, and the paths
that were considered and rejected.

### Lessons

What this round showed that applies to later ones. A permanent dead end also goes into
"Known Non-Starters" in `.claude/program.md`.
