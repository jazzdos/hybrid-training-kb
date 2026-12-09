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
