# /home/gaoda/quant_project/scripts/fix_imports_hot.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

for f in src/quant_project/etl/ingest_binance_rest.py src/quant_project/etl/ingest_binance_dump.py; do
  if [[ -f "$f" ]]; then
    # 1) 把导入行统一成含 timedelta 的版本
    sed -i -E 's/^from datetime import datetime, timezone(, *timedelta)?/from datetime import datetime, timezone, timedelta/' "$f"
    # 2) 删除可能残留的“悬空 , timedelta”行
    sed -i -E '/^\s*,\s*timedelta\s*$/d' "$f"
  fi
done

# 语法快速检查
python -m py_compile src/quant_project/etl/ingest_binance_rest.py src/quant_project/etl/ingest_binance_dump.py

echo "Imports fixed and syntax-checked."