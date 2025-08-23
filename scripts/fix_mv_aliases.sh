#!/usr/bin/env bash
set -euo pipefail

python - <<'PY'
from quant_project.db import CH

sql = r"""
-- SPOT 15m
DROP VIEW IF EXISTS market_data.mv_1m_to_15m;
CREATE MATERIALIZED VIEW market_data.mv_1m_to_15m
TO market_data.ohlcv_15m_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 15 MINUTE) AS bar_15m,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.ohlcv_1m
GROUP BY bar_15m, symbol;

-- SPOT 1h
DROP VIEW IF EXISTS market_data.mv_1m_to_1h;
CREATE MATERIALIZED VIEW market_data.mv_1m_to_1h
TO market_data.ohlcv_1h_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 1 HOUR) AS bar_1h,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.ohlcv_1m
GROUP BY bar_1h, symbol;

-- SPOT 4h
DROP VIEW IF EXISTS market_data.mv_1m_to_4h;
CREATE MATERIALIZED VIEW market_data.mv_1m_to_4h
TO market_data.ohlcv_4h_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 4 HOUR) AS bar_4h,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.ohlcv_1m
GROUP BY bar_4h, symbol;

-- SPOT 1d
DROP VIEW IF EXISTS market_data.mv_1m_to_1d;
CREATE MATERIALIZED VIEW market_data.mv_1m_to_1d
TO market_data.ohlcv_1d_aggr AS
SELECT
  toDate(toStartOfDay(event_time)) AS day,
  symbol,
  argMinState(open,  event_time)   AS open_state,
  argMaxState(close, event_time)   AS close_state,
  maxState(high)                   AS high_state,
  minState(low)                    AS low_state,
  sumState(volume)                 AS vol_state
FROM market_data.ohlcv_1m
GROUP BY day, symbol;

-- FUT UM 15m
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_15m;
CREATE MATERIALIZED VIEW market_data.mv_fut_1m_to_15m
TO market_data.fut_ohlcv_15m_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 15 MINUTE) AS bar_15m,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.fut_ohlcv_1m
GROUP BY bar_15m, symbol;

-- FUT UM 1h
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_1h;
CREATE MATERIALIZED VIEW market_data.mv_fut_1m_to_1h
TO market_data.fut_ohlcv_1h_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 1 HOUR) AS bar_1h,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.fut_ohlcv_1m
GROUP BY bar_1h, symbol;

-- FUT UM 4h
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_4h;
CREATE MATERIALIZED VIEW market_data.mv_fut_1m_to_4h
TO market_data.fut_ohlcv_4h_aggr AS
SELECT
  toStartOfInterval(event_time, INTERVAL 4 HOUR) AS bar_4h,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.fut_ohlcv_1m
GROUP BY bar_4h, symbol;

-- FUT UM 1d
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_1d;
CREATE MATERIALIZED VIEW market_data.mv_fut_1m_to_1d
TO market_data.fut_ohlcv_1d_aggr AS
SELECT
  toDate(toStartOfDay(event_time)) AS day,
  symbol,
  argMinState(open,  event_time)   AS open_state,
  argMaxState(close, event_time)   AS close_state,
  maxState(high)                   AS high_state,
  minState(low)                    AS low_state,
  sumState(volume)                 AS vol_state
FROM market_data.fut_ohlcv_1m
GROUP BY day, symbol;
"""

# 简单“按分号”切句器（避免 HTTP 多语句限制）
stmts, buf, in_s, in_d = [], [], False, False
for ch in sql:
    if ch == "'" and not in_d:
        in_s = not in_s; buf.append(ch); continue
    if ch == '"' and not in_s:
        in_d = not in_d; buf.append(ch); continue
    if ch == ';' and not in_s and not in_d:
        s = ''.join(buf).strip()
        if s: stmts.append(s)
        buf = []
    else:
        buf.append(ch)
tail = ''.join(buf).strip()
if tail: stmts.append(tail)

ch = CH()
for i, s in enumerate(stmts, 1):
    ch.execute(s)
print(f"Fixed MVs. Executed {len(stmts)} statements.")
PY
