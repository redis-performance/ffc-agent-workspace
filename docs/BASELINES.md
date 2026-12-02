# Reference TMA baseline, 2026-12-02

9 top-down (TMA) runs of this workspace's unmodified benchmarks, taken on one reference machine and
stored on the shared topdown server ([TOPDOWN-SHARED.md](TOPDOWN-SHARED.md)) with the label
`experiment=baseline-2026-12-02`. They are there so that your own run has something to stand next to: collect
yours the same way, push it, and compare.

A TMA run says how the pipeline slots were spent. It is not a timing result and decides nothing
about speed; the timed benchmark protocol does that ([TMA-REPORTING.md](TMA-REPORTING.md)).

## What was measured

| | |
|---|---|
| Date | 2026-12-02 |
| Hardware class | Arm Neoverse-V2, bare metal, 96 cores, one thread per core, one NUMA node |
| System | Linux 6.14 (aarch64), glibc 2.39 |
| Compiler | gcc 13.3.0 |
| Collector | topdown-profiler 0.3.3, which runs `perf stat --topdown` (perf 6.17.9) on the process |
| Level | 1. On this CPU `perf stat --topdown` has no deeper level; `--level 2` and above return the same four shares |
| Workspace commit | `7d33163` |
| ffc commit | `ff899f5` |
| fast_float commit | `46b2fba` |
| Harness commit (`simple_fastfloat_benchmark`) | The tree of `228c224`. A fresh clone gets the same tree from the public commit `a28e2c4` plus `patches/simple_fastfloat_benchmark-ffc.patch`; `scripts/harness-prepare.sh` applies the patch and checks the tree hash |
| Build | `scripts/build-bench.sh` with the default toolchain: CMake `Release`, `-march=native -DFFC_ROUNDS_TO_NEAREST -O3 -DNDEBUG -std=gnu++17`, `ENABLE_FFC` on |
| Pinning | `taskset -c 90`; the core was idle before every run |
| Window | 20 one-second intervals (21 for `mesh`) over a loop that re-runs the harness binary; see below |
| Repetitions | 3 per row, each a new process |
| Machine state | Not dedicated. Another benchmark job ran on other cores; 1-minute load average 1.3 to 17.2 at the start of the runs. Counting was per process |

Every run carries these labels: `experiment=baseline-2026-12-02`, `variant=baseline`, `row=<row>`,
`git=<ffc short sha>`, `workspace_git`, `host=neoverse-v2-metal`, `rep=1|2|3`, `build=release-march-native-gcc`,
`compiler=gcc-13.3.0`, `pinned_cpu=90`. The server adds `tenant=ffc`.

## Rows

One row per dataset of `scripts/run-bench.sh`, all from `simple_fastfloat_benchmark/build/benchmarks/benchmark`:

- `random`: `benchmark` with no arguments: 100,000 generated floats in [0,1].
- `canada`: `benchmark -f simple_fastfloat_benchmark/data/canada.txt`.
- `mesh`: `benchmark -f simple_fastfloat_benchmark/data/mesh.txt`.

One run of that binary lasts 1 to 4 s, shorter than a counter window, so the baseline counts a loop
that runs it again and again (below). The shares are those of the whole harness process.

## Results

Percent of pipeline slots. Each run's value is the mean of its one-second intervals; the first line
of a table is the mean of the three runs and, in brackets, their lowest and highest. The identifiers
are the run ids on the shared server.

### `random`

| | Retiring | Frontend_Bound | Backend_Bound | Bad_Speculation |
|---|---|---|---|---|
| mean of 3 (range) | **54.9** (54.7 to 55.0) | **17.0** (16.7 to 17.2) | **12.6** (12.6 to 12.7) | **15.4** (15.4 to 15.5) |
| rep 1: `7c3545d9-5129-47d6-a814-c07e9e805863` | 55.0 | 17.1 | 12.7 | 15.4 |
| rep 2: `099e16b2-a961-404a-bce1-a6e1993d7c43` | 54.7 | 17.2 | 12.6 | 15.4 |
| rep 3: `4f49eb1e-5765-48eb-bc5f-ea9d1d9cb586` | 55.0 | 16.7 | 12.6 | 15.5 |

### `canada`

| | Retiring | Frontend_Bound | Backend_Bound | Bad_Speculation |
|---|---|---|---|---|
| mean of 3 (range) | **58.6** (58.5 to 58.6) | **16.9** (16.8 to 17.0) | **12.6** (12.6 to 12.6) | **11.8** (11.8 to 11.8) |
| rep 1: `829e7af8-a3a0-46f5-86bb-f9f8e5530946` | 58.6 | 16.8 | 12.6 | 11.8 |
| rep 2: `70435aa8-b882-44ba-8f5e-c3ae35a37e21` | 58.5 | 17.0 | 12.6 | 11.8 |
| rep 3: `a58a2f57-182d-44aa-b759-2b01f0c2a9b6` | 58.6 | 16.8 | 12.6 | 11.8 |

### `mesh`

| | Retiring | Frontend_Bound | Backend_Bound | Bad_Speculation |
|---|---|---|---|---|
| mean of 3 (range) | **71.6** (71.5 to 71.7) | **12.8** (12.7 to 12.9) | **10.6** (10.4 to 10.7) | **5.0** (5.0 to 5.0) |
| rep 1: `5ce62d69-d64a-4b40-aea4-bb517b8f2608` | 71.7 | 12.7 | 10.6 | 5.0 |
| rep 2: `772e0236-25b2-40c0-8e3e-c2f7df3afd9b` | 71.5 | 12.7 | 10.7 | 5.0 |
| rep 3: `9faf9319-ee21-4577-85b6-1bfddaa13834` | 71.7 | 12.9 | 10.4 | 5.0 |

The largest difference between repetitions of one row is 0.6 points (`random`, Frontend_Bound).
A difference between your run and the baseline that is no larger than the range in its row is not a finding.

- The split is of the whole harness process, every parser it times, not of ffc. One run of the harness times netlib, double-conversion, strtod, abseil, fast_float, ffc and the UTF-16 variants in turn, 100 passes each. From the harness's own MB/s on this machine, ffc is about 3% of the parsing time on each of the three datasets. A change to ffc alone moves these shares very little; use the rows to check that your harness build and capture look like the reference, and take ffc's own numbers from the `ffc` line the harness prints.
- One more run is on the server with `row=random`, `rep=1`: `529f2ac2-46cb-43f9-b6dd-c7d6ca7b4935`. It is superseded and not in the table. Its first interval was counted before the first harness run of the window had started, which moved Backend_Bound by 2.6 points. Runs cannot be removed from the server; use the ids in the tables.
- Each one-second interval lands on a different parser, so the intervals inside a run differ by 20 points and more. Only the mean over whole harness cycles means anything. Compare runs taken with the same loop and the same window length.

## Find the runs

The server lists by start time and defaults to the last 24 hours, so always pass `last_hours`
(8760 is one year):

```bash
scripts/topdown_shared.py call list_profiling_runs '{"last_hours": 8760, "labels": {"experiment": "baseline-2026-12-02", "tenant": "ffc"}}'
scripts/topdown_shared.py call list_profiling_runs '{"last_hours": 8760, "labels": {"experiment": "baseline-2026-12-02", "tenant": "ffc", "row": "random"}}'
scripts/topdown_shared.py call get_funnel '{"run_id": "7c3545d9-5129-47d6-a814-c07e9e805863", "level": 1}'
scripts/topdown_shared.py call query_bottlenecks '{"last_hours": 8760, "min_percentage": 0, "labels": {"experiment": "baseline-2026-12-02", "tenant": "ffc", "row": "random"}}'
```

The other workspaces' baselines carry the same `experiment` label; `tenant` keeps the list to this
one. The list shows ids, start times and process names, not labels, and at most the 20 most recent
matches: add `row` to narrow it, and take the row of a run id from the tables above.

## Compare your run

Collect with the same row, window and labels of your own (`experiment=<EXP>`, `row=<row>`), push it
(`scripts/topdown_shared.py push <run id> --db experiments/<EXP>/tma.db`), then compare by run id,
baseline first:

```bash
scripts/topdown_shared.py call compare_runs '{"run_id_a": "7c3545d9-5129-47d6-a814-c07e9e805863", "run_id_b": "<your pushed run id>"}'
scripts/topdown_shared.py call compare_funnel '{"run_id_a": "7c3545d9-5129-47d6-a814-c07e9e805863", "run_id_b": "<your pushed run id>", "label_a": "baseline-2026-12-02", "label_b": "<EXP>", "level": 1}'
```

Two baseline repetitions against each other show what "no difference" looks like:

```bash
scripts/topdown_shared.py call compare_runs '{"run_id_a": "7c3545d9-5129-47d6-a814-c07e9e805863", "run_id_b": "099e16b2-a961-404a-bce1-a6e1993d7c43"}'
```

`compare_by_labels` takes the latest run that matches each label set, which may be someone else's.
Use run ids when it matters.

## Collect the same way

`perf stat -p` counts a process and the children it forks after the counter attaches, and topdown
first probes for 1.6 s to see whether per-process counting returns anything. A plain `while` loop
around the harness fails that probe (no child is forked during it) and topdown falls back to
system-wide counting, which returns nothing here. The loop below forks a `sleep` twice a second,
which is enough for the probe and costs about 1 ms of CPU each time:

```bash
#!/bin/bash
# ffcloop.sh <random|canada|mesh>: run the unmodified harness again and again
W=simple_fastfloat_benchmark
case "$1" in random) A=();; *) A=(-f "$W/data/$1.txt");; esac
trap 'kill $b 2>/dev/null; exit' TERM INT
while :; do
  "$W/build/benchmarks/benchmark" "${A[@]}" >/dev/null 2>&1 &
  b=$!
  while kill -0 $b 2>/dev/null; do sleep 0.5; done
  wait $b
done
```

The counter only sees a harness run that starts after it attached, so the run in progress is ended
as soon as the counter is there; the loop then starts the first counted run at once. Without that
step the first intervals hold the loop's own shell and `sleep`, not the harness.

```bash
scripts/build-bench.sh
taskset -c <cpu> bash ffcloop.sh canada &                   # row=canada
LP=$!
sleep 4
uvx --from topdown-profiler==0.3.3 topdown collect --process ffcloop --level 1 --duration 20s \
  --db experiments/<EXP>/tma.db --label experiment=<EXP> --label variant=candidate --label row=canada \
  --label git=<ffc short sha> --label node=<generic name> --label platform=<generic arch> &
until pgrep -x perf -a | grep -q -- "-I1000 -x, -p"; do sleep 0.1; done; sleep 0.5
pkill -P $LP -x benchmark                                   # end the harness run in progress
wait %2                                                     # the collection
kill $LP
```

With the half-second poll, one cycle of the loop is 4.0 s for `random` and `canada` and 1.5 s for
`mesh`; use `--duration 20s` for the first two and `21s` for `mesh`, which hold whole cycles. A
baseline run was kept only if every interval had all four shares and the intervals repeated with
the cycle. The baseline's loop had no `trap` and was stopped through its process group; it is
otherwise the loop above.

## Caveats

- The reference hardware differs from yours. Compare shapes, not absolute numbers: which category
  dominates, and which way a category moves between your baseline and your candidate on your own
  machine. A share on another CPU, compiler or kernel is a different measurement.
- TMA is not a timing result. Slot shares add up to 100%, so one share falling makes the others
  rise. A higher Retiring share alone is not a speed-up.
- Level 1 only. There are no Memory_Bound, Core_Bound or other children in these runs.
- Three repetitions on a shared machine. The range in each table is all that is known about
  variation; it is not a confidence interval.
- `perf stat --topdown` on this CPU rotates three counter groups, each counting about a third to
  two thirds of the time. When another user of the counters is active on the machine, intervals
  come back with shares missing, and topdown 0.3.3 then files the value under the wrong category.
  Every baseline run was checked: each interval has four shares that sum to 100 (within 3). Check
  yours the same way before you compare: `topdown export --run-id <id> --db <db> -o run.json`, then
  every `timestamp` in `samples` must have all four metric names. `topdown query` shows only the
  run's averages and hides this.
- topdown matches `--process` against every command line on the machine, its own included, so the
  `pid` label lists the benchmark and the collector. Start the benchmark and the collection from a
  script, not from one long shell command that contains the process name, or that shell is counted too.
- By default topdown labels a run with the machine's hostname (`node`, and `platform` when it finds
  no cloud instance type). Pass `--label node=<generic name> --label platform=<generic arch>`, as
  above, before pushing a run to a shared server.
- Run ids are the server's. The local ids from the collection machine are in each run's
  `source_run_id` label.


## Reference sampling profiles

`baselines/profiles/<row>.folded` holds one folded-stack CPU profile per benchmark row, captured on the same
hardware class as the TMA baseline (`perf record`, then `scripts/pyroscope.py fold`). They need no server:

```bash
scripts/pyroscope.py top-file  baselines/profiles/<row>.folded                      # where the time goes
scripts/pyroscope.py diff-file baselines/profiles/<row>.folded your-capture.folded  # against your own capture
```

Captured 2026-11-30 and 2026-12-01 at the library commit named above. A profile from other hardware or another
compiler is a map of where to look, not a number to match: capture your own baseline on your machine before
you compare a candidate against anything.
In the ffc profiles about 30% of samples are `[unknown]`: frames in code built without frame information. Treat the named functions' shares as lower bounds.
