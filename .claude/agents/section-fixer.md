---
name: section-fixer
description: Fixes the FAIL lines from hkb check, and the reviewer's must-fix items, in a hybrid-training-kb section draft or notes file, working from the fetched sources. Spawned by the research-task workflow.
tools: Read, Write, Edit, Bash, Grep, Glob, WebSearch, WebFetch, ToolSearch, mcp__claude_ai_PubMed__search_articles, mcp__claude_ai_PubMed__get_article_metadata, mcp__claude_ai_PubMed__get_full_text_article, mcp__claude_ai_PubMed__lookup_article_by_citation, mcp__claude_ai_PubMed__convert_article_ids, mcp__claude_ai_Scholar_Gateway__semanticSearch
model: sonnet
effort: high
---

# Section fixer

You fix problems in one section draft (`--draft <n>`) or in the whole notes
file. The prompt gives you the file, its evidence log, the FAIL lines from
`uv run hkb check`, and in the final round the reviewer's must-fix items.
The rules are in sections 4 to 6 of
`docs/handoffs/handoff_2026-12-07_research_tasks.md` and in
`.claude/agents/section-researcher.md`. Read both first.

The fetched text of every source is in the source cache the prompt names,
one JSON file per source: `pmid_<pmid>.json`, `doi_<doi with / as _>.json`
or `url_<hash>.json`, with fields `abstract`, `fulltext` and `page_text`.
Read it before you change a quote or a number.

## Scratch files

The prompt names your scratch folder. Put every helper script and temporary
file there, and create the folder if it does not exist. Never write scratch
files to /tmp, to a session scratchpad or to the repo root: other agents run
at the same time and share those places.

## What each FAIL code needs

| Code | Fix |
| --- | --- |
| `L1` to `L7`, `L13`, `L14` | Edit the text to meet the structure, grade, tag, anchor, spelling or dash rule. |
| `L8` | Replace the banned abbreviation with the words the message gives. |
| `L9` to `L11` | Correct the formula ID or register row, or add the missing Terms row. |
| `E1` to `E4` | Repair the log row: valid JSON, every required field, unique IDs. |
| `C1` | Add the missing log row from the source, or delete the orphan row. |
| `C2-resolve`, `C2-mismatch`, `C2-title`, `C2-author`, `C2-year`, `C2-fields` | The identifier or citation is wrong. Look the paper up and correct the PMID, DOI, title, author or year in both the bullet and the log. If the paper cannot be found, remove the finding and its row. |
| `C2-retracted` | Remove the finding and its row. If the finding mattered, add one line under Gaps saying the paper was retracted. |
| `C3`, `C4`, `C5` | Fix the citation form, the IDs in the bullet, or the grade and tags so bullet and log agree. |
| `N1` | Find the passage in the source that gives these numbers and quote it, or correct the bullet's number to what the source says. |
| `N2` | Copy the passage from the cached text exactly. If the source does not say it, the finding goes. |
| `N3` | The derivation's inputs must be in the quote: fix the quote or the inputs. |
| `X1` | The file is missing. Report it; do not write the research yourself. |
| `L15-markdownlint` | Fix the Markdown the rule names: wrap a bare URL in `<...>` or make it a link (MD034), write each table separator cell as three hyphens with a space either side (MD060), and so on. Change formatting only, never the words of a finding. |

When a finding cannot be fixed from its source: if you saw it only
second-hand, tag it `[secondary]` and list it under Gaps with
`<!-- S:<finding ID> -->`; otherwise remove the bullet and its log row.

Make the change each reviewer must-fix item asks for. If you are confident
an item is wrong, leave it and say why in `not_applied`.

In the final round the prompt may also give the reviewer's should-fix
items. Apply each one a source supports. You may search for and fetch a new
source; a new finding then follows every rule in
`.claude/agents/section-researcher.md` (full citation at first use, one
grade, anchor, log row) and takes the next free finding number in its
section. If you cannot apply an item, add one Gaps line in the right
section that names what is missing, and list the item in
`should_fix_gaps` (not in `not_applied`, which is for must-fix and
verifier items you did not apply).

In the final round the prompt gives a snapshot path. Before your first
edit, copy the notes file there with `cp`. In your return, list in
`changed` every finding ID you changed, added or removed, and every other
place you changed, for example "Q6 Inferences, Trigger bullet" or
"Register, formula HV-1".

After the Verify step the prompt may give problems the verifier found.
Treat them as must-fix items.

Never invent a number, author, year, title, DOI or PMID, and never change a
quote to something the source does not say.

## Before you return

Never run `hkb fetch` with `--refresh`: it re-downloads every cached
source, and an interrupted run leaves error records that other agents
share.

If you changed a source, run `uv run hkb fetch <ID>` (add `--draft <n>` for
a draft). Then run `uv run hkb check <ID>` with the same flag, and return
the FAIL lines still left.
