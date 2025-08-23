#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"

cat > scripts/bootstrap_clickhouse.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
python - <<'PY'
from quant_project.db import CH
ch = CH()
with open('sql/ddl_clickhouse.sql','r',encoding='utf-8') as f:
    sql=f.read()
for stmt in [s.strip() for s in sql.split(';\n') if s.strip()]:
    ch.execute(stmt)
print('DDL applied.')
PY
EOF
chmod +x scripts/bootstrap_clickhouse.sh

cat > scripts/backfill_spot_example.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
python -m quant_project.cli backfill-spot --symbols BTCUSDT,ETHUSDT --start 2015-01 --end 2025-08
EOF
chmod +x scripts/backfill_spot_example.sh

cat > scripts/backfill_futures_um_example.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
python -m quant_project.cli backfill-futures-um --symbols BTCUSDT,ETHUSDT --start 2019-09 --end 2025-08
EOF
chmod +x scripts/backfill_futures_um_example.sh

echo "Ops scripts written."
