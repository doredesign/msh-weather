#!/bin/sh
# Every check on the pipeline, in order, stopping at the first that fails.
# Run from anywhere: `sh pipeline/scripts/check.sh`. The root package.json's
# `verify:pipeline` script runs this, and `verify` chains it.
set -eu
export UV_LOCKED=1
cd "$(dirname "$0")/.."

stage() {
  printf '%s pipeline: %s\n' "$(date '+%H:%M:%S')" "$1"
}

stage "uv lock --check"
uv lock --check
stage "uv sync"
uv sync --quiet
stage "ruff format --check"
uv run ruff format --check
stage "ruff check"
uv run ruff check
stage "basedpyright"
uv run basedpyright
stage "check_structure.py"
uv run python scripts/check_structure.py
stage "pytest with coverage"
uv run coverage run -m pytest
stage "coverage report"
uv run coverage report
stage "all checks passed"
