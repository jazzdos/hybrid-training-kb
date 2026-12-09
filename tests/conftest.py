"""Shared fixtures: a two-question HV card, valid notes and drafts, log rows, a cached source.

The bibliographic data is PMID 28698222 (Morton et al. 2018) as Europe PMC returned it
on 2026-12-09. The notes text is a test fixture, not research output.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from hkb.config import Question, Register, Spelling, TaskCard, load_register, load_spelling
from hkb.sources import SourceCache

FIXTURES = Path(__file__).parent / "fixtures"


def epmc_result(name: str) -> dict[str, Any]:
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    result: dict[str, Any] = data["resultList"]["result"][0]
    return result


MORTON = epmc_result("epmc_28698222.json")
MORTON_TITLE = MORTON["title"].rstrip(".")
MORTON_ABSTRACT = re.sub(
    r"\s+", " ", re.sub(r"</?[A-Za-z][^<>]*>", " ", MORTON["abstractText"])
).strip()
MORTON_CITE = (
    f"(Morton et al. 2018, *{MORTON_TITLE}*, British Journal of Sports Medicine, "
    "[PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/))"
)
MORTON_SOURCE: dict[str, Any] = {
    "pmid": "28698222",
    "doi": "10.1136/bjsports-2017-097608",
    "first_author": "Morton",
    "year": 2018,
    "title": MORTON_TITLE,
    "locator": "abstract",
}


def make_card() -> TaskCard:
    return TaskCard(
        id="HV",
        prefix="HV",
        title="Recovery monitoring and autoregulation thresholds",
        export_path="Sleep knowledge base/recovery_monitoring_thresholds.md",
        questions=(
            Question(1, "HRV measurement", "rMSSD and lnRMSSD."),
            Question(2, "HRV-guided training", "Meta-analyses of endurance outcomes."),
        ),
        out_of_scope="sleep need and hygiene (task SL).",
    )


HEADER = """# Recovery monitoring and autoregulation thresholds

> Researcher notes, 2026-12-09. Scope: test fixture. Out of scope (covered elsewhere): sleep need (task SL).
> Evidence tags: [Strong] / [Moderate] / [Limited]; [practitioner]; [preprint]; [secondary].
> Reused glossary terms: BM. Provisional formula IDs: HV-1 (see register).

"""


def section_1(formula_id: str) -> str:
    return f"""## 1. HRV measurement

### Takeaway

Protein supplementation adds a small amount of fat-free mass during resistance training. The gain levels off at a total intake of about 1.6 g/kg/day.

### Cited Findings

- Protein supplementation beyond a total intake of 1.62 g/kg/day gave no further gain in fat-free mass, across 49 studies and 1863 participants. [Moderate] {MORTON_CITE} <!-- F:HV-1-01 -->

### Inferences

- Intake targets above the plateau add cost without adding lean mass, as {formula_id} expresses.

### Gaps

- No trial in this sample tested hybrid training specifically.
"""


SECTION_2 = """## 2. HRV-guided training

### Takeaway

Supplement effects on fat-free mass were positive. They were larger in trained people.

### Cited Findings

- In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018). [Moderate] [secondary] (Morton et al. 2018, [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-2-01 -->

### Inferences

- Trained lifters may see more benefit.

### Gaps

- The 0.75 kg figure is checked against the abstract only. <!-- S:HV-2-01 -->
"""


def register_tables(formula_id: str) -> str:
    return f"""**Terms**

| Term / abbreviation | Definition | Unit | Status (reused / new / clash) and note |
| --- | --- | --- | --- |
| BM | Body mass | kg | reused |
| PI | Total protein intake | g/kg/day | new |

**Formulas**

| Provisional ID | Name | Formula | Variables (all listed in Terms) | Source |
| --- | --- | --- | --- | --- |
| {formula_id} | Protein plateau | PI \u2264 1.62 | PI | Morton et al. 2018 |
"""


GOOD_NOTES = (
    HEADER
    + section_1("HV-1")
    + "\n"
    + SECTION_2
    + "\n## Symbol and formula register (whole document)\n\n"
    + register_tables("HV-1")
)
GOOD_DRAFT_1 = section_1("HV-1a") + "\n### Section register\n\n" + register_tables("HV-1a")

ROW_1: dict[str, Any] = {
    "id": "HV-1-01",
    "finding": "No further fat-free mass gain above a total protein intake of 1.62 g/kg/day.",
    "sources": [
        {
            **MORTON_SOURCE,
            "quote": (
                "Data from 49 studies with 1863 participants ... Protein supplementation beyond "
                "total protein intakes of 1.62 g/kg/day resulted in no further RET-induced "
                "gains in FFM."
            ),
        }
    ],
    "grade": "Moderate",
    "tags": [],
    "kind": "reported",
}
ROW_2: dict[str, Any] = {
    "id": "HV-2-01",
    "finding": "The fat-free mass effect was larger in resistance-trained people.",
    "sources": [
        {
            **MORTON_SOURCE,
            "quote": (
                "was more effective in resistance-trained individuals (0.75 kg (0.09, 1.40), p=0.03)"
            ),
        }
    ],
    "grade": "Moderate",
    "tags": ["secondary"],
    "kind": "reported",
}


def morton_record() -> dict[str, Any]:
    return {
        "key": "pmid:28698222",
        "status": "ok",
        "fetched_at": "2026-12-09",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/28698222/",
        "pmid": "28698222",
        "doi": "10.1136/bjsports-2017-097608",
        "pmcid": "PMC5867436",
        "title": MORTON["title"],
        "authors": ["Morton", "Murphy", "McKellar"],
        "year": 2018,
        "journal": "British journal of sports medicine",
        "abstract": MORTON_ABSTRACT,
        "fulltext": "",
        "page_text": "",
        "license": "cc by-nc",
        "retracted": False,
        "error": None,
        "sha256": "0" * 64,
    }


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.fixture
def card() -> TaskCard:
    return make_card()


@pytest.fixture
def register() -> Register:
    return load_register()


@pytest.fixture
def spelling() -> Spelling:
    return load_spelling()


@pytest.fixture
def cache(tmp_path: Path) -> SourceCache:
    c = SourceCache(tmp_path / "sources")
    c.put(morton_record())
    return c
