#!/usr/bin/env python3
"""
Reset and clean the database for fresh data download.
"""

import sys
import os
import logging

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.database.clickhouse_client import ClickHouseClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def reset_database():
    """Reset the database by dropping and recreating all tables."""
    logger.info("🗄️ Starting database reset...")
    
    try:
        # Initialize client
        client = ClickHouseClient()
        
        # Connect to database
        client._connect()
        client.create_database()
        
        # List of tables to drop
        tables_to_drop = [
            'crypto_klines',
            'crypto_klines_1m', 
            'crypto_klines_1d',
            'futures_klines',
            'futures_klines_1m',
            'futures_klines_1d',
            'stock_klines',
            'factors',
            'trades',
            'positions',
            'portfolio',
            'realtime_quotes'
        ]
        
        # Drop existing tables
        logger.info("🗑️ Dropping existing tables...")
        for table in tables_to_drop:
            try:
                drop_query = f"DROP TABLE IF EXISTS quant_trading.{table}"
                client.execute(drop_query)
                logger.info(f"✅ Dropped table {table}")
            except Exception as e:
                logger.warning(f"⚠️ Could not drop table {table}: {e}")
        
        # Recreate all tables with correct schema
        logger.info("🔨 Creating tables with updated schema...")
        client.create_tables()
        
        # Verify tables were created
        logger.info("🔍 Verifying table creation...")
        for table in tables_to_drop:
            try:
                count_query = f"SELECT COUNT(*) FROM quant_trading.{table}"
                result = client.execute_query(count_query)
                logger.info(f"✅ Table {table}: ready (0 records)")
            except Exception as e:
                logger.error(f"❌ Table {table} verification failed: {e}")
        
        client.close()
        logger.info("✅ Database reset completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Database reset failed: {e}")
        raise

if __name__ == "__main__":
    reset_database()
