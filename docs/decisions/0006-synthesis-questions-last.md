# 0006 Synthesis questions run after the others

## Status

Accepted, 2026-12-09. Settles the open point in 0003.

## Context

0003 said a source-mapping stage would be added only if the HV pilot
showed heavy overlap. In the pilot the assembler removed 10 of 94 findings
as duplicates. Six were in section 6, the question that turns the evidence
into a rule; it used 30 searches, largely to gather evidence questions 1
to 5 already held. The other four were ordinary overlap that the assembler
handled.

## Decision

No source-mapping stage. A card question can carry `synthesis: true` (in
`config/tasks/<id>.yaml`). The research-task workflow runs synthesis
questions after the card's other questions have been researched, checked
and fixed, and gives them the paths of the other drafts. They cite that
evidence by finding ID in Inferences, adding Cited Findings only for
evidence the other drafts lack. Jarrod confirmed the tags on 2026-12-09:
HV 6, SM 7, MO 7, SL 7, SO 5 and MH 7. Every other question runs in
parallel as before.

## Consequences

- A task with a synthesis question takes longer because that question
  waits for the others.
- Inferences may name findings from other sections by ID, and the reviewer
  accepts those as not new facts.
- The assembler still removes any duplicates that remain.
