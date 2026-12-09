"""Parse the verbatim handoff so config data can be checked against it."""

from __future__ import annotations

import re
from pathlib import Path

SPEC = Path(__file__).resolve().parents[1] / "docs/handoffs/handoff_2026-12-07_research_tasks.md"


def spec_text() -> str:
    return SPEC.read_text(encoding="utf-8")


def _split_top_level(text: str) -> list[str]:
    items, depth, current = [], 0, ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append(current)
            current = ""
        else:
            current += ch
    items.append(current)
    return items


def section5_abbreviations() -> set[str]:
    text = spec_text()
    block = text.split("**Abbreviations already defined", 1)[1].split("**Formulas already", 1)[0]
    quoted = " ".join(line[2:] for line in block.splitlines() if line.startswith("> "))
    terms = set()
    for item in _split_top_level(quoted):
        term = re.split(r"\s+\(", item.strip().rstrip("."), maxsplit=1)[0]
        terms.add(term.replace("*", "").strip())
    return terms


def section5_formula_ids() -> set[str]:
    text = spec_text()
    block = text.split("**Formulas already registered", 1)[1].split("**Banned", 1)[0]
    return set(re.findall(r"^\| (F\d+) \|", block, flags=re.M))


def section5_text() -> str:
    text = spec_text()
    return text.split("## 5. Terminology rules", 1)[1].split("## 6.", 1)[0]


def spec_cards() -> dict[str, dict[str, object]]:
    body = spec_text().split("## 8. Task cards", 1)[1].split("## 9.", 1)[0]
    cards: dict[str, dict[str, object]] = {}
    for block in re.split(r"^### Task ", body, flags=re.M)[1:]:
        first = block.split("\n", 1)[0]
        tid, title = first.split(": ", 1)
        file_m = re.search(r"\*\*File:\*\* `([^`]+)`", block)
        prefix_m = re.search(r"\*\*Prefix:\*\* `([A-Z]{2})-`", block)
        oos_m = re.search(r"\*\*Out of scope:\*\* (.+?)(?:\n\n|\Z)", block, flags=re.S)
        ctx_m = re.search(r"\*\*Context:\*\* (.+?)(?:\n\n|\n- |\Z)", block, flags=re.S)
        assert file_m and prefix_m and oos_m
        questions = re.findall(r"^\d+\. \*\*(.+?)\*\*", block, flags=re.M)
        cards[tid.strip()] = {
            "title": title.strip(),
            "file": file_m.group(1),
            "prefix": prefix_m.group(1),
            "out_of_scope": " ".join(oos_m.group(1).split()),
            "context": " ".join(ctx_m.group(1).split()) if ctx_m else None,
            "questions": [q.strip().rstrip(":").strip() for q in questions],
        }
    return cards
