"""
Binance Vision Historical Data Downloader.
Downloads historical kline data from Binance Vision public data repository.
"""

import os
import requests
import pandas as pd
import zipfile
import io
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from config.logging import get_logger
from common.database.clickhouse_client import ClickHouseClient

logger = get_logger(__name__)


class BinanceVisionDownloader:
    """Download historical data from Binance Vision."""

    def __init__(self, max_workers: int = 5):
        """
        Initialize the downloader.

        Args:
            max_workers: Maximum number of concurrent downloads
        """
        self.base_url = "https://data.binance.vision/data"
        self.max_workers = max_workers
        self.db_client = ClickHouseClient()
        self.session = requests.Session()
        self.download_lock = threading.Lock()

        # Request headers to avoid being blocked
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
        )

        logger.info(f"Initialized BinanceVisionDownloader with {max_workers} workers")

    def get_top_symbols(self, limit: int = 500) -> List[str]:
        """
        Get top trading symbols from Binance.

        Args:
            limit: Number of symbols to return

        Returns:
            List of symbol names
        """
        try:
            # Get 24hr ticker statistics to find most active symbols
            url = "https://api.binance.com/api/v3/ticker/24hr"
            response = self.session.get(url, timeout=30)
            response.raise_for_status()

            tickers = response.json()

            # Filter USDT pairs and sort by volume
            usdt_pairs = [
                ticker
                for ticker in tickers
                if ticker["symbol"].endswith("USDT")
                and float(ticker["quoteVolume"]) > 1000000  # Minimum 1M USDT volume
            ]

            # Sort by quote volume (descending)
            usdt_pairs.sort(key=lambda x: float(x["quoteVolume"]), reverse=True)

            # Extract symbols
            symbols = [ticker["symbol"] for ticker in usdt_pairs[:limit]]

            logger.info(f"Found {len(symbols)} top USDT trading pairs")
            return symbols

        except Exception as e:
            logger.error(f"Failed to get top symbols: {e}")
            # Fallback to a predefined list of major symbols
            return [
                "BTCUSDT",
                "ETHUSDT",
                "BNBUSDT",
                "ADAUSDT",
                "XRPUSDT",
                "SOLUSDT",
                "DOTUSDT",
                "DOGEUSDT",
                "AVAXUSDT",
                "SHIBUSDT",
                "MATICUSDT",
                "LTCUSDT",
                "UNIUSDT",
                "LINKUSDT",
                "ATOMUSDT",
                "ETCUSDT",
                "XLMUSDT",
                "BCHUSDT",
                "FILUSDT",
                "TRXUSDT",
            ]

    def get_available_dates(self, symbol: str, interval: str = "1m") -> List[str]:
        """
        Get available dates for a symbol.

        Args:
            symbol: Trading symbol (e.g., 'BTCUSDT')
            interval: Kline interval (e.g., '1m', '5m', '1h', '1d')

        Returns:
            List of available dates in YYYY-MM-DD format
        """
        try:
            # Try to get recent dates (last 30 days)
            dates = []
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)

            current_date = start_date
            while current_date <= end_date:
                date_str = current_date.strftime("%Y-%m-%d")

                # Check if data exists for this date
                url = f"{self.base_url}/spot/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{date_str}.zip"

                try:
                    response = self.session.head(url, timeout=10)
                    if response.status_code == 200:
                        dates.append(date_str)
                except:
                    pass  # Date not available

                current_date += timedelta(days=1)

            logger.info(f"Found {len(dates)} available dates for {symbol}")
            return dates

        except Exception as e:
            logger.error(f"Failed to get available dates for {symbol}: {e}")
            return []

    def download_symbol_data(
        self, symbol: str, date: str, interval: str = "1m"
    ) -> Optional[pd.DataFrame]:
        """
        Download data for a specific symbol and date.

        Args:
            symbol: Trading symbol
            date: Date in YYYY-MM-DD format
            interval: Kline interval

        Returns:
            DataFrame with kline data or None if failed
        """
        try:
            url = f"{self.base_url}/spot/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{date}.zip"

            with self.download_lock:
                logger.debug(f"Downloading {symbol} data for {date}")

            response = self.session.get(url, timeout=60)
            response.raise_for_status()

            # Extract CSV from ZIP
            with zipfile.ZipFile(io.BytesIO(response.content)) as zip_file:
                csv_filename = f"{symbol}-{interval}-{date}.csv"

                if csv_filename in zip_file.namelist():
                    csv_data = zip_file.read(csv_filename)

                    # Read CSV data
                    df = pd.read_csv(
                        io.StringIO(csv_data.decode("utf-8")),
                        header=None,
                        names=[
                            "open_time",
                            "open",
                            "high",
                            "low",
                            "close",
                            "volume",
                            "close_time",
                            "quote_asset_volume",
                            "number_of_trades",
                            "taker_buy_base_asset_volume",
                            "taker_buy_quote_asset_volume",
                            "ignore",
                        ],
                    )

                    # Convert timestamps (handle potential overflow and invalid data)
                    try:
                        # First try milliseconds
                        df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms")
                    except (
                        ValueError,
                        pd.errors.OutOfBoundsDatetime,
                        pd.errors.ParserError,
                    ):
                        try:
                            # Try seconds if milliseconds fail
                            df["timestamp"] = pd.to_datetime(df["open_time"], unit="s")
                        except (
                            ValueError,
                            pd.errors.OutOfBoundsDatetime,
                            pd.errors.ParserError,
                        ):
                            # If all else fails, use a simple datetime conversion
                            logger.warning(
                                f"Failed to parse timestamps for {symbol} on {date}, using fallback"
                            )
                            df["timestamp"] = pd.to_datetime(date) + pd.to_timedelta(
                                range(len(df)), unit="min"
                            )

                    df["symbol"] = symbol
                    df["interval"] = interval
                    df["date"] = date

                    # Select and rename columns to match our schema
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
                            "quote_asset_volume",
                            "number_of_trades",
                        ]
                    ].rename(
                        columns={
                            "quote_asset_volume": "quote_volume",
                            "number_of_trades": "trade_count",
                        }
                    )

                    # Convert numeric columns
                    numeric_cols = [
                        "open",
                        "high",
                        "low",
                        "close",
                        "volume",
                        "quote_volume",
                        "trade_count",
                    ]
                    for col in numeric_cols:
                        df[col] = pd.to_numeric(df[col], errors="coerce")

                    with self.download_lock:
                        logger.debug(
                            f"Successfully downloaded {len(df)} records for {symbol} on {date}"
                        )

                    return df
                else:
                    logger.warning(f"CSV file not found in ZIP for {symbol} on {date}")
                    return None

        except requests.exceptions.RequestException as e:
            if "404" in str(e):
                logger.debug(f"Data not available for {symbol} on {date}")
            else:
                logger.error(f"Failed to download {symbol} data for {date}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error processing {symbol} data for {date}: {e}")
            return None

    def save_to_database(self, df: pd.DataFrame) -> bool:
        """
        Save DataFrame to ClickHouse database.

        Args:
            df: DataFrame with kline data

        Returns:
            True if successful, False otherwise
        """
        try:
            if df.empty:
                return False

            # Prepare data for insertion
            data_tuples = []
            for _, row in df.iterrows():
                data_tuples.append(
                    (
                        row["timestamp"],
                        row["symbol"],
                        row["interval"],
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                        float(row["volume"]),
                        float(row["quote_volume"]),
                        int(row["trade_count"]),
                    )
                )

            # Insert into database
            query = """
                INSERT INTO crypto_klines_1m 
                (timestamp, symbol, interval, open, high, low, close, volume, quote_volume, trade_count)
                VALUES
            """

            self.db_client.insert_data("crypto_klines_1m", data_tuples)
            logger.debug(f"Saved {len(data_tuples)} records to database")
            return True

        except Exception as e:
            logger.error(f"Failed to save data to database: {e}")
            return False

    def download_historical_data(
        self,
        symbols: Optional[List[str]] = None,
        days: int = 30,
        interval: str = "1m",
        save_to_db: bool = True,
    ) -> Dict[str, pd.DataFrame]:
        """
        Download historical data for multiple symbols.

        Args:
            symbols: List of symbols to download (None for top symbols)
            days: Number of days to download
            interval: Kline interval
            save_to_db: Whether to save to database

        Returns:
            Dictionary mapping symbols to DataFrames
        """
        if symbols is None:
            symbols = self.get_top_symbols(500)

        logger.info(
            f"Starting download for {len(symbols)} symbols, {days} days, {interval} interval"
        )

        # Generate date range (use historical data to avoid current date issues)
        end_date = datetime(2024, 12, 31)  # Use end of 2024
        start_date = end_date - timedelta(days=days)

        dates = []
        current_date = start_date
        while current_date <= end_date:
            dates.append(current_date.strftime("%Y-%m-%d"))
            current_date += timedelta(days=1)

        results = {}
        total_tasks = len(symbols) * len(dates)
        completed_tasks = 0

        # Create download tasks
        download_tasks = []
        for symbol in symbols:
            for date in dates:
                download_tasks.append((symbol, date, interval))

        logger.info(f"Created {len(download_tasks)} download tasks")

        # Download data using thread pool
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all tasks
            future_to_task = {
                executor.submit(self.download_symbol_data, symbol, date, interval): (
                    symbol,
                    date,
                )
                for symbol, date, interval in download_tasks
            }

            # Process completed tasks
            for future in as_completed(future_to_task):
                symbol, date = future_to_task[future]
                completed_tasks += 1

                try:
                    df = future.result()

                    if df is not None and not df.empty:
                        # Add to results
                        if symbol not in results:
                            results[symbol] = []
                        results[symbol].append(df)

                        # Save to database if requested
                        if save_to_db:
                            self.save_to_database(df)

                    # Progress logging
                    if completed_tasks % 100 == 0:
                        progress = (completed_tasks / total_tasks) * 100
                        logger.info(
                            f"Progress: {progress:.1f}% ({completed_tasks}/{total_tasks})"
                        )

                except Exception as e:
                    logger.error(f"Task failed for {symbol} on {date}: {e}")

                # Rate limiting
                time.sleep(0.1)

        # Combine DataFrames for each symbol
        final_results = {}
        for symbol, dfs in results.items():
            if dfs:
                combined_df = pd.concat(dfs, ignore_index=True)
                combined_df = combined_df.sort_values("timestamp").reset_index(
                    drop=True
                )
                final_results[symbol] = combined_df
                logger.info(f"Combined {len(combined_df)} records for {symbol}")

        logger.info(
            f"Download completed. Successfully downloaded data for {len(final_results)} symbols"
        )
        return final_results
