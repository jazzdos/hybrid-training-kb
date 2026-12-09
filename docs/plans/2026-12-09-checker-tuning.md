# Checker Tuning Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use kit:build-flow to execute this plan.

**Goal:** Fix the three checker and workflow gaps found in rollout batches 2
and 3, approved by Jarrod on 2026-12-09 before batch 4 (ME, MH, SO).

**Architecture:** Two changes in the `hkb` package and one in the
`research-task` workflow. (1) Quote matching ignores the `_x_` and `^x^`
sub- and superscript markup that the PubMed tool adds and Europe PMC text
lacks. (2) A source with a PMID or DOI and also a URL gets its URL record
fetched too, and the quote check falls back to that record when the PMID or
DOI record lacks the quote. (3) `hkb check` flags a `[secondary]` finding
whose quote and numbers passed against the fetched text (INFO
`N5-secondary-pass`), and the workflow ends with a close-out step: a fresh
fetch and check, then one narrow section-fixer pass for any FAIL lines and
any stale `[secondary]` tags, then a recheck, before export. No agent file
changes, so the running session can use the result without a restart.

**Tech Stack:** Python 3 (`src/hkb`, pytest, ruff, mypy), the workflow
script in plain JavaScript (`.claude/workflows/research-task.js`, tested
under node by `tests/test_workflow.py`).

**Evidence for each fix:**

- NA-1-14: the log quote held `VO_2_max_` (PubMed tool rendering); the cached
  Europe PMC abstract reads `VO 2 max`, so `hkb check` failed N2-quote once
  the source was finally fetched. NT-1-07 (`g·kg^-1^·d^-1^`) and YG Q1
  (`I^2^`) hit the same mismatch.
- SL-1-01: the 7 h figure is in the cached AASM PDF (`url:8c9c99672eca7bf5`),
  but the log row also gives PMID 25979105, `SourceRef.key` resolves the
  PMID first, and that abstract lacks the figure, so the finding is
  UNCHECKABLE.
- NA: 12 findings, and YG-4-10, kept `[secondary]` tags and "could not be
  fetched" Gaps lines after their sources were cached and passed. The
  reviewer skips `[secondary]` findings, so the NA-1-14 quote error was only
  found by a manual re-fetch at close-out.

**Out of scope:** the verify-fix snapshot wording in `section-fixer.md`, the
files over 100 KB, and any change to agent definitions.

Run every command from the worktree root
`/Users/jarrodbaker/Documents/hybrid-training-kb/.worktrees/checker-tuning`.

---

## Task 1: Quote matching ignores PubMed sub- and superscript markup

**Files:**

- Modify: `src/hkb/textnorm.py` (`squash`, plus a new module constant)
- Test: `tests/test_textnorm.py`, `tests/test_numbers.py`

**Step 1: Write the failing tests**

Add to `tests/test_textnorm.py`:

```python
def test_squash_drops_pubmed_sub_and_superscript_markup() -> None:
    assert squash("and modestly increased VO_2_max_.") == squash("and modestly increased VO 2 max.")
    assert squash("1.6 g·kg^-1^·d^-1^") == squash("1.6 g·kg -1 ·d -1")
    assert squash("I^2^ = 62.2%") == squash("I 2 = 62.2%")
```

Add to `tests/test_numbers.py` (it already imports `copy`, `load_rows`,
`check_numbers`, `SourceCache`, `GOOD_NOTES`, `ROW_1`, `ROW_2`,
`morton_record` and `write_rows`):

```python
def test_pubmed_markup_in_quote_matches_plain_fetched_text(tmp_path: Path) -> None:
    record = morton_record()
    record["abstract"] += " Training also modestly increased VO 2 max."
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["quote"] += " ... Training also modestly increased VO_2_max_."
    statuses, codes = run(tmp_path, rows=[row, ROW_2], record=record)
    assert statuses["HV-1-01"] == "PASS" and "N2-quote" not in codes
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_textnorm.py::test_squash_drops_pubmed_sub_and_superscript_markup tests/test_numbers.py::test_pubmed_markup_in_quote_matches_plain_fetched_text -q`
Expected: 2 failed (the squashed strings differ; HV-1-01 is FAIL with N2-quote).

**Step 3: Implement**

In `src/hkb/textnorm.py`, add below `_MIDDLE_DOT_DECIMAL`:

```python
# The PubMed tool renders subscripts as _2_ and superscripts as ^2^; Europe
# PMC text has neither, so containment checks drop the markers.
_SUB_SUP_MARKUP = re.compile(r"[_^]")
```

and replace `squash` with:

```python
def squash(text: str) -> str:
    """Normalise, drop whitespace and _ ^ sub/superscript markers, casefold."""
    return re.sub(r"\s+", "", _SUB_SUP_MARKUP.sub("", normalise(text))).casefold()
```

`squash` is only used by `src/hkb/numbers.py` for quote containment, so no
other check changes behaviour. `extract_numbers` is untouched.

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_textnorm.py tests/test_numbers.py -q`
Expected: all pass.

---

## Task 2: A source's URL record is fetched as well as its PMID or DOI record

**Files:**

- Modify: `src/hkb/evidence.py` (`SourceRef`: new `url_key`, `key` uses it)
- Modify: `src/hkb/sources.py` (`fetch_sources`)
- Test: `tests/test_evidence.py`, `tests/test_sources.py`

**Step 1: Write the failing tests**

Add to `tests/test_evidence.py`, with `import hashlib` added to the imports
and `SourceRef` added to `from hkb.evidence import load_rows`:

```python
def test_url_key() -> None:
    url = "https://example.org/guideline.pdf"
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    both = SourceRef("25979105", None, url, None, None, None, "q", "abstract")
    assert both.key == "pmid:25979105" and both.url_key == f"url:{digest}"
    web = SourceRef(None, None, url, None, None, None, "q", url)
    assert web.key == web.url_key == f"url:{digest}"
    plain = SourceRef("25979105", None, None, None, None, None, "q", "abstract")
    assert plain.url_key is None
```

Add to `tests/test_sources.py`:

```python
def test_fetch_sources_also_fetches_the_url_of_a_pmid_source(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path)
    both = ref(pmid="28698222", url="https://example.org/guideline.html")
    assert fetch_sources([both], cache, make_http()) == {
        "ok": 2,
        "not_found": 0,
        "error": 0,
        "cached": 0,
    }
    assert both.url_key is not None
    page = cache.get(both.url_key)
    assert page is not None and "7 or more hours" in page["page_text"]
    assert fetch_sources([both], cache, make_http())["cached"] == 2
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_evidence.py::test_url_key tests/test_sources.py::test_fetch_sources_also_fetches_the_url_of_a_pmid_source -q`
Expected: 2 failed (`SourceRef` has no `url_key`).

**Step 3: Implement**

In `src/hkb/evidence.py`, replace the `key` property of `SourceRef` with:

```python
@property
def url_key(self) -> str | None:
    """Cache key of the URL record, or None when the source has no URL."""
    if not self.url:
        return None
    return "url:" + hashlib.sha1(self.url.encode("utf-8")).hexdigest()[:16]


@property
def key(self) -> str:
    if self.pmid:
        return f"pmid:{self.pmid}"
    if self.doi:
        return f"doi:{self.doi.lower()}"
    return self.url_key or "url:" + hashlib.sha1(b"").hexdigest()[:16]
```

(The last line keeps the old key for a source with no PMID, DOI or URL.)

In `src/hkb/sources.py`, add `import dataclasses` with the other imports and
add above `fetch_sources`:

```python
def _with_url_records(refs: Iterable[SourceRef]) -> Iterator[SourceRef]:
    """Each source, then a URL-only copy when it has a URL besides its PMID or DOI."""
    for ref in refs:
        yield ref
        if ref.url_key is not None and ref.url_key != ref.key:
            yield dataclasses.replace(ref, pmid=None, doi=None)
```

and change the loop header in `fetch_sources` from `for ref in refs:` to
`for ref in _with_url_records(refs):`. Change the existing
`from collections.abc import Iterable` to
`from collections.abc import Iterable, Iterator`.

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_evidence.py tests/test_sources.py -q`
Expected: all pass.

---

## Task 3: The quote check falls back to the URL record

**Files:**

- Modify: `src/hkb/numbers.py` (`check_numbers`)
- Test: `tests/test_numbers.py`

**Step 1: Write the failing tests**

Add to `tests/test_numbers.py`:

```python
PDF_URL = "https://example.org/statement.pdf"
PDF_SENTENCE = "Adults should sleep 7 or more hours per night on a regular basis."


def pdf_row() -> dict[str, Any]:
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["url"] = PDF_URL
    row["sources"][0]["quote"] += " ... " + PDF_SENTENCE
    return row


def pdf_record(key: str) -> dict[str, Any]:
    record = morton_record()
    record.update(
        key=key,
        source_url=PDF_URL,
        pmid=None,
        doi=None,
        abstract="",
        page_text=record["abstract"] + " " + PDF_SENTENCE,
    )
    return record


def test_quote_found_in_the_url_record_passes(tmp_path: Path) -> None:
    write_rows(tmp_path / "q.jsonl", [pdf_row(), ROW_2])
    loaded, problems = load_rows([tmp_path / "q.jsonl"], "HV")
    assert problems == []
    url_key = loaded[0].sources[0].url_key
    assert url_key is not None
    cache = SourceCache(tmp_path / "cache")
    cache.put(morton_record())
    cache.put(pdf_record(url_key))
    issues, results = check_numbers(GOOD_NOTES, loaded, cache)
    statuses = {r.id: r.status for r in results}
    assert statuses["HV-1-01"] == "PASS"
    assert "N2-quote" not in [i.code for i in issues]


def test_quote_missing_from_both_records_still_fails(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path, rows=[pdf_row(), ROW_2])
    assert statuses["HV-1-01"] == "FAIL" and "N2-quote" in codes
```

(`run` caches only the Morton PMID record, so the second test has no URL
record to fall back to.)

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_numbers.py::test_quote_found_in_the_url_record_passes tests/test_numbers.py::test_quote_missing_from_both_records_still_fails -q`
Expected: the first fails (HV-1-01 is FAIL); the second passes already.

**Step 3: Implement**

In `src/hkb/numbers.py`, in `check_numbers`, replace

```python
            status, note = _quote_status(ref, cache.get(ref.key))
```

with

```python
            status, note = _quote_status(ref, cache.get(ref.key))
            if status != PASS and ref.url_key is not None and ref.url_key != ref.key:
                # The quote may come from a hosted copy (a PDF) logged as the URL.
                alt, _ = _quote_status(ref, cache.get(ref.url_key))
                if alt == PASS:
                    status, note = PASS, ""
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_numbers.py -q`
Expected: all pass.

---

## Task 4: `hkb check` flags a `[secondary]` finding that passed (N5)

**Files:**

- Modify: `src/hkb/numbers.py` (`check_numbers`, the final status block)
- Test: `tests/test_numbers.py`

The fixture finding HV-2-01 in `GOOD_NOTES` is tagged `[secondary]` (log
tags `["secondary"]`) and passes, so it now produces one INFO line. Three
existing assertions expect an empty code list and must change to expect
exactly that line: `test_good`, `test_unicode_minus_in_claim_and_quote`
(`codes == []` at about line 60) and the test at about line 112
(`statuses["HV-2-01"] == "PASS" and codes == []`).

**Step 1: Write the failing tests and update the three assertions**

Add to `tests/test_numbers.py`:

```python
def test_secondary_finding_that_passes_gets_an_n5_info_line(tmp_path: Path) -> None:
    write_rows(tmp_path / "q.jsonl", [ROW_1, ROW_2])
    loaded, _ = load_rows([tmp_path / "q.jsonl"], "HV")
    cache = SourceCache(tmp_path / "cache")
    cache.put(morton_record())
    issues, _ = check_numbers(GOOD_NOTES, loaded, cache)
    n5 = [i for i in issues if i.code == "N5-secondary-pass"]
    assert [(i.level, i.finding) for i in n5] == [("INFO", "HV-2-01")]


def test_unfetched_secondary_finding_gets_no_n5_line(tmp_path: Path) -> None:
    _, codes = run(tmp_path, fetched=False)
    assert "N5-secondary-pass" not in codes
```

Change the three assertions named above from `codes == []` (or the `[]` in
`test_good`'s expected tuple) to `codes == ["N5-secondary-pass"]`.

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_numbers.py -q`
Expected: the new N5 test and the three updated assertions fail.

**Step 3: Implement**

In `src/hkb/numbers.py`, replace the final `else:` branch

```python
        else:
            status = PASS
```

with

```python
        else:
            status = PASS
            if "secondary" in row.tags:
                message = (
                    "tagged [secondary], but its quotes and numbers passed against the "
                    "fetched text; keep the tag only if the finding reports something "
                    "second-hand"
                )
                issues.append(_issue(INFO, "N5-secondary-pass", message, bullet.line, row.id))
```

**Step 4: Run the whole suite**

Run: `uv run pytest -q`
Expected: all pass. If a test in `tests/test_check_export.py` or
`tests/test_cli.py` compares full check output for `GOOD_NOTES`, update it
to include the one N5 INFO line for HV-2-01; INFO lines do not change the
counts or the exit code.

---

## Task 5: The workflow ends with a close-out check and fix before export

**Files:**

- Modify: `.claude/workflows/research-task.js` (`CHECK_SCHEMA`,
  `checkPrompt`, a new `closeoutPrompt`, the main flow before export)
- Test: `tests/test_workflow.py` (harness stub and new tests)

**Step 1: Extend the test harness and write the failing tests**

In `tests/test_workflow.py`, in `HARNESS`, change the check stub's return
object to include the scenario's N5 lines for that label:

```javascript
      fail_lines: failing ? ['FAIL lint L1-title: x'] : [], uncheckable_lines: [],
      secondary_pass_lines: (scenario.secondary_pass || {})[label] || [],
```

Add a `secondary_pass: dict[str, list[str]] | None = None` parameter to
`run()` and put `"secondary_pass": secondary_pass or {}` in `scenario`.

Add the tests:

```python
N5_LINE = "INFO numbers N5-secondary-pass line 9 [HV-1-02]: tagged [secondary], but x"


def test_closeout_check_runs_before_export(tmp_path: Path) -> None:
    labels, data = run(
        tmp_path, must_fix=[{"where": "w", "problem": "p", "evidence": "e", "fix": "f"}]
    )
    assert labels.index("check:closeout") < labels.index("export")
    assert "fix:closeout" not in labels
    assert data["result"]["exported"] is True


def test_stale_secondary_lines_get_one_closeout_fix(tmp_path: Path) -> None:
    labels, data = run(tmp_path, secondary_pass={"check:closeout": [N5_LINE]})
    i = labels.index("fix:closeout")
    assert labels[i - 1] == "check:closeout" and labels[i + 1] == "recheck:closeout"
    assert labels[-1] == "export"
    prompt = next(c["prompt"] for c in data["calls"] if c["label"] == "fix:closeout")
    assert N5_LINE in prompt and "[secondary]" in prompt and "hkb fetch" in prompt


def test_closeout_fail_lines_get_a_fix_and_then_export(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:closeout"])
    assert ["check:closeout", "fix:closeout", "recheck:closeout", "export"] == labels[-4:]
    assert data["result"]["exported"] is True


def test_no_export_when_the_closeout_recheck_fails(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:closeout", "recheck:closeout"])
    assert "export" not in labels
    assert data["result"]["stopped_after"] == "close-out"
    assert data["result"]["exported"] is False


def test_check_prompt_collects_n5_lines() -> None:
    assert "N5-secondary-pass" in source() and "secondary_pass_lines" in source()
```

Existing tests that assert an exact label sequence ending in `"export"`
must now expect `"check:closeout"` immediately before `"export"`; update
each one that fails for that reason only.

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: the five new tests fail (no `check:closeout` call).

**Step 3: Implement**

In `.claude/workflows/research-task.js`:

1. In `CHECK_SCHEMA.properties` add `secondary_pass_lines: LINES` (leave
   `required` unchanged, so a missing field reads as none).

2. In `checkPrompt`, change the "Copy every output line" sentence to:

   ```javascript
   'Report the exit code of each command. Copy every output line that starts with "FAIL" into fail_lines, every line that contains "N4-uncheckable" into uncheckable_lines, and every line that contains "N5-secondary-pass" into secondary_pass_lines, verbatim.',
   ```

3. Add after `exportPrompt`:

   ```javascript
   function closeoutPrompt(check) {
     const parts = [
       `Task ${ID}, close-out fix. File: ${P.notes}. Evidence log: ${P.log_dir}/ (every q<n>.jsonl). Source cache: ${P.sources_dir}.`,
       'A fresh `hkb fetch` has just run, so sources that timed out earlier may now be cached and checked. Fix only what is listed below and change nothing else. Do not run `hkb fetch`.',
     ]
     if (check.fail_lines.length) {
       parts.push(
         `FAIL lines from \`uv run hkb check ${ID}\`:\n${check.fail_lines.join('\n')}\nWhere a quote differs from the fetched text only in formatting, rewrite it in the fetched text's form with the same words.`,
       )
     }
     const stale = check.secondary_pass_lines || []
     if (stale.length) {
       parts.push(
         `These findings are tagged [secondary], but their quotes and numbers now pass against the fetched text:\n${stale.join('\n')}\nFor each one: if the finding reports what its cited source itself says, remove [secondary] from the bullet and "secondary" from its log row's tags, and delete its S-anchored Gaps line; keep any real caveat on that line (for example "abstract only") as a plain Gaps line with no S anchor and no fetch claim. If it genuinely reports something second-hand (for example a primary study's number seen through a review), keep the tag and the S anchor and delete only stale fetch or timeout wording. List every finding ID you changed in changed.`,
       )
     }
     parts.push(`Then rerun \`uv run hkb check ${ID}\` and return what is left.`)
     parts.push(scratchLine('fix-closeout'))
     return parts.join('\n\n')
   }
   ```

4. Replace the block from `phase(PHASES.export)` down to (not including)
   `const exported = await agent(exportPrompt(...` with:

   ```javascript
   phase(PHASES.export)
   let closeoutFix = null
   const closeout = await runCheck(null, 'check:closeout', PHASES.export)
   if (closeout) final.check = closeout
   const staleSecondary = (closeout && closeout.secondary_pass_lines) || []
   if (closeout && (closeout.check_exit !== 0 || staleSecondary.length)) {
     closeoutFix = await agent(closeoutPrompt(closeout), {
       label: 'fix:closeout',
       phase: PHASES.export,
       agentType: 'section-fixer',
       model: 'sonnet',
       effort: 'high',
       schema: FIX_SCHEMA,
     })
     if (closeoutFix && closeoutFix.not_applied && closeoutFix.not_applied.length) {
       log(`close-out fix: ${closeoutFix.not_applied.length} item(s) not applied: ${closeoutFix.not_applied.join(' | ')}`)
       notApplied.push(...closeoutFix.not_applied)
     }
     final.check = await runCheck(null, 'recheck:closeout', PHASES.export)
     if (!final.check || final.check.check_exit !== 0) {
       log('FAIL lines remain after the close-out fix; not exporting.')
       return {
         task: ID,
         stopped_after: 'close-out',
         sections,
         assembled,
         review,
         final_check: final.check,
         exported: false,
         fixes: final.fixes,
         verify,
         verify_fix: verifyFix,
         closeout_fix: closeoutFix,
         not_applied: notApplied,
         should_fix_gaps: shouldFixGaps,
         fail_lines: final.check ? final.check.fail_lines : [],
       }
     }
   }
   ```

   and add `closeout_fix: closeoutFix,` to the final returned object after
   `verify_fix: verifyFix,`.

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: all pass.

---

## Task 6: Full gate

**Step 1:** Run `scripts/check.sh`.
Expected: exit 0 (ruff, ruff format, mypy, pytest, markdownlint all clean).

**Step 2:** Record the change in `AGENTS.md` under Status: one sentence
after the pilot-tuning sentence, "Checker tuning after batch 3
(`docs/plans/2026-12-09-checker-tuning.md`): quote matching ignores PubMed
sub/superscript markup, URL records back up PMID and DOI quotes, and a
close-out step clears stale [secondary] tags before export." Rerun
`scripts/check.sh` (markdownlint covers `AGENTS.md`).
