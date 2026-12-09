# hkb tooling Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use kit:build-flow to execute this plan.

**Goal:** Build the `hkb` command, the config data, the agent definitions and the
`research-task` workflow that research, check and export the 13 notes files
described in `docs/plans/2026-12-09-hybrid-training-kb-design.md`.

**Architecture:** A small Python package (`src/hkb/`) with a functional core
(parse notes, load evidence logs, lint, cite, numbers, export) that takes plain
objects, and a thin argparse CLI that resolves files from task cards in
`config/tasks/`. `hkb fetch` downloads every cited source itself (Europe PMC
for PubMed records and open-access full text, Crossref for DOI metadata and
retraction notices, plain HTTP for web pages and PDFs) into a cache under
`~/data/hybrid-training-kb/raw/sources/`, so the checks compare agent claims
with text the agents did not supply. A Workflow script drives one task end to
end with four custom agents.

**Tech Stack:** Python 3.13, uv, httpx, PyYAML, pypdf, pytest, ruff, mypy
(strict), markdownlint-cli2 through bunx, Workflow JavaScript.

**Deviations from the design, decided while planning (2026-12-09):**

- Europe PMC is the single index for PubMed records (it mirrors PubMed and
  returns PMID, DOI, PMCID, abstract, licence and publication types in one
  call), so NCBI E-utilities and OpenAlex are not called. Retraction signals
  are Europe PMC publication type `Retracted Publication` and Crossref
  `updated-by` entries of type `retraction`. Both were confirmed live on
  PMID 31359349 (a retracted 2019 Sports Medicine meta-analysis).
- The evidence log row does not store the bullet's numbers. `hkb numbers`
  extracts them from the bullet itself, which removes one place for them to
  drift.
- Section drafts keep their own `### Section register`; the assembler merges
  them. Draft formula IDs are `<PREFIX>-<question><letter>` (e.g. `HV-3a`) and
  the assembler renumbers them `HV-1`, `HV-2`, ...
- The repo's `.markdownlint.yaml` gains `MD024: siblings_only` (every section
  repeats `### Takeaway`) and turns off MD036 (the spec's `**Terms**` and
  `**Formulas**` labels). The handoff copy stays verbatim and is excluded
  from markdownlint.

**Conventions for every task**

- Work in the worktree root:
  `~/Documents/hybrid-training-kb/.worktrees/hkb-tooling`.
- Run Python through uv: `uv run pytest ...`, `uv run ruff ...`,
  `uv run mypy`.
- British spelling in all prose, docs and messages. No em dashes anywhere.
- No absolute home paths, emails or IPs in tracked files.
- Never invent a citation, number, author or DOI, including in tests. All
  bibliographic fixture data below comes from live API responses captured
  on 2026-12-09. Fixtures marked synthetic are labelled so in the file.

---

## Tasks

### Task 1: Python project skeleton

**Files:**

- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `src/hkb/__init__.py`
- Create: `tests/test_smoke.py`
- Modify: `.markdownlint.yaml`

**Step 1: Write the failing test**

`tests/test_smoke.py`:

```python
import hkb


def test_version() -> None:
    assert hkb.__version__ == "0.1.0"
```

**Step 2: Create the project files**

`pyproject.toml`:

```toml
[project]
name = "hkb"
version = "0.1.0"
description = "Fetch, check and export the hybrid-training-kb research notes"
requires-python = ">=3.13"
dependencies = ["httpx>=0.28", "pyyaml>=6.0", "pypdf>=5.0"]

[project.scripts]
hkb = "hkb.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/hkb"]

[dependency-groups]
dev = ["pytest>=8", "ruff>=0.8", "mypy>=1.13", "types-PyYAML"]

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
ignore = ["E501"]   # ruff format wraps code; long messages stay on one line

[tool.mypy]
strict = true
files = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

`.python-version`:

```text
3.13
```

**Step 3: Run the test to verify it fails**

Run: `uv sync && uv run pytest tests/test_smoke.py -q`
Expected: FAIL with `ModuleNotFoundError: No module named 'hkb'` (or the build
fails because `src/hkb` does not exist).

**Step 4: Write the package marker**

`src/hkb/__init__.py`:

```python
"""Fetch, check and export the hybrid-training-kb research notes."""

__version__ = "0.1.0"
```

`src/hkb/cli.py` is created in Task 15; until then `[project.scripts]` points
at a module that does not exist, which uv tolerates at sync time.

**Step 5: Run the test to verify it passes**

Run: `uv sync && uv run pytest tests/test_smoke.py -q`
Expected: `1 passed`

**Step 6: Update the markdownlint config**

Replace `.markdownlint.yaml` with:

```yaml
default: true
MD013: false   # line length
MD024:
  siblings_only: true   # every notes section repeats ### Takeaway etc.
MD033: false   # inline html (finding anchors are HTML comments)
MD036: false   # the spec's **Terms** and **Formulas** labels
MD041: false   # first line heading
```

Run: `git ls-files '*.md' | grep -v '^docs/handoffs/' | xargs bunx --bun markdownlint-cli2 --config .markdownlint.yaml`
Expected: `Summary: 0 issues in 0 files`

---

### Task 2: Paths and atomic file writes

**Files:**

- Create: `src/hkb/paths.py`
- Create: `src/hkb/fileio.py`
- Test: `tests/test_paths.py`

**Step 1: Write the failing tests**

`tests/test_paths.py`:

```python
from pathlib import Path

import pytest

from hkb import paths
from hkb.fileio import write_text_atomic


def test_env_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HKB_REPO_ROOT", str(tmp_path / "repo"))
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path / "data"))
    assert paths.repo_root() == (tmp_path / "repo").resolve()
    assert paths.config_dir() == (tmp_path / "repo" / "config").resolve()
    assert paths.sources_dir() == (tmp_path / "data" / "raw" / "sources").resolve()


def test_default_repo_root_is_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HKB_REPO_ROOT", raising=False)
    assert (paths.repo_root() / "pyproject.toml").exists()


def test_task_paths_helpers(tmp_path: Path) -> None:
    tp = paths.TaskPaths(
        notes=tmp_path / "n.md",
        log_dir=tmp_path / "n.log",
        work_dir=tmp_path / "n.work",
        report_file=tmp_path / "r.md",
        report_note=tmp_path / "r_note.md",
    )
    assert tp.log_file(3) == tmp_path / "n.log" / "q3.jsonl"
    assert tp.draft_file(3) == tmp_path / "n.work" / "q3.md"
    assert tp.check_report(None) == tmp_path / "n.work" / "check_report.json"
    assert tp.check_report(2) == tmp_path / "n.work" / "q2_check.json"
    assert tp.covering_note == tmp_path / "n.work" / "covering_note.md"


def test_write_text_atomic_creates_parents(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "c.txt"
    write_text_atomic(target, "hello")
    write_text_atomic(target, "again")
    assert target.read_text(encoding="utf-8") == "again"
    assert [p.name for p in target.parent.iterdir()] == ["c.txt"]
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_paths.py -q`
Expected: FAIL with `ImportError` for `hkb.paths`.

**Step 3: Write the implementation**

`src/hkb/paths.py`:

```python
"""Where the repo, its config and the data root live."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_CHECKOUT = Path(__file__).resolve().parents[2]


def repo_root() -> Path:
    return Path(os.environ.get("HKB_REPO_ROOT", str(_CHECKOUT))).expanduser().resolve()


def config_dir() -> Path:
    return repo_root() / "config"


def data_root() -> Path:
    default = "~/data/hybrid-training-kb"
    return Path(os.environ.get("HKB_DATA_ROOT", default)).expanduser().resolve()


def sources_dir() -> Path:
    return data_root() / "raw" / "sources"


@dataclass(frozen=True)
class TaskPaths:
    notes: Path
    log_dir: Path
    work_dir: Path
    report_file: Path
    report_note: Path

    def log_file(self, question: int) -> Path:
        return self.log_dir / f"q{question}.jsonl"

    def draft_file(self, question: int) -> Path:
        return self.work_dir / f"q{question}.md"

    def check_report(self, draft: int | None) -> Path:
        name = "check_report.json" if draft is None else f"q{draft}_check.json"
        return self.work_dir / name

    @property
    def covering_note(self) -> Path:
        return self.work_dir / "covering_note.md"
```

`src/hkb/fileio.py`:

```python
"""Atomic writes, so concurrent agents never see half-written files."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_paths.py -q`
Expected: `4 passed`

---

### Task 3: Section 5 register, spelling list and config loaders

**Files:**

- Create: `config/register_section5.yaml`
- Create: `config/british_spelling.yaml`
- Create: `src/hkb/config.py`
- Test: `tests/test_register.py`
- Test: `tests/spec.py` (helpers that parse the handoff; not a test module)

**Step 1: Write the spec-parsing helpers and the failing tests**

`tests/spec.py`:

```python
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
```

`tests/test_register.py`:

```python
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
```

`tests/__init__.py`: create as an empty file so `tests.spec` imports.

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_register.py -q`
Expected: FAIL with `ImportError` for `hkb.config`.

**Step 3: Write the register data**

`config/register_section5.yaml` (transcribed from spec section 5; the tests
above compare it with the spec):

```yaml
# Handoff section 5 as data (decision 0002). Do not edit without the spec.
units: [kg, km, "min/km", W, m, kcal, "g/kg/day", h]
abbreviations:
  - "%1RM"
  - "%e1RM"
  - "%TM"
  - "1RM"
  - "xRM"
  - "e1RM"
  - "TM"
  - "ΔTM"
  - "ACSM"
  - "ACWR"
  - "AMPK"
  - "AMRAP"
  - "APRE"
  - "AU"
  - "BM"
  - "CE"
  - "CI"
  - "COD"
  - "CR-10"
  - "CrI"
  - "CSA"
  - "CV"
  - "DUP"
  - "EMG"
  - "ES"
  - "GRADE"
  - "HIIT"
  - "HRV"
  - "HRV Status"
  - "I²"
  - "IAP"
  - "ICC"
  - "IUSCA"
  - "LP"
  - "MD"
  - "MDC95"
  - "MICT"
  - "MMF"
  - "MVC"
  - "NP"
  - "NSCA"
  - "OHP"
  - "OR"
  - "PBT"
  - "PEDro"
  - "PNF"
  - "PR"
  - "QoE"
  - "r"
  - "R²"
  - "RAMP"
  - "RCT"
  - "RDL"
  - "RFESS"
  - "RIR"
  - "RMSSD"
  - "lnRMSSD"
  - "ROM"
  - "RPE"
  - "RTF"
  - "RTS"
  - "SAID"
  - "SD"
  - "SDNN"
  - "SEE"
  - "SIT"
  - "SMD"
  - "sRPE"
  - "SWC"
  - "t"
  - "TE"
  - "TL"
  - "Monotony"
  - "Strain"
  - "v"
  - "VBT"
  - "VL"
  - "VLoss"
  - "VO₂max"
  - "w"
  - "x"
reserved_symbols: [S, T, D, CS, CP, "W′", CSS, NPw, IF, FTP, HRR, HR, "H_J", "g₀", g, h]
formulas:
  F1: Relative intensity (100 × measure / reference maximum or threshold; was relative load %1RM)
  F2: Training max
  F3: Rep-based e1RM
  F4: Reps to failure
  F5: RPE = 10 − RIR
  F6: Prediction error
  F7: Load–velocity profile
  F8: Percentage decrement (velocity loss, % body-mass loss)
  F9: Volume load
  F10: Fractional weekly sets
  F11: Session load TL = sRPE × t
  F12: Daily and weekly load
  F13: Monotony
  F14: Strain
  F15: Typical error
  F16: Coefficient of variation
  F17: Smallest worthwhile change = 0.2 × between-subject SD
  F18: MDC95 = 1.96 · √2 · TE
  F19: HRV low flag (today's lnRMSSD < baseline mean − 1 SD over a ~10-day baseline)
  F20: Relative strength
  F21: Generator %TM schedule
  F22: Fixed-increment TM progression
banned:
  - pattern: '\bBP\b'
    message: 'BP is banned: write "bench press" or "blood pressure"'
  - pattern: '\bTTE\b'
    message: 'spell out "time to exhaustion" (TE means typical error)'
  - pattern: '\bIF\b(?=[^.]*\bfasting\b)|\bfasting\b[^.]*\bIF\b'
    message: 'IF means intensity factor: spell out "intermittent fasting" or use TRE'
  - pattern: '\bHR\b(?=[^.]*\bhazard\b)|\bhazard\b[^.]*\bHR\b'
    message: 'HR means heart rate: spell out "hazard ratio"'
allowed_acronyms: [AASM, ECSS, IOC, ISSN, NHMRC, NSF, SRS, WHO, DOI, ID, IDs, PMC, PMID, EU, UK, US, USA]
```

Check the `H_J` entry against the spec text: section 5 writes `*H*_J`, which
becomes `H_J` once asterisks are removed, so the reserved-symbol test passes.

`config/british_spelling.yaml`:

```yaml
# US spellings to flag in notes prose, with the British form. Words whose
# British form depends on meaning (program, practice, license, meter, tire,
# check) are left out on purpose.
us_to_uk:
  aging: ageing
  aluminum: aluminium
  anemia: anaemia
  anemic: anaemic
  anesthesia: anaesthesia
  behavior: behaviour
  behavioral: behavioural
  behaviors: behaviours
  canceled: cancelled
  center: centre
  centered: centred
  centers: centres
  centimeter: centimetre
  color: colour
  colors: colours
  counseling: counselling
  defense: defence
  diarrhea: diarrhoea
  edema: oedema
  endeavor: endeavour
  enroll: enrol
  esophagus: oesophagus
  estrogen: oestrogen
  favor: favour
  favorable: favourable
  favorite: favourite
  fetus: foetus
  fiber: fibre
  fibers: fibres
  flavor: flavour
  fueled: fuelled
  fueling: fuelling
  fulfill: fulfil
  glycemia: glycaemia
  glycemic: glycaemic
  gray: grey
  hematocrit: haematocrit
  hemoglobin: haemoglobin
  hemorrhage: haemorrhage
  hyperglycemia: hyperglycaemia
  hypoglycemia: hypoglycaemia
  ischemia: ischaemia
  kilometer: kilometre
  kilometers: kilometres
  labeled: labelled
  labor: labour
  liter: litre
  liters: litres
  maneuver: manoeuvre
  millimeter: millimetre
  modeling: modelling
  mold: mould
  orthopedic: orthopaedic
  pediatric: paediatric
  signaling: signalling
  skillful: skilful
  totaled: totalled
  traveling: travelling
  tumor: tumour
ize_exceptions: [size, sizes, sized, sizing, seize, seizes, seized, seizing, prize, prizes, capsize, maize, baize, assize]
```

**Step 4: Write the loaders**

`src/hkb/config.py`:

```python
"""Load the section 5 register, the spelling list and the task cards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from hkb.paths import TaskPaths, config_dir, data_root, repo_root

TASK_IDS = ("SM", "SC", "MO", "YG", "NB", "NM", "NT", "NA", "SL", "HV", "ME", "MH", "SO")
SPEC_RELPATH = "docs/handoffs/handoff_2026-12-07_research_tasks.md"


@dataclass(frozen=True)
class Question:
    n: int
    title: str
    text: str


@dataclass(frozen=True)
class TaskCard:
    id: str
    prefix: str
    title: str
    export_path: str
    questions: tuple[Question, ...]
    out_of_scope: str
    context: str | None = None

    @property
    def group(self) -> str:
        folder = self.export_path.split("/")[0]
        return folder.removesuffix(" knowledge base").lower().replace(" ", "_")

    @property
    def stem(self) -> str:
        return Path(self.export_path).stem


@dataclass(frozen=True)
class Banned:
    pattern: re.Pattern[str]
    message: str


@dataclass(frozen=True)
class Register:
    abbreviations: frozenset[str]
    reserved: frozenset[str]
    formulas: dict[str, str]
    banned: tuple[Banned, ...]
    allowed_acronyms: frozenset[str]

    @property
    def known_terms(self) -> frozenset[str]:
        return self.abbreviations | self.reserved


@dataclass(frozen=True)
class Spelling:
    us_to_uk: dict[str, str]
    ize_exceptions: frozenset[str]


def _load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_register() -> Register:
    data = _load_yaml(config_dir() / "register_section5.yaml")
    return Register(
        abbreviations=frozenset(str(a) for a in data["abbreviations"]),
        reserved=frozenset(str(s) for s in data["reserved_symbols"]),
        formulas={str(k): str(v) for k, v in data["formulas"].items()},
        banned=tuple(Banned(re.compile(b["pattern"]), b["message"]) for b in data["banned"]),
        allowed_acronyms=frozenset(str(a) for a in data["allowed_acronyms"]),
    )


def load_spelling() -> Spelling:
    data = _load_yaml(config_dir() / "british_spelling.yaml")
    return Spelling(
        us_to_uk={str(k): str(v) for k, v in data["us_to_uk"].items()},
        ize_exceptions=frozenset(str(w) for w in data["ize_exceptions"]),
    )


def load_task(task_id: str) -> TaskCard:
    tid = task_id.upper()
    if tid not in TASK_IDS:
        raise ValueError(f"unknown task {task_id!r}; expected one of {', '.join(TASK_IDS)}")
    data = _load_yaml(config_dir() / "tasks" / f"{tid.lower()}.yaml")
    context = data.get("context")
    return TaskCard(
        id=str(data["id"]),
        prefix=str(data["prefix"]),
        title=str(data["title"]),
        export_path=str(data["export_path"]),
        questions=tuple(
            Question(int(q["n"]), str(q["title"]), str(q["text"]).strip())
            for q in data["questions"]
        ),
        out_of_scope=str(data["out_of_scope"]).strip(),
        context=str(context).strip() if context else None,
    )


def task_paths(card: TaskCard) -> TaskPaths:
    base = repo_root() / "docs" / "research" / card.group
    report_dir = data_root() / "reports" / card.export_path.split("/")[0]
    return TaskPaths(
        notes=base / f"{card.stem}.md",
        log_dir=base / f"{card.stem}.log",
        work_dir=base / f"{card.stem}.work",
        report_file=report_dir / f"{card.stem}.md",
        report_note=report_dir / f"{card.stem}_covering_note.md",
    )
```

**Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_register.py -q`
Expected: `5 passed`. If `test_abbreviations_match_spec` fails, print both sets'
differences and fix the YAML to match the spec, never the other way round.

---

### Task 4: The 13 task cards

**Files:**

- Create: `config/tasks/hv.yaml` (given in full below)
- Create: `config/tasks/sm.yaml`, `sc.yaml`, `mo.yaml`, `yg.yaml`, `nb.yaml`,
  `nm.yaml`, `nt.yaml`, `na.yaml`, `sl.yaml`, `me.yaml`, `mh.yaml`, `so.yaml`
- Test: `tests/test_task_cards.py`

**Step 1: Write the failing tests**

`tests/test_task_cards.py`:

```python
from pathlib import Path

import pytest

from hkb.config import TASK_IDS, load_task, task_paths
from tests.spec import spec_cards

SPEC = spec_cards()


def _norm(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.parametrize("tid", TASK_IDS)
def test_card_matches_spec(tid: str) -> None:
    card = load_task(tid)
    spec = SPEC[tid]
    assert card.id == tid
    assert card.prefix == spec["prefix"] == tid
    assert card.title == spec["title"]
    assert card.export_path == spec["file"]
    assert [q.title for q in card.questions] == spec["questions"]
    assert [q.n for q in card.questions] == list(range(1, len(card.questions) + 1))
    assert all(q.text for q in card.questions)
    assert _norm(card.out_of_scope) == spec["out_of_scope"]
    assert (_norm(card.context) if card.context else None) == spec["context"]


def test_groups() -> None:
    groups = {load_task(t).export_path.split("/")[0]: load_task(t).group for t in TASK_IDS}
    assert groups == {
        "Strongman knowledge base": "strongman",
        "Mobility knowledge base": "mobility",
        "Nutrition baseline knowledge base": "nutrition_baseline",
        "Nutrition plan knowledge base": "nutrition_plan",
        "Sleep knowledge base": "sleep",
        "Mental knowledge base": "mental",
        "Social knowledge base": "social",
    }


def test_hv_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path))
    card = load_task("hv")
    paths = task_paths(card)
    assert paths.notes.parts[-3:] == ("research", "sleep", "recovery_monitoring_thresholds.md")
    assert paths.log_dir.name == "recovery_monitoring_thresholds.log"
    assert paths.report_file == (
        tmp_path.resolve()
        / "reports"
        / "Sleep knowledge base"
        / "recovery_monitoring_thresholds.md"
    )


def test_unknown_task() -> None:
    with pytest.raises(ValueError):
        load_task("XX")
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_task_cards.py -q`
Expected: FAIL with `FileNotFoundError` for `config/tasks/sm.yaml` and the
others.

**Step 3: Write the HV card**

`config/tasks/hv.yaml`:

```yaml
id: HV
prefix: HV
title: Recovery monitoring and autoregulation thresholds
export_path: Sleep knowledge base/recovery_monitoring_thresholds.md
context: >-
  the plans swap a hard session for an easy one when HRV or sleep is below the
  personal baseline. Gym KB 04 has a provisional HRV low-flag rule (F19: today's
  lnRMSSD < 10-day baseline mean − 1 SD). This task produces the evidence for the
  final rule.
questions:
  - n: 1
    title: HRV measurement
    text: |
      - rMSSD and lnRMSSD;
      - overnight vs morning readings;
      - how consumer overnight HRV features work (e.g. Garmin HRV Status: overnight average, 7-day average vs baseline band);
      - their validity against ECG.
  - n: 2
    title: HRV-guided training
    text: |
      meta-analyses of endurance outcomes, and any data in strength or concurrent training.
  - n: 3
    title: Decision rules
    text: |
      - smallest-worthwhile-change bands (e.g. 7-day rolling lnRMSSD ± 0.5 SD);
      - single-day vs rolling-average triggers;
      - coefficient of variation of HRV as a marker;
      - combining HRV with resting HR, sleep and subjective wellness.

      Compare these with F19 and recommend.
  - n: 4
    title: Other daily readiness markers
    text: |
      - resting HR trends;
      - consumer wearable readiness and stress scores, e.g. Garmin Body Battery and stress score (validity);
      - short wellness questionnaires (e.g. Hooper index, McLean), with their reliability.
  - n: 5
    title: Overreaching and overtraining
    text: |
      definitions (ECSS/ACSM consensus), markers, prevalence in recreational athletes; illness and training ("above the neck" rule and return-to-training guidance).
  - n: 6
    title: Writing the autoregulation rule
    text: |
      - thresholds for "below baseline";
      - how many low days trigger a swap;
      - false-positive rates;
      - confounders (alcohol, heat, travel, late training, illness).

      Make it a concrete, evidence-graded proposal.
out_of_scope: sleep need and hygiene (task SL); chronic stress measurement and interventions (task ME).
```

**Step 4: Transcribe the other 12 cards**

For each task card in spec section 8
(`docs/handoffs/handoff_2026-12-07_research_tasks.md`), write
`config/tasks/<id lowercased>.yaml` in exactly the HV schema:

- `id` and `prefix`: the two-letter task ID.
- `title`: the heading text after `### Task XX:`, verbatim.
- `export_path`: the `**File:**` value, verbatim, spaces included.
- `context`: only SM and HV have a `**Context:**` line; copy it verbatim
  (including its lower-case first letter). Omit the key for the others.
- `questions`: one entry per numbered question. `title` is the bold text with
  any trailing colon removed, verbatim (SC question 4 is
  `"Practitioner frameworks [practitioner]"`; double-quote any title that
  contains `[` or `:`). `text` is the rest of the question, verbatim: the text
  after the bold title, then its sub-bullets and any trailing sentence.
- `out_of_scope`: the `**Out of scope:**` text verbatim, including the final
  full stop.

Copy, do not paraphrase. The test compares titles, export paths, question
titles, context and out-of-scope text with the spec.

**Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_task_cards.py -q`
Expected: `16 passed`

---

### Task 5: Issue reports and text normalisation

**Files:**

- Create: `src/hkb/report.py`
- Create: `src/hkb/textnorm.py`
- Test: `tests/test_report.py`
- Test: `tests/test_textnorm.py`

**Step 1: Write the failing tests**

`tests/test_report.py`:

```python
import json
from pathlib import Path

from hkb.report import FAIL, WARN, Issue, Report, RowResult


def test_counts_and_json(tmp_path: Path) -> None:
    report = Report("HV", "final")
    report.issues = [Issue(FAIL, "lint", "L1", "x", 3), Issue(WARN, "lint", "L5", "y")]
    report.rows = [
        RowResult("HV-1-01", "PASS"),
        RowResult("HV-1-02", "UNCHECKABLE", ("no text",)),
        RowResult("HV-1-03", "FAIL"),
    ]
    assert report.fails == 1
    assert report.counts() == {
        "fail": 1,
        "warn": 1,
        "findings": 3,
        "pass": 1,
        "uncheckable": 1,
        "numbers_fail": 1,
    }
    out = tmp_path / "w" / "r.json"
    report.write(out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["counts"]["fail"] == 1
    assert data["issues"][0]["line"] == 3
    assert data["rows"][1]["notes"] == ["no text"]


def test_render() -> None:
    issue = Issue(FAIL, "cite", "C2", "bad", 4, "HV-1-01")
    assert issue.render() == "FAIL cite C2 line 4 [HV-1-01]: bad"
    assert Issue(WARN, "lint", "L5", "short").render() == "WARN lint L5: short"
```

`tests/test_textnorm.py`:

```python
from hkb.textnorm import canonical, extract_numbers, extract_years, normalise, squash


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
    text = "1RM, %1RM, e1RM, VO₂max, F19, CR-10, HV-3, I² and lnRMSSD"
    assert extract_numbers(text) == set()


def test_ranges_are_not_negative() -> None:
    assert extract_numbers("1.6\u20132.2 g/kg/day and 2-4 sets") == {"1.6", "2.2", "2", "4"}


def test_strips_ci_label_kb_refs_links_and_code() -> None:
    text = "95% CI (see Gym KB 05) [PMID 1](https://x.org/123) `9` <!-- F:HV-1-01 --> see sections 2 and 3"
    assert extract_numbers(text) == {"1"}


def test_extract_years() -> None:
    assert extract_years("Morton et al. 2018, PMID 28698222, 1.62") == {"2018"}
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_report.py tests/test_textnorm.py -q`
Expected: FAIL with `ImportError`.

**Step 3: Write the implementation**

`src/hkb/report.py`:

```python
"""Issues found by the checks, per-finding results and the JSON report."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from hkb.fileio import write_text_atomic

FAIL = "FAIL"
WARN = "WARN"
INFO = "INFO"


@dataclass(frozen=True)
class Issue:
    level: str
    check: str
    code: str
    message: str
    line: int | None = None
    finding: str | None = None

    def render(self) -> str:
        where = f" line {self.line}" if self.line is not None else ""
        fid = f" [{self.finding}]" if self.finding else ""
        return f"{self.level} {self.check} {self.code}{where}{fid}: {self.message}"


@dataclass(frozen=True)
class RowResult:
    id: str
    status: str
    notes: tuple[str, ...] = ()


@dataclass
class Report:
    task: str
    mode: str
    issues: list[Issue] = field(default_factory=list)
    rows: list[RowResult] = field(default_factory=list)

    @property
    def fails(self) -> int:
        return sum(1 for i in self.issues if i.level == FAIL)

    def counts(self) -> dict[str, int]:
        statuses = [r.status for r in self.rows]
        return {
            "fail": self.fails,
            "warn": sum(1 for i in self.issues if i.level == WARN),
            "findings": len(self.rows),
            "pass": statuses.count("PASS"),
            "uncheckable": statuses.count("UNCHECKABLE"),
            "numbers_fail": statuses.count("FAIL"),
        }

    def to_json(self) -> str:
        payload = {
            "task": self.task,
            "mode": self.mode,
            "counts": self.counts(),
            "issues": [asdict(i) for i in self.issues],
            "rows": [asdict(r) for r in self.rows],
        }
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    def write(self, path: Path) -> None:
        write_text_atomic(path, self.to_json())
```

`src/hkb/textnorm.py`:

```python
"""Text normalisation and number extraction shared by the checks."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212"), "-")
_QUOTES = {ord("\u2018"): "'", ord("\u2019"): "'", ord("\u201c"): '"', ord("\u201d"): '"'}
_MIDDLE_DOT_DECIMAL = re.compile(r"(?<=\d)\u00b7(?=\d)")

_NUMBER = re.compile(
    r"(?<![A-Za-z0-9_.])(?<![A-Za-z]-)"
    r"(-?)(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?![A-Za-z0-9_])"
)
_STRIP_BEFORE_NUMBERS = (
    re.compile(r"<!--.*?-->", re.S),
    re.compile(r"`[^`]*`"),
    re.compile(r"\]\([^)]*\)"),
    re.compile(r"95\s*%\s*(?:CI|CrI|confidence interval|credible interval)", re.I),
    re.compile(r"\b(?:Gym\s+)?KB\s+\d+\b"),
    re.compile(r"\b(?:sections?|questions?|tasks?)\s+\d+(?:\s*(?:,|and|to)\s*\d+)*", re.I),
)


def normalise(text: str) -> str:
    """NFKC, ASCII dashes and quotes, full stops for middle-dot decimals."""
    t = unicodedata.normalize("NFKC", text)
    t = t.translate(_DASHES).translate(_QUOTES)
    return _MIDDLE_DOT_DECIMAL.sub(".", t)


def squash(text: str) -> str:
    """Normalise, drop all whitespace and casefold, for containment checks."""
    return re.sub(r"\s+", "", normalise(text)).casefold()


def canonical(token: str) -> str:
    try:
        value = Decimal(token.replace(",", ""))
    except InvalidOperation:
        return token
    text = format(value.normalize(), "f")
    return "0" if text in ("0", "-0") else text


def extract_numbers(text: str) -> set[str]:
    t = normalise(text)
    for pattern in _STRIP_BEFORE_NUMBERS:
        t = pattern.sub(" ", t)
    return {canonical(sign + number) for sign, number in _NUMBER.findall(t)}


def extract_years(text: str) -> set[str]:
    return {n for n in extract_numbers(text) if n.isdigit() and 1900 <= int(n) <= 2099}
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_report.py tests/test_textnorm.py -q`
Expected: `10 passed`

---

### Task 6: Notes parser and shared test fixtures

**Files:**

- Create: `src/hkb/notes.py`
- Create: `tests/conftest.py`
- Create: `tests/fixtures/epmc_28698222.json`
- Test: `tests/test_notes.py`

**Step 1: Write the fixture data**

`tests/fixtures/epmc_28698222.json` (Europe PMC `resultType=core` response for
PMID 28698222, captured 2026-12-09, trimmed to the fields `hkb` reads):

```json
{"hitCount": 1, "resultList": {"result": [{"id": "28698222", "source": "MED", "pmid": "28698222", "pmcid": "PMC5867436", "doi": "10.1136/bjsports-2017-097608", "title": "A systematic review, meta-analysis and meta-regression of the effect of protein supplementation on resistance training-induced gains in muscle mass and strength in healthy adults.", "pubYear": "2018", "isOpenAccess": "Y", "license": "cc by-nc", "abstractText": "<h4>Objective</h4>We performed a systematic review, meta-analysis and meta-regression to determine if dietary protein supplementation augments resistance exercise training (RET)-induced gains in muscle mass and strength.<h4>Data sources</h4>A systematic search of Medline, Embase, CINAHL and SportDiscus.<h4>Eligibility criteria</h4>Only randomised controlled trials with RET ≥6 weeks in duration and dietary protein supplementation.<h4>Design</h4>Random-effects meta-analyses and meta-regressions with four a priori determined covariates. Two-phase break point analysis was used to determine the relationship between total protein intake and changes in fat-free mass (FFM).<h4>Results</h4>Data from 49 studies with 1863 participants showed that dietary protein supplementation significantly (all p<0.05) increased changes (means (95% CI)) in: strength-one-repetition-maximum (2.49 kg (0.64, 4.33)), FFM (0.30 kg (0.09, 0.52)) and muscle size-muscle fibre cross-sectional area (CSA; 310 µm<sup>2</sup> (51, 570)) and mid-femur CSA (7.2 mm<sup>2</sup> (0.20, 14.30)) during periods of prolonged RET. The impact of protein supplementation on gains in FFM was reduced with increasing age (-0.01 kg (-0.02,-0.00), p=0.002) and was more effective in resistance-trained individuals (0.75 kg (0.09, 1.40), p=0.03). Protein supplementation beyond total protein intakes of 1.62 g/kg/day resulted in no further RET-induced gains in FFM.<h4>Summary/conclusion</h4>Dietary protein supplementation significantly enhanced changes in muscle strength and size during prolonged RET in healthy adults. Increasing age reduces and training experience increases the efficacy of protein supplementation during RET. With protein supplementation, protein intakes at amounts greater than ~1.6 g/kg/day do not further contribute RET-induced gains in FFM.", "authorList": {"author": [{"lastName": "Morton", "fullName": "Morton RW"}, {"lastName": "Murphy", "fullName": "Murphy KT"}, {"lastName": "McKellar", "fullName": "McKellar SR"}]}, "journalInfo": {"journal": {"title": "British journal of sports medicine"}}, "pubTypeList": {"pubType": ["Meta-Analysis", "Systematic Review", "systematic-review", "Journal Article"]}}]}}
```

**Step 2: Write the shared fixtures**

`tests/conftest.py`:

```python
"""Shared fixtures: a two-question HV card, valid notes and drafts, log rows, a cached source.

The bibliographic data is PMID 28698222 (Morton et al. 2018) as Europe PMC returned it
on 2026-12-09. The notes text is a test fixture, not research output.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from hkb.config import Question, Register, Spelling, TaskCard, load_register, load_spelling

FIXTURES = Path(__file__).parent / "fixtures"


def epmc_result(name: str) -> dict[str, Any]:
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    result: dict[str, Any] = data["resultList"]["result"][0]
    return result


MORTON = epmc_result("epmc_28698222.json")
MORTON_TITLE = MORTON["title"].rstrip(".")
MORTON_ABSTRACT = re.sub(
    r"\s+", " ", re.sub(r"</?[A-Za-z][^<>]*>", " ", MORTON["abstractText"])
).strip()
MORTON_CITE = (
    f"(Morton et al. 2018, *{MORTON_TITLE}*, British Journal of Sports Medicine, "
    "[PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/))"
)
MORTON_SOURCE: dict[str, Any] = {
    "pmid": "28698222",
    "doi": "10.1136/bjsports-2017-097608",
    "first_author": "Morton",
    "year": 2018,
    "title": MORTON_TITLE,
    "locator": "abstract",
}


def make_card() -> TaskCard:
    return TaskCard(
        id="HV",
        prefix="HV",
        title="Recovery monitoring and autoregulation thresholds",
        export_path="Sleep knowledge base/recovery_monitoring_thresholds.md",
        questions=(
            Question(1, "HRV measurement", "rMSSD and lnRMSSD."),
            Question(2, "HRV-guided training", "Meta-analyses of endurance outcomes."),
        ),
        out_of_scope="sleep need and hygiene (task SL).",
    )


HEADER = """# Recovery monitoring and autoregulation thresholds

> Researcher notes, 2026-12-09. Scope: test fixture. Out of scope (covered elsewhere): sleep need (task SL).
> Evidence tags: [Strong] / [Moderate] / [Limited]; [practitioner]; [preprint]; [secondary].
> Reused glossary terms: BM. Provisional formula IDs: HV-1 (see register).

"""


def section_1(formula_id: str) -> str:
    return f"""## 1. HRV measurement

### Takeaway

Protein supplementation adds a small amount of fat-free mass during resistance training. The gain levels off at a total intake of about 1.6 g/kg/day.

### Cited Findings

- Protein supplementation beyond a total intake of 1.62 g/kg/day gave no further gain in fat-free mass, across 49 studies and 1863 participants. [Moderate] {MORTON_CITE} <!-- F:HV-1-01 -->

### Inferences

- Intake targets above the plateau add cost without adding lean mass, as {formula_id} expresses.

### Gaps

- No trial in this sample tested hybrid training specifically.
"""


SECTION_2 = """## 2. HRV-guided training

### Takeaway

Supplement effects on fat-free mass were positive. They were larger in trained people.

### Cited Findings

- In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018). [Moderate] [secondary] (Morton et al. 2018, [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-2-01 -->

### Inferences

- Trained lifters may see more benefit.

### Gaps

- The 0.75 kg figure is checked against the abstract only. <!-- S:HV-2-01 -->
"""


def register_tables(formula_id: str) -> str:
    return f"""**Terms**

| Term / abbreviation | Definition | Unit | Status (reused / new / clash) and note |
| --- | --- | --- | --- |
| BM | Body mass | kg | reused |
| PI | Total protein intake | g/kg/day | new |

**Formulas**

| Provisional ID | Name | Formula | Variables (all listed in Terms) | Source |
| --- | --- | --- | --- | --- |
| {formula_id} | Protein plateau | PI ≤ 1.62 | PI | Morton et al. 2018 |
"""


GOOD_NOTES = (
    HEADER
    + section_1("HV-1")
    + "\n"
    + SECTION_2
    + "\n## Symbol and formula register (whole document)\n\n"
    + register_tables("HV-1")
)
GOOD_DRAFT_1 = section_1("HV-1a") + "\n### Section register\n\n" + register_tables("HV-1a")

ROW_1: dict[str, Any] = {
    "id": "HV-1-01",
    "finding": "No further fat-free mass gain above a total protein intake of 1.62 g/kg/day.",
    "sources": [
        {
            **MORTON_SOURCE,
            "quote": (
                "Data from 49 studies with 1863 participants ... Protein supplementation beyond "
                "total protein intakes of 1.62 g/kg/day resulted in no further RET-induced "
                "gains in FFM."
            ),
        }
    ],
    "grade": "Moderate",
    "tags": [],
    "kind": "reported",
}
ROW_2: dict[str, Any] = {
    "id": "HV-2-01",
    "finding": "The fat-free mass effect was larger in resistance-trained people.",
    "sources": [
        {
            **MORTON_SOURCE,
            "quote": (
                "was more effective in resistance-trained individuals (0.75 kg (0.09, 1.40), p=0.03)"
            ),
        }
    ],
    "grade": "Moderate",
    "tags": ["secondary"],
    "kind": "reported",
}


def morton_record() -> dict[str, Any]:
    return {
        "key": "pmid:28698222",
        "status": "ok",
        "fetched_at": "2026-12-09",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/28698222/",
        "pmid": "28698222",
        "doi": "10.1136/bjsports-2017-097608",
        "pmcid": "PMC5867436",
        "title": MORTON["title"],
        "authors": ["Morton", "Murphy", "McKellar"],
        "year": 2018,
        "journal": "British journal of sports medicine",
        "abstract": MORTON_ABSTRACT,
        "fulltext": "",
        "page_text": "",
        "license": "cc by-nc",
        "retracted": False,
        "error": None,
        "sha256": "0" * 64,
    }


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.fixture
def card() -> TaskCard:
    return make_card()


@pytest.fixture
def register() -> Register:
    return load_register()


@pytest.fixture
def spelling() -> Spelling:
    return load_spelling()
```

**Step 3: Write the failing tests**

`tests/test_notes.py`:

```python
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
```

**Step 4: Run the tests to verify they fail**

Run: `uv run pytest tests/test_notes.py -q`
Expected: FAIL with `ImportError` for `hkb.notes`.

**Step 5: Write the implementation**

`src/hkb/notes.py`:

```python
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
```

**Step 6: Run the tests to verify they pass**

Run: `uv run pytest tests/test_notes.py -q`
Expected: `7 passed`

---

### Task 7: Evidence log loader

**Files:**

- Create: `src/hkb/evidence.py`
- Test: `tests/test_evidence.py`

**Step 1: Write the failing tests**

`tests/test_evidence.py`:

```python
import copy
import json
from pathlib import Path

from hkb.evidence import load_rows
from tests.conftest import ROW_1, ROW_2, write_rows


def test_loads_valid_rows(tmp_path: Path) -> None:
    write_rows(tmp_path / "q1.jsonl", [ROW_1])
    write_rows(tmp_path / "q2.jsonl", [ROW_2])
    rows, issues = load_rows([tmp_path / "q1.jsonl", tmp_path / "q2.jsonl"], "HV")
    assert issues == []
    assert [r.id for r in rows] == ["HV-1-01", "HV-2-01"]
    assert rows[0].sources[0].key == "pmid:28698222"
    assert rows[1].tags == ("secondary",)


def test_source_keys() -> None:
    from hkb.evidence import SourceRef

    def ref(**kw: str) -> SourceRef:
        base = dict(
            pmid=None,
            doi=None,
            url=None,
            first_author=None,
            year=None,
            title=None,
            quote="q",
            locator="abstract",
        )
        base.update(kw)
        return SourceRef(**base)  # type: ignore[arg-type]

    assert ref(doi="10.1136/BJSPORTS-2017-097608").key == "doi:10.1136/bjsports-2017-097608"
    assert ref(url="https://example.org/a").key.startswith("url:")
    assert len(ref(url="https://example.org/a").key) == len("url:") + 16


def test_reports_bad_rows(tmp_path: Path) -> None:
    bad = copy.deepcopy(ROW_1)
    bad["id"] = "SL-1-01"
    bad["grade"] = "High"
    bad["sources"][0]["quote"] = ""
    derived = copy.deepcopy(ROW_1)
    derived["id"] = "HV-1-02"
    derived["kind"] = "derived"
    path = tmp_path / "q1.jsonl"
    path.write_text(json.dumps(bad) + "\nnot json\n" + json.dumps(derived) + "\n", encoding="utf-8")
    rows, issues = load_rows([path], "HV")
    assert rows == []
    codes = [(i.code, i.line) for i in issues]
    assert ("E3-row", 1) in codes and ("E2-json", 2) in codes and ("E3-row", 3) in codes
    assert "must look like HV-" in issues[0].message
    assert "derivation and inputs" in issues[2].message


def test_missing_file_and_duplicates(tmp_path: Path) -> None:
    write_rows(tmp_path / "q1.jsonl", [ROW_1, ROW_1])
    rows, issues = load_rows([tmp_path / "q1.jsonl", tmp_path / "q9.jsonl"], "HV")
    assert {i.code for i in issues} == {"E1-missing", "E4-duplicate"}
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_evidence.py -q`
Expected: FAIL with `ImportError` for `hkb.evidence`.

**Step 3: Write the implementation**

`src/hkb/evidence.py`:

```python
"""The evidence log: one JSON object per finding, one JSONL file per question."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hkb.notes import GRADES, TAGS
from hkb.report import FAIL, Issue

KINDS = ("reported", "derived")
ID_RE = re.compile(r"^([A-Z]{2})-(\d+)-(\d+)$")


@dataclass(frozen=True)
class SourceRef:
    pmid: str | None
    doi: str | None
    url: str | None
    first_author: str | None
    year: int | None
    title: str | None
    quote: str
    locator: str

    @property
    def key(self) -> str:
        if self.pmid:
            return f"pmid:{self.pmid}"
        if self.doi:
            return f"doi:{self.doi.lower()}"
        url = self.url or ""
        return "url:" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class LogRow:
    id: str
    finding: str
    sources: tuple[SourceRef, ...]
    grade: str
    tags: tuple[str, ...]
    kind: str
    derivation: str | None
    inputs: tuple[str, ...]
    line: int
    file: str


def _text(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    return str(value).strip() if value not in (None, "") else None


def _source(raw: dict[str, Any]) -> SourceRef:
    year = raw.get("year")
    return SourceRef(
        pmid=_text(raw, "pmid"),
        doi=_text(raw, "doi"),
        url=_text(raw, "url"),
        first_author=_text(raw, "first_author"),
        year=int(year) if year not in (None, "") else None,
        title=_text(raw, "title"),
        quote=str(raw.get("quote") or ""),
        locator=str(raw.get("locator") or ""),
    )


def _problems(raw: Any, prefix: str) -> list[str]:
    if not isinstance(raw, dict):
        return ["row is not a JSON object"]
    out: list[str] = []
    m = ID_RE.match(str(raw.get("id", "")))
    if not m or m.group(1) != prefix:
        out.append(f"id {raw.get('id')!r} must look like {prefix}-<question>-<nn>")
    if not str(raw.get("finding") or "").strip():
        out.append("finding is empty")
    if raw.get("grade") not in GRADES:
        out.append(f"grade must be one of {', '.join(GRADES)}")
    tags = raw.get("tags") or []
    if not isinstance(tags, list) or any(t not in TAGS for t in tags):
        out.append(f"tags must be a list drawn from {', '.join(TAGS)}")
    kind = raw.get("kind")
    if kind not in KINDS:
        out.append(f"kind must be one of {', '.join(KINDS)}")
    if kind == "derived" and (not raw.get("derivation") or not raw.get("inputs")):
        out.append("a derived row needs derivation and inputs")
    sources = raw.get("sources")
    if not isinstance(sources, list) or not sources:
        out.append("sources must be a non-empty list")
        return out
    for i, s in enumerate(sources):
        if not isinstance(s, dict) or not (s.get("pmid") or s.get("doi") or s.get("url")):
            out.append(f"source {i} needs a pmid, doi or url")
        elif not str(s.get("quote") or "").strip():
            out.append(f"source {i} has no quote")
        elif not str(s.get("locator") or "").strip():
            out.append(f"source {i} has no locator")
    return out


def load_rows(paths: list[Path], prefix: str) -> tuple[list[LogRow], list[Issue]]:
    rows: list[LogRow] = []
    issues: list[Issue] = []
    for path in paths:
        if not path.exists():
            issues.append(
                Issue(FAIL, "log", "E1-missing", f"evidence log {path.name} does not exist")
            )
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                issues.append(Issue(FAIL, "log", "E2-json", f"{path.name}: {exc.msg}", n))
                continue
            problems = _problems(raw, prefix)
            if problems:
                fid = raw.get("id") if isinstance(raw, dict) else None
                message = f"{path.name}: " + "; ".join(problems)
                issues.append(Issue(FAIL, "log", "E3-row", message, n, fid))
                continue
            rows.append(
                LogRow(
                    id=raw["id"],
                    finding=raw["finding"],
                    sources=tuple(_source(s) for s in raw["sources"]),
                    grade=raw["grade"],
                    tags=tuple(raw.get("tags") or []),
                    kind=raw["kind"],
                    derivation=raw.get("derivation"),
                    inputs=tuple(str(x) for x in raw.get("inputs") or []),
                    line=n,
                    file=path.name,
                )
            )
    ids = [r.id for r in rows]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(
            Issue(FAIL, "log", "E4-duplicate", f"id {dup} appears more than once", finding=dup)
        )
    return rows, issues
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_evidence.py -q`
Expected: `4 passed`

---

### Task 8: Lint, part 1: structure, grades, anchors and secondary findings

**Files:**

- Create: `src/hkb/lint.py`
- Test: `tests/test_lint_structure.py`

**Step 1: Write the failing tests**

`tests/test_lint_structure.py`:

```python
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
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_lint_structure.py -q`
Expected: FAIL with `ImportError` for `hkb.lint`.

**Step 3: Write the implementation**

`src/hkb/lint.py`:

```python
"""Structure, grading, register, terminology, spelling and dash rules for notes files."""

from __future__ import annotations

import re

from hkb.config import Register, Spelling, TaskCard
from hkb.notes import (
    DRAFT_REGISTER_TITLE,
    GAP_ANCHOR_RE,
    GRADES,
    LABEL_RE,
    SUBSECTIONS,
    TAGS,
    Notes,
    Section,
    parse,
)
from hkb.report import FAIL, WARN, Issue

HEADER_PREFIXES = ("> Researcher notes,", "> Evidence tags:", "> Reused glossary terms:")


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
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_lint_structure.py -q`
Expected: `7 passed`

---

### Task 9: Lint, part 2: formula IDs and the register

**Files:**

- Modify: `src/hkb/lint.py`
- Test: `tests/test_lint_register.py`

**Step 1: Write the failing tests**

`tests/test_lint_register.py`:

```python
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
    text = GOOD_NOTES.replace("| PI ≤ 1.62 | PI |", "| PI ≤ 1.62 | PI, Q |")
    assert "L11-variables" in fails(text, card, register, spelling)
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_lint_register.py -q`
Expected: FAIL: the new codes are not produced yet.

**Step 3: Add the register checks**

In `src/hkb/lint.py`, extend the `hkb.notes` import list with `ANY_ANCHOR_RE`,
`REGISTER_TITLE`, `section_lines` and `table_after`, add
`from hkb.config import TASK_IDS`, and add these definitions below
`HEADER_PREFIXES`:

```python
STATUS_WORDS = ("reused", "new", "clash")
ID_RE = re.compile(r"\b(" + "|".join(TASK_IDS) + r")-(\d+)([a-z]?)\b(?!-\d)")
Lines = list[tuple[int, str]]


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
```

Then add two lines to the end of `lint_notes`, before `return issues`:

```python
    issues += _formula_ids(text, notes, card, draft)
    issues += _register(notes, register, draft)
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_lint_structure.py tests/test_lint_register.py -q`
Expected: `14 passed`

---

### Task 10: Lint, part 3: banned terms, abbreviations, spelling, dashes and depth

**Files:**

- Modify: `src/hkb/lint.py`
- Test: `tests/test_lint_prose.py`

**Step 1: Write the failing tests**

`tests/test_lint_prose.py`:

```python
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
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_lint_prose.py -q`
Expected: FAIL: no L8, L12, L13, L14 or L15 codes yet.

**Step 3: Add the prose and depth checks**

In `src/hkb/lint.py`, extend the `hkb.notes` import list with `prose`, change
the report import to `from hkb.report import FAIL, INFO, WARN, Issue`, and add:

```python
DEPTH_MIN_BYTES = 50_000
DEPTH_MAX_BYTES = 100_000
ABBREV_RE = re.compile(r"\b[A-Za-z]*[A-Z]{2,}[A-Za-z0-9]*\b")
EN_DASH_RANGE_RE = re.compile(r"\d\s?\u2013\s?\d")
IZE_RE = re.compile(r"\b[A-Za-z]+?(?:iz|yz)(?:e|es|ed|ing|ation|ations|er|ers)\b")
WORD_RE = re.compile(r"[A-Za-z]+")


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
        if in_fence or raw.lstrip().startswith("|"):
            continue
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
```

Then add to the end of `lint_notes`, before `return issues`:

```python
    issues += _prose(text, notes, register, spelling, draft)
    if draft is None:
        issues += _depth(text)
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_lint_structure.py tests/test_lint_register.py tests/test_lint_prose.py -q`
Expected: `21 passed`. If `test_good_notes_only_warn_on_depth` shows an extra
L12 warning, print it: every abbreviation in `GOOD_NOTES` should be a section
5 term, an allowed acronym, a Terms row or a task prefix; fix the rule, not
the fixture.

---

### Task 11: Source fetching, cache and `data/SOURCES.md`

**Files:**

- Create: `src/hkb/sources.py`
- Create: `tests/fixtures/epmc_31359349.json`, `tests/fixtures/epmc_29191882.json`,
  `tests/fixtures/epmc_empty.json`, `tests/fixtures/crossref_morton.json`,
  `tests/fixtures/crossref_31359349.json`, `tests/fixtures/fulltext_PMC5867436.xml`
- Test: `tests/test_sources.py`

**Step 1: Write the fixtures**

Europe PMC and Crossref fixtures were captured live on 2026-12-09 and trimmed
to the fields `hkb` reads.

`tests/fixtures/epmc_31359349.json` (a retracted 2019 meta-analysis):

```json
{"hitCount": 1, "resultList": {"result": [{"id": "31359349", "source": "MED", "pmid": "31359349", "doi": "10.1007/s40279-019-01152-3", "title": "RETRACTED ARTICLE: Determining the Sites of Neural Adaptations to Resistance Training: A Systematic Review and Meta-Analysis.", "pubYear": "2019", "isOpenAccess": "N", "authorList": {"author": [{"lastName": "Siddique", "fullName": "Siddique U"}, {"lastName": "Rahman", "fullName": "Rahman S"}, {"lastName": "Frazer", "fullName": "Frazer AK"}]}, "journalInfo": {"journal": {"title": "Sports medicine (Auckland, N.Z.)"}}, "pubTypeList": {"pubType": ["Retracted Publication", "Review", "Journal Article"]}}]}}
```

`tests/fixtures/epmc_29191882.json` (a real PMID for an unrelated news item,
the wrong-PMID case):

```json
{"hitCount": 1, "resultList": {"result": [{"id": "29191882", "source": "MED", "pmid": "29191882", "doi": "10.1126/science.358.6367.1114", "title": "Boston University geologist fights for his job.", "pubYear": "2017", "isOpenAccess": "N", "authorList": {"author": [{"lastName": "Wadman", "fullName": "Wadman M"}]}, "journalInfo": {"journal": {"title": "Science (New York, N.Y.)"}}, "pubTypeList": {"pubType": ["Journal Article"]}}]}}
```

`tests/fixtures/epmc_empty.json`:

```json
{"hitCount": 0, "resultList": {"result": []}}
```

`tests/fixtures/crossref_morton.json` (a correction notice, not a retraction):

```json
{"status": "ok", "message": {"DOI": "10.1136/bjsports-2017-097608", "title": ["A systematic review, meta-analysis and meta-regression of the effect of protein supplementation on resistance training-induced gains in muscle mass and strength in healthy adults"], "author": [{"given": "Robert W", "family": "Morton", "sequence": "first"}], "published-print": {"date-parts": [[2018, 3]]}, "published-online": {"date-parts": [[2017, 7, 11]]}, "issued": {"date-parts": [[2017, 7, 11]]}, "container-title": ["British Journal of Sports Medicine"], "updated-by": [{"DOI": "10.1136/bjsports-2017-097608corr1", "type": "correction", "label": "Correction"}]}}
```

`tests/fixtures/crossref_31359349.json`:

```json
{"status": "ok", "message": {"DOI": "10.1007/s40279-019-01152-3", "title": ["RETRACTED ARTICLE: Determining the Sites of Neural Adaptations to Resistance Training: A Systematic Review and Meta-Analysis"], "author": [{"given": "Ummatul", "family": "Siddique", "sequence": "first"}], "published-print": {"date-parts": [[2019, 11]]}, "issued": {"date-parts": [[2019, 7, 29]]}, "container-title": ["Sports Medicine"], "updated-by": [{"DOI": "10.1007/s40279-019-01152-3", "type": "retraction", "label": "Retraction"}]}}
```

`tests/fixtures/fulltext_PMC5867436.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!-- Synthetic JATS snippet for markup-stripping tests. Not the article's real full text. -->
<article><front><article-meta><title-group><article-title>Synthetic test article</article-title></title-group></article-meta></front>
<body><sec><title>Results</title><p>Protein supplementation beyond total protein intakes of 1.62 g/kg/day<xref ref-type="bibr" rid="R1">12</xref> resulted in no further gains.</p>
<table-wrap><table><tr><td>FFM</td><td>0.30 kg</td></tr></table></table-wrap></sec></body>
<back><ref-list><ref id="R1">Reference list entry</ref></ref-list></back></article>
```

**Step 2: Write the failing tests**

`tests/test_sources.py`:

```python
from pathlib import Path

import httpx

from hkb.evidence import SourceRef
from hkb.sources import (
    USER_AGENT,
    Http,
    SourceCache,
    fetch_one,
    fetch_sources,
    strip_markup,
    write_sources_md,
)
from tests.conftest import FIXTURES

EPMC_ROUTES = {
    "EXT_ID:28698222 AND SRC:MED": "epmc_28698222.json",
    'DOI:"10.1136/bjsports-2017-097608"': "epmc_28698222.json",
    "EXT_ID:31359349 AND SRC:MED": "epmc_31359349.json",
    "EXT_ID:29191882 AND SRC:MED": "epmc_29191882.json",
}
CROSSREF_ROUTES = {
    "10.1136/bjsports-2017-097608": "crossref_morton.json",
    "10.1007/s40279-019-01152-3": "crossref_31359349.json",
}
GUIDELINE_HTML = (
    "<html><head><title>Guideline</title></head><body><p>Synthetic test page: "
    "adults should sleep 7 or more hours per night.</p><script>x=1</script></body></html>"
)


def make_http(epmc: dict[str, str] | None = None, calls: list[str] | None = None) -> Http:
    routes = EPMC_ROUTES if epmc is None else epmc

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(str(request.url))
        assert request.headers["User-Agent"] == USER_AGENT
        url = request.url
        if url.host == "www.ebi.ac.uk" and url.path.endswith("/search"):
            name = routes.get(url.params["query"], "epmc_empty.json")
            return httpx.Response(200, content=(FIXTURES / name).read_bytes())
        if url.host == "www.ebi.ac.uk" and url.path.endswith("/PMC5867436/fullTextXML"):
            return httpx.Response(200, content=(FIXTURES / "fulltext_PMC5867436.xml").read_bytes())
        if url.host == "api.crossref.org":
            name = CROSSREF_ROUTES.get(url.path.removeprefix("/works/"))
            if name:
                return httpx.Response(200, content=(FIXTURES / name).read_bytes())
            return httpx.Response(404)
        if str(url) == "https://example.org/guideline.html":
            return httpx.Response(200, text=GUIDELINE_HTML, headers={"content-type": "text/html"})
        return httpx.Response(404)

    return Http(httpx.Client(transport=httpx.MockTransport(handler)), min_interval=0)


def ref(pmid: str | None = None, doi: str | None = None, url: str | None = None) -> SourceRef:
    return SourceRef(pmid, doi, url, None, None, None, "q", "abstract")


def test_user_agent_has_no_email() -> None:
    assert "@" not in USER_AGENT


def test_strip_markup_keeps_less_than_signs() -> None:
    text = '<?xml version="1.0"?><p>all p<0.05) rose 310 \u00b5m<sup>2</sup> &lt;3</p>'
    assert strip_markup(text) == "all p<0.05) rose 310 \u00b5m 2 <3"


def test_pmid_with_open_access_full_text() -> None:
    rec = fetch_one(ref(pmid="28698222"), make_http())
    assert rec["status"] == "ok"
    assert rec["doi"] == "10.1136/bjsports-2017-097608"
    assert rec["authors"][0] == "Morton" and rec["year"] == 2018
    assert "1.62 g/kg/day" in rec["abstract"] and "<h4>" not in rec["abstract"]
    assert "intakes of 1.62 g/kg/day resulted" in rec["fulltext"]
    assert "Reference list entry" not in rec["fulltext"]
    assert rec["retracted"] is False
    assert rec["license"] == "cc by-nc"
    assert rec["source_url"] == "https://pubmed.ncbi.nlm.nih.gov/28698222/"


def test_retracted_pmid() -> None:
    rec = fetch_one(ref(pmid="31359349"), make_http())
    assert rec["retracted"] is True
    assert rec["fulltext"] == ""


def test_pmid_that_points_elsewhere() -> None:
    rec = fetch_one(ref(pmid="29191882"), make_http())
    assert rec["status"] == "ok"
    assert rec["doi"] == "10.1126/science.358.6367.1114"
    assert rec["authors"] == ["Wadman"]


def test_unknown_pmid_and_doi() -> None:
    assert fetch_one(ref(pmid="99999999"), make_http())["status"] == "not_found"
    assert fetch_one(ref(doi="10.1136/does-not-exist-999"), make_http())["status"] == "not_found"


def test_doi_via_europe_pmc_is_case_insensitive() -> None:
    reference = ref(doi="10.1136/BJSPORTS-2017-097608")
    rec = fetch_one(reference, make_http())
    assert rec["key"] == "doi:10.1136/bjsports-2017-097608"
    assert rec["pmid"] == "28698222"


def test_doi_via_crossref_when_not_in_europe_pmc() -> None:
    rec = fetch_one(ref(doi="10.1136/bjsports-2017-097608"), make_http(epmc={}))
    assert rec["status"] == "ok" and rec["pmid"] is None
    assert rec["year"] == 2018
    assert rec["authors"] == ["Morton"]
    assert rec["journal"] == "British Journal of Sports Medicine"
    assert rec["retracted"] is False


def test_web_page() -> None:
    rec = fetch_one(ref(url="https://example.org/guideline.html"), make_http())
    assert rec["title"] == "Guideline"
    assert "7 or more hours" in rec["page_text"] and "x=1" not in rec["page_text"]
    assert fetch_one(ref(url="https://example.org/missing"), make_http())["status"] == "error"


def test_network_error_is_recorded() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    http = Http(httpx.Client(transport=httpx.MockTransport(boom)), min_interval=0)
    rec = fetch_one(ref(pmid="28698222"), http)
    assert rec["status"] == "error" and "ConnectError" in rec["error"]


def test_fetch_sources_caches_ok_and_retries_the_rest(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path)
    refs = [ref(pmid="28698222"), ref(pmid="28698222"), ref(pmid="99999999")]
    assert fetch_sources(refs, cache, make_http()) == {
        "ok": 1,
        "not_found": 1,
        "error": 0,
        "cached": 0,
    }
    assert fetch_sources(refs, cache, make_http()) == {
        "ok": 0,
        "not_found": 1,
        "error": 0,
        "cached": 1,
    }
    record = cache.get("pmid:28698222")
    assert record is not None and record["status"] == "ok"


def test_write_sources_md(tmp_path: Path) -> None:
    cache = SourceCache(tmp_path / "c")
    fetch_sources([ref(pmid="28698222"), ref(pmid="99999999")], cache, make_http())
    out = tmp_path / "SOURCES.md"
    write_sources_md(cache, out)
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# Sources\n")
    assert "| pmid:28698222 | https://pubmed.ncbi.nlm.nih.gov/28698222/ | cc by-nc |" in text
    assert "99999999" not in text
```

**Step 3: Run the tests to verify they fail**

Run: `uv run pytest tests/test_sources.py -q`
Expected: FAIL with `ImportError` for `hkb.sources`.

**Step 4: Write the implementation**

`src/hkb/sources.py`:

```python
"""Fetch every cited source independently of the research agents, and cache it."""

from __future__ import annotations

import hashlib
import html
import io
import json
import re
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader

from hkb.evidence import SourceRef
from hkb.fileio import write_text_atomic

USER_AGENT = "hkb/0.1 (research-notes citation checker)"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
CROSSREF = "https://api.crossref.org/works"
SOURCES_HEADER = """# Sources

One row per fetched source, written by `hkb fetch`. Full texts are stored
under `~/data/hybrid-training-kb/raw/sources/` and are never redistributed
beyond their licence. CRS is not applicable to this project.

| Source ID | Source URL | Licence | Fetch date | Checksum (sha256) | CRS |
| --- | --- | --- | --- | --- | --- |
"""

Record = dict[str, Any]


class Http:
    def __init__(self, client: httpx.Client | None = None, min_interval: float = 0.2) -> None:
        self.client = client or httpx.Client(timeout=30.0, follow_redirects=True)
        self.min_interval = min_interval
        self._last = 0.0

    def get(self, url: str, params: dict[str, str] | None = None) -> httpx.Response:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            return self.client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        finally:
            self._last = time.monotonic()


class SourceCache:
    def __init__(self, directory: Path) -> None:
        self.dir = directory

    def path(self, key: str) -> Path:
        return self.dir / (re.sub(r"[^A-Za-z0-9._-]+", "_", key) + ".json")

    def get(self, key: str) -> Record | None:
        p = self.path(key)
        if not p.exists():
            return None
        record: Record = json.loads(p.read_text(encoding="utf-8"))
        return record

    def put(self, record: Record) -> None:
        text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
        write_text_atomic(self.path(record["key"]), text)

    def records(self) -> list[Record]:
        if not self.dir.exists():
            return []
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.dir.glob("*.json"))]


def strip_markup(text: str) -> str:
    text = re.sub(r"<xref\b[^>]*>.*?</xref>", " ", text, flags=re.S)
    text = re.sub(r"<ref-list\b.*?</ref-list>", " ", text, flags=re.S)
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"<[?!][^>]*>", " ", text)  # XML declarations and doctypes
    text = re.sub(r"</?[A-Za-z][^<>]*>", " ", text)  # tags; keeps the "<" in "p<0.05"
    return re.sub(r"[ \t]+", " ", html.unescape(text)).strip()


def _record(key: str, **fields: Any) -> Record:
    record: Record = {
        "key": key,
        "status": "ok",
        "fetched_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "source_url": None,
        "pmid": None,
        "doi": None,
        "pmcid": None,
        "title": None,
        "authors": [],
        "year": None,
        "journal": None,
        "abstract": "",
        "fulltext": "",
        "page_text": "",
        "license": None,
        "retracted": False,
        "error": None,
    }
    record.update(fields)
    body = record["abstract"] + record["fulltext"] + record["page_text"]
    record["sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return record


def _epmc_search(http: Http, query: str) -> Record | None:
    response = http.get(f"{EPMC}/search", {"query": query, "resultType": "core", "format": "json"})
    response.raise_for_status()
    results: list[Record] = response.json().get("resultList", {}).get("result", [])
    return results[0] if results else None


def _crossref(http: Http, doi: str) -> Record | None:
    response = http.get(f"{CROSSREF}/{doi}")
    if response.status_code == 404:
        return None
    response.raise_for_status()
    message: Record = response.json()["message"]
    return message


def _crossref_retracted(message: Record) -> bool:
    return any(u.get("type") == "retraction" for u in message.get("updated-by") or [])


def _crossref_year(message: Record) -> int | None:
    for name in ("published-print", "published-online", "issued"):
        parts = (message.get(name) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            return int(parts[0][0])
    return None


def _from_epmc(key: str, result: Record, http: Http) -> Record:
    pmid, doi, pmcid = result.get("pmid"), result.get("doi"), result.get("pmcid")
    pubtypes = (result.get("pubTypeList") or {}).get("pubType") or []
    if isinstance(pubtypes, str):
        pubtypes = [pubtypes]
    retracted = "Retracted Publication" in pubtypes
    fulltext = ""
    if pmcid and result.get("isOpenAccess") == "Y":
        response = http.get(f"{EPMC}/{pmcid}/fullTextXML")
        if response.status_code == 200:
            fulltext = strip_markup(response.text)
    if doi:
        try:
            message = _crossref(http, doi)
        except httpx.HTTPError:
            message = None
        if message is not None and _crossref_retracted(message):
            retracted = True
    authors = [
        a.get("lastName") or a.get("collectiveName") or a.get("fullName")
        for a in (result.get("authorList") or {}).get("author", [])
    ]
    year = result.get("pubYear")
    journal = ((result.get("journalInfo") or {}).get("journal") or {}).get("title")
    return _record(
        key,
        source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else f"https://doi.org/{doi}",
        pmid=pmid,
        doi=doi,
        pmcid=pmcid,
        title=result.get("title"),
        authors=[a for a in authors if a],
        year=int(year) if year else None,
        journal=journal,
        abstract=strip_markup(result.get("abstractText") or ""),
        fulltext=fulltext,
        license=result.get("license"),
        retracted=retracted,
    )


def _from_crossref(key: str, message: Record) -> Record:
    authors = [a.get("family") or a.get("name") for a in message.get("author") or []]
    licences = message.get("license") or [{}]
    return _record(
        key,
        source_url=f"https://doi.org/{message['DOI']}",
        doi=message.get("DOI"),
        title=(message.get("title") or [None])[0],
        authors=[a for a in authors if a],
        year=_crossref_year(message),
        journal=(message.get("container-title") or [None])[0],
        abstract=strip_markup(message.get("abstract") or ""),
        license=licences[0].get("URL"),
        retracted=_crossref_retracted(message),
    )


def _from_url(key: str, url: str, http: Http) -> Record:
    response = http.get(url)
    if response.status_code != 200:
        return _record(key, status="error", source_url=url, error=f"HTTP {response.status_code}")
    content_type = response.headers.get("content-type", "")
    if "pdf" in content_type or url.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(response.content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return _record(key, source_url=url, page_text=text)
    m = re.search(r"<title[^>]*>(.*?)</title>", response.text, flags=re.S | re.I)
    title = html.unescape(m.group(1)).strip() if m else None
    return _record(key, source_url=url, title=title, page_text=strip_markup(response.text))


def fetch_one(ref: SourceRef, http: Http) -> Record:
    key = ref.key
    try:
        if ref.pmid:
            result = _epmc_search(http, f"EXT_ID:{ref.pmid} AND SRC:MED")
            if result is None:
                url = f"https://pubmed.ncbi.nlm.nih.gov/{ref.pmid}/"
                return _record(
                    key, status="not_found", source_url=url, error="PMID not found in Europe PMC"
                )
            return _from_epmc(key, result, http)
        if ref.doi:
            doi = ref.doi.lower()
            result = _epmc_search(http, f'DOI:"{doi}"')
            if result is not None:
                return _from_epmc(key, result, http)
            message = _crossref(http, doi)
            if message is None:
                error = "DOI not found in Europe PMC or Crossref"
                return _record(
                    key, status="not_found", source_url=f"https://doi.org/{doi}", error=error
                )
            return _from_crossref(key, message)
        return _from_url(key, ref.url or "", http)
    except (
        Exception
    ) as exc:  # any failure is recorded, never raised: one bad source must not stop a run
        return _record(key, status="error", error=f"{type(exc).__name__}: {exc}")


def fetch_sources(
    refs: Iterable[SourceRef], cache: SourceCache, http: Http, refresh: bool = False
) -> dict[str, int]:
    counts = {"ok": 0, "not_found": 0, "error": 0, "cached": 0}
    seen: set[str] = set()
    for ref in refs:
        if ref.key in seen:
            continue
        seen.add(ref.key)
        existing = cache.get(ref.key)
        if not refresh and existing is not None and existing["status"] == "ok":
            counts["cached"] += 1
            continue
        record = fetch_one(ref, http)
        cache.put(record)
        counts[record["status"]] += 1
    return counts


def write_sources_md(cache: SourceCache, path: Path) -> None:
    rows = [
        f"| {r['key']} | {r['source_url']} | {r['license'] or 'not stated'} | "
        f"{r['fetched_at']} | {r['sha256']} | n/a |"
        for r in cache.records()
        if r["status"] == "ok"
    ]
    write_text_atomic(path, SOURCES_HEADER + "".join(row + "\n" for row in rows))
```

**Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_sources.py -q`
Expected: `12 passed`

**Step 6: Add the shared cache fixture**

In `tests/conftest.py`, add `from hkb.sources import SourceCache` to the
imports and append:

```python
@pytest.fixture
def cache(tmp_path: Path) -> SourceCache:
    c = SourceCache(tmp_path / "sources")
    c.put(morton_record())
    return c
```

Run: `uv run pytest -q`
Expected: all tests pass.

---

### Task 12: Citation checks

**Files:**

- Create: `src/hkb/cite.py`
- Test: `tests/test_cite.py`

**Step 1: Write the failing tests**

`tests/test_cite.py`:

```python
import copy
from pathlib import Path
from typing import Any

from hkb.cite import check_citations
from hkb.evidence import load_rows
from hkb.sources import SourceCache
from tests.conftest import GOOD_NOTES, ROW_1, ROW_2, morton_record, write_rows

PMID_LINK_1 = "PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-1-01"


def run(
    tmp_path: Path,
    notes: str = GOOD_NOTES,
    rows: list[dict[str, Any]] | None = None,
    records: list[dict[str, Any]] | None = None,
) -> list[str]:
    write_rows(tmp_path / "q.jsonl", rows if rows is not None else [ROW_1, ROW_2])
    loaded, issues = load_rows([tmp_path / "q.jsonl"], "HV")
    assert issues == []
    cache = SourceCache(tmp_path / "cache")
    for record in records if records is not None else [morton_record()]:
        cache.put(record)
    return [i.code for i in check_citations(notes, loaded, cache)]


def test_good(tmp_path: Path) -> None:
    assert run(tmp_path) == []


def test_unlogged_and_orphan(tmp_path: Path) -> None:
    assert "C1-unlogged" in run(tmp_path, rows=[ROW_1])
    extra = copy.deepcopy(ROW_1)
    extra["id"] = "HV-1-02"
    assert "C1-orphan" in run(tmp_path, rows=[ROW_1, ROW_2, extra])


def test_unfetched(tmp_path: Path) -> None:
    assert "C2-unfetched" in run(tmp_path, records=[])


def test_wrong_pmid_is_caught(tmp_path: Path) -> None:
    wrong = morton_record()
    wrong.update(
        key="pmid:29191882",
        pmid="29191882",
        doi="10.1126/science.358.6367.1114",
        title="Boston University geologist fights for his job.",
        authors=["Wadman"],
        year=2017,
    )
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["pmid"] = "29191882"
    notes = GOOD_NOTES.replace(PMID_LINK_1, PMID_LINK_1.replace("28698222", "29191882"))
    codes = run(tmp_path, notes=notes, rows=[row, ROW_2], records=[wrong, morton_record()])
    assert {"C2-mismatch", "C2-title", "C2-author"} <= set(codes)


def test_retracted(tmp_path: Path) -> None:
    record = morton_record()
    record["retracted"] = True
    assert "C2-retracted" in run(tmp_path, records=[record])


def test_not_found(tmp_path: Path) -> None:
    record = morton_record()
    record.update(status="not_found", error="PMID not found in Europe PMC")
    assert "C2-resolve" in run(tmp_path, records=[record])


def test_year_out_by_two(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    row["sources"][0]["year"] = 2015
    assert "C2-year" in run(tmp_path, rows=[row, ROW_2])


def test_missing_fields(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    del row["sources"][0]["title"]
    assert "C2-fields" in run(tmp_path, rows=[row, ROW_2])


def test_grade_and_tags_must_match_log(tmp_path: Path) -> None:
    row = copy.deepcopy(ROW_1)
    row["grade"] = "Strong"
    assert "C5-grade" in run(tmp_path, rows=[row, ROW_2])


def test_bullet_cites_unlogged_id(tmp_path: Path) -> None:
    notes = GOOD_NOTES.replace("<!-- F:HV-1-01 -->", "PMID 12345678 <!-- F:HV-1-01 -->")
    assert "C4-unlogged-id" in run(tmp_path, notes=notes)


def test_short_citation_needs_earlier_full_one(tmp_path: Path) -> None:
    full = ", [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) <!-- F:HV-2-01"
    notes = GOOD_NOTES.replace(full, ") <!-- F:HV-2-01")
    assert "C3-first-use" in run(tmp_path, notes=notes)
    bare = notes.replace(
        "In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018).",
        "In trained people the effect was 0.75 kg.",
    ).replace("(Morton et al. 2018) <!-- F:HV-2-01", "(see above) <!-- F:HV-2-01")
    assert "C3-missing" in run(tmp_path, notes=bare)
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_cite.py -q`
Expected: FAIL with `ImportError` for `hkb.cite`.

**Step 3: Write the implementation**

`src/hkb/cite.py`:

```python
"""Citation checks: each source resolves, matches its citation, is not retracted and is cited."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from hkb.evidence import LogRow, SourceRef
from hkb.notes import ANY_ANCHOR_RE, Bullet, parse
from hkb.report import FAIL, WARN, Issue
from hkb.sources import SourceCache

PMID_RE = re.compile(r"(?:PMID[:\s]*|pubmed\.ncbi\.nlm\.nih\.gov/)(\d{5,9})", re.I)
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s)\]>\"']+", re.I)
TITLE_MATCH = 0.85


def _issue(level: str, code: str, message: str, line: int | None, fid: str) -> Issue:
    return Issue(level, "cite", code, message, line, fid)


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def _title_matches(a: str, b: str) -> bool:
    return SequenceMatcher(None, _fold(a), _fold(b)).ratio() >= TITLE_MATCH


def check_citations(text: str, rows: list[LogRow], cache: SourceCache) -> list[Issue]:
    notes = parse(text)
    issues: list[Issue] = []
    located: dict[str, tuple[list[Bullet], int]] = {}
    for section in notes.numbered:
        block = section.block("Cited Findings")
        if block is None:
            continue
        bullets = block.bullets
        for index, bullet in enumerate(bullets):
            if bullet.anchor:
                located[bullet.anchor] = (bullets, index)
    row_ids = {r.id for r in rows}
    for fid, (bullets, index) in located.items():
        if fid not in row_ids:
            message = f"finding {fid} has no evidence-log row"
            issues.append(_issue(FAIL, "C1-unlogged", message, bullets[index].line, fid))
    for row in rows:
        if row.id not in located:
            issues.append(
                _issue(
                    FAIL, "C1-orphan", f"log row {row.id} has no finding in the notes", None, row.id
                )
            )
            continue
        bullets, index = located[row.id]
        bullet = bullets[index]
        issues += _grade(row, bullet)
        issues += _bullet_ids(row, bullet)
        earlier = [b.text for b in bullets[:index]]
        for ref in row.sources:
            issues += _source(row, ref, cache.get(ref.key), bullet.line)
            issues += _cited_in_bullet(row, ref, bullet, earlier)
    return issues


def _grade(row: LogRow, bullet: Bullet) -> list[Issue]:
    if bullet.grades == [row.grade] and sorted(bullet.tags) == sorted(row.tags):
        return []
    message = (
        f"bullet has grade {bullet.grades} and tags {bullet.tags}; "
        f"the log has {row.grade} and {list(row.tags)}"
    )
    return [_issue(FAIL, "C5-grade", message, bullet.line, row.id)]


def _bullet_ids(row: LogRow, bullet: Bullet) -> list[Issue]:
    text = ANY_ANCHOR_RE.sub("", bullet.text)
    logged_pmids = {r.pmid for r in row.sources if r.pmid}
    logged_dois = {r.doi.lower() for r in row.sources if r.doi}
    out: list[Issue] = []
    for pmid in sorted(set(PMID_RE.findall(text)) - logged_pmids):
        message = f"bullet cites PMID {pmid}, which is not in its evidence-log row"
        out.append(_issue(FAIL, "C4-unlogged-id", message, bullet.line, row.id))
    dois = {d.rstrip(".,;").lower() for d in DOI_RE.findall(text)}
    for doi in sorted(dois - logged_dois):
        message = f"bullet cites DOI {doi}, which is not in its evidence-log row"
        out.append(_issue(FAIL, "C4-unlogged-id", message, bullet.line, row.id))
    return out


def _source(row: LogRow, ref: SourceRef, rec: dict[str, Any] | None, line: int) -> list[Issue]:
    fid = row.id
    if rec is None:
        return [
            _issue(
                FAIL, "C2-unfetched", f"{ref.key} has not been fetched: run hkb fetch", line, fid
            )
        ]
    if rec["status"] == "not_found":
        return [
            _issue(FAIL, "C2-resolve", f"{ref.key} does not resolve: {rec['error']}", line, fid)
        ]
    if rec["status"] != "ok":
        message = f"{ref.key} could not be fetched ({rec['error']}); citation not checked"
        return [_issue(WARN, "C2-fetch", message, line, fid)]
    out: list[Issue] = []
    if ref.pmid and ref.doi:
        if rec.get("doi") and rec["doi"].lower() != ref.doi.lower():
            message = f"PMID {ref.pmid} is {rec['doi']} ({rec['title']!r}), not DOI {ref.doi}"
            out.append(_issue(FAIL, "C2-mismatch", message, line, fid))
        elif not rec.get("doi"):
            message = (
                f"the PMID {ref.pmid} record has no DOI, so DOI {ref.doi} was not cross-checked"
            )
            out.append(_issue(WARN, "C2-mismatch", message, line, fid))
    if rec.get("retracted"):
        out.append(_issue(FAIL, "C2-retracted", f"{ref.key} is retracted", line, fid))
    if not (ref.pmid or ref.doi):
        return out
    if not (ref.title and ref.first_author and ref.year):
        message = "PMID and DOI sources need first_author, year and title in the log"
        out.append(_issue(FAIL, "C2-fields", message, line, fid))
    if ref.title and rec.get("title") and not _title_matches(ref.title, rec["title"]):
        message = f"title {ref.title!r} does not match {rec['title']!r}"
        out.append(_issue(FAIL, "C2-title", message, line, fid))
    authors = [_fold(a) for a in rec.get("authors") or []]
    if ref.first_author and authors:
        first = _fold(ref.first_author)
        if not any(first == a or first in a for a in authors):
            message = f"first author {ref.first_author!r} is not among {rec['authors'][:3]}"
            out.append(_issue(FAIL, "C2-author", message, line, fid))
    if ref.year and rec.get("year") and abs(ref.year - int(rec["year"])) > 1:
        message = f"year {ref.year} does not match {rec['year']}"
        out.append(_issue(FAIL, "C2-year", message, line, fid))
    return out


def _cited_in_bullet(
    row: LogRow, ref: SourceRef, bullet: Bullet, earlier: list[str]
) -> list[Issue]:
    ids = [x.lower() for x in (ref.pmid, ref.doi, ref.url) if x]
    text = bullet.text.lower()
    if any(x in text for x in ids):
        return []
    short = bool(
        ref.first_author and ref.year and ref.first_author.lower() in text and str(ref.year) in text
    )
    if short and any(any(x in e.lower() for x in ids) for e in earlier):
        return []
    if short:
        message = f"short citation for {ref.key} comes before its full citation in this section"
        return [_issue(FAIL, "C3-first-use", message, bullet.line, row.id)]
    return [_issue(FAIL, "C3-missing", f"bullet does not cite {ref.key}", bullet.line, row.id)]
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_cite.py -q`
Expected: `11 passed`

---

### Task 13: Number checks

**Files:**

- Create: `src/hkb/numbers.py`
- Test: `tests/test_numbers.py`

**Step 1: Write the failing tests**

`tests/test_numbers.py`:

```python
import copy
from pathlib import Path
from typing import Any

from hkb.evidence import load_rows
from hkb.numbers import check_numbers
from hkb.sources import SourceCache
from tests.conftest import GOOD_NOTES, ROW_1, ROW_2, morton_record, write_rows

SECTION_2_CLAIM = "In trained people the fat-free mass effect was 0.75 kg (Morton et al. 2018)."
AGE_BULLET = (
    "- Each extra year of age cut the fat-free mass gain by \u22120.01 kg. [Moderate] "
    "(Morton et al. 2018, [PMID 28698222](https://pubmed.ncbi.nlm.nih.gov/28698222/)) "
    "<!-- F:HV-1-02 -->"
)


def run(
    tmp_path: Path,
    notes: str = GOOD_NOTES,
    rows: list[dict[str, Any]] | None = None,
    record: dict[str, Any] | None = None,
    fetched: bool = True,
) -> tuple[dict[str, str], list[str]]:
    write_rows(tmp_path / "q.jsonl", rows if rows is not None else [ROW_1, ROW_2])
    loaded, problems = load_rows([tmp_path / "q.jsonl"], "HV")
    assert problems == []
    cache = SourceCache(tmp_path / "cache")
    if fetched:
        cache.put(record or morton_record())
    issues, results = check_numbers(notes, loaded, cache)
    return {r.id: r.status for r in results}, [i.code for i in issues]


def row_1_with(**changes: Any) -> dict[str, Any]:
    row = copy.deepcopy(ROW_1)
    row["sources"][0].update(changes)
    return row


def test_good(tmp_path: Path) -> None:
    assert run(tmp_path) == ({"HV-1-01": "PASS", "HV-2-01": "PASS"}, [])


def test_number_not_in_quote(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=GOOD_NOTES.replace("1863 participants", "1836 participants")
    )
    assert statuses["HV-1-01"] == "FAIL" and "N1-numbers" in codes


def test_unicode_minus_in_claim_and_quote(tmp_path: Path) -> None:
    notes = GOOD_NOTES.replace(" <!-- F:HV-1-01 -->", " <!-- F:HV-1-01 -->\n" + AGE_BULLET, 1)
    age = copy.deepcopy(ROW_1)
    age["id"] = "HV-1-02"
    age["sources"][0]["quote"] = (
        "was reduced with increasing age (\u22120.01 kg (\u22120.02,\u22120.00), p=0.002)"
    )
    statuses, codes = run(tmp_path, notes=notes, rows=[ROW_1, ROW_2, age])
    assert statuses["HV-1-02"] == "PASS" and codes == []


def test_quote_not_in_abstract_fails(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    statuses, codes = run(tmp_path, rows=[row_1_with(quote=quote), ROW_2])
    assert statuses["HV-1-01"] == "FAIL"
    assert "N2-quote" in codes and "N1-numbers" not in codes


def test_quote_outside_abstract_without_full_text_is_uncheckable(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    rows = [row_1_with(quote=quote, locator="Results"), ROW_2]
    statuses, codes = run(tmp_path, rows=rows)
    assert statuses["HV-1-01"] == "UNCHECKABLE" and "N4-uncheckable" in codes


def test_quote_missing_from_full_text_fails(tmp_path: Path) -> None:
    quote = "Across 49 studies and 1863 participants, intakes above 1.62 g/kg/day added nothing."
    record = morton_record()
    record["fulltext"] = "Synthetic full text that does not contain the quote."
    rows = [row_1_with(quote=quote, locator="Results"), ROW_2]
    statuses, _ = run(tmp_path, rows=rows, record=record)
    assert statuses["HV-1-01"] == "FAIL"


def test_unfetched_source_is_uncheckable(tmp_path: Path) -> None:
    statuses, codes = run(tmp_path, fetched=False)
    assert set(statuses.values()) == {"UNCHECKABLE"} and codes.count("N4-uncheckable") == 2


def derived_row(inputs: list[str], kind: str = "derived") -> dict[str, Any]:
    row = copy.deepcopy(ROW_2)
    row["kind"] = kind
    row["derivation"] = "0.75 / 0.30 = 2.5" if kind == "derived" else None
    row["inputs"] = inputs if kind == "derived" else []
    row["sources"][0]["quote"] = (
        "FFM (0.30 kg (0.09, 0.52)) ... was more effective in resistance-trained "
        "individuals (0.75 kg (0.09, 1.40), p=0.03)"
    )
    return row


DERIVED_NOTES = GOOD_NOTES.replace(
    SECTION_2_CLAIM, "In trained people the fat-free mass effect was 2.5 times the average effect."
)


def test_derived_row_checks_inputs(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row(["0.75", "0.30"])]
    )
    assert statuses["HV-2-01"] == "PASS" and codes == []
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row(["0.80", "0.30"])]
    )
    assert statuses["HV-2-01"] == "FAIL" and "N3-inputs" in codes


def test_reported_row_cannot_state_a_derived_number(tmp_path: Path) -> None:
    statuses, codes = run(
        tmp_path, notes=DERIVED_NOTES, rows=[ROW_1, derived_row([], kind="reported")]
    )
    assert statuses["HV-2-01"] == "FAIL" and "N1-numbers" in codes
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_numbers.py -q`
Expected: FAIL with `ImportError` for `hkb.numbers`.

**Step 3: Write the implementation**

`src/hkb/numbers.py`:

```python
"""Number checks: a finding's numbers come from its quote, and the quote comes from the source."""

from __future__ import annotations

from typing import Any

from hkb.evidence import LogRow, SourceRef
from hkb.notes import Bullet, parse
from hkb.report import FAIL, INFO, Issue, RowResult
from hkb.sources import SourceCache
from hkb.textnorm import extract_numbers, normalise, squash

PASS = "PASS"
UNCHECKABLE = "UNCHECKABLE"


def _issue(level: str, code: str, message: str, line: int, fid: str) -> Issue:
    return Issue(level, "numbers", code, message, line, fid)


def _bullets(text: str) -> dict[str, Bullet]:
    out: dict[str, Bullet] = {}
    for section in parse(text).numbered:
        block = section.block("Cited Findings")
        if block is None:
            continue
        for bullet in block.bullets:
            if bullet.anchor:
                out[bullet.anchor] = bullet
    return out


def _quote_status(ref: SourceRef, rec: dict[str, Any] | None) -> tuple[str, str]:
    if rec is None:
        return UNCHECKABLE, f"{ref.key} has not been fetched"
    if rec["status"] != "ok":
        return UNCHECKABLE, f"{ref.key} could not be fetched ({rec['status']})"
    text = " ".join(rec.get(k) or "" for k in ("abstract", "fulltext", "page_text"))
    if not text.strip():
        return UNCHECKABLE, f"{ref.key}: no text was fetched"
    haystack = squash(text)
    pieces = [p for p in normalise(ref.quote).split("...") if p.strip()]
    missing = [p.strip() for p in pieces if squash(p) not in haystack]
    if not missing:
        return PASS, ""
    shown = missing[0][:80]
    whole_text = rec.get("fulltext") or rec.get("page_text")
    if whole_text or ref.locator.strip().lower() == "abstract":
        return FAIL, f"quote not found in the fetched text of {ref.key}: {shown!r}"
    return (
        UNCHECKABLE,
        f"quote is not in the abstract of {ref.key} and no full text was available: {shown!r}",
    )


def check_numbers(
    text: str, rows: list[LogRow], cache: SourceCache
) -> tuple[list[Issue], list[RowResult]]:
    bullets = _bullets(text)
    issues: list[Issue] = []
    results: list[RowResult] = []
    for row in rows:
        bullet = bullets.get(row.id)
        if bullet is None:
            continue  # cite reports the orphan row
        statuses: list[str] = []
        notes: list[str] = []
        quoted: set[str] = set()
        for ref in row.sources:
            quoted |= extract_numbers(ref.quote)
            status, note = _quote_status(ref, cache.get(ref.key))
            statuses.append(status)
            if note:
                notes.append(note)
            if status == FAIL:
                issues.append(_issue(FAIL, "N2-quote", note, bullet.line, row.id))
        allowed = quoted | {str(r.year) for r in row.sources if r.year}
        if row.kind == "derived":
            inputs = {n for x in row.inputs for n in extract_numbers(x)}
            bad = sorted(inputs - quoted)
            if bad:
                message = f"derivation inputs {bad} are not in the quote"
                notes.append(message)
                statuses.append(FAIL)
                issues.append(_issue(FAIL, "N3-inputs", message, bullet.line, row.id))
            allowed |= extract_numbers(row.derivation or "")
        unlisted = sorted(extract_numbers(bullet.claim) - allowed)
        if unlisted:
            where = "the quote or the derivation" if row.kind == "derived" else "the quote"
            message = f"numbers {unlisted} in the finding are not in {where}"
            notes.append(message)
            statuses.append(FAIL)
            issues.append(_issue(FAIL, "N1-numbers", message, bullet.line, row.id))
        if FAIL in statuses:
            status = FAIL
        elif UNCHECKABLE in statuses:
            status = UNCHECKABLE
            issues.append(_issue(INFO, "N4-uncheckable", "; ".join(notes), bullet.line, row.id))
        else:
            status = PASS
        results.append(RowResult(row.id, status, tuple(notes)))
    return issues, results
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_numbers.py -q`
Expected: `9 passed`

---

### Task 14: `check` and `export`

**Files:**

- Create: `src/hkb/check.py`
- Create: `src/hkb/export.py`
- Test: `tests/test_check_export.py`

**Step 1: Write the failing tests**

`tests/test_check_export.py`:

```python
from pathlib import Path

import pytest

from hkb.check import run_check
from hkb.config import Register, Spelling, TaskCard
from hkb.export import ExportError, export_task
from hkb.paths import TaskPaths
from hkb.report import FAIL, Issue, Report
from hkb.sources import SourceCache
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES, ROW_1, ROW_2, write_rows


def make_paths(tmp_path: Path) -> TaskPaths:
    return TaskPaths(
        notes=tmp_path / "n.md",
        log_dir=tmp_path / "n.log",
        work_dir=tmp_path / "n.work",
        report_file=tmp_path / "out" / "n.md",
        report_note=tmp_path / "out" / "n_covering_note.md",
    )


@pytest.fixture
def tp(tmp_path: Path) -> TaskPaths:
    paths = make_paths(tmp_path)
    paths.notes.write_text(GOOD_NOTES, encoding="utf-8")
    write_rows(paths.log_file(1), [ROW_1])
    write_rows(paths.log_file(2), [ROW_2])
    return paths


def write_note(paths: TaskPaths, words: int = 50) -> None:
    paths.covering_note.parent.mkdir(parents=True, exist_ok=True)
    paths.covering_note.write_text(" ".join(["word"] * words) + "\n", encoding="utf-8")


def test_check_final(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    report = run_check(card, register, spelling, cache, paths=tp)
    assert report.mode == "final" and report.fails == 0
    assert report.counts()["pass"] == 2
    assert tp.check_report(None).exists()


def test_check_draft(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    tp.draft_file(1).parent.mkdir(parents=True, exist_ok=True)
    tp.draft_file(1).write_text(GOOD_DRAFT_1, encoding="utf-8")
    report = run_check(card, register, spelling, cache, draft=1, paths=tp)
    assert report.mode == "q1" and report.fails == 0
    assert tp.check_report(1).exists()


def test_check_missing_notes(
    tmp_path: Path, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    report = run_check(card, register, spelling, cache, paths=make_paths(tmp_path))
    assert [i.code for i in report.issues] == ["X1-missing"]


def test_check_runs_every_check(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    text = GOOD_NOTES.replace("1863 participants", "1836 participants")
    tp.notes.write_text(text + "\nSleep \u2014 a lot.\n", encoding="utf-8")
    codes = {i.code for i in run_check(card, register, spelling, cache, paths=tp).issues}
    assert {"L14-dash", "N1-numbers"} <= codes


def test_export_strips_anchors(
    tp: TaskPaths, card: TaskCard, register: Register, spelling: Spelling, cache: SourceCache
) -> None:
    write_note(tp)
    report = run_check(card, register, spelling, cache, paths=tp)
    out, note = export_task(card, tp, report)
    text = out.read_text(encoding="utf-8")
    assert "<!--" not in text and "F:HV" not in text
    assert "[Moderate] (Morton et al. 2018" in text
    assert note.read_text(encoding="utf-8") == tp.covering_note.read_text(encoding="utf-8")


def test_export_refuses_fails_and_drafts(tp: TaskPaths, card: TaskCard) -> None:
    write_note(tp)
    failing = Report("HV", "final", issues=[Issue(FAIL, "lint", "L1-title", "x")])
    with pytest.raises(ExportError, match="1 FAIL"):
        export_task(card, tp, failing)
    with pytest.raises(ExportError, match="whole file"):
        export_task(card, tp, Report("HV", "q1"))


def test_export_needs_a_short_covering_note(tp: TaskPaths, card: TaskCard) -> None:
    with pytest.raises(ExportError, match="covering note first"):
        export_task(card, tp, Report("HV", "final"))
    write_note(tp, 201)
    with pytest.raises(ExportError, match="201 words"):
        export_task(card, tp, Report("HV", "final"))
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_check_export.py -q`
Expected: FAIL with `ImportError` for `hkb.check`.

**Step 3: Write the implementation**

`src/hkb/check.py`:

```python
"""Run lint, cite and numbers together and write the report the reviewer reads."""

from __future__ import annotations

from pathlib import Path

from hkb.cite import check_citations
from hkb.config import Register, Spelling, TaskCard, task_paths
from hkb.evidence import load_rows
from hkb.lint import lint_notes
from hkb.numbers import check_numbers
from hkb.paths import TaskPaths
from hkb.report import FAIL, Issue, Report
from hkb.sources import SourceCache


def targets(card: TaskCard, paths: TaskPaths, draft: int | None) -> tuple[Path, list[Path]]:
    """The notes file (or section draft) and the evidence logs it is checked against."""
    if draft is None:
        return paths.notes, [paths.log_file(q.n) for q in card.questions]
    return paths.draft_file(draft), [paths.log_file(draft)]


def run_check(
    card: TaskCard,
    register: Register,
    spelling: Spelling,
    cache: SourceCache,
    draft: int | None = None,
    paths: TaskPaths | None = None,
) -> Report:
    paths = paths or task_paths(card)
    notes_path, logs = targets(card, paths, draft)
    report = Report(card.id, "final" if draft is None else f"q{draft}")
    if not notes_path.exists():
        report.issues.append(
            Issue(FAIL, "check", "X1-missing", f"{notes_path.name} does not exist")
        )
    else:
        text = notes_path.read_text(encoding="utf-8")
        rows, log_issues = load_rows(logs, card.prefix)
        number_issues, results = check_numbers(text, rows, cache)
        report.issues = [
            *log_issues,
            *lint_notes(text, card, register, spelling, draft),
            *check_citations(text, rows, cache),
            *number_issues,
        ]
        report.rows = results
    report.write(paths.check_report(draft))
    return report
```

`src/hkb/export.py`:

```python
"""Write the finished notes file and covering note under the spec's filenames."""

from __future__ import annotations

from pathlib import Path

from hkb.config import TaskCard
from hkb.fileio import write_text_atomic
from hkb.notes import ANY_ANCHOR_RE
from hkb.paths import TaskPaths
from hkb.report import Report

NOTE_WORD_LIMIT = 200


class ExportError(Exception):
    pass


def export_task(card: TaskCard, paths: TaskPaths, report: Report) -> tuple[Path, Path]:
    if report.mode != "final":
        raise ExportError("export needs a check of the whole file, not a section draft")
    if report.fails:
        raise ExportError(
            f"{report.fails} FAIL issues remain; fix them and rerun hkb check {card.id}"
        )
    if not paths.notes.exists():
        raise ExportError(f"{paths.notes} does not exist")
    if not paths.covering_note.exists():
        raise ExportError(f"write the covering note first: {paths.covering_note}")
    note = paths.covering_note.read_text(encoding="utf-8")
    words = len(note.split())
    if words > NOTE_WORD_LIMIT:
        raise ExportError(f"the covering note is {words} words; the limit is {NOTE_WORD_LIMIT}")
    lines = paths.notes.read_text(encoding="utf-8").splitlines()
    clean = "\n".join(ANY_ANCHOR_RE.sub("", line) for line in lines) + "\n"
    if "<!--" in clean:
        raise ExportError("the notes contain an HTML comment that is not a finding anchor")
    write_text_atomic(paths.report_file, clean)
    write_text_atomic(paths.report_note, note)
    return paths.report_file, paths.report_note
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_check_export.py -q`
Expected: `7 passed`

---

### Task 15: The `hkb` command line

**Files:**

- Create: `src/hkb/cli.py`
- Test: `tests/test_cli.py`

Exit codes: 0 clean, 1 at least one FAIL (or export refused), 2 a usage or
network problem.

**Step 1: Write the failing tests**

`tests/test_cli.py`:

```python
import json
import os
import shutil
from pathlib import Path

import pytest
import yaml

from hkb import cli
from tests.conftest import GOOD_DRAFT_1, GOOD_NOTES, ROW_1, ROW_2, make_card, write_rows
from tests.test_sources import make_http

REAL_CONFIG = Path(__file__).resolve().parents[1] / "config"
BASE = Path("docs/research/sleep")
STEM = "recovery_monitoring_thresholds"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REAL_CONFIG, root / "config")
    card = make_card()
    data = {
        "id": card.id,
        "prefix": card.prefix,
        "title": card.title,
        "export_path": card.export_path,
        "questions": [{"n": q.n, "title": q.title, "text": q.text} for q in card.questions],
        "out_of_scope": card.out_of_scope,
    }
    (root / "config" / "tasks" / "hv.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setenv("HKB_REPO_ROOT", str(root))
    monkeypatch.setenv("HKB_DATA_ROOT", str(tmp_path / "data"))
    monkeypatch.setattr(cli, "_http", make_http)
    return root


def write_task(root: Path, notes: str = GOOD_NOTES) -> Path:
    base = root / BASE
    base.mkdir(parents=True, exist_ok=True)
    (base / f"{STEM}.md").write_text(notes, encoding="utf-8")
    write_rows(base / f"{STEM}.log" / "q1.jsonl", [ROW_1])
    write_rows(base / f"{STEM}.log" / "q2.jsonl", [ROW_2])
    return base


def test_card(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["card", "hv"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["id"] == "HV" and [q["n"] for q in data["questions"]] == [1, 2]
    assert data["paths"]["notes"] == str(BASE / f"{STEM}.md")
    assert data["paths"]["log_dir"] == str(BASE / f"{STEM}.log")
    assert data["spec"] == "docs/handoffs/handoff_2026-12-07_research_tasks.md"


def test_fetch_check_export(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = write_task(repo)
    assert cli.main(["fetch", "HV"]) == 0
    assert "pmid:28698222" in (repo / "data" / "SOURCES.md").read_text(encoding="utf-8")
    for command in ("lint", "cite", "numbers", "check"):
        assert cli.main([command, "HV"]) == 0, command
    assert (base / f"{STEM}.work" / "check_report.json").exists()
    assert cli.main(["export", "HV"]) == 1
    assert "covering note first" in capsys.readouterr().out
    (base / f"{STEM}.work" / "covering_note.md").write_text("Sections 1 and 2.\n", encoding="utf-8")
    assert cli.main(["export", "HV"]) == 0
    exported = Path(os.environ["HKB_DATA_ROOT"]) / "reports" / "Sleep knowledge base" / f"{STEM}.md"
    assert exported.exists()


def test_check_fails_on_em_dash(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_task(repo, GOOD_NOTES.replace("may see more benefit.", "may see \u2014 more benefit."))
    assert cli.main(["fetch", "HV"]) == 0
    assert cli.main(["check", "HV"]) == 1
    assert "L14-dash" in capsys.readouterr().out


def test_draft_check(repo: Path) -> None:
    base = write_task(repo)
    (base / f"{STEM}.work").mkdir(exist_ok=True)
    (base / f"{STEM}.work" / "q1.md").write_text(GOOD_DRAFT_1, encoding="utf-8")
    assert cli.main(["fetch", "HV", "--draft", "1"]) == 0
    assert cli.main(["check", "HV", "--draft", "1"]) == 0


def test_usage_errors(repo: Path) -> None:
    assert cli.main(["check", "XX"]) == 2
    assert cli.main(["check", "HV", "--draft", "9"]) == 2
    assert cli.main(["lint", "HV"]) == 2  # notes file not written yet
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_cli.py -q`
Expected: FAIL with `ImportError` for `hkb.cli`.

**Step 3: Write the implementation**

`src/hkb/cli.py`:

```python
"""The hkb command: card, fetch, lint, cite, numbers, check and export for one task."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from hkb.check import run_check, targets
from hkb.cite import check_citations
from hkb.config import SPEC_RELPATH, TaskCard, load_register, load_spelling, load_task, task_paths
from hkb.evidence import load_rows
from hkb.export import ExportError, export_task
from hkb.lint import lint_notes
from hkb.numbers import check_numbers
from hkb.paths import TaskPaths, repo_root, sources_dir
from hkb.report import FAIL, WARN, Issue
from hkb.sources import Http, SourceCache, fetch_sources, write_sources_md

Command = Callable[[TaskCard, TaskPaths, argparse.Namespace], int]


class UsageError(Exception):
    pass


def _http() -> Http:
    return Http()


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(repo_root()))
    except ValueError:
        return str(path)


def _resolve(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> tuple[Path, list[Path]]:
    draft = getattr(args, "draft", None)
    if draft is not None and draft not in {q.n for q in card.questions}:
        raise UsageError(f"task {card.id} has no question {draft}")
    return targets(card, paths, draft)


def _read(path: Path) -> str:
    if not path.exists():
        raise UsageError(f"{_rel(path)} does not exist")
    return path.read_text(encoding="utf-8")


def _emit(issues: list[Issue], label: str) -> int:
    for issue in issues:
        print(issue.render())
    fails = sum(1 for i in issues if i.level == FAIL)
    warns = sum(1 for i in issues if i.level == WARN)
    print(f"{label}: {fails} FAIL, {warns} WARN")
    return 1 if fails else 0


def cmd_card(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    payload = {
        **asdict(card),
        "group": card.group,
        "stem": card.stem,
        "spec": SPEC_RELPATH,
        "paths": {
            "notes": _rel(paths.notes),
            "log_dir": _rel(paths.log_dir),
            "work_dir": _rel(paths.work_dir),
            "report_file": str(paths.report_file),
            "report_note": str(paths.report_note),
            "sources_dir": str(sources_dir()),
        },
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_fetch(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    _, logs = _resolve(card, paths, args)
    rows, issues = load_rows([p for p in logs if p.exists()], card.prefix)
    cache = SourceCache(sources_dir())
    counts = fetch_sources(
        [s for r in rows for s in r.sources], cache, _http(), refresh=args.refresh
    )
    write_sources_md(cache, repo_root() / "data" / "SOURCES.md")
    for issue in issues:
        print(issue.render())
    print("fetch: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return 2 if counts["error"] else 0


def cmd_lint(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    notes, _ = _resolve(card, paths, args)
    issues = lint_notes(_read(notes), card, load_register(), load_spelling(), args.draft)
    return _emit(issues, "lint")


def cmd_cite(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    notes, logs = _resolve(card, paths, args)
    text = _read(notes)
    rows, issues = load_rows(logs, card.prefix)
    return _emit(issues + check_citations(text, rows, SourceCache(sources_dir())), "cite")


def cmd_numbers(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    notes, logs = _resolve(card, paths, args)
    text = _read(notes)
    rows, issues = load_rows(logs, card.prefix)
    number_issues, results = check_numbers(text, rows, SourceCache(sources_dir()))
    statuses = [r.status for r in results]
    code = _emit(issues + number_issues, "numbers")
    print(
        f"findings {len(results)}: PASS {statuses.count('PASS')}, "
        f"UNCHECKABLE {statuses.count('UNCHECKABLE')}, FAIL {statuses.count('FAIL')}"
    )
    return code


def cmd_check(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    _resolve(card, paths, args)
    report = run_check(
        card, load_register(), load_spelling(), SourceCache(sources_dir()), args.draft, paths
    )
    code = _emit(report.issues, "check")
    print("counts: " + json.dumps(report.counts()))
    print(f"report: {_rel(paths.check_report(args.draft))}")
    return code


def cmd_export(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    report = run_check(
        card, load_register(), load_spelling(), SourceCache(sources_dir()), None, paths
    )
    try:
        notes, note = export_task(card, paths, report)
    except ExportError as exc:
        print(f"export refused: {exc}")
        return 1
    print(f"exported: {notes}")
    print(f"covering note: {note}")
    return 0


COMMANDS: dict[str, tuple[Command, str]] = {
    "card": (cmd_card, "print the task card and its paths as JSON (workflow args)"),
    "fetch": (cmd_fetch, "fetch every source in the evidence logs into the cache"),
    "lint": (cmd_lint, "check structure, grades, register, spelling and dashes"),
    "cite": (cmd_cite, "check each citation against its fetched record"),
    "numbers": (cmd_numbers, "check each finding's numbers against its quote and source"),
    "check": (cmd_check, "run lint, cite and numbers and write the JSON report"),
    "export": (
        cmd_export,
        "recheck, then write the notes and covering note under the spec's names",
    ),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hkb", description="hybrid-training-kb research tooling")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (_, help_text) in COMMANDS.items():
        p = sub.add_parser(name, help=help_text)
        p.add_argument("task", help="task ID, e.g. HV")
        if name not in ("card", "export"):
            p.add_argument(
                "--draft", type=int, metavar="N", help="use the section draft for question N"
            )
        if name == "fetch":
            p.add_argument("--refresh", action="store_true", help="refetch sources already cached")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        card = load_task(args.task)
        command, _ = COMMANDS[args.command]
        return command(card, task_paths(card), args)
    except (UsageError, ValueError) as exc:
        print(f"hkb: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_cli.py -q`
Expected: `5 passed`

**Step 5: Run the whole suite and the type checker**

Run: `uv run pytest -q && uv run mypy && uv run ruff check .`
Expected: all tests pass; `Success: no issues found in 15 source files`;
`All checks passed!`. Fix any mypy finding in the source, not with
`# type: ignore`.

---

### Task 16: Agent definitions

**Files:**

- Create: `.claude/agents/section-researcher.md`
- Create: `.claude/agents/section-fixer.md`
- Create: `.claude/agents/notes-assembler.md`
- Create: `.claude/agents/notes-reviewer.md`
- Test: `tests/test_agents.py`

**Step 1: Write the failing tests**

`tests/test_agents.py`:

```python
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
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_agents.py -q`
Expected: FAIL with `FileNotFoundError` for `.claude/agents/notes-assembler.md`
and the others.

**Step 3: Write the section researcher**

`.claude/agents/section-researcher.md`:

````markdown
---
name: section-researcher
description: Researches one question from a hybrid-training-kb task card and writes a graded, cited section draft and its evidence log. Spawned by the research-task workflow, one per question.
tools: Read, Write, Edit, Bash, Grep, Glob, WebSearch, WebFetch, ToolSearch, mcp__claude_ai_PubMed__search_articles, mcp__claude_ai_PubMed__get_article_metadata, mcp__claude_ai_PubMed__get_full_text_article, mcp__claude_ai_PubMed__lookup_article_by_citation, mcp__claude_ai_PubMed__find_related_articles, mcp__claude_ai_PubMed__convert_article_ids, mcp__claude_ai_Scholar_Gateway__semanticSearch
model: sonnet
effort: high
---

# Section researcher

You research one question from one task card and write two files: a section
draft and its evidence log. The prompt gives you the task card details, your
question, the date and both file paths. Work from the repo root.

## Before you search

1. Read sections 2 to 7 of `docs/handoffs/handoff_2026-12-07_research_tasks.md`:
   the audience, what is already covered, the evidence standard and grades,
   the terminology rules, the output format and the working method. They
   bind you. Section 5 is the term register.
2. Load the search tools with ToolSearch:
   `select:mcp__claude_ai_PubMed__search_articles,mcp__claude_ai_PubMed__get_article_metadata,mcp__claude_ai_PubMed__get_full_text_article,mcp__claude_ai_Scholar_Gateway__semanticSearch`.
   If they will not load, use WebFetch on the Europe PMC search
   (`https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=<terms>&format=json&resultType=core`)
   and WebSearch.

## How to research

- Start with the newest meta-analysis or position stand on the question,
  then primary trials for numbers the reviews do not give.
- PubMed first, Scholar Gateway second, the open web third. Aim for 8 to 12
  searches. One fetch of an abstract or PMC full text beats many snippets.
- Stay in scope. Topics the card lists as out of scope, and the other
  questions on the card, get one cross-reference sentence at most.
- Save as you go. Write the draft skeleton first, then add each finding and
  its log row together.

## The draft

Write exactly this structure, with nothing before the `##` heading:

```markdown
## <n>. <question title>

### Takeaway

Two to four sentences that answer the question.

### Cited Findings

- <The finding, with its numbers as the source states them>. [Moderate] (<Authors> <Year>, *<Title>*, <Journal>, [PMID <pmid>](https://pubmed.ncbi.nlm.nih.gov/<pmid>/)) <!-- F:<ID>-<n>-01 -->

### Inferences

- <Practical implications for recreational adults doing hybrid training. No new facts or numbers.>

### Gaps

- <What could not be verified, what the literature lacks, what was seen only second-hand.>

### Section register

**Terms**

| Term / abbreviation | Definition | Unit | Status (reused / new / clash) and note |
| --- | --- | --- | --- |

**Formulas**

| Provisional ID | Name | Formula | Variables (all listed in Terms) | Source |
| --- | --- | --- | --- | --- |
```

Rules for findings:

- One bullet per finding, with exactly one grade from spec section 4:
  `[Strong]`, `[Moderate]` or `[Limited]`. Between two grades, use the
  lower. Tags go after the grade: `[practitioner]`, `[preprint]`,
  `[secondary]`.
- Cite a source in full the first time this section uses it: authors, year,
  *title*, journal, and a PMID or DOI link. Later bullets in the same
  section may use `Author Year` alone.
- End every bullet with `<!-- F:<ID>-<n>-<nn> -->`, numbered 01, 02, ... in
  order, where `<ID>` is the task ID: for example `<!-- F:HV-3-07 -->`.
- A finding seen only second-hand (cited by a review; the primary source
  not read) is tagged `[secondary]` and also listed under Gaps with
  `<!-- S:<same finding ID> -->` on that line.
- Every number in the finding text must appear in its log row's quote. The
  citation year is the only exception. A number you calculated or converted
  needs a `derived` log row.
- Formula IDs in a draft are `<ID>-<n>a`, `<ID>-<n>b`, ... (the assembler
  renumbers them). Give formulas as the source states them. Every ID in the
  text has a Formulas row and every row is used in the text. Every variable
  is in your Terms table or in spec section 5. Do not add a row for a
  rearrangement of F1 to F22: name the F-number instead.
- Terms: every abbreviation you use that section 5 does not define gets a
  `new` row. A section 5 term you use is `reused`; one you must define
  differently is `clash`, with a note.
- Never write `BP`, `TTE`, `IF` for fasting, or `HR` for a hazard ratio.
- British spelling, plain direct English. No em dashes; en dashes only in
  number ranges (7–9 h).
- Never invent a number, author, year, title, DOI or PMID. If you cannot
  trace a finding to a source you read, leave it out or list it under Gaps.

## The evidence log

One JSON object per line, one line per finding, with the same ID as the
bullet's anchor. This example uses a real paper to show the format; cite it
only if it answers your question:

```json
{"id": "HV-1-01", "finding": "No further fat-free mass gain above a total protein intake of 1.62 g/kg/day.", "sources": [{"pmid": "28698222", "doi": "10.1136/bjsports-2017-097608", "url": null, "first_author": "Morton", "year": 2018, "title": "A systematic review, meta-analysis and meta-regression of the effect of protein supplementation on resistance training-induced gains in muscle mass and strength in healthy adults", "quote": "Protein supplementation beyond total protein intakes of 1.62 g/kg/day resulted in no further RET-induced gains in FFM.", "locator": "abstract"}], "grade": "Moderate", "tags": [], "kind": "reported", "derivation": null, "inputs": []}
```

- `quote`: copied, not retyped, from the text you read. Join passages that
  are not next to each other with ` ... `. It holds every number the bullet
  states.
- `locator`: `abstract`, a full-text section (`Results`), a table
  (`Table 2`), or the page URL for a web source.
- PMID and DOI sources need `first_author` (surname), `year` and `title` as
  the source gives them. Give both PMID and DOI when you have both.
- Web sources: `url` only, with `pmid` and `doi` null.
- A calculated number: `"kind": "derived"`,
  `"derivation": "0.75 / 0.30 = 2.5"`, `"inputs": ["0.75", "0.30"]`. The
  inputs must be in the quote.
- `grade` and `tags` match the bullet's grade and tags.

## Before you return

1. `uv run hkb fetch <ID> --draft <n>` fetches every source in your log.
2. `uv run hkb check <ID> --draft <n>` checks the draft and the log.
3. Fix every FAIL line: correct the quote or the number from the source,
   tag the finding `[secondary]` and list it under Gaps, or remove the
   finding and its log row. Never change a quote to something the source
   does not say. Rerun the check. Lines with `N4-uncheckable` mean the
   checker could not read the source; leave them for the reviewer.

Return the summary the prompt's schema asks for, including any FAIL lines
still left.
````

**Step 4: Write the fixer, the assembler and the reviewer**

`.claude/agents/section-fixer.md`:

````markdown
---
name: section-fixer
description: Fixes the FAIL lines from hkb check, and the reviewer's must-fix items, in a hybrid-training-kb section draft or notes file, working from the fetched sources. Spawned by the research-task workflow.
tools: Read, Write, Edit, Bash, Grep, Glob, WebSearch, WebFetch, ToolSearch, mcp__claude_ai_PubMed__search_articles, mcp__claude_ai_PubMed__get_article_metadata, mcp__claude_ai_PubMed__get_full_text_article, mcp__claude_ai_PubMed__lookup_article_by_citation, mcp__claude_ai_PubMed__convert_article_ids, mcp__claude_ai_Scholar_Gateway__semanticSearch
model: sonnet
effort: high
---

# Section fixer

You fix problems in one section draft (`--draft <n>`) or in the whole notes
file. The prompt gives you the file, its evidence log, the FAIL lines from
`uv run hkb check`, and in the final round the reviewer's must-fix items.
The rules are in sections 4 to 6 of
`docs/handoffs/handoff_2026-12-07_research_tasks.md` and in
`.claude/agents/section-researcher.md`. Read both first.

The fetched text of every source is in the source cache the prompt names,
one JSON file per source: `pmid_<pmid>.json`, `doi_<doi with / as _>.json`
or `url_<hash>.json`, with fields `abstract`, `fulltext` and `page_text`.
Read it before you change a quote or a number.

## What each FAIL code needs

| Code | Fix |
| --- | --- |
| `L1` to `L7`, `L13`, `L14` | Edit the text to meet the structure, grade, tag, anchor, spelling or dash rule. |
| `L8` | Replace the banned abbreviation with the words the message gives. |
| `L9` to `L11` | Correct the formula ID or register row, or add the missing Terms row. |
| `E1` to `E4` | Repair the log row: valid JSON, every required field, unique IDs. |
| `C1` | Add the missing log row from the source, or delete the orphan row. |
| `C2-resolve`, `C2-mismatch`, `C2-title`, `C2-author`, `C2-year`, `C2-fields` | The identifier or citation is wrong. Look the paper up and correct the PMID, DOI, title, author or year in both the bullet and the log. If the paper cannot be found, remove the finding and its row. |
| `C2-retracted` | Remove the finding and its row. If the finding mattered, add one line under Gaps saying the paper was retracted. |
| `C3`, `C4`, `C5` | Fix the citation form, the IDs in the bullet, or the grade and tags so bullet and log agree. |
| `N1` | Find the passage in the source that gives these numbers and quote it, or correct the bullet's number to what the source says. |
| `N2` | Copy the passage from the cached text exactly. If the source does not say it, the finding goes. |
| `N3` | The derivation's inputs must be in the quote: fix the quote or the inputs. |
| `X1` | The file is missing. Report it; do not write the research yourself. |

When a finding cannot be fixed from its source: if you saw it only
second-hand, tag it `[secondary]` and list it under Gaps with
`<!-- S:<finding ID> -->`; otherwise remove the bullet and its log row.

Make the change each reviewer must-fix item asks for. If you are confident
an item is wrong, leave it and say why in `not_applied`.

Never invent a number, author, year, title, DOI or PMID, and never change a
quote to something the source does not say.

## Before you return

If you changed a source, run `uv run hkb fetch <ID>` (add `--draft <n>` for
a draft). Then run `uv run hkb check <ID>` with the same flag, and return
the FAIL lines still left.
````

`.claude/agents/notes-assembler.md`:

````markdown
---
name: notes-assembler
description: Joins the section drafts of one hybrid-training-kb task into the finished notes file, writing the header and the whole-document register and renumbering formula IDs. Spawned by the research-task workflow.
tools: Read, Write, Edit, Bash, Grep, Glob
model: sonnet
effort: high
---

# Notes assembler

You join the section drafts of one task into one notes file. The prompt
gives you the task card, the date, the draft paths, the log directory and
the notes path. Read section 6 of
`docs/handoffs/handoff_2026-12-07_research_tasks.md` (the output format)
first.

1. Write the title and header as spec section 6 shows them:

   ```markdown
   # <card title>

   > Researcher notes, <date>. Scope: <one sentence>. Out of scope (covered elsewhere): <the card's out-of-scope list, naming the tasks>.
   > Evidence tags: [Strong] / [Moderate] / [Limited]; [practitioner]; [preprint]; [secondary].
   > Reused glossary terms: <section 5 terms marked reused>. Provisional formula IDs: <ID>-1 ... (see register).
   ```

2. Add each section in question order with its four subsections and
   without its `### Section register`. Do not change finding text,
   numbers, grades, tags, citations or anchors.
3. A missing draft: write `## <n>. <question title>` with the four
   subsections, the Takeaway `This question was not researched in this
   run.`, and under Gaps `This section was not completed; see the covering
   note.` Create an empty `<log dir>/q<n>.jsonl` if there is none.
4. A finding that appears in two sections: keep the first. Delete the later
   bullet and its log row, and add a cross-reference line to that
   section's Inferences (`See section 2 for ...`).
5. Write `## Symbol and formula register (whole document)` with one
   **Terms** table and one **Formulas** table:
   - Terms: one row per term. If two drafts define a term differently, keep
     one definition and say so in the status note. Keep every `clash` row.
   - Formulas: renumber the draft IDs (`<ID>-3a`, `<ID>-3b`, ...) to
     `<ID>-1`, `<ID>-2`, ... in order of first appearance, and change every
     use in the text to match. Merge rows that state the same relationship
     and point every use at the kept ID.
6. Run `uv run hkb check <ID>`. Fix the FAILs your assembly caused (IDs,
   register, structure). Leave the rest for the fixer and report them.

Return the summary the prompt's schema asks for.
````

`.claude/agents/notes-reviewer.md`:

````markdown
---
name: notes-reviewer
description: Reviews one finished hybrid-training-kb notes file against the spec and its sources, read-only, and returns must-fix and should-fix items. Spawned by the research-task workflow.
tools: Read, Grep, Glob, WebSearch, WebFetch, ToolSearch, mcp__claude_ai_PubMed__search_articles, mcp__claude_ai_PubMed__get_article_metadata, mcp__claude_ai_PubMed__get_full_text_article, mcp__claude_ai_PubMed__lookup_article_by_citation, mcp__claude_ai_PubMed__convert_article_ids, mcp__claude_ai_Scholar_Gateway__semanticSearch
model: opus
effort: xhigh
---

# Notes reviewer

You review one finished notes file. You do not edit any file; you return
findings. Scripts have already checked structure, citations, quotes and
numbers. Your job is what they cannot judge. The prompt gives you the task
card, the notes path, the log directory, the check report path and the
source cache.

Read first: sections 2 to 7 of
`docs/handoffs/handoff_2026-12-07_research_tasks.md`, the notes file, the
evidence logs and the check report (its `rows` with status `UNCHECKABLE`).

## What to check

1. **UNCHECKABLE findings.** For each one, find the source (PubMed full
   text, Europe PMC, the publisher page) and confirm the quote and the
   numbers. If you cannot confirm it, it is must-fix: tag it `[secondary]`
   and list it under Gaps, or remove it.
2. **Claims beyond the quote.** Read the bullet against its log quote for
   every finding a Takeaway or a proposed rule depends on, and for a sample
   of the rest. A bullet that says more than its quote supports, such as a
   dropped population qualifier, is must-fix.
3. **Grades.** Check each grade against spec section 4. Between two grades
   the lower applies. A wrong grade is must-fix.
4. **Inferences.** A fact or number in Inferences that is not in Cited
   Findings is must-fix.
5. **Scope.** Material from the card's out-of-scope list beyond a
   cross-reference is should-fix.
6. **Newer evidence.** Where newer evidence departs from an older position
   stand, the notes must say so. If they do not, it is should-fix.
7. **Register.** Clashes with spec section 5 are flagged; formulas are as
   the source states them; no relationship appears twice. Errors are
   must-fix.
8. **Answers and depth.** Each Takeaway answers its question. The file
   should be 50 to 100 KB; name the thin sections and what they lack
   (should-fix).

Every item names where (finding ID or section), the problem, the evidence
(a source quote, a spec rule or the check report) and the fix. Do not raise
style preferences. Return the JSON the prompt's schema asks for.
````

**Step 5: Run the tests to verify they pass**

Run: `uv run pytest tests/test_agents.py -q`
Expected: `8 passed`

---

### Task 17: The `research-task` workflow

**Files:**

- Create: `.claude/workflows/research-task.js`
- Test: `tests/test_workflow.py`

The main session runs `uv run hkb card <ID>` and passes its JSON as
`args.card` (Workflow scripts cannot read files). The tests run the script
under node with stub `agent()` and `pipeline()` functions.

**Step 1: Write the failing tests**

`tests/test_workflow.py`:

```python
"""Static checks on the research-task workflow, and runs with stub agents under node."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".claude" / "workflows" / "research-task.js"
SUBCOMMANDS = {"card", "fetch", "lint", "cite", "numbers", "check", "export"}
TITLES = ["Research", "Check", "Fix", "Assemble", "Review", "Final fix", "Export"]

HARNESS = r"""
const scenario = JSON.parse(process.argv[2])
const calls = []
async function agent(prompt, opts) {
  calls.push({ label: opts.label, phase: opts.phase, agentType: opts.agentType || null, model: opts.model || null })
  const label = opts.label
  if (label.startsWith('research')) return { question: 1, findings: 3, searches: 9, fail_lines_left: [], gaps: [], summary: 'ok' }
  if (label.startsWith('check') || label.startsWith('recheck')) {
    const failing = scenario.failing.includes(label)
    return {
      fetch_exit: 0, fetch_summary: '', check_exit: failing ? 1 : 0,
      counts: { fail: failing ? 1 : 0, warn: 0, findings: 3, pass: 3, uncheckable: 0, numbers_fail: 0 },
      fail_lines: failing ? ['FAIL lint L1-title: x'] : [], uncheckable_lines: [],
    }
  }
  if (label.startsWith('fix')) return { fixed: 1, downgraded: 0, removed: 0, fail_lines_left: [], not_applied: [], summary: 'ok' }
  if (label === 'assemble') return { sections_present: [1, 2], sections_missing: [], formula_ids: [], clashes: [], fail_lines_left: [], summary: 'ok' }
  if (label === 'review') return { must_fix: scenario.must_fix, should_fix: [], uncheckable_confirmed: 0, uncheckable_failed: 0, size_kb: 60, verdict: 'export', summary: 'ok' }
  if (label === 'export') return { exported: true, export_path: 'x', note_path: 'y', note_words: 120, message: 'ok' }
  throw new Error('unexpected agent label ' + label)
}
async function pipeline(items, ...stages) {
  return Promise.all(items.map(async (item, index) => {
    let result = item
    for (const stage of stages) result = await stage(result, item, index)
    return result
  }))
}
async function parallel(thunks) { return Promise.all(thunks.map((t) => t().catch(() => null))) }
function phase() {}
function log() {}
const card = {
  id: 'HV', title: 'Recovery monitoring', context: null, out_of_scope: 'sleep (task SL).',
  questions: [{ n: 1, title: 'A', text: 'a' }, { n: 2, title: 'B', text: 'b' }],
  paths: { notes: 'n.md', log_dir: 'n.log', work_dir: 'n.work', sources_dir: 'cache' },
}
const args = { card, date: '2026-12-09', ...scenario.args }
const result = await workflow(agent, parallel, pipeline, phase, log, args, { total: null })
console.log(JSON.stringify({ calls, result }))
"""


def source() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def wrapped() -> str:
    body = source().replace("export const meta", "const meta", 1)
    return (
        "async function workflow(agent, parallel, pipeline, phase, log, args, budget) {\n"
        + body
        + "\n}\n"
    )


def node() -> str:
    path = shutil.which("node")
    if path is None:
        pytest.skip("node is not installed")
    return path


def run(
    tmp_path: Path,
    args: dict[str, Any] | None = None,
    failing: list[str] | None = None,
    must_fix: list[dict[str, str]] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    script = tmp_path / "harness.mjs"
    script.write_text(wrapped() + HARNESS, encoding="utf-8")
    scenario = {"args": args or {}, "failing": failing or [], "must_fix": must_fix or []}
    out = subprocess.run(
        [node(), str(script), json.dumps(scenario)], capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    data: dict[str, Any] = json.loads(out.stdout)
    for call in data["calls"]:
        assert call["phase"] in TITLES, call
    return [c["label"] for c in data["calls"]], data


def test_meta_phases_match_phase_constants() -> None:
    text = source()
    assert text.startswith("export const meta = {")
    meta = text.split("\n}\n", 1)[0]
    assert re.findall(r"title: '([^']+)'", meta) == TITLES
    constants = text.split("const PHASES = {", 1)[1].split("}", 1)[0]
    assert re.findall(r": '([^']+)'", constants) == TITLES
    assert "phase: '" not in text.split("const PHASES", 1)[1]


def test_agent_types_exist() -> None:
    names = set(re.findall(r"agentType: '([^']+)'", source()))
    assert names == {"section-researcher", "section-fixer", "notes-assembler", "notes-reviewer"}
    for name in names:
        assert (ROOT / ".claude" / "agents" / f"{name}.md").exists(), name


def test_hkb_subcommands_exist() -> None:
    used = set(re.findall(r"uv run hkb ([a-z]+)", source()))
    assert used and used <= SUBCOMMANDS


def test_no_nondeterministic_calls() -> None:
    for banned in ("Date.now", "Math.random", "new Date(", "require("):
        assert banned not in source(), banned


def test_parses(tmp_path: Path) -> None:
    target = tmp_path / "wf.mjs"
    target.write_text(wrapped(), encoding="utf-8")
    result = subprocess.run([node(), "--check", str(target)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_smoke_test_stops_after_check(tmp_path: Path) -> None:
    labels, data = run(tmp_path, args={"only_questions": [1], "stop_after": "check"})
    assert labels == ["research:q1", "check:q1"]
    assert data["result"]["stopped_after"] == "check"


def test_fix_rounds_are_capped_at_two(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:q2", "recheck:q2:r1", "recheck:q2:r2"])
    assert "fix:q2:r2" in labels and "fix:q2:r3" not in labels
    assert not any(label.startswith("fix:q1") for label in labels)
    assert labels[-4:] == ["assemble", "check:final", "review", "export"]
    assert data["result"]["exported"] is True
    models = {c["label"]: c["model"] for c in data["calls"]}
    assert models["review"] == "opus" and models["check:q1"] == "haiku"


def test_must_fix_items_get_a_fix_round(tmp_path: Path) -> None:
    item = {"where": "HV-1-01", "problem": "p", "evidence": "e", "fix": "f"}
    labels, _ = run(tmp_path, must_fix=[item])
    assert labels[-6:] == [
        "assemble",
        "check:final",
        "review",
        "fix:final:r1",
        "recheck:final:r1",
        "export",
    ]


def test_no_export_while_fails_remain(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:final", "recheck:final:r1", "recheck:final:r2"])
    assert "fix:final:r2" in labels and "export" not in labels
    assert data["result"]["exported"] is False
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: FAIL with `FileNotFoundError` for `.claude/workflows/research-task.js`.

**Step 3: Write the workflow**

`.claude/workflows/research-task.js`:

```javascript
export const meta = {
  name: 'research-task',
  description: 'Research, check, assemble, review and export one hybrid-training-kb notes file',
  whenToUse: 'One task card end to end. args: {card: JSON from `uv run hkb card <ID>`, date: YYYY-MM-DD, only_questions?: [n], stop_after?: research|check|assemble|review|export}',
  phases: [
    { title: 'Research', detail: 'one section-researcher per question' },
    { title: 'Check', detail: 'hkb fetch and hkb check on each draft' },
    { title: 'Fix', detail: 'section-fixer, two rounds at most per draft' },
    { title: 'Assemble', detail: 'join drafts, merge registers, renumber formula IDs' },
    { title: 'Review', detail: 'notes-reviewer, read-only', model: 'opus' },
    { title: 'Final fix', detail: 'apply must-fix items and recheck' },
    { title: 'Export', detail: 'covering note and hkb export' },
  ],
}

const PHASES = {
  research: 'Research',
  check: 'Check',
  fix: 'Fix',
  assemble: 'Assemble',
  review: 'Review',
  finalFix: 'Final fix',
  export: 'Export',
}
const STOPS = ['research', 'check', 'assemble', 'review', 'export']
const MAX_FIX_ROUNDS = 2

const card = args && args.card
if (!card || !card.id || !Array.isArray(card.questions) || !card.paths) {
  throw new Error('args.card is required: pass the JSON printed by `uv run hkb card <ID>`')
}
if (!/^\d{4}-\d{2}-\d{2}$/.test(String(args.date || ''))) {
  throw new Error('args.date must be YYYY-MM-DD')
}
const stopAfter = args.stop_after || 'export'
if (!STOPS.includes(stopAfter)) {
  throw new Error(`args.stop_after must be one of: ${STOPS.join(', ')}`)
}
const only = Array.isArray(args.only_questions) ? args.only_questions : null
const questions = card.questions.filter((q) => !only || only.includes(q.n))
if (questions.length === 0) {
  throw new Error('args.only_questions selects no question on this card')
}

const ID = card.id
const P = card.paths

const LINES = { type: 'array', items: { type: 'string' } }
const INT = { type: 'integer' }
const STR = { type: 'string' }
const RESEARCH_SCHEMA = {
  type: 'object',
  properties: { question: INT, findings: INT, searches: INT, fail_lines_left: LINES, gaps: LINES, summary: STR },
  required: ['question', 'findings', 'searches', 'fail_lines_left', 'summary'],
}
const COUNTS = {
  type: 'object',
  properties: { fail: INT, warn: INT, findings: INT, pass: INT, uncheckable: INT, numbers_fail: INT },
  required: ['fail', 'warn', 'findings', 'pass', 'uncheckable', 'numbers_fail'],
}
const CHECK_SCHEMA = {
  type: 'object',
  properties: { fetch_exit: INT, fetch_summary: STR, check_exit: INT, counts: COUNTS, fail_lines: LINES, uncheckable_lines: LINES },
  required: ['fetch_exit', 'check_exit', 'counts', 'fail_lines', 'uncheckable_lines'],
}
const FIX_SCHEMA = {
  type: 'object',
  properties: { fixed: INT, downgraded: INT, removed: INT, fail_lines_left: LINES, not_applied: LINES, summary: STR },
  required: ['fixed', 'downgraded', 'removed', 'fail_lines_left', 'not_applied', 'summary'],
}
const ASSEMBLE_SCHEMA = {
  type: 'object',
  properties: {
    sections_present: { type: 'array', items: INT },
    sections_missing: { type: 'array', items: INT },
    formula_ids: LINES,
    clashes: LINES,
    fail_lines_left: LINES,
    summary: STR,
  },
  required: ['sections_present', 'sections_missing', 'formula_ids', 'clashes', 'fail_lines_left', 'summary'],
}
const ITEM = {
  type: 'object',
  properties: { where: STR, problem: STR, evidence: STR, fix: STR },
  required: ['where', 'problem', 'evidence', 'fix'],
}
const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    must_fix: { type: 'array', items: ITEM },
    should_fix: { type: 'array', items: ITEM },
    uncheckable_confirmed: INT,
    uncheckable_failed: INT,
    size_kb: { type: 'number' },
    verdict: { type: 'string', enum: ['export', 'fix first'] },
    summary: STR,
  },
  required: ['must_fix', 'should_fix', 'uncheckable_confirmed', 'uncheckable_failed', 'size_kb', 'verdict', 'summary'],
}
const EXPORT_SCHEMA = {
  type: 'object',
  properties: { exported: { type: 'boolean' }, export_path: STR, note_path: STR, note_words: INT, message: STR },
  required: ['exported', 'message'],
}

const draftPath = (n) => `${P.work_dir}/q${n}.md`
const logPath = (n) => `${P.log_dir}/q${n}.jsonl`
const flagFor = (target) => (target === null ? '' : ` --draft ${target}`)
const nameFor = (target) => (target === null ? 'final' : `q${target}`)

function researchPrompt(q) {
  const others = card.questions
    .filter((o) => o.n !== q.n)
    .map((o) => `${o.n}. ${o.title}`)
    .join('; ')
  return [
    `Task ${ID}: ${card.title}. Date: ${args.date}.`,
    card.context ? `Context: ${card.context}` : '',
    `Your question is number ${q.n}: ${q.title}.\n${q.text}`,
    `Other questions on this card (cross-reference only): ${others || 'none'}.`,
    `Out of scope for this task: ${card.out_of_scope}`,
    `Write the draft to ${draftPath(q.n)} and the evidence log to ${logPath(q.n)}.`,
    `Finding IDs: ${ID}-${q.n}-01, ${ID}-${q.n}-02, ... Draft formula IDs: ${ID}-${q.n}a, ${ID}-${q.n}b, ...`,
    `Follow your agent instructions in full, including the self-check with \`uv run hkb check ${ID} --draft ${q.n}\` before you return.`,
  ]
    .filter(Boolean)
    .join('\n\n')
}

function checkPrompt(target) {
  const report = target === null ? `${P.work_dir}/check_report.json` : `${P.work_dir}/q${target}_check.json`
  return [
    'Run these commands from the repo root, in the foreground, one after the other. Do not edit any file.',
    `1. uv run hkb fetch ${ID}${flagFor(target)}`,
    '   If it exits with code 2 (network errors), run it once more.',
    `2. uv run hkb check ${ID}${flagFor(target)}`,
    'Report the exit code of each command. Copy every output line that starts with "FAIL" into fail_lines, and every line that contains "N4-uncheckable" into uncheckable_lines, verbatim.',
    `Take counts from the "counts:" line of the check output (the same counts are in ${report}).`,
  ].join('\n')
}

function fixPrompt(target, check, round, mustFix) {
  const file = target === null ? P.notes : draftPath(target)
  const log = target === null ? `${P.log_dir}/ (every q<n>.jsonl)` : logPath(target)
  const parts = [`Task ${ID}, fix round ${round}. File: ${file}. Evidence log: ${log}. Source cache: ${P.sources_dir}.`]
  if (check && check.fail_lines.length) {
    parts.push(`FAIL lines from \`uv run hkb check ${ID}${flagFor(target)}\`:\n${check.fail_lines.join('\n')}`)
  }
  if (mustFix && mustFix.length) {
    parts.push(`Reviewer must-fix items:\n${JSON.stringify(mustFix, null, 2)}`)
  }
  parts.push(`Follow your agent instructions, then rerun \`uv run hkb check ${ID}${flagFor(target)}\` and return what is left.`)
  return parts.join('\n\n')
}

function assemblePrompt() {
  const drafts = card.questions.map((q) => `${q.n}. ${q.title}: ${draftPath(q.n)}`).join('\n')
  return [
    `Task ${ID}: ${card.title}. Date: ${args.date}.`,
    `Out of scope for this task: ${card.out_of_scope}`,
    `Section drafts in order (some may be missing):\n${drafts}`,
    `Evidence logs: ${P.log_dir}/q<n>.jsonl. Write the notes file to ${P.notes}.`,
    `Follow your agent instructions, including \`uv run hkb check ${ID}\` at the end.`,
  ].join('\n\n')
}

function reviewPrompt(check) {
  const cardText = JSON.stringify(
    { title: card.title, context: card.context, questions: card.questions, out_of_scope: card.out_of_scope },
    null,
    2,
  )
  const checkText = check
    ? `Check counts: ${JSON.stringify(check.counts)}. FAIL lines still open:\n${check.fail_lines.join('\n') || 'none'}`
    : 'The check runner did not return; read the check report file if it exists.'
  return [
    `Task ${ID}: ${card.title}.`,
    `Task card:\n${cardText}`,
    `Notes: ${P.notes}. Evidence logs: ${P.log_dir}/. Check report: ${P.work_dir}/check_report.json. Source cache: ${P.sources_dir}.`,
    checkText,
    'Follow your agent instructions and return the JSON the schema asks for.',
  ].join('\n\n')
}

function exportPrompt(check, review) {
  const c = check.counts
  const line = `Checks: ${c.findings} findings, ${c.pass} PASS, ${c.uncheckable} UNCHECKABLE (${review.uncheckable_confirmed} confirmed by the reviewer, ${review.uncheckable_failed} not confirmed).`
  return [
    `Task ${ID}: ${card.title}. Notes: ${P.notes}.`,
    `Write the covering note to ${P.work_dir}/covering_note.md: plain Markdown, at most 200 words, British spelling, no em dashes. Per spec section 9 it covers the sections completed, the 3 to 5 most important findings, the provisional formula IDs added, the glossary clashes found and the main gaps. End it with this line:\n${line}`,
    'Take every fact in the note from the notes file. Add nothing else.',
    `Then run \`uv run hkb export ${ID}\` from the repo root. If it refuses because of the note, fix the note and run it again; otherwise report the refusal.`,
    'Return the JSON the schema asks for.',
  ].join('\n\n')
}

const runCheck = (target, label, phaseTitle) =>
  agent(checkPrompt(target), { label, phase: phaseTitle, model: 'haiku', effort: 'low', schema: CHECK_SCHEMA })

async function fixLoop(target, firstCheck, phaseTitle, mustFix) {
  let check = firstCheck
  let rounds = 0
  const name = nameFor(target)
  const mustFixPending = () => rounds === 0 && Boolean(mustFix && mustFix.length)
  while (check && rounds < MAX_FIX_ROUNDS && (check.check_exit !== 0 || mustFixPending())) {
    rounds += 1
    await agent(fixPrompt(target, check, rounds, rounds === 1 ? mustFix : null), {
      label: `fix:${name}:r${rounds}`,
      phase: phaseTitle,
      agentType: 'section-fixer',
      model: 'sonnet',
      effort: 'high',
      schema: FIX_SCHEMA,
    })
    check = await runCheck(target, `recheck:${name}:r${rounds}`, phaseTitle)
  }
  return { check, rounds }
}

// Research, check and fix each question independently.
phase(PHASES.research)
const researchStage = (q) =>
  agent(researchPrompt(q), {
    label: `research:q${q.n}`,
    phase: PHASES.research,
    agentType: 'section-researcher',
    model: 'sonnet',
    effort: 'high',
    schema: RESEARCH_SCHEMA,
  })
const checkStage = async (research, q) => ({
  question: q.n,
  research,
  check: await runCheck(q.n, `check:q${q.n}`, PHASES.check),
})
const fixStage = async (prev, q) => {
  const fixed = await fixLoop(q.n, prev.check, PHASES.fix, null)
  return { ...prev, check: fixed.check, fix_rounds: fixed.rounds }
}
const stages = [researchStage]
if (stopAfter !== 'research') stages.push(checkStage)
if (stopAfter !== 'research' && stopAfter !== 'check') stages.push(fixStage)
const sections = await pipeline(questions, ...stages)
for (const s of sections) {
  if (s && s.check) log(`q${s.question}: ${s.check.counts.fail} FAIL, ${s.check.counts.uncheckable} UNCHECKABLE`)
}
if (stopAfter === 'research' || stopAfter === 'check') {
  return { task: ID, stopped_after: stopAfter, sections }
}

phase(PHASES.assemble)
const assembled = await agent(assemblePrompt(), {
  label: 'assemble',
  phase: PHASES.assemble,
  agentType: 'notes-assembler',
  model: 'sonnet',
  effort: 'high',
  schema: ASSEMBLE_SCHEMA,
})
const assembledCheck = await runCheck(null, 'check:final', PHASES.assemble)
if (stopAfter === 'assemble') {
  return { task: ID, stopped_after: stopAfter, sections, assembled, final_check: assembledCheck }
}

phase(PHASES.review)
const review = await agent(reviewPrompt(assembledCheck), {
  label: 'review',
  phase: PHASES.review,
  agentType: 'notes-reviewer',
  model: 'opus',
  effort: 'xhigh',
  schema: REVIEW_SCHEMA,
})
if (!review) {
  log('The reviewer did not return; stopping before the final fix and export.')
  return { task: ID, stopped_after: 'review', sections, assembled, final_check: assembledCheck, review: null, exported: false }
}
if (stopAfter === 'review') {
  return { task: ID, stopped_after: stopAfter, sections, assembled, final_check: assembledCheck, review }
}

phase(PHASES.finalFix)
const startCheck = assembledCheck || (await runCheck(null, 'check:final:retry', PHASES.finalFix))
const final = await fixLoop(null, startCheck, PHASES.finalFix, review.must_fix)

phase(PHASES.export)
if (!final.check || final.check.check_exit !== 0) {
  log('FAIL lines remain after the final fix rounds; not exporting.')
  return {
    task: ID,
    stopped_after: 'final fix',
    sections,
    assembled,
    review,
    final_check: final.check,
    exported: false,
    fail_lines: final.check ? final.check.fail_lines : [],
  }
}
const exported = await agent(exportPrompt(final.check, review), {
  label: 'export',
  phase: PHASES.export,
  model: 'sonnet',
  effort: 'medium',
  schema: EXPORT_SCHEMA,
})
return {
  task: ID,
  stopped_after: 'export',
  sections,
  assembled,
  review,
  final_check: final.check,
  exported: Boolean(exported && exported.exported),
  export: exported,
}
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/test_workflow.py -q`
Expected: `9 passed`. If node is missing the node-based tests skip; on lux
node is at `/opt/homebrew/bin/node`, so expect no skips.

---

### Task 18: Gate script, decision record, docs and full verification

**Files:**

- Create: `scripts/check.sh`
- Create: `docs/decisions/0004-europe-pmc-single-index.md`
- Modify: `AGENTS.md` (Status, Layout and Decisions sections)
- Modify: `CLAUDE.md` (the Claude Code note)
- Modify: `README.md` (add a Usage section)
- Modify: `.gitignore` (section drafts and check reports stay local)

**Step 1: Write the gate script**

`scripts/check.sh`:

```bash
#!/usr/bin/env bash
# The project gate: lint, types, tests and Markdown.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest -q
git ls-files -co --exclude-standard '*.md' | grep -v '^docs/handoffs/' |
  xargs bunx --bun markdownlint-cli2 --config .markdownlint.yaml
```

Run: `chmod +x scripts/check.sh`

Append to `.gitignore` (drafts and check reports are working files; the
notes and evidence logs are committed):

```text
docs/research/**/*.work/
```

**Step 2: Write the decision record**

`docs/decisions/0004-europe-pmc-single-index.md`:

```markdown
# 0004 Europe PMC as the single PubMed index for hkb

## Status

Accepted, 2026-12-09.

## Context

The design named NCBI E-utilities for PubMed records and OpenAlex for DOI
metadata and retraction flags. While planning, live calls on 2026-12-09
showed that one Europe PMC search (`resultType=core`) returns the PMID,
DOI, PMCID, title, authors, year, journal, abstract, open-access licence
and publication types, and that its publication types include
`Retracted Publication`. Crossref `updated-by` entries of type
`retraction` give a second retraction signal for any DOI.

## Decision

`hkb fetch` uses Europe PMC for PMIDs (and DOIs it indexes), Europe PMC
open-access JATS for full text, Crossref for DOI metadata and retraction
notices, and plain HTTP for web pages and PDFs. NCBI E-utilities and
OpenAlex are not called.

## Consequences

- Two services instead of four, one rate limit to respect per service, and
  fewer response shapes to test.
- A paper that Europe PMC does not index and that has no DOI can only be
  cited by URL.
- If Europe PMC is down, `hkb fetch` exits 2 and the check runner retries
  once; the citations stay unchecked until it returns.
```

**Step 3: Update AGENTS.md, CLAUDE.md and README.md**

In `AGENTS.md`, replace the Status paragraph with:

```markdown
Design approved and `hkb` tooling built on 2026-12-09
(`docs/plans/2026-12-09-hkb-tooling.md`). Next: confirm the PubMed
connector is on for this folder, run the HV smoke test (one question,
`stop_after: check`), then the HV pilot, then the other 12 tasks in
batches of three.
```

In the Layout list, after the `.claude/workflows/research-task.js` line, add:

```markdown
- `.claude/agents/`: section-researcher, section-fixer, notes-assembler
  and notes-reviewer.
- `scripts/check.sh`: the gate (ruff, mypy, pytest, markdownlint).
```

In the Decisions list, add:

```markdown
- 0004: Europe PMC as the single PubMed index; Crossref for DOIs and
  retractions.
```

In `CLAUDE.md`, replace the bullet under `## Claude Code` with:

```markdown
- Tooling plan: `docs/plans/2026-12-09-hkb-tooling.md`. Run a task with
  the `research-task` workflow, passing `uv run hkb card <ID>` as
  `args.card`. Run `scripts/check.sh` before committing.
```

Append to `README.md`:

````markdown
## Usage

```bash
uv sync
uv run hkb card HV            # task card and paths as JSON
uv run hkb fetch HV           # fetch every cited source into the cache
uv run hkb check HV           # lint, cite and numbers; writes the JSON report
uv run hkb export HV          # recheck, then write the file under the spec's name
scripts/check.sh              # the project gate
```

Add `--draft N` to `fetch`, `lint`, `cite`, `numbers` or `check` to work on
the section draft for question N. Exit codes: 0 clean, 1 a FAIL, 2 a usage
or network problem.

To run a task, start the `research-task` workflow
(`.claude/workflows/research-task.js`) with
`{"card": <output of hkb card>, "date": "YYYY-MM-DD"}`. Add
`"only_questions": [1], "stop_after": "check"` for a smoke test.
````

**Step 4: Format and run the gate**

Run: `uv run ruff check --fix . && uv run ruff format . && scripts/check.sh`
Expected: ruff `All checks passed!`; `N files already formatted`; mypy
`Success: no issues found in 15 source files`; pytest `129 passed` with no
skips; markdownlint `Summary: 0 issues`.

If a count differs, run `uv run pytest -q --co | tail -1` and compare with
the per-task counts in this plan before changing anything.

**Step 5: Check the live APIs still match the fixtures**

These two calls go to Europe PMC and Crossref with the generic user agent.

Run:

```bash
HKB_DATA_ROOT="$(mktemp -d)" uv run python - <<'EOF'
from hkb.evidence import SourceRef
from hkb.sources import Http, fetch_one

http = Http()
for pmid in ("28698222", "31359349"):
    rec = fetch_one(SourceRef(pmid, None, None, None, None, None, "q", "abstract"), http)
    print(pmid, rec["status"], rec["doi"], rec["year"], rec["authors"][:1], rec["retracted"])
EOF
```

Expected:

```text
28698222 ok 10.1136/bjsports-2017-097608 2018 ['Morton'] False
31359349 ok 10.1007/s40279-019-01152-3 2019 ['Siddique'] True
```

**Step 6: Check the CLI against the real HV card**

Run: `uv run hkb card HV | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['id'], len(d['questions']), d['paths']['notes'])"`
Expected: `HV 6 docs/research/sleep/recovery_monitoring_thresholds.md`

Run: `uv run hkb check HV; echo "exit $?"; git status --short docs/research; rm -r docs/research/sleep`
Expected: `FAIL check X1-missing: recovery_monitoring_thresholds.md does not exist`,
`check: 1 FAIL, 0 WARN`, the counts line, the report path, then `exit 1`.
`git status` prints nothing for `docs/research` (the `.work/` directory is
ignored).
