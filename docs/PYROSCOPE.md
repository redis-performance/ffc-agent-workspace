# Sampling profiles in Pyroscope

Experiment profiles (baseline and candidate) can go to a shared Grafana Pyroscope server, where
they can be queried, compared and diffed across experiments, platforms and commits. Agents read
them through the `pyroscope` MCP server; `scripts/pyroscope.py` pushes and reads from a shell.

A sampling profile is attribution: where the cycles went. It is not a timing result and it is
not TMA. Verdicts come from the benchmark protocol, and the TMA classification from
topdown-profiler ([TMA-REPORTING.md](TMA-REPORTING.md)). The raw files under `experiments/` stay
the record; Pyroscope is the viewer.

## Access

The server is never named in this public repository, a report or a log. Settings come from the
environment, or from the private file `scripts/mcp-serve.sh` also reads
(`~/.config/perf-agent-workspace/mcp.env`, `KEY=VALUE` lines, mode 0600):

| Variable | Meaning |
|---|---|
| `PYROSCOPE_URL` | Base URL of the server |
| `PYROSCOPE_SSM_TARGET` | Instead of a URL: an EC2 instance id, reached on port 4040 through an AWS SSM port-forward that the script opens and closes itself |
| `PYROSCOPE_AWS_PROFILE`, `PYROSCOPE_AWS_REGION` | For that port-forward (needs a current AWS login and the session-manager-plugin) |
| `PYROSCOPE_USER`, `PYROSCOPE_PASSWORD` | Optional HTTP basic auth. Sent only to an `https` URL or to this machine |
| `PYROSCOPE_TENANT` | Tenant. Defaults to this workspace's own tenant, so workspaces never mix |
| `PYROSCOPE_SERVICE` | Service name of the series. Defaults to this workspace's own |

The server is optional. Without access, skip the push and record "not pushed" with the reason
([PARTICIPANTS.md](PARTICIPANTS.md)). Without these settings, nothing is sent anywhere: the MCP tools and the script report "not configured",
and `top-file` / `diff-file` still work on local folded files.

```bash
scripts/pyroscope.py status      # configured? reachable? which labels exist
```

## Capture

After the timed runs, never during them. Capture from the same binaries that were timed, pinned
to a core. `perf` needs counter access (`sudo sysctl kernel.perf_event_paranoid=1` or lower):

```bash
perf record -e cycles:u -F 999 --call-graph dwarf,16384 -o run.data -- taskset -c <cpu> <binary> <args>
perf script -i run.data > run.script      # on the host that has the binary, for symbols
```

- Optimized builds have no frame pointers, so use `--call-graph dwarf` (or `lbr` on Intel).
  A plain `-g` gives truncated stacks.
- `top` and `top-file` print `unrooted_pct`: the share of samples whose stack was cut short.
  Raise the DWARF stack size when it is high.

## Push

```bash
scripts/pyroscope.py push run.script --perf-script --sample-rate 999 \
  --label experiment=EXP-NNN --label variant=baseline --label row=<bench row> \
  --label git=<target commit> --label platform=arm64-neoverse-v2 --label cc=gcc-13.3 \
  --label callgraph=dwarf
```

- `--perf-script` pushes one series per thread, labelled `comm=<thread name>`.
  Threads under 1% of the samples (the launcher before `exec`, such as `taskset`) are skipped and
  listed; `--min-share 0` keeps them.
- A folded file (`root;...;leaf <count>` per line) is pushed without `--perf-script`;
  `scripts/pyroscope.py fold` makes one from `perf script` text.
- `--dry-run` prints the series and sample counts without sending anything.
- Each sample counts once, so Pyroscope shows samples ÷ rate as CPU time. Across captures of
  different lengths, compare shares, not seconds.
- Record what was pushed in the experiment report: the labels, or "not pushed" with the reason.

### Labels

| Label | Value |
|---|---|
| `experiment` | `EXP-NNN`, or `tip-<date>` for a profile of the accepted tip |
| `variant` | `baseline`, `candidate`, `placebo` or `tip` |
| `row` | the benchmark row or driver |
| `git` | the commit of the profiled target |
| `platform` | generic architecture and microarchitecture, never a host name |
| `cc` | compiler and version |
| `callgraph` | `dwarf`, `lbr`, `fp` or `none` |
| `comm` | thread name (set by `--perf-script`) |

Two captures that differ in anything must differ in a label too; otherwise Pyroscope adds them
together.

## Read

```bash
scripts/pyroscope.py labels                 # label names
scripts/pyroscope.py labels git             # values of one label
scripts/pyroscope.py top  'experiment=EXP-NNN,variant=baseline,row=<row>'
scripts/pyroscope.py diff 'experiment=EXP-NNN,variant=baseline' 'experiment=EXP-NNN,variant=candidate'
scripts/pyroscope.py --json top 'experiment=EXP-NNN'      # --json goes before the command
```

A `diff` where one side matches no samples is an error, not a result.

The MCP server exposes the same reads as `pyroscope_status`, `pyroscope_labels`, `pyroscope_top`
and `pyroscope_diff`. It never pushes.

## Limits

- One query spans at most the server's maximum range (31 days on the shared server). Older
  profiles need an explicit time range, which the script does not take yet.
- Profiles are stamped at push time, not capture time.
- There is no macOS capture path: the script reads `perf script` text or folded stacks.
