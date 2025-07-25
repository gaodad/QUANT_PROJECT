#!/usr/bin/env python3
"""
Quick progress checker for cryptocurrency data download.
"""

import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from common.database.clickhouse_client import ClickHouseClient

def check_progress():
    """Check download progress quickly."""
    print("📊 Checking download progress...")
    
    try:
        client = ClickHouseClient()
        
        # Check all tables
        tables = [
            ('crypto_klines_1d', 'Spot Daily'),
            ('crypto_klines_1m', 'Spot Minute'),
            ('futures_klines_1d', 'Futures Daily'),
            ('futures_klines_1m', 'Futures Minute')
        ]
        
        print("=" * 60)
        
        for table, description in tables:
            try:
                # Get basic stats
                count_query = f"SELECT COUNT(*) FROM quant_trading.{table}"
                total_count = client.execute_query(count_query)[0][0]
                
                if total_count > 0:
                    # Get symbol count
                    symbol_query = f"SELECT COUNT(DISTINCT symbol) FROM quant_trading.{table}"
                    symbol_count = client.execute_query(symbol_query)[0][0]
                    
                    print(f"✅ {description:15}: {total_count:>12,} records, {symbol_count:>3} symbols")
                else:
                    print(f"❌ {description:15}: {'No data':>12}")
                    
            except Exception as e:
                print(f"⚠️ {description:15}: Error - {e}")
        
        print("=" * 60)
        client.close()
        
    except Exception as e:
        print(f"❌ Failed to check progress: {e}")

if __name__ == "__main__":
    check_progress()
