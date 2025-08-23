# /home/gaoda/quant_project/scripts/patch_ch_optimize.sh
#!/usr/bin/env bash
set -euo pipefail
cd /home/gaoda/quant_project

python - <<'PY'
from pathlib import Path
p = Path("src/quant_project/db.py")
s = p.read_text(encoding="utf-8")

if "class CH" not in s:
    raise SystemExit("CH class not found in src/quant_project/db.py")

# 已有 optimize 就不重复
if "def optimize(" in s:
    print("CH.optimize already exists.")
else:
    # 在文件末尾猴补一个方法，再把它挂到 CH 上
    s += """

def _qp_optimize(self, table: str, final: bool=False, partition: str|None=None):
    sql = f"OPTIMIZE TABLE {table}"
    if partition:
        # 注意：ClickHouse 这里 partition 通常是 'YYYYMM' 这样的字符串
        sql += f" PARTITION {partition!r}"
    if final:
        sql += " FINAL"
    # 不用 FINAL，除非手工维护场景
    self.execute(sql)

try:
    CH.optimize = _qp_optimize  # type: ignore[name-defined]
except NameError:
    pass
"""
    p.write_text(s, encoding="utf-8")
    print("Patched CH.optimize")
PY

# 语法检查
python -m py_compile src/quant_project/db.py
echo "patch_ch_optimize: done."