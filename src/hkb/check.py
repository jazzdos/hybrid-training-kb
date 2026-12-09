"""Run lint, cite and numbers together and write the report the reviewer reads."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from hkb.cite import check_citations
from hkb.config import Register, Spelling, TaskCard, task_paths
from hkb.evidence import load_rows
from hkb.lint import lint_notes
from hkb.numbers import check_numbers
from hkb.paths import TaskPaths
from hkb.report import FAIL, Issue, Report
from hkb.sources import SourceCache

MarkdownLint = Callable[[Path], list[Issue]]


def targets(card: TaskCard, paths: TaskPaths, draft: int | None) -> tuple[Path, list[Path]]:
    """The notes file (or section draft) and the evidence logs it is checked against."""
    if draft is None:
        return paths.notes, [paths.log_file(q.n) for q in card.questions]
    return paths.draft_file(draft), [paths.log_file(draft)]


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
    paths = paths or task_paths(card)
    notes_path, logs = targets(card, paths, draft)
    report = Report(card.id, "final" if draft is None else f"q{draft}")
    if not notes_path.exists():
        report.issues.append(
            Issue(FAIL, "check", "X1-missing", f"{notes_path.name} does not exist")
        )
    else:
        text = notes_path.read_text(encoding="utf-8")
        rows, log_issues = load_rows(logs, card.prefix)
        number_issues, results = check_numbers(text, rows, cache)
        report.issues = [
            *log_issues,
            *lint_notes(text, card, register, spelling, draft),
            *(markdownlint(notes_path) if markdownlint else []),
            *check_citations(text, rows, cache),
            *number_issues,
        ]
        report.rows = results
    report.write(paths.check_report(draft))
    return report
