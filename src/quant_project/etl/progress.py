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
