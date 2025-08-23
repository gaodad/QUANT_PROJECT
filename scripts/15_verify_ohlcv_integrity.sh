#!/usr/bin/env bash
# Check integrity of OHLCV minute bars in ClickHouse (duplicates & gaps)
set -Eeuo pipefail
[[ "${DEBUG:-0}" == "1" ]] && set -x
trap 'echo "ERR at ${BASH_SOURCE}:${LINENO} (last: ${BASH_COMMAND})" >&2' ERR

# === Config (env overridable) ===
TABLE="${TABLE:-market_data.ohlcv_1m}"
START="${START:-2017-08}"         # inclusive month: YYYY-MM
END="${END:-$(date -u +%Y-%m)}"   # exclusive month: YYYY-MM
OUT_DIR="${OUT_DIR:-scripts/verify_reports}"
CH_HOST="${CH_HOST:-localhost}"
CH_TCP_PORT="${CH_TCP_PORT:-9000}"
CH_USER="${CH_USER:-default}"
CH_PASSWORD="${CH_PASSWORD:-gaoyang11235sd}"
CH_SEND_TIMEOUT="${CH_SEND_TIMEOUT:-600}"
CH_RECEIVE_TIMEOUT="${CH_RECEIVE_TIMEOUT:-1200}"

# Quiet / threshold controls (env overridable)
QUIET_IF_OK="${QUIET_IF_OK:-1}"           # 1: if all checks pass, print nothing
LONG_GAP_MIN="${LONG_GAP_MIN:-10}"        # minutes; only gaps >= this are considered errors
EDGE_IGNORE_MIN="${EDGE_IGNORE_MIN:-60}"  # ignore gaps within N minutes of month edges
TOPN="${TOPN:-5}"                         # for system outage check (top N active symbols)
CALENDAR_CHECK="${CALENDAR_CHECK:-0}"     # 0: skip noisy month-level calendar gaps (enable if needed)

mkdir -p "$OUT_DIR"

CHC=(clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" -u "$CH_USER" --password "$CH_PASSWORD" \
     --send_timeout "$CH_SEND_TIMEOUT" --receive_timeout "$CH_RECEIVE_TIMEOUT" --format CSV)

CHC_NOPROG=(clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" -u "$CH_USER" --password "$CH_PASSWORD" \
     --send_timeout "$CH_SEND_TIMEOUT" --receive_timeout "$CH_RECEIVE_TIMEOUT" --format CSV)

# Progress/logging options
PROGRESS="${PROGRESS:-1}"                 # 1: show ClickHouse --progress; 0: silent
LOG_FILE="${LOG_FILE:-$OUT_DIR/verify_$(date -u +%Y%m%dT%H%M%SZ).log}"
# tee stdout/stderr to a log file so you can monitor progress even when running in background
exec > >(tee -a "$LOG_FILE") 2>&1

# Run a SQL query to a file with progress + timing
runq() {
  local title="$1"; shift
  local outfile="$1"; shift
  local start_ts now_ts dur rows tmp
  echo "[ $(date -u +%F' '%T) ] START: ${title} -> $(basename "$outfile")"
  tmp="$(mktemp)"
  start_ts=$(date +%s)
  if [[ "${PROGRESS}" == "1" ]]; then
    # --progress prints periodic progress to stderr
    "${CHC[@]}" --progress -q "$(cat)" >"$tmp"
  else
    "${CHC[@]}" -q "$(cat)" >"$tmp"
  fi
  mv "$tmp" "$outfile"
  rows=$(wc -l < "$outfile" 2>/dev/null || echo 0)
  now_ts=$(date +%s)
  dur=$(( now_ts - start_ts ))
  echo "[ $(date -u +%F' '%T) ] DONE : ${title} (rows=${rows}, ${dur}s) -> $(basename "$outfile")"
}

# Run a SQL query quietly: only keep/output if rows > 0 (or QUIET_IF_OK=0)
runq_quiet() {
  local title="$1"; shift
  local outfile="$1"; shift
  local tmp start_ts now_ts dur rows
  tmp="$(mktemp)"
  start_ts=$(date +%s)
  # Always run without --progress to avoid stderr noise
  "${CHC_NOPROG[@]}" -q "$(cat)" >"$tmp"
  rows=$(wc -l < "$tmp" 2>/dev/null || echo 0)
  if (( rows > 0 || QUIET_IF_OK == 0 )); then
    now_ts=$(date +%s)
    dur=$(( now_ts - start_ts ))
    mv "$tmp" "$outfile"
    echo "[ $(date -u +%F' '%T) ] ${title} (rows=${rows}, ${dur}s) -> $(basename "$outfile")"
  else
    rm -f "$tmp" "$outfile"
  fi
}

# Run a SQL query with explicit progress + severity label.
# Usage: runq_check "ERROR|WARN|INFO" "title" "outfile" <<SQL ... SQL
runq_check() {
  local severity="$1"; shift
  local title="$1"; shift
  local outfile="$1"; shift
  local start_ts now_ts dur rows tmp
  tmp="$(mktemp)"
  start_ts=$(date +%s)
  echo "[ $(date -u +%F' '%T) ] START: ${title}"
  if [[ "${PROGRESS}" == "1" ]]; then
    "${CHC[@]}" --progress -q "$(cat)" >"$tmp"
  else
    "${CHC[@]}" -q "$(cat)" >"$tmp"
  fi
  rows=$(wc -l < "$tmp" 2>/dev/null || echo 0)
  now_ts=$(date +%s)
  dur=$(( now_ts - start_ts ))
  if (( rows > 0 )); then
    mv "$tmp" "$outfile"
    echo "[ $(date -u +%F' '%T) ] ${severity}: ${title} (rows=${rows}, ${dur}s) -> $(basename "$outfile")"
  else
    rm -f "$tmp" "$outfile"
    echo "[ $(date -u +%F' '%T) ] OK    : ${title} (no issues, ${dur}s)"
  fi
}

# Convert YYYY-MM to UTC month boundaries
month_start_ts() { date -u -d "$1-01 00:00:00" +%F' '%T; }
START_TS="$(month_start_ts "$START")"
END_TS="$(month_start_ts "$END")"

if [[ "${QUIET_IF_OK}" != "1" ]]; then
  echo "=== VERIFY PLAN ==="
  echo "  TABLE  : $TABLE"
  echo "  RANGE  : $START ($START_TS UTC) .. $END ($END_TS UTC, not inclusive)"
  echo "  OUTPUT : $OUT_DIR/*.csv"
  echo "===================="
fi

# 0) Quick reachability
if ! "${CHC[@]}" -q "SELECT 1" >/dev/null 2>&1; then
  echo "ERROR: Cannot connect to ClickHouse at ${CH_HOST}:${CH_TCP_PORT}" >&2
  exit 2
fi

# 0.1) Feature detection: choose grid generator (generate_series vs numbers)
GRID_CROSS_SERIES="CROSS JOIN generate_series(0, dateDiff('minute', b.min_t, b.max_t)) AS g"
GRID_CROSS_NUMBERS="CROSS JOIN numbers(dateDiff('minute', b.min_t, b.max_t) + 1) AS g"
if "${CHC[@]}" -q "SELECT count() FROM generate_series(1,1) LIMIT 1" >/dev/null 2>&1; then
  if [[ "${QUIET_IF_OK}" != "1" ]]; then
    echo "[ $(date -u +%F' '%T) ] Using table function: generate_series"
  fi
  GRID_CROSS="$GRID_CROSS_SERIES"
  OFFSET_COL="g.generate_series"
else
  if [[ "${QUIET_IF_OK}" != "1" ]]; then
    echo "[ $(date -u +%F' '%T) ] Using fallback: numbers()"
  fi
  GRID_CROSS="$GRID_CROSS_NUMBERS"
  OFFSET_COL="g.number"
fi

# 1) 重复分钟（同一 symbol、同一分钟多行）
# dup_rows.csv：每个 symbol-月份，重复的总行数（sum(c-1））与涉及的分钟数
runq_check "ERROR" "1) duplicate rows summary" "${OUT_DIR}/dup_rows.csv" <<SQL
WITH d AS (
  SELECT symbol,
         toYYYYMM(event_time) AS ym,
         event_time,
         count() AS c
  FROM ${TABLE}
  WHERE event_time >= toDateTime('${START_TS}','UTC')
    AND event_time <  toDateTime('${END_TS}','UTC')
  GROUP BY symbol, ym, event_time
  HAVING c > 1
)
SELECT symbol, ym, sum(c-1) AS dup_rows, count() AS dup_minutes
FROM d
GROUP BY symbol, ym
ORDER BY ym, symbol
SQL

if [[ -s "${OUT_DIR}/dup_rows.csv" ]]; then
  runq_check "ERROR" "1.1) duplicate samples (limit 50k)" "${OUT_DIR}/dup_samples.csv" <<SQL
  SELECT symbol, toYYYYMM(event_time) AS ym, event_time, count() AS c
  FROM ${TABLE}
  WHERE event_time >= toDateTime('${START_TS}','UTC')
    AND event_time <  toDateTime('${END_TS}','UTC')
  GROUP BY symbol, ym, event_time
  HAVING c > 1
  ORDER BY ym, symbol, event_time
  LIMIT 50000
SQL
fi

# 2) inside gaps (long runs only)
runq_check "ERROR" "2) inside gaps (long runs only)" "${OUT_DIR}/gap_runs_long.csv" <<SQL
WITH base AS (
  SELECT symbol,
         toYYYYMM(event_time) AS ym,
         min(event_time) AS min_t,
         max(event_time) AS max_t
  FROM ${TABLE}
  WHERE event_time >= toDateTime('${START_TS}','UTC')
    AND event_time <  toDateTime('${END_TS}','UTC')
  GROUP BY symbol, ym
),
fullgrid AS (
  SELECT symbol, ym, addMinutes(min_t, offs) AS ts, min_t, max_t
  FROM base
  ARRAY JOIN range(dateDiff('minute', min_t, max_t) + 1) AS offs
),
missing AS (
  SELECT fg.symbol, fg.ym, fg.ts, fg.min_t, fg.max_t
  FROM fullgrid AS fg
  LEFT JOIN ${TABLE} t
    ON t.symbol = fg.symbol
   AND t.event_time = fg.ts
   AND toYYYYMM(t.event_time) = fg.ym
  WHERE t.event_time IS NULL
),
seq AS (
  SELECT
    symbol, ym, ts, min_t, max_t,
    row_number() OVER (PARTITION BY symbol, ym ORDER BY ts) AS rn,
    toUInt32(ts) - rn * 60 AS grp
  FROM missing
),
runs AS (
  SELECT symbol, ym, min_t, max_t,
         min(ts) AS gap_start,
         max(ts) AS gap_end,
         count() AS gap_minutes
  FROM seq
  GROUP BY symbol, ym, min_t, max_t, grp
)
SELECT symbol, ym, gap_start, gap_end, gap_minutes
FROM runs
WHERE gap_minutes >= ${LONG_GAP_MIN}
  AND gap_start > min_t + toIntervalMinute(${EDGE_IGNORE_MIN})
  AND gap_end   < max_t   - toIntervalMinute(${EDGE_IGNORE_MIN})
ORDER BY ym, symbol, gap_minutes DESC
SQL

# 3) system outage (top N all-missing runs)
runq_check "ERROR" "3) system outage (top ${TOPN} all-missing runs)" "${OUT_DIR}/system_outage.csv" <<SQL
WITH ym_span AS (
  SELECT
    toYYYYMM(event_time) AS ym,
    any(toStartOfMonth(event_time)) AS m_start,
    addMonths(any(toStartOfMonth(event_time)), 1) AS m_end
  FROM ${TABLE}
  WHERE event_time >= toDateTime('${START_TS}','UTC')
    AND event_time <  toDateTime('${END_TS}','UTC')
  GROUP BY ym
),
top_syms AS (
  SELECT ym, symbol
  FROM (
    SELECT
      toYYYYMM(event_time) AS ym,
      symbol,
      count() AS rows,
      row_number() OVER (PARTITION BY toYYYYMM(event_time) ORDER BY count() DESC) AS rk
    FROM ${TABLE}
    WHERE event_time >= toDateTime('${START_TS}','UTC')
      AND event_time <  toDateTime('${END_TS}','UTC')
    GROUP BY ym, symbol
  )
  WHERE rk <= ${TOPN}
),
grid AS (
  SELECT
    y.ym,
    addMinutes(y.m_start, number) AS ts
  FROM ym_span AS y
  ARRAY JOIN range(dateDiff('minute', y.m_start, y.m_end)) AS number
),
present AS (
  SELECT
    toYYYYMM(event_time) AS ym,
    event_time AS ts,
    symbol
  FROM ${TABLE}
  WHERE event_time >= toDateTime('${START_TS}','UTC')
    AND event_time <  toDateTime('${END_TS}','UTC')
    AND symbol IN (SELECT symbol FROM top_syms)
),
agg AS (
  SELECT g.ym, g.ts, countDistinct(p.symbol) AS present_cnt
  FROM grid AS g
  LEFT JOIN present AS p USING (ym, ts)
  GROUP BY g.ym, g.ts
),
miss AS (
  SELECT ym, ts FROM agg WHERE present_cnt = 0
),
seq AS (
  SELECT
    ym, ts,
    row_number() OVER (PARTITION BY ym ORDER BY ts) AS rn,
    toUInt32(ts) - rn * 60 AS grp
  FROM miss
)
SELECT
  ym,
  min(ts) AS outage_start,
  max(ts) AS outage_end,
  count() AS minutes_all_top_missing
FROM seq
GROUP BY ym, grp
HAVING minutes_all_top_missing >= ${LONG_GAP_MIN}
ORDER BY minutes_all_top_missing DESC
SQL

if [[ "${CALENDAR_CHECK}" == "1" ]]; then
  runq_check "WARN" "3) calendar gaps vs full month" "${OUT_DIR}/calendar_gaps.csv" <<SQL
  WITH base AS (
    SELECT symbol,
           toYYYYMM(event_time) AS ym,
           any(toStartOfMonth(event_time)) AS m_start,
           addMonths(any(toStartOfMonth(event_time)), 1) AS m_end,
           uniqExact(event_time) AS uniq_rows
    FROM ${TABLE}
    WHERE event_time >= toDateTime('${START_TS}','UTC')
      AND event_time <  toDateTime('${END_TS}','UTC')
    GROUP BY symbol, ym
  )
  SELECT symbol, ym,
         dateDiff('minute', m_start, m_end) AS month_minutes,
         uniq_rows,
         dateDiff('minute', m_start, m_end) - uniq_rows AS calendar_gap
  FROM base
  WHERE (dateDiff('minute', m_start, m_end) - uniq_rows) > 0
  ORDER BY ym, symbol
SQL
fi

# 4.1) 非整分时间戳（应全部对齐到分钟）
runq_check "ERROR" "4.1) misaligned timestamps" "${OUT_DIR}/misaligned_timestamps.csv" <<SQL
SELECT symbol, toYYYYMM(event_time) AS ym, count() AS misaligned_rows
FROM ${TABLE}
WHERE event_time >= toDateTime('${START_TS}','UTC')
  AND event_time <  toDateTime('${END_TS}','UTC')
  AND (toUnixTimestamp(event_time) % 60) != 0
GROUP BY symbol, ym
HAVING misaligned_rows > 0
ORDER BY ym, symbol
SQL

# 4.2) 非法价格/成交量（<0）
runq_check "ERROR" "4.2) negative price/volume" "${OUT_DIR}/negative_values.csv" <<SQL
SELECT symbol, toYYYYMM(event_time) AS ym,
       countIf(open  < 0) AS bad_open,
       countIf(high  < 0) AS bad_high,
       countIf(low   < 0) AS bad_low,
       countIf(close < 0) AS bad_close,
       countIf(volume< 0) AS bad_vol
FROM ${TABLE}
WHERE event_time >= toDateTime('${START_TS}','UTC')
  AND event_time <  toDateTime('${END_TS}','UTC')
GROUP BY symbol, ym
HAVING (bad_open + bad_high + bad_low + bad_close + bad_vol) > 0
ORDER BY ym, symbol
SQL

echo "[ $(date -u +%F' '%T) ] Generating summary …"
issues=0
summary_if_nonempty() {
  local f="$1"
  if [[ -s "$f" ]]; then
    echo " -> $(basename "$f"): $(wc -l < "$f") rows"
    issues=$((issues+1))
  fi
}
if [[ "${QUIET_IF_OK}" != "1" ]]; then
  echo "=== REPORTS (only non-empty) ==="
fi
summary_if_nonempty "${OUT_DIR}/dup_rows.csv"
summary_if_nonempty "${OUT_DIR}/dup_samples.csv"
summary_if_nonempty "${OUT_DIR}/gap_runs_long.csv"
summary_if_nonempty "${OUT_DIR}/system_outage.csv"
summary_if_nonempty "${OUT_DIR}/misaligned_timestamps.csv"
summary_if_nonempty "${OUT_DIR}/negative_values.csv"
if [[ "${CALENDAR_CHECK}" == "1" ]]; then
  summary_if_nonempty "${OUT_DIR}/calendar_gaps.csv"
fi

if (( issues == 0 )); then
  # All clear
  if [[ "${QUIET_IF_OK}" != "1" ]]; then
    echo "All checks OK."
    echo "Log saved to: $LOG_FILE"
  fi
else
  # Problems found
  echo "Issues found in ${issues} report(s)."
  echo "Log saved to: $LOG_FILE"
fi