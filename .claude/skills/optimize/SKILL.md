---
name: optimize
description: Coordinate one round of the optimization loop defined in AGENTS.md for ffc or fast_float - write the brief, run a population of independent proposers, tally their vote, run the correctness gate, the A/A noise floor and the interleaved benchmark, attempt the second verification, and record the round. Use when asked to run an optimization round or experiment in this workspace.
---

# optimize: one round, as the coordinator

The loop, the accept rule and the verdicts are defined in `AGENTS.md`, section "The optimization
loop". This skill is the procedure for carrying it out here. If the two ever differ, `AGENTS.md`
is right.

You are the coordinator. You never write a proposal and you never vote.

## 0. Before the round

- Pick the experiment name: `EXP-<initials>-NN` (maintainers: the next `EXP-NNN`). Never
  `EXP-000`. `export EXP=<name>` and `mkdir -p experiments/$EXP/population`.
- Use the `cpu-perf` MCP server as `AGENTS.md` requires (`library_status`, then `ask` with the
  real question) and note the calls for the record. If it is unavailable, record the failure.
- In an unattended run (`codex exec`) the MCP tools that only read are available; the ones that
  collect or push (`collect_topdown`, `import_topdown_run`) are refused. Use the command-line
  clients for those (`docs/MCP-SETUP.md`).
- Record the machine: CPU model, architecture, compiler version, the pinned core, `uptime`,
  the frequency governor, and `cat /proc/sys/kernel/perf_event_paranoid`.

## 1. Baseline and noise floor

```bash
export PIN_CPU=3 HOST_LABEL=<generic name, never the host name>
scripts/build-bench.sh
make -C ffc test                                   # silent on success, exit code 0
B=$PWD/simple_fastfloat_benchmark/build/saved; mkdir -p $B
cp simple_fastfloat_benchmark/build/benchmarks/benchmark $B/benchmark-baseline
for i in 1 2 3; do BENCH_BIN=$B/benchmark-baseline TAG=aa$i scripts/run-bench.sh; done
scripts/bench-compare.py --aa experiments/$EXP/bench-results/*-aa?.txt
```

The floor is per dataset and per parser row. Keep the output in
`experiments/$EXP/bench-results/aa.txt`.

## 2. Brief

Write `experiments/$EXP/population/brief.md`: the idea and the evidence that it matters, the
target parser and row, the baseline numbers and the noise floor from step 1, the constraints
(one parser, sources only, harness untouched, the pinned commits, what upstream already merged
and is off-limits), and what `experiments/EXPERIMENTS.md`, `experiments/SUMMARY.md` and the
"Known Non-Starters" in `.claude/program.md` already tried on this path. State the required
shape of a proposal: hypothesis (one falsifiable sentence), the change, the expected effect and
where, the risk, how to prove it wrong.

## 3. Population

Start N proposers, N odd, default 3. Each gets only the brief and read access to the source,
and none sees another's output. Use subagents where the tool has them. Otherwise start separate
non-interactive runs of the same agent, each told to read only the brief and the sources and to
write only its own file, for example with Codex:

```bash
codex exec --sandbox workspace-write "You are proposer <n> in a population round. Read \
experiments/$EXP/population/brief.md and the source files it names. Do not read any other file \
under experiments/$EXP/population/. Write exactly one proposal to \
experiments/$EXP/population/proposal-<n>.md with the five headings the brief requires. Change \
no other file."
```

Save each as `proposal-<n>.md`, unedited.

## 4. Vote

Give every member all proposals except its own and ask for a ballot: a ranking, best first, and
at most one blocking objection (correctness or measurement validity) against any proposal.
Record every ballot verbatim in `votes.md`. Aggregate by rank sum, lowest wins. With the
default three members each proposal gets two ballots.

Agreed when one proposal has the lowest rank sum outright and no blocking objection. If not,
return the proposals to their authors with the ranks and objections, collect revisions
(`proposal-<n>-r1.md`), and vote again. At most two revision rounds. Then the round ends as
"no agreement": log it and stop.

## 5. Gate, then benchmark

Apply the agreed change to the target's sources only.

```bash
make -C ffc fetch-supplemental-data                                         # once: clones the reference corpus
make -C ffc ffc.h && make -C ffc test && make -C ffc supplemental_tests     # ffc
scripts/test-fast_float.sh                                                  # fast_float
scripts/build-bench.sh
cp simple_fastfloat_benchmark/build/benchmarks/benchmark $B/benchmark-candidate
for i in 1 2 3; do
  BENCH_BIN=$B/benchmark-baseline  TAG=baseline$i  scripts/run-bench.sh
  BENCH_BIN=$B/benchmark-candidate TAG=candidate$i scripts/run-bench.sh
done
scripts/bench-compare.py --baseline experiments/$EXP/bench-results/*-baseline?.txt \
                         --candidate experiments/$EXP/bench-results/*-candidate?.txt
```

A failed gate ends the round: revert, log REJECT, do not benchmark. `make -C ffc exhaustive`
(or `EXHAUSTIVE=1 scripts/test-fast_float.sh`) is part of the gate for a change to the digit or
mantissa loop; it loads every core.

If the two binaries have identical code, the change did not reach the compiler's output and no
timing is needed to reject it:

```bash
for b in baseline candidate; do objcopy -O binary --only-section=.text $B/benchmark-$b $B/$b.text; done
cmp $B/baseline.text $B/candidate.text && echo "identical code"
```

Before building the candidate, keep the change: `git -C ffc diff > experiments/$EXP/change.diff`.

Apply step 7 of the loop to the comparison, using the A/A floor from step 1 for each row. The
`floor %` column that `bench-compare.py` prints in this mode is the spread of the interleaved
runs themselves, a second view of the noise, not the floor step 7 names. Not an improvement: revert and log REJECT. Revert
with `git -C ffc checkout -- .` (or `fast_float`). Where the tool's sandbox keeps `.git`
read-only (Codex, by default), that command is refused; use
`git -C ffc apply -R ../experiments/$EXP/change.diff && make -C ffc ffc.h` instead, and check
that `git -C ffc diff` is empty.

If something outside the experiment stops the round before timing (a build that cannot run, a
tool the sandbox refuses), the round has no verdict. Log it as "blocked" with the failure, keep
the population records, and resume from this step once the cause is fixed; the proposals and
the vote stand.

## 6. Second verification

Only for a change that passed step 7. Use the `profile` skill, on the two saved binaries. If the
evidence does not show the mechanism the hypothesis named, send it back to the population once
(same procedure as the vote), then PARK. If the machine has no counter access, keep the refused
command and its output in the experiment folder and the verdict is PARK at most.

## 7. Record

- `experiments/$EXP/population/`: `brief.md`, `proposal-<n>.md`, `votes.md`.
- `experiments/$EXP/bench-results/`: the result files and the two `bench-compare.py` outputs.
- A new entry at the top of `experiments/EXPERIMENTS.md`, written from
  `experiments/TEMPLATE.md`, with the verdict.
- Leave the target submodule clean after REJECT or PARK. After ACCEPT, commit in the submodule
  and do not move the workspace pin.
- Remove build trees you no longer need (`simple_fastfloat_benchmark/build`, `ffc/out`). If the
  tool refuses to delete, say so and leave it to the person running you.
