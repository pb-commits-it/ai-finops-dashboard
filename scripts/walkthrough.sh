#!/bin/sh
# Standalone one-command local walkthrough for ai-finops-dashboard.
# Binds strictly to 127.0.0.1 and cleans up all temporary build state on exit.
set -eu
export PATH="$PATH:/Library/Frameworks/Python.framework/Versions/3.13/bin:/opt/homebrew/bin:/usr/local/bin"

mode=${1:-serve}
port=${PORT:-8709}
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
state=$(mktemp -d "${TMPDIR:-/tmp}/ai-finops-walkthrough.XXXXXX")
server=""

run_py() {
  if [ -x "$root/.venv/bin/python" ]; then
    "$root/.venv/bin/python" "$@"
  else
    uv run --locked python "$@"
  fi
}

stop() {
  if [ -n "$server" ] && kill -0 "$server" 2>/dev/null; then
    kill -TERM "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
  fi
  server=""
  rm -rf "$state" "$root/dist" "$root/web/public" "$root/.build"
}
trap 'stop' EXIT
trap 'stop; trap - EXIT; exit 130' INT
trap 'stop; trap - EXIT; exit 143' TERM

cd "$root"
run_py -m ai_finops.cli verify --strict >/dev/null
if [ ! -d node_modules ]; then
  npm ci --ignore-scripts --no-audit --no-fund --silent
fi
npm run --silent build >/dev/null
cp -R dist "$state/dist"
rm -rf dist web/public .build

if [ "$mode" = "--check" ]; then
  run_py scripts/walkthrough_server.py --dist "$state/dist" --check
  exit 0
fi

echo "Standalone FinOps walkthrough on http://127.0.0.1:$port/overview.html (loopback only). Ctrl-C stops it."
echo "Co-hosted route preview: http://127.0.0.1:$port/support/ai-finops-dashboard/overview.html?standalone=1"
run_py scripts/walkthrough_server.py --dist "$state/dist" --port "$port" &
server=$!
status=0
wait "$server" || status=$?
server=""
exit "$status"
