import json
from pathlib import Path

from hkb.report import FAIL, WARN, Issue, Report, RowResult


def test_counts_and_json(tmp_path: Path) -> None:
    report = Report("HV", "final")
    report.issues = [Issue(FAIL, "lint", "L1", "x", 3), Issue(WARN, "lint", "L5", "y")]
    report.rows = [
        RowResult("HV-1-01", "PASS"),
        RowResult("HV-1-02", "UNCHECKABLE", ("no text",)),
        RowResult("HV-1-03", "FAIL"),
    ]
    assert report.fails == 1
    assert report.counts() == {
        "fail": 1,
        "warn": 1,
        "findings": 3,
        "pass": 1,
        "uncheckable": 1,
        "numbers_fail": 1,
    }
    out = tmp_path / "w" / "r.json"
    report.write(out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["counts"]["fail"] == 1
    assert data["issues"][0]["line"] == 3
    assert data["rows"][1]["notes"] == ["no text"]


def test_render() -> None:
    issue = Issue(FAIL, "cite", "C2", "bad", 4, "HV-1-01")
    assert issue.render() == "FAIL cite C2 line 4 [HV-1-01]: bad"
    assert Issue(WARN, "lint", "L5", "short").render() == "WARN lint L5: short"
