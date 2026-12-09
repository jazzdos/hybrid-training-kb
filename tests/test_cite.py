import copy
from pathlib import Path
from typing import Any

from hkb.cite import DOI_RE, check_citations
from hkb.evidence import load_rows
from hkb.sources import SourceCache
from tests.conftest import GOOD_NOTES, ROW_1, ROW_2, morton_record, write_rows

PMID_LINK_1 = "PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-1-01"


def run(
    tmp_path: Path,
    notes: str = GOOD_NOTES,
    rows: list[dict[str, Any]] | None = None,
    records: list[dict[str, Any]] | None = None,
) -> list[str]:
    write_rows(tmp_path / "q.jsonl", rows if rows is not None else [ROW_1, ROW_2])
    loaded, issues = load_rows([tmp_path / "q.jsonl"], "HV")
    assert issues == []
    cache = SourceCache(tmp_path / "cache")
    for record in records if records is not None else [morton_record()]:
        cache.put(record)
    return [i.code for i in check_citations(notes, loaded, cache)]


def test_good(tmp_path: Path) -> None:
    assert run(tmp_path) == []


def test_unlogged_and_orphan(tmp_path: Path) -> None:
    assert "C1-unlogged" in run(tmp_path, rows=[ROW_1])
    extra = copy.deepcopy(ROW_1)
    extra["id"] = "HV-1-02"
    assert "C1-orphan" in run(tmp_path, rows=[ROW_1, ROW_2, extra])


def test_unfetched(tmp_path: Path) -> None:
    assert "C2-unfetched" in run(tmp_path, records=[])


def test_wrong_pmid_is_caught(tmp_path: Path) -> None:
    wrong = morton_record()
    wrong.update(
        key="pmid:29191882",
        pmid="29191882",
        doi="10.1126/science.358.6367.1114",
        title="Boston University geologist fights for his job.",
        authors=["Wadman"],
        year=2017,
    )
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["pmid"] = "29191882"
    notes = GOOD_NOTES.replace(PMID_LINK_1, PMID_LINK_1.replace("28698222", "29191882"))
    codes = run(tmp_path, notes=notes, rows=[row, ROW_2], records=[wrong, morton_record()])
    assert {"C2-mismatch", "C2-title", "C2-author"} <= set(codes)


def test_retracted(tmp_path: Path) -> None:
    record = morton_record()
    record["retracted"] = True
    assert "C2-retracted" in run(tmp_path, records=[record])


def test_not_found(tmp_path: Path) -> None:
    record = morton_record()
    record.update(status="not_found", error="PMID not found in Europe PMC")
    assert "C2-resolve" in run(tmp_path, records=[record])


def test_year_out_by_two(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["year"] = 2015
    assert "C2-year" in run(tmp_path, rows=[row, ROW_2])


def test_missing_fields(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    del row["sources"][0]["title"]
    assert "C2-fields" in run(tmp_path, rows=[row, ROW_2])


def test_grade_and_tags_must_match_log(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    row["grade"] = "Strong"
    assert "C5-grade" in run(tmp_path, rows=[row, ROW_2])


def test_bullet_cites_unlogged_id(tmp_path: Path) -> None:
    notes = GOOD_NOTES.replace("<!-- F:HV-1-01 -->", "PMID 12345678 <!-- F:HV-1-01 -->")
    assert "C4-unlogged-id" in run(tmp_path, notes=notes)


def test_short_citation_needs_earlier_full_one(tmp_path: Path) -> None:
    full = ", [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-2-01"
    notes = GOOD_NOTES.replace(full, ") <!-- F:HV-2-01")
    assert "C3-first-use" in run(tmp_path, notes=notes)
    bare = notes.replace(
        "In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018).",
        "In trained people the effect was 0.75 kg.",
    ).replace("(Morton et al. 2018) <!-- F:HV-2-01", "(see above) <!-- F:HV-2-01")
    assert "C3-missing" in run(tmp_path, notes=bare)


def test_crossref_lookup_failure_warns(tmp_path: Path) -> None:
    record = morton_record()
    record["crossref_checked"] = False
    assert "C2-retraction-unchecked" in run(tmp_path, records=[record])


def test_parenthesised_doi_is_not_truncated(tmp_path: Path) -> None:
    doi = "10.1016/S0140-6736(20)30183-5"
    assert DOI_RE.findall(f"(doi {doi}) and [x](https://doi.org/{doi}).") == [doi, doi]
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["doi"] = doi
    notes = GOOD_NOTES.replace("<!-- F:HV-1-01 -->", f"doi {doi} <!-- F:HV-1-01 -->")
    assert "C4-unlogged-id" not in run(tmp_path, notes=notes, rows=[row, ROW_2])
    assert "C4-unlogged-id" in run(tmp_path, notes=notes)


def _author_codes(tmp_path: Path, logged: str, authors: list[str]) -> list[str]:
    rows = [copy.deepcopy(ROW_1), copy.deepcopy(ROW_2)]  # both rows cite the one record
    for row in rows:
        row["sources"][0]["first_author"] = logged
    record = morton_record()
    record["authors"] = authors
    return run(tmp_path / logged / authors[0], rows=rows, records=[record])


def test_first_author_short_surname_is_not_a_substring_match(tmp_path: Path) -> None:
    assert "C2-author" in _author_codes(tmp_path, "Li", ["Williams", "Li"])
    assert "C2-author" in _author_codes(tmp_path, "Lee", ["Leeson"])
    assert "C2-author" not in _author_codes(tmp_path, "Li", ["Li", "Williams"])


def test_first_author_must_be_first(tmp_path: Path) -> None:
    assert "C2-author" in _author_codes(tmp_path, "Murphy", ["Morton", "Murphy", "McKellar"])
