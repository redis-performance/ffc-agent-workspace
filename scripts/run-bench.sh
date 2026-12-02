#!/usr/bin/env bash
set -euo pipefail

# Runs the head-to-head race benchmark (ffc vs fast_float) on the three datasets
# and writes a provenance-stamped result file under experiments/$EXP/bench-results/.
#
# Because fast_float live-tracks upstream main, every result records the exact
# fast_float base + our patch commit, the ffc commit, the compiler, and the arch,
# so a number is only ever compared against same-provenance runs.
#
# Env:
#   EXP=EXP-NNN      destination experiment folder (default EXP-000)
#   COMPILER=gcc|clang   pick the matching build tree (build-gcc / build-clang)
#   PIN_CPU=N        core to pin to (default 3; empty disables pinning)
#   USE_SUDO=0       never run the benchmark through sudo
#   HOST_LABEL=name  generic machine label for the result header; the real host name is never written
#   BENCH_BIN=PATH   time this binary instead of the build tree's (a saved copy of the
#                    baseline binary, so baseline and candidate runs can alternate)
#   TAG=name         appended to the result file name and recorded in it (baseline, candidate, aa)
#
# Scoreboard note: each dataset prints TWO `fastfloat` rows. The CANONICAL one
# (apples-to-apples vs ffc) is the FIRST — findmax_fastfloat<char>, from_chars
# into double, printed immediately above the `ffc` row. The second `fastfloat`
# row sits under "UTF-16 volume" (2x volume => ~2x MB/s) and is NOT scored.

WORKSPACE="$(cd "$(dirname "$0")/.." && pwd)"
COMPILER="${COMPILER:-}"
BENCH="${BENCH_BIN:-$WORKSPACE/simple_fastfloat_benchmark/build${COMPILER:+/$COMPILER}/benchmarks/benchmark}"
TAG="${TAG:-}"
DATA="$WORKSPACE/simple_fastfloat_benchmark/data"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
EXP="${EXP:-EXP-000}"
OUT_DIR="$WORKSPACE/experiments/$EXP/bench-results"

mkdir -p "$OUT_DIR"

if [[ ! -x "$BENCH" ]]; then
  echo "ERROR: benchmark binary not found ($BENCH)." >&2
  echo "       Run: COMPILER=${COMPILER:-} scripts/build-bench.sh first." >&2
  exit 1
fi

# --- provenance ---
ARCH="$(uname -m)"
# Result files are committed to a public repository, where host names do not belong
# (docs/MCP-SETUP.md). HOST_LABEL names the machine generically, e.g. "laptop" or "metal-x86".
HOSTN="${HOST_LABEL:-not recorded}"
CPU="$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs || true)"
[[ -z "$CPU" ]] && CPU="$(grep -m1 -iE 'cpu( part|model)' /proc/cpuinfo | cut -d: -f2 | xargs || echo unknown)"
FFC_SHA="$(git -C "$WORKSPACE/ffc" rev-parse --short HEAD 2>/dev/null || echo '?')"
FF_SHA="$(git -C "$WORKSPACE/fast_float" rev-parse --short HEAD 2>/dev/null || echo '?')"
FF_BASE="$(git -C "$WORKSPACE/fast_float" rev-parse --short upstream/main 2>/dev/null \
           || git -C "$WORKSPACE/fast_float" merge-base HEAD upstream/main 2>/dev/null \
           | cut -c1-7 || echo '?')"
if command -v "${COMPILER:-cc}" &>/dev/null; then
  CC_VER="$(${COMPILER:-cc} --version 2>/dev/null | head -1)"
else
  CC_VER="default"
fi

# The harness is the referee: refuse to time a harness that differs from its accepted state.
"$WORKSPACE/scripts/harness-prepare.sh" --check >&2

# sudo is never required. It is used only when it needs no password, because the benchmark
# then also reports instructions and cycles; USE_SUDO=0 turns that off. Without counter
# access the MB/s and Mfloat/s rows are unaffected.
RUN_CMD=""
if [[ "${USE_SUDO:-1}" != "0" ]] && command -v sudo &>/dev/null && sudo -n true 2>/dev/null; then
  RUN_CMD="sudo"
fi
# Pin to an isolated core for stable numbers on noisy/shared boxes (e.g. the local
# x86 laptop swings ±25% unpinned, ±0.3% pinned). Set PIN_CPU= to disable.
PIN_CPU="${PIN_CPU-3}"
if [[ -n "$PIN_CPU" ]] && command -v taskset &>/dev/null; then
  RUN_CMD="$RUN_CMD taskset -c $PIN_CPU"
fi

run() {
  local label="$1"; shift
  echo ""
  echo "===== $label ====="
  # The rows of a dataset appear together when it finishes; say so on stderr meanwhile.
  echo "    [$(date +%H:%M:%S)] running $label: no output until it finishes (under a minute on an idle core)" >&2
  $RUN_CMD "$BENCH" "$@" | grep -E "^(#|model:|volume|ASCII|ffc|fastfloat|strtod|abseil)" || true
}

OUTPUT_FILE="$OUT_DIR/$TIMESTAMP${COMPILER:+-$COMPILER}-$ARCH${TAG:+-$TAG}.txt"
{
  echo "# ffc-agent-workspace RACE benchmark — $TIMESTAMP"
  echo "# host: $HOSTN  arch: $ARCH  cpu: $CPU"
  echo "# compiler: ${COMPILER:-default} ($CC_VER)"
  echo "# binary: ${BENCH#"$WORKSPACE"/}  sha256: $(sha256sum "$BENCH" | cut -c1-16)  tag: ${TAG:-none}  pinned: ${PIN_CPU:-no}"
  echo "# ffc-commit: $FFC_SHA"
  echo "# fast_float-commit: $FF_SHA   fast_float-base(upstream/main): $FF_BASE"
  echo "# canonical row = FIRST 'fastfloat' per section (char from_chars->double), paired with 'ffc'"
  echo ""
  run "random [0,1]"
  run "canada.txt" -f "$DATA/canada.txt"
  run "mesh.txt"   -f "$DATA/mesh.txt"
} | tee "$OUTPUT_FILE"

echo ""
echo "==> Saved to $OUTPUT_FILE"
