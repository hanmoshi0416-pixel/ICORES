#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  py="${PYTHON_BIN:-python3}"
  if ! "$py" -c 'import sys;assert sys.version_info >= (3,12)' 2>/dev/null; then
    py="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3"
  fi
  "$py" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python scripts/check_environment.py
