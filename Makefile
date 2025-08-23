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
