#!/usr/bin/env bash
# Refill OHLCV by month from Binance Vision monthly zips (spot/um)
set -Eeuo pipefail

# Debug & safety
[[ "${DEBUG:-0}" == "1" ]] && set -x
trap 'echo "ERR at ${BASH_SOURCE}:${LINENO} (last: ${BASH_COMMAND})" >&2' ERR

# ensure required tools exist early
require_cmd() { command -v "$1" >/dev/null 2>&1 || { echo "ERROR: '$1' not found in PATH" >&2; exit 4; }; }
for _cmd in curl unzip clickhouse-client clickhouse-local python3; do require_cmd "$_cmd"; done

# tmpfile helper + cleanup on exit (avoid orphan files even on errors)
declare -a TMP_FILES=()
_tmp_register() { [[ -n "$1" ]] && TMP_FILES+=("$1"); }
_tmp_new() { local t; t="$(mktemp)"; _tmp_register "$t"; echo "$t"; }
_cleanup() { for f in "${TMP_FILES[@]}"; do [[ -f "$f" ]] && rm -f "$f"; done; }
trap _cleanup EXIT

# --- config / env ---
ENV_FILE="$(dirname "$0")/../.env"
[[ -f "$ENV_FILE" ]] && set -a && source "$ENV_FILE" && set +a

TABLE="${TABLE:-market_data.ohlcv_1m}"
CHANNEL="${CHANNEL:-spot}"              # spot | um
SYMBOLS_FILE="${SYMBOLS_FILE:-symbols_spot_final.txt}"
START="${START:-2017-08}"               # inclusive, yyyy-mm
END="${END:-$(date -u +%Y-%m)}"         # exclusive, yyyy-mm
DROP_PARTITIONS="${DROP_PARTITIONS:-0}" # 1=drop before refill

# ✅ 不要重复插入相同的行
# 如果你只是补缺失的月份，把 DROP_PARTITIONS 设为 0，并把 START/END 选到“缺的那几个月”，
# 脚本会自动跳过已存在的月分区，不会动已有数据（见下方分区存在性检查）。
# （整月已存在时再次插入会产生重复行，除非表为 ReplacingMergeTree 且正确配置了版本列；
#   因此要么先 DROP 后重灌，要么只跑缺的月份，避免对已有月份直接再插一遍。）

CONFIRM="${CONFIRM:-NO}"

# 控制输出：404 是否静默；成功是否校验计数
SILENT_404="${SILENT_404:-1}"           # 1 静默跳过 404；0 打印一行“missing (404)”
VERIFY="${VERIFY:-0}"                    # 1 每次插入后做一次 count 校验

# 控制日志详细程度：1=仅每月汇总+告警，0=逐符号打印
QUIET="${QUIET:-0}"

# 若整月没有任意一个符号的 zip，则跳过该月的 DROP+回灌（保护已有数据）
SKIP_DROP_IF_NO_ZIPS="${SKIP_DROP_IF_NO_ZIPS:-1}"
# 当月分区存在时，不再整月跳过；改为按符号-月份判断是否已存在再决定是否插入
SKIP_IF_SYMBOL_MONTH_EXISTS="${SKIP_IF_SYMBOL_MONTH_EXISTS:-1}"
# 打印被“已存在”而跳过的明细（默认 0=不打印）
VERBOSE_SKIP="${VERBOSE_SKIP:-0}"

# 校验与修复：已存在的符号-月份是否完整？是否自动修复？
VERIFY_EXISTING="${VERIFY_EXISTING:-0}"         # 1=即使已存在也对比行数；0=仅跳过
REPAIR_ON_MISMATCH="${REPAIR_ON_MISMATCH:-0}"   # 1=不一致则删除该符号-月份并重灌
USE_LIGHTWEIGHT_DELETE="${USE_LIGHTWEIGHT_DELETE:-1}"  # 1=轻量级删除；0=重删除（Mutation）
STRICT_NORMALIZE="${STRICT_NORMALIZE:-1}"       # 1=强制规范化：每次运行都在所选月份内去重并把别名符号合并为 canonical

# Fix misaligned minutes end-to-end: align to minute and deduplicate per selected months
FIX_MISALIGNED="${FIX_MISALIGNED:-0}"   # 1: enforce toStartOfMinute alignment (rebuild or in-place)

# 失败与 404 记录文件（跑完后可单独补）
# 默认每次运行清空；若想累积，请设 TRUNCATE_LOGS=0
FAIL_LOG="${FAIL_LOG:-scripts/refill_failed.csv}"         # 格式: channel,YYYY-MM,SYMBOL,reason
MISS_LOG="${MISS_LOG:-scripts/refill_missing_404.csv}"    # 格式: channel,YYYY-MM,SYMBOL,404
TRUNCATE_LOGS="${TRUNCATE_LOGS:-1}"
if [[ "$TRUNCATE_LOGS" == "1" ]]; then
  mkdir -p "$(dirname "$FAIL_LOG")" "$(dirname "$MISS_LOG")"
  : > "$FAIL_LOG"
  : > "$MISS_LOG"
fi

# 重试与退避
RETRIES="${RETRIES:-3}"                # 失败时重试插入的次数
BACKOFF_BASE="${BACKOFF_BASE:-2}"      # 退避基数（秒），第 n 次重试等待 n*BASE
CLEAN_RETRY="${CLEAN_RETRY:-1}"        # 重试前是否清理该币该月的旧数据（避免半插入导致重复）

# ClickHouse 连接（原生端口）
CH_HOST="${CH_HOST:-localhost}"
CH_TCP_PORT="${CH_TCP_PORT:-9000}"
CH_USER="${CH_USER:-default}"
CH_PASSWORD="${CH_PASSWORD:-gaoyang11235sd}"
CH_SEND_TIMEOUT="${CH_SEND_TIMEOUT:-600}"
CH_RECEIVE_TIMEOUT="${CH_RECEIVE_TIMEOUT:-1200}"
CHC=(clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" -u "$CH_USER" --password "$CH_PASSWORD" --send_timeout "$CH_SEND_TIMEOUT" --receive_timeout "$CH_RECEIVE_TIMEOUT")
# Preflight: ensure ClickHouse is reachable; otherwise bash -e may exit later with no context.
if ! "${CHC[@]}" -q "SELECT 1" >/dev/null 2>&1; then
  echo "ERROR: Cannot connect to ClickHouse (host=${CH_HOST} port=${CH_TCP_PORT} user=${CH_USER})."
  exit 2
fi

# If we are fixing misaligned minutes, always enable strict normalize
if [[ "$FIX_MISALIGNED" == "1" ]]; then
  STRICT_NORMALIZE="1"
fi

# Remember successfully loaded (channel, symbol, ym) to avoid re-downloading on reruns
USE_LOAD_INDEX="${USE_LOAD_INDEX:-1}"
if [[ "$USE_LOAD_INDEX" == "1" ]]; then
  "${CHC[@]}" -q "
    CREATE TABLE IF NOT EXISTS market_data.ohlcv_load_index
    (
      channel LowCardinality(String),
      symbol  LowCardinality(String),
      ym      UInt32,
      rows    UInt32,
      loaded_at DateTime DEFAULT now()
    )
    ENGINE=ReplacingMergeTree
    ORDER BY (channel, symbol, ym)
  " || true
fi

# base url
if [[ "$CHANNEL" == "spot" ]]; then
  BASE="https://data.binance.vision/data/spot/monthly/klines"
else
  BASE="https://data.binance.vision/data/futures/um/monthly/klines"
fi

# Binance 1m kline CSV 结构（12 列）
STRUCT="open_time UInt64, open Float64, high Float64, low Float64, close Float64, volume Float64, close_time UInt64, qav Float64, trades UInt32, tbav Float64, tqav Float64, ign Float64"

# 解压：优先 funzip（可从 stdin 解第一成员），否则落地文件后 unzip -p 目标成员
decompress() {
  local url="$1" csv="$2"
  # 下载到本地临时文件，避免流式解压导致的 "partial file" / funzip 错误
  local tmp_zip; tmp_zip="$(mktemp)"
  if ! curl -fsSL --retry 5 --retry-delay 2 --connect-timeout 10 -m 600 \
        -o "$tmp_zip" "$url"; then
    rm -f "$tmp_zip"
    return 1
  fi
  # 从 zip 提取指定 CSV 内容到 stdout
  if ! unzip -p "$tmp_zip" "$csv" 2>/dev/null; then
    rm -f "$tmp_zip"
    return 1
  fi
  rm -f "$tmp_zip"
}

# 将 zip 内 CSV 转成 ClickHouse Native 文件，便于失败后重试
make_native() {
  local url="$1" csv="$2" store_sym="$3" out_file="$4"
  if ! decompress "$url" "$csv" \
      | clickhouse-local \
          --input-format CSV --output-format Native \
          --structure "$STRUCT" \
          --query "SELECT toStartOfMinute(toDateTime(intDiv(open_time,1000),'UTC')) AS event_time, '${store_sym}' AS symbol, open, high, low, close, volume FROM table" \
          > "$out_file"
  then
    return 1
  fi
}

# 仅统计 zip 内 CSV 行数（避免受 set -o pipefail 影响）
count_csv_rows() {
  local url="$1" csv="$2"
  local tmp_zip; tmp_zip="$(mktemp)"
  if ! curl -fsSL --retry 5 --retry-delay 2 --connect-timeout 10 -m 600 \
        -o "$tmp_zip" "$url"; then
    rm -f "$tmp_zip"; echo 0; return 1
  fi
  local cnt
  cnt="$(unzip -p "$tmp_zip" "$csv" 2>/dev/null | wc -l | tr -d '[:space:]')"
  rm -f "$tmp_zip"
  echo "${cnt:-0}"
}


# 先 HEAD 探测是否存在（200 才处理）
zip_exists() {
  local url="$1"
  local code
  code="$(curl -sIL -m 20 --retry 2 --retry-delay 1 -o /dev/null -w '%{http_code}' -L "$url" || true)"
  [[ "$code" == "200" ]]
}

# Insert a row into ohlcv_load_index in a ClickHouse-version-safe way
insert_load_index() {
  local store_sym="$1" part="$2" rows="$3"
  # Require a numeric rows value; silently skip otherwise
  [[ -n "$rows" ]] || return 0
  [[ "$rows" =~ ^[0-9]+$ ]] || return 0
  "${CHC[@]}" -q "
    INSERT INTO market_data.ohlcv_load_index (channel, symbol, ym, rows)
    SETTINGS async_insert=0
    SELECT '${CHANNEL}' AS channel,
           '${store_sym}' AS symbol,
           toUInt32(${part}) AS ym,
           toUInt32(${rows}) AS rows
  " </dev/null || true
}

# 某年某月是否至少存在一个 zip（默认抽样前 PROBE_N 个符号；ENV 可改）
PROBE_N="${PROBE_N:-50}"
any_zip_exists_for_month() {
  local year="$1" mon="$2"
  local i=0
  while IFS= read -r SYM; do
    [[ -n "$SYM" ]] || continue
    local url="$BASE/$SYM/1m/${SYM}-1m-${year}-${mon}.zip"
    if zip_exists "$url"; then
      return 0
    fi
    i=$((i+1))
    [[ "$i" -ge "$PROBE_N" ]] && break
  done < "$SYMBOLS_FILE"
  return 1
}

# yyyy-mm 序列迭代（用 Python，完全规避 08 八进制等坑）
month_iter() {
  python3 - "$@" <<'PY'
import sys
from datetime import datetime as dt, timezone

if len(sys.argv) != 3:
    sys.exit("usage: month_iter START END (yyyy-mm)")

s, e = sys.argv[1], sys.argv[2]
ys, ms = map(int, s.split('-'))
ye, me = map(int, e.split('-'))

cur = dt(ys, ms, 1, tzinfo=timezone.utc)
end = dt(ye, me, 1, tzinfo=timezone.utc)

while cur < end:
    print(cur.strftime('%Y-%m'))
    m = cur.month + 1
    y = cur.year + (1 if m > 12 else 0)
    if m > 12:
        m = 1
    cur = dt(y, m, 1, tzinfo=timezone.utc)
PY
}

# 稳妥得到 store 符号：BASE-QUOTE（支持 USDT/USDC/FDUSD/BUSD，默认退回 4 位报价）
store_sym_of() {
  local sym="$1"
  local quote base
  for q in FDUSD USDT USDC BUSD; do
    if [[ "$sym" == *"$q" ]]; then
      quote="$q"; base="${sym%$q}"
      echo "${base}-${quote}"
      return
    fi
  done
  # 兜底：最后 4 位当作报价
  base="${sym::-4}"; quote="${sym: -4}"
  echo "${base}-${quote}"
}

# 删除单个 符号-月份 的数据（可同时删除别名符号）
delete_symbol_month() {
  local store_sym="$1" part="$2" alias_sym="${3:-}"
  local where
  if [[ -n "$alias_sym" ]]; then
    where="toYYYYMM(event_time)=${part} AND (symbol='${store_sym}' OR symbol='${alias_sym}')"
  else
    where="toYYYYMM(event_time)=${part} AND symbol='${store_sym}'"
  fi
  if [[ "$USE_LIGHTWEIGHT_DELETE" == "1" ]]; then
    "${CHC[@]}" -q "DELETE FROM $TABLE WHERE ${where} SETTINGS lightweight_deletes_sync=1" || true
  else
    "${CHC[@]}" -q "ALTER TABLE $TABLE DELETE WHERE ${where}" || true
  fi
}

# 规范化：把 (store_sym, alias_sym) 在指定月份内合并为 canonical，并按 (event_time) 去重
hard_dedup_symbol_month() {
  local store_sym="$1" alias_sym="${2:-}" part="$3"
  local sym_filter
  if [[ -n "$alias_sym" ]]; then
    sym_filter="symbol IN ('${store_sym}','${alias_sym}')"
  else
    sym_filter="symbol='${store_sym}'"
  fi
  # 在一个会话里创建临时表 -> 删除旧行 -> 插回去（canonical 符号名）
  "${CHC[@]}" --multiquery -q "
    CREATE TEMPORARY TABLE tmp_norm ENGINE=Memory AS
    SELECT
      event_time,
      '${store_sym}' AS symbol,
      anyLast(open)  AS open,
      anyLast(high)  AS high,
      anyLast(low)   AS low,
      anyLast(close) AS close,
      anyLast(volume) AS volume
    FROM $TABLE
    WHERE toYYYYMM(event_time)=${part} AND (${sym_filter})
    GROUP BY event_time;

    DELETE FROM $TABLE
    WHERE toYYYYMM(event_time)=${part} AND (${sym_filter})
    SETTINGS lightweight_deletes_sync=1;

    INSERT INTO $TABLE (event_time,symbol,open,high,low,close,volume)
    SELECT event_time, symbol, open, high, low, close, volume FROM tmp_norm;
  " || return 1
}

# 对整月分区按 (symbol, event_time) 去重（仅在“行数过多”时尝试一次）
optimize_dedup_partition() {
  local part="$1"
  # Projections can block OPTIMIZE ... DEDUPLICATE (SUPPORT_IS_DISABLED).
  # Make the table allow dedup with projections by switching the merge-tree setting.
  # Prefer rebuilding projections to preserve them; if that still fails, try drop.
  # Finally, fall back to partition-wide DEDUPLICATE without BY.

  # Ensure dedup can run even when projections exist.
  "${CHC[@]}" -q "ALTER TABLE $TABLE MODIFY SETTING deduplicate_merge_projection_mode='rebuild'" || true

  # First try explicit column list (supported on modern CH versions).
  if ! "${CHC[@]}" -q "OPTIMIZE TABLE $TABLE PARTITION ${part} DEDUPLICATE BY symbol, event_time"; then
    # If it still fails (e.g., some builds), try with projections dropped.
    "${CHC[@]}" -q "ALTER TABLE $TABLE MODIFY SETTING deduplicate_merge_projection_mode='drop'" || true
    if ! "${CHC[@]}" -q "OPTIMIZE TABLE $TABLE PARTITION ${part} DEDUPLICATE BY symbol, event_time"; then
      # Final fallback: deduplicate whole rows in the partition.
      "${CHC[@]}" -q "OPTIMIZE TABLE $TABLE PARTITION ${part} DEDUPLICATE" || return 1
    fi
  fi
}

# 仅补齐缺失的行（反连接 NOT EXISTS），避免整月重灌
# 直接把 zip 内的 CSV 通过 input('STRUCT') 流进服务器端做反连接过滤
insert_missing_rows_from_csv() {
  local local_sym="$1" store_sym="$2" url="$3" csv="$4" part="$5" ym="$6"
  decompress "$url" "$csv" \
  | "${CHC[@]}" --query "
    INSERT INTO ${TABLE} (event_time,symbol,open,high,low,close,volume)
    SELECT
      toStartOfMinute(toDateTime(intDiv(open_time,1000),'UTC')) AS event_time,
      '${store_sym}' AS symbol, open, high, low, close, volume
    FROM input('${STRUCT}')
    WHERE toYYYYMM(toStartOfMinute(toDateTime(intDiv(open_time,1000),'UTC')))=${part}
      AND NOT EXISTS(
        SELECT 1 FROM ${TABLE} t
        WHERE t.symbol='${store_sym}'
          AND t.event_time = toStartOfMinute(toDateTime(intDiv(open_time,1000),'UTC'))
      )
    SETTINGS async_insert=0,
             max_execution_time=0,
             insert_deduplication_token='${CHANNEL}/${local_sym}/1m/${ym}'
    FORMAT CSV
  "
}

# In-place fix for misaligned minutes in a given month (no drop): align timestamps and deduplicate
fix_misaligned_in_place_month() {
  local part="$1"
  # 1) Align any off-minute timestamps to minute start
  "${CHC[@]}" -q "
    ALTER TABLE ${TABLE}
    UPDATE event_time = toStartOfMinute(event_time)
    WHERE toYYYYMM(event_time)=${part}
      AND (toUnixTimestamp(event_time) % 60) != 0
    SETTINGS mutations_sync = 1
  " || true
  # 2) Deduplicate within the partition by (symbol, event_time)
  optimize_dedup_partition "${part}" || true
}

[[ -f "$SYMBOLS_FILE" ]] || { echo "SYMBOLS_FILE not found: $SYMBOLS_FILE"; exit 1; }

echo "=== PLAN ==="
echo "  TABLE      : $TABLE"
echo "  CHANNEL    : $CHANNEL"
echo "  SYMBOLS    : $(wc -l < "$SYMBOLS_FILE") from $SYMBOLS_FILE"
echo "  RANGE      : $START .. $END (not inclusive)"
echo "  DROP PARTS : $DROP_PARTITIONS"
echo "=============="
[[ "$CONFIRM" == "YES" ]] || { echo "Set CONFIRM=YES to proceed"; exit 1; }

ok=0
fail=0
skip_exist=0
skip_404=0
mismatch=0

# Resolve month list once to avoid silent exits if generator fails
mapfile -t __MONTHS < <(month_iter "$START" "$END") || { echo "ERROR: month_iter failed (START=$START END=$END)"; exit 3; }

for YM in "${__MONTHS[@]}"; do
  # Safe partition key (YYYYMM), avoids octal issues like 08
  PART="${YM//-/}"   # e.g., 2015-01 -> 201501
  Y="${YM%-*}"; M="${YM#*-}"
  echo "== Month $YM =="

  # Trigger misaligned minute fix if requested
  if [[ "$FIX_MISALIGNED" == "1" ]]; then
    if [[ "$DROP_PARTITIONS" == "0" ]]; then
      echo " -> FIX_MISALIGNED in-place for ${YM}"
      fix_misaligned_in_place_month "${PART}"
    else
      echo " -> FIX_MISALIGNED will rebuild ${YM} (drop+refill with aligned timestamps)"
    fi
  fi

  # monthly counters
  m_ok=0; m_fail=0; m_skip404=0; m_skipexist=0; m_mismatch=0
  m_opt_dedup_done=0

  # 不再按“整月分区存在”整体跳过；下面进入按符号-月份逐一判定是否需要插入

  if [[ "$DROP_PARTITIONS" == "1" ]]; then
    # 如果开启了保护逻辑，且该月一个 zip 都没有，就不要 DROP（避免删了却灌不回）
    if [[ "$SKIP_DROP_IF_NO_ZIPS" == "1" ]]; then
      if ! any_zip_exists_for_month "$Y" "$M"; then
        echo " -> no monthly zips found for ${YM}; skip DROP & refill"
        continue
      fi
    fi
    echo " -> DROP PARTITION $PART on $TABLE"
    "${CHC[@]}" -q "ALTER TABLE $TABLE DROP PARTITION $PART" || true
  fi

  while read -r SYM; do
    [[ -n "$SYM" ]] || continue
    SYM="${SYM%$'\r'}"
    local_sym="$SYM"                            # 例如 BTCUSDT
    store_sym="$(store_sym_of "$SYM")"          # 例如 BTC-USDT
    url="$BASE/$local_sym/1m/${local_sym}-1m-${Y}-${M}.zip"
    csv="${local_sym}-1m-${Y}-${M}.csv"

    # Alias-aware existence check: some historical loads may have used raw symbol without dash
    # e.g. ETHUSDT vs standard store_sym ETH-USDT. We treat either as existing to avoid duplicates.
    exist_rows_store="$(${CHC[@]} -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "__ERR__")"
    exist_rows_alias="$(${CHC[@]} -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${local_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "__ERR__")"
    if [[ "$exist_rows_store" == "__ERR__" || "$exist_rows_alias" == "__ERR__" ]]; then
      echo "      ! exist-check failed -> skip (${store_sym} ${YM})"
      ((fail+=1)); ((m_fail+=1))
      echo "${CHANNEL},${YM},${SYM},exist-check" >> "$FAIL_LOG"
      continue
    fi
    # --- 强制规范化：把别名统一为 canonical，并去重到每分钟一行 ---
    if [[ "$STRICT_NORMALIZE" == "1" ]]; then
      # 若存在别名行，则合并为 canonical 并去重
      if [[ "${exist_rows_alias:-0}" -gt 0 ]]; then
        hard_dedup_symbol_month "$store_sym" "$local_sym" "$PART" || true
        # 规范化后，重算计数（别名应为 0）
        exist_rows_store="$(${CHC[@]} -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "__ERR__")"
        exist_rows_alias=0
      fi
      # 若 canonical 自身存在重复行（同一分钟多行），执行去重
      dups_cnt="$(${CHC[@]} -q "SELECT count() - uniqExact(event_time) FROM $TABLE WHERE symbol='${store_sym}' AND toYYYYMM(event_time)=${PART}" --format=TSV 2>/dev/null || echo "0")"
      if [[ "${dups_cnt:-0}" -gt 0 ]]; then
        hard_dedup_symbol_month "$store_sym" "" "$PART" || true
        exist_rows_store="$(${CHC[@]} -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "__ERR__")"
      fi
    fi

    # 规范化后，以合计行数作为“已存在”判定
    exist_sym_month=$(( ${exist_rows_store:-0} + ${exist_rows_alias:-0} ))

    # Fast path using load-index when VERIFY_EXISTING=1 or SKIP_IF_SYMBOL_MONTH_EXISTS=1
    idx_rows=""
    if [[ "$USE_LOAD_INDEX" == "1" ]]; then
      idx_rows="$(${CHC[@]} -q "SELECT rows FROM market_data.ohlcv_load_index WHERE channel='${CHANNEL}' AND symbol='${store_sym}' AND ym=${PART} ORDER BY loaded_at DESC LIMIT 1" --format=TSV 2>/dev/null || true)"
    fi

    if [[ "$exist_sym_month" -gt 0 && "$SKIP_IF_SYMBOL_MONTH_EXISTS" == "1" ]]; then
      if [[ "$VERIFY_EXISTING" == "1" ]]; then
        # If index is present and matches table rows, skip immediately
        if [[ -n "$idx_rows" && "$idx_rows" == "$exist_sym_month" ]]; then
          ((skip_exist+=1)); ((m_skipexist+=1))
          [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • exists & verified by index -> skip (${store_sym} ${YM})"
          continue
        fi
        # Otherwise, compare with remote expected rows if the zip exists
        if zip_exists "$url"; then
          exp_rows="$(count_csv_rows "$url" "$csv" || echo 0)"
          if [[ "$exp_rows" =~ ^[0-9]+$ ]] && [[ "$exist_rows_store" -ne "$exp_rows" ]]; then
            ((mismatch+=1)); ((m_mismatch+=1))
            if [[ "$exist_rows_store" -gt "$exp_rows" ]]; then
              echo "      • exists but rowcount mismatch (have=${exist_rows_store}, want=${exp_rows}) -> try OPTIMIZE DEDUPLICATE"
              if [[ "$m_opt_dedup_done" == "0" ]]; then
                optimize_dedup_partition "$PART" || true
                m_opt_dedup_done=1
              fi
              # Recount after OPTIMIZE
              exist_rows_store="$(${CHC[@]} -q "SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND toYYYYMM(event_time)=${PART} LIMIT 1" --format=TSV 2>/dev/null || echo "__ERR__")"
              if [[ "$exist_rows_store" == "__ERR__" ]]; then
                echo "      ! re-count after OPTIMIZE failed -> skip (${store_sym} ${YM})"
                continue
              fi
              if [[ "$exist_rows_store" -eq "$exp_rows" ]]; then
                ((skip_exist+=1)); ((m_skipexist+=1))
                [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • fixed by OPTIMIZE -> skip (${store_sym} ${YM})"
                continue
              fi
          if [[ "$REPAIR_ON_MISMATCH" == "1" ]]; then
            echo "      • still mismatched -> repair by delete+refill (${store_sym} ${YM})"
            delete_symbol_month "$store_sym" "$PART" "$local_sym" || true
            # fall through to insertion logic
          else
                echo "      • mismatched but REPAIR_ON_MISMATCH=0 -> skip (${store_sym} ${YM})"
                continue
              fi
            else
              echo "      • exists but rowcount mismatch (have=${exist_rows_store}, want=${exp_rows}) -> fill missing rows"
              if insert_missing_rows_from_csv "$local_sym" "$store_sym" "$url" "$csv" "$PART" "$YM"; then
                # Verify after fill
                exist_rows_store="$(${CHC[@]} -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "__ERR__")"
                if [[ "$exist_rows_store" != "__ERR__" && "$exist_rows_store" -eq "$exp_rows" ]]; then
                  ((ok+=1)); ((m_ok+=1))
                  [[ "$QUIET" == "1" ]] || echo "      ✓ ok (filled missing only)"
                  if [[ "$USE_LOAD_INDEX" == "1" ]]; then
                    insert_load_index "${store_sym}" "${PART}" "${exp_rows}"
                  fi
                  continue
                fi
              fi
              if [[ "$REPAIR_ON_MISMATCH" == "1" ]]; then
                echo "      • still short -> repair by delete+refill (${store_sym} ${YM})"
                delete_symbol_month "$store_sym" "$PART" "$local_sym" || true
                # fall through to insertion logic
              else
                ((fail+=1)); ((m_fail+=1))
                echo "      ! fill-missing failed: $SYM $YM"
                echo "${CHANNEL},${YM},${SYM},fill-missing" >> "$FAIL_LOG"
                continue
              fi
            fi
          else
            ((skip_exist+=1)); ((m_skipexist+=1))
            [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • exists & verified -> skip (${store_sym} ${YM})"
            continue
          fi
        else
          ((skip_exist+=1)); ((m_skipexist+=1))
          [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • exists but zip missing -> skip (${store_sym} ${YM})"
          continue
        fi
      else
        # VERIFY_EXISTING=0 : if we have any rows (store or alias), skip
        ((skip_exist+=1)); ((m_skipexist+=1))
        [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • exists -> skip (${store_sym} ${YM})"
        continue
      fi
    fi

    # If table shows 0 rows but load-index says we've loaded it before and rows>0, trust index and skip unless repairing
    if [[ "$exist_sym_month" -eq 0 && "$USE_LOAD_INDEX" == "1" && -n "$idx_rows" && "$idx_rows" -gt 0 ]]; then
      if [[ "$REPAIR_ON_MISMATCH" == "1" ]]; then
        echo "      • index says loaded (${idx_rows}) but table empty -> repair by delete+refill (${store_sym} ${YM})"
        # fall through to insertion
      else
        ((skip_exist+=1)); ((m_skipexist+=1))
        [[ "$VERBOSE_SKIP" == "1" ]] && echo "      • skip by index-only (${store_sym} ${YM})"
        continue
      fi
    fi

    if zip_exists "$url"; then
      [[ "$QUIET" == "1" ]] || echo "    + $SYM $YM : downloading & inserting …"
      # 先转换成本地 Native 文件（失败可重试，不必重复解压/转换）
      native_file="$(mktemp)"
      if ! make_native "$url" "$csv" "$store_sym" "$native_file"; then
        echo "${CHANNEL},${YM},${SYM},build-native" >> "$FAIL_LOG"
        ((fail+=1)); ((m_fail+=1))
        echo "      ! build-native failed: $SYM $YM"
        rm -f "$native_file"
        continue
      fi
      # Pre-count rows in the native file for stable load-index rows
      native_rows=""
      if [[ -s "$native_file" ]]; then
        native_rows="$(
          clickhouse-local \
            --input-format Native \
            --structure 'event_time DateTime, symbol String, open Float64, high Float64, low Float64, close Float64, volume Float64' \
            --query 'SELECT count() FROM table' < "$native_file" 2>/dev/null || true
        )"
      fi

      success=0
      for ((att=1; att<=RETRIES; att++)); do
        if "${CHC[@]}" --query "INSERT INTO $TABLE (event_time,symbol,open,high,low,close,volume) SETTINGS async_insert=1, wait_for_async_insert=1, max_execution_time=0, insert_deduplication_token='${CHANNEL}/${local_sym}/1m/${YM}' FORMAT Native" < "$native_file"; then
          success=1
          break
        else
          # 网络/超时等导致的失败，若启用清理则先把该币当月删掉再重试，避免半插入导致重复
          if [[ "$CLEAN_RETRY" == "1" ]]; then
            delete_symbol_month "$store_sym" "$PART" "$local_sym" || true
          fi
          sleep $((BACKOFF_BASE * att))
        fi
      done

      rm -f "$native_file"

      if [[ "$success" == "1" ]]; then
        ((ok+=1)); ((m_ok+=1))
        if [[ "$VERIFY" == "1" ]]; then
          rows=$("${CHC[@]}" -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV)
          [[ "$QUIET" == "1" ]] || echo "      ✓ ok (${rows} rows in $YM for ${store_sym})"
        else
          [[ "$QUIET" == "1" ]] || echo "      ✓ ok"
          # Also fetch rows for index quickly (without printing)
          rows=$("${CHC[@]}" -q "WITH toDateTime('${Y}-${M}-01 00:00:00','UTC') AS s, addMonths(s,1) AS e SELECT count() FROM $TABLE WHERE symbol='${store_sym}' AND event_time >= s AND event_time < e" --format=TSV 2>/dev/null || echo "")
        fi
        # Fallback: if rows is empty or zero, use the pre-count from native file
        if [[ -z "$rows" || "$rows" == "0" ]]; then
          rows="$native_rows"
        fi
        if [[ "$USE_LOAD_INDEX" == "1" ]]; then
          insert_load_index "${store_sym}" "${PART}" "${rows}"
        fi
      else
        ((fail+=1)); ((m_fail+=1))
        echo "      ! insert failed after ${RETRIES} tries: $SYM $YM"
        echo "${CHANNEL},${YM},${SYM},insert" >> "$FAIL_LOG"
      fi
    else
      ((skip_404+=1)); ((m_skip404+=1))
      [[ "$SILENT_404" == "1" ]] || echo "      - missing (404): $SYM $YM"
      echo "${CHANNEL},${YM},${SYM},404" >> "$MISS_LOG"
      continue
    fi
  done < "$SYMBOLS_FILE"
  if [[ "$FIX_MISALIGNED" == "1" && "$DROP_PARTITIONS" == "1" ]]; then
    # After fresh refill, make sure partition has no duplicates by (symbol, event_time)
    optimize_dedup_partition "${PART}" || true
  fi
  echo "   Month ${YM} summary: ok=${m_ok} skip_exist=${m_skipexist} mismatch=${m_mismatch} missing_404=${m_skip404} fail=${m_fail}"
done

echo "Summary: ok=${ok}, skipped_existing=${skip_exist}, mismatched=${mismatch}, missing_404=${skip_404}, failed=${fail}"
# 报告失败/缺失清单路径与条数（若文件为空则不提示）
if [[ -s "$FAIL_LOG" ]]; then
  echo "Failed list saved to: $FAIL_LOG ($(wc -l < "$FAIL_LOG") lines)"
fi
if [[ -s "$MISS_LOG" ]]; then
  echo "Missing(404) list saved to: $MISS_LOG ($(wc -l < "$MISS_LOG") lines)"
fi
echo "All done."
exit 0