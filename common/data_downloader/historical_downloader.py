"""
Historical data downloader for crypto and stock markets.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from config.settings_simple import get_settings
from config.logging import get_logger
from common.data_sources.binance_client import get_client as get_binance_client
from common.data_sources.stock_client import get_client as get_stock_client
from common.database.clickhouse_client import get_client as get_db_client

logger = get_logger(__name__)


class HistoricalDownloader:
    """Historical data downloader for multiple markets."""
    
    def __init__(self):
        """Initialize the downloader."""
        self.settings = get_settings()
        self.binance_client = get_binance_client()
        self.stock_client = get_stock_client()
        self.db_client = get_db_client()
        
        logger.info("Initialized HistoricalDownloader")
    
    def download_crypto_data(
        self,
        symbols: List[str],
        intervals: List[str] = ['1h', '4h', '1d'],
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        save_to_db: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """
        Download historical crypto data.
        
        Args:
            symbols: List of crypto symbols (e.g., ['BTC/USDT', 'ETH/USDT'])
            intervals: List of time intervals
            start_date: Start date for data download
            end_date: End date for data download
            save_to_db: Whether to save data to database
            
        Returns:
            Dictionary of DataFrames with downloaded data
        """
        if start_date is None:
            start_date = datetime.now() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now()
        
        logger.info(f"Downloading crypto data for {len(symbols)} symbols, {len(intervals)} intervals")
        
        results = {}
        total_tasks = len(symbols) * len(intervals)
        completed_tasks = 0
        
        for symbol in symbols:
            for interval in intervals:
                try:
                    logger.info(f"Downloading {symbol} {interval} data...")
                    
                    # Download data from Binance client
                    df = self.binance_client.get_klines(
                        symbol=symbol,
                        interval=interval,
                        start_time=start_date,
                        end_time=end_date,
                        limit=1000
                    )
                    
                    if not df.empty:
                        key = f"{symbol}_{interval}"
                        results[key] = df
                        
                        # Save to database if requested
                        if save_to_db:
                            self.db_client.insert_crypto_klines(df)
                        
                        logger.info(f"Downloaded {len(df)} records for {symbol} {interval}")
                    
                    completed_tasks += 1
                    progress = (completed_tasks / total_tasks) * 100
                    logger.info(f"Progress: {progress:.1f}% ({completed_tasks}/{total_tasks})")
                    
                    # Rate limiting
                    time.sleep(0.1)
                    
                except Exception as e:
                    logger.error(f"Failed to download {symbol} {interval}: {e}")
                    continue
        
        logger.info(f"Crypto data download completed. Downloaded {len(results)} datasets")
        return results
    
    def download_stock_data(
        self,
        symbols: List[str],
        market: str = 'A股',
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        save_to_db: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """
        Download historical stock data.
        
        Args:
            symbols: List of stock symbols
            market: Market type ('A股', 'US', etc.)
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            save_to_db: Whether to save data to database
            
        Returns:
            Dictionary of DataFrames with downloaded data
        """
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        logger.info(f"Downloading stock data for {len(symbols)} symbols in {market}")
        
        results = {}
        
        for i, symbol in enumerate(symbols):
            try:
                logger.info(f"Downloading {symbol} data...")
                
                # Download data from stock client
                df = self.stock_client.get_klines(
                    symbol=symbol,
                    start_date=start_date,
                    end_date=end_date,
                    market=market
                )
                
                if not df.empty:
                    results[symbol] = df
                    
                    # Save to database if requested
                    if save_to_db:
                        self.db_client.insert_stock_klines(df)
                    
                    logger.info(f"Downloaded {len(df)} records for {symbol}")
                
                progress = ((i + 1) / len(symbols)) * 100
                logger.info(f"Progress: {progress:.1f}% ({i + 1}/{len(symbols)})")
                
                # Rate limiting
                time.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Failed to download {symbol}: {e}")
                continue
        
        logger.info(f"Stock data download completed. Downloaded {len(results)} datasets")
        return results
    
    def download_popular_crypto_data(
        self,
        days: int = 30,
        intervals: List[str] = ['1h', '4h', '1d']
    ) -> Dict[str, pd.DataFrame]:
        """
        Download data for popular crypto symbols.
        
        Args:
            days: Number of days of historical data
            intervals: List of time intervals
            
        Returns:
            Dictionary of DataFrames with downloaded data
        """
        popular_symbols = [
            'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'ADA/USDT', 'XRP/USDT',
            'SOL/USDT', 'DOT/USDT', 'DOGE/USDT', 'AVAX/USDT', 'MATIC/USDT'
        ]
        
        start_date = datetime.now() - timedelta(days=days)
        end_date = datetime.now()
        
        return self.download_crypto_data(
            symbols=popular_symbols,
            intervals=intervals,
            start_date=start_date,
            end_date=end_date
        )
    
    def download_popular_stock_data(
        self,
        market: str = 'A股',
        days: int = 365
    ) -> Dict[str, pd.DataFrame]:
        """
        Download data for popular stock symbols.
        
        Args:
            market: Market type
            days: Number of days of historical data
            
        Returns:
            Dictionary of DataFrames with downloaded data
        """
        if market == 'A股':
            popular_symbols = [
                '000001', '000002', '600036', '600519', '000858',
                '002415', '000725', '600276', '002594', '300059'
            ]
        else:
            popular_symbols = [
                'AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA',
                'META', 'NVDA', 'NFLX', 'BABA', 'TSM'
            ]
        
        start_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        end_date = datetime.now().strftime('%Y-%m-%d')
        
        return self.download_stock_data(
            symbols=popular_symbols,
            market=market,
            start_date=start_date,
            end_date=end_date
        )
    
    def get_download_status(self) -> Dict[str, Any]:
        """
        Get download status and statistics.
        
        Returns:
            Dictionary with download statistics
        """
        # TODO: Implement actual database queries for statistics
        status = {
            'crypto_symbols_count': 0,
            'stock_symbols_count': 0,
            'total_records': 0,
            'last_update': None,
            'data_coverage': {
                'crypto': {'1h': 0, '4h': 0, '1d': 0},
                'stock': {'daily': 0}
            }
        }
        
        logger.info("Retrieved download status")
        return status


# Global downloader instance
_downloader: Optional[HistoricalDownloader] = None


def get_downloader() -> HistoricalDownloader:
    """Get the global downloader instance."""
    global _downloader
    if _downloader is None:
        _downloader = HistoricalDownloader()
    return _downloader


def download_sample_data() -> Dict[str, pd.DataFrame]:
    """Download sample data for testing."""
    downloader = get_downloader()
    
    # Download small sample of crypto data
    crypto_data = downloader.download_crypto_data(
        symbols=['BTC/USDT', 'ETH/USDT'],
        intervals=['1h'],
        start_date=datetime.now() - timedelta(days=7),
        end_date=datetime.now(),
        save_to_db=False
    )
    
    # Download small sample of stock data
    stock_data = downloader.download_stock_data(
        symbols=['000001', '600519'],
        market='A股',
        start_date=(datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
        end_date=datetime.now().strftime('%Y-%m-%d'),
        save_to_db=False
    )
    
    return {**crypto_data, **stock_data}
