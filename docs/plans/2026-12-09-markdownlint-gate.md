# Markdownlint gate in hkb check Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use kit:build-flow to execute this plan.

**Goal:** Make `hkb check` (and so `hkb export`) fail on any markdownlint error in a notes file or section draft, and tighten the agent instructions so the batch 1 lint problems and the `--refresh` mistake do not recur.

**Architecture:** A new module `src/hkb/mdlint.py` runs `bunx --bun markdownlint-cli2` with the repo's `.markdownlint.yaml` on one file (argument list, no shell, injected runner for tests) and turns each `path:line[:col] error MDnnn/name message` line into a FAIL issue with code `L15-markdownlint`. `run_check` takes an optional keyword-only `markdownlint` callable; the CLI passes the real one for `check` and `export`, and tests pass stubs. Export already refuses any report with a FAIL, so no export change is needed.

**Tech Stack:** Python 3.13, uv, pytest, ruff, mypy strict, bun (`bunx --bun markdownlint-cli2`, the same command `scripts/check.sh` runs).

**Background (why):** In rollout batch 1 (2026-12-09) the SC assembler wrote `|---|` table separators (13 MD060 errors) and the SM notes had 16 bare practitioner URLs (MD034). `hkb check` never ran markdownlint, so both reached export and were fixed by hand before commit. A section fixer in the HV close-out also ran `hkb fetch --refresh` by mistake and killed it part-way, leaving error records in the shared source cache.

Facts checked on 2026-12-09:

- `bunx --bun markdownlint-cli2 --config .markdownlint.yaml <file>` exits 0 when clean, 1 when it finds problems and 2 on an error (for example a missing config).
- Problems print one per line as `docs/x.md:17:451 error MD034/no-bare-urls Bare URL used [Context: "https://..."]`; some rules print no column (`docs/x.md:12 error MD022/...`).
- It lints a draft in a gitignored `.work/` folder when given the path.
- MD060 (table-column-style, default style `any`) infers each table's style from its first rows and flags rows that break it. A `|---|---|` separator under a one-character header lines up with the header, so the table reads as `aligned` and any wider row then fails (the SC failure: "Table pipe does not align with header for style \"aligned\""). A table that is compact throughout passes.
- Ruff 0.17 also formats Python code blocks in Markdown files, so a code block in this plan must be valid, ruff-formatted Python.
- `hkb check` currently passes all four committed tasks (HV, SM, SC, MO), and `scripts/check.sh` exits 0, so the new FAIL must find nothing in them.

---

## Task 1: Parse markdownlint output into issues

**Files:**

- Create: `src/hkb/mdlint.py`
- Test: `tests/test_mdlint.py`

**Step 1: Write the failing tests**

```python
import subprocess
from pathlib import Path

from hkb.mdlint import LINT_CODE, parse_markdownlint
from hkb.report import FAIL

SAMPLE = (
    "markdownlint-cli2 v0.24.2 (markdownlint v0.42.2)\n"
    "Finding: n.md\n"
    "Linting: 1 file(s)\n"
    "Summary: 3 error(s)\n"
    'n.md:17:451 error MD034/no-bare-urls Bare URL used [Context: "https://example.org/a"]\n'
    'n.md:260:1 error MD060/table-column-style Table column style [Table pipe is missing space to the right for style "compact"]\n'
    "n.md:12 error MD022/blanks-around-headings Headings should be surrounded by blank lines\n"
)


def test_parse_markdownlint_gives_one_fail_per_error_line() -> None:
    issues = parse_markdownlint(SAMPLE)
    assert [(i.level, i.check, i.code, i.line) for i in issues] == [
        (FAIL, "lint", LINT_CODE, 17),
        (FAIL, "lint", LINT_CODE, 260),
        (FAIL, "lint", LINT_CODE, 12),
    ]
    assert issues[0].message.startswith("MD034/no-bare-urls Bare URL used")


def test_parse_markdownlint_ignores_banner_and_summary_lines() -> None:
    assert parse_markdownlint("markdownlint-cli2 v0.24.2\nSummary: 0 error(s)\n") == []
```

(`subprocess` and `Path` are used by the Task 2 tests in the same file.)

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest -q tests/test_mdlint.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'hkb.mdlint'`

**Step 3: Write the minimal implementation**

`src/hkb/mdlint.py`:

```python
"""Run markdownlint on one notes file or draft, as scripts/check.sh does."""

from __future__ import annotations

import re
from typing import Final

from hkb.report import FAIL, Issue

LINT_CODE: Final = "L15-markdownlint"
_ERROR_LINE: Final = re.compile(
    r"^.+?:(?P<line>\d+)(?::\d+)? error (?P<rule>MD\d+/[\w-]+) (?P<message>.+)$"
)


def parse_markdownlint(output: str) -> list[Issue]:
    """Return one FAIL per error line of markdownlint-cli2 output."""
    issues: list[Issue] = []
    for raw in output.splitlines():
        match = _ERROR_LINE.match(raw.strip())
        if match:
            message = f"{match['rule']} {match['message']}"
            issues.append(Issue(FAIL, "lint", LINT_CODE, message, int(match["line"])))
    return issues
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q tests/test_mdlint.py`
Expected: 2 passed

## Task 2: Run markdownlint on one file

**Files:**

- Modify: `src/hkb/mdlint.py`
- Test: `tests/test_mdlint.py`

**Step 1: Write the failing tests** (append to `tests/test_mdlint.py`; add `import shutil`, `import pytest` and `markdownlint_issues` to the imports)

```python
def completed(code: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, stdout, stderr)


def test_markdownlint_issues_runs_bunx_in_the_file_folder(tmp_path: Path) -> None:
    calls: list[tuple[list[str], Path]] = []

    def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        calls.append((command, cwd))
        return completed(0)

    config = tmp_path / "lint.yaml"
    assert markdownlint_issues(tmp_path / "n.md", config, run=run) == []
    assert calls == [
        (["bunx", "--bun", "markdownlint-cli2", "--config", str(config), "n.md"], tmp_path)
    ]


def test_markdownlint_issues_reports_each_error(tmp_path: Path) -> None:
    issues = markdownlint_issues(
        tmp_path / "n.md",
        tmp_path / "lint.yaml",
        run=lambda command, cwd: completed(1, stderr=SAMPLE),
    )
    assert [i.line for i in issues] == [17, 260, 12]


@pytest.mark.parametrize(
    "result",
    [completed(2, stderr="Config file not found"), completed(1, stdout="garbled")],
    ids=["error-exit", "failure-without-error-lines"],
)
def test_markdownlint_issues_fails_when_the_linter_gives_no_error_lines(
    result: subprocess.CompletedProcess[str], tmp_path: Path
) -> None:
    issues = markdownlint_issues(tmp_path / "n.md", tmp_path / "lint.yaml", run=lambda c, d: result)
    assert [(i.level, i.code, i.line) for i in issues] == [(FAIL, LINT_CODE, None)]
    assert f"exited {result.returncode}" in issues[0].message


def test_markdownlint_issues_fails_when_bunx_cannot_run(tmp_path: Path) -> None:
    def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        raise FileNotFoundError("bunx")

    issues = markdownlint_issues(tmp_path / "n.md", tmp_path / "lint.yaml", run=run)
    assert [(i.level, i.code) for i in issues] == [(FAIL, LINT_CODE)]
    assert "could not run markdownlint" in issues[0].message


@pytest.mark.skipif(shutil.which("bunx") is None, reason="bunx is not installed")
def test_markdownlint_issues_finds_a_bare_url_with_the_real_linter(tmp_path: Path) -> None:
    note = tmp_path / "n.md"
    note.write_text("# Title\n\nSee https://example.org/page for more.\n", encoding="utf-8")
    config = Path(__file__).resolve().parents[1] / ".markdownlint.yaml"
    issues = markdownlint_issues(note, config)
    assert [(i.line, i.message.split()[0]) for i in issues] == [(3, "MD034/no-bare-urls")]
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest -q tests/test_mdlint.py`
Expected: FAIL with `ImportError: cannot import name 'markdownlint_issues'`

**Step 3: Write the minimal implementation** (add to `src/hkb/mdlint.py`; add `import subprocess`, `from collections.abc import Callable` and `from pathlib import Path`)

```python
TIMEOUT_SECONDS: Final = 120

type Runner = Callable[[list[str], Path], subprocess.CompletedProcess[str]]


def _run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, check=False, timeout=TIMEOUT_SECONDS
    )


def markdownlint_issues(path: Path, config: Path, *, run: Runner = _run) -> list[Issue]:
    """Lint one file with the repo's markdownlint config.

    Args:
        path: The notes file or section draft.
        config: The repo's `.markdownlint.yaml`.
        run: Runs the command in a folder; tests pass a stub.

    Returns:
        One FAIL per markdownlint error, or a single FAIL if the linter could not run.
    """
    # The file name, not the path: markdownlint-cli2 reads its arguments as globs.
    command = ["bunx", "--bun", "markdownlint-cli2", "--config", str(config), path.name]
    try:
        result = run(command, path.parent)
    except (OSError, subprocess.TimeoutExpired) as err:
        message = f"could not run markdownlint ({command[0]}): {err}"
        return [Issue(FAIL, "lint", LINT_CODE, message)]
    issues = parse_markdownlint(f"{result.stdout}\n{result.stderr}")
    if result.returncode == 0 or (result.returncode == 1 and issues):
        return issues
    output = (result.stderr or result.stdout).strip().splitlines()
    detail = output[-1] if output else "no output"
    message = f"markdownlint exited {result.returncode}: {detail}"
    return [Issue(FAIL, "lint", LINT_CODE, message)]
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q tests/test_mdlint.py`
Expected: 7 passed (the real-linter test runs where `bunx` is installed, as it is on this machine)

## Task 3: Run markdownlint in hkb check and hkb export

**Files:**

- Modify: `src/hkb/check.py` (signature of `run_check` and the `report.issues` list)
- Modify: `src/hkb/cli.py` (`cmd_check`, `cmd_export`, new `_markdownlint`)
- Test: `tests/test_check_export.py`, `tests/test_cli.py`

**Step 1: Write the failing tests**

Append to `tests/test_check_export.py`:

```python
MD034 = Issue(FAIL, "lint", "L15-markdownlint", "MD034/no-bare-urls Bare URL used", 3)


def test_check_reports_markdownlint_errors_and_export_refuses(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    linted: list[Path] = []

    def lint(path: Path) -> list[Issue]:
        linted.append(path)
        return [MD034]

    report = run_check(card, register, spelling, cache, paths=tp, markdownlint=lint)
    assert linted == [tp.notes]
    assert MD034 in report.issues and report.fails == 1
    write_note(tp)
    with pytest.raises(ExportError, match="1 FAIL"):
        export_task(card, tp, report)


def test_draft_check_lints_the_draft(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    tp.draft_file(1).parent.mkdir(parents=True, exist_ok=True)
    tp.draft_file(1).write_text(GOOD_DRAFT_1, encoding="utf-8")
    linted: list[Path] = []
    run_check(
        card,
        register,
        spelling,
        cache,
        draft=1,
        paths=tp,
        markdownlint=lambda path: linted.append(path) or [],
    )
    assert linted == [tp.draft_file(1)]
```

In `tests/test_cli.py`, keep every existing test offline: in the `repo` fixture, after the `_http` line, add

```python
    monkeypatch.setattr(cli, "_markdownlint", lambda: lambda path: [])
```

and append:

```python
def test_check_fails_on_markdownlint_error(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    write_task(repo)
    bare_url = Issue(FAIL, "lint", "L15-markdownlint", "MD034/no-bare-urls Bare URL used", 3)
    monkeypatch.setattr(cli, "_markdownlint", lambda: lambda path: [bare_url])
    assert cli.main(["check", "HV"]) == 1
    assert "L15-markdownlint line 3" in capsys.readouterr().out
```

(add `from hkb.report import FAIL, Issue` to the `tests/test_cli.py` imports if they are not there; reuse whatever `test_check_fails_on_em_dash` does to set up the task if `write_task` alone is not enough.)

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest -q tests/test_check_export.py tests/test_cli.py`
Expected: FAIL: `run_check() got an unexpected keyword argument 'markdownlint'`, and `cli` has no attribute `_markdownlint`

**Step 3: Write the minimal implementation**

`src/hkb/check.py`: add `from collections.abc import Callable`, then

```python
MarkdownLint = Callable[[Path], list[Issue]]


def run_check(
    card: TaskCard,
    register: Register,
    spelling: Spelling,
    cache: SourceCache,
    draft: int | None = None,
    paths: TaskPaths | None = None,
    *,
    markdownlint: MarkdownLint | None = None,
) -> Report:
```

and in the issue list, directly after `*lint_notes(...),`, add the element `*(markdownlint(notes_path) if markdownlint else []),`.

`src/hkb/cli.py`: add `from functools import partial`, `from hkb.check import MarkdownLint` (with the existing `run_check, targets` import) and `from hkb.mdlint import markdownlint_issues`, then

```python
def _markdownlint() -> MarkdownLint:
    return partial(markdownlint_issues, config=repo_root() / ".markdownlint.yaml")
```

and pass `markdownlint=_markdownlint()` to `run_check` in both `cmd_check` and `cmd_export`.

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`
Expected: all pass (178 before this plan plus the new tests)

## Task 4: Agent instructions

**Files:**

- Modify: `.claude/agents/section-researcher.md` ("Rules for findings" list and "Before you return")
- Modify: `.claude/agents/notes-assembler.md` (step 5, the register)
- Modify: `.claude/agents/section-fixer.md` ("What each FAIL code needs" table and "Before you return")
- Test: `tests/test_agents.py`

**Step 1: Write the failing tests** (append to `tests/test_agents.py`)

```python
NO_REFRESH = "Never run `hkb fetch` with `--refresh`"


@pytest.mark.parametrize("name", ["section-researcher", "section-fixer"])
def test_fetching_agents_never_refresh_the_cache(name: str) -> None:
    assert NO_REFRESH in load(name)[1]


@pytest.mark.parametrize("name", ["section-researcher", "notes-assembler"])
def test_writers_use_lint_clean_tables_and_links(name: str) -> None:
    body = load(name)[1]
    assert "`| --- |`" in body
    assert "bare URL" in body


def test_fixer_knows_the_markdownlint_code() -> None:
    assert "`L15-markdownlint`" in load("section-fixer")[1]
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest -q tests/test_agents.py`
Expected: 5 new tests FAIL (phrases missing)

**Step 3: Edit the agent files**

`.claude/agents/section-researcher.md`, add to "Rules for findings" (after the British spelling bullet):

```markdown
- Markdown: link every URL, `[PMID <pmid>](https://...)` for a paper or
  `[<site or page title>](https://...)` for a web source; never leave a
  bare URL. Write every table separator row as `| --- |` cells, as in the
  template. `hkb check` runs markdownlint and fails on either.
```

and add to "Before you return", after step 1:

```markdown
   Never run `hkb fetch` with `--refresh`: it re-downloads every cached
   source, and an interrupted run leaves error records that other agents
   share.
```

`.claude/agents/notes-assembler.md`, add to step 5 (after the Formulas bullet):

```markdown
   - Write the separator rows as `| --- |` cells
     (`| --- | --- | --- | --- |` for Terms, five cells for Formulas),
     never `|---|`. Never leave a bare URL anywhere in the file: link it
     or wrap it in `<...>`. `hkb check` runs markdownlint and fails on
     either.
```

`.claude/agents/section-fixer.md`, add a row to the "What each FAIL code needs" table, after the `X1` row:

```markdown
| `L15-markdownlint` | Fix the Markdown the rule names: wrap a bare URL in `<...>` or make it a link (MD034), write each table separator cell as three hyphens with a space either side (MD060), and so on. Change formatting only, never the words of a finding. |
```

(No literal pipe characters in this row: a `|` inside a table cell, even in backticks, splits the cell.)

and add to "Before you return", before the fetch sentence:

```markdown
Never run `hkb fetch` with `--refresh`: it re-downloads every cached
source, and an interrupted run leaves error records that other agents
share.
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q tests/test_agents.py`
Expected: all pass

## Task 5: Verify against the real notes

**Step 1:** Run: `scripts/check.sh`
Expected: exit 0; ruff, ruff format, mypy and pytest clean; markdownlint `Summary: 0 issues`.

**Step 2:** Run each of `uv run hkb check HV`, `uv run hkb check SM`, `uv run hkb check SC`, `uv run hkb check MO`
Expected: each prints `check: 0 FAIL` (the four files already lint clean) and no `L15-markdownlint` line.

**Step 3:** Prove the gate fires on both batch 1 problems. In a `mktemp -d` folder outside the repo, write `t.md` with the lines `# Title`, blank, `See https://example.org/page.`, blank, `| a | b |`, `|---|---|`, `| 10000 | 2 |`, and run `markdownlint_issues` on it with the repo's `.markdownlint.yaml` in a one-line `uv run python -c`. Expected: an `L15-markdownlint` FAIL naming MD034/no-bare-urls on line 3 and one naming MD060/table-column-style on line 7. Delete the folder afterwards.

Agent definitions load at session start: the batch 2 rollout must run in a Claude Code session started after this merges.
