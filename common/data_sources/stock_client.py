"""
Stock market data client for A-share market data collection.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Union
from datetime import datetime, timedelta
import time
from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class StockClient:
    """Stock market data client for A-share and other markets."""
    
    def __init__(self, tushare_token: Optional[str] = None):
        """
        Initialize stock client.
        
        Args:
            tushare_token: Tushare API token (optional)
        """
        settings = get_settings()
        self.tushare_token = tushare_token or settings.stock.tushare_token
        
        logger.info("Initialized Stock client")
    
    def get_stock_list(self, market: str = 'A股') -> pd.DataFrame:
        """
        Get list of stocks.
        
        Args:
            market: Market type ('A股', 'US', etc.)
            
        Returns:
            DataFrame with stock information
        """
        try:
            if market == 'A股':
                # Sample A-share stock list
                symbols = ['000001', '000002', '600036', '600519', '000858']
                names = ['平安银行', '万科A', '招商银行', '贵州茅台', '五粮液']
                df = pd.DataFrame({
                    'symbol': symbols,
                    'name': names,
                    'market': 'A股'
                })
                logger.info(f"Retrieved {len(df)} A-share stocks")
                return df
            elif market == 'US':
                # Sample US stocks
                symbols = ['AAPL', 'GOOGL', 'MSFT', 'AMZN', 'TSLA']
                names = ['Apple Inc.', 'Alphabet Inc.', 'Microsoft Corp.', 'Amazon.com Inc.', 'Tesla Inc.']
                df = pd.DataFrame({
                    'symbol': symbols,
                    'name': names,
                    'market': 'US'
                })
                logger.info(f"Retrieved {len(df)} US stocks")
                return df
            else:
                raise ValueError(f"Unsupported market: {market}")
                
        except Exception as e:
            logger.error(f"Failed to get stock list for {market}: {e}")
            raise
    
    def get_klines(self, symbol: str, start_date: Optional[str] = None,
                   end_date: Optional[str] = None, market: str = 'A股') -> pd.DataFrame:
        """
        Get stock kline/candlestick data.
        
        Args:
            symbol: Stock symbol
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            market: Market type
            
        Returns:
            DataFrame with OHLCV data
        """
        try:
            if start_date is None:
                start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
            if end_date is None:
                end_date = datetime.now().strftime('%Y-%m-%d')
            
            # Generate sample stock data
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            end_dt = datetime.strptime(end_date, '%Y-%m-%d')
            dates = pd.date_range(start=start_dt, end=end_dt, freq='D')
            
            # Filter out weekends for stock data
            dates = dates[dates.weekday < 5]
            
            np.random.seed(hash(symbol) % 2**32)
            
            # Generate realistic price data
            initial_price = 50 if market == 'A股' else 150
            returns = np.random.normal(0.001, 0.025, len(dates))
            prices = [initial_price]
            
            for ret in returns[1:]:
                prices.append(prices[-1] * (1 + ret))
            
            df = pd.DataFrame({
                'timestamp': dates,
                'open': prices,
                'high': [p * (1 + abs(np.random.normal(0, 0.02))) for p in prices],
                'low': [p * (1 - abs(np.random.normal(0, 0.02))) for p in prices],
                'close': prices,
                'volume': np.random.randint(1000000, 10000000, len(dates)),
                'amount': [p * v for p, v in zip(prices, np.random.randint(1000000, 10000000, len(dates)))],
                'symbol': symbol,
                'market': market
            })
            
            # Ensure OHLC relationships are correct
            for i in range(len(df)):
                row = df.iloc[i]
                high = max(row['open'], row['close'], row['high'])
                low = min(row['open'], row['close'], row['low'])
                df.at[i, 'high'] = high
                df.at[i, 'low'] = low
            
            logger.info(f"Retrieved {len(df)} klines for {symbol} ({market})")
            return df
            
        except Exception as e:
            logger.error(f"Failed to get klines for {symbol} ({market}): {e}")
            raise
    
    def get_realtime_price(self, symbol: str, market: str = 'A股') -> Dict[str, Any]:
        """
        Get real-time stock price.
        
        Args:
            symbol: Stock symbol
            market: Market type
            
        Returns:
            Real-time price data
        """
        try:
            # Generate sample real-time data
            price = 50 if market == 'A股' else 150
            result = {
                'symbol': symbol,
                'name': f'Stock {symbol}',
                'price': price * (1 + np.random.normal(0, 0.01)),
                'change': np.random.uniform(-5, 5),
                'volume': np.random.randint(1000000, 10000000),
                'amount': np.random.randint(100000000, 1000000000),
                'timestamp': datetime.now(),
                'market': market
            }
            
            logger.debug(f"Retrieved real-time price for {symbol}")
            return result
            
        except Exception as e:
            logger.error(f"Failed to get real-time price for {symbol}: {e}")
            raise
    
    def get_financial_data(self, symbol: str, market: str = 'A股') -> pd.DataFrame:
        """
        Get financial data for a stock.
        
        Args:
            symbol: Stock symbol
            market: Market type
            
        Returns:
            DataFrame with financial data
        """
        try:
            # Generate sample financial data
            quarters = pd.date_range(start='2020-01-01', end='2023-12-31', freq='Q')
            
            financial_data = []
            for quarter in quarters:
                financial_data.append({
                    'symbol': symbol,
                    'date': quarter,
                    'revenue': np.random.uniform(1000000, 10000000),
                    'net_income': np.random.uniform(100000, 1000000),
                    'total_assets': np.random.uniform(10000000, 100000000),
                    'total_equity': np.random.uniform(5000000, 50000000),
                    'pe_ratio': np.random.uniform(10, 50),
                    'pb_ratio': np.random.uniform(1, 5),
                    'roe': np.random.uniform(0.05, 0.25),
                    'roa': np.random.uniform(0.02, 0.15)
                })
            
            df = pd.DataFrame(financial_data)
            logger.info(f"Retrieved financial data for {symbol}")
            return df
            
        except Exception as e:
            logger.error(f"Failed to get financial data for {symbol}: {e}")
            raise


# Global client instance
_client: Optional[StockClient] = None


def get_client() -> StockClient:
    """Get the global Stock client instance."""
    global _client
    if _client is None:
        _client = StockClient()
    return _client
