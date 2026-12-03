---
name: profile
description: Collect the second empirical verification for an experiment in this workspace - a sampling profile or a top-down (TMA) breakdown of the baseline and candidate benchmark binaries - or record correctly that the machine does not allow it. Use after a timing improvement, or when asked where the benchmark spends its time.
---

# profile: the second verification

`AGENTS.md` ("The optimization loop", steps 8 and 9) says what this evidence must show. It is
collected from the same two binaries that were timed, each pinned to one core.

First check that the machine allows it:

```bash
cat /proc/sys/kernel/perf_event_paranoid      # above 2 without root: no capture
scripts/run-profile.sh                        # stops with exit code 3 and the reason when perf is refused
```

Do not change the setting and do not work around a refusal. With no counter access, keep the
refused command and its output as a file in the experiment folder, write the profile and the
TMA tree as `unavailable` with the reason (the exact text is in `docs/PARTICIPANTS.md`, "If you
cannot profile" and "TMA"), and the verdict is PARK at most.

Sampling profile, per binary (`B` as in the `bench` skill; the benchmark takes `-f <file>`):

```bash
perf record -e cycles:u -F 999 --call-graph dwarf,16384 -o base.data -- \
  taskset -c $PIN_CPU $B/benchmark-baseline -f simple_fastfloat_benchmark/data/canada.txt
perf script -i base.data > base.script
scripts/pyroscope.py fold base.script > base.folded
scripts/pyroscope.py top-file base.folded              # self and total share per function
scripts/pyroscope.py diff-file base.folded cand.folded # after the same for the candidate
```

None of this needs a server. Pushing to the shared Pyroscope server is optional
(`docs/PYROSCOPE.md`).

Top-down breakdown: the loop script and the collection command are in `docs/BASELINES.md`
("Collect the same way") and `docs/PARTICIPANTS.md` ("TMA"); the report format is in
`docs/TMA-REPORTING.md`.

Reading it:

- The harness times several parsers in turn; ffc is about 3% of its parsing time. Read the
  share of the target parser's symbols, not the process total. With the release build the ffc
  hot path is inlined into `findmax_ffc`, and fast_float's into `findmax_fastfloat`.
- The verification passes when the share of the symbol the hypothesis named dropped, or the
  top-down bucket it predicted moved, by more than the difference between two captures of the
  same binary.
- Static evidence (`objdump -d`, a `cmp` of the two `.text` sections) is not a profile and is
  never reported as one.
