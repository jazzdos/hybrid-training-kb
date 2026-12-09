# Pilot tuning plan (2026-12-09)

Changes to the `research-task` workflow, the agent instructions and the task
cards after the HV pilot (run `wf_f33ea1b5-17f`). Jarrod approved all six
recommendations on 2026-12-09, including the changes to decisions 0001 and
0003.

## What the pilot showed

- Parallel researchers shared one scratchpad. The q2 researcher ran q1's
  helper script by mistake and rewrote `q1.jsonl`.
- The final fixer applied 16 reviewer must-fix items and added two
  [Moderate] findings (HV-3-19, HV-3-20). Nothing reviewed those changes.
- The assembler removed 10 of 94 findings as duplicates, 6 of them in
  section 6, the synthesis question, which used 30 searches to gather the
  evidence questions 1 to 5 already held.
- The reviewer's 8 should-fix items were dropped by the workflow.
- The covering note widened a gap ("no strength or concurrent-training
  RCT") beyond the Gaps bullet it came from ("no meta-analysis").
- 4 of the 16 must-fix items were only N4-uncheckable findings that the
  researchers had left untagged for the reviewer.

## Changes

1. Each agent that writes gets its own scratch folder,
   `<work_dir>/tmp/<name>/` (already ignored by `docs/research/**/*.work/`).
2. A Verify phase after the final fix: one Opus `notes-reviewer` in verify
   mode checks only what the final fixer changed, using a snapshot taken
   before the fix. Problems get one more fix round and a recheck. Decision
   0005.
3. Questions tagged `synthesis: true` run after the other questions and
   get their drafts, citing them by finding ID. No source-mapping stage.
   Jarrod confirmed the tags: HV 6, SM 7, MO 7, SL 7, SO 5 and MH 7.
   Decision 0006.
4. The final fixer also gets the should-fix items: it applies each one a
   source supports and otherwise adds a Gaps line.
5. The export prompt makes each gap in the covering note restate one Gaps
   bullet without widening it.
6. Researchers tag a finding `[secondary]`, with a Gaps line, when only
   text the checker cannot read supports it.

## Tasks

Batch 0 (independent): T1 synthesis flag on task cards; T2 agent
instructions; T5 decisions 0005 and 0006 and AGENTS.md.

Batch 1 (needs T1 and T2): T3 workflow scratch folders and synthesis
ordering; T4 workflow should-fix items, Verify phase and covering-note
wording.

The full task texts are in the build-flow launch arguments for this branch.

## After the build

1. Finish HV: verify the section 6 fixes and HV-3-19 and HV-3-20, close
   the three should-fix gaps worth closing (PMID 39742158, the IOC 2022
   illness consensus, Hooper and McLean reliability), correct the covering
   note, re-export, commit the notes and logs.
2. Roll out SM, SC and MO.
