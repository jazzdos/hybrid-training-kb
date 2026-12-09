"""Issues found by the checks, per-finding results and the JSON report."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from hkb.fileio import write_text_atomic

FAIL = "FAIL"
WARN = "WARN"
INFO = "INFO"


@dataclass(frozen=True)
class Issue:
    level: str
    check: str
    code: str
    message: str
    line: int | None = None
    finding: str | None = None

    def render(self) -> str:
        where = f" line {self.line}" if self.line is not None else ""
        fid = f" [{self.finding}]" if self.finding else ""
        return f"{self.level} {self.check} {self.code}{where}{fid}: {self.message}"


@dataclass(frozen=True)
class RowResult:
    id: str
    status: str
    notes: tuple[str, ...] = ()


@dataclass
class Report:
    task: str
    mode: str
    issues: list[Issue] = field(default_factory=list)
    rows: list[RowResult] = field(default_factory=list)

    @property
    def fails(self) -> int:
        return sum(1 for i in self.issues if i.level == FAIL)

    def counts(self) -> dict[str, int]:
        statuses = [r.status for r in self.rows]
        return {
            "fail": self.fails,
            "warn": sum(1 for i in self.issues if i.level == WARN),
            "findings": len(self.rows),
            "pass": statuses.count("PASS"),
            "uncheckable": statuses.count("UNCHECKABLE"),
            "numbers_fail": statuses.count("FAIL"),
        }

    def to_json(self) -> str:
        payload = {
            "task": self.task,
            "mode": self.mode,
            "counts": self.counts(),
            "issues": [asdict(i) for i in self.issues],
            "rows": [asdict(r) for r in self.rows],
        }
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    def write(self, path: Path) -> None:
        write_text_atomic(path, self.to_json())
