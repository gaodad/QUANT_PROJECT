#!/usr/bin/env python3
"""
Test script to verify timestamp parsing fix
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.data_downloader.binance_market_downloader import BinanceMarketDownloader
from common.database.clickhouse_client import ClickHouseClient
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_timestamp_fix():
    """Test the timestamp parsing fix with problematic symbols"""
    
    # Initialize downloader
    db_client = ClickHouseClient()
    downloader = BinanceMarketDownloader(db_client=db_client, max_workers=1)
    
    # Test with symbols that had timestamp issues
    test_symbols = ["USDCUSDT", "NEARUSDT"]
    test_date = "2025-01-15"  # A date that had issues
    
    logger.info("🧪 Testing timestamp parsing fix...")
    
    for symbol in test_symbols:
        logger.info(f"Testing {symbol} for {test_date}")
        
        try:
            # Download data for this symbol and date
            df = downloader.download_symbol_data(
                symbol=symbol,
                date=test_date,
                interval="1d",
                market_type="spot"
            )
            
            if df is not None and not df.empty:
                logger.info(f"✅ {symbol}: Successfully processed {len(df)} records")
                logger.info(f"   Timestamp range: {df['timestamp'].min()} to {df['timestamp'].max()}")
                logger.info(f"   Close time range: {df['close_time'].min()} to {df['close_time'].max()}")
                
                # Check if timestamps are reasonable (between 2020 and 2030)
                min_ts = df['timestamp'].min()
                max_ts = df['timestamp'].max()
                
                if min_ts.year >= 2020 and max_ts.year <= 2030:
                    logger.info(f"   ✅ Timestamps are in reasonable range")
                else:
                    logger.warning(f"   ⚠️  Timestamps may be out of range: {min_ts.year}-{max_ts.year}")
                    
            else:
                logger.warning(f"⚠️  {symbol}: No data returned")
                
        except Exception as e:
            logger.error(f"❌ {symbol}: Error - {e}")
    
    downloader.close()
    logger.info("🧪 Test completed")

if __name__ == "__main__":
    test_timestamp_fix()
