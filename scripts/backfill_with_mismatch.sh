env VERIFY_EXISTING=1 \
    REPAIR_ON_MISMATCH=1 \
    DROP_PARTITIONS=0 \
    USE_LIGHTWEIGHT_DELETE=1 \
    SYMBOLS_FILE=symbols_spot_final.txt \
    START=2015-01 END=2018-08 \
    CHANNEL=spot TABLE=market_data.ohlcv_1m \
    CONFIRM=YES \
bash scripts/13_drop_and_refill_months.sh