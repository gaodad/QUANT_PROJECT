#!/usr/bin/env bash
set -euo pipefail

python - <<'PY'
from quant_project.db import CH

# 读取 DDL 文件
with open('sql/ddl_clickhouse.sql','r',encoding='utf-8') as f:
    sql = f.read()

# 简易分号切分器：忽略引号内的分号
stmts = []
buf = []
in_s = in_d = False
for ch in sql:
    if ch == "'" and not in_d:
        in_s = not in_s
        buf.append(ch); continue
    if ch == '"' and not in_s:
        in_d = not in_d
        buf.append(ch); continue
    if ch == ';' and not in_s and not in_d:
        stmt = ''.join(buf).strip()
        if stmt:
            stmts.append(stmt)
        buf = []
    else:
        buf.append(ch)
# 末尾残留
tail = ''.join(buf).strip()
if tail:
    stmts.append(tail)

ch = CH()
for i, s in enumerate(stmts, 1):
    ch.execute(s)
print(f'DDL applied. {len(stmts)} statements executed.')
PY