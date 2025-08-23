# /home/gaoda/quant_project/scripts/patch_ts_units.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

# 1) 覆盖 dump 回补脚本：自动识别 ms / µs
cat > src/quant_project/etl/ingest_binance_dump.py <<'PY'
from __future__ import annotations
import asyncio, csv, io, zipfile, math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, List, Tuple
import httpx
from quant_project.db import CH

# --- 新增：统一处理毫秒/微秒 ---
def _sec_from_any_epoch(ts_raw) -> float:
    """
    ts_raw 可以是字符串/整数/浮点。
    - 若 >= 1e14 视为微秒（1970~2100 范围内的 us 量级）
    - 否则视为毫秒
    返回：以“秒”为单位的浮点数（可带小数）
    """
    ts = int(float(ts_raw))
    return ts / (1_000_000 if ts >= 10**14 else 1_000)

def _rows_from_csv(symbol_store: str, csv_iter: Iterable[list[str]]):
    for row in csv_iter:
        # Binance klines 列定义见官方 public-data 仓 README（Spot 2025-01 起为微秒）：
        # Open time, Open, High, Low, Close, Volume, Close time, Quote asset volume, ...
        open_ts_raw = row[0]
        event_time = datetime.fromtimestamp(_sec_from_any_epoch(open_ts_raw), tz=timezone.utc)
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

async def run_backfill(spot: bool, symbols: List[str], start: datetime, end: datetime):
    ch = CH()
    base = "https://data.binance.vision/data"
    channel = "spot_klines_1m" if spot else "fut_um_klines_1m"

    # 生成每月任务
    jobs: List[DumpJob] = []
    for sym in symbols:
        cur = datetime(start.year, start.month, 1, tzinfo=timezone.utc)
        while cur < end:
            nxt_month = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
            y, m = cur.year, f"{cur.month:02d}"
            if spot:
                url = f"{base}/spot/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m}.zip"
            else:
                url = f"{base}/futures/um/monthly/klines/{sym}/1m/{sym}-1m-{y}-{m}.zip"
            jobs.append(DumpJob(url=url, start=cur, end=nxt_month, symbol_raw=sym, channel=channel))
            cur = nxt_month

    async with httpx.AsyncClient() as client:
        for job in jobs:
            try:
                data = await _download_zip(client, job.url)
            except httpx.HTTPError:
                # 文件不存在或网络错误：跳过该月
                continue
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                # 取唯一 CSV
                names = [n for n in zf.namelist() if n.endswith(".csv")]
                if not names:
                    continue
                with zf.open(names[0]) as fh, io.TextIOWrapper(fh, encoding="utf-8") as text:
                    reader = csv.reader(text)
                    # Binance CSV 无表头，直接读
                    batch: List[Tuple] = []
                    symbol_store = job.symbol_raw.replace("USDT", "USDT").replace("_", "-")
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
    # 触发合并
    ch.optimize("market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m")
PY

# 2) 也把 REST 增量的时间戳处理成“自动识别”（以防万一未来 API 也支持微秒）
python - <<'PY'
import re, pathlib
p = pathlib.Path('src/quant_project/etl/ingest_binance_rest.py')
if p.exists():
    s = p.read_text(encoding='utf-8')
    if '_sec_from_any_epoch' not in s:
        s = s.replace('from datetime import datetime, timezone',
                      'from datetime import datetime, timezone\n\n' +
                      'def _sec_from_any_epoch(ts_raw):\n'
                      '    ts = int(float(ts_raw))\n'
                      '    return ts / (1_000_000 if ts >= 10**14 else 1_000)\n')
        s = re.sub(r"datetime\.fromtimestamp\((\w+)\s*/\s*1000",
                   r"datetime.fromtimestamp(_sec_from_any_epoch(\1)",
                   s)
        p.write_text(s, encoding='utf-8')
        print("Patched REST ingester.")
    else:
        print("REST ingester already patched.")
else:
    print("REST ingester not found, skip.")
PY

echo "Patch applied."