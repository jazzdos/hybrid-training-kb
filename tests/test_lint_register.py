from hkb.config import Register, Spelling, TaskCard
from hkb.lint import lint_notes
from hkb.report import FAIL
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES


def fails(
    text: str, card: TaskCard, register: Register, spelling: Spelling, draft: int | None = None
) -> list[str]:
    return [i.code for i in lint_notes(text, card, register, spelling, draft) if i.level == FAIL]


def test_foreign_prefix(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace("as HV-1 expresses", "as SL-1 expresses")
    assert "L9-prefix" in fails(text, card, register, spelling)


def test_draft_ids_rejected_in_final(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    text = GOOD_NOTES.replace("as HV-1 expresses", "as HV-1a expresses")
    assert "L9-draft-id" in fails(text, card, register, spelling)


def test_final_ids_rejected_in_draft(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    text = GOOD_DRAFT_1.replace("as HV-1a expresses", "as HV-1 expresses")
    assert "L9-draft-id" in fails(text, card, register, spelling, draft=1)


def test_register_both_ways(card: TaskCard, register: Register, spelling: Spelling) -> None:
    unused = GOOD_NOTES.replace("as HV-1 expresses", "as the plateau shows").replace(
        "Provisional formula IDs: HV-1 (see register)", "Provisional formula IDs: none"
    )
    assert "L9-register" in fails(unused, card, register, spelling)
    unregistered = GOOD_NOTES.replace("as HV-1 expresses", "as HV-2 expresses")
    assert "L9-register" in fails(unregistered, card, register, spelling)


def test_register_section_required(card: TaskCard, register: Register, spelling: Spelling) -> None:
    text = GOOD_NOTES.replace("## Symbol and formula register (whole document)", "## Register")
    assert "L10-register" in fails(text, card, register, spelling)


def test_term_status_rules(card: TaskCard, register: Register, spelling: Spelling) -> None:
    bad_status = GOOD_NOTES.replace("| kg | reused |", "| kg | maybe |")
    assert "L10-status" in fails(bad_status, card, register, spelling)
    fake_reuse = GOOD_NOTES.replace("| g/kg/day | new |", "| g/kg/day | reused |")
    assert "L10-reused" in fails(fake_reuse, card, register, spelling)
    redefined = GOOD_NOTES.replace(
        "| BM | Body mass | kg | reused |", "| BM | Bench mass | kg | new |"
    )
    assert "L10-clash" in fails(redefined, card, register, spelling)


def test_formula_variables_must_be_terms(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    text = GOOD_NOTES.replace("| PI \u2264 1.62 | PI |", "| PI \u2264 1.62 | PI, Q |")
    assert "L11-variables" in fails(text, card, register, spelling)
