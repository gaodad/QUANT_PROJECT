# /home/gaoda/quant_project/scripts/patch_discovery_and_dump.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

# 1) 目录发现：专用 client、双入口、双正则
cat > src/quant_project/etl/fast_discovery.py <<'PY'
from __future__ import annotations
import re, html
from typing import List, Tuple
import httpx
from urllib.parse import quote

BASE = "https://data.binance.vision"

async def list_months(spot: bool, symbol: str, interval: str="1m") -> List[Tuple[int,int]]:
    """
    访问两种入口（择一成功即可）：
      1) https://data.binance.vision/?prefix=...
      2) https://data.binance.vision/index.html?prefix=...
    解析 <Key>...</Key> 或 HTML <a href=...> 链接，抽取 YYYY-MM。
    """
    folder = f"data/spot/monthly/klines/{symbol}/{interval}/" if spot \
             else f"data/futures/um/monthly/klines/{symbol}/{interval}/"
    urls = [
        f"{BASE}/?prefix={quote(folder)}",
        f"{BASE}/index.html?prefix={quote(folder)}",
    ]
    headers = {"accept": "text/html,application/xml;q=0.9,*/*;q=0.1"}
    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        txt = ""
        for url in urls:
            r = await client.get(url)
            if r.status_code == 200 and r.text:
                txt = r.text
                break
        if not txt:
            return []

    # XML: <Key>data/.../SYMBOL-1m-YYYY-MM.zip</Key>
    keys = re.findall(rf">{re.escape(folder)}{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip<", txt)
    # HTML: href="...SYMBOL-1m-YYYY-MM.zip"
    if not keys:
        keys = re.findall(rf"{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip", html.unescape(txt))

    return sorted({(int(y), int(m)) for y,m in keys})
PY

# 2) 回补器：用两个 client（list / zip），其余逻辑不变
cat > src/quant_project/etl/ingest_binance_dump.py <<'PY'
from __future__ import annotations
import asyncio, csv, io, zipfile, os
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Iterable, List, Tuple
import httpx
from quant_project.db import CH
from .fast_discovery import list_months, BASE

STABLES = ("USDT","FDUSD","USDC","BUSD")

def _to_store_symbol(sym: str) -> str:
    s = sym.upper().replace("_", "")
    for q in STABLES:
        if s.endswith(q):
            base = s[:-len(q)]
            return f"{base}-{q}"
    return s

def _sec_from_any_epoch(ts_raw) -> float:
    # Spot 2025-01 起为微秒，否则毫秒（官方说明）
    ts = int(float(ts_raw))
    return ts / (1_000_000 if ts >= 10**14 else 1_000)

def _rows_from_csv(symbol_store: str, csv_iter: Iterable[list[str]]):
    for row in csv_iter:
        event_time = datetime.fromtimestamp(_sec_from_any_epoch(row[0]), tz=timezone.utc)
        open_, high_, low_, close_, vol = map(float, row[1:6])
        yield (event_time, symbol_store, open_, high_, low_, close_, vol)

@dataclass
class Job:
    url: str
    symbol_raw: str
    start: datetime
    end: datetime
    spot: bool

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
    for sql in [
        f"DELETE FROM {m15_tbl} WHERE symbol=%(s)s AND bar_15m >= %(a)s AND bar_15m < %(b)s SETTINGS lightweight_deletes_sync=1",
        f"DELETE FROM {h1_tbl}  WHERE symbol=%(s)s AND bar_1h  >= %(a)s AND bar_1h  < %(b)s SETTINGS lightweight_deletes_sync=1",
        f"DELETE FROM {h4_tbl}  WHERE symbol=%(s)s AND bar_4h  >= %(a)s AND bar_4h  < %(b)s SETTINGS lightweight_deletes_sync=1",
        f"DELETE FROM {d1_tbl}  WHERE symbol=%(s)s AND day     >= toDate(%(a)s) AND day < toDate(%(b)s) SETTINGS lightweight_deletes_sync=1",
    ]:
        ch.execute(sql, {"s": symbol_store, "a": start, "b": end})

async def _download_and_ingest(client_zip: httpx.AsyncClient, ch: CH, job: Job, sem: asyncio.Semaphore):
    async with sem:
        try:
            r = await client_zip.get(job.url, timeout=90)
            r.raise_for_status()
        except httpx.HTTPError:
            return

        symbol_store = _to_store_symbol(job.symbol_raw)
        _delete_raw_range(ch, symbol_store, job.start, job.end, job.spot)
        _delete_aggr_ranges(ch, symbol_store, job.start, job.end, job.spot)

        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            names = [n for n in zf.namelist() if n.endswith(".csv")]
            if not names:
                return
            with zf.open(names[0]) as fh, io.TextIOWrapper(fh, encoding="utf-8") as text:
                reader = csv.reader(text)
                batch: List[Tuple] = []
                table = "market_data.ohlcv_1m" if job.spot else "market_data.fut_ohlcv_1m"
                for row in reader:
                    batch.extend(_rows_from_csv(symbol_store, [row]))
                    if len(batch) >= 100_000:
                        ch.insert_rows(table, ["event_time","symbol","open","high","low","close","volume"], batch)
                        batch.clear()
                if batch:
                    ch.insert_rows(table, ["event_time","symbol","open","high","low","close","volume"], batch)

async def run_backfill(spot: bool, symbols: List[str], start: datetime, end: datetime):
    """
    加速版：
    1) 并发“列目录” -> 真实存在的月份
    2) 构造 Job（过滤到 [start, end)）
    3) 并发下载+入库（限制并发）
    """
    ch = CH()
    dl_conc = int(os.environ.get("DL_FETCH_CONCURRENCY", "8"))
    list_conc = int(os.environ.get("DL_LIST_CONCURRENCY", "20"))

    sem = asyncio.Semaphore(dl_conc)
    limits = httpx.Limits(max_connections=dl_conc*2, max_keepalive_connections=dl_conc*2)

    # 1) 并发“列目录”——用单独的 client（HTML/XML 头）
    headers_list = {"accept":"text/html,application/xml;q=0.9,*/*;q=0.1"}
    async with httpx.AsyncClient(headers=headers_list, timeout=30) as client_list:
        async def _list_for(sym: str):
            async with asyncio.Semaphore(list_conc):
                months = await list_months(spot, sym, "1m")
                return sym, months
        listing = await asyncio.gather(*[_list_for(s) for s in symbols])

    # 2) 构造真实存在的月份任务
    jobs: List[Job] = []
    for sym, months in listing:
        for y, m in months:
            cur = datetime(y, m, 1, tzinfo=timezone.utc)
            if not (start <= cur < end):
                continue
            nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
            base = "data/spot/monthly/klines" if spot else "data/futures/um/monthly/klines"
            url = f"{BASE}/{base}/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip"
            jobs.append(Job(url=url, symbol_raw=sym, start=cur, end=nxt, spot=spot))

    # 3) 并发下载+入库——用另一 client（zip 头）
    headers_zip = {"accept":"application/zip,*/*;q=0.1"}
    async with httpx.AsyncClient(limits=limits, headers=headers_zip) as client_zip:
        await asyncio.gather(*[_download_and_ingest(client_zip, ch, job, sem) for job in jobs])

    # 灌完一捋即可；不加 FINAL（官方不建议常用）
    if hasattr(ch, "optimize"):
        ch.optimize("market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m", final=False)
PY

# 3) 语法检查
python -m py_compile src/quant_project/etl/fast_discovery.py src/quant_project/etl/ingest_binance_dump.py
echo "patch_discovery_and_dump: done."