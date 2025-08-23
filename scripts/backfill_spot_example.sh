#!/usr/bin/env bash
set -euo pipefail
python -m quant_project.cli backfill-spot --symbols BTCUSDT,ETHUSDT --start 2015-01 --end 2025-08
