#!/usr/bin/env python3
"""
Script to download top 500 cryptocurrency data from Binance Vision.
Downloads both spot and futures market data and stores in ClickHouse database.
"""

import sys
import argparse
from datetime import datetime
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from config.logging import get_logger
from common.database.clickhouse_client import ClickHouseClient, initialize_database
from common.data_downloader.binance_market_downloader import BinanceMarketDownloader

logger = get_logger(__name__)


def main():
    """Main function to download cryptocurrency data."""
    parser = argparse.ArgumentParser(
        description="Download top 500 cryptocurrency data from Binance Vision"
    )
    parser.add_argument(
        "--days", 
        type=int, 
        default=7, 
        help="Number of days to download (default: 7)"
    )
    parser.add_argument(
        "--interval", 
        type=str, 
        default="1m", 
        choices=["1m", "5m", "15m", "1h", "4h", "1d"],
        help="Kline interval (default: 1m)"
    )
    parser.add_argument(
        "--no-futures", 
        action="store_true", 
        help="Skip futures data download"
    )
    parser.add_argument(
        "--limit", 
        type=int, 
        default=500, 
        help="Number of top symbols to download (default: 500)"
    )
    parser.add_argument(
        "--workers", 
        type=int, 
        default=5, 
        help="Number of concurrent download workers (default: 5)"
    )
    
    args = parser.parse_args()
    
    logger.info("=" * 80)
    logger.info("🚀 Starting Binance Cryptocurrency Data Download")
    logger.info("=" * 80)
    logger.info(f"📊 Parameters:")
    logger.info(f"   - Days: {args.days}")
    logger.info(f"   - Interval: {args.interval}")
    logger.info(f"   - Include Futures: {not args.no_futures}")
    logger.info(f"   - Symbol Limit: {args.limit}")
    logger.info(f"   - Workers: {args.workers}")
    logger.info("=" * 80)
    
    try:
        # Initialize database
        logger.info("🔧 Initializing database...")
        initialize_database()
        logger.info("✅ Database initialized successfully")
        
        # Create downloader
        logger.info("🔧 Creating downloader...")
        downloader = BinanceMarketDownloader(max_workers=args.workers)
        
        # Download data
        logger.info("📥 Starting data download...")
        start_time = datetime.now()
        
        results = downloader.download_top_500_crypto_data(
            days=args.days,
            interval=args.interval,
            include_futures=not args.no_futures
        )
        
        end_time = datetime.now()
        duration = end_time - start_time
        
        # Print summary
        logger.info("=" * 80)
        logger.info("📊 Download Summary")
        logger.info("=" * 80)
        
        total_symbols = 0
        total_records = 0
        
        for market_type, market_data in results.items():
            market_symbols = len(market_data)
            market_records = sum(len(df) for df in market_data.values())
            
            logger.info(f"📈 {market_type.upper()} Market:")
            logger.info(f"   - Symbols: {market_symbols}")
            logger.info(f"   - Records: {market_records:,}")
            
            total_symbols += market_symbols
            total_records += market_records
            
            # Show top 10 symbols by record count
            if market_data:
                top_symbols = sorted(
                    market_data.items(), 
                    key=lambda x: len(x[1]), 
                    reverse=True
                )[:10]
                
                logger.info(f"   - Top symbols:")
                for symbol, df in top_symbols:
                    logger.info(f"     * {symbol}: {len(df):,} records")
        
        logger.info("=" * 80)
        logger.info(f"🎉 Download completed successfully!")
        logger.info(f"⏱️  Duration: {duration}")
        logger.info(f"📊 Total symbols: {total_symbols}")
        logger.info(f"📊 Total records: {total_records:,}")
        logger.info("=" * 80)
        
        # Verify data in database
        logger.info("🔍 Verifying data in database...")
        db_client = ClickHouseClient()
        
        # Check spot data
        spot_count = db_client.execute("SELECT COUNT(*) FROM crypto_klines_1m")
        logger.info(f"📊 Spot records in database: {spot_count:,}")
        
        if not args.no_futures:
            # Check futures data
            futures_count = db_client.execute("SELECT COUNT(*) FROM futures_klines_1m")
            logger.info(f"📊 Futures records in database: {futures_count:,}")
        
        # Show sample data
        logger.info("📋 Sample data from database:")
        sample_data = db_client.query_to_dataframe(
            "SELECT * FROM crypto_klines_1m ORDER BY timestamp DESC LIMIT 5"
        )
        logger.info(f"\n{sample_data}")
        
        logger.info("✅ Data verification completed")
        
    except KeyboardInterrupt:
        logger.warning("⚠️  Download interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Download failed: {e}")
        sys.exit(1)
    finally:
        try:
            downloader.close()
        except:
            pass


if __name__ == "__main__":
    main()
