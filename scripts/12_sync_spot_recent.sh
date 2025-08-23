#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -f ".venv/bin/activate" ]]; then
  source .venv/bin/activate
fi

LIST_FILE="${LIST_FILE:-symbols_spot_final.txt}"
if [[ ! -s "$LIST_FILE" ]]; then
  echo "ERROR: $LIST_FILE 不存在或为空；先执行：python tools/build_symbol_sets.py" >&2
  exit 1
fi

DAYS="${DAYS:-14}"         # 最近 N 天；可用 DAYS=30 覆盖
BATCH="${BATCH:-50}"       # 同步批大小可以大点

mapfile -t SYMS < <(grep -E '^[A-Z0-9]+' "$LIST_FILE" | sed 's/\r$//')
TOTAL="${#SYMS[@]}"
if (( TOTAL == 0 )); then
  echo "ERROR: $LIST_FILE 里没有可用的 symbol" >&2
  exit 1
fi

PAGES=$(( (TOTAL + BATCH - 1) / BATCH ))
echo "Sync SPOT REST | total=$TOTAL, batch=$BATCH, pages=$PAGES | lookback=${DAYS}d"

idx=0
for ((p=1; p<=PAGES; p++)); do
  from=$idx
  to=$(( idx + BATCH - 1 ))
  (( to >= TOTAL )) && to=$(( TOTAL - 1 ))
  slice=("${SYMS[@]:from:to-from+1}")
  joined=$(IFS=, ; echo "${slice[*]}")

  echo "Page ${p}/${PAGES} | symbols=${#slice[@]}"
  python -m quant_project.cli sync-spot-rest \
    --symbols "$joined" \
    --days "${DAYS}"

  idx=$(( to + 1 ))
done

echo "SPOT REST sync done."
