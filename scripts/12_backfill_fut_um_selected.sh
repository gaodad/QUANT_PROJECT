#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

if [[ ! -f symbols_fut_um.txt ]]; then
  echo "symbols_fut_um.txt not found. Run: python tools/build_symbol_sets.py"
  exit 1
fi

START="2019-09"
END="2025-08"
BATCH=${BATCH:-30}

mapfile -t SYMS < symbols_fut_um.txt
total=${#SYMS[@]}
idx=0
while [[ $idx -lt $total ]]; do
  chunk=("${SYMS[@]:$idx:$BATCH}")
  list=$(IFS=, ; echo "${chunk[*]}")
  echo "Backfill FUT-UM [$((idx+1))..$((idx+${#chunk[@]}))] / $total"
  python -m quant_project.cli backfill_futures_um --symbols "$list" --start "$START" --end "$END"
  idx=$((idx + BATCH))
done

echo "Futures UM backfill done."
