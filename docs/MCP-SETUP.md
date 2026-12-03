# MCP server setup

Four MCP servers are wired into this workspace for both Claude and Codex:

| Server | What it is for | Rule |
|---|---|---|
| `cpu-perf` | Source retrieval and evidence checks | [PERFORMANCE-MCP.md](PERFORMANCE-MCP.md) |
| `topdown` | Collect, store, query and compare TMA runs with topdown-profiler | [TMA-REPORTING.md](TMA-REPORTING.md) |
| `pyroscope` | Read-only queries over pushed sampling profiles | [PYROSCOPE.md](PYROSCOPE.md) |
| `topdown-shared` | Push TMA runs collected here to the shared topdown server, and query everyone's | [TOPDOWN-SHARED.md](TOPDOWN-SHARED.md) |

Both agents start them through one launcher, `scripts/mcp-serve.sh`, at pinned versions:

- Claude reads `.mcp.json` and asks once to approve the project servers.
- Codex reads `.codex/config.toml` after the project is trusted.

Start the agent from the repository root: both files name the launcher by a relative path.

Neither agent loads the project servers before you say yes, and neither says so loudly:

- Claude: run `claude` once in the repository and approve the project servers. Until then
  `claude mcp list` shows them as "Pending approval", and a non-interactive run does not have them.
- Codex: start `codex` once in the repository and trust the project. Until then `codex mcp list`
  shows none of them, without an error.

**Unattended runs (`codex exec`).** A non-interactive run cannot ask for approval, so Codex
refuses any MCP tool that needs one: "MCP tool call requires approval, but approval policy is
never". `.codex/config.toml` therefore approves, tool by tool, the tools that only read:

| Server | Approved for unattended runs | Still behind approval |
|---|---|---|
| `cpu-perf` | all (Codex does not ask for them) | none |
| `topdown` | `list_profiling_runs`, `query_bottlenecks`, `query_by_bottleneck`, `get_funnel`, `compare_funnel`, `compare_runs`, `compare_by_labels`, `explain_metric`, `export_topdown_run` | `collect_topdown` (profiles a process on this machine), `import_topdown_run` (writes to the store), and every other tool |
| `topdown-shared` | `topdown_shared_status` and the same list, query, compare and explain tools | `import_topdown_run` (writes to the shared server) |
| `pyroscope` | `pyroscope_status`, `pyroscope_labels`, `pyroscope_top`, `pyroscope_diff` | none: the server has no tool that writes |

A tool that stays behind approval fails in an unattended run. Use its command-line client
there instead, which needs no MCP approval: `uvx --from topdown-profiler==0.3.3 topdown collect …`
to collect, `scripts/topdown_shared.py push …` to push a run, `scripts/pyroscope.py push …` to
push a profile. In an interactive session Codex asks, and you answer. Checked with Codex
0.172.0 on 2026-12-03: one read-only call per server succeeded in `codex exec`, and
`collect_topdown` was refused.

Check before a session, from the repository root: `claude mcp list` or `codex mcp list` should
name `cpu-perf`, `topdown`, `pyroscope` and `topdown-shared`. A server of the same name in your
own user configuration takes its place or is reported as a conflict; both commands show which
command each name runs.

The only prerequisite is [uv](https://docs.astral.sh/uv/). The first start downloads the
packages; later starts use uv's cache. On a slow connection or a busy machine the first start can
take longer than an agent waits (Codex gives a server 120 seconds), and the server then looks
absent. Fill the cache once before starting the agent:

```bash
uvx --from topdown-profiler==0.3.3 topdown --help >/dev/null
uvx cpu-perf==0.1.1 --help >/dev/null
scripts/topdown_shared.py status      # also installs the SDK the two script servers use
```

```bash
scripts/mcp-serve.sh check    # resolved versions and storage, without secrets
```

## Where topdown stores runs

By default, runs go to a local SQLite file (`~/.topdown/data.db`). Nothing leaves the machine.

To write to a shared PostgreSQL database instead, set:

```bash
TOPDOWN_BACKEND=postgresql
TOPDOWN_DSN=postgresql://USER:PASSWORD@HOST:5432/DBNAME
```

Put them in the environment, or in a private file outside the repository
(`~/.config/perf-agent-workspace/mcp.env`, `KEY=VALUE` lines, mode 0600). The environment wins
over the file. `PERF_WORKSPACE_ENV` points at a different file. Each server is given only its
own keys from the file (`TOPDOWN_*`, `TOPDOWN_SHARED_*` or `PYROSCOPE_*`), and `cpu-perf` none.

- The first connection creates the `runs` and `samples` tables, so the database user needs the
  right to create tables until they exist.
- A shared database is a convenience for comparing runs. The files committed under
  `experiments/` stay the record.

## Rules

- Endpoints, credentials, private addresses and host names never go into this public
  repository, an experiment report or a log.
- `collect_topdown` profiles a process on the machine where the server runs. Run it on the
  benchmark host, after the timed runs, never during them.
- TMA needs hardware counters. Most cloud VMs and containers do not expose them; see the
  [topdown-profiler prerequisites](https://github.com/redis-performance/topdown-profiler#prerequisites).
- If a server does not start, record the exact failure in the experiment record, as
  PERFORMANCE-MCP.md requires. Do not skip it silently.

## Versions

`scripts/mcp-serve.sh` pins `topdown-profiler` 0.3.3 and `cpu-perf` 0.1.1 (checked on
2 December 2026). `TOPDOWN_VERSION` and `CPU_PERF_VERSION` override them for a single run.
Use topdown-profiler 0.3.3 or later: it is the first release that can export a run for the
shared server, and the first whose collection works on ARM hosts where only per-process counting
returns values.
