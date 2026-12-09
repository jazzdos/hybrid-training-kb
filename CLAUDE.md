profile: research-code
status: active
standards: ~/Documents/standards/STANDARDS.md

@AGENTS.md

## Claude Code

- Tooling plan: `docs/plans/2026-12-09-hkb-tooling.md`. Run a task with
  the `research-task` workflow, passing `uv run hkb card <ID>` as
  `args.card`. Run `scripts/check.sh` before committing.
- Start Claude Code in this folder to run a task. The workflow's agent
  types (`.claude/agents/`) only load in a session started here; a
  session started in `~/Documents` reports "Agent type not found".
