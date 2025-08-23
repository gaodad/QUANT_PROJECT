#!/usr/bin/env bash
# 统一 ClickHouse 连接参数（默认带账号口令；可被 .env / 环境变量覆盖）

# 读取 .env（若存在）
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "$ROOT/.env" ]]; then set -a; source "$ROOT/.env"; set +a; fi

# 默认值（可被 .env / 环境变量覆盖）
export CH_HOST="${CH_HOST:-localhost}"
export CH_TCP_PORT="${CH_TCP_PORT:-9000}"      # clickhouse-client 用 TCP 端口
export CH_PORT="${CH_HTTP_PORT:-8123}"    # HTTP 端口备用
export CH_USER="${CH_USER:-default}"
export CH_PASSWORD="${CH_PASSWORD:-gaoyang11235sd}"

# 统一 client 数组（自动带 --user/--password）
CH_CLIENT_BASE=(clickhouse-client --host "$CH_HOST" --port "$CH_TCP_PORT" \
  --user "$CH_USER" --password "$CH_PASSWORD" --multiquery -n)

# 常用封装
# chq "SQL..."         -> 执行一条 SQL（TSV 格式）
# chfile path.sql      -> 执行一个 SQL 文件
# chfmt CSV "SELECT.." -> 指定输出格式
chq()    { "${CH_CLIENT_BASE[@]}" --format=TSV -q "$*"; }
chfile() { "${CH_CLIENT_BASE[@]}" --format=TSV < "$1"; }
chfmt()  { local fmt="${1:-TSV}"; shift; "${CH_CLIENT_BASE[@]}" --format="$fmt" -q "$*"; }
