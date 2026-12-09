import re

from hkb.config import load_register, load_spelling
from tests.spec import section5_abbreviations, section5_formula_ids, section5_text


def test_abbreviations_match_spec() -> None:
    assert load_register().abbreviations == section5_abbreviations()


def test_formulas_match_spec() -> None:
    assert set(load_register().formulas) == section5_formula_ids()


def test_reserved_symbols_appear_in_section5() -> None:
    text = section5_text().replace("*", "")
    for symbol in load_register().reserved:
        assert symbol in text, symbol


def test_banned_patterns() -> None:
    reg = load_register()

    def hits(s: str) -> bool:
        return any(b.pattern.search(s) for b in reg.banned)

    assert hits("Lowers BP in adults")
    assert hits("IF protocols such as alternate-day fasting")
    assert hits("the hazard of death had an HR above one")
    assert hits("TTE at 90% of CP")
    assert not hits("IF is the intensity factor of a ride")
    assert not hits("HR rose by 10 beats per minute")


def test_spelling_lists() -> None:
    sp = load_spelling()
    assert sp.us_to_uk["color"] == "colour"
    assert "program" not in sp.us_to_uk
    assert "size" in sp.ize_exceptions
    assert all(re.fullmatch(r"[a-z]+", w) for w in sp.us_to_uk)
