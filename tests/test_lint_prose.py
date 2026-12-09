from hkb.config import Register, Spelling, TaskCard
from hkb.lint import lint_notes
from tests.conftest import GOOD_NOTES

INSERT_AFTER = "- Trained lifters may see more benefit."


def codes(
    text: str, card: TaskCard, register: Register, spelling: Spelling
) -> list[tuple[str, str]]:
    return [(i.level, i.code) for i in lint_notes(text, card, register, spelling)]


def with_line(line: str) -> str:
    return GOOD_NOTES.replace(INSERT_AFTER, INSERT_AFTER + "\n- " + line)


def test_good_notes_only_warn_on_depth(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    assert codes(GOOD_NOTES, card, register, spelling) == [("WARN", "L15-depth")]


def test_banned_terms(card: TaskCard, register: Register, spelling: Spelling) -> None:
    assert ("FAIL", "L8-banned") in codes(
        with_line("Squats raise BP briefly."), card, register, spelling
    )


def test_banned_terms_ignore_citation_titles(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    text = GOOD_NOTES.replace("*A systematic review,", "*BP and a systematic review,")
    assert ("FAIL", "L8-banned") not in codes(text, card, register, spelling)


def test_spelling(card: TaskCard, register: Register, spelling: Spelling) -> None:
    found = codes(with_line("Fiber intake and behavior change."), card, register, spelling)
    assert found.count(("FAIL", "L13-spelling")) == 2
    ize = codes(with_line("Athletes optimize their sleep."), card, register, spelling)
    assert ("FAIL", "L13-spelling") in ize
    ok = codes(with_line("Portion size matters."), card, register, spelling)
    assert ("FAIL", "L13-spelling") not in ok


def test_quoted_and_italic_text_is_not_spell_checked(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    text = with_line('The trial was called "Randomized Fiber Study" in *Behavior*.')
    assert ("FAIL", "L13-spelling") not in codes(text, card, register, spelling)


def test_dashes(card: TaskCard, register: Register, spelling: Spelling) -> None:
    em = codes(with_line("Sleep matters \u2014 a lot."), card, register, spelling)
    assert ("FAIL", "L14-dash") in em
    en_word = codes(with_line("The dose\u2013response curve."), card, register, spelling)
    assert ("FAIL", "L14-dash") in en_word
    en_range = codes(with_line("Aim for 7\u20139 hours."), card, register, spelling)
    assert ("FAIL", "L14-dash") not in en_range


def test_unknown_abbreviation_warns(card: TaskCard, register: Register, spelling: Spelling) -> None:
    found = codes(with_line("EA was low."), card, register, spelling)
    assert ("WARN", "L12-abbrev") in found
    known = codes(with_line("HRV and RMSSD fell; the IOC agrees."), card, register, spelling)
    assert ("WARN", "L12-abbrev") not in known


def test_ize_exceptions_cover_size_compounds_and_pfizer(
    card: TaskCard, register: Register, spelling: Spelling
) -> None:
    line = (
        "Oversized and undersized loads, resize the block, downsizing, midsized and Pfizer funding."
    )
    assert ("FAIL", "L13-spelling") not in codes(with_line(line), card, register, spelling)


def test_table_rows_are_checked(card: TaskCard, register: Register, spelling: Spelling) -> None:
    row = "| x | Fiber \u2014 thing | kg | reused |"
    found = codes(with_line(row), card, register, spelling)
    assert ("FAIL", "L14-dash") in found
    assert ("FAIL", "L13-spelling") in found
    rule = codes(with_line("|---|:---:|---|"), card, register, spelling)
    assert rule == codes(with_line(""), card, register, spelling)
