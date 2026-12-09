from pathlib import Path

import pytest

from hkb.config import TASK_IDS, load_task, task_paths
from tests.spec import spec_cards

SPEC = spec_cards()


def _norm(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.parametrize("tid", TASK_IDS)
def test_card_matches_spec(tid: str) -> None:
    card = load_task(tid)
    spec = SPEC[tid]
    assert card.id == tid
    assert card.prefix == spec["prefix"] == tid
    assert card.title == spec["title"]
    assert card.export_path == spec["file"]
    assert [q.title for q in card.questions] == spec["questions"]
    assert [q.n for q in card.questions] == list(range(1, len(card.questions) + 1))
    assert all(q.text for q in card.questions)
    assert _norm(card.out_of_scope) == spec["out_of_scope"]
    assert (_norm(card.context) if card.context else None) == spec["context"]


def test_groups() -> None:
    groups = {load_task(t).export_path.split("/")[0]: load_task(t).group for t in TASK_IDS}
    assert groups == {
        "Strongman knowledge base": "strongman",
        "Mobility knowledge base": "mobility",
        "Nutrition baseline knowledge base": "nutrition_baseline",
        "Nutrition plan knowledge base": "nutrition_plan",
        "Sleep knowledge base": "sleep",
        "Mental knowledge base": "mental",
        "Social knowledge base": "social",
    }


def test_hv_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path))
    card = load_task("hv")
    paths = task_paths(card)
    assert paths.notes.parts[-3:] == ("research", "sleep", "recovery_monitoring_thresholds.md")
    assert paths.log_dir.name == "recovery_monitoring_thresholds.log"
    assert paths.report_file == (
        tmp_path.resolve()
        / "reports"
        / "Sleep knowledge base"
        / "recovery_monitoring_thresholds.md"
    )


def test_unknown_task() -> None:
    with pytest.raises(ValueError):
        load_task("XX")
