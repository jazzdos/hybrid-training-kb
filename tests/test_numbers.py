import copy
from pathlib import Path
from typing import Any

from hkb.evidence import load_rows
from hkb.numbers import check_numbers
from hkb.sources import SourceCache
from tests.conftest import GOOD_NOTES, ROW_1, ROW_2, morton_record, write_rows

SECTION_2_CLAIM = "In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018)."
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
    statuses, codes = run(tmp_path, fetched=False)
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
