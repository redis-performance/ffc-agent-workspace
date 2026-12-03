# Working here without the fleet

For anyone running an experiment in this workspace who is not a maintainer: an exercise
participant, a new team member, an outside contributor. It says what you need, what to do when a
shared service is not available to you, and which maintainer rules do not apply to you.
[AGENTS.md](../AGENTS.md) still holds for everything else.

## Get the code

```bash
git clone --recurse-submodules https://github.com/redis-performance/ffc-agent-workspace.git
```

No GitHub account or SSH key is needed, and every submodule is public. If you cloned without
`--recurse-submodules`, run `git submodule update --init --recursive`.

The benchmark harness (`simple_fastfloat_benchmark`) is pinned to a public upstream commit. The
lines that wire ffc into it are in `patches/simple_fastfloat_benchmark-ffc.patch`;
`scripts/build-bench.sh` applies the patch and checks that the harness then matches one known
content hash, and `scripts/run-bench.sh` refuses to time a harness that does not. So
`git -C simple_fastfloat_benchmark status` shows three modified files after a build: that is the
patch, not an edit of yours. If the check fails, the harness was changed; restore it with the
commands the error prints. Never edit the harness or the patch.

Work in your own fork or a private copy; the submodule remotes are not yours to push to. Nothing
is opened upstream unless a maintainer asks for it.

## What you need

- `gcc` or `clang` for the benchmark, `clang` for the ffc tests (their Makefile calls it by
  name), `make`, CMake 3.15 or later, `python3`, and [uv](https://docs.astral.sh/uv/) for the MCP
  servers ([MCP-SETUP.md](MCP-SETUP.md)). The first build downloads the benchmark's dependencies,
  so it needs network access.
- No script needs `sudo`. `scripts/run-bench.sh` uses it only when it asks for no password
  (`USE_SUDO=0` turns that off), and `scripts/run-profile.sh` stops with the reason when `perf`
  is not allowed.
- Linux `perf` with counter access for profiles and TMA:
  `sudo sysctl kernel.perf_event_paranoid=1` (or lower). This is a system setting; without root
  you cannot capture, and the sections below say how to record that.
- Hardware counters. Most cloud VMs, containers and laptops under a hypervisor do not expose
  them. Apple silicon has its own path in topdown-profiler and is not comparable with Linux TMA.

## Which rules change for you

| Maintainer rule | For you |
|---|---|
| Scored results come from the maintainers' dedicated bare-metal machines (AGENTS.md, "Machines") | Run on the machine you have. State the CPU model, the core you pinned to, and what else was running. The result is yours for that machine, judged against its own measured noise floor (an A/A run of the same binary). |
| `.workspace-memory/` holds maintainer notes | Skip them. Read AGENTS.md, the experiment log and the experiment template. |
| Maintainers number experiments `EXP-NNN` and update `SUMMARY.md` and the README counts | Use `EXP-<initials>-01` and leave those files alone. |

Name the agent you used and its version in the report.

Everything about method stays, and it is defined in AGENTS.md, "The optimization loop": the
population and its vote, a correctness gate before any measurement, the benchmark harness left
unedited, interleaved runs against a measured noise floor, the accept rule, the second
verification, negative results recorded. This page gives the commands for the measuring steps.

## The loop, start to finish

The steps and the verdicts are those of AGENTS.md; the `optimize` skill is the coordinator's
procedure for the population and the vote. The commands below are steps 6 to 8 on one machine.

Times are processor time measured on a laptop; the first build is a minute or two on an idle
machine and much longer on a busy one. Take `EXP-<your initials>-01` as the experiment name
(see [What to hand in](#what-to-hand-in)); without `EXP=` the results land in a shared
`experiments/EXP-000/`.

```bash
export EXP=EXP-XY-01 PIN_CPU=3            # your initials; PIN_CPU: see the next section

scripts/build-bench.sh                    # ~90 s the first time; patches and verifies the harness
make -C ffc test                          # ~10 s; correctness gate, stage 1. Silent on success:
                                          #   it ends with ./out/test_int_runner and exit code 0
make -C ffc fetch-supplemental-data       # once; clones the reference corpus
make -C ffc supplemental_tests            # ~15 s; stage 2. `make -C ffc exhaustive` is stage 3,
                                          #   for a change to the digit loop
TAG=first scripts/run-bench.sh            # ~20 s; each dataset prints its rows when it finishes

# Keep the baseline binary, so baseline and candidate runs can alternate later.
mkdir -p simple_fastfloat_benchmark/build/saved
cp simple_fastfloat_benchmark/build/benchmarks/benchmark simple_fastfloat_benchmark/build/saved/benchmark-baseline
```

For a change to `fast_float/` the gate is `scripts/test-fast_float.sh` instead.

**Noise floor (A/A).** Time the same binary at least three times and let the script work out the
floor: per dataset, (highest - lowest) / median of the MB/s, in percent.

```bash
B=$PWD/simple_fastfloat_benchmark/build/saved
for i in 1 2 3; do BENCH_BIN=$B/benchmark-baseline TAG=aa$i scripts/run-bench.sh; done
scripts/bench-compare.py --aa experiments/$EXP/bench-results/*-aa?.txt
```

**One experiment.** Write the hypothesis as one sentence that a number can refute. Change one
thing in `ffc/src/*.h`, then gate, build, and time baseline and candidate alternately:

```bash
make -C ffc ffc.h && make -C ffc test && make -C ffc supplemental_tests    # gate first, always
scripts/build-bench.sh
cp simple_fastfloat_benchmark/build/benchmarks/benchmark $B/benchmark-candidate
for i in 1 2 3; do
  BENCH_BIN=$B/benchmark-baseline  TAG=baseline$i  scripts/run-bench.sh
  BENCH_BIN=$B/benchmark-candidate TAG=candidate$i scripts/run-bench.sh
done
scripts/bench-compare.py --baseline experiments/$EXP/bench-results/*-baseline?.txt \
                         --candidate experiments/$EXP/bench-results/*-candidate?.txt
```

The `ffc` row is the result when you changed ffc; the first `fastfloat` row is the control and
should not move. Apply step 7 of the loop in AGENTS.md. A change inside the noise floor is "not
distinguishable" and so not an improvement: log REJECT and revert with
`git -C ffc checkout -- .`. That is a complete result. Then profile, classify, and write the record; the sections below say how, and
what to write when the machine does not allow it.

What to measure: the `ffc` row of each dataset (or the first `fastfloat` row, for a fast_float
change). The harness as a whole is the wrong yardstick; it spends about 3% of its parsing time in
ffc, the rest in the other parsers it times.

Each result file records the binary's hash, the tag and the pinned core. If two builds give
binaries whose code is identical, the change did not reach the compiler's output, and no timing
is needed to reject it:

```bash
for b in baseline candidate; do objcopy -O binary --only-section=.text $B/benchmark-$b $B/$b.text; done
cmp $B/baseline.text $B/candidate.text && echo "identical code"
```

## A laptop, a hybrid CPU, an x86 machine

- **Pin to one core** and say which. `PIN_CPU` defaults to 3. On a CPU with performance and
  efficiency cores, pin to a performance core: `cat /sys/devices/cpu_core/cpus` lists them
  (the file does not exist on a CPU with one kind of core), and
  `cat /sys/devices/system/cpu/cpu<N>/topology/thread_siblings_list` shows the hyperthread that
  shares it. A range (`PIN_CPU=2-3`) lets the process move inside the range.
- **Say what else was running**: `uptime` before and after, the frequency governor
  (`cat /sys/devices/system/cpu/cpu<N>/cpufreq/scaling_governor`), mains or battery. Do not
  change system settings for the exercise; report them.
- **Read the `+/-` column.** Each MB/s is the best of the benchmark's repetitions, and `+/-` is
  how far the average was from that best. Tens of percent means the core was shared while the
  benchmark ran; the A/A floor will be wide, and only a large change can be claimed.
- **Alternate** baseline and candidate, as above. A machine that gets quieter or hotter during
  the session otherwise shows up as a difference between the two.
- **Compare only with your own baseline.** The numbers in the README and the experiment log come
  from bare-metal servers, most of the recent ones ARM. A laptop number is not comparable with
  them in either direction, and an ARM result does not predict an x86 one: several logged
  experiments won on one and lost on the other. State the architecture, CPU model and compiler,
  and claim the result for that machine only.
- Without counter access the benchmark prints MB/s and Mfloat/s but no instructions or cycles
  per float. That is expected.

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

### If you cannot profile

`perf record` fails with "Access to performance monitoring and observability operations is
limited" when `kernel.perf_event_paranoid` is above 2 (`cat /proc/sys/kernel/perf_event_paranoid`),
and `scripts/run-profile.sh` stops with exit code 3. With root, lower the setting as above. Without
root, do not work around it. In the experiment record:

- keep the refused command and its output as a file in the experiment folder;
- write, under the profile step: `Profile: unavailable. perf_event_paranoid=<value> and no root on
  this machine. Needed: perf record of <binary> <args> pinned to one core, baseline and candidate.`;
- give the evidence you do have and label it as what it is: the timing table with its noise
  floor, and a static comparison of the two binaries (the `cmp` above, or `objdump -d` of the
  changed function). Static evidence is not a profile and is never reported as hot-symbol shares;
- carry the TMA tree with every category `unavailable`, as in the next section.

Without the second verification the verdict is REJECT or PARK (AGENTS.md, step 9). ACCEPT needs
it.

The shared Pyroscope server ([PYROSCOPE.md](PYROSCOPE.md)) is optional. Without access, skip the
push and write "not pushed: no server access" in the report. Ask whoever gave you the task if you
are meant to have access.

## TMA

Every report needs the classification in [TMA-REPORTING.md](TMA-REPORTING.md).

One run of the benchmark lasts 1 to 4 seconds, shorter than a collection window, so "start the
benchmark, then collect" does not work, and neither does a plain `while` loop around it: topdown
probes for per-process counts for 1.6 s, sees no child process start, falls back to system-wide
counting and exits with an error. Use the loop script and the start sequence in
[BASELINES.md](BASELINES.md) ("Collect the same way"); it re-runs the harness under a process the
collector can follow. The collection itself is:

```bash
uvx --from topdown-profiler==0.3.3 topdown collect --process ffcloop --level 1 --duration 20s \
  --db experiments/<EXP>/tma.db --label experiment=<EXP> --label variant=baseline --label row=<dataset> \
  --label git=<ffc short sha> --label node=<generic name> --label platform=<generic arch>
uvx --from topdown-profiler==0.3.3 topdown query --run-id <run id> --db experiments/<EXP>/tma.db
```

- **Always pass `--label node=` and `--label platform=`** with neutral names (`laptop`,
  `x86_64-meteorlake`). Without them topdown writes the machine's host name into the run, and a
  pushed run is visible to everyone who can read the shared server.
- **Check the run before you trust or push it.** Every interval must have all four level-1 shares,
  and they must sum to about 100. When someone else on the machine is using the counters (another
  `perf stat --topdown -a`, for one), perf drops columns and topdown files the remaining value
  under the wrong category; `topdown query` shows only averages and hides it. Export the run and
  look: `uvx --from topdown-profiler==0.3.3 topdown export --run-id <run id> --db
  experiments/<EXP>/tma.db -o run.json`, then every `timestamp` in `samples` must carry all four
  metric names. Discard a run that fails; do not push it.
- **Know what the shares describe.** They are of the whole harness process, which times strtod,
  abseil, fast_float, ffc and others in turn. ffc is about 3% of the harness's parsing time on
  each dataset, so a change to ffc alone barely moves them. Take ffc's own result from the `ffc`
  row the benchmark prints; use TMA to describe the workload and to check your capture against
  the reference, and say so in the report. The same holds for a sampling profile of the harness:
  read the ffc symbols' share, not the total.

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

## The shared topdown server

Optional. A server that holds TMA runs pushed from many machines, so yours can be listed and
compared next to the maintainers' reference runs. The organiser hands out the credentials; put
them in the private file described in [TOPDOWN-SHARED.md](TOPDOWN-SHARED.md), never in the
repository, a report or a log. Without them, keep the run local and write "not pushed: no server
access".

```bash
scripts/topdown_shared.py status                                       # configured? reachable? which user
scripts/topdown_shared.py push RUN_ID --db experiments/<EXP>/tma.db    # a run collected on this machine
scripts/topdown_shared.py call list_profiling_runs '{"last_hours":168}'
```

- The list and query tools look back **24 hours by default, counted from the run's start time**.
  A run collected earlier, such as a baseline, is not shown unless you pass `last_hours`, as in
  `'{"last_hours":168}'` for a week. An empty list usually means the window is too short.
- The list returns at most the 20 most recent matches, from every tenant and workspace together.
  Filter by label as well: `'{"last_hours":168,"labels":{"tenant":"ffc","experiment":"EXP-XY-01","row":"canada"}}'`.
- Reference TMA baselines for this workspace are described in [BASELINES.md](BASELINES.md). They
  carry the label `experiment=baseline-2026-12-02`. They were taken on other machines: use them
  to see what a complete classification looks like, not as the baseline of your experiment.
- Everyone reads everyone's runs. Label yours when you collect them
  (`--label experiment=EXP-<initials>-01 --label variant=baseline --label row=<dataset>`, with the
  neutral `node` and `platform` labels from the TMA section), and select by run id, not by "the
  latest run with these labels".
- You can push only what you collected. With no counter access there is nothing to push; reading
  still works.

## What to hand in

Three things, in your fork or private copy:

- **An entry in `experiments/EXPERIMENTS.md`**, added at the top of the list (newest first) and
  written from [`experiments/TEMPLATE.md`](../experiments/TEMPLATE.md), as the maintainers'
  entries are. It carries the hypothesis, the exact commands, the machine, the baseline, the run
  count, the A/A noise floor, the result table, the profile and TMA (or `unavailable` with the
  reason), the cpu-perf consultation ([PERFORMANCE-MCP.md](PERFORMANCE-MCP.md)), the decision and
  the paths you rejected. This entry is the verdict in the experiment log.
- **The population records** in `experiments/EXP-<your initials>-01/population/`: `brief.md`,
  one `proposal-<n>.md` per member and `votes.md` (AGENTS.md, step 10).
- **The rest of the folder `experiments/EXP-<your initials>-01/`** with the evidence the entry links to:
  `bench-results/` as written by `scripts/run-bench.sh`, the `scripts/bench-compare.py` output,
  and any raw or refused profile output.

The maintainers number their experiments `EXP-001`, `EXP-002`, and so on; never take a number
from that series, and never reuse `EXP-000`. `EXP-<your initials>-01` cannot collide with it. If
someone else in your group has the same initials, add a letter or use your handle. Do not edit
`experiments/SUMMARY.md`, `experiments/RACE.md` or the counts in the README: those track the
maintainers' series. Binaries and `perf.data` files stay out of the commit.
