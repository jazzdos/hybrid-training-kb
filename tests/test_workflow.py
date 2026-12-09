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
TITLES = ["Research", "Check", "Fix", "Assemble", "Review", "Final fix", "Verify", "Export"]

HARNESS = r"""
const scenario = JSON.parse(process.argv[2])
const calls = []
async function agent(prompt, opts) {
  calls.push({ prompt, label: opts.label, phase: opts.phase, agentType: opts.agentType || null, model: opts.model || null })
  const label = opts.label
  if (label.startsWith('research')) return { question: 1, findings: 3, searches: 9, fail_lines_left: [], gaps: [], summary: 'ok' }
  if (label.startsWith('check') || label.startsWith('recheck')) {
    if ((scenario.null_labels || []).includes(label)) return null
    const failing = scenario.failing.includes(label)
    const unch = (scenario.uncheckable || {})[label] || []
    return {
      fetch_exit: 0, fetch_summary: '', check_exit: failing ? 1 : 0,
      counts: { fail: failing ? 1 : 0, warn: 0, findings: 3, pass: 3 - unch.length, uncheckable: unch.length, numbers_fail: 0 },
      fail_lines: failing ? ['FAIL lint L1-title: x'] : [], uncheckable_lines: unch,
      secondary_pass_lines: (scenario.secondary_pass || {})[label] || [],
    }
  }
  if (label.startsWith('fix')) return { fixed: 1, downgraded: 0, removed: 0, fail_lines_left: [], not_applied: label.startsWith('fix:final') ? scenario.not_applied : [], should_fix_gaps: label === 'fix:final:r1' ? scenario.should_fix_gaps : [], summary: 'ok' }
  if (label === 'assemble') return scenario.assemble_null ? null : { sections_present: [1, 2], sections_missing: [], formula_ids: [], clashes: [], fail_lines_left: [], summary: 'ok' }
  if (label === 'review') return { must_fix: scenario.must_fix, should_fix: scenario.should_fix || [], uncheckable_confirmed: 0, uncheckable_failed: 0, size_kb: 60, verdict: 'export', summary: 'ok' }
  if (label === 'verify') return scenario.verify_null ? null : { problems: scenario.verify_problems || [], confirmed: 1, summary: 'ok' }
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
for (const n of scenario.synthesis) card.questions.find((q) => q.n === n).synthesis = true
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
    synthesis: list[int] | None = None,
    should_fix: list[dict[str, str]] | None = None,
    verify_problems: list[dict[str, str]] | None = None,
    should_fix_gaps: list[str] | None = None,
    verify_null: bool = False,
    secondary_pass: dict[str, list[str]] | None = None,
    null_labels: list[str] | None = None,
    uncheckable: dict[str, list[str]] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    script = tmp_path / "harness.mjs"
    script.write_text(wrapped() + HARNESS, encoding="utf-8")
    scenario = {
        "args": args or {},
        "failing": failing or [],
        "must_fix": must_fix or [],
        "not_applied": not_applied or [],
        "assemble_null": assemble_null,
        "synthesis": synthesis or [],
        "should_fix": should_fix or [],
        "verify_problems": verify_problems or [],
        "should_fix_gaps": should_fix_gaps or [],
        "verify_null": verify_null,
        "secondary_pass": secondary_pass or {},
        "null_labels": null_labels or [],
        "uncheckable": uncheckable or {},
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
    assert labels[-4:] == ["check:final", "review", "check:closeout", "export"]
    assert data["result"]["exported"] is True
    models = {c["label"]: c["model"] for c in data["calls"]}
    assert models["review"] == "opus" and models["check:q1"] == "haiku"


def test_must_fix_items_get_a_fix_round(tmp_path: Path) -> None:
    item = {"where": "HV-1-01", "problem": "p", "evidence": "e", "fix": "f"}
    labels, _ = run(tmp_path, must_fix=[item])
    assert labels[-7:] == [
        "check:final",
        "review",
        "fix:final:r1",
        "recheck:final:r1",
        "verify",
        "check:closeout",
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


def prompt_of(data: dict[str, Any], label: str) -> str:
    prompt: str = next(c["prompt"] for c in data["calls"] if c["label"] == label)
    return prompt


def test_synthesis_questions_run_after_the_others(tmp_path: Path) -> None:
    labels, data = run(tmp_path, synthesis=[2], failing=["check:q1"])
    late = labels.index("research:q2")
    early = [label for label in labels if re.match(r"(research|check|fix|recheck):q1", label)]
    assert "research:q1" in early and "fix:q1:r1" in early
    assert all(labels.index(label) < late for label in early)
    prompt = prompt_of(data, "research:q2")
    assert "n.work/q1.md" in prompt and "synthesis question" in prompt
    assert "cross-reference only" not in prompt
    assert [s["question"] for s in data["result"]["sections"]] == [1, 2]


def test_non_synthesis_prompt_keeps_cross_reference_line(tmp_path: Path) -> None:
    _, data = run(tmp_path, synthesis=[2])
    assert "cross-reference only" in prompt_of(data, "research:q1")


def test_writing_agents_get_scratch_folders(tmp_path: Path) -> None:
    _, data = run(tmp_path, failing=["check:q2", "check:final"])
    assert "n.work/tmp/q1/" in prompt_of(data, "research:q1")
    assert "n.work/tmp/fix-q2/" in prompt_of(data, "fix:q2:r1")
    assert "n.work/tmp/fix-final/" in prompt_of(data, "fix:final:r1")
    assert "n.work/tmp/assemble/" in prompt_of(data, "assemble")
    assert "n.work/tmp/export/" in prompt_of(data, "export")
    assert "scratch folder" not in prompt_of(data, "check:q1")


def test_only_a_synthesis_question_still_stops_after_check(tmp_path: Path) -> None:
    labels, _ = run(tmp_path, args={"only_questions": [2], "stop_after": "check"}, synthesis=[2])
    assert labels == ["research:q2", "check:q2"]


ITEM = {"where": "HV-1-01", "problem": "p-should", "evidence": "e", "fix": "f"}


def test_should_fix_items_alone_trigger_the_final_fix(tmp_path: Path) -> None:
    labels, data = run(tmp_path, should_fix=[ITEM])
    assert "fix:final:r1" in labels
    prompt = prompt_of(data, "fix:final:r1")
    assert "p-should" in prompt and "notes_before_final_fix.md" in prompt
    assert "Reviewer should-fix items" in prompt
    assert "n.work/notes_before_final_fix.md" in prompt


def test_section_fix_prompt_has_no_snapshot_line(tmp_path: Path) -> None:
    _, data = run(tmp_path, failing=["check:q2"], should_fix=[ITEM])
    assert "notes_before_final_fix" not in prompt_of(data, "fix:q2:r1")
    assert "should-fix" not in prompt_of(data, "fix:q2:r1")


def test_verify_problems_get_one_more_fix_round(tmp_path: Path) -> None:
    problem = {"where": "HV-1-02", "problem": "p-verify", "evidence": "e", "fix": "f"}
    labels, data = run(tmp_path, must_fix=[ITEM], verify_problems=[problem])
    assert labels[-5:] == ["verify", "fix:final:v1", "recheck:final:v1", "check:closeout", "export"]
    calls = {c["label"]: c for c in data["calls"]}
    assert calls["verify"]["model"] == "opus"
    assert calls["verify"]["agentType"] == "notes-reviewer"
    assert calls["verify"]["prompt"].startswith("VERIFY")
    assert "notes_before_final_fix.md" in calls["verify"]["prompt"]
    assert calls["fix:final:v1"]["phase"] == "Verify"
    assert "p-verify" in calls["fix:final:v1"]["prompt"]
    assert data["result"]["verify_fix"] is not None
    assert len(data["result"]["fixes"]) == 1


def test_no_export_when_the_verify_fix_fails_its_recheck(tmp_path: Path) -> None:
    problem = {"where": "HV-1-02", "problem": "p-verify", "evidence": "e", "fix": "f"}
    labels, data = run(
        tmp_path, must_fix=[ITEM], verify_problems=[problem], failing=["recheck:final:v1"]
    )
    assert "export" not in labels
    assert data["result"]["exported"] is False
    assert data["result"]["stopped_after"] == "verify"
    assert data["result"]["fail_lines"]


def test_no_verify_without_a_final_fix_round(tmp_path: Path) -> None:
    labels, data = run(tmp_path)
    assert "verify" not in labels
    assert labels[-4:] == ["check:final", "review", "check:closeout", "export"]
    assert data["result"]["verify"] is None


def test_export_prompt_keeps_gaps_no_wider(tmp_path: Path) -> None:
    _, data = run(tmp_path)
    prompt = prompt_of(data, "export")
    assert "Gaps bullet" in prompt and "without widening it" in prompt


def test_null_verifier_stops_before_export(tmp_path: Path) -> None:
    labels, data = run(tmp_path, must_fix=[ITEM], verify_null=True)
    assert labels[-1] == "verify" and "export" not in labels
    assert data["result"]["stopped_after"] == "verify"
    assert data["result"]["exported"] is False


def test_should_fix_gaps_stay_out_of_the_export_list(tmp_path: Path) -> None:
    gaps = ["HV-1-05: no source", "HV-1-06: no source"]
    _, data = run(
        tmp_path, should_fix=[ITEM], should_fix_gaps=gaps, not_applied=["HV-1-01: declined"]
    )
    prompt = prompt_of(data, "export")
    assert "HV-1-01: declined" in prompt
    assert "HV-1-05" not in prompt and "2 reviewer should-fix item(s)" in prompt
    assert data["result"]["should_fix_gaps"] == gaps


N5_LINE = "INFO numbers N5-secondary-pass line 9 [HV-1-02]: tagged [secondary], but x"


def test_closeout_check_runs_before_export(tmp_path: Path) -> None:
    labels, data = run(
        tmp_path, must_fix=[{"where": "w", "problem": "p", "evidence": "e", "fix": "f"}]
    )
    assert labels.index("check:closeout") < labels.index("export")
    assert "fix:closeout" not in labels
    assert data["result"]["exported"] is True


def test_stale_secondary_lines_get_one_closeout_fix(tmp_path: Path) -> None:
    labels, data = run(tmp_path, secondary_pass={"check:closeout": [N5_LINE]})
    i = labels.index("fix:closeout")
    assert labels[i - 1] == "check:closeout" and labels[i + 1] == "recheck:closeout"
    assert labels[-1] == "export"
    prompt = next(c["prompt"] for c in data["calls"] if c["label"] == "fix:closeout")
    assert N5_LINE in prompt and "[secondary]" in prompt and "hkb fetch" in prompt


def test_closeout_fail_lines_get_a_fix_and_then_export(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:closeout"])
    assert ["check:closeout", "fix:closeout", "recheck:closeout", "export"] == labels[-4:]
    assert data["result"]["exported"] is True


def test_no_export_when_the_closeout_recheck_fails(tmp_path: Path) -> None:
    labels, data = run(tmp_path, failing=["check:closeout", "recheck:closeout"])
    assert "export" not in labels
    assert data["result"]["stopped_after"] == "close-out"
    assert data["result"]["exported"] is False


def test_no_export_when_the_closeout_check_returns_null(tmp_path: Path) -> None:
    labels, data = run(tmp_path, null_labels=["check:closeout"])
    assert labels[-1] == "check:closeout" and "export" not in labels
    assert "fix:closeout" not in labels
    assert data["result"]["stopped_after"] == "close-out"
    assert data["result"]["exported"] is False


def test_check_prompt_collects_n5_lines() -> None:
    assert "N5-secondary-pass" in source() and "secondary_pass_lines" in source()


def export_prompt(data: dict[str, Any]) -> str:
    return next(str(c["prompt"]) for c in data["calls"] if c["label"] == "export")


def test_checks_line_without_uncheckable_findings(tmp_path: Path) -> None:
    _, data = run(tmp_path)
    prompt = export_prompt(data)
    assert "Checks: 3 findings, 3 PASS, 0 UNCHECKABLE.\n" in prompt + "\n"
    assert "confirmed by the reviewer" not in prompt and "At review time" not in prompt


def test_checks_line_names_the_uncheckable_findings(tmp_path: Path) -> None:
    line = "INFO numbers N4-uncheckable line 9 [HV-1-02]: pmid:1 could not be fetched (error)"
    _, data = run(tmp_path, uncheckable={"check:closeout": [line]})
    prompt = export_prompt(data)
    assert "Checks: 3 findings, 2 PASS, 1 UNCHECKABLE (HV-1-02)." in prompt
    assert "At review time the reviewer confirmed 0 UNCHECKABLE finding(s)" in prompt


def test_closeout_prompt_keeps_second_hand_tags(tmp_path: Path) -> None:
    _, data = run(tmp_path, secondary_pass={"check:closeout": [N5_LINE]})
    prompt = next(c["prompt"] for c in data["calls"] if c["label"] == "fix:closeout")
    for phrase in ("press release", "through another source", "When unsure, keep the tag"):
        assert phrase in prompt
