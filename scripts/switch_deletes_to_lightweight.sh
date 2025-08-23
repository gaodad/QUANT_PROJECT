#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

# 覆盖删除函数：用 DELETE FROM（轻量删除），并同步等标记完成（lightweight_deletes_sync=1）
python - <<'PY'
from pathlib import Path
p = Path("src/quant_project/etl/ingest_binance_dump.py")
s = p.read_text(encoding="utf-8")

# _delete_raw_range
raw_fn = """def _delete_raw_range(ch: CH, symbol_store: str, start: datetime, end: datetime, spot: bool):
    table = "market_data.ohlcv_1m" if spot else "market_data.fut_ohlcv_1m"
    ch.execute(
        f"DELETE FROM {table} WHERE symbol=%(s)s AND event_time >= %(a)s AND event_time < %(b)s "
        "SETTINGS lightweight_deletes_sync=1",
        {"s": symbol_store, "a": start, "b": end},
    )
"""
# _delete_aggr_ranges
aggr_fn = """def _delete_aggr_ranges(ch: CH, symbol_store: str, start: datetime, end: datetime, spot: bool):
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
    for sql, params in [
        (f"DELETE FROM {m15_tbl} WHERE symbol=%(s)s AND bar_15m >= %(a)s AND bar_15m < %(b)s SETTINGS lightweight_deletes_sync=1",
         {"s": symbol_store, "a": start, "b": end}),
        (f"DELETE FROM {h1_tbl}  WHERE symbol=%(s)s AND bar_1h  >= %(a)s AND bar_1h  < %(b)s SETTINGS lightweight_deletes_sync=1",
         {"s": symbol_store, "a": start, "b": end}),
        (f"DELETE FROM {h4_tbl}  WHERE symbol=%(s)s AND bar_4h  >= %(a)s AND bar_4h  < %(b)s SETTINGS lightweight_deletes_sync=1",
         {"s": symbol_store, "a": start, "b": end}),
        (f"DELETE FROM {d1_tbl}  WHERE symbol=%(s)s AND day     >= toDate(%(a)s) AND day < toDate(%(b)s) SETTINGS lightweight_deletes_sync=1",
         {"s": symbol_store, "a": start, "b": end}),
    ]:
        ch.execute(sql, params)
"""

# 用简单的方式替换：找到函数定义开头替换整段体
import re
s = re.sub(r"def _delete_raw_range\([\\s\\S]*?\\n\\)", raw_fn, s, count=1)
s = re.sub(r"def _delete_aggr_ranges\([\\s\\S]*?\\n\\)", aggr_fn, s, count=1)

# 去掉 run_backfill 里针对删除的 wait_mutations 强等
s = s.replace("            ch.wait_mutations()\n\n            # 解压并批量写入",
              "            # 解压并批量写入")

p.write_text(s, encoding="utf-8")
print("switched to lightweight deletes.")
PY

# 语法检查
python -m py_compile src/quant_project/etl/ingest_binance_dump.py
echo "OK."