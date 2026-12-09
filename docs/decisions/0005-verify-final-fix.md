# 0005 An Opus verify step after the final fix

## Status

Accepted, 2026-12-09. Amends 0001.

## Context

In the HV pilot (run wf_f33ea1b5-17f) the Opus reviewer returned 16
must-fix items and 8 should-fix items. The final fixer applied all 16 and
added two [Moderate] findings (HV-3-19 and HV-3-20). Nothing reviewed those
changes, and most were in the section 6 autoregulation rule, the content
the plans depend on most. The workflow also dropped the should-fix items.

## Decision

Jarrod approved on 2026-12-09:

- (a) The final fixer gets the should-fix items as well as the must-fix
  items. It applies each one a source supports and otherwise adds a Gaps
  line.
- (b) Before editing, the final fixer snapshots the notes file to
  `<work_dir>/notes_before_final_fix.md` and returns a list of what it
  changed.
- (c) A new Verify phase runs one Opus 5.5 `notes-reviewer` at xhigh
  effort in verify mode. It checks only what the final fixer changed,
  reads every added finding against its source, and compares the snapshot
  with the notes to catch unlisted changes.
- (d) Problems it finds get one more fix round and a recheck, with no
  second verify.
- (e) Verify is skipped when no final fix round ran.

## Consequences

- One more Opus call per task whenever the final fix runs.
- Tier C (0001) stays scripts plus Opus review, now with a scoped verify
  of the fixes.
- A finding the fixer adds is checked by a reader, not only by the
  scripts.
