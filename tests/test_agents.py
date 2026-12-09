import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from hkb.evidence import load_rows
from tests.conftest import MORTON_TITLE

AGENTS = Path(__file__).resolve().parents[1] / ".claude" / "agents"
EXPECTED = {
    "section-researcher": ("sonnet", "high"),
    "section-fixer": ("sonnet", "high"),
    "notes-assembler": ("sonnet", "high"),
    "notes-reviewer": ("opus", "xhigh"),
}
SEARCH = {
    "ToolSearch",
    "mcp__claude_ai_PubMed__search_articles",
    "mcp__claude_ai_PubMed__get_full_text_article",
    "mcp__claude_ai_Scholar_Gateway__semanticSearch",
}


def load(name: str) -> tuple[dict[str, Any], str]:
    text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.S)
    assert m, name
    return yaml.safe_load(m.group(1)), m.group(2)


def tools(name: str) -> set[str]:
    return {t.strip() for t in load(name)[0]["tools"].split(",")}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_frontmatter(name: str) -> None:
    meta, body = load(name)
    assert meta["name"] == name
    assert (meta["model"], meta["effort"]) == EXPECTED[name]
    assert meta["description"]
    assert "\u2014" not in body + meta["description"]


def test_search_tools() -> None:
    for name in ("section-researcher", "section-fixer", "notes-reviewer"):
        assert tools(name) >= SEARCH, name


def test_reviewer_is_read_only() -> None:
    assert not tools("notes-reviewer") & {"Write", "Edit", "Bash", "NotebookEdit"}


def test_writers_self_check() -> None:
    for name in ("section-researcher", "section-fixer", "notes-assembler"):
        assert "uv run hkb check" in load(name)[1], name


def test_researcher_log_example_is_valid(tmp_path: Path) -> None:
    body = load("section-researcher")[1]
    example = re.search(r"```json\n(.*?)\n```", body, flags=re.S)
    assert example
    (tmp_path / "q1.jsonl").write_text(example.group(1) + "\n", encoding="utf-8")
    rows, issues = load_rows([tmp_path / "q1.jsonl"], "HV")
    assert issues == [] and len(rows) == 1
    assert rows[0].sources[0].title == MORTON_TITLE


@pytest.mark.parametrize("name", ["section-researcher", "section-fixer", "notes-assembler"])
def test_writers_name_the_scratch_folder(name: str) -> None:
    assert "scratch folder" in load(name)[1]


def test_researcher_handles_uncheckable_and_synthesis() -> None:
    body = load("section-researcher")[1]
    assert "leave them for the reviewer" not in body
    assert "## Synthesis questions" in body


def test_fixer_applies_should_fix_and_lists_changes() -> None:
    body = load("section-fixer")[1]
    for phrase in ("should-fix", "snapshot", "`changed`"):
        assert phrase in body, phrase


def test_reviewer_has_verify_mode() -> None:
    body = load("notes-reviewer")[1]
    assert "## Verify mode" in body
    assert "VERIFY" in body


NO_REFRESH = "Never run `hkb fetch` with `--refresh`"


@pytest.mark.parametrize("name", ["section-researcher", "section-fixer"])
def test_fetching_agents_never_refresh_the_cache(name: str) -> None:
    assert NO_REFRESH in load(name)[1]


@pytest.mark.parametrize("name", ["section-researcher", "notes-assembler"])
def test_writers_use_lint_clean_tables_and_links(name: str) -> None:
    body = load(name)[1]
    assert "`| --- |`" in body
    assert "bare URL" in body


def test_fixer_knows_the_markdownlint_code() -> None:
    assert "`L15-markdownlint`" in load("section-fixer")[1]
