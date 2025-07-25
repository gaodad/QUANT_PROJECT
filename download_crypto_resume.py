#!/usr/bin/env python3
"""
Cryptocurrency data downloader with resume capability.
Automatically detects existing data and continues from where it left off.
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
        logging.FileHandler('logs/crypto_download_resume.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def check_download_progress():
    """Check current download progress in database."""
    logger.info("📊 Checking current download progress...")
    
    try:
        client = ClickHouseClient()
        
        # Check all tables
        tables = [
            ('crypto_klines_1d', 'Spot Daily'),
            ('crypto_klines_1m', 'Spot Minute'),
            ('futures_klines_1d', 'Futures Daily'),
            ('futures_klines_1m', 'Futures Minute')
        ]
        
        progress_summary = {}
        
        for table, description in tables:
            try:
                # Get basic stats
                count_query = f"SELECT COUNT(*) FROM quant_trading.{table}"
                total_count = client.execute_query(count_query)[0][0]
                
                if total_count > 0:
                    # Get symbol count and date range
                    stats_query = f"""
                    SELECT 
                        COUNT(DISTINCT symbol) as symbol_count,
                        MIN(timestamp) as min_date,
                        MAX(timestamp) as max_date
                    FROM quant_trading.{table}
                    """
                    stats = client.execute_query(stats_query)[0]
                    symbol_count, min_date, max_date = stats
                    
                    progress_summary[table] = {
                        'description': description,
                        'records': total_count,
                        'symbols': symbol_count,
                        'date_range': f"{min_date} to {max_date}"
                    }
                    
                    logger.info(f"✅ {description}: {total_count:,} records, {symbol_count} symbols")
                else:
                    progress_summary[table] = {
                        'description': description,
                        'records': 0,
                        'symbols': 0,
                        'date_range': 'No data'
                    }
                    logger.info(f"❌ {description}: No data")
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not check {table}: {e}")
                progress_summary[table] = {
                    'description': description,
                    'records': 0,
                    'symbols': 0,
                    'date_range': 'Error'
                }
        
        client.close()
        return progress_summary
        
    except Exception as e:
        logger.error(f"Failed to check progress: {e}")
        return {}

def resume_download():
    """Resume cryptocurrency data download from where it left off."""
    logger.info("🚀 Starting resume download...")
    
    # Check current progress
    progress = check_download_progress()
    
    # Download configuration
    config = {
        'top_n': 500,
        'intervals': ['1d', '1m'],
        'days_back': 1825,  # 5 years
        'market_types': ['spot', 'futures'],
        'save_to_db': True
    }
    
    logger.info("📋 Download configuration:")
    logger.info(f"   • Top symbols: {config['top_n']}")
    logger.info(f"   • Intervals: {config['intervals']}")
    logger.info(f"   • Historical period: {config['days_back']} days (5 years)")
    logger.info(f"   • Markets: {config['market_types']}")
    logger.info(f"   • Resume mode: Enabled")
    
    try:
        # Initialize downloader with conservative settings
        downloader = BinanceAPIDownloader(max_workers=2)  # Reduced workers to avoid rate limits
        
        # Calculate date ranges
        end_date = datetime.now()
        start_date = end_date - timedelta(days=config['days_back'])
        minute_start_date = end_date - timedelta(days=365)  # 1 year for minute data
        
        logger.info(f"📅 Date ranges:")
        logger.info(f"   • Daily data: {start_date.date()} to {end_date.date()}")
        logger.info(f"   • Minute data: {minute_start_date.date()} to {end_date.date()}")
        
        results = {}
        
        for market_type in config['market_types']:
            logger.info(f"\n📊 Processing {market_type} market...")
            
            # Get top symbols for this market
            try:
                top_symbols = downloader.get_top_symbols(limit=config['top_n'], market_type=market_type)
                if not top_symbols:
                    logger.error(f"Failed to get top symbols for {market_type}")
                    continue
                    
                logger.info(f"🎯 Found {len(top_symbols)} top {market_type} symbols")
            except Exception as e:
                logger.error(f"Failed to get symbols for {market_type}: {e}")
                continue
            
            market_results = {}
            
            for interval in config['intervals']:
                logger.info(f"\n⏰ Processing {market_type} {interval} data...")
                
                try:
                    # Determine date range based on interval
                    if interval == "1m":
                        interval_start = minute_start_date
                    else:
                        interval_start = start_date
                    
                    # Download with resume capability
                    interval_results = downloader.download_multiple_symbols(
                        symbols=top_symbols,
                        interval=interval,
                        start_date=interval_start,
                        end_date=end_date,
                        market_type=market_type,
                        save_to_db=config['save_to_db'],
                        resume=True  # Enable resume mode
                    )
                    
                    market_results[interval] = interval_results
                    
                    if interval_results:
                        logger.info(f"✅ Downloaded {len(interval_results)} new {market_type} {interval} symbols")
                    else:
                        logger.info(f"✅ All {market_type} {interval} symbols already complete")
                        
                except Exception as e:
                    logger.error(f"Failed to download {market_type} {interval}: {e}")
                    continue
            
            results[market_type] = market_results
        
        downloader.close()
        
        # Final progress check
        logger.info("\n" + "="*60)
        logger.info("🎉 Resume download completed!")
        logger.info("📊 Final progress check:")
        
        final_progress = check_download_progress()
        
        # Calculate improvements
        for table in final_progress:
            if table in progress:
                old_records = progress[table]['records']
                new_records = final_progress[table]['records']
                improvement = new_records - old_records
                
                if improvement > 0:
                    logger.info(f"📈 {final_progress[table]['description']}: +{improvement:,} new records")
        
        logger.info("✅ All done! Your data is ready for quantitative analysis.")
        
        return results
        
    except Exception as e:
        logger.error(f"❌ Resume download failed: {e}")
        raise

def main():
    """Main execution function."""
    logger.info("🎯 Cryptocurrency Data Resume Downloader")
    logger.info("=" * 60)
    
    try:
        results = resume_download()
        logger.info("🎉 SUCCESS: Resume download completed successfully!")
        
    except KeyboardInterrupt:
        logger.info("⏸️ Download interrupted by user. Progress has been saved.")
        logger.info("💡 You can run this script again to resume from where it left off.")
        
    except Exception as e:
        logger.error(f"❌ FAILED: {e}")
        logger.info("💡 You can run this script again to retry the download.")

if __name__ == "__main__":
    main()
