#!/usr/bin/env bash
set -euo pipefail

# Puts the benchmark harness (simple_fastfloat_benchmark) into its one accepted state and
# proves it is in that state. The harness is the immutable referee: nothing but this script
# may change it.
#
# The submodule is pinned to a public upstream commit. The only addition, the lines that
# wire ffc into the benchmark behind ENABLE_FFC / FFC_DIR, lives in
# patches/simple_fastfloat_benchmark-ffc.patch and is applied here. The result must hash to
# HARNESS_TREE below: the git tree of the harness with the patch applied, build output
# excluded. Any other content, one edited byte included, is refused.
#
#   scripts/harness-prepare.sh           apply the patch if needed, then verify
#   scripts/harness-prepare.sh --check   verify only, change nothing
#
# build-bench.sh and build-bench-pgo.sh call the first form; run-bench.sh calls --check.

WORKSPACE="$(cd "$(dirname "$0")/.." && pwd)"
BENCH_DIR="$WORKSPACE/simple_fastfloat_benchmark"
PATCH="$WORKSPACE/patches/simple_fastfloat_benchmark-ffc.patch"
HARNESS_TREE="964f59e147c203c89d79a1a0d576c265bdf30d8a"

MODE="${1:-apply}"
case "$MODE" in
  apply|--check) ;;
  *) echo "usage: $0 [--check]" >&2; exit 2 ;;
esac

if [[ ! -e "$BENCH_DIR/benchmarks/benchmark.cpp" ]]; then
  echo "ERROR: benchmark harness missing at $BENCH_DIR." >&2
  echo "       Run: git submodule update --init simple_fastfloat_benchmark" >&2
  exit 1
fi

GIT_DIR_ABS="$(git -C "$BENCH_DIR" rev-parse --absolute-git-dir)"
case "$GIT_DIR_ABS" in
  "$WORKSPACE/.git") echo "ERROR: $BENCH_DIR is not a git checkout of its own; initialise the submodule." >&2; exit 1 ;;
esac

# Hash the working tree as git would store it, through a scratch index and a scratch object
# directory outside the repository, so that verifying writes nothing under .git: the
# submodule's own index, HEAD and object store are left alone, and the check also works where
# .git is read-only (an agent sandbox). Ignored paths (build/) are not part of the hash.
tree_of_worktree() {
  local tmp rc=0
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/harness-verify.XXXXXX")"
  # git writes its loose objects read-only: remove with -f, or a terminal is asked about each one.
  trap 'rm -rf -- "$tmp"' INT TERM
  mkdir -p "$tmp/objects"
  (
    export GIT_INDEX_FILE="$tmp/index"
    export GIT_OBJECT_DIRECTORY="$tmp/objects"
    export GIT_ALTERNATE_OBJECT_DIRECTORIES="$GIT_DIR_ABS/objects"
    git -C "$BENCH_DIR" read-tree HEAD &&
    git -C "$BENCH_DIR" add -A . &&
    git -C "$BENCH_DIR" write-tree
  ) || rc=$?
  rm -rf -- "$tmp"
  trap - INT TERM
  return $rc
}

current="$(tree_of_worktree)"

if [[ "$current" != "$HARNESS_TREE" && "$MODE" == "apply" ]]; then
  if git -C "$BENCH_DIR" apply --check "$PATCH" 2>/dev/null; then
    git -C "$BENCH_DIR" apply "$PATCH"
    echo "==> harness: applied patches/$(basename "$PATCH")"
    current="$(tree_of_worktree)"
  fi
fi

if [[ "$current" != "$HARNESS_TREE" ]]; then
  echo "ERROR: the benchmark harness is not in its accepted state." >&2
  echo "       tree $current, expected $HARNESS_TREE" >&2
  echo "       The harness is the referee and is never edited. To restore it:" >&2
  echo "         git -C simple_fastfloat_benchmark checkout -- . && git -C simple_fastfloat_benchmark clean -fd" >&2
  echo "         git submodule update --init simple_fastfloat_benchmark && scripts/harness-prepare.sh" >&2
  exit 1
fi

echo "==> harness: verified (tree $HARNESS_TREE)"
