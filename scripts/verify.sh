#!/bin/sh
set -eu
export PATH="$PATH:/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin"
cd "$(dirname -- "$0")/.."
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
  npm ci --ignore-scripts --no-audit --no-fund
fi
npm run check
rm -rf dist web/public .build
./scripts/walkthrough.sh --check >/dev/null
uv build --no-sources
rm -rf dist
