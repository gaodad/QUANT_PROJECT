#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

cat > src/quant_project/etl/ingest_binance_dump.py <<'EOF'
from __future__ import annotations
import io, zipfile, csv
from datetime import datetime, timezone
from typing import Iterable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from tqdm import tqdm

from ..config import settings
from ..db import CH
from .progress import get_checkpoint, upsert_checkpoint
from .binance_sources import (
    klines_dump_jobs_spot,
    klines_dump_jobs_fut_um,
    spot_symbol_store,
    fut_um_symbol_store,
    DumpJob,
)

def _delete_range(ch: CH, table: str, symbol: str, start: datetime, end: datetime):
    ch.execute(
        f"ALTER TABLE {table} DELETE WHERE symbol=%(s)s AND event_time >= %(st)s AND event_time < %(en)s",
        {"s": symbol, "st": start, "en": end},
    )

def _delete_aggr_ranges(ch: CH, symbol: str, start: datetime, end: datetime, fut: bool):
    ch.execute(
        ("ALTER TABLE market_data.{tbl} DELETE WHERE symbol=%(s)s AND {col} >= %(st)s AND {col} < %(en)s").format(
            tbl="fut_ohlcv_15m_aggr" if fut else "ohlcv_15m_aggr", col="bar_15m"),
        {"s": symbol, "st": start, "en": end},
    )
    ch.execute(
        ("ALTER TABLE market_data.{tbl} DELETE WHERE symbol=%(s)s AND {col} >= %(st)s AND {col} < %(en)s").format(
            tbl="fut_ohlcv_1h_aggr" if fut else "ohlcv_1h_aggr", col="bar_1h"),
        {"s": symbol, "st": start, "en": end},
    )
    ch.execute(
        ("ALTER TABLE market_data.{tbl} DELETE WHERE symbol=%(s)s AND {col} >= %(st)s AND {col} < %(en)s").format(
            tbl="fut_ohlcv_4h_aggr" if fut else "ohlcv_4h_aggr", col="bar_4h"),
        {"s": symbol, "st": start, "en": end},
    )
    ch.execute(
        ("ALTER TABLE market_data.{tbl} DELETE WHERE symbol=%(s)s AND {col} >= toDate(%(st)s) AND {col} <= toDate(%(en)s)").format(
            tbl="fut_ohlcv_1d_aggr" if fut else "ohlcv_1d_aggr", col="day"),
        {"s": symbol, "st": start, "en": end},
    )

@retry(
    reraise=True,
    stop=stop_after_attempt(settings.http_max_retries),
    wait=wait_exponential(multiplier=settings.http_backoff_seconds),
    retry=retry_if_exception_type((httpx.HTTPError, zipfile.BadZipFile)),
)
async def _download_zip(client: httpx.AsyncClient, url: str) -> bytes:
    resp = await client.get(url, timeout=settings.http_timeout_seconds)
    resp.raise_for_status()
    return resp.content

def _rows_from_csv(symbol_store: str, csv_iter: Iterable[list[str]]):
    for row in csv_iter:
        open_ts_ms = int(float(row[0]))
        event_time = datetime.fromtimestamp(open_ts_ms / 1000, tz=timezone.utc)
        open_, high_, low_, close_, vol = map(float, row[1:6])
        yield (event_time, symbol_store, open_, high_, low_, close_, vol)

async def run_backfill(spot: bool, symbols: list[str], start: datetime, end: datetime):
    ch = CH()
    jobs: list[DumpJob] = []
    for sym in symbols:
        jobs.extend(klines_dump_jobs_spot(sym, start, end) if spot else klines_dump_jobs_fut_um(sym, start, end))

    async with httpx.AsyncClient() as client:
        for job in tqdm(jobs, desc="download+ingest"):
            symbol_store = spot_symbol_store(job.symbol_raw) if spot else fut_um_symbol_store(job.symbol_raw)
            cp = get_checkpoint(CH(), "binance", job.channel, symbol_store)
            if cp and cp >= job.end:
                continue
            try:
                data = await _download_zip(client, job.url)
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    continue
                raise

            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                csv_name = [n for n in zf.namelist() if n.endswith(".csv")][0]
                with zf.open(csv_name) as fh:
                    text = io.TextIOWrapper(fh, encoding="utf-8")
                    reader = csv.reader(text)
                    batch = []
                    total_inserted = 0

                    _delete_range(
                        ch,
                        "market_data.fut_ohlcv_1m" if not spot else "market_data.ohlcv_1m",
                        symbol_store,
                        job.start,
                        job.end,
                    )
                    _delete_aggr_ranges(ch, symbol_store, job.start, job.end, fut=not spot)
                    ch.wait_mutations()

                    for row in reader:
                        batch.extend(_rows_from_csv(symbol_store, [row]))
                        if len(batch) >= 100_000:
                            ch.insert_rows(
                                "market_data.fut_ohlcv_1m" if not spot else "market_data.ohlcv_1m",
                                ["event_time","symbol","open","high","low","close","volume"],
                                batch,
                            )
                            total_inserted += len(batch)
                            batch.clear()
                    if batch:
                        ch.insert_rows(
                            "market_data.fut_ohlcv_1m" if not spot else "market_data.ohlcv_1m",
                            ["event_time","symbol","open","high","low","close","volume"],
                            batch,
                        )
                        total_inserted += len(batch)

                    if total_inserted:
                        upsert_checkpoint(CH(), "binance", job.channel, symbol_store, job.end)
EOF

echo "Dump backfill ETL written."
