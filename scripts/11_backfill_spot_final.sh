#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# 尝试激活 venv（若当前 shell 已激活，忽略即可）
if [[ -f ".venv/bin/activate" ]]; then
  source .venv/bin/activate
fi

LIST_FILE="${LIST_FILE:-symbols_spot_final.txt}"   # 默认读最终清单
if [[ ! -s "$LIST_FILE" ]]; then
  echo "ERROR: $LIST_FILE 不存在或为空；先执行：python tools/build_symbol_sets.py" >&2
  exit 1
fi

# 时间范围：可用环境变量覆盖
START_MONTH="${START:-2015-01}"
# END 默认用当前 UTC 的 YYYY-MM；也可手工指定 END=2025-08
END_MONTH="${END:-$(date -u +%Y-%m)}"

# 批大小（每批拼成一个逗号串跑一次 CLI）
BATCH="${BATCH:-25}"

# 读取 symbol（去掉空行和#注释）
mapfile -t SYMS < <(grep -E '^[A-Z0-9]+' "$LIST_FILE" | sed 's/\r$//')
TOTAL="${#SYMS[@]}"
if (( TOTAL == 0 )); then
  echo "ERROR: $LIST_FILE 里没有可用的 symbol" >&2
  exit 1
fi

PAGES=$(( (TOTAL + BATCH - 1) / BATCH ))
echo "Backfill SPOT by $LIST_FILE | total=$TOTAL, batch=$BATCH, pages=$PAGES | range=${START_MONTH}..${END_MONTH}"

idx=0
for ((p=1; p<=PAGES; p++)); do
  from=$idx
  to=$(( idx + BATCH - 1 ))
  (( to >= TOTAL )) && to=$(( TOTAL - 1 ))
  slice=("${SYMS[@]:from:to-from+1}")
  joined=$(IFS=, ; echo "${slice[*]}")

  echo "Page ${p}/${PAGES} | symbols=${#slice[@]}"
  python -m quant_project.cli backfill-spot \
    --symbols "$joined" \
    --start "${START_MONTH}" \
    --end "${END_MONTH}"

  idx=$(( to + 1 ))
done

echo "SPOT backfill done."
