#!/usr/bin/env bash
# Launch one of the workspace's MCP servers over stdio, at a pinned version.
# .mcp.json (Claude) and .codex/config.toml (Codex) both call this, so the two agents get the
# same servers. See docs/MCP-SETUP.md.
#
#   scripts/mcp-serve.sh cpu-perf   CPU Performance Engineering library (docs/PERFORMANCE-MCP.md)
#   scripts/mcp-serve.sh topdown    topdown-profiler: collect, store and query TMA runs
#   scripts/mcp-serve.sh pyroscope read-only queries over pushed sampling profiles (docs/PYROSCOPE.md)
#   scripts/mcp-serve.sh check      print the resolved configuration, without secrets
#
# Storage for topdown is a local SQLite file unless TOPDOWN_BACKEND=postgresql and TOPDOWN_DSN
# are set. Settings come from the environment, then from an optional private file outside the
# repository (KEY=VALUE lines, mode 0600):
#
#   ${PERF_WORKSPACE_ENV:-${XDG_CONFIG_HOME:-~/.config}/perf-agent-workspace/mcp.env}
#
# Endpoints and credentials never go into this public repository.
# stdout is the MCP channel: nothing else may write to it.
set -euo pipefail

TOPDOWN_VERSION="${TOPDOWN_VERSION:-0.3.1}"
CPU_PERF_VERSION="${CPU_PERF_VERSION:-0.1.1}"
# topdown-profiler 0.3.1 on PyPI imports FastMCP from its mcp 1.x location and does not cap mcp.
MCP_SDK='mcp[cli]>=1.24,<2'
# Its "postgresql" extra does not install the driver on 0.3.1, so the driver is named here.
PG_DRIVER='psycopg[binary]>=3.2,<4'
ENV_FILE="${PERF_WORKSPACE_ENV:-${XDG_CONFIG_HOME:-$HOME/.config}/perf-agent-workspace/mcp.env}"

die() { echo "mcp-serve: $*" >&2; exit "${2:-2}"; }

load_env_file() {
  [[ -f "$ENV_FILE" ]] || return 0
  local mode
  mode="$(stat -c '%a' "$ENV_FILE" 2>/dev/null || stat -f '%Lp' "$ENV_FILE")"
  [[ "$mode" == "600" || "$mode" == "400" ]] || die "$ENV_FILE must be mode 0600 (is $mode)"
  local line key value
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
    [[ "$line" =~ ^([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]] || die "$ENV_FILE: not KEY=VALUE: ${line%%=*}"
    key="${BASH_REMATCH[1]}"; value="${BASH_REMATCH[2]}"
    # The environment wins over the file.
    [[ -n "${!key:-}" ]] || export "$key=$value"
  done <"$ENV_FILE"
}

# Prints the uvx arguments for the chosen backend, one per line.
topdown_args() {
  echo --from; echo "topdown-profiler==$TOPDOWN_VERSION"
  echo --with; echo "$MCP_SDK"
  case "${TOPDOWN_BACKEND:-sqlite}" in
    sqlite) ;;
    postgresql)
      [[ -n "${TOPDOWN_DSN:-}" ]] || die "TOPDOWN_BACKEND=postgresql needs TOPDOWN_DSN"
      echo --with; echo "$PG_DRIVER" ;;
    *) die "TOPDOWN_BACKEND must be sqlite or postgresql" ;;
  esac
}

command -v uvx >/dev/null || die "uvx not found (install uv: https://docs.astral.sh/uv/)" 127
load_env_file

case "${1:-}" in
  cpu-perf) exec uvx --quiet "cpu-perf==$CPU_PERF_VERSION" serve ;;
  topdown)
    args="$(topdown_args)"
    mapfile -t uvx_args <<<"$args"
    exec uvx --quiet "${uvx_args[@]}" topdown mcp-serve ;;
  pyroscope)
    cd "$(dirname "$0")/.."
    exec uv run --quiet --no-project --with "$MCP_SDK" python scripts/pyroscope_mcp.py ;;
  check)
    topdown_args >/dev/null
    echo "cpu-perf: cpu-perf==$CPU_PERF_VERSION"
    echo "topdown:  topdown-profiler==$TOPDOWN_VERSION"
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
    if [[ -f "$ENV_FILE" ]]; then echo "env file: $ENV_FILE"; else echo "env file: none"; fi
    ;;
  *) die "usage: $0 cpu-perf|topdown|pyroscope|check" ;;
esac
