import shutil
from pathlib import Path
from typing import Final

import pytest
import yaml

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


def test_hv_question_6_is_synthesis() -> None:
    card = load_task("HV")
    assert card.questions[5].title == "Writing the autoregulation rule"
    assert card.questions[5].synthesis is True
    assert [q.synthesis for q in card.questions[:5]] == [False] * 5


# The confirmed synthesis questions (decision 0006); every other question runs in parallel.
SYNTHESIS: Final = {"HV": (6,), "SM": (7,), "MO": (7,), "SL": (7,), "SO": (5,), "MH": (7,)}


@pytest.mark.parametrize("tid", TASK_IDS)
def test_card_tags_only_the_confirmed_synthesis_questions(tid: str) -> None:
    tagged = tuple(q.n for q in load_task(tid).questions if q.synthesis)
    assert tagged == SYNTHESIS.get(tid, ())


def test_synthesis_must_be_a_bool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shutil.copytree(Path(__file__).resolve().parents[1] / "config", tmp_path / "config")
    card_file = tmp_path / "config" / "tasks" / "hv.yaml"
    data = yaml.safe_load(card_file.read_text(encoding="utf-8"))
    data["questions"][5]["synthesis"] = "yes"
    card_file.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setenv("HKB_REPO_ROOT", str(tmp_path))
    with pytest.raises(ValueError, match=r"HV.*question 6"):
        load_task("HV")
