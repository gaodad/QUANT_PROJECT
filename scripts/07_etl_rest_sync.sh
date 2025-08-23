#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

cat > src/quant_project/etl/ingest_binance_rest.py <<'EOF'
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import time
from typing import Iterable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from ..config import settings
from ..db import CH
from .progress import get_checkpoint, upsert_checkpoint
from .binance_sources import spot_symbol_store, fut_um_symbol_store
from .ingest_binance_dump import _delete_aggr_ranges

SPOT_BASE = "https://data-api.binance.vision"
FUT_UM_BASE = "https://fapi.binance.com"

@retry(
    reraise=True,
    stop=stop_after_attempt(settings.http_max_retries),
    wait=wait_exponential(multiplier=settings.http_backoff_seconds),
    retry=retry_if_exception_type(httpx.HTTPError),
)
def _get(client: httpx.Client, url: str, params: dict) -> list:
    r = client.get(url, params=params, timeout=settings.http_timeout_seconds)
    r.raise_for_status()
    return r.json()

def _insert_rows(ch: CH, table: str, rows: list[tuple]):
    if rows:
        ch.insert_rows(table, ["event_time","symbol","open","high","low","close","volume"], rows)

def _iter_klines(client: httpx.Client, base: str, path: str, symbol: str, start_ms: int, end_ms: int):
    limit = 1000
    cur = start_ms
    while cur < end_ms:
        params = {"symbol": symbol, "interval": "1m", "limit": limit, "startTime": cur, "endTime": end_ms}
        data = _get(client, base + path, params)
        if not data:
            break
        yield data
        last_open = int(data[-1][0])
        cur = last_open + 60_000
        time.sleep(0.2)

def _to_rows(symbol_store: str, data_pages: Iterable[list[list]]):
    rows = []
    for page in data_pages:
        for k in page:
            ts = datetime.fromtimestamp(k[0] / 1000, tz=timezone.utc)
            rows.append((ts, symbol_store, float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])))
    return rows

def sync_rest(spot: bool, symbols: list[str], days: int):
    ch = CH()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)

    with httpx.Client() as client:
        for sym in symbols:
            if spot:
                channel = "spot_klines_1m"
                store_sym = spot_symbol_store(sym)
                base, path, table = SPOT_BASE, "/api/v3/klines", "market_data.ohlcv_1m"
            else:
                channel = "fut_um_klines_1m"
                store_sym = fut_um_symbol_store(sym)
                base, path, table = FUT_UM_BASE, "/fapi/v1/klines", "market_data.fut_ohlcv_1m"

            cp = get_checkpoint(ch, "binance", channel, store_sym) or start
            ch.execute(
                f"ALTER TABLE {table} DELETE WHERE symbol=%(s)s AND event_time >= %(st)s AND event_time < %(en)s",
                {"s": store_sym, "st": cp, "en": end},
            )
            _delete_aggr_ranges(ch, store_sym, cp, end, fut=not spot)
            ch.wait_mutations()

            pages = _iter_klines(client, base, path, sym, int(cp.timestamp() * 1000), int(end.timestamp() * 1000))
            rows = _to_rows(store_sym, pages)
            _insert_rows(ch, table, rows)
            if rows:
                upsert_checkpoint(ch, "binance", channel, store_sym, end)
EOF

echo "REST sync ETL written."
