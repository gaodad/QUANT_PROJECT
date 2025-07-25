#!/usr/bin/env python3
"""
Test script for the improved Binance API downloader with data cleaning.
This script tests the data quality and cleaning mechanisms.
"""

import sys
import os
import logging
from datetime import datetime, timedelta

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.data_downloader.binance_api_downloader import BinanceAPIDownloader
from common.database.clickhouse_client import ClickHouseClient

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_data_quality():
    """Test data quality and cleaning mechanisms."""
    logger.info("🧪 Starting data quality test...")

    # Initialize downloader
    downloader = BinanceAPIDownloader()

    # Test with a few symbols first
    test_symbols = ["BTCUSDT", "ETHUSDT", "BNBUSDT"]

    # Test date range (last 30 days)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)

    logger.info(f"Testing with symbols: {test_symbols}")
    logger.info(f"Date range: {start_date.date()} to {end_date.date()}")

    # Test spot market daily data
    logger.info("\n📊 Testing spot market daily data...")

    for symbol in test_symbols:
        logger.info(f"\n🔍 Testing {symbol}...")

        try:
            # Download data
            df = downloader.download_symbol_klines(
                symbol=symbol,
                interval="1d",
                start_date=start_date,
                end_date=end_date,
                market_type="spot",
            )

            if df is not None and not df.empty:
                logger.info(f"✅ Downloaded {len(df)} records for {symbol}")

                # Validate data quality
                validate_data_quality(df, symbol)

                # Save to database
                downloader.save_to_database(df, "spot", "1d")

            else:
                logger.warning(f"❌ No data received for {symbol}")

        except Exception as e:
            logger.error(f"❌ Error testing {symbol}: {e}")

    # Test database connectivity and data retrieval
    logger.info("\n🗄️ Testing database connectivity...")
    test_database_data()

    downloader.close()
    logger.info("\n✅ Data quality test completed!")


def validate_data_quality(df, symbol):
    """Validate the quality of downloaded data."""
    logger.info(f"🔍 Validating data quality for {symbol}...")

    # Check basic structure
    required_columns = [
        "timestamp",
        "symbol",
        "interval",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "quote_volume",
        "trade_count",
        "close_time",
        "taker_buy_base_volume",
        "taker_buy_quote_volume",
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        logger.error(f"❌ Missing columns: {missing_columns}")
        return False

    # Check data types
    if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
        logger.error(f"❌ Timestamp column is not datetime type")
        return False

    # Check for NaN values in critical columns
    critical_columns = ["timestamp", "open", "high", "low", "close", "volume"]
    nan_counts = df[critical_columns].isnull().sum()
    if nan_counts.any():
        logger.warning(f"⚠️ NaN values found: {nan_counts[nan_counts > 0].to_dict()}")

    # Check OHLC relationships
    invalid_ohlc = (
        (df["high"] < df["low"])
        | (df["high"] < df["open"])
        | (df["high"] < df["close"])
        | (df["low"] > df["open"])
        | (df["low"] > df["close"])
    ).sum()

    if invalid_ohlc > 0:
        logger.warning(f"⚠️ Found {invalid_ohlc} rows with invalid OHLC relationships")

    # Check for negative prices
    price_columns = ["open", "high", "low", "close"]
    negative_prices = (df[price_columns] <= 0).sum().sum()
    if negative_prices > 0:
        logger.warning(f"⚠️ Found {negative_prices} negative or zero prices")

    # Check for duplicates
    duplicates = df.duplicated(subset=["symbol", "timestamp"]).sum()
    if duplicates > 0:
        logger.warning(f"⚠️ Found {duplicates} duplicate records")

    # Check timestamp continuity
    df_sorted = df.sort_values("timestamp")
    time_gaps = df_sorted["timestamp"].diff().dt.total_seconds() / 3600  # hours
    large_gaps = (time_gaps > 48).sum()  # gaps larger than 48 hours for daily data
    if large_gaps > 0:
        logger.warning(f"⚠️ Found {large_gaps} large time gaps (>48h)")

    # Summary statistics
    logger.info(f"📊 Data summary for {symbol}:")
    logger.info(f"   Records: {len(df)}")
    logger.info(f"   Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    logger.info(f"   Price range: ${df['close'].min():.4f} - ${df['close'].max():.4f}")
    logger.info(f"   Avg volume: {df['volume'].mean():.2f}")

    return True


def test_database_data():
    """Test database connectivity and data retrieval."""
    try:
        db_client = ClickHouseClient()

        # Test connection
        result = db_client.execute_query("SELECT 1 as test")
        if result:
            logger.info("✅ Database connection successful")

        # Check table data
        tables = [
            "crypto_klines_1d",
            "crypto_klines_1m",
            "futures_klines_1d",
            "futures_klines_1m",
        ]

        for table in tables:
            try:
                count_query = f"SELECT COUNT(*) as count FROM quant_trading.{table}"
                result = db_client.execute_query(count_query)
                if result:
                    count = result[0][0]  # ClickHouse returns tuples
                    logger.info(f"📊 Table {table}: {count} records")

                    if count > 0:
                        # Get sample data
                        sample_query = f"SELECT * FROM quant_trading.{table} LIMIT 3"
                        sample_result = db_client.execute_query(sample_query)
                        if sample_result:
                            logger.info(
                                f"   Sample data: {len(sample_result)} rows retrieved"
                            )

            except Exception as e:
                logger.warning(f"⚠️ Could not query table {table}: {e}")

        db_client.close()

    except Exception as e:
        logger.error(f"❌ Database test failed: {e}")


if __name__ == "__main__":
    import pandas as pd

    test_data_quality()
