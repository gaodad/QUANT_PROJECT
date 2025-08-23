from __future__ import annotations

import os, re, time
import httpx
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Optional, Set
from xml.etree import ElementTree as ET

# ---------- 可调参数 ----------
QUOTE_ORDER = tuple(os.getenv("QUOTE_ASSETS", "USDT,USDC,FDUSD").split(","))  # 报价优先级
AGE_DAYS = int(os.getenv("AGE_DAYS", "365"))                                  # 上市年龄门槛（天）
TOP_K = int(os.getenv("TOP_K", "500"))                                        # 目标上限

# 过滤杠杆/合成类 & 稳定币互换
EXCLUDE_PATTERNS = (
    re.compile(r".*UPUSDT$"),
    re.compile(r".*DOWNUSDT$"),
    re.compile(r".*BULLUSDT$"),
    re.compile(r".*BEARUSDT$"),
    re.compile(r".*1000USDT$"),
)
STABLES = {"USDT","USDC","FDUSD","BUSD"}

SPOT_BASE = "https://data-api.binance.vision"  # 官方“Market Data Only”域名（免鉴权）
S3_LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"

# ---------- Binance helpers ----------
def get_spot_exchangeinfo() -> List[dict]:
    url = f"{SPOT_BASE}/api/v3/exchangeInfo"
    params = {"symbolStatus": "TRADING"}
    with httpx.Client(timeout=20) as client:
        r = client.get(url, params=params)
        r.raise_for_status()
        return r.json().get("symbols", [])

def get_24h_all() -> List[dict]:
    url = f"{SPOT_BASE}/api/v3/ticker/24hr"
    with httpx.Client(timeout=30) as client:
        r = client.get(url)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else [data]

def is_excluded(symbol: str, base: str, quote: str) -> bool:
    if base in STABLES or quote not in STABLES:
        return True
    for pat in EXCLUDE_PATTERNS:
        if pat.fullmatch(symbol):
            return True
    return False

# ---------- S3 ListObjectsV2 ----------
MONTH_RE = re.compile(r"(.+)-1m-(\d{4})-(\d{2})\.zip$")
DAY_RE   = re.compile(r"(.+)-1d-(\d{4})-(\d{2})-(\d{2})\.csv$")

def _s3_list_keys(prefix: str, max_pages: int = 5):
    token = None
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}  # 注意：S3 固定命名空间
    for _ in range(max_pages):
        params = {"list-type": "2", "prefix": prefix}
        if token:
            params["continuation-token"] = token
        r = httpx.get(S3_LIST, params=params, timeout=20)
        r.raise_for_status()
        root = ET.fromstring(r.text)
        for c in root.findall(".//s3:Contents", ns):
            k = c.find("s3:Key", ns)
            if k is not None and k.text:
                yield k.text
        trunc = root.find(".//s3:IsTruncated", ns)
        if trunc is not None and trunc.text == "true":
            nxt = root.find(".//s3:NextContinuationToken", ns)
            token = nxt.text if nxt is not None else None
            if not token:
                break
        else:
            break

def first_available_utc(symbol: str) -> Optional[datetime]:
    # 先看月度 1m（最可靠）；没有则回退到日度 1d
    monthly_prefix = f"data/spot/monthly/klines/{symbol}/1m/"
    earliest = None
    for key in _s3_list_keys(monthly_prefix, max_pages=2):
        m = MONTH_RE.search(key)
        if not m: 
            continue
        y, mo = int(m.group(2)), int(m.group(3))
        cand = (y, mo, 1)
        if earliest is None or cand < earliest:
            earliest = cand
    if earliest:
        y, mo, d = earliest
        return datetime(y, mo, d, tzinfo=timezone.utc)

    daily_prefix = f"data/spot/daily/klines/{symbol}/1d/"
    earliest = None
    for key in _s3_list_keys(daily_prefix, max_pages=3):
        m = DAY_RE.search(key)
        if not m: 
            continue
        y, mo, d = int(m.group(2)), int(m.group(3)), int(m.group(4))
        cand = (y, mo, d)
        if earliest is None or cand < earliest:
            earliest = cand
    if earliest:
        y, mo, d = earliest
        return datetime(y, mo, d, tzinfo=timezone.utc)
    return None

def age_ok(symbol: str, min_days: int) -> bool:
    dt0 = first_available_utc(symbol)
    if not dt0:
        return False
    return (datetime.now(timezone.utc) - dt0).days >= min_days

# ---------- Pipeline ----------
def build():
    print(f"Step 1/3: exchangeInfo (TRADING, quotes in {QUOTE_ORDER}) ...")
    symbols = get_spot_exchangeinfo()

    # 以 base 聚合候选，并按报价优先级挑选“最佳计价”的 symbol
    by_base: Dict[str, Dict[str, str]] = {}  # base -> {quote: symbol}
    for s in symbols:
        sym = s.get("symbol",""); base = s.get("baseAsset",""); quote = s.get("quoteAsset","")
        if not sym or not base or not quote:
            continue
        if is_excluded(sym, base, quote):
            continue
        by_base.setdefault(base, {})[quote] = sym

    candidates: List[str] = []
    for base, qmap in by_base.items():
        chosen = None
        for q in QUOTE_ORDER:
            if q in qmap:
                chosen = qmap[q]; break
        if chosen:
            candidates.append(chosen)

    print(f"  candidates after filters: {len(candidates)}")

    print("Step 2/3: fetch all 24h tickers for ranking ...")
    tks = get_24h_all()
    vol_map: Dict[str, float] = {}
    for t in tks:
        sym = t.get("symbol")
        if not sym: 
            continue
        try:
            vol_map[sym] = float(t.get("quoteVolume","0") or "0")
        except Exception:
            vol_map[sym] = 0.0

    print("Step 3/3: rank -> age filter -> write files ...")
    ranked = sorted(candidates, key=lambda s: vol_map.get(s, 0.0), reverse=True)

    core: List[str] = []
    for sym in ranked:
        if len(core) >= TOP_K:
            break
        try:
            if age_ok(sym, AGE_DAYS):
                core.append(sym)
        except Exception:
            pass

    # 写 core
    with open("symbols_spot_core_500.txt","w") as f:
        f.write("\n".join(core) + ("\n" if core else ""))

    # 维护 ever500
    ever_path = "symbols_spot_ever500.txt"
    ever: Set[str] = set()
    if os.path.exists(ever_path):
        with open(ever_path,"r") as f:
            ever = {ln.strip() for ln in f if ln.strip()}
    ever.update(core)
    with open(ever_path,"w") as f:
        f.write("\n".join(sorted(ever)) + ("\n" if ever else ""))

    # 最终集合：core +（ever 中仍满足年龄门槛者，去重）
    final_syms = list(core)
    for s in sorted(ever):
        if s not in core and age_ok(s, AGE_DAYS):
            final_syms.append(s)
            if len(final_syms) >= TOP_K:
                break
    with open("symbols_spot_final.txt","w") as f:
        f.write("\n".join(final_syms) + ("\n" if final_syms else ""))

    # 审计
    with open("symbols_spot_core_500_detail.tsv","w") as f:
        f.write("symbol\tquote_vol_24h\tage_days\n")
        for s in final_syms[:TOP_K]:
            vol = vol_map.get(s, 0.0)
            dt0 = first_available_utc(s)
            age = (datetime.now(timezone.utc) - dt0).days if dt0 else -1
            f.write(f"{s}\t{vol}\t{age}\n")

    print(f"Wrote {len(core)} -> symbols_spot_core_500.txt")
    print(f"Wrote {len(ever)} -> symbols_spot_ever500.txt")
    print(f"Wrote {len(final_syms)} -> symbols_spot_final.txt")
    print("Done.")

if __name__ == "__main__":
    build()
