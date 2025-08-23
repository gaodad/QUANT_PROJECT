#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"
cd "$REPO"

git fetch -q origin || true
BASE_BRANCH="$(git remote show origin 2>/dev/null | sed -n '/HEAD branch/s/.*: //p' || true)"
[[ -z "${BASE_BRANCH:-}" ]] && BASE_BRANCH="main"

TS="$(date -u +%Y%m%d-%H%M%S)"
CUR_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
git branch "backup/${TS}-${CUR_BRANCH}" >/dev/null 2>&1 || true

if git switch -c refactor/scaffold >/dev/null 2>&1; then :; else git checkout -b refactor/scaffold; fi
echo "OK: branch 'refactor/scaffold' created (base: ${BASE_BRANCH})."
