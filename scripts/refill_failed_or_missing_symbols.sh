# 只补失败清单里的（示例：仅现货，按月份跑）
awk -F, '$1=="spot"{print $3" "$2}' refill_failed.csv \
| while read sym ym; do
  env SYMBOLS_FILE=<(printf "%s\n" "$sym") \
      START="$ym" END="$(date -u -d "$ym-01 +1 month" +%Y-%m)" \
      CHANNEL=spot TABLE=market_data.ohlcv_1m \
      DROP_PARTITIONS=0 CONFIRM=YES \
  bash 13_drop_and_refill_months.sh
done