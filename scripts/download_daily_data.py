#!/usr/bin/env python3
"""
Download daily data for top 500 cryptocurrencies by market cap.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from common.data_downloader.binance_market_downloader import BinanceMarketDownloader
from common.database.clickhouse_client import ClickHouseClient
from config.logging import get_logger


def main():
    """Download daily data for top 500 cryptocurrencies."""

    # Setup logging
    logger = get_logger("daily_data_download")

    try:
        # Initialize database client
        logger.info("Initializing ClickHouse client...")
        db_client = ClickHouseClient(
            host="localhost",
            port=8123,
            username="default",
            password="gaoyang11235",
            database="quant_trading",
        )

        # Test database connection by creating database and tables
        try:
            db_client.create_database()
            db_client.create_tables()
            logger.info("Database connection and setup successful")
        except Exception as e:
            logger.error(f"Failed to setup database: {e}")
            return False

        # Initialize downloader
        logger.info("Initializing Binance market downloader...")
        downloader = BinanceMarketDownloader(
            max_workers=10  # Reduced workers for stability
        )

        # First, let's test getting the top symbols by market cap
        logger.info("Getting top 500 symbols by market cap...")
        spot_symbols = downloader.get_top_symbols_by_market_cap(500)
        logger.info(f"Found {len(spot_symbols)} spot symbols")
        logger.info(f"Top 20 symbols: {spot_symbols[:20]}")

        # Get futures symbols
        futures_symbols = downloader.get_top_symbols(500, "futures")
        logger.info(f"Found {len(futures_symbols)} futures symbols")
        logger.info(f"Top 20 futures symbols: {futures_symbols[:20]}")

        # Download daily data for the last 3 years
        logger.info("Starting daily data download for top 500 cryptocurrencies...")
        logger.info(
            "This will download 3 years of daily data for both spot and futures markets"
        )

        results = downloader.download_daily_data_for_top_500(
            years=3, include_futures=True
        )

        # Summary
        logger.info("Download completed!")
        for market_type, market_data in results.items():
            logger.info(
                f"{market_type.capitalize()} market: {len(market_data)} symbols downloaded"
            )
            total_records = sum(len(df) for df in market_data.values())
            logger.info(f"{market_type.capitalize()} total records: {total_records}")

        return True

    except Exception as e:
        logger.error(f"Error during download: {e}")
        return False

    finally:
        # Cleanup
        try:
            downloader.close()
            db_client.close()
        except:
            pass


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
