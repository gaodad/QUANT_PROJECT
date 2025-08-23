#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"
mkdir -p sql src/quant_project/etl scripts

cat > pyproject.toml <<'EOF'
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "quant_project"
version = "0.1.0"
description = "Quant research scaffold: ClickHouse+MinIO data lake, Binance backfill with resume, ETL + CLI"
requires-python = ">=3.11"
authors = [{name = "you"}]
dependencies = [
  "clickhouse-connect>=0.7.10",
  "httpx>=0.27.0",
  "typer[all]>=0.12.3",
  "pydantic>=2.7",
  "pydantic-settings>=2.3",
  "tenacity>=8.3",
  "tqdm>=4.66",
  "python-dateutil>=2.9",
  "rich>=13.7",
]

[tool.ruff]
line-length = 100
EOF

cat > README.md <<'EOF'
# QUANT_PROJECT (refreshed)
ClickHouse+MinIO data lake；Binance dumps 做历史回补，REST 补最近；幂等+断点续跑；CLI 一把梭。

## Quickstart
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env
bash scripts/bootstrap_clickhouse.sh
# 小批量验证
python -m quant_project.cli backfill-spot --symbols BTCUSDT,ETHUSDT --start 2015-01 --end 2025-08
python -m quant_project.cli backfill-futures-um --symbols BTCUSDT,ETHUSDT --start 2019-09 --end 2025-08
python -m quant_project.cli sync-spot-rest --symbols BTCUSDT,ETHUSDT --days 7
python -m quant_project.cli sync-futures-um-rest --symbols BTCUSDT,ETHUSDT --days 7
EOF

cat > .env.example <<'EOF'
CH_HOST=localhost
CH_PORT=9000
CH_USER=default
CH_PASSWORD=
CH_DATABASE=market_data
CH_SECURE=false

HTTP_TIMEOUT_SECONDS=30
HTTP_MAX_RETRIES=5
HTTP_BACKOFF_SECONDS=1.2
EOF

cat > Makefile <<'EOF'
.PHONY: install ddl backfill-spot backfill-fut sync-spot sync-fut
install:
	python -m venv .venv && . .venv/bin/activate && pip install -e .

ddl:
	bash scripts/bootstrap_clickhouse.sh

backfill-spot:
	python -m quant_project.cli backfill-spot --symbols BTCUSDT,ETHUSDT --start 2015-01 --end 2025-08

backfill-fut:
	python -m quant_project.cli backfill-futures-um --symbols BTCUSDT,ETHUSDT --start 2019-09 --end 2025-08

sync-spot:
	python -m quant_project.cli sync-spot-rest --symbols BTCUSDT,ETHUSDT --days 7

sync-fut:
	python -m quant_project.cli sync-futures-um-rest --symbols BTCUSDT,ETHUSDT --days 7
EOF

echo "Root files written."
