"""The evidence log: one JSON object per finding, one JSONL file per question."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hkb.notes import GRADES, TAGS
from hkb.report import FAIL, Issue

KINDS = ("reported", "derived")
ID_RE = re.compile(r"^([A-Z]{2})-(\d+)-(\d+)$")


@dataclass(frozen=True)
class SourceRef:
    pmid: str | None
    doi: str | None
    url: str | None
    first_author: str | None
    year: int | None
    title: str | None
    quote: str
    locator: str

    @property
    def url_key(self) -> str | None:
        """Cache key of the URL record, or None when the source has no URL."""
        if not self.url:
            return None
        return "url:" + hashlib.sha1(self.url.encode("utf-8")).hexdigest()[:16]

    @property
    def key(self) -> str:
        if self.pmid:
            return f"pmid:{self.pmid}"
        if self.doi:
            return f"doi:{self.doi.lower()}"
        return self.url_key or "url:" + hashlib.sha1(b"").hexdigest()[:16]


@dataclass(frozen=True)
class LogRow:
    id: str
    finding: str
    sources: tuple[SourceRef, ...]
    grade: str
    tags: tuple[str, ...]
    kind: str
    derivation: str | None
    inputs: tuple[str, ...]
    line: int
    file: str


def _text(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    return str(value).strip() if value not in (None, "") else None


def _source(raw: dict[str, Any]) -> SourceRef:
    year = raw.get("year")
    return SourceRef(
        pmid=_text(raw, "pmid"),
        doi=_text(raw, "doi"),
        url=_text(raw, "url"),
        first_author=_text(raw, "first_author"),
        year=int(str(year).strip()) if year not in (None, "") else None,
        title=_text(raw, "title"),
        quote=str(raw.get("quote") or ""),
        locator=str(raw.get("locator") or ""),
    )


def _valid_year(year: Any) -> bool:
    if year is None or year == "":
        return True
    if isinstance(year, bool):
        return False
    if isinstance(year, int):
        return True
    return isinstance(year, str) and year.strip().isascii() and year.strip().isdigit()


def _problems(raw: Any, prefix: str) -> list[str]:
    if not isinstance(raw, dict):
        return ["row is not a JSON object"]
    out: list[str] = []
    m = ID_RE.match(str(raw.get("id", "")))
    if not m or m.group(1) != prefix:
        out.append(f"id {raw.get('id')!r} must look like {prefix}-<question>-<nn>")
    if not str(raw.get("finding") or "").strip():
        out.append("finding is empty")
    if raw.get("grade") not in GRADES:
        out.append(f"grade must be one of {', '.join(GRADES)}")
    tags = raw.get("tags") or []
    if not isinstance(tags, list) or any(t not in TAGS for t in tags):
        out.append(f"tags must be a list drawn from {', '.join(TAGS)}")
    kind = raw.get("kind")
    if kind not in KINDS:
        out.append(f"kind must be one of {', '.join(KINDS)}")
    derivation = raw.get("derivation")
    inputs = raw.get("inputs")
    if kind == "derived" and (not derivation or not inputs):
        out.append("a derived row needs derivation and inputs")
    if derivation is not None and not isinstance(derivation, str):
        out.append("derivation must be a string")
    if inputs is not None and (
        not isinstance(inputs, list) or any(not isinstance(x, str) or not x.strip() for x in inputs)
    ):
        out.append("inputs must be a list of non-empty strings")
    sources = raw.get("sources")
    if not isinstance(sources, list) or not sources:
        out.append("sources must be a non-empty list")
        return out
    for i, s in enumerate(sources):
        if not isinstance(s, dict) or not (s.get("pmid") or s.get("doi") or s.get("url")):
            out.append(f"source {i} needs a pmid, doi or url")
        elif not str(s.get("quote") or "").strip():
            out.append(f"source {i} has no quote")
        elif not str(s.get("locator") or "").strip():
            out.append(f"source {i} has no locator")
        if isinstance(s, dict) and not _valid_year(s.get("year")):
            out.append(f"source {i} year must be an integer or digit string")
    return out


def load_rows(paths: list[Path], prefix: str) -> tuple[list[LogRow], list[Issue]]:
    rows: list[LogRow] = []
    issues: list[Issue] = []
    for path in paths:
        if not path.exists():
            issues.append(
                Issue(FAIL, "log", "E1-missing", f"evidence log {path.name} does not exist")
            )
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                issues.append(Issue(FAIL, "log", "E2-json", f"{path.name}: {exc.msg}", n))
                continue
            problems = _problems(raw, prefix)
            if problems:
                fid = raw.get("id") if isinstance(raw, dict) else None
                message = f"{path.name}: " + "; ".join(problems)
                issues.append(Issue(FAIL, "log", "E3-row", message, n, fid))
                continue
            rows.append(
                LogRow(
                    id=raw["id"],
                    finding=raw["finding"],
                    sources=tuple(_source(s) for s in raw["sources"]),
                    grade=raw["grade"],
                    tags=tuple(raw.get("tags") or []),
                    kind=raw["kind"],
                    derivation=raw.get("derivation"),
                    inputs=tuple(str(x) for x in raw.get("inputs") or []),
                    line=n,
                    file=path.name,
                )
            )
    ids = [r.id for r in rows]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(
            Issue(FAIL, "log", "E4-duplicate", f"id {dup} appears more than once", finding=dup)
        )
    return rows, issues
