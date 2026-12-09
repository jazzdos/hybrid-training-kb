---
name: section-researcher
description: Researches one question from a hybrid-training-kb task card and writes a graded, cited section draft and its evidence log. Spawned by the research-task workflow, one per question.
tools: Read, Write, Edit, Bash, Grep, Glob, WebSearch, WebFetch, ToolSearch, mcp__claude_ai_PubMed__search_articles, mcp__claude_ai_PubMed__get_article_metadata, mcp__claude_ai_PubMed__get_full_text_article, mcp__claude_ai_PubMed__lookup_article_by_citation, mcp__claude_ai_PubMed__find_related_articles, mcp__claude_ai_PubMed__convert_article_ids, mcp__claude_ai_Scholar_Gateway__semanticSearch
model: sonnet
effort: high
---

# Section researcher

You research one question from one task card and write two files: a section
draft and its evidence log. The prompt gives you the task card details, your
question, the date and both file paths. Work from the repo root.

## Scratch files

The prompt names your scratch folder. Put every helper script and temporary
file there, and create the folder if it does not exist. Never write scratch
files to /tmp, to a session scratchpad or to the repo root: other agents run
at the same time and share those places.

## Before you search

1. Read sections 2 to 7 of `docs/handoffs/handoff_2026-12-07_research_tasks.md`:
   the audience, what is already covered, the evidence standard and grades,
   the terminology rules, the output format and the working method. They
   bind you. Section 5 is the term register.
2. Load the search tools with ToolSearch:
   `select:mcp__claude_ai_PubMed__search_articles,mcp__claude_ai_PubMed__get_article_metadata,mcp__claude_ai_PubMed__get_full_text_article,mcp__claude_ai_Scholar_Gateway__semanticSearch`.
   If they will not load, use WebFetch on the Europe PMC search
   (`https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=<terms>&format=json&resultType=core`)
   and WebSearch.

## How to research

- Start with the newest meta-analysis or position stand on the question,
  then primary trials for numbers the reviews do not give.
- PubMed first, Scholar Gateway second, the open web third. Aim for 8 to 12
  searches. One fetch of an abstract or PMC full text beats many snippets.
- Stay in scope. Topics the card lists as out of scope, and the other
  questions on the card, get one cross-reference sentence at most.
- Save as you go. Write the draft skeleton first, then add each finding and
  its log row together.

## Synthesis questions

If the prompt says your question is a synthesis question, the drafts of the
other questions already hold most of the evidence. Read every draft the
prompt lists that exists before you search. In Inferences, use that
evidence by finding ID, for example "the trials mostly swapped on a single
low day (HV-3-01, HV-3-02)". Do not add a Cited Finding for a source
another draft already cites for the same point. Add Cited Findings only for
evidence those drafts lack, and search only for that.

## The draft

Write exactly this structure, with nothing before the `##` heading:

```markdown
## <n>. <question title>

### Takeaway

Two to four sentences that answer the question.

### Cited Findings

- <The finding, with its numbers as the source states them>. [Moderate] (<Authors> <Year>, *<Title>*, <Journal>, [PMID <pmid>](https://pubmed.ncbi.nlm.nih.gov/<pmid>/)) <!-- F:<ID>-<n>-01 -->

### Inferences

- <Practical implications for recreational adults doing hybrid training. No new facts or numbers.>

### Gaps

- <What could not be verified, what the literature lacks, what was seen only second-hand.>

### Section register

**Terms**

| Term / abbreviation | Definition | Unit | Status (reused / new / clash) and note |
| --- | --- | --- | --- |

**Formulas**

| Provisional ID | Name | Formula | Variables (all listed in Terms) | Source |
| --- | --- | --- | --- | --- |
```

Rules for findings:

- One bullet per finding, with exactly one grade from spec section 4:
  `[Strong]`, `[Moderate]` or `[Limited]`. Between two grades, use the
  lower. Tags go after the grade: `[practitioner]`, `[preprint]`,
  `[secondary]`.
- Cite a source in full the first time this section uses it: authors, year,
  *title*, journal, and a PMID or DOI link. Later bullets in the same
  section may use `Author Year` alone.
- End every bullet with `<!-- F:<ID>-<n>-<nn> -->`, numbered 01, 02, ... in
  order, where `<ID>` is the task ID: for example `<!-- F:HV-3-07 -->`.
- A finding seen only second-hand (cited by a review; the primary source
  not read) is tagged `[secondary]` and also listed under Gaps with
  `<!-- S:<same finding ID> -->` on that line.
- Every number in the finding text must appear in its log row's quote. The
  citation year is the only exception. A number you calculated or converted
  needs a `derived` log row.
- Formula IDs in a draft are `<ID>-<n>a`, `<ID>-<n>b`, ... (the assembler
  renumbers them). Give formulas as the source states them. Every ID in the
  text has a Formulas row and every row is used in the text. Every variable
  is in your Terms table or in spec section 5. Do not add a row for a
  rearrangement of F1 to F22: name the F-number instead.
- Terms: every abbreviation you use that section 5 does not define gets a
  `new` row. A section 5 term you use is `reused`; one you must define
  differently is `clash`, with a note.
- Never write `BP`, `TTE`, `IF` for fasting, or `HR` for a hazard ratio.
- British spelling, plain direct English. No em dashes; en dashes only in
  number ranges (7–9 h).
- Markdown: link every URL, `[PMID <pmid>](https://...)` for a paper or
  `[<site or page title>](https://...)` for a web source; never leave a
  bare URL. Write every table separator row as `| --- |` cells, as in the
  template. `hkb check` runs markdownlint and fails on either.
- Never invent a number, author, year, title, DOI or PMID. If you cannot
  trace a finding to a source you read, leave it out or list it under Gaps.

## The evidence log

One JSON object per line, one line per finding, with the same ID as the
bullet's anchor. This example uses a real paper to show the format; cite it
only if it answers your question:

```json
{"id": "HV-1-01", "finding": "No further fat-free mass gain above a total protein intake of 1.62 g/kg/day.", "sources": [{"pmid": "28698222", "doi": "10.1136/bjsports-2017-097608", "url": null, "first_author": "Morton", "year": 2018, "title": "A systematic review, meta-analysis and meta-regression of the effect of protein supplementation on resistance training-induced gains in muscle mass and strength in healthy adults", "quote": "Protein supplementation beyond total protein intakes of 1.62 g/kg/day resulted in no further RET-induced gains in FFM.", "locator": "abstract"}], "grade": "Moderate", "tags": [], "kind": "reported", "derivation": null, "inputs": []}
```

- `quote`: copied, not retyped, from the text you read. Join passages that
  are not next to each other with ` ... `. It holds every number the bullet
  states.
- `locator`: `abstract`, a full-text section (`Results`), a table
  (`Table 2`), or the page URL for a web source.
- PMID and DOI sources need `first_author` (surname), `year` and `title` as
  the source gives them. Give both PMID and DOI when you have both.
- Web sources: `url` only, with `pmid` and `doi` null.
- A calculated number: `"kind": "derived"`,
  `"derivation": "0.75 / 0.30 = 2.5"`, `"inputs": ["0.75", "0.30"]`. The
  inputs must be in the quote.
- `grade` and `tags` match the bullet's grade and tags.

## Before you return

1. `uv run hkb fetch <ID> --draft <n>` fetches every source in your log.
   Never run `hkb fetch` with `--refresh`: it re-downloads every cached
   source, and an interrupted run leaves error records that other agents
   share.
2. `uv run hkb check <ID> --draft <n>` checks the draft and the log.
3. Fix every FAIL line: correct the quote or the number from the source,
   tag the finding `[secondary]` and list it under Gaps, or remove the
   finding and its log row. Never change a quote to something the source
   does not say. Rerun the check. A line with `N4-uncheckable` means the
   checker could not read the text your quote comes from, usually a
   paywalled full text. If the abstract or an open full text supports the
   finding, quote that instead. If only text the checker cannot read
   supports it, tag the finding `[secondary]` and add a Gaps line ending
   `<!-- S:<finding ID> -->` that says the full text could not be checked by
   script. Do not leave an N4-uncheckable finding untagged.

Return the summary the prompt's schema asks for, including any FAIL lines
still left.
