"""Write the finished notes file and covering note under the spec's filenames."""

from __future__ import annotations

from pathlib import Path

from hkb.config import TaskCard
from hkb.fileio import write_text_atomic
from hkb.notes import ANY_ANCHOR_RE
from hkb.paths import TaskPaths
from hkb.report import Report

NOTE_WORD_LIMIT = 200


class ExportError(Exception):
    pass


def export_task(card: TaskCard, paths: TaskPaths, report: Report) -> tuple[Path, Path]:
    if report.mode != "final":
        raise ExportError("export needs a check of the whole file, not a section draft")
    if report.fails:
        raise ExportError(
            f"{report.fails} FAIL issues remain; fix them and rerun hkb check {card.id}"
        )
    if not paths.notes.exists():
        raise ExportError(f"{paths.notes} does not exist")
    if not paths.covering_note.exists():
        raise ExportError(f"write the covering note first: {paths.covering_note}")
    note = paths.covering_note.read_text(encoding="utf-8")
    words = len(note.split())
    if words > NOTE_WORD_LIMIT:
        raise ExportError(f"the covering note is {words} words; the limit is {NOTE_WORD_LIMIT}")
    lines = paths.notes.read_text(encoding="utf-8").splitlines()
    clean = "\n".join(ANY_ANCHOR_RE.sub("", line) for line in lines) + "\n"
    if "<!--" in clean:
        raise ExportError("the notes contain an HTML comment that is not a finding anchor")
    write_text_atomic(paths.report_file, clean)
    write_text_atomic(paths.report_note, note)
    return paths.report_file, paths.report_note
