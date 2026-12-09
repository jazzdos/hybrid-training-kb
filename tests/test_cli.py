import json
import os
import shutil
from pathlib import Path

import pytest
import yaml

from hkb import cli
from hkb.report import FAIL, Issue
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES, ROW_1, ROW_2, make_card, write_rows
from tests.test_sources import make_http

REAL_CONFIG = Path(__file__).resolve().parents[1] / "config"
BASE = Path("docs/research/sleep")
STEM = "recovery_monitoring_thresholds"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REAL_CONFIG, root / "config")
    card = make_card()
    data = {
        "id": card.id,
        "prefix": card.prefix,
        "title": card.title,
        "export_path": card.export_path,
        "questions": [{"n": q.n, "title": q.title, "text": q.text} for q in card.questions],
        "out_of_scope": card.out_of_scope,
    }
    (root / "config" / "tasks" / "hv.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setenv("HKB_REPO_ROOT", str(root))
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path / "data"))
    monkeypatch.setattr(cli, "_http", make_http)
    monkeypatch.setattr(cli, "_markdownlint", lambda: lambda path: [])
    return root


def write_task(root: Path, notes: str = GOOD_NOTES) -> Path:
    base = root / BASE
    base.mkdir(parents=True, exist_ok=True)
    (base / f"{STEM}.md").write_text(notes, encoding="utf-8")
    write_rows(base / f"{STEM}.log" / "q1.jsonl", [ROW_1])
    write_rows(base / f"{STEM}.log" / "q2.jsonl", [ROW_2])
    return base


def test_card(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["card", "hv"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["id"] == "HV" and [q["n"] for q in data["questions"]] == [1, 2]
    assert data["paths"]["notes"] == str(BASE / f"{STEM}.md")
    assert data["paths"]["log_dir"] == str(BASE / f"{STEM}.log")
    assert data["spec"] == "docs/handoffs/handoff_2026-12-07_research_tasks.md"


def test_card_marks_synthesis_questions(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    shutil.copy(REAL_CONFIG / "tasks" / "hv.yaml", repo / "config" / "tasks" / "hv.yaml")
    assert cli.main(["card", "hv"]) == 0
    questions = json.loads(capsys.readouterr().out)["questions"]
    assert [q["synthesis"] for q in questions] == [False] * 5 + [True]


def test_fetch_check_export(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = write_task(repo)
    assert cli.main(["fetch", "HV"]) == 0
    assert "pmid:28698222" in (repo / "data" / "SOURCES.md").read_text(encoding="utf-8")
    for command in ("lint", "cite", "numbers", "check"):
        assert cli.main([command, "HV"]) == 0, command
    assert (base / f"{STEM}.work" / "check_report.json").exists()
    assert cli.main(["export", "HV"]) == 1
    assert "covering note first" in capsys.readouterr().out
    (base / f"{STEM}.work" / "covering_note.md").write_text("Sections 1 and 2.\n", encoding="utf-8")
    assert cli.main(["export", "HV"]) == 0
    exported = Path(os.environ["HKB_DATA_ROOT"]) / "reports" / "Sleep knowledge base" / f"{STEM}.md"
    assert exported.exists()


def test_check_fails_on_em_dash(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_task(repo, GOOD_NOTES.replace("may see more benefit.", "may see \u2014 more benefit."))
    assert cli.main(["fetch", "HV"]) == 0
    assert cli.main(["check", "HV"]) == 1
    assert "L14-dash" in capsys.readouterr().out


def test_draft_check(repo: Path) -> None:
    base = write_task(repo)
    (base / f"{STEM}.work").mkdir(exist_ok=True)
    (base / f"{STEM}.work" / "q1.md").write_text(GOOD_DRAFT_1, encoding="utf-8")
    assert cli.main(["fetch", "HV", "--draft", "1"]) == 0
    assert cli.main(["check", "HV", "--draft", "1"]) == 0


def test_usage_errors(repo: Path) -> None:
    assert cli.main(["check", "XX"]) == 2
    assert cli.main(["check", "HV", "--draft", "9"]) == 2
    assert cli.main(["lint", "HV"]) == 2  # notes file not written yet


def test_check_fails_on_markdownlint_error(
    repo: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    write_task(repo)
    bare_url = Issue(FAIL, "lint", "L15-markdownlint", "MD034/no-bare-urls Bare URL used", 3)
    monkeypatch.setattr(cli, "_markdownlint", lambda: lambda path: [bare_url])
    assert cli.main(["fetch", "HV"]) == 0
    assert cli.main(["check", "HV"]) == 1
    assert "L15-markdownlint line 3" in capsys.readouterr().out
