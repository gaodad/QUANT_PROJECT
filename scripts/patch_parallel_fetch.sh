# /home/gaoda/quant_project/scripts/patch_parallel_fetch.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

# 1) 新增：目录发现（通过 S3 前缀列目录）
cat > src/quant_project/etl/fast_discovery.py <<'PY'
from __future__ import annotations
import re, html
from typing import List, Tuple
import httpx
from urllib.parse import quote

BASE = "https://data.binance.vision"

async def list_months(client: httpx.AsyncClient, spot: bool, symbol: str, interval: str="1m") -> List[Tuple[int,int]]:
    """
    访问 S3 列表接口：/?prefix=data/<spot|futures/um>/monthly/klines/{symbol}/{interval}/
    解析返回的 HTML/XML，把存在的 "SYMBOL-INTERVAL-YYYY-MM.zip" 抽出来。
    """
    folder = f"data/spot/monthly/klines/{symbol}/{interval}/" if spot \
             else f"data/futures/um/monthly/klines/{symbol}/{interval}/"
    url = f"{BASE}/?prefix={quote(folder)}"
    r = await client.get(url, timeout=30)
    r.raise_for_status()
    txt = r.text

    # 1) <Key>data/.../SYMBOL-1m-YYYY-MM.zip</Key>   (XML形式)
    keys = re.findall(rf">{re.escape(folder)}{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip<", txt)
    # 2) 或 HTML 链接：href="...SYMBOL-1m-YYYY-MM.zip"
    if not keys:
        keys = re.findall(rf"{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip", html.unescape(txt))

    months = sorted({(int(y), int(m)) for y,m in keys})
    return months
PY

# 2) 覆盖：回补逻辑改为“先列目录→精准月份→并发下载/入库”
cat > src/quant_project/etl/ingest_binance_dump.py <<'PY'
from __future__ import annotations
import asyncio, csv, io, zipfile, os
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Iterable, List, Tuple
import httpx
from urllib.parse import quote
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

# 轻量删除（带投影已在表设置开启 rebuild）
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

async def _download_and_ingest(client: httpx.AsyncClient, ch: CH, job: Job, sem: asyncio.Semaphore):
    async with sem:
        try:
            r = await client.get(job.url, timeout=90)
            r.raise_for_status()
        except httpx.HTTPError:
            return  # 不存在或网络问题：跳过该月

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
    1) 先用 S3 前缀列目录列出“真实存在”的月份文件
    2) 按 [start, end) 过滤，构造 Job 列表
    3) 并发下载+入库（限制并发）
    """
    ch = CH()
    dl_conc = int(os.environ.get("DL_FETCH_CONCURRENCY", "8"))
    list_conc = int(os.environ.get("DL_LIST_CONCURRENCY", "20"))

    limits = httpx.Limits(max_connections=dl_conc*2, max_keepalive_connections=dl_conc*2)
    sem = asyncio.Semaphore(dl_conc)

    async with httpx.AsyncClient(limits=limits, headers={"accept":"application/zip"}) as client:
        # 1) 并发“列目录”
        sem_list = asyncio.Semaphore(list_conc)
        async def _list_for(sym: str):
            async with sem_list:
                months = await list_months(client, spot, sym, "1m")
                return sym, months

        listing = await asyncio.gather(*[_list_for(s) for s in symbols])

        # 2) 构造 Job（只保留范围内的月份）
        jobs: List[Job] = []
        for sym, months in listing:
            for y, m in months:
                cur = datetime(y, m, 1, tzinfo=timezone.utc)
                nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
                if not (start <= cur < end):
                    continue
                if spot:
                    url = f"{BASE}/data/spot/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip"
                else:
                    url = f"{BASE}/data/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip"
                jobs.append(Job(url=url, symbol_raw=sym, start=cur, end=nxt, spot=spot))

        # 3) 并发执行
        await asyncio.gather(*[_download_and_ingest(client, ch, job, sem) for job in jobs])

    # 触发一次合并优化
    ch.optimize("market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m")
PY

# 3) 语法检查
python -m py_compile src/quant_project/etl/fast_discovery.py src/quant_project/etl/ingest_binance_dump.py
echo "patch_parallel_fetch: done."