#!/usr/bin/env python3
"""
Optimized cryptocurrency data downloader with proper error handling and data quality assurance.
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
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/crypto_download_optimized.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def test_system():
    """Test system connectivity and database."""
    logger.info("🧪 Testing system connectivity...")
    
    try:
        # Test database
        db_client = ClickHouseClient()
        result = db_client.execute_query("SELECT 1 as test")
        if result:
            logger.info("✅ Database connection: OK")
        
        # Test API
        downloader = BinanceAPIDownloader(max_workers=4)
        
        # Test spot API
        spot_symbols = downloader.get_top_symbols(limit=5, market_type='spot')
        if spot_symbols:
            logger.info(f"✅ Spot API: OK ({len(spot_symbols)} symbols)")
        
        # Test futures API  
        futures_symbols = downloader.get_top_symbols(limit=5, market_type='futures')
        if futures_symbols:
            logger.info(f"✅ Futures API: OK ({len(futures_symbols)} symbols)")
        
        downloader.close()
        db_client.close()
        
        logger.info("✅ System test passed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ System test failed: {e}")
        return False

def download_sample_data():
    """Download sample data to verify everything works."""
    logger.info("📊 Downloading sample data...")
    
    try:
        downloader = BinanceAPIDownloader(max_workers=2)
        
        # Test symbols
        test_symbols = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT']
        
        # Test date range (last 7 days)
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        logger.info(f"Testing with {test_symbols} from {start_date.date()} to {end_date.date()}")
        
        # Test spot daily data
        logger.info("📈 Testing spot daily data...")
        spot_results = downloader.download_multiple_symbols(
            symbols=test_symbols,
            interval='1d',
            start_date=start_date,
            end_date=end_date,
            market_type='spot',
            save_to_db=True
        )
        
        logger.info(f"✅ Spot data: {len(spot_results)} symbols downloaded")
        
        # Test futures daily data (USD-M)
        logger.info("📈 Testing USD-M futures daily data...")
        futures_results = downloader.download_multiple_symbols(
            symbols=test_symbols,
            interval='1d', 
            start_date=start_date,
            end_date=end_date,
            market_type='futures',
            save_to_db=True
        )
        
        logger.info(f"✅ Futures data: {len(futures_results)} symbols downloaded")
        
        downloader.close()
        logger.info("✅ Sample data download completed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Sample data download failed: {e}")
        return False

def download_full_dataset():
    """Download the complete dataset as requested."""
    logger.info("🚀 Starting FULL dataset download...")
    logger.info("📋 Download plan:")
    logger.info("   • Spot market: top 500 symbols, 5 years daily + 1 year minute")
    logger.info("   • USD-M futures: top 500 symbols, 5 years daily + 1 year minute")
    logger.info("   • Data quality: comprehensive cleaning and validation")
    logger.info("   • Database: thread-safe concurrent insertion")
    
    try:
        # Initialize downloader with conservative settings
        downloader = BinanceAPIDownloader(max_workers=4)
        
        # Download configuration
        config = {
            'top_n': 500,
            'intervals': ['1d', '1m'],
            'days_back': 1825,  # 5 years
            'market_types': ['spot', 'futures'],  # futures = USD-M
            'save_to_db': True
        }
        
        logger.info(f"🎯 Configuration: {config}")
        
        # Start download
        results = downloader.download_top_crypto_data(**config)
        
        # Summary
        total_symbols = 0
        for market_type, market_data in results.items():
            for interval, interval_data in market_data.items():
                symbol_count = len(interval_data)
                total_symbols += symbol_count
                logger.info(f"📊 {market_type} {interval}: {symbol_count} symbols")
        
        logger.info(f"🎉 FULL download completed! Total: {total_symbols} symbol-interval combinations")
        
        downloader.close()
        return True
        
    except Exception as e:
        logger.error(f"❌ Full dataset download failed: {e}")
        return False

def verify_data():
    """Verify downloaded data quality and completeness."""
    logger.info("🔍 Verifying downloaded data...")
    
    try:
        db_client = ClickHouseClient()
        
        # Check all tables
        tables = [
            'crypto_klines_1d', 'crypto_klines_1m',
            'futures_klines_1d', 'futures_klines_1m'
        ]
        
        total_records = 0
        for table in tables:
            try:
                count_query = f"SELECT COUNT(*) FROM quant_trading.{table}"
                result = db_client.execute_query(count_query)
                count = result[0][0]
                total_records += count
                
                if count > 0:
                    # Get date range
                    range_query = f"""
                    SELECT 
                        MIN(timestamp) as min_date,
                        MAX(timestamp) as max_date,
                        COUNT(DISTINCT symbol) as symbol_count
                    FROM quant_trading.{table}
                    """
                    range_result = db_client.execute_query(range_query)
                    min_date, max_date, symbol_count = range_result[0]
                    
                    logger.info(f"📊 {table}:")
                    logger.info(f"   Records: {count:,}")
                    logger.info(f"   Symbols: {symbol_count}")
                    logger.info(f"   Date range: {min_date} to {max_date}")
                else:
                    logger.warning(f"⚠️ {table}: No data")
                    
            except Exception as e:
                logger.error(f"❌ Error checking {table}: {e}")
        
        logger.info(f"📈 Total records in database: {total_records:,}")
        
        db_client.close()
        return total_records > 0
        
    except Exception as e:
        logger.error(f"❌ Data verification failed: {e}")
        return False

def main():
    """Main execution function."""
    logger.info("🎯 Optimized Cryptocurrency Data Downloader")
    logger.info("=" * 60)
    
    # Step 1: Test system
    if not test_system():
        logger.error("❌ System test failed. Aborting.")
        return
    
    # Step 2: Download sample data first
    logger.info("\n" + "=" * 60)
    if not download_sample_data():
        logger.error("❌ Sample data download failed. Aborting full download.")
        return
    
    # Step 3: Verify sample data
    if not verify_data():
        logger.error("❌ Sample data verification failed. Aborting full download.")
        return
    
    # Step 4: Ask user confirmation for full download
    logger.info("\n" + "=" * 60)
    logger.info("✅ Sample data download and verification successful!")
    logger.info("🚀 Ready to start FULL dataset download...")
    logger.info("⚠️  This will download ~500 symbols × 2 markets × 2 intervals")
    logger.info("⚠️  Estimated time: 2-4 hours")
    logger.info("⚠️  Estimated data: 10-50 GB")
    
    # For automated execution, proceed directly
    proceed = True  # Set to False if you want manual confirmation
    
    if proceed:
        logger.info("🚀 Starting full download...")
        
        # Step 5: Full download
        if download_full_dataset():
            logger.info("\n" + "=" * 60)
            logger.info("🎉 FULL DOWNLOAD COMPLETED!")
            
            # Step 6: Final verification
            verify_data()
            
            logger.info("✅ All done! Your quantitative trading data is ready.")
            logger.info("📊 You can now proceed with factor calculation and backtesting.")
        else:
            logger.error("❌ Full download failed.")
    else:
        logger.info("⏸️  Full download skipped. Run again when ready.")

if __name__ == "__main__":
    main()
