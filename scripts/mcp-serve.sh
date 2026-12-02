#!/usr/bin/env bash
# Launch one of the workspace's MCP servers over stdio, at a pinned version.
# .mcp.json (Claude) and .codex/config.toml (Codex) both call this, so the two agents get the
# same servers. See docs/MCP-SETUP.md.
#
#   scripts/mcp-serve.sh cpu-perf   CPU Performance Engineering library (docs/PERFORMANCE-MCP.md)
#   scripts/mcp-serve.sh topdown    topdown-profiler: collect, store and query TMA runs
#   scripts/mcp-serve.sh pyroscope read-only queries over pushed sampling profiles (docs/PYROSCOPE.md)
#   scripts/mcp-serve.sh topdown-shared   push and query TMA runs on the shared server (docs/TOPDOWN-SHARED.md)
#   scripts/mcp-serve.sh check      print the resolved configuration, without secrets
#
# Storage for topdown is a local SQLite file unless TOPDOWN_BACKEND=postgresql and TOPDOWN_DSN
# are set. Settings come from the environment, then from an optional private file outside the
# repository (KEY=VALUE lines, mode 0600). Each server is given only its own keys from that file
# (TOPDOWN_*, TOPDOWN_SHARED_* or PYROSCOPE_*); cpu-perf is given none.
#
#   ${PERF_WORKSPACE_ENV:-${XDG_CONFIG_HOME:-~/.config}/perf-agent-workspace/mcp.env}
#
# Endpoints and credentials never go into this public repository.
# stdout is the MCP channel: nothing else may write to it.
set -euo pipefail

TOPDOWN_VERSION="${TOPDOWN_VERSION:-0.3.3}"
CPU_PERF_VERSION="${CPU_PERF_VERSION:-0.1.1}"
# For scripts/pyroscope_mcp.py and scripts/topdown_shared.py, which use the mcp 1.x SDK.
MCP_SDK='mcp[cli]>=1.24,<2'
ENV_FILE="${PERF_WORKSPACE_ENV:-${XDG_CONFIG_HOME:-$HOME/.config}/perf-agent-workspace/mcp.env}"

die() { echo "mcp-serve: $1" >&2; exit "${2:-2}"; }

# Exports the keys of the private file that match the given prefix pattern and are not already
# set in the environment. Values are taken literally, minus trailing blanks and one pair of quotes.
load_env_file() {
  local want="$1"
  [[ -f "$ENV_FILE" ]] || return 0
  local mode
  mode="$(stat -L -c '%a' "$ENV_FILE" 2>/dev/null || stat -L -f '%Lp' "$ENV_FILE")"
  [[ "$mode" == *00 ]] || die "$ENV_FILE must be mode 0600 (is $mode)"
  local line key value n=0
  while IFS= read -r line || [[ -n "$line" ]]; do
    n=$((n + 1))
    line="${line%$'\r'}"
    [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
    # The line itself is never printed: it may hold a secret.
    [[ "$line" =~ ^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]] || die "$ENV_FILE: line $n is not KEY=VALUE"
    key="${BASH_REMATCH[1]}"; value="${BASH_REMATCH[2]}"
    [[ "$key" =~ ^($want)_ ]] || continue
    value="${value%"${value##*[![:space:]]}"}"
    if [[ "$value" =~ ^\"(.*)\"$ || "$value" =~ ^\'(.*)\'$ ]]; then value="${BASH_REMATCH[1]}"; fi
    # The environment wins over the file.
    [[ -n "${!key:-}" ]] || export "$key=$value"
  done <"$ENV_FILE"
}

# Sets TOPDOWN_PKG for the chosen backend.
topdown_pkg() {
  case "${TOPDOWN_BACKEND:-sqlite}" in
    sqlite) TOPDOWN_PKG="topdown-profiler==$TOPDOWN_VERSION" ;;
    postgresql)
      [[ -n "${TOPDOWN_DSN:-}" ]] || die "TOPDOWN_BACKEND=postgresql needs TOPDOWN_DSN"
      TOPDOWN_PKG="topdown-profiler[postgresql]==$TOPDOWN_VERSION" ;;
    *) die "TOPDOWN_BACKEND must be sqlite or postgresql" ;;
  esac
}

command -v uvx >/dev/null || die "uvx not found (install uv: https://docs.astral.sh/uv/)" 127

case "${1:-}" in
  cpu-perf) exec uvx --quiet "cpu-perf==$CPU_PERF_VERSION" serve ;;
  topdown)
    load_env_file TOPDOWN
    # The local server collects and stores here; the shared server's credential is not its business.
    unset TOPDOWN_SHARED_URL TOPDOWN_SHARED_USER TOPDOWN_SHARED_PASSWORD "${!TOPDOWN_SHARED_@}"
    topdown_pkg
    exec uvx --quiet --from "$TOPDOWN_PKG" topdown mcp-serve ;;
  pyroscope)
    # scripts/pyroscope.py reads its own PYROSCOPE_* keys from the private file.
    CDPATH='' cd -- "$(dirname -- "$0")/.." >/dev/null
    exec uv run --quiet --no-project --with "$MCP_SDK" python scripts/pyroscope_mcp.py ;;
  topdown-shared)
    # scripts/topdown_shared.py reads its own TOPDOWN_SHARED_* keys from the private file.
    CDPATH='' cd -- "$(dirname -- "$0")/.." >/dev/null
    export TOPDOWN_VERSION
    exec uv run --quiet --no-project --with "$MCP_SDK" python scripts/topdown_shared.py serve ;;
  check)
    load_env_file 'TOPDOWN|PYROSCOPE'
    topdown_pkg
    echo "cpu-perf: cpu-perf==$CPU_PERF_VERSION"
    echo "topdown:  $TOPDOWN_PKG"
    echo "backend:  ${TOPDOWN_BACKEND:-sqlite}"
    if [[ "${TOPDOWN_BACKEND:-sqlite}" == "postgresql" ]]; then
      echo "dsn:      set (not shown)"
    else
      echo "db path:  ${TOPDOWN_DB_PATH:-$HOME/.topdown/data.db}"
    fi
    if [[ -n "${PYROSCOPE_URL:-}${PYROSCOPE_SSM_TARGET:-}" ]]; then
      echo "pyroscope: configured"
    else
      echo "pyroscope: not configured"
    fi
    if [[ -n "${TOPDOWN_SHARED_URL:-}" ]]; then
      echo "topdown shared: configured"
    else
      echo "topdown shared: not configured"
    fi
    if [[ -f "$ENV_FILE" ]]; then echo "env file: $ENV_FILE"; else echo "env file: none"; fi
    ;;
  *) die "usage: $0 cpu-perf|topdown|pyroscope|topdown-shared|check" ;;
esac
