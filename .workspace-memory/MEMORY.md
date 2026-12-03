# Workspace Memory — ffc-agent-workspace

Notes left by earlier maintainer sessions. Background, not rules: the rules are in
[AGENTS.md](../AGENTS.md), and where a note disagrees with it the note is out of date.
Notes about machine access were removed from the repository on 2026-12-03.

<!-- Add entries below as you learn things about the project, optimization
     patterns, what worked, what didn't, and user preferences. -->

- [race-setup](race-setup.md) — goal is now ffc vs fast_float race (EXP-049+), both mutable submodules
- [upstream-prs](upstream-prs.md) — fast_float PRs from the race (#381) + how to open them
- [run-directives](run-directives.md) — directives of the June 2026 overnight sessions (historical)
- [no-heavy-tests-local](no-heavy-tests-local.md) — keep all-core workloads off a workstation in use
- [hiredis-ffc](hiredis-ffc.md) — effort to propose ffc as hiredis's RESP3 double parser (read.c:311 strtod → ffc); plan in experiments/HIREDIS-FFC.md
