#!/usr/bin/env bash
# scripts/14_refill_symbol_month_csv.sh
# 用法：SYMBOL=BTCUSDT YM=2025-01 bash scripts/14_refill_symbol_month_csv.sh
# 也可显式指定表/频道：TABLE=market_data.ohlcv_1m CHANNEL=spot bash ...
set -Eeuo pipefail

# ---- load env (optional) ----
ENV_FILE="$(dirname "$0")/../.env"
[[ -f "$ENV_FILE" ]] && set -a && source "$ENV_FILE" && set +a

# ---- ClickHouse connection (native client @9000) ----
CH_HOST="${CH_HOST:-localhost}"
CH_TCP_PORT="${CH_TCP_PORT:-9000}"
CH_USER="${CH_USER:-default}"
CH_PASSWORD="${CH_PASSWORD:-gaoyang11235sd}"

# ---- Args ----
SYM="${SYMBOL:?SYMBOL=BTCUSDT}"
YM="${YM:?YM=YYYY-MM}"
CHANNEL="${CHANNEL:-spot}"  # spot | futures-um
TABLE="${TABLE:-market_data.ohlcv_1m}" # 现货 1m 表；合约用 market_data.fut_ohlcv_1m

# 依赖检查
command -v curl >/dev/null || { echo "need curl"; exit 1; }
command -v unzip >/dev/null || { echo "need unzip"; exit 1; }
command -v clickhouse-client >/dev/null || { echo "need clickhouse-client"; exit 1; }

# 映射存储用符号：BTCUSDT -> BTC-USDT（USDT/USDC/FDUSD/BUSD）
store_sym() {
  local s="$1"; local quotes=(USDT USDC FDUSD BUSD)
  for q in "${quotes[@]}"; do
    if [[ "$s" == *"$q" ]]; then
      local b="${s%$q}"; echo "${b}-${q}"; return 0
    fi
  done
  echo "$s"
}
STORE="$(store_sym "$SYM")"

Y="${YM%%-*}"; M="${YM##*-}"

# 构造 URL
if [[ "$CHANNEL" == "spot" ]]; then
  BASE="https://data.binance.vision/data/spot/monthly/klines"
  TABLE="${TABLE:-market_data.ohlcv_1m}"
else
  BASE="https://data.binance.vision/data/futures/um/monthly/klines"
  TABLE="${TABLE:-market_data.fut_ohlcv_1m}"
fi
URL="${BASE}/${SYM}/1m/${SYM}-1m-${Y}-${M}.zip"

echo "[INGEST] ${SYM} ${YM} -> ${TABLE} (store='${STORE}')"
# 先探测是否存在（200 才继续）
if ! curl -sI "$URL" | grep -q " 200 "; then
  echo "  - SKIP: ${URL} not found (HTTP != 200)"
  exit 0
fi

# 通过 input() + FORMAT CSV 解析 Binance CSV 并投影 6 列直入表（UTC 时间）
# 官方例子：INSERT ... FORMAT CSV / 客户端可从 stdin 喂数据  [oai_citation:3‡clickhouse-sqlalchemy.readthedocs.io](https://clickhouse-sqlalchemy.readthedocs.io/en/latest/features.html?utm_source=chatgpt.com) [oai_citation:4‡GitHub](https://github.com/Altinity/clickhouse-backup/issues/756?utm_source=chatgpt.com)
Q="
INSERT INTO ${TABLE}
SELECT
  toDateTime(intDiv(open_time, 1000), 'UTC') AS event_time,
  '${STORE}' AS symbol,
  open, high, low, close, volume
FROM input(
  'open_time UInt64, open Float64, high Float64, low Float64, close Float64, volume Float64,
   close_time UInt64, qav Float64, trades UInt32, tbav Float64, tqav Float64, ign Float64'
)
FORMAT CSV
"

# 拉流 -> 解压到管道 -> ClickHouse INSERT
curl -sL "$URL" \
| unzip -p - \
| clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" \
    -u "$CH_USER" --password "$CH_PASSWORD" \
    --query "$Q" \
    --send_logs_level=warning \
    --max_threads=8 \
    --async_insert=1 --wait_for_async_insert=1 \
    --input_format_parallel_parsing=1

echo "  - DONE ${SYM} ${YM}"