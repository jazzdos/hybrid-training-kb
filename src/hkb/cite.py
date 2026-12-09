"""Citation checks: each source resolves, matches its citation, is not retracted and is cited."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from hkb.evidence import LogRow, SourceRef
from hkb.notes import ANY_ANCHOR_RE, Bullet, parse
from hkb.report import FAIL, WARN, Issue
from hkb.sources import SourceCache

PMID_RE = re.compile(r"(?:PMID[:\s]*|pubmed\.ncbi\.nlm\.nih\.gov/)(\d{5,9})", re.I)
DOI_RE = re.compile(r"10\.\d{4,9}/(?:[^\s()\]>\"']|\([^\s()]*\))+", re.I)
TITLE_MATCH = 0.85


def _issue(level: str, code: str, message: str, line: int | None, fid: str) -> Issue:
    return Issue(level, "cite", code, message, line, fid)


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _title_matches(a: str, b: str) -> bool:
    return SequenceMatcher(None, _fold(a), _fold(b)).ratio() >= TITLE_MATCH


def _same_surname(logged: str, actual: str) -> bool:
    """Whole-word match between the logged first author and the record's first author."""
    if not logged or not actual:
        return False
    return bool(
        re.search(rf"\b{re.escape(logged)}\b", actual)
        or re.search(rf"\b{re.escape(actual)}\b", logged)
    )


def check_citations(text: str, rows: list[LogRow], cache: SourceCache) -> list[Issue]:
    notes = parse(text)
    issues: list[Issue] = []
    located: dict[str, tuple[list[Bullet], int]] = {}
    for section in notes.numbered:
        block = section.block("Cited Findings")
        if block is None:
            continue
        bullets = block.bullets
        for index, bullet in enumerate(bullets):
            if bullet.anchor:
                located[bullet.anchor] = (bullets, index)
    row_ids = {r.id for r in rows}
    for fid, (bullets, index) in located.items():
        if fid not in row_ids:
            message = f"finding {fid} has no evidence-log row"
            issues.append(_issue(FAIL, "C1-unlogged", message, bullets[index].line, fid))
    for row in rows:
        if row.id not in located:
            issues.append(
                _issue(
                    FAIL, "C1-orphan", f"log row {row.id} has no finding in the notes", None, row.id
                )
            )
            continue
        bullets, index = located[row.id]
        bullet = bullets[index]
        issues += _grade(row, bullet)
        issues += _bullet_ids(row, bullet)
        earlier = [b.text for b in bullets[:index]]
        for ref in row.sources:
            issues += _source(row, ref, cache.get(ref.key), bullet.line)
            issues += _cited_in_bullet(row, ref, bullet, earlier)
    return issues


def _grade(row: LogRow, bullet: Bullet) -> list[Issue]:
    if bullet.grades == [row.grade] and sorted(bullet.tags) == sorted(row.tags):
        return []
    message = (
        f"bullet has grade {bullet.grades} and tags {bullet.tags}; "
        f"the log has {row.grade} and {list(row.tags)}"
    )
    return [_issue(FAIL, "C5-grade", message, bullet.line, row.id)]


def _bullet_ids(row: LogRow, bullet: Bullet) -> list[Issue]:
    text = ANY_ANCHOR_RE.sub("", bullet.text)
    logged_pmids = {r.pmid for r in row.sources if r.pmid}
    logged_dois = {r.doi.lower() for r in row.sources if r.doi}
    out: list[Issue] = []
    for pmid in sorted(set(PMID_RE.findall(text)) - logged_pmids):
        message = f"bullet cites PMID {pmid}, which is not in its evidence-log row"
        out.append(_issue(FAIL, "C4-unlogged-id", message, bullet.line, row.id))
    dois = {d.rstrip(".,;").lower() for d in DOI_RE.findall(text)}
    for doi in sorted(dois - logged_dois):
        message = f"bullet cites DOI {doi}, which is not in its evidence-log row"
        out.append(_issue(FAIL, "C4-unlogged-id", message, bullet.line, row.id))
    return out


def _source(row: LogRow, ref: SourceRef, rec: dict[str, Any] | None, line: int) -> list[Issue]:
    fid = row.id
    if rec is None:
        return [
            _issue(
                FAIL, "C2-unfetched", f"{ref.key} has not been fetched: run hkb fetch", line, fid
            )
        ]
    if rec["status"] == "not_found":
        return [
            _issue(FAIL, "C2-resolve", f"{ref.key} does not resolve: {rec['error']}", line, fid)
        ]
    if rec["status"] != "ok":
        message = f"{ref.key} could not be fetched ({rec['error']}); citation not checked"
        return [_issue(WARN, "C2-fetch", message, line, fid)]
    out: list[Issue] = []
    if ref.pmid and ref.doi:
        if rec.get("doi") and rec["doi"].lower() != ref.doi.lower():
            message = f"PMID {ref.pmid} is {rec['doi']} ({rec['title']!r}), not DOI {ref.doi}"
            out.append(_issue(FAIL, "C2-mismatch", message, line, fid))
        elif not rec.get("doi"):
            message = (
                f"the PMID {ref.pmid} record has no DOI, so DOI {ref.doi} was not cross-checked"
            )
            out.append(_issue(WARN, "C2-mismatch", message, line, fid))
    if rec.get("retracted"):
        out.append(_issue(FAIL, "C2-retracted", f"{ref.key} is retracted", line, fid))
    elif not rec.get("crossref_checked", True):
        message = (
            f"the Crossref retraction lookup for {ref.key} failed, so retraction was "
            "not fully checked: run hkb fetch again"
        )
        out.append(_issue(WARN, "C2-retraction-unchecked", message, line, fid))
    if not (ref.pmid or ref.doi):
        return out
    if not (ref.title and ref.first_author and ref.year):
        message = "PMID and DOI sources need first_author, year and title in the log"
        out.append(_issue(FAIL, "C2-fields", message, line, fid))
    if ref.title and rec.get("title") and not _title_matches(ref.title, rec["title"]):
        message = f"title {ref.title!r} does not match {rec['title']!r}"
        out.append(_issue(FAIL, "C2-title", message, line, fid))
    authors = [_fold(a) for a in rec.get("authors") or []]
    if ref.first_author and authors:
        if not _same_surname(_fold(ref.first_author), authors[0]):
            message = f"first author {ref.first_author!r} is not among {rec['authors'][:3]}"
            out.append(_issue(FAIL, "C2-author", message, line, fid))
    if ref.year and rec.get("year") and abs(ref.year - int(rec["year"])) > 1:
        message = f"year {ref.year} does not match {rec['year']}"
        out.append(_issue(FAIL, "C2-year", message, line, fid))
    return out


def _cited_in_bullet(
    row: LogRow, ref: SourceRef, bullet: Bullet, earlier: list[str]
) -> list[Issue]:
    ids = [x.lower() for x in (ref.pmid, ref.doi, ref.url) if x]
    text = bullet.text.lower()
    if any(x in text for x in ids):
        return []
    short = bool(
        ref.first_author and ref.year and ref.first_author.lower() in text and str(ref.year) in text
    )
    if short and any(any(x in e.lower() for x in ids) for e in earlier):
        return []
    if short:
        message = f"short citation for {ref.key} comes before its full citation in this section"
        return [_issue(FAIL, "C3-first-use", message, bullet.line, row.id)]
    return [_issue(FAIL, "C3-missing", f"bullet does not cite {ref.key}", bullet.line, row.id)]
