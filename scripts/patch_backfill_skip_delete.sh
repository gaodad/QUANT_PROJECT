cat > scripts/patch_backfill_skip_delete.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
F=src/quant_project/etl/ingest_binance_dump.py
cp "$F" "${F}.bak.$(date +%s)"
python - "$F" <<'PY'
import re, sys
p = sys.argv[1]
s = open(p,'r',encoding='utf-8').read()

# 在 run_backfill 里，加一个“老数据不删不等”的门槛（默认 60 天，可用 env BACKFILL_CLEAN_DAYS 覆盖）
s = re.sub(
    r"for job in jobs:\n(\s+)async with sem:\n(\s+)_delete_raw_range\(.*?\)\n(\s+)_delete_aggr_ranges\(.*?\)\n(\s+)ch\.wait_mutations\(\)\n",
    r"""for job in jobs:
\1async with sem:
\1from datetime import datetime, timezone, timedelta
\1_clean_days = int(os.environ.get('BACKFILL_CLEAN_DAYS','60'))
\1_need_clean = job.end >= (datetime.now(timezone.utc) - timedelta(days=_clean_days))
\1if _need_clean:
\2_delete_raw_range(ch, job.symbol_store, job.start, job.end, job.spot)
\3_delete_aggr_ranges(ch, job.symbol_store, job.start, job.end, fut=(not job.spot))
\4ch.wait_mutations()
""",
    s, flags=re.DOTALL
)

open(p,'w',encoding='utf-8').write(s)
print("patched", p)
PY
SH
chmod +x scripts/patch_backfill_skip_delete.sh
bash scripts/patch_backfill_skip_delete.sh