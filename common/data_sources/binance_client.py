"""
Binance API client for cryptocurrency market data and trading.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Union
from datetime import datetime, timedelta
import time
from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class BinanceClient:
    """Binance API client for market data and trading operations."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: Optional[bool] = None,
    ):
        """
        Initialize Binance client.

        Args:
            api_key: Binance API key
            api_secret: Binance API secret
            testnet: Whether to use testnet
        """
        settings = get_settings()

        self.api_key = api_key or settings.binance.api_key
        self.api_secret = api_secret or settings.binance.api_secret
        self.testnet = testnet if testnet is not None else settings.binance.testnet

        logger.info(f"Initialized Binance client (testnet: {self.testnet})")

    def get_symbols(self) -> List[str]:
        """
        Get all available trading symbols.

        Returns:
            List of trading symbols
        """
        # Placeholder implementation
        symbols = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "ADA/USDT", "XRP/USDT"]
        logger.info(f"Retrieved {len(symbols)} symbols")
        return symbols

    def get_klines(
        self,
        symbol: str,
        interval: str = "1h",
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 1000,
    ) -> pd.DataFrame:
        """
        Get kline/candlestick data.

        Args:
            symbol: Trading symbol (e.g., 'BTC/USDT')
            interval: Time interval ('1m', '5m', '15m', '1h', '4h', '1d', etc.)
            start_time: Start time
            end_time: End time
            limit: Maximum number of records (max 1000)

        Returns:
            DataFrame with OHLCV data
        """
        try:
            # Generate sample data for demonstration
            if start_time is None:
                start_time = datetime.now() - timedelta(days=30)
            if end_time is None:
                end_time = datetime.now()

            # Create sample data
            dates = pd.date_range(start=start_time, end=end_time, freq="1h")[:limit]
            np.random.seed(42)

            # Generate realistic price data
            initial_price = 50000 if "BTC" in symbol else 3000
            returns = np.random.normal(0.001, 0.02, len(dates))
            prices = [initial_price]

            for ret in returns[1:]:
                prices.append(prices[-1] * (1 + ret))

            df = pd.DataFrame(
                {
                    "timestamp": dates,
                    "open": prices,
                    "high": [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
                    "low": [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
                    "close": prices,
                    "volume": np.random.randint(100, 1000, len(dates)),
                    "symbol": symbol,
                    "interval": interval,
                }
            )

            # Ensure OHLC relationships are correct
            for i in range(len(df)):
                row = df.iloc[i]
                high = max(row["open"], row["close"], row["high"])
                low = min(row["open"], row["close"], row["low"])
                df.at[i, "high"] = high
                df.at[i, "low"] = low

            logger.info(f"Retrieved {len(df)} klines for {symbol} ({interval})")
            return df

        except Exception as e:
            logger.error(f"Failed to get klines for {symbol}: {e}")
            raise

    def get_historical_klines(
        self,
        symbol: str,
        interval: str = "1h",
        start_time: datetime = None,
        end_time: datetime = None,
    ) -> pd.DataFrame:
        """
        Get historical kline data with automatic pagination.

        Args:
            symbol: Trading symbol
            interval: Time interval
            start_time: Start time
            end_time: End time

        Returns:
            DataFrame with historical OHLCV data
        """
        if start_time is None:
            start_time = datetime.now() - timedelta(days=30)
        if end_time is None:
            end_time = datetime.now()

        # For demo purposes, just call get_klines
        return self.get_klines(symbol, interval, start_time, end_time, 1000)

    def get_ticker(self, symbol: str) -> Dict[str, Any]:
        """
        Get 24hr ticker price change statistics.

        Args:
            symbol: Trading symbol

        Returns:
            Ticker data
        """
        try:
            # Generate sample ticker data
            price = 50000 if "BTC" in symbol else 3000
            ticker = {
                "symbol": symbol,
                "price": price,
                "change": np.random.uniform(-5, 5),
                "changePercent": np.random.uniform(-0.05, 0.05),
                "volume": np.random.randint(1000, 10000),
                "timestamp": datetime.now(),
            }
            logger.debug(f"Retrieved ticker for {symbol}")
            return ticker
        except Exception as e:
            logger.error(f"Failed to get ticker for {symbol}: {e}")
            raise

    def get_account_balance(self) -> Dict[str, Any]:
        """
        Get account balance.

        Returns:
            Account balance data
        """
        try:
            # Sample balance data
            balance = {
                "USDT": {"free": 10000.0, "locked": 0.0},
                "BTC": {"free": 0.1, "locked": 0.0},
                "ETH": {"free": 1.0, "locked": 0.0},
            }
            logger.debug("Retrieved account balance")
            return balance
        except Exception as e:
            logger.error(f"Failed to get account balance: {e}")
            raise


# Global client instance
_client: Optional[BinanceClient] = None


def get_client() -> BinanceClient:
    """Get the global Binance client instance."""
    global _client
    if _client is None:
        _client = BinanceClient()
    return _client
