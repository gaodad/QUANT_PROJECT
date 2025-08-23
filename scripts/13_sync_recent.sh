#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

DAYS=${DAYS:-7}
BATCH=${BATCH:-50}

sync_file () {
  local f="$1" kind="$2"
  if [[ ! -f "$f" ]]; then
    echo "$f not found, skip $kind."
    return
  }
  mapfile -t SYMS < "$f"
  total=${#SYMS[@]}
  idx=0
  while [[ $idx -lt $total ]]; do
    chunk=("${SYMS[@]:$idx:$BATCH}")
    list=$(IFS=, ; echo "${chunk[*]}")
    echo "Sync $kind [$((idx+1))..$((idx+${#chunk[@]}))] / $total, last ${DAYS}d"
    if [[ "$kind" == "SPOT" ]]; then
      python -m quant_project.cli sync_spot_rest --symbols "$list" --days "$DAYS"
    else
      python -m quant_project.cli sync_futures_um_rest --symbols "$list" --days "$DAYS"
    fi
    idx=$((idx + BATCH))
  done
}

sync_file symbols_spot_500.txt "SPOT"
sync_file symbols_fut_um.txt   "FUT-UM"
echo "Recent sync done."
