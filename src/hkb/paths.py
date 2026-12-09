"""Where the repo, its config and the data root live."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_CHECKOUT = Path(__file__).resolve().parents[2]


def repo_root() -> Path:
    return Path(os.environ.get("HKB_REPO_ROOT", str(_CHECKOUT))).expanduser().resolve()


def config_dir() -> Path:
    return repo_root() / "config"


def data_root() -> Path:
    default = "~/data/hybrid-training-kb"
    return Path(os.environ.get("HKB_DATA_ROOT", default)).expanduser().resolve()


def sources_dir() -> Path:
    return data_root() / "raw" / "sources"


@dataclass(frozen=True)
class TaskPaths:
    notes: Path
    log_dir: Path
    work_dir: Path
    report_file: Path
    report_note: Path

    def log_file(self, question: int) -> Path:
        return self.log_dir / f"q{question}.jsonl"

    def draft_file(self, question: int) -> Path:
        return self.work_dir / f"q{question}.md"

    def check_report(self, draft: int | None) -> Path:
        name = "check_report.json" if draft is None else f"q{draft}_check.json"
        return self.work_dir / name

    @property
    def covering_note(self) -> Path:
        return self.work_dir / "covering_note.md"
