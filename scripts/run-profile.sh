#!/usr/bin/env bash
set -euo pipefail

WORKSPACE="$(cd "$(dirname "$0")/.." && pwd)"
BENCH="$WORKSPACE/simple_fastfloat_benchmark/build/benchmarks/benchmark"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
OUT_DIR="$WORKSPACE/experiments/profile-results"
PERF_DATA="$OUT_DIR/$TIMESTAMP-perf.data"

mkdir -p "$OUT_DIR"

if [[ ! -x "$BENCH" ]]; then
  echo "ERROR: benchmark binary not found. Run scripts/build-bench.sh first." >&2
  exit 1
fi

if ! command -v perf &>/dev/null; then
  echo "ERROR: perf not found. Install with: sudo apt install linux-tools-generic" >&2
  exit 1
fi

# perf needs counter access, never root as such. Use sudo only when the kernel setting denies
# an unprivileged capture and sudo needs no password; never prompt, never change the setting.
PARANOID="$(cat /proc/sys/kernel/perf_event_paranoid 2>/dev/null || echo '?')"
PERF=(perf)
if ! perf stat -e cycles:u -- true >/dev/null 2>&1; then
  if [[ "${USE_SUDO:-1}" != "0" ]] && command -v sudo &>/dev/null && sudo -n true 2>/dev/null; then
    PERF=(sudo perf)
  else
    echo "ERROR: perf cannot read counters here (kernel.perf_event_paranoid=$PARANOID) and" >&2
    echo "       sudo is not usable without a password (or USE_SUDO=0). Nothing was captured." >&2
    echo "       With root: sudo sysctl kernel.perf_event_paranoid=1, then rerun." >&2
    echo "       Without: record the profile and TMA as unavailable with this reason;" >&2
    echo "       docs/PARTICIPANTS.md (\"If you cannot profile\") has the exact text to write." >&2
    exit 3
  fi
fi
# Same core as scripts/run-bench.sh. Set PIN_CPU= to disable.
PIN_CPU="${PIN_CPU-3}"
PIN=()
if [[ -n "$PIN_CPU" ]] && command -v taskset &>/dev/null; then
  PIN=(taskset -c "$PIN_CPU")
fi

echo "==> Step 2a: perf stat (IPC, branch misses, cache misses)..."
"${PERF[@]}" stat \
  -e instructions,cycles,branches,branch-misses,cache-references,cache-misses \
  -- "${PIN[@]}" "$BENCH" 2>&1 | tail -20

echo ""
echo "==> Step 2b: perf record (flame graph data)..."
"${PERF[@]}" record -g -F 999 -o "$PERF_DATA" -- "${PIN[@]}" "$BENCH" > /dev/null 2>&1
echo "    Recorded to $PERF_DATA"

echo ""
echo "==> Step 2c: perf report — top symbols..."
"${PERF[@]}" report --stdio -i "$PERF_DATA" --no-children 2>/dev/null \
  | grep -E "^\s+[0-9]+\.[0-9]+%|^#" \
  | head -40

echo ""
echo "==> Step 2d: ffc-only symbols..."
"${PERF[@]}" report --stdio -i "$PERF_DATA" --no-children 2>/dev/null \
  | grep -E "ffc" \
  | head -20

echo ""
echo "==> Saved perf data to $PERF_DATA"
echo "    For interactive report: ${PERF[*]} report -i $PERF_DATA"
