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
