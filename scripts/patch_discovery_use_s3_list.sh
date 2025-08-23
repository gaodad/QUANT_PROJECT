#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

cat > src/quant_project/etl/fast_discovery.py <<'PY'
from __future__ import annotations
import re, html
from typing import List, Tuple
import httpx
from urllib.parse import quote

# 关键：直接对 S3 桶做 ListObjectsV2（XML），而不是网站壳
S3_BUCKET = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
BASE_WEBSITE = "https://data.binance.vision"  # 仍保留以防将来需要

async def list_months(spot: bool, symbol: str, interval: str="1m") -> List[Tuple[int,int]]:
    # 例如：data/spot/monthly/klines/BTCUSDT/1m/
    folder = f"data/spot/monthly/klines/{symbol}/{interval}/" if spot \
             else f"data/futures/um/monthly/klines/{symbol}/{interval}/"

    headers = {
        "accept": "application/xml,text/xml;q=0.9,*/*;q=0.1",
        "user-agent": "Mozilla/5.0"
    }
    # ListObjectsV2: GET ?list-type=2&prefix=...
    async with httpx.AsyncClient(headers=headers, timeout=30) as client:
        try:
            r = await client.get(S3_BUCKET, params={"list-type":"2","prefix":folder})
            if r.status_code != 200 or not r.text:
                return []
            xml_txt = r.text
        except httpx.HTTPError:
            return []

    # 解析 <Key>data/.../SYMBOL-1m-YYYY-MM.zip</Key>
    pat = rf"<Key>{re.escape(folder)}{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip</Key>"
    keys = re.findall(pat, xml_txt)
    if not keys:
        # 兜底：有些情况下 S3 可能分批分页；简单再搜一遍不带 <Key> 包裹
        keys = re.findall(rf"{re.escape(symbol)}-{interval}-(\d{{4}})-(\d{{2}})\.zip", xml_txt)

    return sorted({(int(y), int(m)) for y,m in keys})
PY

python -m py_compile src/quant_project/etl/fast_discovery.py
echo "S3 list patch applied."