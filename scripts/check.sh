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
