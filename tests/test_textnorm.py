from hkb.textnorm import (
    canonical,
    extract_numbers,
    extract_years,
    normalise,
    spaced_negatives,
    squash,
)


def test_normalise_dashes_and_middle_dot() -> None:
    assert normalise("\u22120.749 and 2\u00b75 and 1.6\u20132.2") == "-0.749 and 2.5 and 1.6-2.2"


def test_squash_ignores_space_and_case() -> None:
    assert squash("Data  from\u2009 49 Studies") == squash("data from 49 studies")


def test_canonical() -> None:
    assert canonical("0.40") == "0.4"
    assert canonical("1,863") == "1863"
    assert canonical("100") == "100"
    assert canonical("-0.00") == "0"


def test_extract_numbers_basic() -> None:
    text = "k = 7, n = 1,863; SMD 0.40 (\u22120.05 to 0.75)"
    assert extract_numbers(text) == {"7", "1863", "0.4", "-0.05", "0.75"}


def test_extract_numbers_skips_terms() -> None:
    text = "1RM, %1RM, e1RM, VO\u2082max, F19, CR-10, HV-3, I\u00b2 and lnRMSSD"
    assert extract_numbers(text) == set()


def test_ranges_are_not_negative() -> None:
    assert extract_numbers("1.6\u20132.2 g/kg/day and 2-4 sets") == {"1.6", "2.2", "2", "4"}


def test_strips_ci_label_kb_refs_links_and_code() -> None:
    text = "95% CI (see Gym KB 05) [PMID 1](https://x.org/123) `9` <!-- F:HV-1-01 --> see sections 2 and 3"
    assert extract_numbers(text) == {"1"}


def test_extract_years_ignores_grouped_quantities() -> None:
    assert extract_years("2,000 kcal and 1,950 steps; Smith 2018") == {"2018"}
    assert extract_years("Smith 2018, Jones 2019. 2020.5 kg") == {"2018", "2019"}


def test_extract_years() -> None:
    assert extract_years("Morton et al. 2018, PMID 28698222, 1.62") == {"2018"}


def test_squash_drops_pubmed_sub_and_superscript_markup() -> None:
    assert squash("and modestly increased VO_2_max_.") == squash("and modestly increased VO 2 max.")
    assert squash("1.6 g·kg^-1^·d^-1^") == squash("1.6 g·kg -1 ·d -1")
    assert squash("I^2^ = 62.2%") == squash("I 2 = 62.2%")


def test_spaced_negatives() -> None:
    assert spaced_negatives("the mean effect was - 0.94 (95 %CI: -1.45 - -0.43)") == {"-0.94"}
    text = "g = \u2212 0.35 (95% CI \u2212 0.55, \u2212 0.14)"
    assert spaced_negatives(text) == {"-0.35", "-0.55", "-0.14"}
    assert spaced_negatives("-0.94 and 1.6-2.2") == set()


def test_finding_ids_are_not_numbers() -> None:
    assert extract_numbers("see ME-2-04 and MH-3-15 (HV-1)") == set()
    assert extract_numbers("2-4 sets in SO-1-17") == {"2", "4"}
