# 0003 One research agent per question

## Status

Accepted, 2026-12-09. The source-mapping question is settled by 0006.

## Context

Each notes file should run to 50 to 100 KB. The spec assumes one long
research session per task. Three splits were offered on 2026-12-09: one
agent per question, one agent per task, or a source-mapping agent followed
by one agent per question.

## Decision

Jarrod chose one agent per question. A Sonnet 5.5 agent at high effort
writes each section and its evidence log. After the script checks and up to
two fix rounds, one agent assembles the file and its register, one Opus 5.5
reviewer at xhigh effort reviews it without editing, and a final fix pass
and the export follow. The workflow runs one task at a time; tasks run three
or four at once to stay under the 50-agent workflow guideline.

## Consequences

- Each question gets its own context and about 8 to 12 searches.
- Sections can overlap and can define clashing symbols; the assembler and
  the linter handle both.
- A source-mapping stage is added only if the HV pilot shows heavy overlap.
