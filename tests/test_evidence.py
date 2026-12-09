import copy
import hashlib
import json
from pathlib import Path

from hkb.evidence import SourceRef, load_rows
from tests.conftest import ROW_1, ROW_2, write_rows


def test_loads_valid_rows(tmp_path: Path) -> None:
    write_rows(tmp_path / "q1.jsonl", [ROW_1])
    write_rows(tmp_path / "q2.jsonl", [ROW_2])
    rows, issues = load_rows([tmp_path / "q1.jsonl", tmp_path / "q2.jsonl"], "HV")
    assert issues == []
    assert [r.id for r in rows] == ["HV-1-01", "HV-2-01"]
    assert rows[0].sources[0].key == "pmid:28698222"
    assert rows[1].tags == ("secondary",)


def test_source_keys() -> None:
    from hkb.evidence import SourceRef

    def ref(**kw: str) -> SourceRef:
        base = dict(
            pmid=None,
            doi=None,
            url=None,
            first_author=None,
            year=None,
            title=None,
            quote="q",
            locator="abstract",
        )
        base.update(kw)
        return SourceRef(**base)  # type: ignore[arg-type]

    assert ref(doi="10.1136/BJSPORTS-2017-097608").key == "doi:10.1136/bjsports-2017-097608"
    assert ref(url="https://example.org/a").key.startswith("url:")
    assert len(ref(url="https://example.org/a").key) == len("url:") + 16


def test_reports_bad_rows(tmp_path: Path) -> None:
    bad = copy.deepcopy(ROW_1)
    bad["id"] = "SL-1-01"
    bad["grade"] = "High"
    bad["sources"][0]["quote"] = ""
    derived = copy.deepcopy(ROW_1)
    derived["id"] = "HV-1-02"
    derived["kind"] = "derived"
    path = tmp_path / "q1.jsonl"
    path.write_text(json.dumps(bad) + "\nnot json\n" + json.dumps(derived) + "\n", encoding="utf-8")
    rows, issues = load_rows([path], "HV")
    assert rows == []
    codes = [(i.code, i.line) for i in issues]
    assert ("E3-row", 1) in codes and ("E2-json", 2) in codes and ("E3-row", 3) in codes
    assert "must look like HV-" in issues[0].message
    assert "derivation and inputs" in issues[2].message


def test_missing_file_and_duplicates(tmp_path: Path) -> None:
    write_rows(tmp_path / "q1.jsonl", [ROW_1, ROW_1])
    rows, issues = load_rows([tmp_path / "q1.jsonl", tmp_path / "q9.jsonl"], "HV")
    assert {i.code for i in issues} == {"E1-missing", "E4-duplicate"}


def test_reports_bad_year_and_inputs(tmp_path: Path) -> None:
    bad_year = copy.deepcopy(ROW_1)
    bad_year["id"] = "HV-1-01"
    bad_year["sources"][0]["year"] = "abc"
    list_year = copy.deepcopy(ROW_1)
    list_year["id"] = "HV-1-02"
    list_year["sources"][0]["year"] = [2017]
    str_inputs = copy.deepcopy(ROW_1)
    str_inputs["id"] = "HV-1-03"
    str_inputs.update(kind="derived", derivation="a / b", inputs="HV-1-01")
    bad_item = copy.deepcopy(ROW_1)
    bad_item["id"] = "HV-1-04"
    bad_item.update(kind="derived", derivation="a / b", inputs=["HV-1-01", ""])
    path = tmp_path / "q1.jsonl"
    write_rows(path, [bad_year, list_year, str_inputs, bad_item])
    rows, issues = load_rows([path], "HV")
    assert rows == []
    assert [(i.code, i.line) for i in issues] == [("E3-row", n) for n in (1, 2, 3, 4)]
    assert "year must be" in issues[0].message
    assert "year must be" in issues[1].message
    assert "inputs must be a list" in issues[2].message
    assert "inputs must be a list" in issues[3].message


def test_loads_valid_derived_row_and_digit_year(tmp_path: Path) -> None:
    derived = copy.deepcopy(ROW_1)
    derived.update(id="HV-1-02", kind="derived", derivation="a / b", inputs=["HV-1-01"])
    derived["sources"][0]["year"] = "2017"
    path = tmp_path / "q1.jsonl"
    write_rows(path, [ROW_1, derived])
    rows, issues = load_rows([path], "HV")
    assert issues == []
    assert rows[1].inputs == ("HV-1-01",)
    assert rows[1].derivation == "a / b"
    assert rows[1].sources[0].year == 2017


def test_url_key() -> None:
    url = "https://example.org/guideline.pdf"
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    both = SourceRef("25979105", None, url, None, None, None, "q", "abstract")
    assert both.key == "pmid:25979105" and both.url_key == f"url:{digest}"
    web = SourceRef(None, None, url, None, None, None, "q", url)
    assert web.key == web.url_key == f"url:{digest}"
    plain = SourceRef("25979105", None, None, None, None, None, "q", "abstract")
    assert plain.url_key is None
