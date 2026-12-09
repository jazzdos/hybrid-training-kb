"""Structure, grading, register, terminology, spelling and dash rules for notes files."""

from __future__ import annotations

import re

from hkb.config import TASK_IDS, Register, Spelling, TaskCard
from hkb.notes import (
    ANY_ANCHOR_RE,
    DRAFT_REGISTER_TITLE,
    GAP_ANCHOR_RE,
    GRADES,
    LABEL_RE,
    REGISTER_TITLE,
    SUBSECTIONS,
    TAGS,
    Notes,
    Section,
    parse,
    prose,
    section_lines,
    table_after,
)
from hkb.report import FAIL, INFO, WARN, Issue

HEADER_PREFIXES = ("> Researcher notes,", "> Evidence tags:", "> Reused glossary terms:")

STATUS_WORDS = ("reused", "new", "clash")
ID_RE = re.compile(r"\b(" + "|".join(TASK_IDS) + r")-(\d+)([a-z]?)\b(?!-\d)")
Lines = list[tuple[int, str]]
DEPTH_MIN_BYTES = 50_000
DEPTH_MAX_BYTES = 100_000
ABBREV_RE = re.compile(r"\b[A-Za-z]*[A-Z]{2,}[A-Za-z0-9]*\b")
EN_DASH_RANGE_RE = re.compile(r"\d\s?\u2013\s?\d")
IZE_RE = re.compile(r"\b[A-Za-z]+?(?:iz|yz)(?:e|es|ed|ing|ation|ations|er|ers)\b")
WORD_RE = re.compile(r"[A-Za-z]+")
TABLE_SPLIT_RE = re.compile(r"(?<!\\)\|")
TABLE_RULE_RE = re.compile(r":?-{3,}:?|")


def _register_lines(notes: Notes, draft: int | None) -> Lines:
    if draft is None:
        return section_lines(notes.register) if notes.register else []
    for section in notes.numbered:
        block = section.block(DRAFT_REGISTER_TITLE)
        if block is not None:
            return block.lines
    return []


def _term_names(notes: Notes, draft: int | None) -> set[str]:
    rows = table_after(_register_lines(notes, draft), "**Terms**")
    return {row[0].strip("*` ") for row in rows if row}


def _formula_ids(text: str, notes: Notes, card: TaskCard, draft: int | None) -> list[Issue]:
    out: list[Issue] = []
    reg_lines = _register_lines(notes, draft)
    skip = {n for n, _ in reg_lines}
    if notes.register is not None and draft is None:
        skip.add(notes.register.line)
    reg_ids = {row[0].strip() for row in table_after(reg_lines, "**Formulas**") if row}
    used: dict[str, int] = {}
    for n, line in enumerate(text.splitlines(), start=1):
        if n in skip:
            continue
        for m in ID_RE.finditer(ANY_ANCHOR_RE.sub("", line)):
            prefix, number, suffix = m.groups()
            ident = m.group(0)
            if prefix != card.prefix:
                message = f"{ident} uses another task's prefix; this task uses {card.prefix}-"
                out.append(_issue(FAIL, "L9-prefix", message, n))
            elif draft is None and suffix:
                message = f"{ident} is a draft ID; renumber it {card.prefix}-<n>"
                out.append(_issue(FAIL, "L9-draft-id", message, n))
            elif draft is not None and (int(number) != draft or not suffix):
                message = f"{ident}: draft IDs in section {draft} are {card.prefix}-{draft}a, {card.prefix}-{draft}b, ..."
                out.append(_issue(FAIL, "L9-draft-id", message, n))
            else:
                used.setdefault(ident, n)
    for ident, n in used.items():
        if ident not in reg_ids:
            out.append(
                _issue(FAIL, "L9-register", f"{ident} is used but not in the formula register", n)
            )
    for ident in sorted(reg_ids - used.keys()):
        out.append(
            _issue(
                FAIL, "L9-register", f"{ident} is in the formula register but not used in the text"
            )
        )
    return out


def _register(notes: Notes, register: Register, draft: int | None) -> list[Issue]:
    out: list[Issue] = []
    if draft is None and notes.register is None:
        return [_issue(FAIL, "L10-register", f"missing the '## {REGISTER_TITLE}' section")]
    lines = _register_lines(notes, draft)
    labels = {t.strip() for _, t in lines}
    for label in ("**Terms**", "**Formulas**"):
        if label not in labels:
            out.append(_issue(FAIL, "L10-register", f"register has no {label} table"))
    names: set[str] = set()
    for row in table_after(lines, "**Terms**"):
        if len(row) < 4:
            out.append(
                _issue(
                    FAIL, "L10-terms", "Terms rows need 4 columns: term, definition, unit, status"
                )
            )
            continue
        name = row[0].strip("*` ")
        names.add(name)
        status = row[3].strip().lower()
        word = next((w for w in STATUS_WORDS if status.startswith(w)), None)
        if word is None:
            out.append(
                _issue(FAIL, "L10-status", f"{name}: status must start with reused, new or clash")
            )
        elif word == "reused" and name not in register.known_terms:
            out.append(
                _issue(FAIL, "L10-reused", f"{name} is marked reused but is not a section 5 term")
            )
        elif word == "new" and name in register.known_terms:
            message = f"{name} is a section 5 term: mark it reused, or clash with a note"
            out.append(_issue(FAIL, "L10-clash", message))
        elif word == "clash":
            out.append(
                _issue(
                    WARN, "L10-clash", f"{name} is flagged as a clash; name it in the covering note"
                )
            )
    known = names | register.known_terms
    for row in table_after(lines, "**Formulas**"):
        if len(row) < 5:
            message = "Formulas rows need 5 columns: ID, name, formula, variables, source"
            out.append(_issue(FAIL, "L11-formulas", message))
            continue
        for var in (v.strip().strip("*` ") for v in row[3].split(",")):
            if var and var not in known:
                message = f"{row[0]}: variable {var} is not in the Terms table or section 5"
                out.append(_issue(FAIL, "L11-variables", message))
    return out


def _issue(
    level: str, code: str, message: str, line: int | None = None, finding: str | None = None
) -> Issue:
    return Issue(level, "lint", code, message, line, finding)


def lint_notes(
    text: str, card: TaskCard, register: Register, spelling: Spelling, draft: int | None = None
) -> list[Issue]:
    notes = parse(text)
    issues: list[Issue] = []
    if draft is None:
        issues += _title_and_header(notes)
        issues += _section_numbers(notes, [q.n for q in card.questions])
    else:
        issues += _section_numbers(notes, [draft])
    for section in notes.numbered:
        issues += _subsections(section, draft is not None)
        issues += _findings(section, card)
    issues += _formula_ids(text, notes, card, draft)
    issues += _register(notes, register, draft)
    issues += _prose(text, notes, register, spelling, draft)
    if draft is None:
        issues += _depth(text)
    return issues


def _title_and_header(notes: Notes) -> list[Issue]:
    out: list[Issue] = []
    if not notes.title:
        out.append(_issue(FAIL, "L1-title", "the file must start with a '# ' title line"))
    quoted = [t for _, t in notes.header if t.startswith(">")]
    for prefix in HEADER_PREFIXES:
        if not any(t.startswith(prefix) for t in quoted):
            out.append(_issue(FAIL, "L2-header", f"header block has no line starting {prefix!r}"))
    return out


def _section_numbers(notes: Notes, expected: list[int]) -> list[Issue]:
    found = [s.number for s in notes.numbered]
    if found != expected:
        return [_issue(FAIL, "L3-sections", f"numbered sections are {found}; expected {expected}")]
    return []


def _subsections(section: Section, draft: bool) -> list[Issue]:
    out: list[Issue] = []
    titles = [b.title for b in section.blocks]
    expected = [*SUBSECTIONS, DRAFT_REGISTER_TITLE] if draft else list(SUBSECTIONS)
    if titles != expected:
        message = f"section {section.number} has subsections {titles}; expected {expected}"
        out.append(_issue(FAIL, "L4-subsections", message, section.line))
    takeaway = section.block("Takeaway")
    if takeaway is not None:
        body = " ".join(t.strip() for _, t in takeaway.lines if t.strip())
        sentences = len(re.findall(r"[.!?](?:\s|$)", body))
        if not 2 <= sentences <= 4:
            message = f"takeaway has {sentences} sentences; the spec asks for 2 to 4"
            out.append(_issue(WARN, "L5-takeaway", message, takeaway.line))
    return out


def _findings(section: Section, card: TaskCard) -> list[Issue]:
    out: list[Issue] = []
    cited = section.block("Cited Findings")
    if cited is None:
        return out
    gaps = section.block("Gaps")
    gap_ids = set(GAP_ANCHOR_RE.findall(gaps.text)) if gaps else set()
    bullets = cited.bullets
    if not bullets:
        out.append(
            _issue(
                WARN, "L6-findings", f"section {section.number} has no cited findings", cited.line
            )
        )
    seen: set[str] = set()
    for b in bullets:
        fid = b.anchor
        if len(b.grades) != 1:
            found = b.grades or "none"
            out.append(
                _issue(
                    FAIL,
                    "L6-grade",
                    f"a finding needs exactly one grade; found {found}",
                    b.line,
                    fid,
                )
            )
        unknown = [label for label in LABEL_RE.findall(b.text) if label not in (*GRADES, *TAGS)]
        if unknown:
            message = f"unknown labels {unknown}; tags are [practitioner], [preprint], [secondary]"
            out.append(_issue(FAIL, "L6-tag", message, b.line, fid))
        if fid is None:
            out.append(_issue(FAIL, "L6-anchor", "finding has no <!-- F:ID --> anchor", b.line))
            continue
        prefix, question, _ = fid.split("-")
        if prefix != card.prefix or int(question) != section.number:
            message = (
                f"anchor {fid} does not match prefix {card.prefix} and section {section.number}"
            )
            out.append(_issue(FAIL, "L6-anchor", message, b.line, fid))
        if fid in seen:
            out.append(_issue(FAIL, "L6-anchor", f"anchor {fid} is used twice", b.line, fid))
        seen.add(fid)
        if "secondary" in b.tags and fid not in gap_ids:
            message = f"[secondary] finding {fid} is not listed under Gaps with <!-- S:{fid} -->"
            out.append(_issue(FAIL, "L7-secondary", message, b.line, fid))
    return out


def _prose(
    text: str, notes: Notes, register: Register, spelling: Spelling, draft: int | None
) -> list[Issue]:
    out: list[Issue] = []
    allowed = register.known_terms | register.allowed_acronyms | _term_names(notes, draft)
    allowed |= set(TASK_IDS)
    first_seen: dict[str, int] = {}
    in_fence = False
    for n, raw in enumerate(text.splitlines(), start=1):
        if raw.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if raw.lstrip().startswith("|"):
            cells = [c.strip() for c in TABLE_SPLIT_RE.split(raw.strip().strip("|"))]
            if all(TABLE_RULE_RE.fullmatch(c) for c in cells):
                continue
            raw = " ".join(cells)
        line = prose(raw)
        for banned in register.banned:
            if banned.pattern.search(line):
                out.append(_issue(FAIL, "L8-banned", banned.message, n))
        if "\u2014" in line:
            out.append(
                _issue(FAIL, "L14-dash", "em dash: rewrite with a comma, colon or full stop", n)
            )
        if "\u2013" in EN_DASH_RANGE_RE.sub("", line):
            out.append(
                _issue(FAIL, "L14-dash", "en dash outside a number range: use a hyphen or 'to'", n)
            )
        for word in WORD_RE.findall(line):
            british = spelling.us_to_uk.get(word.lower())
            if british:
                out.append(
                    _issue(FAIL, "L13-spelling", f"{word}: British spelling is {british}", n)
                )
        for m in IZE_RE.finditer(line):
            if m.group(0).lower() not in spelling.ize_exceptions:
                out.append(
                    _issue(FAIL, "L13-spelling", f"{m.group(0)}: use the -ise or -yse spelling", n)
                )
        for m in ABBREV_RE.finditer(line):
            if m.group(0) not in allowed:
                first_seen.setdefault(m.group(0), n)
    for token, n in first_seen.items():
        message = f"{token} is not a section 5 term, an allowed acronym or a Terms row"
        out.append(_issue(WARN, "L12-abbrev", message, n))
    return out


def _depth(text: str) -> list[Issue]:
    size = len(text.encode("utf-8"))
    if size < DEPTH_MIN_BYTES:
        return [
            _issue(
                WARN, "L15-depth", f"file is {size // 1000} KB; the depth target is 50 to 100 KB"
            )
        ]
    if size > DEPTH_MAX_BYTES:
        return [
            _issue(INFO, "L15-depth", f"file is {size // 1000} KB, above the 50 to 100 KB target")
        ]
    return []
