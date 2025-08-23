#!/usr/bin/env bash
# 兼容旧入口：转发到 new 脚本，但默认改用 symbols_spot_final.txt
exec "$(dirname "$0")/11_backfill_spot_final.sh"
