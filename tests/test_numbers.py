import copy
from pathlib import Path
from typing import Any

from hkb.evidence import load_rows
from hkb.numbers import check_numbers
from hkb.sources import SourceCache
from tests.conftest import GOOD_NOTES, ROW_1, ROW_2, morton_record, write_rows

SECTION_2_CLAIM = "In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018)."
FETCH_GAP_NOTES = GOOD_NOTES.replace(
    "The 0.75 kg figure is checked against the abstract only.",
    "The Morton 2018 record could not be fetched by the checker (read timeout).",
)
AGE_BULLET = (
    "- Each extra year of age cut the fat-free mass gain by \u22120.01 kg. [Moderate] "
    "(Morton et al. 2018, [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) "
    "<!-- F:HV-1-02 -->"
)


def run(
    tmp_path: Path,
    notes: str = GOOD_NOTES,
    rows: list[dict[str, Any]] | None = None,
    record: dict[str, Any] | None = None,
    fetched: bool = True,
) -> tuple[dict[str, str], list[str]]:
    write_rows(tmp_path / "q.jsonl", rows if rows is not None else [ROW_1, ROW_2])
    loaded, problems = load_rows([tmp_path / "q.jsonl"], "HV")
    assert problems == []
    cache = SourceCache(tmp_path / "cache")
    if fetched:
        cache.put(record or morton_record())
    issues, results = check_numbers(notes, loaded, cache)
    return {r.id: r.status for r in results}, [i.code for i in issues]


def row_1_with(**changes: Any) -> dict[str, Any]:
    row = copy.deepcopy(ROW_1)
    row["sources"][0].update(changes)
    return row


def test_good(tmp_path: Path) -> None:
    assert run(tmp_path) == ({"HV-1-01": "PASS", "HV-2-01": "PASS"}, [])


def test_secondary_finding_that_passes_gets_an_n5_info_line(tmp_path: Path) -> None:
    write_rows(tmp_path / "q.jsonl", [ROW_1, ROW_2])
    loaded, _ = load_rows([tmp_path / "q.jsonl"], "HV")
    cache = SourceCache(tmp_path / "cache")
    cache.put(morton_record())
    issues, _ = check_numbers(FETCH_GAP_NOTES, loaded, cache)
    n5 = [i for i in issues if i.code == "N5-secondary-pass"]
    assert [(i.level, i.finding) for i in n5] == [("INFO", "HV-2-01")]


def test_unfetched_secondary_finding_gets_no_n5_line(tmp_path: Path) -> None:
    _, codes = run(tmp_path, notes=FETCH_GAP_NOTES, fetched=False)
    assert "N5-secondary-pass" not in codes


def test_second_hand_secondary_finding_gets_no_n5_line(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path)
    assert statuses["HV-2-01"] == "PASS" and "N5-secondary-pass" not in codes


def minus_case(tmp_path: Path, source_text: str) -> tuple[dict[str, str], list[str]]:
    record = morton_record()
    record["abstract"] += " " + source_text
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["quote"] += " ... " + source_text
    notes = GOOD_NOTES.replace(
        "1863 participants. [Moderate]",
        "1863 participants. Older adults had a mean effect of -0.94. [Moderate]",
        1,
    )
    return run(tmp_path, notes=notes, rows=[row, ROW_2], record=record)


def test_claim_may_close_up_a_spaced_minus_in_the_quote(tmp_path: Path) -> None:
    statuses, codes = minus_case(tmp_path, "Older adults had a mean effect of - 0.94.")
    assert statuses["HV-1-01"] == "PASS" and "N1-numbers" not in codes


def test_claim_cannot_add_a_minus_the_quote_lacks(tmp_path: Path) -> None:
    statuses, codes = minus_case(tmp_path, "Older adults had a mean effect of 0.94.")
    assert statuses["HV-1-01"] == "FAIL" and "N1-numbers" in codes


def test_number_not_in_quote(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=GOOD_NOTES.replace("1863 participants", "1836 participants")
    )
    assert statuses["HV-1-01"] == "FAIL" and "N1-numbers" in codes


def test_unicode_minus_in_claim_and_quote(tmp_path: Path) -> None:
    notes = GOOD_NOTES.replace(" <!-- F:HV-1-01 -->", " <!-- F:HV-1-01 -->\n" + AGE_BULLET, 1)
    age = copy.deepcopy(ROW_1)
    age["id"] = "HV-1-02"
    age["sources"][0]["quote"] = (
        "was reduced with increasing age (\u22120.01 kg (\u22120.02,\u22120.00), p=0.002)"
    )
    statuses, codes = run(tmp_path, notes=notes, rows=[ROW_1, ROW_2, age])
    assert statuses["HV-1-02"] == "PASS" and codes == []


def test_quote_not_in_abstract_fails(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    statuses, codes = run(tmp_path, rows=[row_1_with(quote=quote), ROW_2])
    assert statuses["HV-1-01"] == "FAIL"
    assert "N2-quote" in codes and "N1-numbers" not in codes


def test_quote_outside_abstract_without_full_text_is_uncheckable(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    rows = [row_1_with(quote=quote, locator="Results"), ROW_2]
    statuses, codes = run(tmp_path, rows=rows)
    assert statuses["HV-1-01"] == "UNCHECKABLE" and "N4-uncheckable" in codes


def test_quote_missing_from_full_text_fails(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    record = morton_record()
    record["fulltext"] = "Synthetic full text that does not contain the quote."
    rows = [row_1_with(quote=quote, locator="Results"), ROW_2]
    statuses, _ = run(tmp_path, rows=rows, record=record)
    assert statuses["HV-1-01"] == "FAIL"


def test_unfetched_source_is_uncheckable(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path, notes=FETCH_GAP_NOTES, fetched=False)
    assert set(statuses.values()) == {"UNCHECKABLE"} and codes.count("N4-uncheckable") == 2


def derived_row(inputs: list[str], kind: str = "derived") -> dict[str, Any]:
    row = copy.deepcopy(ROW_2)
    row["kind"] = kind
    row["derivation"] = "0.75 / 0.30 = 2.5" if kind == "derived" else None
    row["inputs"] = inputs if kind == "derived" else []
    row["sources"][0]["quote"] = (
        "FFM (0.30 kg (0.09, 0.52)) ... was more effective in resistance-trained "
        "individuals (0.75 kg (0.09, 1.40), p=0.03)"
    )
    return row


DERIVED_NOTES = GOOD_NOTES.replace(
    SECTION_2_CLAIM, "In trained people the fat-free mass effect was 2.5 times the average effect."
)


def test_derived_row_checks_inputs(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row(["0.75", "0.30"])]
    )
    assert statuses["HV-2-01"] == "PASS" and codes == []
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row(["0.80", "0.30"])]
    )
    assert statuses["HV-2-01"] == "FAIL" and "N3-inputs" in codes


def test_reported_row_cannot_state_a_derived_number(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row([], kind="reported")]
    )
    assert statuses["HV-2-01"] == "FAIL" and "N1-numbers" in codes


def test_pubmed_markup_in_quote_matches_plain_fetched_text(tmp_path: Path) -> None:
    record = morton_record()
    record["abstract"] += " Training also modestly increased VO 2 max."
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["quote"] += " ... Training also modestly increased VO_2_max_."
    statuses, codes = run(tmp_path, rows=[row, ROW_2], record=record)
    assert statuses["HV-1-01"] == "PASS" and "N2-quote" not in codes


PDF_URL = "https://example.org/statement.pdf"
PDF_SENTENCE = "Adults should sleep 7 or more hours per night on a regular basis."


def pdf_row() -> dict[str, Any]:
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["url"] = PDF_URL
    row["sources"][0]["quote"] += " ... " + PDF_SENTENCE
    return row


def pdf_record(key: str) -> dict[str, Any]:
    record = morton_record()
    record.update(
        key=key,
        source_url=PDF_URL,
        pmid=None,
        doi=None,
        abstract="",
        page_text=record["abstract"] + " " + PDF_SENTENCE,
    )
    return record


def test_quote_found_in_the_url_record_passes(tmp_path: Path) -> None:
    write_rows(tmp_path / "q.jsonl", [pdf_row(), ROW_2])
    loaded, problems = load_rows([tmp_path / "q.jsonl"], "HV")
    assert problems == []
    url_key = loaded[0].sources[0].url_key
    assert url_key is not None
    cache = SourceCache(tmp_path / "cache")
    cache.put(morton_record())
    cache.put(pdf_record(url_key))
    issues, results = check_numbers(GOOD_NOTES, loaded, cache)
    statuses = {r.id: r.status for r in results}
    assert statuses["HV-1-01"] == "PASS"
    assert "N2-quote" not in [i.code for i in issues]


def test_quote_missing_from_both_records_still_fails(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path, rows=[pdf_row(), ROW_2])
    assert statuses["HV-1-01"] == "FAIL" and "N2-quote" in codes
