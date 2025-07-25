#!/usr/bin/env python3
"""
Binance REST API Data Downloader

A reliable data downloader using Binance's official REST API instead of Binance Vision.
This provides more stable and accurate data for quantitative trading.

Features:
- Uses official Binance REST API (/api/v3/klines)
- Supports both spot and futures markets
- Automatic rate limiting and retry logic
- Comprehensive error handling
- Standard quantitative trading data format
- Market cap based symbol selection
"""

import time
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Union, Literal, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
from dataclasses import dataclass
import threading

from ..database.clickhouse_client import ClickHouseClient

# Configure logging
logger = logging.getLogger(__name__)

MarketType = Literal["spot", "futures"]


@dataclass
class BinanceAPIConfig:
    """Configuration for Binance API"""

    spot_base_url: str = "https://api.binance.com"
    futures_base_url: str = "https://fapi.binance.com"
    max_klines_per_request: int = 1000
    rate_limit_per_minute: int = 1200  # Binance allows 1200 requests per minute
    request_timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0


class BinanceAPIDownloader:
    """
    Binance REST API Data Downloader

    Downloads cryptocurrency market data using Binance's official REST API.
    Provides reliable, accurate data for quantitative trading applications.
    """

    def __init__(
        self,
        db_client: Optional[ClickHouseClient] = None,
        config: Optional[BinanceAPIConfig] = None,
        max_workers: int = 10,
    ):
        """
        Initialize the Binance API downloader.

        Args:
            db_client: ClickHouse database client
            config: API configuration
            max_workers: Maximum number of concurrent workers
        """
        self.db_client = db_client or ClickHouseClient()
        self.config = config or BinanceAPIConfig()
        self.max_workers = max_workers

        # Initialize session with connection pooling
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "QuantTradingFramework/1.0"})

        # Rate limiting
        self._request_times = []
        self._rate_limit_lock = threading.Lock()

        logger.info(f"Initialized Binance API downloader with {max_workers} workers")

    def check_downloaded_symbols(
        self, market_type: MarketType, interval: str
    ) -> Set[str]:
        """
        Check which symbols have already been downloaded for a given market type and interval.

        Args:
            market_type: Market type ('spot' or 'futures')
            interval: Time interval ('1d', '1m', etc.)

        Returns:
            Set of symbols that have been downloaded
        """
        try:
            # Determine table name
            if market_type == "spot":
                table = f"crypto_klines_{interval}"
            else:
                table = f"futures_klines_{interval}"

            # Query for symbols with data
            query = f"""
            SELECT DISTINCT symbol
            FROM quant_trading.{table}
            WHERE interval = '{interval}'
            """

            result = self.db_client.execute_query(query)
            downloaded_symbols = {row[0] for row in result}

            logger.info(
                f"Found {len(downloaded_symbols)} already downloaded {market_type} {interval} symbols"
            )
            return downloaded_symbols

        except Exception as e:
            logger.warning(f"Failed to check downloaded symbols: {e}")
            return set()

    def check_symbol_completeness(
        self,
        symbol: str,
        market_type: MarketType,
        interval: str,
        expected_start: datetime,
        expected_end: datetime,
    ) -> bool:
        """
        Check if a symbol has complete data for the expected date range.

        Args:
            symbol: Trading symbol
            market_type: Market type ('spot' or 'futures')
            interval: Time interval
            expected_start: Expected start date
            expected_end: Expected end date

        Returns:
            True if data is complete, False otherwise
        """
        try:
            # Determine table name
            if market_type == "spot":
                table = f"crypto_klines_{interval}"
            else:
                table = f"futures_klines_{interval}"

            # Check date range and count
            query = f"""
            SELECT
                MIN(timestamp) as min_date,
                MAX(timestamp) as max_date,
                COUNT(*) as record_count
            FROM quant_trading.{table}
            WHERE symbol = '{symbol}' AND interval = '{interval}'
            """

            result = self.db_client.execute_query(query)
            if not result:
                return False

            min_date, max_date, count = result[0]

            # Convert to datetime for comparison
            if isinstance(min_date, str):
                min_date = pd.to_datetime(min_date)
            if isinstance(max_date, str):
                max_date = pd.to_datetime(max_date)

            # Check if date range covers expected range (with some tolerance)
            date_tolerance = pd.Timedelta(days=7)  # Allow 7 days tolerance

            start_ok = min_date <= (expected_start + date_tolerance)
            end_ok = max_date >= (expected_end - date_tolerance)

            # Estimate expected record count
            if interval == "1d":
                expected_days = (expected_end - expected_start).days
                min_expected_records = max(1, int(expected_days * 0.8))  # 80% tolerance
            elif interval == "1m":
                expected_minutes = (expected_end - expected_start).total_seconds() / 60
                min_expected_records = max(
                    1, int(expected_minutes * 0.7)
                )  # 70% tolerance for minutes
            else:
                min_expected_records = 1  # Unknown interval, just check existence

            count_ok = count >= min_expected_records

            is_complete = start_ok and end_ok and count_ok

            if not is_complete:
                logger.debug(
                    f"Symbol {symbol} incomplete: start_ok={start_ok}, end_ok={end_ok}, count_ok={count_ok} ({count}/{min_expected_records})"
                )

            return is_complete

        except Exception as e:
            logger.warning(f"Failed to check completeness for {symbol}: {e}")
            return False

    def _wait_for_rate_limit(self):
        """Implement rate limiting to respect Binance API limits"""
        with self._rate_limit_lock:
            now = time.time()
            # Remove requests older than 1 minute
            self._request_times = [t for t in self._request_times if now - t < 60]

            # If we're at the rate limit, wait
            if len(self._request_times) >= self.config.rate_limit_per_minute:
                sleep_time = 60 - (now - self._request_times[0])
                if sleep_time > 0:
                    logger.debug(
                        f"Rate limit reached, sleeping for {sleep_time:.2f} seconds"
                    )
                    time.sleep(sleep_time)
                    # Clean up old requests again
                    now = time.time()
                    self._request_times = [
                        t for t in self._request_times if now - t < 60
                    ]

            # Record this request
            self._request_times.append(now)

    def _make_request(self, url: str, params: Dict) -> Optional[Dict]:
        """
        Make a rate-limited request to Binance API with retry logic.

        Args:
            url: API endpoint URL
            params: Request parameters

        Returns:
            JSON response data or None if failed
        """
        for attempt in range(self.config.max_retries):
            try:
                self._wait_for_rate_limit()

                response = self.session.get(
                    url, params=params, timeout=self.config.request_timeout
                )

                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    # Rate limit exceeded, wait longer
                    wait_time = self.config.retry_delay * (2**attempt)
                    logger.warning(f"Rate limit exceeded, waiting {wait_time} seconds")
                    time.sleep(wait_time)
                    continue
                elif response.status_code == 418:
                    # IP banned - extract ban duration from response
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("msg", "")

                        # Extract ban end time from message
                        if "banned until" in error_msg:
                            import re

                            ban_match = re.search(r"banned until (\d+)", error_msg)
                            if ban_match:
                                ban_end_timestamp = int(ban_match.group(1))
                                current_timestamp = int(time.time() * 1000)
                                ban_duration = (
                                    ban_end_timestamp - current_timestamp
                                ) / 1000

                                if ban_duration > 0:
                                    logger.error(
                                        f"IP banned for {ban_duration:.0f} seconds. Waiting..."
                                    )
                                    time.sleep(
                                        min(ban_duration + 60, 3600)
                                    )  # Wait ban duration + 1 min, max 1 hour
                                    continue

                        # Default ban wait time
                        logger.error(f"IP banned (418): {error_msg}. Waiting 1 hour...")
                        time.sleep(3600)  # Wait 1 hour
                        continue

                    except Exception as e:
                        logger.error(
                            f"Failed to parse ban response: {e}. Waiting 1 hour..."
                        )
                        time.sleep(3600)
                        continue
                else:
                    logger.warning(
                        f"API request failed with status {response.status_code}: {response.text}"
                    )
                    if attempt < self.config.max_retries - 1:
                        time.sleep(self.config.retry_delay * (2**attempt))
                        continue

            except requests.exceptions.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay * (2**attempt))
                    continue

        return None

    def get_exchange_info(self, market_type: MarketType = "spot") -> Optional[Dict]:
        """
        Get exchange information including all trading symbols.

        Args:
            market_type: Market type ('spot' or 'futures')

        Returns:
            Exchange info data
        """
        if market_type == "spot":
            url = f"{self.config.spot_base_url}/api/v3/exchangeInfo"
        else:
            url = f"{self.config.futures_base_url}/fapi/v1/exchangeInfo"

        return self._make_request(url, {})

    def get_24hr_ticker(self, market_type: MarketType = "spot") -> Optional[List[Dict]]:
        """
        Get 24hr ticker price change statistics for all symbols.
        Used for market cap ranking.

        Args:
            market_type: Market type ('spot' or 'futures')

        Returns:
            List of ticker data
        """
        if market_type == "spot":
            url = f"{self.config.spot_base_url}/api/v3/ticker/24hr"
        else:
            url = f"{self.config.futures_base_url}/fapi/v1/ticker/24hr"

        return self._make_request(url, {})

    def get_top_symbols(
        self, limit: int = 500, market_type: MarketType = "spot"
    ) -> List[str]:
        """
        Get top cryptocurrency symbols by trading volume (proxy for market cap).

        Args:
            limit: Number of top symbols to return
            market_type: Market type ('spot' or 'futures')

        Returns:
            List of symbol names
        """
        logger.info(f"Fetching top {limit} {market_type} symbols by volume")

        # Get exchange info to filter active symbols
        exchange_info = self.get_exchange_info(market_type)
        if not exchange_info:
            logger.error("Failed to get exchange info")
            return []

        # Get active USDT pairs
        active_symbols = set()
        for symbol_info in exchange_info.get("symbols", []):
            if (
                symbol_info.get("status") == "TRADING"
                and symbol_info.get("quoteAsset") == "USDT"
            ):
                active_symbols.add(symbol_info["symbol"])

        # Get 24hr ticker data for volume ranking
        ticker_data = self.get_24hr_ticker(market_type)
        if not ticker_data:
            logger.error("Failed to get ticker data")
            return []

        # Filter and sort by volume
        usdt_tickers = []
        for ticker in ticker_data:
            symbol = ticker.get("symbol", "")
            if symbol in active_symbols:
                try:
                    volume = float(ticker.get("quoteVolume", 0))
                    usdt_tickers.append((symbol, volume))
                except (ValueError, TypeError):
                    continue

        # Sort by volume (descending) and take top symbols
        usdt_tickers.sort(key=lambda x: x[1], reverse=True)
        top_symbols = [symbol for symbol, _ in usdt_tickers[:limit]]

        logger.info(f"Selected top {len(top_symbols)} {market_type} symbols")
        return top_symbols

    def get_klines(
        self,
        symbol: str,
        interval: str,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: int = 1000,
        market_type: MarketType = "spot",
    ) -> Optional[List[List]]:
        """
        Get kline/candlestick data for a symbol.

        Args:
            symbol: Trading symbol (e.g., 'BTCUSDT')
            interval: Kline interval ('1m', '1h', '1d', etc.)
            start_time: Start time in milliseconds
            end_time: End time in milliseconds
            limit: Number of klines to return (max 1000)
            market_type: Market type ('spot' or 'futures')

        Returns:
            List of kline data arrays
        """
        if market_type == "spot":
            url = f"{self.config.spot_base_url}/api/v3/klines"
        else:
            url = f"{self.config.futures_base_url}/fapi/v1/klines"

        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": min(limit, self.config.max_klines_per_request),
        }

        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time

        return self._make_request(url, params)

    def download_symbol_klines(
        self,
        symbol: str,
        interval: str,
        start_date: Union[str, datetime],
        end_date: Union[str, datetime],
        market_type: MarketType = "spot",
    ) -> Optional[pd.DataFrame]:
        """
        Download complete kline data for a symbol within date range.

        Args:
            symbol: Trading symbol
            interval: Kline interval
            start_date: Start date (string or datetime)
            end_date: End date (string or datetime)
            market_type: Market type

        Returns:
            DataFrame with kline data
        """
        # Convert dates to timestamps
        if isinstance(start_date, str):
            start_dt = pd.to_datetime(start_date)
        else:
            start_dt = start_date

        if isinstance(end_date, str):
            end_dt = pd.to_datetime(end_date)
        else:
            end_dt = end_date

        start_ts = int(start_dt.timestamp() * 1000)
        end_ts = int(end_dt.timestamp() * 1000)

        logger.debug(
            f"Downloading {symbol} {interval} data from {start_dt} to {end_dt}"
        )

        all_klines = []
        current_start = start_ts

        while current_start < end_ts:
            # Calculate end time for this batch (max 1000 klines)
            if interval == "1m":
                batch_end = min(current_start + (1000 * 60 * 1000), end_ts)
            elif interval == "1h":
                batch_end = min(current_start + (1000 * 60 * 60 * 1000), end_ts)
            elif interval == "1d":
                batch_end = min(current_start + (1000 * 24 * 60 * 60 * 1000), end_ts)
            else:
                # Default: assume 1 minute intervals
                batch_end = min(current_start + (1000 * 60 * 1000), end_ts)

            klines = self.get_klines(
                symbol=symbol,
                interval=interval,
                start_time=current_start,
                end_time=batch_end,
                market_type=market_type,
            )

            if not klines:
                logger.warning(
                    f"No data returned for {symbol} {interval} from {current_start}"
                )
                break

            all_klines.extend(klines)

            # Update start time for next batch
            if klines:
                last_kline_time = klines[-1][0]  # Open time of last kline
                current_start = last_kline_time + 1
            else:
                break

            # Small delay to be respectful to the API
            time.sleep(0.1)

        if not all_klines:
            logger.warning(f"No kline data found for {symbol} {interval}")
            return None

        # Convert to DataFrame
        df = self._klines_to_dataframe(all_klines, symbol, interval)

        # Filter to exact date range
        df = df[(df["timestamp"] >= start_dt) & (df["timestamp"] <= end_dt)]

        logger.info(f"Downloaded {len(df)} {interval} klines for {symbol}")
        return df

    def _klines_to_dataframe(
        self, klines: List[List], symbol: str, interval: str
    ) -> pd.DataFrame:
        """
        Convert raw kline data to standardized DataFrame with comprehensive data cleaning.

        Binance kline format:
        [
            1499040000000,      // Open time
            "0.01634790",       // Open
            "0.80000000",       // High
            "0.01575800",       // Low
            "0.01577100",       // Close
            "148976.11427815",  // Volume
            1499644799999,      // Close time
            "2434.19055334",    // Quote asset volume
            308,                // Number of trades
            "1756.87402397",    // Taker buy base asset volume
            "28.46694368",      // Taker buy quote asset volume
            "17928899.62484339" // Ignore
        ]
        """
        if not klines:
            logger.warning(f"No klines data provided for {symbol}")
            return pd.DataFrame()

        logger.debug(f"Processing {len(klines)} klines for {symbol}")

        # Validate kline data structure
        valid_klines = []
        for i, kline in enumerate(klines):
            if len(kline) < 11:
                logger.warning(
                    f"Skipping malformed kline {i} for {symbol}: insufficient columns"
                )
                continue
            valid_klines.append(kline)

        if not valid_klines:
            logger.error(f"No valid klines found for {symbol}")
            return pd.DataFrame()

        df = pd.DataFrame(
            valid_klines,
            columns=[
                "open_time",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "close_time",
                "quote_volume",
                "trade_count",
                "taker_buy_base_volume",
                "taker_buy_quote_volume",
                "ignore",
            ],
        )

        original_count = len(df)
        logger.debug(f"Created DataFrame with {original_count} rows for {symbol}")

        # Convert timestamps with validation
        try:
            df["timestamp"] = pd.to_datetime(
                df["open_time"], unit="ms", errors="coerce"
            )
            df["close_time"] = pd.to_datetime(
                df["close_time"], unit="ms", errors="coerce"
            )
        except Exception as e:
            logger.error(f"Failed to convert timestamps for {symbol}: {e}")
            return pd.DataFrame()

        # Validate timestamp range (should be between 2010 and 2030)
        min_date = pd.Timestamp("2010-01-01")
        max_date = pd.Timestamp("2030-12-31")

        invalid_timestamps = (df["timestamp"] < min_date) | (df["timestamp"] > max_date)
        if invalid_timestamps.any():
            invalid_count = invalid_timestamps.sum()
            logger.warning(
                f"Removing {invalid_count} rows with invalid timestamps for {symbol}"
            )
            df = df[~invalid_timestamps]

        # Convert numeric columns with validation
        numeric_columns = [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "quote_volume",
            "taker_buy_base_volume",
            "taker_buy_quote_volume",
        ]

        for col in numeric_columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

            # Check for negative prices (invalid)
            if col in ["open", "high", "low", "close"]:
                negative_prices = df[col] <= 0
                if negative_prices.any():
                    negative_count = negative_prices.sum()
                    logger.warning(
                        f"Found {negative_count} non-positive {col} values for {symbol}"
                    )
                    df = df[~negative_prices]

            # Check for negative volumes (invalid)
            elif col in [
                "volume",
                "quote_volume",
                "taker_buy_base_volume",
                "taker_buy_quote_volume",
            ]:
                negative_volumes = df[col] < 0
                if negative_volumes.any():
                    negative_count = negative_volumes.sum()
                    logger.warning(
                        f"Found {negative_count} negative {col} values for {symbol}"
                    )
                    df = df[~negative_volumes]

        # Validate OHLC relationships
        invalid_ohlc = (
            (df["high"] < df["low"])
            | (df["high"] < df["open"])
            | (df["high"] < df["close"])
            | (df["low"] > df["open"])
            | (df["low"] > df["close"])
        )

        if invalid_ohlc.any():
            invalid_count = invalid_ohlc.sum()
            logger.warning(
                f"Removing {invalid_count} rows with invalid OHLC relationships for {symbol}"
            )
            df = df[~invalid_ohlc]

        # Convert trade_count
        df["trade_count"] = pd.to_numeric(df["trade_count"], errors="coerce").astype(
            "Int64"
        )

        # Remove rows with NaN in critical columns
        critical_columns = ["timestamp", "open", "high", "low", "close", "volume"]
        before_nan_removal = len(df)
        df = df.dropna(subset=critical_columns)
        after_nan_removal = len(df)

        if before_nan_removal > after_nan_removal:
            removed_count = before_nan_removal - after_nan_removal
            logger.warning(
                f"Removed {removed_count} rows with NaN values in critical columns for {symbol}"
            )

        # Add metadata
        df["symbol"] = symbol
        df["interval"] = interval

        # Select and reorder columns for database (match table schema)
        df = df[
            [
                "timestamp",
                "symbol",
                "interval",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "quote_volume",
                "trade_count",
                "taker_buy_base_volume",
                "taker_buy_quote_volume",
            ]
        ]

        # Remove duplicates and sort
        before_dedup = len(df)
        df = df.drop_duplicates(subset=["symbol", "timestamp"]).sort_values("timestamp")
        after_dedup = len(df)

        if before_dedup > after_dedup:
            removed_count = before_dedup - after_dedup
            logger.warning(f"Removed {removed_count} duplicate records for {symbol}")

        # Final validation
        if df.empty:
            logger.error(f"No valid data remaining after cleaning for {symbol}")
            return pd.DataFrame()

        # Log data quality summary
        final_count = len(df)
        data_quality = (final_count / original_count) * 100 if original_count > 0 else 0
        logger.info(
            f"Data cleaning for {symbol}: {original_count} → {final_count} rows ({data_quality:.1f}% retained)"
        )

        return df

    def _validate_dataframe_for_db(self, df: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """
        Final validation and cleaning before database insertion.

        Args:
            df: DataFrame to validate
            symbol: Symbol name for logging

        Returns:
            Cleaned DataFrame ready for database insertion
        """
        if df.empty:
            return df

        original_count = len(df)

        # Ensure required columns exist
        required_columns = [
            "timestamp",
            "symbol",
            "interval",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "quote_volume",
            "trade_count",
            "taker_buy_base_volume",
            "taker_buy_quote_volume",
        ]

        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            logger.error(f"Missing required columns for {symbol}: {missing_columns}")
            return pd.DataFrame()

        # Final data type validation
        try:
            # Ensure timestamp columns are datetime
            df["timestamp"] = pd.to_datetime(df["timestamp"])

            # Ensure numeric columns are proper types
            numeric_columns = [
                "open",
                "high",
                "low",
                "close",
                "volume",
                "quote_volume",
                "taker_buy_base_volume",
                "taker_buy_quote_volume",
            ]
            for col in numeric_columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

            df["trade_count"] = pd.to_numeric(
                df["trade_count"], errors="coerce"
            ).astype("Int64")

        except Exception as e:
            logger.error(f"Data type conversion failed for {symbol}: {e}")
            return pd.DataFrame()

        # Remove any remaining NaN values in critical columns
        critical_columns = ["timestamp", "open", "high", "low", "close", "volume"]
        df = df.dropna(subset=critical_columns)

        # Final duplicate removal
        df = df.drop_duplicates(subset=["symbol", "timestamp"]).sort_values("timestamp")

        final_count = len(df)
        if final_count != original_count:
            logger.info(
                f"Final validation for {symbol}: {original_count} → {final_count} rows"
            )

        return df

    def save_to_database(
        self, df: pd.DataFrame, market_type: MarketType, interval: str
    ):
        """
        Save DataFrame to ClickHouse database with final validation.

        Args:
            df: DataFrame with kline data
            market_type: Market type ('spot' or 'futures')
            interval: Time interval
        """
        if df.empty:
            logger.warning("Empty DataFrame, skipping database save")
            return

        # Get symbol for logging
        symbol = (
            df["symbol"].iloc[0]
            if "symbol" in df.columns and not df.empty
            else "unknown"
        )

        # Final validation and cleaning
        df_clean = self._validate_dataframe_for_db(df, symbol)
        if df_clean.empty:
            logger.error(f"No valid data to save for {symbol} after final validation")
            return

        # Determine table name
        if market_type == "spot":
            if interval == "1d":
                table_name = "crypto_klines_1d"
            elif interval == "1m":
                table_name = "crypto_klines_1m"
            else:
                table_name = "crypto_klines"
        else:  # futures
            if interval == "1d":
                table_name = "futures_klines_1d"
            elif interval == "1m":
                table_name = "futures_klines_1m"
            else:
                table_name = "futures_klines"

        try:
            self.db_client.insert_dataframe(table_name, df_clean)
            logger.info(
                f"✅ Successfully saved {len(df_clean)} records to {table_name} for {symbol}"
            )
        except Exception as e:
            logger.error(f"❌ Failed to save data to {table_name} for {symbol}: {e}")
            # Log sample data for debugging
            if not df_clean.empty:
                logger.debug(f"Sample data for {symbol}:\n{df_clean.head(3)}")
                logger.debug(f"Data types:\n{df_clean.dtypes}")
            raise

    def download_multiple_symbols(
        self,
        symbols: List[str],
        interval: str,
        start_date: Union[str, datetime],
        end_date: Union[str, datetime],
        market_type: MarketType = "spot",
        save_to_db: bool = True,
        resume: bool = True,
    ) -> Dict[str, pd.DataFrame]:
        """
        Download kline data for multiple symbols concurrently with resume capability.

        Args:
            symbols: List of trading symbols
            interval: Kline interval
            start_date: Start date
            end_date: End date
            market_type: Market type
            save_to_db: Whether to save to database
            resume: Whether to resume from existing data

        Returns:
            Dictionary mapping symbols to DataFrames
        """
        logger.info(
            f"Downloading {interval} data for {len(symbols)} symbols from {start_date} to {end_date}"
        )

        # Convert dates to datetime objects for comparison
        if isinstance(start_date, str):
            start_dt = pd.to_datetime(start_date)
        else:
            start_dt = start_date

        if isinstance(end_date, str):
            end_dt = pd.to_datetime(end_date)
        else:
            end_dt = end_date

        # Check for existing data and filter symbols if resuming
        symbols_to_download = symbols.copy()
        if resume:
            logger.info("🔍 Checking for existing data...")
            downloaded_symbols = self.check_downloaded_symbols(market_type, interval)

            # Filter out symbols that are already complete
            complete_symbols = []
            for symbol in symbols:
                if symbol in downloaded_symbols:
                    if self.check_symbol_completeness(
                        symbol, market_type, interval, start_dt, end_dt
                    ):
                        complete_symbols.append(symbol)

            symbols_to_download = [s for s in symbols if s not in complete_symbols]

            if complete_symbols:
                logger.info(
                    f"✅ Found {len(complete_symbols)} symbols with complete data, skipping"
                )
                logger.info(
                    f"📥 Will download {len(symbols_to_download)} remaining symbols"
                )

            if not symbols_to_download:
                logger.info("🎉 All symbols already have complete data!")
                return {}

        results = {}
        failed_symbols = []

        def download_symbol(symbol: str) -> tuple:
            try:
                df = self.download_symbol_klines(
                    symbol=symbol,
                    interval=interval,
                    start_date=start_date,
                    end_date=end_date,
                    market_type=market_type,
                )

                if df is not None and not df.empty:
                    if save_to_db:
                        self.save_to_database(df, market_type, interval)
                    return symbol, df
                else:
                    logger.warning(f"No data for {symbol}")
                    return symbol, None

            except Exception as e:
                logger.error(f"Failed to download {symbol}: {e}")
                return symbol, None

        # Use ThreadPoolExecutor for concurrent downloads (reduced workers for stability)
        safe_workers = min(
            self.max_workers, 2
        )  # Limit to 2 workers to avoid rate limits
        with ThreadPoolExecutor(max_workers=safe_workers) as executor:
            future_to_symbol = {
                executor.submit(download_symbol, symbol): symbol
                for symbol in symbols_to_download
            }

            for future in as_completed(future_to_symbol):
                symbol = future_to_symbol[future]
                try:
                    symbol_result, df = future.result()
                    if df is not None:
                        results[symbol_result] = df
                    else:
                        failed_symbols.append(symbol_result)
                except Exception as e:
                    logger.error(f"Exception for {symbol}: {e}")
                    failed_symbols.append(symbol)

        logger.info(
            f"Successfully downloaded {len(results)} symbols, {len(failed_symbols)} failed"
        )
        if failed_symbols:
            logger.warning(
                f"Failed symbols: {failed_symbols[:10]}{'...' if len(failed_symbols) > 10 else ''}"
            )

        return results

    def download_top_crypto_data(
        self,
        top_n: int = 500,
        intervals: List[str] = ["1d"],
        days_back: int = 1825,  # 5 years
        market_types: List[MarketType] = ["spot", "futures"],
        save_to_db: bool = True,
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        """
        Download data for top N cryptocurrencies.

        Args:
            top_n: Number of top symbols to download
            intervals: List of intervals to download
            days_back: Number of days of historical data
            market_types: List of market types
            save_to_db: Whether to save to database

        Returns:
            Nested dictionary: {market_type: {symbol: DataFrame}}
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days_back)

        logger.info(f"Starting download for top {top_n} cryptocurrencies")
        logger.info(f"Date range: {start_date.date()} to {end_date.date()}")
        logger.info(f"Intervals: {intervals}")
        logger.info(f"Market types: {market_types}")

        all_results = {}

        for market_type in market_types:
            logger.info(f"\n📊 Processing {market_type} market...")

            # Get top symbols for this market
            top_symbols = self.get_top_symbols(limit=top_n, market_type=market_type)
            if not top_symbols:
                logger.error(f"Failed to get top symbols for {market_type}")
                continue

            market_results = {}

            for interval in intervals:
                logger.info(
                    f"\n⏰ Downloading {interval} data for {len(top_symbols)} symbols..."
                )

                # Adjust date range for minute data (only 1 year)
                if interval == "1m":
                    minute_start_date = end_date - timedelta(days=365)
                    interval_results = self.download_multiple_symbols(
                        symbols=top_symbols,
                        interval=interval,
                        start_date=minute_start_date,
                        end_date=end_date,
                        market_type=market_type,
                        save_to_db=save_to_db,
                    )
                else:
                    interval_results = self.download_multiple_symbols(
                        symbols=top_symbols,
                        interval=interval,
                        start_date=start_date,
                        end_date=end_date,
                        market_type=market_type,
                        save_to_db=save_to_db,
                    )

                market_results[interval] = interval_results

            all_results[market_type] = market_results

        logger.info("\n✅ Download completed!")
        return all_results

    def close(self):
        """Close the downloader and clean up resources."""
        if hasattr(self, "session"):
            self.session.close()
        logger.info("Binance API downloader closed")
