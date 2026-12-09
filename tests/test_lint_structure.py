from hkb.config import Register, Spelling, TaskCard
from hkb.lint import lint_notes
from hkb.report import FAIL
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES


def fails(
    text: str, card: TaskCard, register: Register, spelling: Spelling, draft: int | None = None
) -> list[str]:
    return [i.code for i in lint_notes(text, card, register, spelling, draft) if i.level == FAIL]


def test_good_notes_and_draft_pass(card: TaskCard, register: Register, spelling: Spelling) -> None:
    assert fails(GOOD_NOTES, card, register, spelling) == []
    assert fails(GOOD_DRAFT_1, card, register, spelling, draft=1) == []


def test_missing_title_and_header(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace("# Recovery monitoring", "Recovery monitoring", 1)
    text = text.replace("> Evidence tags:", "> Tags:")
    codes = fails(text, card, register, spelling)
    assert "L1-title" in codes and "L2-header" in codes


def test_section_numbers(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace("## 2. HRV-guided training", "## 3. HRV-guided training")
    assert "L3-sections" in fails(text, card, register, spelling)


def test_subsection_order(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace("### Inferences", "### Implications", 1)
    assert "L4-subsections" in fails(text, card, register, spelling)


def test_grade_count_and_unknown_tag(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    two = GOOD_NOTES.replace(
        "[Moderate] (Morton et al. 2018, *", "[Moderate] [Strong] (Morton et al. 2018, *", 1
    )
    assert "L6-grade" in fails(two, card, register, spelling)
    tag = GOOD_NOTES.replace("[Moderate] [secondary]", "[Moderate] [anecdotal]")
    assert "L6-tag" in fails(tag, card, register, spelling)


def test_anchor_rules(card: TaskCard, register: Register, spelling: Spelling) -> None:
    missing = GOOD_NOTES.replace(" <!-- F:HV-1-01 -->", "")
    assert "L6-anchor" in fails(missing, card, register, spelling)
    wrong = GOOD_NOTES.replace("F:HV-1-01", "F:HV-2-05")
    assert "L6-anchor" in fails(wrong, card, register, spelling)


def test_secondary_needs_gap_anchor(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace(" <!-- S:HV-2-01 -->", "")
    assert "L7-secondary" in fails(text, card, register, spelling)
