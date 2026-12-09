from pathlib import Path

import pytest

from hkb.check import run_check
from hkb.config import Register, Spelling, TaskCard
from hkb.export import ExportError, export_task
from hkb.paths import TaskPaths
from hkb.report import FAIL, Issue, Report
from hkb.sources import SourceCache
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES, ROW_1, ROW_2, write_rows


def make_paths(tmp_path: Path) -> TaskPaths:
    return TaskPaths(
        notes=tmp_path / "n.md",
        log_dir=tmp_path / "n.log",
        work_dir=tmp_path / "n.work",
        report_file=tmp_path / "out" / "n.md",
        report_note=tmp_path / "out" / "n_covering_note.md",
    )


@pytest.fixture
def tp(tmp_path: Path) -> TaskPaths:
    paths = make_paths(tmp_path)
    paths.notes.write_text(GOOD_NOTES, encoding="utf-8")
    write_rows(paths.log_file(1), [ROW_1])
    write_rows(paths.log_file(2), [ROW_2])
    return paths


def write_note(paths: TaskPaths, words: int = 50) -> None:
    paths.covering_note.parent.mkdir(parents=True, exist_ok=True)
    paths.covering_note.write_text(" ".join(["word"] * words) + "\n", encoding="utf-8")


def test_check_final(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    report = run_check(card, register, spelling, cache, paths=tp)
    assert report.mode == "final" and report.fails == 0
    assert report.counts()["pass"] == 2
    assert tp.check_report(None).exists()


def test_check_draft(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    tp.draft_file(1).parent.mkdir(parents=True, exist_ok=True)
    tp.draft_file(1).write_text(GOOD_DRAFT_1, encoding="utf-8")
    report = run_check(card, register, spelling, cache, draft=1, paths=tp)
    assert report.mode == "q1" and report.fails == 0
    assert tp.check_report(1).exists()


def test_check_missing_notes(
    tmp_path: Path, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    report = run_check(card, register, spelling, cache, paths=make_paths(tmp_path))
    assert [i.code for i in report.issues] == ["X1-missing"]


def test_check_runs_every_check(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    text = GOOD_NOTES.replace("1863 participants", "1836 participants")
    tp.notes.write_text(text + "\nSleep \u2014 a lot.\n", encoding="utf-8")
    codes = {i.code for i in run_check(card, register, spelling, cache, paths=tp).issues}
    assert {"L14-dash", "N1-numbers"} <= codes


def test_export_strips_anchors(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    write_note(tp)
    report = run_check(card, register, spelling, cache, paths=tp)
    out, note = export_task(card, tp, report)
    text = out.read_text(encoding="utf-8")
    assert "<!--" not in text and "F:HV" not in text
    assert "[Moderate] (Morton et al. 2018" in text
    assert note.read_text(encoding="utf-8") == tp.covering_note.read_text(encoding="utf-8")


def test_export_refuses_fails_and_drafts(tp: TaskPaths, card: TaskCard) -> None:
    write_note(tp)
    failing = Report("HV", "final", issues=[Issue(FAIL, "lint", "L1-title", "x")])
    with pytest.raises(ExportError, match="1 FAIL"):
        export_task(card, tp, failing)
    with pytest.raises(ExportError, match="whole file"):
        export_task(card, tp, Report("HV", "q1"))


def test_export_needs_a_short_covering_note(tp: TaskPaths, card: TaskCard) -> None:
    with pytest.raises(ExportError, match="covering note first"):
        export_task(card, tp, Report("HV", "final"))
    write_note(tp, 201)
    with pytest.raises(ExportError, match="201 words"):
        export_task(card, tp, Report("HV", "final"))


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

    def lint(path: Path) -> list[Issue]:
        linted.append(path)
        return []

    run_check(card, register, spelling, cache, draft=1, paths=tp, markdownlint=lint)
    assert linted == [tp.draft_file(1)]
