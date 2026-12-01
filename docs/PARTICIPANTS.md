# Working here without the fleet

For anyone running an experiment in this workspace who is not a maintainer: an exercise
participant, a new team member, an outside contributor. It says what you need, what to do when a
shared service is not available to you, and which maintainer rules do not apply to you.
[AGENTS.md](../AGENTS.md) still holds for everything else.

## Get the code

```bash
git clone --recurse-submodules https://github.com/redis-performance/ffc-agent-workspace.git
```

No GitHub account or SSH key is needed. Known gap: the `simple_fastfloat_benchmark` submodule is
pinned to a commit that is not on its public remote yet, so its checkout fails; until that is
published, clone without `--recurse-submodules` and run `git submodule update --init` for the
other submodules by path. Work in your own fork or a private copy; the submodule
remotes are not yours to push to. Nothing is opened upstream unless a maintainer asks for it.

## What you need

- A C toolchain and CMake, as in AGENTS.md, and [uv](https://docs.astral.sh/uv/) for the MCP
  servers ([MCP-SETUP.md](MCP-SETUP.md)).
- Linux `perf` with counter access for profiles and TMA:
  `sudo sysctl kernel.perf_event_paranoid=1` (or lower). This is a system setting; without root
  you cannot capture, and the sections below say how to record that.
- Hardware counters. Most cloud VMs, containers and laptops under a hypervisor do not expose
  them. Apple silicon has its own path in topdown-profiler and is not comparable with Linux TMA.

## Which rules change for you

| Maintainer rule | For you |
|---|---|
| Benchmarks run on the benchmark fleet, never a workstation | Run on the machine you have. State the CPU model, the core you pinned to, and what else was running. A result from an untuned machine can support a decision only with its own measured noise floor (an A/A run of the same binary). |
| Read the `.workspace-memory` and handoff files at session start | Skip them. They are maintainer state. Read AGENTS.md, the experiment log and the experiment template. |
| A minimum model for every agent | Use the agent you have, and name it and its version in the report. |
| Token ledger in each experiment record | Fill it if your agent reports usage; otherwise write "not recorded". |

Everything about method stays: a correctness gate before any measurement, the benchmark harness
left unedited, repeated and interleaved runs, variance reported, negative results recorded.

## Profile

After the timed runs, from the same binary, pinned to a core:

```bash
perf record -e cycles:u -F 999 --call-graph dwarf,16384 -o run.data -- taskset -c <cpu> <binary> <args>
perf script -i run.data > run.script
scripts/pyroscope.py --json push run.script --perf-script --sample-rate 999 --dry-run   # threads and sample counts
scripts/pyroscope.py fold run.script > run.folded
scripts/pyroscope.py top-file run.folded          # self and total share per function, and unrooted_pct
scripts/pyroscope.py diff-file baseline.folded candidate.folded
```

None of this needs a server. If `unrooted_pct` is high, the stacks were cut short: build with
`-fno-omit-frame-pointer` and capture with `--call-graph fp`, and say so in the report.

The shared Pyroscope server ([PYROSCOPE.md](PYROSCOPE.md)) is optional. Without access, skip the
push and write "not pushed: no server access" in the report. Ask whoever gave you the task if you
are meant to have access.

## TMA

Every report needs the classification in [TMA-REPORTING.md](TMA-REPORTING.md). Start the
benchmark pinned to a core, then, while it runs:

```bash
uvx --from topdown-profiler==0.3.2 topdown collect --process <binary name> --level 1 --duration 10s \
  --db experiments/<EXP>/tma.db --label experiment=<EXP> --label variant=baseline
uvx --from topdown-profiler==0.3.2 topdown query --run-id <run id> --db experiments/<EXP>/tma.db
```

The `topdown` MCP server offers the same as `collect_topdown`, `list_profiling_runs` and
`query_bottlenecks`. ARM Linux reports level 1 only.

If the collection says "No samples collected" on an ARM host, take the level-1 shares from perf
directly and keep the raw output:

```bash
perf stat --topdown -I1000 -x, -p <pid> 2> experiments/<EXP>/tma-raw.csv   # stop it with Ctrl-C
```

If you cannot collect at all, the report still carries the tree, with every category
`unavailable` and the reason:

```text
Pipeline Slots (100%) — <architecture / workload / baseline>
├── Frontend_Bound      unavailable
├── Bad_Speculation     unavailable
├── Backend_Bound       unavailable
└── Retiring            unavailable
Reason: perf_event_paranoid=4 and no root on this machine. Needed: a level-1 collection of
<binary> pinned to one core, baseline and candidate.
```

## What to hand in

One experiment folder under `experiments/`, written from the experiment template, with the exact
commands, the baseline, the run count, the variance, the result, the decision and the paths you
rejected. Use an identifier that cannot collide with the maintainers' numbering, such as
`EXP-<your initials>-01`, and do not edit the summary counts in the README.
