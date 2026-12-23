#!/bin/sh
set -eu
cd "$(dirname -- "$0")/.."
export UV_PYTHON_INSTALL_DIR="$(pwd)/.toolchain/python"
uv lock --check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
python3 scripts/check_workflows.py
uv run --locked pytest
uv run --locked ai-finops controls --check >/dev/null
uv run --locked ai-finops sample --check >/dev/null
uv run --locked ai-finops verify --strict >/dev/null
if [ ! -d node_modules ]; then
  npm ci --include=dev --ignore-scripts --no-audit --no-fund
fi
npm run check
rm -rf dist web/public .build
./scripts/walkthrough.sh --check >/dev/null
uv build --no-sources
rm -rf dist
