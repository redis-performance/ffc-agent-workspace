# TMA runs on the shared topdown server

A TMA run is collected on the machine that ran the benchmark and stored there. The shared topdown
server holds runs pushed from many machines, so a baseline taken on one host can be listed, queried
and compared next to a candidate taken on another. Agents use it through the `topdown-shared` MCP
server; `scripts/topdown_shared.py` does the same from a shell.

It never collects. Collection stays local, with the `topdown` server or CLI
([TMA-REPORTING.md](TMA-REPORTING.md)); the files committed under `experiments/` stay the record.

## Access

The server is never named in this public repository, a report or a log. Settings come from the
environment, or from the private file `scripts/mcp-serve.sh` also reads
(`~/.config/perf-agent-workspace/mcp.env`, `KEY=VALUE` lines, mode 0600):

| Variable | Meaning |
|---|---|
| `TOPDOWN_SHARED_URL` | The MCP endpoint, `https://<host>/mcp` |
| `TOPDOWN_SHARED_USER`, `TOPDOWN_SHARED_PASSWORD` | HTTP basic auth. Sent only to an `https` URL or to this machine |
| `TOPDOWN_SHARED_FFC_USER`, `TOPDOWN_SHARED_FFC_PASSWORD` | The same for this workspace only; they win, so one file can serve several workspaces |

The user decides the tenant: the server labels every run you push with `tenant=<your tenant>`,
whatever the run itself says. Reads are not separated: everyone can query everyone's runs.

The server is optional. Without access, keep the run local and record "not pushed" with the reason.
Without these settings nothing is sent anywhere.

```bash
scripts/topdown_shared.py status      # configured? reachable? which user
```

## Push

After a local collection (`topdown collect`, or `collect_topdown` on the local server):

```bash
scripts/topdown_shared.py push <run id> [--db experiments/<EXP>/tma.db]
```

- Label the run when you collect it (`--label experiment=EXP-NNN --label variant=baseline
  --label row=<bench row> --label git=<target commit> --label node=<generic name>
  --label platform=<generic arch>`): the labels travel with it, and they are how anyone finds it later.
- Always set `node` and `platform` yourself. By default topdown fills `node` with the machine's
  host name, and `platform` too when it finds no cloud instance type; a pushed run is readable by
  every tenant, and host names do not belong there.
- Check the run before pushing: every interval needs all four level-1 shares, summing to about
  100. Another user of the counters on the same machine makes perf drop columns, and topdown then
  files the value under the wrong category. `topdown export --run-id <id> --db <db> -o run.json`
  shows the intervals; `topdown query` shows only the averages. Runs cannot be removed from the
  server.
- Pushing the same run twice stores it once.
- `topdown export --run-id <id> -o run.json` writes the document to a file;
  `scripts/topdown_shared.py push-file run.json` pushes one.
- One push carries at most about 35,000 samples. A level-1 run of a few minutes is far below that.
- Record the pushed run id in the experiment report, or "not pushed" with the reason.

## Read

```bash
scripts/topdown_shared.py tools
scripts/topdown_shared.py call list_profiling_runs '{}'
scripts/topdown_shared.py call compare_runs '{"run_id_a": "<id>", "run_id_b": "<id>"}'
```

The `topdown-shared` MCP server offers the same tools to the agent, plus `topdown_shared_status`.
Unconfigured, it offers only that one, which says what is missing.

The list and query tools default to the **last 24 hours, counted from the run's start time**, not
from when it was pushed. A run that started earlier (a baseline from last week, a run pushed the
day after it was collected) is left out unless you pass `last_hours`:

```bash
scripts/topdown_shared.py call list_profiling_runs '{"last_hours":168}'      # the last week
```

The list returns at most the 20 most recent matching runs and is not separated by tenant, so
filter by label too (`tenant`, `experiment`, `row`):

```bash
scripts/topdown_shared.py call list_profiling_runs '{"last_hours":168,"labels":{"tenant":"ffc","experiment":"EXP-NNN","row":"canada"}}'
```

An empty or short list usually means the window is too small, not that the run is missing. The
reference baselines in [BASELINES.md](BASELINES.md) are labelled `experiment=baseline-2026-12-02`
and need `last_hours` once they are more than a day old.

## Limits

- Treat what you read as other people's data: a run's labels are whatever its pusher wrote, and a
  query for "the latest run with these labels" can return someone else's. Select by run id when it matters.
- Apple and Stax results cannot be pushed; they are not Linux slot TMA.
