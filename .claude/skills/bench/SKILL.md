---
name: bench
description: Build the float-parsing benchmark of this workspace, measure the A/A noise floor of one binary, and compare a baseline binary with a candidate binary in interleaved runs. Use when asked to benchmark ffc or fast_float here or to judge whether a timing difference is real.
---

# bench: noise floor and interleaved comparison

What counts as an improvement is defined in `AGENTS.md` ("The optimization loop", steps 6 and
7). This skill only produces the numbers.

```bash
export EXP=<experiment name> PIN_CPU=3 HOST_LABEL=<generic name, never the host name>
scripts/build-bench.sh                 # patches and verifies the harness, builds with the default toolchain
make -C ffc test                       # correctness gate before any timing; silent on success
B=$PWD/simple_fastfloat_benchmark/build/saved; mkdir -p $B
cp simple_fastfloat_benchmark/build/benchmarks/benchmark $B/benchmark-baseline
```

Noise floor, same binary at least three times:

```bash
for i in 1 2 3; do BENCH_BIN=$B/benchmark-baseline TAG=aa$i scripts/run-bench.sh; done
scripts/bench-compare.py --aa experiments/$EXP/bench-results/*-aa?.txt
```

After a change (gate first, then rebuild), alternate the two binaries:

```bash
scripts/build-bench.sh
cp simple_fastfloat_benchmark/build/benchmarks/benchmark $B/benchmark-candidate
for i in 1 2 3; do
  BENCH_BIN=$B/benchmark-baseline  TAG=baseline$i  scripts/run-bench.sh
  BENCH_BIN=$B/benchmark-candidate TAG=candidate$i scripts/run-bench.sh
done
scripts/bench-compare.py --baseline experiments/$EXP/bench-results/*-baseline?.txt \
                         --candidate experiments/$EXP/bench-results/*-candidate?.txt
```

Reading the output:

- Each dataset (`random`, `canada`, `mesh`) prints an `ffc` row and two `fastfloat` rows. The
  first `fastfloat` row is the one compared with `ffc`; the second is the UTF-16 variant.
- The row of the parser you changed is the result; the other parser's row is the control.
- The `+/-` column is how far the average repetition was from the best one. Tens of percent
  means the core was shared while the benchmark ran.
- Without hardware-counter access the instructions and cycles columns are absent. MB/s and
  Mfloat/s are unaffected.
- `COMPILER=gcc` or `COMPILER=clang` on both `build-bench.sh` and `run-bench.sh` selects a
  toolchain and its own build tree (`build/<compiler>/`).
- Report the machine (CPU model, architecture, compiler, pinned core, load) with the numbers,
  and claim them for that machine only.
