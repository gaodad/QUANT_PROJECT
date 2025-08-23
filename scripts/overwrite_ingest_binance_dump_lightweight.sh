# /home/gaoda/quant_project/scripts/overwrite_ingest_binance_dump_lightweight.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

cat > src/quant_project/etl/ingest_binance_dump.py <<'PY'
from __future__ import annotations
import asyncio, csv, io, zipfile
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Iterable, List, Tuple
import httpx
from quant_project.db import CH

# 报价币白名单（用于规范 symbol 形态 'BASE-QUOTE'）
STABLES = ("USDT","FDUSD","USDC","BUSD")

def _to_store_symbol(sym: str) -> str:
    s = sym.upper().replace("_", "")
    for q in STABLES:
        if s.endswith(q):
            base = s[:-len(q)]
            return f"{base}-{q}"
    return s  # 回退

# --- 统一处理毫秒/微秒 ---
def _sec_from_any_epoch(ts_raw) -> float:
    """
    Binance public data (CSV):
      - Spot: 2025-01 起为微秒(us)，之前为毫秒(ms)
      - Futures: 仍是毫秒(ms)
    自动按数量级判断：>=1e14 视为微秒，否则视为毫秒。
    """
    ts = int(float(ts_raw))
    return ts / (1_000_000 if ts >= 10**14 else 1_000)

def _rows_from_csv(symbol_store: str, csv_iter: Iterable[list[str]]):
    # CSV 列: open_time, open, high, low, close, volume, close_time, quote_av, trades, taker_base, taker_quote, ignore
    for row in csv_iter:
        event_time = datetime.fromtimestamp(_sec_from_any_epoch(row[0]), tz=timezone.utc)
        open_, high_, low_, close_, vol = map(float, row[1:6])
        yield (event_time, symbol_store, open_, high_, low_, close_, vol)

@dataclass
class DumpJob:
    url: str
    start: datetime
    end: datetime
    symbol_raw: str
    channel: str  # 'spot_klines_1m' / 'fut_um_klines_1m'

async def _download_zip(client: httpx.AsyncClient, url: str) -> bytes:
    r = await client.get(url, timeout=60)
    r.raise_for_status()
    return r.content

# ---------- 轻量删除：先删再写（幂等），不触发重型 mutation ----------
def _delete_raw_range(ch: CH, symbol_store: str, start: datetime, end: datetime, spot: bool):
    table = "market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m"
    ch.execute(
        f"DELETE FROM {table} WHERE symbol=%(s)s AND event_time >= %(a)s AND event_time < %(b)s "
        "SETTINGS lightweight_deletes_sync=1",
        {"s": symbol_store, "a": start, "b": end},
    )

def _delete_aggr_ranges(ch: CH, symbol_store: str, start: datetime, end: datetime, spot: bool):
    if spot:
        m15_tbl, h1_tbl, h4_tbl, d1_tbl = (
            "market_data.ohlcv_15m_aggr",
            "market_data.ohlcv_1h_aggr",
            "market_data.ohlcv_4h_aggr",
            "market_data.ohlcv_1d_aggr",
        )
    else:
        m15_tbl, h1_tbl, h4_tbl, d1_tbl = (
            "market_data.fut_ohlcv_15m_aggr",
            "market_data.fut_ohlcv_1h_aggr",
            "market_data.fut_ohlcv_4h_aggr",
            "market_data.fut_ohlcv_1d_aggr",
        )
    # 15m/1h/4h 为 DateTime 列，1d 为 Date 列
    q = [
        (f"DELETE FROM {m15_tbl} WHERE symbol=%(s)s AND bar_15m >= %(a)s AND bar_15m < %(b)s SETTINGS lightweight_deletes_sync=1", {}),
        (f"DELETE FROM {h1_tbl}  WHERE symbol=%(s)s AND bar_1h  >= %(a)s AND bar_1h  < %(b)s SETTINGS lightweight_deletes_sync=1", {}),
        (f"DELETE FROM {h4_tbl}  WHERE symbol=%(s)s AND bar_4h  >= %(a)s AND bar_4h  < %(b)s SETTINGS lightweight_deletes_sync=1", {}),
        (f"DELETE FROM {d1_tbl}  WHERE symbol=%(s)s AND day     >= toDate(%(a)s) AND day < toDate(%(b)s) SETTINGS lightweight_deletes_sync=1", {}),
    ]
    for sql, _ in q:
        ch.execute(sql, {"s": symbol_store, "a": start, "b": end})

async def run_backfill(spot: bool, symbols: List[str], start: datetime, end: datetime):
    """
    从 Binance public data（data.binance.vision）回补 1m K 线到 raw 表，并触发 15m/1h/4h/1d 聚合。
    幂等：每个月/每标的在写入前先轻量删除对应 raw + 聚合中间态。
    """
    ch = CH()
    base = "https://data.binance.vision/data"
    channel = "spot_klines_1m" if spot else "fut_um_klines_1m"

    jobs: List[DumpJob] = []
    for sym in symbols:
        cur = datetime(start.year, start.month, 1, tzinfo=timezone.utc)
        while cur < end:
            nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
            y, m = cur.year, f"{cur.month:02d}"
            if spot:
                url = f"{base}/spot/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m}.zip"
            else:
                url = f"{base}/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m}.zip"
            jobs.append(DumpJob(url=url, start=cur, end=nxt, symbol_raw=sym, channel=channel))
            cur = nxt

    async with httpx.AsyncClient() as client:
        for job in jobs:
            try:
                data = await _download_zip(client, job.url)
            except httpx.HTTPError:
                # 该月无文件或网络错误 => 跳过
                continue

            symbol_store = _to_store_symbol(job.symbol_raw)

            # 幂等：先删再写（轻量删除，不再 wait_mutations）
            _delete_raw_range(ch, symbol_store, job.start, job.end, spot)
            _delete_aggr_ranges(ch, symbol_store, job.start, job.end, spot)

            # 解压并批量写
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = [n for n in zf.namelist() if n.endswith(".csv")]
                if not names:
                    continue
                with zf.open(names[0]) as fh, io.TextIOWrapper(fh, encoding="utf-8") as text:
                    reader = csv.reader(text)
                    batch: List[Tuple] = []
                    for row in reader:
                        batch.extend(_rows_from_csv(symbol_store, [row]))
                        if len(batch) >= 100_000:
                            ch.insert_rows(
                                "market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m",
                                ["event_time","symbol","open","high","low","close","volume"],
                                batch,
                            )
                            batch.clear()
                    if batch:
                        ch.insert_rows(
                            "market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m",
                            ["event_time","symbol","open","high","low","close","volume"],
                            batch,
                        )
    # 小优化：触发一次合并
    ch.optimize("market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m")
PY

python -m py_compile src/quant_project/etl/ingest_binance_dump.py
echo "overwrite_ingest_binance_dump_lightweight: done."