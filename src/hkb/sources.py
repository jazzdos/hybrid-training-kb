"""Fetch every cited source independently of the research agents, and cache it."""

from __future__ import annotations

import dataclasses
import hashlib
import html
import io
import json
import re
import time
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader

from hkb.evidence import SourceRef
from hkb.fileio import write_text_atomic

USER_AGENT = "hkb/0.1 (research-notes citation checker)"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
CROSSREF = "https://api.crossref.org/works"
SOURCES_HEADER = """# Sources

One row per fetched source, written by `hkb fetch`. Full texts are stored
under `~/data/hybrid-training-kb/raw/sources/` and are never redistributed
beyond their licence. CRS is not applicable to this project.

| Source ID | Source URL | Licence | Fetch date | Checksum (sha256) | CRS |
| --- | --- | --- | --- | --- | --- |
"""

Record = dict[str, Any]


class Http:
    def __init__(self, client: httpx.Client | None = None, min_interval: float = 0.2) -> None:
        self.client = client or httpx.Client(timeout=30.0, follow_redirects=True)
        self.min_interval = min_interval
        self._last = 0.0

    def get(self, url: str, params: dict[str, str] | None = None) -> httpx.Response:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            return self.client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        finally:
            self._last = time.monotonic()


class SourceCache:
    def __init__(self, directory: Path) -> None:
        self.dir = directory

    def path(self, key: str) -> Path:
        return self.dir / (re.sub(r"[^A-Za-z0-9._-]+", "_", key) + ".json")

    def get(self, key: str) -> Record | None:
        p = self.path(key)
        if not p.exists():
            return None
        record: Record = json.loads(p.read_text(encoding="utf-8"))
        return record

    def put(self, record: Record) -> None:
        text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
        write_text_atomic(self.path(record["key"]), text)

    def records(self) -> list[Record]:
        if not self.dir.exists():
            return []
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.dir.glob("*.json"))]


def strip_markup(text: str) -> str:
    text = re.sub(r"<xref\b[^>]*>.*?</xref>", " ", text, flags=re.S)
    text = re.sub(r"<ref-list\b.*?</ref-list>", " ", text, flags=re.S)
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"<[?!][^>]*>", " ", text)  # XML declarations and doctypes
    text = re.sub(r"</?[A-Za-z][^<>]*>", " ", text)  # tags; keeps the "<" in "p<0.05"
    return re.sub(r"[ \t]+", " ", html.unescape(text)).strip()


def _record(key: str, **fields: Any) -> Record:
    record: Record = {
        "key": key,
        "status": "ok",
        "fetched_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "source_url": None,
        "pmid": None,
        "doi": None,
        "pmcid": None,
        "title": None,
        "authors": [],
        "year": None,
        "journal": None,
        "abstract": "",
        "fulltext": "",
        "page_text": "",
        "license": None,
        "retracted": False,
        "crossref_checked": True,  # False when the Crossref retraction lookup failed
        "error": None,
    }
    record.update(fields)
    body = record["abstract"] + record["fulltext"] + record["page_text"]
    record["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return record


def _epmc_search(http: Http, query: str) -> Record | None:
    response = http.get(f"{EPMC}/search", {"query": query, "resultType": "core", "format": "json"})
    response.raise_for_status()
    results: list[Record] = response.json().get("resultList", {}).get("result", [])
    return results[0] if results else None


def _crossref(http: Http, doi: str) -> Record | None:
    response = http.get(f"{CROSSREF}/{doi}")
    if response.status_code == 404:
        return None
    response.raise_for_status()
    message: Record = response.json()["message"]
    return message


def _crossref_retracted(message: Record) -> bool:
    return any(u.get("type") == "retraction" for u in message.get("updated-by") or [])


def _crossref_year(message: Record) -> int | None:
    for name in ("published-print", "published-online", "issued"):
        parts = (message.get(name) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            return int(parts[0][0])
    return None


def _from_epmc(key: str, result: Record, http: Http) -> Record:
    pmid, doi, pmcid = result.get("pmid"), result.get("doi"), result.get("pmcid")
    pubtypes = (result.get("pubTypeList") or {}).get("pubType") or []
    if isinstance(pubtypes, str):
        pubtypes = [pubtypes]
    retracted = "Retracted Publication" in pubtypes
    fulltext = ""
    if pmcid and result.get("isOpenAccess") == "Y":
        response = http.get(f"{EPMC}/{pmcid}/fullTextXML")
        if response.status_code == 200:
            fulltext = strip_markup(response.text)
    crossref_checked = True
    if doi:
        try:
            message = _crossref(http, doi)
        except httpx.HTTPError:
            message = None
            crossref_checked = False
        if message is not None and _crossref_retracted(message):
            retracted = True
    authors = [
        a.get("lastName") or a.get("collectiveName") or a.get("fullName")
        for a in (result.get("authorList") or {}).get("author", [])
    ]
    year = result.get("pubYear")
    journal = ((result.get("journalInfo") or {}).get("journal") or {}).get("title")
    return _record(
        key,
        source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else f"https://doi.org/{doi}",
        pmid=pmid,
        doi=doi,
        pmcid=pmcid,
        title=result.get("title"),
        authors=[a for a in authors if a],
        year=int(year) if year else None,
        journal=journal,
        abstract=strip_markup(result.get("abstractText") or ""),
        fulltext=fulltext,
        license=result.get("license"),
        retracted=retracted,
        crossref_checked=crossref_checked,
    )


def _from_crossref(key: str, message: Record) -> Record:
    authors = [a.get("family") or a.get("name") for a in message.get("author") or []]
    licences = message.get("license") or [{}]
    return _record(
        key,
        source_url=f"https://doi.org/{message['DOI']}",
        doi=message.get("DOI"),
        title=(message.get("title") or [None])[0],
        authors=[a for a in authors if a],
        year=_crossref_year(message),
        journal=(message.get("container-title") or [None])[0],
        abstract=strip_markup(message.get("abstract") or ""),
        license=licences[0].get("URL"),
        retracted=_crossref_retracted(message),
    )


def _from_url(key: str, url: str, http: Http) -> Record:
    response = http.get(url)
    if response.status_code != 200:
        return _record(key, status="error", source_url=url, error=f"HTTP {response.status_code}")
    content_type = response.headers.get("content-type", "")
    if "pdf" in content_type or url.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(response.content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return _record(key, source_url=url, page_text=text)
    m = re.search(r"<title[^>]*>(.*?)</title>", response.text, flags=re.S | re.I)
    title = html.unescape(m.group(1)).strip() if m else None
    return _record(key, source_url=url, title=title, page_text=strip_markup(response.text))


def fetch_one(ref: SourceRef, http: Http) -> Record:
    key = ref.key
    try:
        if ref.pmid:
            result = _epmc_search(http, f"EXT_ID:{ref.pmid} AND SRC:MED")
            if result is None:
                url = f"https://pubmed.ncbi.nlm.nih.gov/{ref.pmid}/"
                return _record(
                    key, status="not_found", source_url=url, error="PMID not found in Europe PMC"
                )
            return _from_epmc(key, result, http)
        if ref.doi:
            doi = ref.doi.lower()
            result = _epmc_search(http, f'DOI:"{doi}"')
            if result is not None:
                return _from_epmc(key, result, http)
            message = _crossref(http, doi)
            if message is None:
                error = "DOI not found in Europe PMC or Crossref"
                return _record(
                    key, status="not_found", source_url=f"https://doi.org/{doi}", error=error
                )
            return _from_crossref(key, message)
        return _from_url(key, ref.url or "", http)
    except (
        Exception
    ) as exc:  # any failure is recorded, never raised: one bad source must not stop a run
        return _record(key, status="error", error=f"{type(exc).__name__}: {exc}")


def _with_url_records(refs: Iterable[SourceRef]) -> Iterator[SourceRef]:
    """Each source, then a URL-only copy when it has a URL besides its PMID or DOI."""
    for ref in refs:
        yield ref
        if ref.url_key is not None and ref.url_key != ref.key:
            yield dataclasses.replace(ref, pmid=None, doi=None)


def fetch_sources(
    refs: Iterable[SourceRef], cache: SourceCache, http: Http, refresh: bool = False
) -> dict[str, int]:
    counts = {"ok": 0, "not_found": 0, "error": 0, "cached": 0}
    seen: set[str] = set()
    for ref in _with_url_records(refs):
        if ref.key in seen:
            continue
        seen.add(ref.key)
        existing = cache.get(ref.key)
        complete = (
            existing is not None
            and existing["status"] == "ok"
            and existing.get("crossref_checked", True)
        )
        if not refresh and complete:
            counts["cached"] += 1
            continue
        record = fetch_one(ref, http)
        cache.put(record)
        counts[record["status"]] += 1
    return counts


def _table_cell(value: str) -> str:
    # markdownlint MD034 rejects bare URLs, so a URL becomes an autolink.
    return f"<{value}>" if value.startswith(("http://", "https://")) else value


def write_sources_md(cache: SourceCache, path: Path) -> None:
    rows = [
        f"| {r['key']} | {_table_cell(r['source_url'])} | "
        f"{_table_cell(r['license'] or 'not stated')} | "
        f"{r['fetched_at']} | {r['sha256']} | n/a |"
        for r in cache.records()
        if r["status"] == "ok"
    ]
    write_text_atomic(path, SOURCES_HEADER + "".join(row + "\n" for row in rows))
