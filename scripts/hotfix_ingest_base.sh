#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

python - <<'PY'
import re, pathlib
p = pathlib.Path('src/quant_project/etl/ingest_binance_dump.py')
s = p.read_text()

# 把 BASE 换成 BASE_WEBSITE，并修正 import
s = s.replace(
    "from .fast_discovery import list_months, head_probe, BASE",
    "from .fast_discovery import list_months, head_probe, BASE_WEBSITE"
)
s = re.sub(r'f"{BASE}/', 'f"{BASE_WEBSITE}/', s)
s = re.sub(r"f'{BASE}/", "f'{BASE_WEBSITE}/", s)

p.write_text(s)
print("patched:", p)
PY

# 语法检查
python -m py_compile src/quant_project/etl/ingest_binance_dump.py
echo "hotfix applied."