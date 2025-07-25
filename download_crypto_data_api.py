#!/usr/bin/env python3
"""
Cryptocurrency Data Download Script using Binance REST API

This script downloads cryptocurrency market data using Binance's official REST API
instead of the unreliable Binance Vision data source.

Features:
- Downloads top 500 cryptocurrencies by volume
- 5 years of daily data + 1 year of minute data
- Both spot and futures markets
- Reliable data quality with proper error handling
- Automatic database storage
"""

import sys
import os
import logging
from datetime import datetime

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.data_downloader.binance_api_downloader import BinanceAPIDownloader
from common.database.clickhouse_client import ClickHouseClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/crypto_download_api.log')
    ]
)

logger = logging.getLogger(__name__)

def test_api_connection():
    """Test basic API connectivity"""
    logger.info("🔍 Testing Binance API connection...")
    
    downloader = BinanceAPIDownloader(max_workers=1)
    
    try:
        # Test getting exchange info
        exchange_info = downloader.get_exchange_info("spot")
        if exchange_info:
            symbol_count = len(exchange_info.get('symbols', []))
            logger.info(f"✅ Spot API working - {symbol_count} symbols available")
        else:
            logger.error("❌ Failed to get spot exchange info")
            return False
        
        # Test getting top symbols
        top_symbols = downloader.get_top_symbols(limit=10, market_type="spot")
        if top_symbols:
            logger.info(f"✅ Top symbols: {top_symbols[:5]}...")
        else:
            logger.error("❌ Failed to get top symbols")
            return False
        
        # Test downloading sample data
        logger.info("🧪 Testing sample data download...")
        df = downloader.download_symbol_klines(
            symbol="BTCUSDT",
            interval="1d",
            start_date="2025-06-01",
            end_date="2025-06-14",
            market_type="spot"
        )
        
        if df is not None and not df.empty:
            logger.info(f"✅ Sample download successful - {len(df)} records")
            logger.info(f"   Columns: {list(df.columns)}")
            logger.info(f"   Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
            logger.info(f"   Sample data:\n{df.head(2)}")
        else:
            logger.error("❌ Sample download failed")
            return False
        
        downloader.close()
        logger.info("✅ API connection test passed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ API test failed: {e}")
        downloader.close()
        return False

def download_full_dataset():
    """Download the complete cryptocurrency dataset"""
    logger.info("🚀 Starting full cryptocurrency dataset download...")
    
    # Initialize downloader
    db_client = ClickHouseClient()
    downloader = BinanceAPIDownloader(db_client=db_client, max_workers=8)
    
    try:
        # Download configuration
        config = {
            'top_n': 500,
            'intervals': ['1d', '1m'],
            'days_back': 1825,  # 5 years
            'market_types': ['spot', 'futures'],
            'save_to_db': True
        }
        
        logger.info("📋 Download configuration:")
        for key, value in config.items():
            logger.info(f"   {key}: {value}")
        
        # Start download
        start_time = datetime.now()
        results = downloader.download_top_crypto_data(**config)
        end_time = datetime.now()
        
        # Summary
        duration = end_time - start_time
        logger.info(f"\n📊 Download Summary:")
        logger.info(f"   Duration: {duration}")
        logger.info(f"   Markets processed: {len(results)}")
        
        for market_type, market_data in results.items():
            logger.info(f"\n   {market_type.upper()} Market:")
            for interval, interval_data in market_data.items():
                successful_symbols = len([s for s, df in interval_data.items() if df is not None])
                logger.info(f"     {interval}: {successful_symbols} symbols downloaded")
        
        downloader.close()
        logger.info("\n✅ Full dataset download completed!")
        
        return True
        
    except KeyboardInterrupt:
        logger.warning("⚠️  Download interrupted by user")
        downloader.close()
        return False
    except Exception as e:
        logger.error(f"❌ Download failed: {e}")
        downloader.close()
        return False

def verify_database_data():
    """Verify the downloaded data in database"""
    logger.info("🔍 Verifying database data...")
    
    db_client = ClickHouseClient()
    
    tables = [
        'crypto_klines_1d',
        'crypto_klines_1m', 
        'futures_klines_1d',
        'futures_klines_1m'
    ]
    
    for table in tables:
        try:
            # Get basic stats
            query = f"""
            SELECT 
                COUNT(*) as total_records,
                COUNT(DISTINCT symbol) as unique_symbols,
                MIN(timestamp) as earliest_date,
                MAX(timestamp) as latest_date,
                COUNT(*) / COUNT(DISTINCT symbol) as avg_records_per_symbol
            FROM quant_trading.{table}
            """
            
            result = db_client.execute_query(query)
            if result:
                stats = result[0]
                logger.info(f"\n📊 {table}:")
                logger.info(f"   Total records: {stats[0]:,}")
                logger.info(f"   Unique symbols: {stats[1]}")
                logger.info(f"   Date range: {stats[2]} to {stats[3]}")
                logger.info(f"   Avg records/symbol: {stats[4]:.1f}")
            
        except Exception as e:
            logger.error(f"❌ Failed to verify {table}: {e}")
    
    logger.info("✅ Database verification completed!")

def main():
    """Main execution function"""
    logger.info("🎯 Cryptocurrency Data Download using Binance REST API")
    logger.info("=" * 60)
    
    try:
        # Step 1: Test API connection
        if not test_api_connection():
            logger.error("❌ API connection test failed, aborting")
            return 1
        
        # Step 2: Download full dataset
        logger.info("\n" + "=" * 60)
        if not download_full_dataset():
            logger.error("❌ Full dataset download failed")
            return 1
        
        # Step 3: Verify data
        logger.info("\n" + "=" * 60)
        verify_database_data()
        
        logger.info("\n🎉 All operations completed successfully!")
        return 0
        
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
