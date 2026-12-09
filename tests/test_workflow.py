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
  if (label.startsWith('fix')) return { fixed: 1, downgraded: 0, removed: 0, fail_lines_left: [], not_applied: label.startsWith('fix:final') ? scenario.not_applied : [], summary: 'ok' }
  if (label === 'assemble') return scenario.assemble_null ? null : { sections_present: [1, 2], sections_missing: [], formula_ids: [], clashes: [], fail_lines_left: [], summary: 'ok' }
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
    not_applied: list[str] | None = None,
    assemble_null: bool = False,
) -> tuple[list[str], dict[str, Any]]:
    script = tmp_path / "harness.mjs"
    script.write_text(wrapped() + HARNESS, encoding="utf-8")
    scenario = {
        "args": args or {},
        "failing": failing or [],
        "must_fix": must_fix or [],
        "not_applied": not_applied or [],
        "assemble_null": assemble_null,
    }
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


def test_not_applied_items_are_surfaced(tmp_path: Path) -> None:
    item = {"where": "HV-1-01", "problem": "p", "evidence": "e", "fix": "f"}
    _, data = run(tmp_path, must_fix=[item], not_applied=["HV-1-01: declined"])
    result = data["result"]
    assert result["not_applied"] == ["HV-1-01: declined"]
    assert len(result["fixes"]) == 1


def test_null_assembler_stops_before_review(tmp_path: Path) -> None:
    labels, data = run(tmp_path, assemble_null=True)
    assert labels[-1] == "assemble"
    assert data["result"]["exported"] is False
