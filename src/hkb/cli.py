"""The hkb command: card, fetch, lint, cite, numbers, check and export for one task."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from dataclasses import asdict
from functools import partial
from pathlib import Path

from hkb.check import MarkdownLint, run_check, targets
from hkb.cite import check_citations
from hkb.config import SPEC_RELPATH, TaskCard, load_register, load_spelling, load_task, task_paths
from hkb.evidence import load_rows
from hkb.export import ExportError, export_task
from hkb.lint import lint_notes
from hkb.mdlint import markdownlint_issues
from hkb.numbers import check_numbers
from hkb.paths import TaskPaths, repo_root, sources_dir
from hkb.report import FAIL, WARN, Issue
from hkb.sources import Http, SourceCache, fetch_sources, write_sources_md

Command = Callable[[TaskCard, TaskPaths, argparse.Namespace], int]


class UsageError(Exception):
    pass


def _markdownlint() -> MarkdownLint:
    return partial(markdownlint_issues, config=repo_root() / ".markdownlint.yaml")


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
        card,
        load_register(),
        load_spelling(),
        SourceCache(sources_dir()),
        args.draft,
        paths,
        markdownlint=_markdownlint(),
    )
    code = _emit(report.issues, "check")
    print("counts: " + json.dumps(report.counts()))
    print(f"report: {_rel(paths.check_report(args.draft))}")
    return code


def cmd_export(card: TaskCard, paths: TaskPaths, args: argparse.Namespace) -> int:
    report = run_check(
        card,
        load_register(),
        load_spelling(),
        SourceCache(sources_dir()),
        None,
        paths,
        markdownlint=_markdownlint(),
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
