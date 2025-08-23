#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project
mkdir -p sql
cat > sql/ddl_clickhouse.sql <<'EOF'
CREATE DATABASE IF NOT EXISTS market_data;

-- SPOT raw 1m
CREATE TABLE IF NOT EXISTS market_data.ohlcv_1m
(
  event_time  DateTime('UTC'),
  symbol      LowCardinality(String),
  open  Float64,
  high  Float64,
  low   Float64,
  close Float64,
  volume Float64
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (event_time, symbol)
SETTINGS storage_policy = 'remote_first';

ALTER TABLE market_data.ohlcv_1m ADD PROJECTION IF NOT EXISTS by_symbol
(
  SELECT event_time, symbol, open, high, low, close, volume
  ORDER BY (symbol, event_time)
);

-- 15m
DROP VIEW IF EXISTS market_data.v_ohlcv_15m; 
DROP VIEW IF EXISTS market_data.mv_1m_to_15m; 
CREATE TABLE IF NOT EXISTS market_data.ohlcv_15m_aggr
(
  bar_15m DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_15m)
ORDER BY (bar_15m, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_1m_to_15m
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

CREATE OR REPLACE VIEW market_data.v_ohlcv_15m AS
SELECT bar_15m AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.ohlcv_15m_aggr
GROUP BY bar_15m, symbol
ORDER BY event_time, symbol;

-- 1h
DROP VIEW IF EXISTS market_data.v_ohlcv_1h; 
DROP VIEW IF EXISTS market_data.mv_1m_to_1h; 
CREATE TABLE IF NOT EXISTS market_data.ohlcv_1h_aggr
(
  bar_1h DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_1h)
ORDER BY (bar_1h, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_1m_to_1h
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

CREATE OR REPLACE VIEW market_data.v_ohlcv_1h AS
SELECT bar_1h AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.ohlcv_1h_aggr
GROUP BY bar_1h, symbol
ORDER BY event_time, symbol;

-- 4h
DROP VIEW IF EXISTS market_data.v_ohlcv_4h; 
DROP VIEW IF EXISTS market_data.mv_1m_to_4h; 
CREATE TABLE IF NOT EXISTS market_data.ohlcv_4h_aggr
(
  bar_4h DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_4h)
ORDER BY (bar_4h, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_1m_to_4h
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

CREATE OR REPLACE VIEW market_data.v_ohlcv_4h AS
SELECT bar_4h AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.ohlcv_4h_aggr
GROUP BY bar_4h, symbol
ORDER BY event_time, symbol;

-- 1d
DROP VIEW IF EXISTS market_data.v_ohlcv_1d; 
DROP VIEW IF EXISTS market_data.mv_1m_to_1d; 
CREATE TABLE IF NOT EXISTS market_data.ohlcv_1d_aggr
(
  day Date, symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (day, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_1m_to_1d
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

CREATE OR REPLACE VIEW market_data.v_ohlcv_1d AS
SELECT day AS event_date, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.ohlcv_1d_aggr
GROUP BY day, symbol
ORDER BY event_date, symbol;

-- FUT (UM) raw 1m
CREATE TABLE IF NOT EXISTS market_data.fut_ohlcv_1m
(
  event_time  DateTime('UTC'),
  symbol      LowCardinality(String),
  open  Float64,
  high  Float64,
  low   Float64,
  close Float64,
  volume Float64
) ENGINE=MergeTree
PARTITION BY toYYYYMM(event_time)
ORDER BY (event_time, symbol)
SETTINGS storage_policy='remote_first';

ALTER TABLE market_data.fut_ohlcv_1m ADD PROJECTION IF NOT EXISTS by_symbol
(
  SELECT event_time, symbol, open, high, low, close, volume
  ORDER BY (symbol, event_time)
);

-- FUT 15m
DROP VIEW IF EXISTS market_data.v_fut_ohlcv_15m; 
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_15m; 
CREATE TABLE IF NOT EXISTS market_data.fut_ohlcv_15m_aggr
(
  bar_15m DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_15m)
ORDER BY (bar_15m, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_fut_1m_to_15m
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

CREATE OR REPLACE VIEW market_data.v_fut_ohlcv_15m AS
SELECT bar_15m AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.fut_ohlcv_15m_aggr
GROUP BY bar_15m, symbol
ORDER BY event_time, symbol;

-- FUT 1h
DROP VIEW IF EXISTS market_data.v_fut_ohlcv_1h; 
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_1h; 
CREATE TABLE IF NOT EXISTS market_data.fut_ohlcv_1h_aggr
(
  bar_1h DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_1h)
ORDER BY (bar_1h, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_fut_1m_to_1h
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

CREATE OR REPLACE VIEW market_data.v_fut_ohlcv_1h AS
SELECT bar_1h AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.fut_ohlcv_1h_aggr
GROUP BY bar_1h, symbol
ORDER BY event_time, symbol;

-- FUT 4h
DROP VIEW IF EXISTS market_data.v_fut_ohlcv_4h; 
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_4h; 
CREATE TABLE IF NOT EXISTS market_data.fut_ohlcv_4h_aggr
(
  bar_4h DateTime('UTC'), symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(bar_4h)
ORDER BY (bar_4h, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_fut_1m_to_4h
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

CREATE OR REPLACE VIEW market_data.v_fut_ohlcv_4h AS
SELECT bar_4h AS event_time, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.fut_ohlcv_4h_aggr
GROUP BY bar_4h, symbol
ORDER BY event_time, symbol;

-- FUT 1d
DROP VIEW IF EXISTS market_data.v_fut_ohlcv_1d; 
DROP VIEW IF EXISTS market_data.mv_fut_1m_to_1d; 
CREATE TABLE IF NOT EXISTS market_data.fut_ohlcv_1d_aggr
(
  day Date, symbol LowCardinality(String),
  open_state  AggregateFunction(argMin, Float64, DateTime('UTC')),
  close_state AggregateFunction(argMax, Float64, DateTime('UTC')),
  high_state  AggregateFunction(max, Float64),
  low_state   AggregateFunction(min, Float64),
  vol_state   AggregateFunction(sum, Float64)
) ENGINE=AggregatingMergeTree
PARTITION BY toYYYYMM(day)
ORDER BY (day, symbol)
SETTINGS storage_policy='remote_first';

CREATE MATERIALIZED VIEW IF NOT EXISTS market_data.mv_fut_1m_to_1d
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

CREATE OR REPLACE VIEW market_data.v_fut_ohlcv_1d AS
SELECT day AS event_date, symbol,
       argMinMerge(open_state)  AS open,
       argMaxMerge(close_state) AS close,
       maxMerge(high_state)     AS high,
       minMerge(low_state)      AS low,
       sumMerge(vol_state)      AS volume
FROM market_data.fut_ohlcv_1d_aggr
GROUP BY day, symbol
ORDER BY event_date, symbol;

-- ETL checkpoint
CREATE TABLE IF NOT EXISTS market_data.etl_progress
(
  source String,
  channel String,
  symbol LowCardinality(String),
  checkpoint DateTime('UTC'),
  updated_at DateTime('UTC') DEFAULT now('UTC')
) ENGINE=ReplacingMergeTree
ORDER BY (source, channel, symbol);

CREATE OR REPLACE VIEW market_data.v_etl_progress AS
SELECT * FROM market_data.etl_progress ORDER BY source, channel, symbol;
EOF
echo "DDL overwritten."
