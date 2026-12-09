"""The evidence log directories are tracked; scratch output is not."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def ignored(path: str) -> bool:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")
    result = subprocess.run(
        [git, "check-ignore", "-q", path], cwd=ROOT, capture_output=True, text=True
    )
    assert result.returncode in (0, 1), result.stderr
    return result.returncode == 0


def test_evidence_log_directory_is_not_ignored() -> None:
    assert not ignored("docs/research/recovery/recovery_monitoring_thresholds.log/q1.jsonl")


def test_work_directory_and_stray_logs_are_ignored() -> None:
    assert ignored("docs/research/recovery/recovery_monitoring_thresholds.work/q1.md")
    assert ignored("scratch.log")
