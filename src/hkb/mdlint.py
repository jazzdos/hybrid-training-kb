"""Run markdownlint on one notes file or draft, as scripts/check.sh does."""

from __future__ import annotations

import fcntl
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Final

from hkb.report import FAIL, Issue

LINT_CODE: Final = "L15-markdownlint"
_ERROR_LINE: Final = re.compile(
    r"^.+?:(?P<line>\d+)(?::\d+)? error (?P<rule>MD\d+/[\w-]+) (?P<message>.+)$"
)
TIMEOUT_SECONDS: Final = 120

type Runner = Callable[[list[str], Path], subprocess.CompletedProcess[str]]


def parse_markdownlint(output: str) -> list[Issue]:
    """Return one FAIL per error line of markdownlint-cli2 output."""
    issues: list[Issue] = []
    for raw in output.splitlines():
        match = _ERROR_LINE.match(raw.strip())
        if match:
            message = f"{match['rule']} {match['message']}"
            issues.append(Issue(FAIL, "lint", LINT_CODE, message, int(match["line"])))
    return issues


def _lock_path() -> Path:
    return Path(tempfile.gettempdir()) / "hkb-markdownlint.lock"


def _run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    # bunx installs markdownlint-cli2 into one shared temp folder, and parallel installs
    # corrupt each other (EEXIST on link, missing cache files), so only one run at a time.
    with _lock_path().open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, check=False, timeout=TIMEOUT_SECONDS
        )


def markdownlint_issues(path: Path, config: Path, *, run: Runner = _run) -> list[Issue]:
    """Lint one file with the repo's markdownlint config.

    Args:
        path: The notes file or section draft.
        config: The repo's `.markdownlint.yaml`.
        run: Runs the command in a folder; tests pass a stub.

    Returns:
        One FAIL per markdownlint error, or a single FAIL if the linter could not run.
    """
    # The file name, not the path: markdownlint-cli2 reads its arguments as globs.
    command = ["bunx", "--bun", "markdownlint-cli2", "--config", str(config), path.name]
    try:
        result = run(command, path.parent)
    except (OSError, subprocess.TimeoutExpired) as err:
        message = f"could not run markdownlint ({command[0]}): {err}"
        return [Issue(FAIL, "lint", LINT_CODE, message)]
    issues = parse_markdownlint(f"{result.stdout}\n{result.stderr}")
    if result.returncode == 0 or (result.returncode == 1 and issues):
        return issues
    output = (result.stderr or result.stdout).strip().splitlines()
    detail = output[-1] if output else "no output"
    message = f"markdownlint exited {result.returncode}: {detail}"
    return [Issue(FAIL, "lint", LINT_CODE, message)]
