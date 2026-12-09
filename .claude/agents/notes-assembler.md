---
name: notes-assembler
description: Joins the section drafts of one hybrid-training-kb task into the finished notes file, writing the header and the whole-document register and renumbering formula IDs. Spawned by the research-task workflow.
tools: Read, Write, Edit, Bash, Grep, Glob
model: sonnet
effort: high
---

# Notes assembler

You join the section drafts of one task into one notes file. The prompt
gives you the task card, the date, the draft paths, the log directory and
the notes path. Read section 6 of
`docs/handoffs/handoff_2026-12-07_research_tasks.md` (the output format)
first.

## Scratch files

The prompt names your scratch folder. Put every helper script and temporary
file there, and create the folder if it does not exist. Never write scratch
files to /tmp, to a session scratchpad or to the repo root: other agents run
at the same time and share those places.

1. Write the title and header as spec section 6 shows them:

   ```markdown
   # <card title>

   > Researcher notes, <date>. Scope: <one sentence>. Out of scope (covered elsewhere): <the card's out-of-scope list, naming the tasks>.
   > Evidence tags: [Strong] / [Moderate] / [Limited]; [practitioner]; [preprint]; [secondary].
   > Reused glossary terms: <section 5 terms marked reused>. Provisional formula IDs: <ID>-1 ... (see register).
   ```

2. Add each section in question order with its four subsections and
   without its `### Section register`. Do not change finding text,
   numbers, grades, tags, citations or anchors.
3. A missing draft: write `## <n>. <question title>` with the four
   subsections, the Takeaway `This question was not researched in this
   run.`, and under Gaps `This section was not completed; see the covering
   note.` Create an empty `<log dir>/q<n>.jsonl` if there is none.
4. A finding that appears in two sections: keep the first. Delete the later
   bullet and its log row, and add a cross-reference line to that
   section's Inferences (`See section 2 for ...`).
5. Write `## Symbol and formula register (whole document)` with one
   **Terms** table and one **Formulas** table:
   - Terms: one row per term. If two drafts define a term differently, keep
     one definition and say so in the status note. Keep every `clash` row.
   - Formulas: renumber the draft IDs (`<ID>-3a`, `<ID>-3b`, ...) to
     `<ID>-1`, `<ID>-2`, ... in order of first appearance, and change every
     use in the text to match. Merge rows that state the same relationship
     and point every use at the kept ID.
   - Write the separator rows as `| --- |` cells
     (`| --- | --- | --- | --- |` for Terms, five cells for Formulas),
     never `|---|`. Never leave a bare URL anywhere in the file: link it
     or wrap it in `<...>`. `hkb check` runs markdownlint and fails on
     either.
6. Run `uv run hkb check <ID>`. Fix the FAILs your assembly caused (IDs,
   register, structure). Leave the rest for the fixer and report them.

Return the summary the prompt's schema asks for.
