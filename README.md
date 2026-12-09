# hybrid-training-kb

Graded, cited research notes for a hybrid training knowledge base: strength
plus running, cycling and swimming, with mobility, nutrition, sleep, stress,
motivation and social health. Thirteen research tasks, one Markdown file
each.

- Spec: `docs/handoffs/handoff_2026-12-07_research_tasks.md`
- Design: `docs/plans/2026-12-09-hybrid-training-kb-design.md`
- Decisions: `docs/decisions/`
- Notes: `docs/research/`
- Source manifest: `data/SOURCES.md`

Agents research each question with PubMed, Scholar Gateway and the web. The
`hkb` command fetches every cited source independently, checks citations
and numbers against it, lints the notes against the spec, and exports the
finished files under the spec's filenames.

## Usage

```bash
uv sync
uv run hkb card HV            # task card and paths as JSON
uv run hkb fetch HV           # fetch every cited source into the cache
uv run hkb check HV           # lint, cite and numbers; writes the JSON report
uv run hkb export HV          # recheck, then write the file under the spec's name
scripts/check.sh              # the project gate
```

Add `--draft N` to `fetch`, `lint`, `cite`, `numbers` or `check` to work on
the section draft for question N. Exit codes: 0 clean, 1 a FAIL, 2 a usage
or network problem.

To run a task, start the `research-task` workflow
(`.claude/workflows/research-task.js`) with
`{"card": <output of hkb card>, "date": "YYYY-MM-DD"}`. Add
`"only_questions": [1], "stop_after": "check"` for a smoke test.
