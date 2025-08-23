#!/usr/bin/env bash
set -euo pipefail
python -m quant_project.cli backfill-futures-um --symbols BTCUSDT,ETHUSDT --start 2019-09 --end 2025-08
