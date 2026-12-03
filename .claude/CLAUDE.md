# ffc-agent-workspace: Claude Code

@../AGENTS.md

The rules are in `AGENTS.md`, imported above, so Claude Code and Codex work from the same text.
Nothing is defined here that is not there.

Claude Code only:

- Skills are in `.claude/skills/<name>/SKILL.md`.
- The project MCP servers come from `.mcp.json` and must be approved once
  ([docs/MCP-SETUP.md](../docs/MCP-SETUP.md)).
- Claude Code's own memory is local to your machine. Nothing in this repository depends on it.
