#!/usr/bin/env bash
# Push the local ICORES reproduction repository to GitHub.
# The repository is already initialised, committed and has its remote configured.
set -e
cd "$(dirname "$0")"
git remote set-url origin \
  "https://hanmoshi0416-pixel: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@github.com/hanmoshi0416-pixel/ICORES.git"
git push -u origin main
