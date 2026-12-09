"""Number checks: a finding's numbers come from its quote, and the quote comes from the source."""

from __future__ import annotations

import re
from typing import Any

from hkb.evidence import LogRow, SourceRef
from hkb.notes import GAP_ANCHOR_RE, Bullet, parse
from hkb.report import FAIL, INFO, Issue, RowResult
from hkb.sources import SourceCache
from hkb.textnorm import extract_numbers, normalise, spaced_negatives, squash

PASS = "PASS"
UNCHECKABLE = "UNCHECKABLE"
# A Gaps line that blames a failed fetch marks a [secondary] tag used as a
# timeout workaround, which a later passing check makes stale.
_FETCH_FAILURE = re.compile(r"fetch|timed?[ -]?out|\b503\b|could not be reached", re.I)


def _issue(level: str, code: str, message: str, line: int, fid: str) -> Issue:
    return Issue(level, "numbers", code, message, line, fid)


def _bullets(text: str) -> dict[str, Bullet]:
    out: dict[str, Bullet] = {}
    for section in parse(text).numbered:
        block = section.block("Cited Findings")
        if block is None:
            continue
        for bullet in block.bullets:
            if bullet.anchor:
                out[bullet.anchor] = bullet
    return out


def _gap_lines(text: str) -> dict[str, str]:
    """Each S-anchored finding ID mapped to the text of its Gaps line."""
    out: dict[str, str] = {}
    for section in parse(text).numbered:
        block = section.block("Gaps")
        if block is None:
            continue
        for line in block.text.splitlines():
            for fid in GAP_ANCHOR_RE.findall(line):
                out[fid] = line
    return out


def _quote_status(ref: SourceRef, rec: dict[str, Any] | None) -> tuple[str, str]:
    if rec is None:
        return UNCHECKABLE, f"{ref.key} has not been fetched"
    if rec["status"] != "ok":
        return UNCHECKABLE, f"{ref.key} could not be fetched ({rec['status']})"
    text = " ".join(rec.get(k) or "" for k in ("abstract", "fulltext", "page_text"))
    if not text.strip():
        return UNCHECKABLE, f"{ref.key}: no text was fetched"
    haystack = squash(text)
    pieces = [p for p in normalise(ref.quote).split("...") if p.strip()]
    missing = [p.strip() for p in pieces if squash(p) not in haystack]
    if not missing:
        return PASS, ""
    shown = missing[0][:80]
    whole_text = rec.get("fulltext") or rec.get("page_text")
    if whole_text or ref.locator.strip().lower() == "abstract":
        return FAIL, f"quote not found in the fetched text of {ref.key}: {shown!r}"
    return (
        UNCHECKABLE,
        f"quote is not in the abstract of {ref.key} and no full text was available: {shown!r}",
    )


def check_numbers(
    text: str, rows: list[LogRow], cache: SourceCache
) -> tuple[list[Issue], list[RowResult]]:
    bullets = _bullets(text)
    gap_lines = _gap_lines(text)
    issues: list[Issue] = []
    results: list[RowResult] = []
    for row in rows:
        bullet = bullets.get(row.id)
        if bullet is None:
            continue  # cite reports the orphan row
        statuses: list[str] = []
        notes: list[str] = []
        quoted: set[str] = set()
        for ref in row.sources:
            quoted |= extract_numbers(ref.quote) | spaced_negatives(ref.quote)
            status, note = _quote_status(ref, cache.get(ref.key))
            if status != PASS and ref.url_key is not None and ref.url_key != ref.key:
                # The quote may come from a hosted copy (a PDF) logged as the URL.
                alt, _ = _quote_status(ref, cache.get(ref.url_key))
                if alt == PASS:
                    status, note = PASS, ""
            statuses.append(status)
            if note:
                notes.append(note)
            if status == FAIL:
                issues.append(_issue(FAIL, "N2-quote", note, bullet.line, row.id))
        allowed = quoted | {str(r.year) for r in row.sources if r.year}
        if row.kind == "derived":
            inputs = {n for x in row.inputs for n in extract_numbers(x)}
            bad = sorted(inputs - quoted)
            if bad:
                message = f"derivation inputs {bad} are not in the quote"
                notes.append(message)
                statuses.append(FAIL)
                issues.append(_issue(FAIL, "N3-inputs", message, bullet.line, row.id))
            allowed |= extract_numbers(row.derivation or "")
        unlisted = sorted(extract_numbers(bullet.claim) - allowed)
        if unlisted:
            where = "the quote or the derivation" if row.kind == "derived" else "the quote"
            message = f"numbers {unlisted} in the finding are not in {where}"
            notes.append(message)
            statuses.append(FAIL)
            issues.append(_issue(FAIL, "N1-numbers", message, bullet.line, row.id))
        if FAIL in statuses:
            status = FAIL
        elif UNCHECKABLE in statuses:
            status = UNCHECKABLE
            issues.append(_issue(INFO, "N4-uncheckable", "; ".join(notes), bullet.line, row.id))
        else:
            status = PASS
            if "secondary" in row.tags and _FETCH_FAILURE.search(gap_lines.get(row.id, "")):
                message = (
                    "tagged [secondary] and its Gaps line says a source could not be "
                    "fetched, but its quotes and numbers now pass against the fetched "
                    "text; remove the tag unless the finding reports something second-hand"
                )
                issues.append(_issue(INFO, "N5-secondary-pass", message, bullet.line, row.id))
        results.append(RowResult(row.id, status, tuple(notes)))
    return issues, results
