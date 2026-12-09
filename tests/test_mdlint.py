import fcntl
import shutil
import subprocess
from pathlib import Path

import pytest

from hkb import mdlint
from hkb.mdlint import LINT_CODE, markdownlint_issues, parse_markdownlint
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


def test_run_holds_the_lock_while_the_linter_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lock_file = tmp_path / "lint.lock"
    monkeypatch.setattr(mdlint, "_lock_path", lambda: lock_file)
    held_during_run: list[bool] = []

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        with lock_file.open("a") as other:
            try:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                held_during_run.append(True)
            else:
                held_during_run.append(False)
        return completed(0)

    monkeypatch.setattr(mdlint.subprocess, "run", fake_run)
    mdlint._run(["x"], tmp_path)
    assert held_during_run == [True]
    # Released afterwards, so the next run is not blocked.
    with lock_file.open("a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
