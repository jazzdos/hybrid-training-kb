"""Load the section 5 register, the spelling list and the task cards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from hkb.paths import TaskPaths, config_dir, data_root, repo_root

TASK_IDS = ("SM", "SC", "MO", "YG", "NB", "NM", "NT", "NA", "SL", "HV", "ME", "MH", "SO")
SPEC_RELPATH = "docs/handoffs/handoff_2026-12-07_research_tasks.md"


@dataclass(frozen=True)
class Question:
    n: int
    title: str
    text: str
    # The workflow runs a synthesis question after the card's other questions and gives it their drafts.
    synthesis: bool = False


@dataclass(frozen=True)
class TaskCard:
    id: str
    prefix: str
    title: str
    export_path: str
    questions: tuple[Question, ...]
    out_of_scope: str
    context: str | None = None

    @property
    def group(self) -> str:
        folder = self.export_path.split("/")[0]
        return folder.removesuffix(" knowledge base").lower().replace(" ", "_")

    @property
    def stem(self) -> str:
        return Path(self.export_path).stem


@dataclass(frozen=True)
class Banned:
    pattern: re.Pattern[str]
    message: str


@dataclass(frozen=True)
class Register:
    abbreviations: frozenset[str]
    reserved: frozenset[str]
    formulas: dict[str, str]
    banned: tuple[Banned, ...]
    allowed_acronyms: frozenset[str]

    @property
    def known_terms(self) -> frozenset[str]:
        return self.abbreviations | self.reserved


@dataclass(frozen=True)
class Spelling:
    us_to_uk: dict[str, str]
    ize_exceptions: frozenset[str]


def _load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_register() -> Register:
    data = _load_yaml(config_dir() / "register_section5.yaml")
    return Register(
        abbreviations=frozenset(str(a) for a in data["abbreviations"]),
        reserved=frozenset(str(s) for s in data["reserved_symbols"]),
        formulas={str(k): str(v) for k, v in data["formulas"].items()},
        banned=tuple(Banned(re.compile(b["pattern"]), b["message"]) for b in data["banned"]),
        allowed_acronyms=frozenset(str(a) for a in data["allowed_acronyms"]),
    )


def load_spelling() -> Spelling:
    data = _load_yaml(config_dir() / "british_spelling.yaml")
    return Spelling(
        us_to_uk={str(k): str(v) for k, v in data["us_to_uk"].items()},
        ize_exceptions=frozenset(str(w) for w in data["ize_exceptions"]),
    )


def _load_question(task_id: str, q: dict[str, Any]) -> Question:
    n = int(q["n"])
    synthesis = q.get("synthesis", False)
    if not isinstance(synthesis, bool):
        raise ValueError(f"task {task_id} question {n}: synthesis must be true or false")
    return Question(n, str(q["title"]), str(q["text"]).strip(), synthesis)


def load_task(task_id: str) -> TaskCard:
    tid = task_id.upper()
    if tid not in TASK_IDS:
        raise ValueError(f"unknown task {task_id!r}; expected one of {', '.join(TASK_IDS)}")
    data = _load_yaml(config_dir() / "tasks" / f"{tid.lower()}.yaml")
    context = data.get("context")
    return TaskCard(
        id=str(data["id"]),
        prefix=str(data["prefix"]),
        title=str(data["title"]),
        export_path=str(data["export_path"]),
        questions=tuple(_load_question(tid, q) for q in data["questions"]),
        out_of_scope=str(data["out_of_scope"]).strip(),
        context=str(context).strip() if context else None,
    )


def task_paths(card: TaskCard) -> TaskPaths:
    base = repo_root() / "docs" / "research" / card.group
    report_dir = data_root() / "reports" / card.export_path.split("/")[0]
    return TaskPaths(
        notes=base / f"{card.stem}.md",
        log_dir=base / f"{card.stem}.log",
        work_dir=base / f"{card.stem}.work",
        report_file=report_dir / f"{card.stem}.md",
        report_note=report_dir / f"{card.stem}_covering_note.md",
    )
