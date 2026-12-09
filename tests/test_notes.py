from hkb.notes import REGISTER_TITLE, parse, prose, section_lines, table_after
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES


def test_parse_final() -> None:
    notes = parse(GOOD_NOTES)
    assert notes.title == "Recovery monitoring and autoregulation thresholds"
    assert [s.number for s in notes.numbered] == [1, 2]
    assert notes.register is not None and notes.register.title == REGISTER_TITLE
    s1 = notes.numbered[0]
    assert [b.title for b in s1.blocks] == ["Takeaway", "Cited Findings", "Inferences", "Gaps"]
    cited = s1.block("Cited Findings")
    assert cited is not None
    (bullet,) = cited.bullets
    assert bullet.anchor == "HV-1-01"
    assert bullet.grades == ["Moderate"]
    assert bullet.tags == []
    assert "1.62" in bullet.claim and "PMID" not in bullet.claim
    assert "PMID 28698222" in bullet.citation


def test_secondary_tag_and_gap_anchor() -> None:
    s2 = parse(GOOD_NOTES).numbered[1]
    cited, gaps = s2.block("Cited Findings"), s2.block("Gaps")
    assert cited is not None and gaps is not None
    assert cited.bullets[0].tags == ["secondary"]
    assert "S:HV-2-01" in gaps.text


def test_register_tables() -> None:
    notes = parse(GOOD_NOTES)
    assert notes.register is not None
    lines = section_lines(notes.register)
    assert table_after(lines, "**Terms**") == [
        ["BM", "Body mass", "kg", "reused"],
        ["PI", "Total protein intake", "g/kg/day", "new"],
    ]
    assert table_after(lines, "**Formulas**")[0][0] == "HV-1"


def test_draft_register_block() -> None:
    section = parse(GOOD_DRAFT_1).numbered[0]
    assert [b.title for b in section.blocks][-1] == "Section register"


def test_continuation_lines_join() -> None:
    text = "## 1. Q\n\n### Cited Findings\n\n- first part\n  second part [Limited] <!-- F:HV-1-01 -->\n- next\n"
    block = parse(text).numbered[0].block("Cited Findings")
    assert block is not None
    bullets = block.bullets
    assert bullets[0].text == "first part second part [Limited] <!-- F:HV-1-01 -->"
    assert len(bullets) == 2


def test_escaped_pipe_in_table() -> None:
    lines = [(1, "**Formulas**"), (2, "| a | b |"), (3, "| --- | --- |"), (4, r"| x \| y | z |")]
    assert table_after(lines, "**Formulas**") == [[r"x \| y", "z"]]


def test_prose_strips_citation_italics_quotes_and_anchors() -> None:
    line = 'A *Randomized Title* said "color" here <!-- F:HV-1-01 --> [Moderate] (Smith 2020, *Behavior*)'
    out = prose(line)
    assert "said" in out
    for gone in ("Randomized", "color", "Behavior", "F:HV"):
        assert gone not in out
