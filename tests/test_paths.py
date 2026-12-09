from pathlib import Path

import pytest

from hkb import paths
from hkb.fileio import write_text_atomic


def test_env_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HKB_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path / "data"))
    assert paths.repo_root() == (tmp_path / "repo").resolve()
    assert paths.config_dir() == (tmp_path / "repo" / "config").resolve()
    assert paths.sources_dir() == (tmp_path / "data" / "raw" / "sources").resolve()


def test_default_repo_root_is_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HKB_REPO_ROOT", raising=False)
    assert (paths.repo_root() / "pyproject.toml").exists()


def test_task_paths_helpers(tmp_path: Path) -> None:
    tp = paths.TaskPaths(
        notes=tmp_path / "n.md",
        log_dir=tmp_path / "n.log",
        work_dir=tmp_path / "n.work",
        report_file=tmp_path / "r.md",
        report_note=tmp_path / "r_note.md",
    )
    assert tp.log_file(3) == tmp_path / "n.log" / "q3.jsonl"
    assert tp.draft_file(3) == tmp_path / "n.work" / "q3.md"
    assert tp.check_report(None) == tmp_path / "n.work" / "check_report.json"
    assert tp.check_report(2) == tmp_path / "n.work" / "q2_check.json"
    assert tp.covering_note == tmp_path / "n.work" / "covering_note.md"


def test_write_text_atomic_creates_parents(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "c.txt"
    write_text_atomic(target, "hello")
    write_text_atomic(target, "again")
    assert target.read_text(encoding="utf-8") == "again"
    assert [p.name for p in target.parent.iterdir()] == ["c.txt"]
