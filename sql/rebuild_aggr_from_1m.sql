-- === 0) 暂停增量：先 DETACH 所有相关 MV（存在才操作，避免报错） ===
DETACH TABLE IF EXISTS market_data.mv_1m_to_15m;
DETACH TABLE IF EXISTS market_data.mv_1m_to_1h;
DETACH TABLE IF EXISTS market_data.mv_1m_to_4h;
DETACH TABLE IF EXISTS market_data.mv_1m_to_1d;

DETACH TABLE IF EXISTS market_data.mv_fut_1m_to_15m;
DETACH TABLE IF EXISTS market_data.mv_fut_1m_to_1h;
DETACH TABLE IF EXISTS market_data.mv_fut_1m_to_4h;
DETACH TABLE IF EXISTS market_data.mv_fut_1m_to_1d;

-- === 1) 清空中间态聚合表（现货 + 合约） ===
TRUNCATE TABLE IF EXISTS market_data.ohlcv_15m_aggr;
TRUNCATE TABLE IF EXISTS market_data.ohlcv_1h_aggr;
TRUNCATE TABLE IF EXISTS market_data.ohlcv_4h_aggr;
TRUNCATE TABLE IF EXISTS market_data.ohlcv_1d_aggr;

TRUNCATE TABLE IF EXISTS market_data.fut_ohlcv_15m_aggr;
TRUNCATE TABLE IF EXISTS market_data.fut_ohlcv_1h_aggr;
TRUNCATE TABLE IF EXISTS market_data.fut_ohlcv_4h_aggr;
TRUNCATE TABLE IF EXISTS market_data.fut_ohlcv_1d_aggr;

-- === 2) 现货：从 1m 全量回填 15m/1h/4h/1d 的 State（注意别名要与表结构一致） ===
INSERT INTO market_data.ohlcv_15m_aggr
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

INSERT INTO market_data.ohlcv_1h_aggr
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

INSERT INTO market_data.ohlcv_4h_aggr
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

INSERT INTO market_data.ohlcv_1d_aggr
SELECT
  toStartOfInterval(event_time, INTERVAL 1 DAY) AS bar_1d,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.ohlcv_1m
GROUP BY bar_1d, symbol;

-- === 3) 合约（UM 永续）：同样从 1m 回填 15m/1h/4h/1d ===
INSERT INTO market_data.fut_ohlcv_15m_aggr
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

INSERT INTO market_data.fut_ohlcv_1h_aggr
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

INSERT INTO market_data.fut_ohlcv_4h_aggr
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

INSERT INTO market_data.fut_ohlcv_1d_aggr
SELECT
  toStartOfInterval(event_time, INTERVAL 1 DAY) AS bar_1d,
  symbol,
  argMinState(open,  event_time) AS open_state,
  argMaxState(close, event_time) AS close_state,
  maxState(high)                 AS high_state,
  minState(low)                  AS low_state,
  sumState(volume)               AS vol_state
FROM market_data.fut_ohlcv_1m
GROUP BY bar_1d, symbol;

-- === 4) 重新挂回 MV（恢复增量） ===
ATTACH TABLE IF EXISTS market_data.mv_1m_to_15m;
ATTACH TABLE IF EXISTS market_data.mv_1m_to_1h;
ATTACH TABLE IF EXISTS market_data.mv_1m_to_4h;
ATTACH TABLE IF EXISTS market_data.mv_1m_to_1d;

ATTACH TABLE IF EXISTS market_data.mv_fut_1m_to_15m;
ATTACH TABLE IF EXISTS market_data.mv_fut_1m_to_1h;
ATTACH TABLE IF EXISTS market_data.mv_fut_1m_to_4h;
ATTACH TABLE IF EXISTS market_data.mv_fut_1m_to_1d;

-- === 5) （可选）触发一次后台合并，非必须 ===
OPTIMIZE TABLE market_data.ohlcv_15m_aggr FINAL;
OPTIMIZE TABLE market_data.ohlcv_1h_aggr  FINAL;
OPTIMIZE TABLE market_data.ohlcv_4h_aggr  FINAL;
OPTIMIZE TABLE market_data.ohlcv_1d_aggr  FINAL;

OPTIMIZE TABLE market_data.fut_ohlcv_15m_aggr FINAL;
OPTIMIZE TABLE market_data.fut_ohlcv_1h_aggr  FINAL;
OPTIMIZE TABLE market_data.fut_ohlcv_4h_aggr  FINAL;
OPTIMIZE TABLE market_data.fut_ohlcv_1d_aggr  FINAL;