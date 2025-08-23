from __future__ import annotations
import asyncio, csv, io, zipfile, os
try:
    from tqdm import tqdm
except Exception:
    tqdm = None
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Iterable, List, Tuple
import httpx
from ..db import CH
try:
    from .fast_discovery import list_months, BASE_WEBSITE
except Exception:  # BASE_WEBSITE may be absent in some older patches
    from .fast_discovery import list_months  # type: ignore
    BASE_WEBSITE = "https://data.binance.vision"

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
        "SETTINGS lightweight_deletes_sync=0",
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
        f"DELETE FROM {m15_tbl} WHERE symbol=%(s)s AND bar_15m >= %(a)s AND bar_15m < %(b)s SETTINGS lightweight_deletes_sync=0",
        f"DELETE FROM {h1_tbl}  WHERE symbol=%(s)s AND bar_1h  >= %(a)s AND bar_1h  < %(b)s SETTINGS lightweight_deletes_sync=0",
        f"DELETE FROM {h4_tbl}  WHERE symbol=%(s)s AND bar_4h  >= %(a)s AND bar_4h  < %(b)s SETTINGS lightweight_deletes_sync=0",
        f"DELETE FROM {d1_tbl}  WHERE symbol=%(s)s AND day     >= toDate(%(a)s) AND day < toDate(%(b)s) SETTINGS lightweight_deletes_sync=0",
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
            names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if not names:
                return
            batch_target = int(os.environ.get("BATCH_TARGET", "500000"))
            with zf.open(names[0]) as fh, io.TextIOWrapper(fh, encoding="utf-8") as text:
                reader = csv.reader(text)
                batch: List[Tuple] = []
                table = "market_data.ohlcv_1m" if job.spot else "market_data.fut_ohlcv_1m"
                for row in reader:
                    batch.extend(_rows_from_csv(symbol_store, [row]))
                    if len(batch) >= batch_target:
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

    # 1) 并发“列目录”——限制并发且收集结果
    sem_list = asyncio.Semaphore(list_conc)
    async def _list_for(sym: str):
        async with sem_list:
            months = await list_months(spot, sym, "1m")
            return sym, months

    tasks = [_list_for(s) for s in symbols]
    use_pbar = (os.environ.get('PROGRESS', '1') != '0') and (tqdm is not None)
    pbar = tqdm(total=len(tasks), unit='sym', ascii=True, leave=True,
                desc=f"{'SPOT' if spot else 'UM'} {len(symbols)} syms {start:%Y-%m}->{end:%Y-%m}") if use_pbar else None

    listing: List[Tuple[str, List[Tuple[int, int]]]] = []
    for coro in asyncio.as_completed(tasks):
        listing.append(await coro)
        if pbar: pbar.update(1)
    if pbar: pbar.close()

    # 2) 构造真实存在的月份任务
    jobs: List[Job] = []
    for sym, months in listing:
        for y, m in months:
            cur = datetime(y, m, 1, tzinfo=timezone.utc)
            if not (start <= cur < end):
                continue
            nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
            base = "data/spot/monthly/klines" if spot else "data/futures/um/monthly/klines"
            url = f"{BASE_WEBSITE}/{base}/{sym}/1m/{sym}-1m-{y}-{m:02d}.zip"
            jobs.append(Job(url=url, symbol_raw=sym, start=cur, end=nxt, spot=spot))

    # 3) 并发下载+入库——用另一 client（zip 头）+ 进度条
    headers_zip = {"accept":"application/zip,*/*;q=0.1"}
    async with httpx.AsyncClient(limits=limits, headers=headers_zip) as client_zip:
        dl_tasks = [_download_and_ingest(client_zip, ch, job, sem) for job in jobs]
        pbar2 = tqdm(total=len(dl_tasks), unit='job', ascii=True, leave=True,
                     desc=f"DL+ingest {len(dl_tasks)} jobs") if use_pbar else None
        for fut in asyncio.as_completed(dl_tasks):
            await fut
            if pbar2: pbar2.update(1)
        if pbar2: pbar2.close()

    # 灌完一捋即可；不加 FINAL（官方不建议常用）
    if hasattr(ch, "optimize"):
        ch.optimize("market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m", final=False)
