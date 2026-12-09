"""Parse a notes file or a section draft into sections, subsections and bullets."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

GRADES = ("Strong", "Moderate", "Limited")
TAGS = ("practitioner", "preprint", "secondary")
GRADE_RE = re.compile(r"\[(Strong|Moderate|Limited)\](?!\()")
TAG_RE = re.compile(r"\[(practitioner|preprint|secondary)\](?!\()")
LABEL_RE = re.compile(r"\[([A-Za-z]+)\](?!\()")
FINDING_ANCHOR_RE = re.compile(r"<!--\s*F:([A-Z]{2}-\d+-\d+)\s*-->")
GAP_ANCHOR_RE = re.compile(r"<!--\s*S:([A-Z]{2}-\d+-\d+)\s*-->")
ANY_ANCHOR_RE = re.compile(r"\s*<!--\s*[FS]:[^>]*-->")
SECTION_RE = re.compile(r"^## (\d+)\. (.+)$")
REGISTER_TITLE = "Symbol and formula register (whole document)"
DRAFT_REGISTER_TITLE = "Section register"
SUBSECTIONS = ("Takeaway", "Cited Findings", "Inferences", "Gaps")

Lines = list[tuple[int, str]]

_PROSE_STRIP = (
    re.compile(r"<!--.*?-->"),
    re.compile(r"`[^`]*`"),
    re.compile(r"\]\([^)]*\)"),
    re.compile(r"(?<![*\w])\*(?!\s)[^*]+(?<!\s)\*(?![*\w])"),
    re.compile(r'"[^"]*"'),
)


@dataclass
class Bullet:
    line: int
    text: str

    @property
    def anchor(self) -> str | None:
        m = FINDING_ANCHOR_RE.search(self.text)
        return m.group(1) if m else None

    @property
    def grades(self) -> list[str]:
        return GRADE_RE.findall(self.text)

    @property
    def tags(self) -> list[str]:
        return TAG_RE.findall(self.text)

    @property
    def claim(self) -> str:
        m = GRADE_RE.search(self.text)
        return self.text[: m.start()] if m else self.text

    @property
    def citation(self) -> str:
        m = GRADE_RE.search(self.text)
        return self.text[m.end() :] if m else ""


@dataclass
class Block:
    title: str
    line: int
    lines: Lines = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(t for _, t in self.lines)

    @property
    def bullets(self) -> list[Bullet]:
        out: list[Bullet] = []
        for n, t in self.lines:
            if t.startswith("- "):
                out.append(Bullet(n, t[2:]))
            elif out and t.startswith("  ") and t.strip():
                out[-1].text += " " + t.strip()
        return out


@dataclass
class Section:
    number: int | None
    title: str
    line: int
    blocks: list[Block] = field(default_factory=list)
    preamble: Lines = field(default_factory=list)

    def block(self, title: str) -> Block | None:
        for b in self.blocks:
            if b.title == title:
                return b
        return None


@dataclass
class Notes:
    title: str | None
    header: Lines
    sections: list[Section]
    register: Section | None

    @property
    def numbered(self) -> list[Section]:
        return [s for s in self.sections if s.number is not None]


def parse(text: str) -> Notes:
    title: str | None = None
    header: Lines = []
    sections: list[Section] = []
    current: Section | None = None
    block: Block | None = None
    in_fence = False
    for n, line in enumerate(text.splitlines(), start=1):
        if line.startswith("```"):
            in_fence = not in_fence
        if not in_fence and title is None and current is None and line.startswith("# "):
            title = line[2:].strip()
            continue
        if not in_fence and line.startswith("## "):
            m = SECTION_RE.match(line)
            number = int(m.group(1)) if m else None
            name = m.group(2).strip() if m else line[3:].strip()
            current = Section(number, name, n)
            sections.append(current)
            block = None
            continue
        if not in_fence and current is not None and line.startswith("### "):
            block = Block(line[4:].strip(), n)
            current.blocks.append(block)
            continue
        if current is None:
            header.append((n, line))
        elif block is None:
            current.preamble.append((n, line))
        else:
            block.lines.append((n, line))
    register = next((s for s in sections if s.number is None and s.title == REGISTER_TITLE), None)
    return Notes(title, header, sections, register)


def section_lines(section: Section) -> Lines:
    out = list(section.preamble)
    for b in section.blocks:
        out.append((b.line, f"### {b.title}"))
        out.extend(b.lines)
    return out


def table_after(lines: Lines, label: str) -> list[list[str]]:
    """Body rows of the first Markdown table after a line equal to `label`."""
    rows: list[list[str]] = []
    seen_label = False
    for _, line in lines:
        s = line.strip()
        if not seen_label:
            seen_label = s == label
            continue
        if s.startswith("|"):
            inner = s[1:-1] if s.endswith("|") and not s.endswith(r"\|") else s[1:]
            rows.append([c.strip() for c in re.split(r"(?<!\\)\|", inner)])
        elif rows:
            break
    return rows[2:]


def prose(line: str) -> str:
    """The part of a line written by the researcher: no citation, titles, quotes or anchors."""
    m = GRADE_RE.search(line)
    if m:
        line = line[: m.start()]
    for pattern in _PROSE_STRIP:
        line = pattern.sub(" ", line)
    return line
