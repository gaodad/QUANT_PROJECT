# /home/gaoda/quant_project/scripts/ch_diagnose.sh
#!/usr/bin/env bash
set -Eeuo pipefail

# ---- load env (optional) ----
ENV_FILE="$(dirname "$0")/../.env"
[[ -f "$ENV_FILE" ]] && set -a && source "$ENV_FILE" && set +a

# ---- connection params (with sane fallbacks) ----
CH_HOST="${CH_HOST:-localhost}"
# 优先 CH_TCP_PORT；没有就用 CH_PORT；都没有默认 9000（原生客户端）
CH_TCP_PORT="9000"
CH_USER="${CH_USER:-default}"
CH_PASSWORD="${CH_PASSWORD:-gaoyang11235sd}"

# 原生客户端基线（不使用 --multiquery；一条一执行更稳）
CHC=(clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" \
      --user "$CH_USER" --password "$CH_PASSWORD")

run_sql() {
  local q="$1"
  local fmt="${2:-PrettyCompact}"
  "${CHC[@]}" --format="$fmt" -q "$q"
}

echo
echo "== Connectivity test =="
if ! run_sql "SELECT 'ok' AS ping, version() AS ver, timezone() AS tz, currentUser() AS user" TSV 2>/dev/null; then
  echo
  echo "ERROR: Cannot connect via native client. Check host/port/user/password. Now: host=${CH_HOST} port=${CH_TCP_PORT} user=${CH_USER}"
  exit 1
fi

echo
echo "== Disks =="
run_sql "SELECT name, path, type, free_space, total_space FROM system.disks ORDER BY name"

echo
echo "== Active queries (top 10 by elapsed) =="
run_sql "SELECT elapsed, read_rows, written_rows, memory_usage, query FROM system.processes ORDER BY elapsed DESC LIMIT 10"

echo
echo "== Mutations backlog (per table) =="
# 监控表级别 mutation 进度与是否卡住
# 官方建议：密切关注 system.mutations，并在必要时 KILL MUTATION（慎用）。 [oai_citation:2‡ClickHouse](https://clickhouse.com/docs/operations/system-tables/mutations?utm_source=chatgpt.com)
run_sql "
SELECT
  database,
  \`table\`,
  sum(parts_to_do)                         AS parts_left,
  countIf(is_done = 0)                     AS active_mutations,
  min(create_time)                         AS oldest_created,
  anyLast(latest_fail_reason)              AS last_error
FROM system.mutations
GROUP BY database, \`table\`
HAVING parts_left > 0 OR active_mutations > 0
ORDER BY parts_left DESC, active_mutations DESC
LIMIT 50
"

echo
echo "== Ongoing merges (per table) =="
# 查看正在进行的合并（越多说明后台合并压力大）。 [oai_citation:3‡ClickHouse](https://clickhouse.com/docs/operations/system-tables/merges?utm_source=chatgpt.com)
run_sql "
SELECT
  database, table,
  count() AS active_merges,
  sum(total_size_bytes_compressed) AS merging_bytes
FROM system.merges
GROUP BY database, table
ORDER BY merging_bytes DESC
LIMIT 50
"

echo
echo "== Recent errors in server log (if enabled) =="
# 若 server 开启了 text_log/system.text_log，可快速查看最近报错
run_sql "
SELECT level, substring(message,1,120) AS msg, event_time
FROM system.text_log
WHERE event_time > now() - INTERVAL 10 MINUTE AND level IN ('Error','Fatal')
ORDER BY event_time DESC
LIMIT 50
" || true

echo
echo "== Tip =="
echo "If inserts are heavy, consider async inserts (async_insert=1, wait_for_async_insert=1). See docs."  #  [oai_citation:4‡ClickHouse](https://clickhouse.com/docs/optimize/asynchronous-inserts?utm_source=chatgpt.com) [oai_citation:5‡Altinity® Knowledge Base for ClickHouse®](https://kb.altinity.com/altinity-kb-queries-and-syntax/async-inserts/?utm_source=chatgpt.com)