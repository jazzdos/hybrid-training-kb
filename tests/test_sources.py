from pathlib import Path

import httpx

from hkb.evidence import SourceRef
from hkb.sources import (
    USER_AGENT,
    Http,
    SourceCache,
    fetch_one,
    fetch_sources,
    strip_markup,
    write_sources_md,
)
from tests.conftest import FIXTURES

EPMC_ROUTES = {
    "EXT_ID:28698222 AND SRC:MED": "epmc_28698222.json",
    'DOI:"10.1136/bjsports-2017-097608"': "epmc_28698222.json",
    "EXT_ID:31359349 AND SRC:MED": "epmc_31359349.json",
    "EXT_ID:29191882 AND SRC:MED": "epmc_29191882.json",
}
CROSSREF_ROUTES = {
    "10.1136/bjsports-2017-097608": "crossref_morton.json",
    "10.1007/s40279-019-01152-3": "crossref_31359349.json",
}
GUIDELINE_HTML = (
    "<html><head><title>Guideline</title></head><body><p>Synthetic test page: "
    "adults should sleep 7 or more hours per night.</p><script>x=1</script></body></html>"
)


def make_http(epmc: dict[str, str] | None = None, calls: list[str] | None = None) -> Http:
    routes = EPMC_ROUTES if epmc is None else epmc

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(request.url))
        assert request.headers["User-Agent"] == USER_AGENT
        url = request.url
        if url.host == "www.ebi.ac.uk" and url.path.endswith("/search"):
            name = routes.get(url.params["query"], "epmc_empty.json")
            return httpx.Response(200, content=(FIXTURES / name).read_bytes())
        if url.host == "www.ebi.ac.uk" and url.path.endswith("/PMC5867436/fullTextXML"):
            return httpx.Response(200, content=(FIXTURES / "fulltext_PMC5867436.xml").read_bytes())
        if url.host == "api.crossref.org":
            name = CROSSREF_ROUTES.get(url.path.removeprefix("/works/"))
            if name:
                return httpx.Response(200, content=(FIXTURES / name).read_bytes())
            return httpx.Response(404)
        if str(url) == "https://example.org/guideline.html":
            return httpx.Response(200, text=GUIDELINE_HTML, headers={"content-type": "text/html"})
        return httpx.Response(404)

    return Http(httpx.Client(transport=httpx.MockTransport(handler)), min_interval=0)


def ref(pmid: str | None = None, doi: str | None = None, url: str | None = None) -> SourceRef:
    return SourceRef(pmid, doi, url, None, None, None, "q", "abstract")


def test_user_agent_has_no_email() -> None:
    assert "@" not in USER_AGENT


def test_strip_markup_keeps_less_than_signs() -> None:
    text = '<?xml version="1.0"?><p>all p<0.05) rose 310 \u00b5m<sup>2</sup> &lt;3</p>'
    assert strip_markup(text) == "all p<0.05) rose 310 \u00b5m 2 <3"


def test_pmid_with_open_access_full_text() -> None:
    rec = fetch_one(ref(pmid="28698222"), make_http())
    assert rec["status"] == "ok"
    assert rec["doi"] == "10.1136/bjsports-2017-097608"
    assert rec["authors"][0] == "Morton" and rec["year"] == 2018
    assert "1.62 g/kg/day" in rec["abstract"] and "<h4>" not in rec["abstract"]
    assert "intakes of 1.62 g/kg/day resulted" in rec["fulltext"]
    assert "Reference list entry" not in rec["fulltext"]
    assert rec["retracted"] is False
    assert rec["license"] == "cc by-nc"
    assert rec["source_url"] == "https://pubmed.ncbi.nlm.nih.gov/28698222/"


def test_retracted_pmid() -> None:
    rec = fetch_one(ref(pmid="31359349"), make_http())
    assert rec["retracted"] is True
    assert rec["fulltext"] == ""


def test_pmid_that_points_elsewhere() -> None:
    rec = fetch_one(ref(pmid="29191882"), make_http())
    assert rec["status"] == "ok"
    assert rec["doi"] == "10.1126/science.358.6367.1114"
    assert rec["authors"] == ["Wadman"]


def test_unknown_pmid_and_doi() -> None:
    assert fetch_one(ref(pmid="99999999"), make_http())["status"] == "not_found"
    assert fetch_one(ref(doi="10.1136/does-not-exist-999"), make_http())["status"] == "not_found"


def test_doi_via_europe_pmc_is_case_insensitive() -> None:
    reference = ref(doi="10.1136/BJSPORTS-2017-097608")
    rec = fetch_one(reference, make_http())
    assert rec["key"] == "doi:10.1136/bjsports-2017-097608"
    assert rec["pmid"] == "28698222"


def test_doi_via_crossref_when_not_in_europe_pmc() -> None:
    rec = fetch_one(ref(doi="10.1136/bjsports-2017-097608"), make_http(epmc={}))
    assert rec["status"] == "ok" and rec["pmid"] is None
    assert rec["year"] == 2018
    assert rec["authors"] == ["Morton"]
    assert rec["journal"] == "British Journal of Sports Medicine"
    assert rec["retracted"] is False


def test_crossref_failure_is_recorded_and_refetched(tmp_path: Path) -> None:
    state = {"crossref_down": True}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.crossref.org":
            if state["crossref_down"]:
                raise httpx.ConnectTimeout("slow")
            return httpx.Response(200, content=(FIXTURES / "crossref_morton.json").read_bytes())
        if request.url.path.endswith("/search"):
            return httpx.Response(200, content=(FIXTURES / "epmc_28698222.json").read_bytes())
        return httpx.Response(404)

    http = Http(httpx.Client(transport=httpx.MockTransport(handler)), min_interval=0)
    cache = SourceCache(tmp_path)
    refs = [ref(pmid="28698222")]
    assert fetch_sources(refs, cache, http)["ok"] == 1
    record = cache.get("pmid:28698222")
    assert record is not None and record["status"] == "ok"
    assert record["crossref_checked"] is False
    state["crossref_down"] = False
    assert fetch_sources(refs, cache, http) == {"ok": 1, "not_found": 0, "error": 0, "cached": 0}
    record = cache.get("pmid:28698222")
    assert record is not None and record["crossref_checked"] is True
    assert fetch_sources(refs, cache, http)["cached"] == 1


def test_web_page() -> None:
    rec = fetch_one(ref(url="https://example.org/guideline.html"), make_http())
    assert rec["title"] == "Guideline"
    assert "7 or more hours" in rec["page_text"] and "x=1" not in rec["page_text"]
    assert fetch_one(ref(url="https://example.org/missing"), make_http())["status"] == "error"


def test_network_error_is_recorded() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    http = Http(httpx.Client(transport=httpx.MockTransport(boom)), min_interval=0)
    rec = fetch_one(ref(pmid="28698222"), http)
    assert rec["status"] == "error" and "ConnectError" in rec["error"]


def test_fetch_sources_caches_ok_and_retries_the_rest(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path)
    refs = [ref(pmid="28698222"), ref(pmid="28698222"), ref(pmid="99999999")]
    assert fetch_sources(refs, cache, make_http()) == {
        "ok": 1,
        "not_found": 1,
        "error": 0,
        "cached": 0,
    }
    assert fetch_sources(refs, cache, make_http()) == {
        "ok": 0,
        "not_found": 1,
        "error": 0,
        "cached": 1,
    }
    record = cache.get("pmid:28698222")
    assert record is not None and record["status"] == "ok"


def test_write_sources_md(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path / "c")
    fetch_sources([ref(pmid="28698222"), ref(pmid="99999999")], cache, make_http())
    out = tmp_path / "SOURCES.md"
    write_sources_md(cache, out)
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Sources\n")
    assert "| pmid:28698222 | <https://pubmed.ncbi.nlm.nih.gov/28698222/> | cc by-nc |" in text
    assert "99999999" not in text


def test_write_sources_md_rows_have_no_bare_url(tmp_path: Path) -> None:
    # markdownlint MD034 rejects bare URLs, so every URL cell is an autolink.
    cache = SourceCache(tmp_path / "c")
    fetch_sources([ref(pmid="28698222")], cache, make_http())
    record = cache.get("pmid:28698222")
    assert record is not None
    wiley = "http://onlinelibrary.wiley.com/termsAndConditions#vor"
    cache.put(
        {**record, "key": "doi:10.1/x", "source_url": "https://doi.org/10.1/x", "license": wiley}
    )
    out = tmp_path / "SOURCES.md"
    write_sources_md(cache, out)
    text = out.read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if line.startswith(("| pmid:", "| doi:"))]
    assert len(rows) == 2
    url_cells = [cell.strip() for row in rows for cell in row.split("|") if "://" in cell]
    assert len(url_cells) == 3
    assert all(cell.startswith("<") and cell.endswith(">") for cell in url_cells), url_cells
    assert f"| doi:10.1/x | <https://doi.org/10.1/x> | <{wiley}> |" in text


def test_fetch_sources_also_fetches_the_url_of_a_pmid_source(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path)
    both = ref(pmid="28698222", url="https://example.org/guideline.html")
    assert fetch_sources([both], cache, make_http()) == {
        "ok": 2,
        "not_found": 0,
        "error": 0,
        "cached": 0,
    }
    assert both.url_key is not None
    page = cache.get(both.url_key)
    assert page is not None and "7 or more hours" in page["page_text"]
    assert fetch_sources([both], cache, make_http())["cached"] == 2
