#!/usr/bin/env bash
set -euo pipefail
# 进虚拟环境（没有就忽略）
source .venv/bin/activate 2>/dev/null || true
python - <<'PY'
from pathlib import Path
import re, sys, subprocess

# 安装 tqdm
try:
    import tqdm  # noqa
except Exception:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "tqdm"])

# --- patch 1: dump 回补 -> 用 tqdm 展示“每个文件”的完成进度 ---
p = Path("src/quant_project/etl/ingest_binance_dump.py")
t = p.read_text()

# 注入 tqdm import（容错）
if "from tqdm import tqdm" not in t:
    t = re.sub(r"(^\s*import asyncio[^\n]*\n)",
               r"\1import os\ntry:\n    from tqdm import tqdm\nexcept Exception:\n    tqdm=None\n",
               t, count=1, flags=re.M)

# 把 gather 改为 as_completed 循环，并加进度条
t = re.sub(
    r"await\s+asyncio\.gather\(\s*\*\[([^\]]+)\]\s*\)",
    (
        "tasks = [\\1]\n"
        "use_pbar = os.environ.get('PROGRESS','1')!='0'\n"
        "pbar = tqdm(total=len(tasks), unit='file', ascii=True, leave=True,\n"
        "            desc=f\"{'SPOT' if spot else 'UM'} {len(symbols)} syms {start:%Y-%m}->{end:%Y-%m}\") "
        "if (use_pbar and 'tqdm' in globals() and tqdm) else None\n"
        "for coro in asyncio.as_completed(tasks):\n"
        "    await coro\n"
        "    if pbar: pbar.update(1)\n"
        "if pbar: pbar.close()"
    ),
    t, count=1, flags=re.S
)
p.write_text(t)
print(f"patched: {p}")

# --- patch 2: REST 同步 -> 每个 symbol 打一行“开始处理” ---
p = Path("src/quant_project/etl/ingest_binance_rest.py")
t = p.read_text()

if "from tqdm import tqdm" not in t:
    t = re.sub(r"(^\s*import httpx[^\n]*\n)",
               r"\1import os\ntry:\n    from tqdm import tqdm\nexcept Exception:\n    tqdm=None\n",
               t, count=1, flags=re.M)

# 把 for sym in symbols: 改成带计数/提示（不改内部逻辑）
t = re.sub(
    r"\n\s*for\s+sym\s+in\s+symbols\s*:\n",
    ("\n    total_syms = len(symbols)\n"
     "    for idx, sym in enumerate(symbols, 1):\n"
     "        if os.environ.get('PROGRESS','1')!='0':\n"
     "            print(f\"[REST][{idx}/{total_syms}] {sym} ...\", flush=True)\n"),
    t, count=1, flags=re.S
)
p.write_text(t)
print(f"patched: {p}")
PY
echo "Progress bars enabled. Use PROGRESS=1 to show bars."