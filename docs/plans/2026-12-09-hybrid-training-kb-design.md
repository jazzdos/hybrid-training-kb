# hybrid-training-kb design

Approved by Jarrod, 2026-12-09, in a kit:brainstorming session. Spec:
`docs/handoffs/handoff_2026-12-07_research_tasks.md`.

## Goal

Produce the 13 research-notes files the spec defines (SM, SC, MO, YG, NB,
NM, NT, NA, SL, HV, ME, MH, SO), each 50 to 100 KB, in the spec's skeleton,
with every finding graded and cited, no invented number or citation, and a
symbol and formula register per file. Deliver each under the spec's exact
filename with a covering note of 200 words or fewer.

## Decisions

| Topic | Choice | Record |
| --- | --- | --- |
| Verification | Tier C: scripts plus one Opus reviewer per file. Tier A offered as an optional pass after all 13. | decision 0001 |
| Term register | Spec section 5 list; GLOSSARY.md is not available. | decision 0002 |
| Agent split | One research agent per question. | decision 0003 |
| Location | New repo on the research-code profile; codename `hybrid-training-kb` registered in standards 5b9ad37. | this document |
| Rollout | HV pilot end to end, review with Jarrod, then the other 12 in batches. | this document |

## Inputs and connectors

Tested live on 2026-12-09:

- PubMed connector: search, metadata with abstracts, PMC full text, ID
  conversion. Primary index. It shows as switched off for the home folder
  in `claude mcp list`; confirm it is on for this repo before the pilot.
- Scholar Gateway: full-text passages from Wiley journals, with DOI and a
  retraction flag. Wiley only, so no BJSM or Sports Medicine.
- Web search and page fetch: position stands, guidelines, device pages,
  practitioner sources.
- Crossref, OpenAlex, Europe PMC, NCBI E-utilities and Semantic Scholar
  answer without keys. Requests identify as a generic client with no email
  address.

Not used: Exa and Tavily (need keys, duplicate web search), Biomni Lab,
Google Drive, the `deep-research` skill (no evidence log or PubMed
discipline) and `gemini-worker` (an unchecked second model).

## Reuse from other projects

Patterns are copied and adapted; no file is used as-is.

| Source | Reused for |
| --- | --- |
| `ENVR3310/misc/tools/extract_gate.py` | Number check logic: numbers in a bullet must appear in the cited text after normalising. Needs a Unicode minus, ranges, single digits and a cached-source lookup instead of PDF pages. |
| `env-health/.claude/workflows/envhealth-gapfill.js` | Shared PubMed tool-loading preamble for workflow agents, schema-typed agent output. |
| `env-health/.claude/agents/evidence-finder.md` | Required fields for the evidence log (CI, k, n, design, population, PMID and DOI). |
| `meta-geospatial/.claude/workflows/extract-practices.js` | Per-stage model pinning; its Haiku `quote-checker` is kept for the optional tier A pass. |
| `ENVR3310/.claude/skills/literature-review/scripts/verify_citations.py` | DOI normalising only. |
| standards `.markdownlint.yaml` | Markdown lint config (already copied). |

`claim-verifier` and `extraction-verifier` are not used under tier C. They
are the tools for the optional tier A pass.

## 1. Repo layout

```text
hybrid-training-kb/
  AGENTS.md, CLAUDE.md, README.md
  pyproject.toml, .python-version        uv, ruff, mypy, pytest -q
  .markdownlint.yaml
  config/
    register_section5.yaml               spec section 5 as data
    tasks/<id>.yaml                      the 13 task cards as data
  src/hkb/                               fetch, cite, numbers, lint, export, check
  tests/                                 offline, on saved API responses
  .claude/
    workflows/research-task.js
    agents/section-researcher.md         Sonnet 5.5, high effort
    agents/notes-reviewer.md             Opus 5.5, xhigh effort
  data/SOURCES.md                        tracked, written by hkb fetch
  docs/
    handoffs/handoff_2026-12-07_research_tasks.md
    decisions/0001 to 0003
    plans/
    research/<group>/<file>.md           the notes
    research/<group>/<file>.log/q<n>.jsonl   evidence logs
    research/<group>/<file>.work/q<n>.md     section drafts before assembly

~/data/hybrid-training-kb/
  raw/sources/<source-id>.json           fetched abstracts, full texts, pages
  reports/<spec folder>/<spec file>.md   exports under the spec's names
```

- Task cards and section 5 are data, so prompts and the linter read the
  same source.
- Full texts stay out of git under their publisher licences;
  `data/SOURCES.md` records URL, licence, fetch date and checksum, with CRS
  marked n/a.
- Evidence logs are tracked.
- Each finding bullet carries a hidden anchor (`<!-- F:HV-3-07 -->`) that
  ties it to its log row. The export strips anchors.
- The spec copy in `docs/handoffs/` stays verbatim and is excluded from
  markdownlint (45 table and list style errors as received).

## 2. The `hkb` command

Each subcommand exits non-zero on any FAIL and writes a JSON report.

**Evidence log row:** finding ID, finding text, the numbers it states,
source IDs (PMID, DOI or URL), the verbatim quote, a locator (abstract, PMC
section, table or page URL), grade, tags, and a kind: `reported` (a number
taken from the source) or `derived` (worked out by the agent, with formula
and inputs; the inputs are checked instead of the result).

1. `hkb fetch <task>`: fetches every source in the logs, independently of
   the research agents. PMID: NCBI abstract, then PMC or Europe PMC
   open-access full text. DOI: Crossref and OpenAlex metadata, then any
   open-access location. URL: page text. Writes the cache and
   `data/SOURCES.md`. Rate-limited.
2. `hkb cite <file>`: per citation, PMID and DOI resolve to the same paper;
   title, first author and year match the citation as written (year within
   one, for online-first dates); not retracted per PubMed publication type,
   OpenAlex or Crossref.
3. `hkb numbers <file>`: per finding, PASS when the bullet's numbers appear
   in the log quote and the quote appears in the fetched text, after
   normalising minus signs, decimal points, thin spaces and whitespace.
   FAIL on a mismatch. UNCHECKABLE when the source text could not be
   fetched.
4. `hkb lint <file>`: the spec skeleton; exactly one grade per finding;
   tags well formed; every `[secondary]` finding also under Gaps; full
   citation at first use per section; section 5 banned, reserved and clash
   rules; the task's formula prefix; register complete in both directions;
   British spelling from a word list; no em dashes, en dashes only in
   number ranges.
5. `hkb export <task>`: refuses a file with any FAIL, strips anchors,
   writes the file under the spec's name and the covering note.

`hkb check <task>` runs lint, cite and numbers together and writes the
report the reviewer reads.

## 3. Research workflow

`research-task.js` runs one task. The main session reads
`config/tasks/<id>.yaml` and passes the card in.

| Phase | Agents | Model | Work |
| --- | --- | --- | --- |
| Research | one per question, parallel | Sonnet 5.5, high | Writes `q<n>.md` and `q<n>.jsonl`, saving as it goes. Newest meta-analysis or position stand first; PubMed, then Scholar Gateway, then the web; 8 to 12 searches. Gets spec sections 2 to 7, the card, its question and the out-of-scope list. |
| Check | one runner | Haiku 5.5, low | Runs `hkb fetch` and `hkb check` in the foreground and returns the reports. |
| Fix | one per failing section | Sonnet 5.5, high | Corrects each FAIL against its source, downgrades it to `[secondary]` and Gaps, or removes it. Recheck. Two rounds at most. |
| Assemble | one | Sonnet 5.5, high | Joins sections, writes the header block, merges registers, renumbers formula IDs, replaces duplicated findings with cross-references. |
| Review | one | Opus 5.5, xhigh | Reads the file, the check report and the UNCHECKABLE list. Checks UNCHECKABLE findings against their sources; grading against the use-the-lower-grade rule; scope; Inferences adding facts; newer evidence departing from older position stands; depth against 50 to 100 KB. Returns must-fix and should-fix items. Does not edit. |
| Final fix | one | Sonnet 5.5, high | Applies must-fix items and reruns the check. |
| Note and export | one | Sonnet 5.5 | Writes the covering note and runs `hkb export`. |

About 10 to 18 agent runs per task. Runs on lux, because the claude.ai
connectors are tied to this account.

## 4. Failure handling

| Failure | Handling |
| --- | --- |
| Agent crash or timeout | Sections are saved as written. Resume with `resumeFromRunId`. A section still missing goes under Gaps and in the covering note. |
| Connector down or rate-limited | Fall back to the Europe PMC API through page fetch, then web search. If searching stops working, follow spec section 7.3. |
| Source text not fetchable | UNCHECKABLE, sent to the reviewer. The covering note gives counts: findings, PASS, UNCHECKABLE checked by the reviewer. |
| Rounding or unit conversion | Numbers are written as the source states them. Conversions use the `derived` kind. |
| Retracted source | FAIL. Remove the finding, or keep it only as a note that the paper was retracted. |
| FAILs left after two fix rounds | Must-fix items for the reviewer. Export refuses any remaining FAIL. |

Not covered under tier C: a finding that claims more than its quote. Only
the reviewer reads for it. The optional tier A pass covers it with a Haiku
quote check on every finding and three-vote `claim-verifier` checks on the
claims the plans depend on.

## 5. Testing, pilot, rollout and close-out

- **Tooling:** test-first through kit:build-flow on `feature/hkb-tooling`,
  offline tests on saved API responses. Known-bad cases include a real PMID
  that points to the wrong paper (PMID 29191882 is a Science news item, not
  the protein meta-analysis at PMID 28698222), a retracted paper found
  during the build, a Unicode minus, a range, a derived number, an em dash,
  a US spelling and a banned term. Then kit:verify and kit:finish-branch;
  merging needs Jarrod's go-ahead.
- **Smoke test:** one HV question through Research and Check only.
- **Pilot:** all of HV, then a review with Jarrod covering size and depth
  per section, FAIL and UNCHECKABLE counts, register quality and the
  autoregulation rule HV proposes. Prompts and scripts are tuned after it.
- **Rollout:** one workflow per task, three or four at once: SM, SC, MO;
  YG, NB, NM; NT, NA, SL; ME, MH, SO.
- **Close-out per task:** notes and logs committed to main as docs; the
  export and covering note attached as work products; the spec's section 9
  table ticked.
- **After all 13:** offer the optional tier A pass.

## Open items for the plan

- The humanizer skill scans for en dashes; this project allows them in
  number ranges.
- Confirm the PubMed connector is on for this repo before the smoke test.
- Pick a real retracted paper for the retraction test fixture.
- Decide whether the workflow reads task cards itself or receives them as
  arguments; check the workflow-authoring reference.
