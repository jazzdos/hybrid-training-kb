# Close-out Precision and Checker Fixes Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use kit:build-flow to execute this plan.

**Goal:** Stop the close-out step from stripping correct [secondary] tags,
let findings write a negative number normally, stop finding IDs being read
as numbers, and make the covering note's Checks line true.

**Architecture:** `hkb check` flags a passing [secondary] finding (INFO
`N5-secondary-pass`) only when its S-anchored Gaps line blames a failed
fetch, so findings that are second-hand by design are never offered to the
close-out fixer. The quote's number set gains the negative reading of a
spaced minus ("- 0.94"), which only ever allows more, and finding IDs are
stripped before numbers are extracted. The research-task workflow's
close-out prompt names the second-hand cases to keep, and its export prompt
builds the Checks line from the final check.

**Tech Stack:** Python 3 (`src/hkb`, pytest, ruff, mypy), plain JavaScript
workflow (`.claude/workflows/research-task.js`, tested under node by
`tests/test_workflow.py`).

Background, rollout batch 4 (2026-12-09): N5 fired on 30 findings across
the 13 notes files and every one was correctly tagged [secondary] (studies
seen through a review, numbers from a news release). The close-out fixer
wrongly removed six of the tags (MH-3-09 to MH-3-12, SO-1-17, SO-2-14).
Every stale tag cleared in batch 3 had a Gaps line saying the source could
not be fetched or timed out; none of the 30 correct ones does. Europe PMC
renders minus signs as "- 0.94", so findings had to copy "g = - 0.35".
"ME-2-04" in a bullet made N1 read "4" as a number. Covering notes said
"0 UNCHECKABLE (1 confirmed by the reviewer)", because the reviewer's
counts were from review time.

---

## Task 1: Spaced minus signs and finding IDs in number extraction

**Files:**

- Modify: `src/hkb/textnorm.py`
- Test: `tests/test_textnorm.py`

**Step 1: Write the failing tests**

In `tests/test_textnorm.py`, add `spaced_negatives` to the import from
`hkb.textnorm`, then add:

```python
def test_spaced_negatives() -> None:
    assert spaced_negatives("the mean effect was - 0.94 (95 %CI: -1.45 - -0.43)") == {"-0.94"}
    text = "g = − 0.35 (95% CI − 0.55, − 0.14)"
    assert spaced_negatives(text) == {"-0.35", "-0.55", "-0.14"}
    assert spaced_negatives("-0.94 and 1.6-2.2") == set()


def test_finding_ids_are_not_numbers() -> None:
    assert extract_numbers("see ME-2-04 and MH-3-15 (HV-1)") == set()
    assert extract_numbers("2-4 sets in SO-1-17") == {"2", "4"}
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_textnorm.py -q`
Expected: FAIL (ImportError for `spaced_negatives`).

**Step 3: Implement**

In `src/hkb/textnorm.py`:

1. Add `from hkb.config import TASK_IDS` below the stdlib imports.
   `hkb.config` imports only `hkb.paths`, yaml and the stdlib, so there is
   no cycle; confirm with `uv run python -c "import hkb.textnorm"`.
2. Add this entry at the end of `_STRIP_BEFORE_NUMBERS`:

   ```python
   re.compile(rf"\b(?:{'|'.join(TASK_IDS)})-\d+-\d+\b")
   ```

   (Formula IDs such as `HV-1` are already skipped by `_NUMBER`; finding
   IDs such as `ME-2-04` leaked their last part.)
3. Add below `_YEAR`:

   ```python
   # Europe PMC often renders a minus sign as "- 0.94", with a space; a
   # finding may close it up as -0.94.
   _SPACED_MINUS = re.compile(
       r"(?<![\w.])-\s+(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![A-Za-z0-9_])"
   )
   ```

4. Add after `extract_numbers`:

   ```python
   def spaced_negatives(text: str) -> set[str]:
       """Negative readings of numbers written with a space after the minus, as in '- 0.94'."""
       return {canonical("-" + number) for number in _SPACED_MINUS.findall(_stripped(text))}
   ```

Do not change `extract_numbers` or `_NUMBER`: a range such as "18 - 254"
must still extract as 18 and 254.

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_textnorm.py -q`
Expected: all pass.

## Task 2: Workflow close-out and export prompts

**Files:**

- Modify: `.claude/workflows/research-task.js` (`exportPrompt`, `closeoutPrompt`)
- Test: `tests/test_workflow.py` (harness stub and new tests)

**Step 1: Extend the harness and write the failing tests**

In `tests/test_workflow.py`, in `HARNESS`, change the check stub's return
(the branch for labels starting with 'check' or 'recheck') so a scenario
can make findings UNCHECKABLE:

```javascript
    const unch = (scenario.uncheckable || {})[label] || []
    return {
      fetch_exit: 0, fetch_summary: '', check_exit: failing ? 1 : 0,
      counts: { fail: failing ? 1 : 0, warn: 0, findings: 3, pass: 3 - unch.length, uncheckable: unch.length, numbers_fail: 0 },
      fail_lines: failing ? ['FAIL lint L1-title: x'] : [], uncheckable_lines: unch,
      secondary_pass_lines: (scenario.secondary_pass || {})[label] || [],
    }
```

Add an `uncheckable: dict[str, list[str]] | None = None` parameter to
`run()` and put `"uncheckable": uncheckable or {}` in `scenario`. Then add:

```python
def export_prompt(data: dict[str, Any]) -> str:
    return next(str(c["prompt"]) for c in data["calls"] if c["label"] == "export")


def test_checks_line_without_uncheckable_findings(tmp_path: Path) -> None:
    _, data = run(tmp_path)
    prompt = export_prompt(data)
    assert "Checks: 3 findings, 3 PASS, 0 UNCHECKABLE.\n" in prompt + "\n"
    assert "confirmed by the reviewer" not in prompt and "At review time" not in prompt


def test_checks_line_names_the_uncheckable_findings(tmp_path: Path) -> None:
    line = "INFO numbers N4-uncheckable line 9 [HV-1-02]: pmid:1 could not be fetched (error)"
    _, data = run(tmp_path, uncheckable={"check:closeout": [line]})
    prompt = export_prompt(data)
    assert "Checks: 3 findings, 2 PASS, 1 UNCHECKABLE (HV-1-02)." in prompt
    assert "At review time the reviewer confirmed 0 UNCHECKABLE finding(s)" in prompt


def test_closeout_prompt_keeps_second_hand_tags(tmp_path: Path) -> None:
    _, data = run(tmp_path, secondary_pass={"check:closeout": [N5_LINE]})
    prompt = next(c["prompt"] for c in data["calls"] if c["label"] == "fix:closeout")
    for phrase in ("press release", "through another source", "When unsure, keep the tag"):
        assert phrase in prompt
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: the three new tests fail; all others pass.

**Step 3: Implement**

In `.claude/workflows/research-task.js`:

1. Add above `exportPrompt`:

   ```javascript
   function checksLine(check, review) {
     const c = check.counts
     const head = `Checks: ${c.findings} findings, ${c.pass} PASS, ${c.uncheckable} UNCHECKABLE`
     if (!c.uncheckable) return `${head}.`
     const ids = [...new Set((check.uncheckable_lines || []).map((l) => (l.match(/\[([A-Z]{2}-\d+-\d+)\]/) || [])[1]).filter(Boolean))]
     const which = ids.length ? ` (${ids.join(', ')})` : ''
     return `${head}${which}. At review time the reviewer confirmed ${review.uncheckable_confirmed} UNCHECKABLE finding(s) against their sources and could not confirm ${review.uncheckable_failed}.`
   }
   ```

2. In `exportPrompt`, replace the `const line = ...` statement with
   `const line = checksLine(check, review)`. Remove `const c = check.counts`
   from `exportPrompt` if nothing else there uses it. `review` is never
   null at export (the workflow stops earlier when the review is missing).

3. In `closeoutPrompt`, replace the whole `parts.push(...)` call inside
   `if (stale.length) { ... }` with:

   ```javascript
       parts.push(
         `These findings are tagged [secondary], and their Gaps line says a source could not be fetched, but their quotes and numbers now pass against the fetched text:\n${stale.join('\n')}\nFor each one, decide whether the tag still applies. Keep [secondary], its log tag and its S anchor, and delete only the fetch or timeout wording from its Gaps line, when the cited source is a news or press release, media statement, commentary, magazine article, forum post, summary page or reader's notes, or when the finding reports a study, document or figure through another source (wording such as "X reports that study Y found", "as reported by" or "as tabulated by"). Otherwise, when the finding reports what its cited paper's own abstract or full text says, remove [secondary] from the bullet and "secondary" from its log row's tags, and delete its S-anchored Gaps line; keep any real caveat on that line (for example "abstract only") as a plain Gaps line with no S anchor and no fetch claim. When unsure, keep the tag. List every finding ID you changed in changed.`,
       )
   ```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: all pass, including the existing close-out tests.

## Task 3: Numbers checker uses spaced minus signs and a precise N5

Depends on Task 1 (`spaced_negatives`).

**Files:**

- Modify: `src/hkb/numbers.py` (`check_numbers`, a new `_gap_lines`)
- Test: `tests/test_numbers.py`

**Step 1: Write the failing tests and update three assertions**

The fixture finding HV-2-01 (`tests/conftest.py`) is tagged [secondary] and
its Gaps line is "The 0.75 kg figure is checked against the abstract
only." That line does not blame a fetch, so after this task HV-2-01 no
longer gets an N5 line. Change these three assertions in
`tests/test_numbers.py` back to expecting no issue codes:

- `test_good`: expected tuple ends in `[]` instead of `["N5-secondary-pass"]`.
- `test_unicode_minus_in_claim_and_quote`: `codes == []`.
- `test_derived_row_checks_inputs`, first assertion: `codes == []`.

Add below `SECTION_2_CLAIM`:

```python
FETCH_GAP_NOTES = GOOD_NOTES.replace(
    "The 0.75 kg figure is checked against the abstract only.",
    "The Morton 2018 record could not be fetched by the checker (read timeout).",
)
```

Change `test_secondary_finding_that_passes_gets_an_n5_info_line` to call
`check_numbers(FETCH_GAP_NOTES, loaded, cache)`, and change
`test_unfetched_secondary_finding_gets_no_n5_line` to
`run(tmp_path, notes=FETCH_GAP_NOTES, fetched=False)`. Then add:

```python
def test_second_hand_secondary_finding_gets_no_n5_line(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path)
    assert statuses["HV-2-01"] == "PASS" and "N5-secondary-pass" not in codes


def minus_case(tmp_path: Path, source_text: str) -> tuple[dict[str, str], list[str]]:
    record = morton_record()
    record["abstract"] += " " + source_text
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["quote"] += " ... " + source_text
    notes = GOOD_NOTES.replace(
        "1863 participants. [Moderate]",
        "1863 participants. Older adults had a mean effect of -0.94. [Moderate]",
        1,
    )
    return run(tmp_path, notes=notes, rows=[row, ROW_2], record=record)


def test_claim_may_close_up_a_spaced_minus_in_the_quote(tmp_path: Path) -> None:
    statuses, codes = minus_case(tmp_path, "Older adults had a mean effect of - 0.94.")
    assert statuses["HV-1-01"] == "PASS" and "N1-numbers" not in codes


def test_claim_cannot_add_a_minus_the_quote_lacks(tmp_path: Path) -> None:
    statuses, codes = minus_case(tmp_path, "Older adults had a mean effect of 0.94.")
    assert statuses["HV-1-01"] == "FAIL" and "N1-numbers" in codes
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_numbers.py -q`
Expected: failures in the three updated assertions,
`test_second_hand_secondary_finding_gets_no_n5_line` and
`test_claim_may_close_up_a_spaced_minus_in_the_quote`.

**Step 3: Implement**

In `src/hkb/numbers.py`:

1. Add `import re`, change the notes import to
   `from hkb.notes import GAP_ANCHOR_RE, Bullet, parse`, and import
   `spaced_negatives` from `hkb.textnorm` with the others.
2. Add below `UNCHECKABLE`:

   ```python
   # A Gaps line that blames a failed fetch marks a [secondary] tag used as a
   # timeout workaround, which a later passing check makes stale.
   _FETCH_FAILURE = re.compile(r"fetch|timed?[ -]?out|\b503\b|could not be reached", re.I)
   ```

3. Add after `_bullets`:

   ```python
   def _gap_lines(text: str) -> dict[str, str]:
       """Each S-anchored finding ID mapped to the text of its Gaps line."""
       out: dict[str, str] = {}
       for section in parse(text).numbered:
           block = section.block("Gaps")
           if block is None:
               continue
           for line in block.text.splitlines():
               for fid in GAP_ANCHOR_RE.findall(line):
                   out[fid] = line
       return out
   ```

   (`src/hkb/lint.py` reads `section.block("Gaps").text` the same way.)
4. In `check_numbers`, add `gap_lines = _gap_lines(text)` after
   `bullets = _bullets(text)`, and change
   `quoted |= extract_numbers(ref.quote)` to
   `quoted |= extract_numbers(ref.quote) | spaced_negatives(ref.quote)`.
5. Replace the final branch's N5 block with:

   ```python
           else:
               status = PASS
               if "secondary" in row.tags and _FETCH_FAILURE.search(gap_lines.get(row.id, "")):
                   message = (
                       "tagged [secondary] and its Gaps line says a source could not be "
                       "fetched, but its quotes and numbers now pass against the fetched "
                       "text; remove the tag unless the finding reports something second-hand"
                   )
                   issues.append(_issue(INFO, "N5-secondary-pass", message, bullet.line, row.id))
   ```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`
Expected: all pass. If a test in `tests/test_check_export.py` or
`tests/test_cli.py` expected the HV-2-01 N5 line, change it to expect none;
change no other behaviour.

## Task 4: Full gate and AGENTS.md status line

**Files:**

- Modify: `AGENTS.md`

**Step 1:** Run `scripts/check.sh` from the worktree root. Expected: exit 0
(ruff, ruff format, mypy, pytest, markdownlint). Fix any ruff, format or
mypy complaint in the files Tasks 1 to 3 changed without changing
behaviour, and any markdownlint issue in this plan file.

**Step 2:** In `AGENTS.md`, under `## Status`, add this sentence at the end
of the paragraph, wrapped under 80 characters like the rest:
"Close-out precision after batch 4
(`docs/plans/2026-12-10-closeout-precision.md`): N5 flags a passing
[secondary] finding only when its Gaps line blames a failed fetch, findings
may close up a spaced minus, finding IDs are not read as numbers, and the
covering note's Checks line comes from the final check."

**Step 3:** Rerun `scripts/check.sh`. Expected: exit 0.
