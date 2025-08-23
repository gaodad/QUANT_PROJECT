#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"
mkdir -p src/quant_project/etl
: > src/quant_project/etl/__init__.py

cat > src/quant_project/etl/binance_sources.py <<'EOF'
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from dateutil.relativedelta import relativedelta

BINANCE_DUMP_BASE = "https://data.binance.vision"

@dataclass(frozen=True)
class DumpJob:
    url: str
    start: datetime
    end: datetime
    symbol_raw: str
    channel: str  # 'spot_klines_1m' | 'fut_um_klines_1m'

def month_range(start: datetime, end: datetime):
    cur = datetime(start.year, start.month, 1, tzinfo=timezone.utc)
    endm = datetime(end.year, end.month, 1, tzinfo=timezone.utc)
    while cur <= endm:
        yield cur
        cur = cur + relativedelta(months=1)

def klines_dump_jobs_spot(symbol: str, start: datetime, end: datetime) -> list[DumpJob]:
    jobs = []
    for m in month_range(start, end):
        ym = f"{m:%Y-%m}"
        path = f"/data/spot/monthly/klines/{symbol}/1m/{symbol}-1m-{ym}.zip"
        url = BINANCE_DUMP_BASE + path
        m_start = datetime(m.year, m.month, 1, tzinfo=timezone.utc)
        m_end = (m_start + relativedelta(months=1))
        jobs.append(DumpJob(url, m_start, m_end, symbol, "spot_klines_1m"))
    return jobs

def klines_dump_jobs_fut_um(symbol: str, start: datetime, end: datetime) -> list[DumpJob]:
    jobs = []
    for m in month_range(start, end):
        ym = f"{m:%Y-%m}"
        path = f"/data/futures/um/monthly/klines/{symbol}/1m/{symbol}-1m-{ym}.zip"
        url = BINANCE_DUMP_BASE + path
        m_start = datetime(m.year, m.month, 1, tzinfo=timezone.utc)
        m_end = (m_start + relativedelta(months=1))
        jobs.append(DumpJob(url, m_start, m_end, symbol, "fut_um_klines_1m"))
    return jobs

def spot_symbol_store(symbol_raw: str) -> str:
    base = symbol_raw[:-4]
    quote = symbol_raw[-4:]
    if quote in {"USDT", "USDC", "FDUSD", "BUSD"}:
        return f"{base}-{quote}"
    return f"{symbol_raw[:-3]}-{symbol_raw[-3:]}"

def fut_um_symbol_store(symbol_raw: str) -> str:
    s = spot_symbol_store(symbol_raw)
    return f"BINANCE:{s}-PERP"
EOF

cat > src/quant_project/etl/progress.py <<'EOF'
from __future__ import annotations
from datetime import datetime, timezone
from ..db import CH

TABLE = "etl_progress"

def get_checkpoint(ch: CH, source: str, channel: str, symbol: str):
    sql = ("SELECT checkpoint FROM market_data.etl_progress WHERE source=%(s)s AND channel=%(c)s AND symbol=%(sym)s ORDER BY updated_at DESC LIMIT 1")
    rs = ch.query(sql, {"s": source, "c": channel, "sym": symbol}).result_rows
    return rs[0][0] if rs else None

def upsert_checkpoint(ch: CH, source: str, channel: str, symbol: str, ts: datetime):
    ch.insert_rows(
        table="market_data.etl_progress",
        columns=["source", "channel", "symbol", "checkpoint", "updated_at"],
        rows=[(source, channel, symbol, ts, datetime.now(timezone.utc))],
    )
EOF

echo "ETL sources & progress written."
