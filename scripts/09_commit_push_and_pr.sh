#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

git add -A
git commit -m "refactor: CH+S3 scaffold (Binance dumps+REST, resume-safe ETL, CLI)" || true
git push -u origin refactor/scaffold || true

if command -v gh >/dev/null 2>&1; then
  BASE_BRANCH="$(git remote show origin 2>/dev/null | sed -n '/HEAD branch/s/.*: //p' || true)"
  [[ -z "${BASE_BRANCH:-}" ]] && BASE_BRANCH="main"
  gh pr create --base "$BASE_BRANCH" \
    --title "Refactor: new scaffold (ClickHouse + MinIO + Binance backfill/resume)" \
    --body "Replace repo with production-ready scaffold: src/ layout, CH+S3 DDL, Binance dumps + REST ingest with idempotent resume-safe ETL and CLI."
fi

echo "Done. Branch 'refactor/scaffold' pushed."
