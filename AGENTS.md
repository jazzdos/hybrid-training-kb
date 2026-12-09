# hybrid-training-kb

Evidence-research notes for a general knowledge base used to plan 12-month
hybrid training, nutrition and health programmes for many different adults.
Thirteen research tasks (SM, SC, MO, YG, NB, NM, NT, NA, SL, HV, ME, MH, SO)
each produce one Markdown notes file of graded, cited findings. The
governing spec is `docs/handoffs/handoff_2026-12-07_research_tasks.md`; its
rules win over anything here except the hard rules below.

## Status

Design approved and `hkb` tooling built on 2026-12-09
(`docs/plans/2026-12-09-hkb-tooling.md`). The HV smoke test and pilot ran
on 2026-12-09, and the pilot tuning in
`docs/plans/2026-12-09-pilot-tuning.md` followed, with synthesis tags on
HV 6, SM 7, MO 7, SL 7, SO 5 and MH 7. Next: finish HV (verify the final
fixes, close the should-fix gaps, re-export, commit), then run the other
12 tasks in batches of three. Checker tuning after batch 3
(`docs/plans/2026-12-09-checker-tuning.md`): quote matching ignores PubMed
sub/superscript markup, URL records back up PMID and DOI quotes, and a
close-out step clears stale [secondary] tags before export. Close-out
precision after batch 4 (`docs/plans/2026-12-10-closeout-precision.md`): N5
flags a passing [secondary] finding only when its Gaps line blames a failed
fetch, findings may close up a spaced minus, finding IDs are not read as
numbers, and the covering note's Checks line comes from the final check.

## Hard rules

- Never invent a number, author, year, title, DOI or PMID. A finding that
  cannot be traced to a fetched source is removed or listed under Gaps.
- Every finding has exactly one grade ([Strong], [Moderate], [Limited]) and
  the tags the spec defines. Between two grades, use the lower.
- Handoff section 5 is the term register (decision 0002). Formula IDs use
  the task's prefix, e.g. `HV-1`.
- British spelling, plain direct English, no em dashes. En dashes are
  allowed in number ranges only.
- Paper full texts stay in `~/data/hybrid-training-kb/raw/` and never enter
  git; `data/SOURCES.md` records each source.

## Layout

- `config/`: section 5 register and the 13 task cards as data.
- `src/hkb/`: the `hkb` command (fetch, cite, numbers, lint, export, check).
- `.claude/workflows/research-task.js`: one task end to end.
- `.claude/agents/`: section-researcher, section-fixer, notes-assembler
  and notes-reviewer.
- `scripts/check.sh`: the gate (ruff, mypy, pytest, markdownlint).
- `docs/research/<group>/<file>.md`: the notes, with evidence logs in
  `<file>.log/`.
- `~/data/hybrid-training-kb/reports/`: exports under the spec's filenames.

## Decisions

- 0001: verification tier C (scripts plus one Opus reviewer per file).
- 0002: handoff section 5 is the term register; no GLOSSARY.md exists.
- 0003: one research agent per question.
- 0004: Europe PMC as the single PubMed index; Crossref for DOIs and
  retractions.
- 0005: an Opus verify step checks the final fixer's changes.
- 0006: synthesis questions run after the others; no source-mapping stage.
