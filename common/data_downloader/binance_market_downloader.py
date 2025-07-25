"""
Enhanced Binance Market Data Downloader.
Downloads historical kline data from Binance Vision for both spot and futures markets.
Supports downloading top 500 cryptocurrencies by market cap.
"""

import os
import requests
import pandas as pd
import zipfile
import io
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Literal
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from config.logging import get_logger
from common.database.clickhouse_client import ClickHouseClient

logger = get_logger(__name__)

MarketType = Literal["spot", "futures"]


class BinanceMarketDownloader:
    """Download historical data from Binance Vision for spot and futures markets."""

    def __init__(self, max_workers: int = 5):
        """
        Initialize the downloader.

        Args:
            max_workers: Maximum number of concurrent downloads
        """
        self.base_url = "https://data.binance.vision/data"
        self.max_workers = max_workers
        self.db_client = ClickHouseClient()
        # Ensure database connection is established
        self.db_client.create_database()
        self.session = requests.Session()
        self.download_lock = threading.Lock()

        # Request headers to avoid being blocked
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
        )

        logger.info(f"Initialized BinanceMarketDownloader with {max_workers} workers")

    def get_top_symbols_by_market_cap(self, limit: int = 500) -> List[str]:
        """
        Get top symbols by market cap from CoinGecko API and filter by Binance availability.

        Args:
            limit: Number of symbols to return

        Returns:
            List of symbol names available on Binance, ordered by market cap
        """
        try:
            # Get top cryptocurrencies by market cap from CoinGecko
            coingecko_url = "https://api.coingecko.com/api/v3/coins/markets"
            params = {
                "vs_currency": "usd",
                "order": "market_cap_desc",
                "per_page": 250,  # Get more than needed to account for filtering
                "page": 1,
                "sparkline": False,
            }

            response = self.session.get(coingecko_url, params=params, timeout=30)
            response.raise_for_status()
            coins = response.json()

            # Get second page for more coins
            params["page"] = 2
            response2 = self.session.get(coingecko_url, params=params, timeout=30)
            response2.raise_for_status()
            coins.extend(response2.json())

            # Get third page for even more coins
            params["page"] = 3
            response3 = self.session.get(coingecko_url, params=params, timeout=30)
            response3.raise_for_status()
            coins.extend(response3.json())

            # Extract symbols and convert to Binance format
            market_cap_symbols = []
            for coin in coins:
                symbol = coin["symbol"].upper()
                binance_symbol = f"{symbol}USDT"
                market_cap_symbols.append(binance_symbol)

            # Get available symbols from Binance spot market
            binance_url = "https://api.binance.com/api/v3/exchangeInfo"
            response = self.session.get(binance_url, timeout=30)
            response.raise_for_status()
            exchange_info = response.json()

            # Get all available USDT pairs
            available_symbols = set()
            for symbol_info in exchange_info["symbols"]:
                if (
                    symbol_info["symbol"].endswith("USDT")
                    and symbol_info["status"] == "TRADING"
                    and symbol_info["quoteAsset"] == "USDT"
                ):
                    available_symbols.add(symbol_info["symbol"])

            # Filter market cap symbols by Binance availability
            filtered_symbols = []
            for symbol in market_cap_symbols:
                if symbol in available_symbols:
                    filtered_symbols.append(symbol)
                if len(filtered_symbols) >= limit:
                    break

            logger.info(
                f"Found {len(filtered_symbols)} top market cap symbols available on Binance"
            )
            return filtered_symbols

        except Exception as e:
            logger.error(f"Failed to get market cap symbols: {e}")
            return self._get_fallback_symbols(limit)

    def get_top_symbols(
        self, limit: int = 500, market_type: MarketType = "spot"
    ) -> List[str]:
        """
        Get top trading symbols from Binance, prioritizing market cap ranking.

        Args:
            limit: Number of symbols to return
            market_type: Market type ('spot' or 'futures')

        Returns:
            List of symbol names
        """
        try:
            # First try to get symbols by market cap
            market_cap_symbols = self.get_top_symbols_by_market_cap(limit)

            if market_type == "futures":
                # For futures, filter the market cap symbols by futures availability
                futures_url = "https://fapi.binance.com/fapi/v1/exchangeInfo"
                response = self.session.get(futures_url, timeout=30)
                response.raise_for_status()
                futures_info = response.json()

                # Get available futures symbols
                available_futures = set()
                for symbol_info in futures_info["symbols"]:
                    if (
                        symbol_info["symbol"].endswith("USDT")
                        and symbol_info["status"] == "TRADING"
                        and symbol_info["contractType"] == "PERPETUAL"
                    ):
                        available_futures.add(symbol_info["symbol"])

                # Filter market cap symbols by futures availability
                filtered_symbols = [
                    s for s in market_cap_symbols if s in available_futures
                ]

                logger.info(
                    f"Found {len(filtered_symbols)} top market cap symbols available on Binance Futures"
                )
                return filtered_symbols[:limit]

            return market_cap_symbols[:limit]

        except Exception as e:
            logger.error(f"Failed to get top {market_type} symbols: {e}")
            return self._get_fallback_symbols(limit)

    def _get_fallback_symbols(self, limit: int) -> List[str]:
        """Get fallback symbols when API calls fail."""
        major_symbols = [
            "BTCUSDT",
            "ETHUSDT",
            "BNBUSDT",
            "XRPUSDT",
            "SOLUSDT",
            "ADAUSDT",
            "DOGEUSDT",
            "TRXUSDT",
            "MATICUSDT",
            "LTCUSDT",
            "AVAXUSDT",
            "DOTUSDT",
            "LINKUSDT",
            "BCHUSDT",
            "UNIUSDT",
            "ATOMUSDT",
            "ETCUSDT",
            "XLMUSDT",
            "FILUSDT",
            "SHIBUSDT",
            "APTUSDT",
            "NEARUSDT",
            "ICPUSDT",
            "VETUSDT",
            "ALGOUSDT",
            "HBARUSDT",
            "QNTUSDT",
            "LDOUSDT",
            "INJUSDT",
            "RNDRUSDT",
            "GRTUSDT",
            "FTMUSDT",
            "MANAUSDT",
            "SANDUSDT",
            "CHZUSDT",
            "AXSUSDT",
            "THETAUSDT",
            "AAVEUSDT",
            "EOSUSDT",
            "XTZUSDT",
            "FLOWUSDT",
            "EGLDUSDT",
            "KLAYUSDT",
            "MKRUSDT",
            "SNXUSDT",
            "NEOUSDT",
            "KSMUSDT",
            "COMPUSDT",
            "ZILUSDT",
            "DASHUSDT",
            "ENJUSDT",
            "YFIUSDT",
            "BATUSDT",
            "ZECUSDT",
            "OMGUSDT",
            "SUSHIUSDT",
            "HOTUSDT",
            "ONTUSDT",
            "IOTAUSDT",
            "ICXUSDT",
            "NKNUSDT",
            "SCUSDT",
            "DGBUSDT",
            "BTTUSDT",
            "CELRUSDT",
            "RVNUSDT",
            "HNTUSDT",
            "STXUSDT",
            "CVCUSDT",
            "BANDUSDT",
            "STORJUSDT",
            "ADXUSDT",
            "LRCUSDT",
            "COTIUSDT",
            "DUSKUSDT",
            "KMDUSDT",
            "STMXUSDT",
            "LSKUSDT",
            "BNTUSDT",
            "LTOUSDT",
            "OGNUSDT",
            "DREPUSDT",
            "WRXUSDT",
            "LENDUSDT",
            "HCUSDT",
            "STPTUSDT",
            "TCUSDT",
            "PAXGUSDT",
            "ERNUSDT",
            "KLNUSDT",
            "RUNEUSDT",
            "MDTUSDT",
            "STRKUSDT",
            "KEYUSDT",
            "CTXCUSDT",
            "FTTUSDT",
            "DNTUSDT",
            "MITHUSDT",
            "CKBUSDT",
            "BTGUSDT",
            "IOTXUSDT",
            "LSKUSDT",
        ]
        return major_symbols[:limit]

    def download_symbol_data(
        self,
        symbol: str,
        date: str,
        interval: str = "1m",
        market_type: MarketType = "spot",
    ) -> Optional[pd.DataFrame]:
        """
        Download data for a specific symbol and date.

        Args:
            symbol: Trading symbol
            date: Date in YYYY-MM-DD format
            interval: Kline interval
            market_type: Market type ('spot' or 'futures')

        Returns:
            DataFrame with kline data or None if failed
        """
        try:
            # Construct URL based on market type
            if market_type == "spot":
                url = f"{self.base_url}/spot/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{date}.zip"
            else:
                url = f"{self.base_url}/futures/um/daily/klines/{symbol}/{interval}/{symbol}-{interval}-{date}.zip"

            with self.download_lock:
                logger.debug(f"Downloading {market_type} {symbol} data for {date}")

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

                    # Convert timestamps
                    try:
                        df["timestamp"] = pd.to_datetime(df["open_time"], unit="ms")
                    except (
                        ValueError,
                        pd.errors.OutOfBoundsDatetime,
                        pd.errors.ParserError,
                    ):
                        try:
                            df["timestamp"] = pd.to_datetime(df["open_time"], unit="s")
                        except (
                            ValueError,
                            pd.errors.OutOfBoundsDatetime,
                            pd.errors.ParserError,
                        ):
                            logger.warning(
                                f"Failed to parse timestamps for {symbol} on {date}"
                            )
                            df["timestamp"] = pd.to_datetime(date) + pd.to_timedelta(
                                range(len(df)), unit="min"
                            )

                    df["symbol"] = symbol
                    df["interval"] = interval
                    df["market_type"] = market_type
                    df["date"] = date

                    # Select and rename columns to include all Binance Vision fields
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
                            "close_time",
                            "quote_asset_volume",
                            "number_of_trades",
                            "taker_buy_base_asset_volume",
                            "taker_buy_quote_asset_volume",
                            "market_type",
                        ]
                    ].rename(
                        columns={
                            "quote_asset_volume": "quote_volume",
                            "number_of_trades": "trade_count",
                            "taker_buy_base_asset_volume": "taker_buy_base_volume",
                            "taker_buy_quote_asset_volume": "taker_buy_quote_volume",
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
                        "taker_buy_base_volume",
                        "taker_buy_quote_volume",
                    ]
                    for col in numeric_cols:
                        df[col] = pd.to_numeric(df[col], errors="coerce")

                    # Convert close_time to datetime with error handling
                    try:
                        df["close_time"] = pd.to_datetime(df["close_time"], unit="ms")
                    except (
                        ValueError,
                        pd.errors.OutOfBoundsDatetime,
                        pd.errors.ParserError,
                    ):
                        try:
                            df["close_time"] = pd.to_datetime(
                                df["close_time"], unit="s"
                            )
                        except (
                            ValueError,
                            pd.errors.OutOfBoundsDatetime,
                            pd.errors.ParserError,
                        ):
                            logger.warning(
                                f"Failed to parse close_time for {symbol} on {date}, using calculated close_time"
                            )
                            # Calculate close_time as timestamp + 1 day - 1 millisecond for daily data
                            # or timestamp + 1 minute - 1 millisecond for minute data
                            if interval == "1d":
                                df["close_time"] = (
                                    df["timestamp"]
                                    + pd.Timedelta(days=1)
                                    - pd.Timedelta(milliseconds=1)
                                )
                            else:
                                df["close_time"] = (
                                    df["timestamp"]
                                    + pd.Timedelta(minutes=1)
                                    - pd.Timedelta(milliseconds=1)
                                )

                    with self.download_lock:
                        logger.debug(
                            f"Successfully downloaded {len(df)} {market_type} records for {symbol} on {date}"
                        )

                    return df
                else:
                    logger.warning(f"CSV file not found in ZIP for {symbol} on {date}")
                    return None

        except requests.exceptions.RequestException as e:
            if "404" in str(e):
                logger.debug(
                    f"{market_type.capitalize()} data not available for {symbol} on {date}"
                )
            else:
                logger.error(
                    f"Failed to download {market_type} {symbol} data for {date}: {e}"
                )
            return None
        except Exception as e:
            logger.error(
                f"Error processing {market_type} {symbol} data for {date}: {e}"
            )
            return None

    def save_to_database(self, df: pd.DataFrame, market_type: MarketType) -> bool:
        """
        Save DataFrame to ClickHouse database.

        Args:
            df: DataFrame with kline data
            market_type: Market type ('spot' or 'futures')

        Returns:
            True if successful, False otherwise
        """
        try:
            if df.empty:
                return False

            # Determine table name based on market type and interval
            interval = df["interval"].iloc[0] if "interval" in df.columns else "1m"

            if market_type == "spot":
                if interval == "1m":
                    table_name = "crypto_klines_1m"
                elif interval == "1d":
                    table_name = "crypto_klines_1d"
                else:
                    table_name = f"crypto_klines_{interval}"
            else:
                if interval == "1m":
                    table_name = "futures_klines_1m"
                elif interval == "1d":
                    table_name = "futures_klines_1d"
                else:
                    table_name = f"futures_klines_{interval}"

            # Prepare data for insertion with all Binance Vision fields
            columns_to_insert = [
                "timestamp",
                "symbol",
                "interval",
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
            ]

            df_to_insert = df[columns_to_insert].copy()

            # Insert into database
            self.db_client.insert_dataframe(table_name, df_to_insert)
            logger.debug(
                f"Saved {len(df_to_insert)} {market_type} records to {table_name}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to save {market_type} data to database: {e}")
            return False

    def download_historical_data(
        self,
        symbols: Optional[List[str]] = None,
        days: int = 30,
        interval: str = "1m",
        market_types: List[MarketType] = ["spot", "futures"],
        save_to_db: bool = True,
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        """
        Download historical data for multiple symbols and market types.

        Args:
            symbols: List of symbols to download (None for top symbols)
            days: Number of days to download
            interval: Kline interval
            market_types: List of market types to download
            save_to_db: Whether to save to database

        Returns:
            Dictionary mapping market_type -> symbol -> DataFrame
        """
        results = {}

        for market_type in market_types:
            logger.info(f"Starting {market_type} market data download")

            # Get symbols for this market type
            if symbols is None:
                market_symbols = self.get_top_symbols(500, market_type)
            else:
                market_symbols = symbols

            logger.info(
                f"Starting download for {len(market_symbols)} {market_type} symbols, "
                f"{days} days, {interval} interval"
            )

            # Generate date range (use recent historical data)
            end_date = datetime.now() - timedelta(days=1)  # Yesterday
            start_date = end_date - timedelta(days=days)

            dates = []
            current_date = start_date
            while current_date <= end_date:
                dates.append(current_date.strftime("%Y-%m-%d"))
                current_date += timedelta(days=1)

            market_results = {}
            total_tasks = len(market_symbols) * len(dates)
            completed_tasks = 0

            # Create download tasks
            download_tasks = []
            for symbol in market_symbols:
                for date in dates:
                    download_tasks.append((symbol, date, interval, market_type))

            logger.info(f"Created {len(download_tasks)} {market_type} download tasks")

            # Download data using thread pool
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                # Submit all tasks
                future_to_task = {
                    executor.submit(
                        self.download_symbol_data, symbol, date, interval, market_type
                    ): (symbol, date)
                    for symbol, date, interval, market_type in download_tasks
                }

                # Process completed tasks
                for future in as_completed(future_to_task):
                    symbol, date = future_to_task[future]
                    completed_tasks += 1

                    try:
                        df = future.result()

                        if df is not None and not df.empty:
                            # Add to results
                            if symbol not in market_results:
                                market_results[symbol] = []
                            market_results[symbol].append(df)

                            # Save to database if requested
                            if save_to_db:
                                self.save_to_database(df, market_type)

                        # Progress logging
                        if completed_tasks % 100 == 0:
                            progress = (completed_tasks / total_tasks) * 100
                            logger.info(
                                f"{market_type.capitalize()} Progress: {progress:.1f}% "
                                f"({completed_tasks}/{total_tasks})"
                            )

                    except Exception as e:
                        logger.error(
                            f"{market_type} task failed for {symbol} on {date}: {e}"
                        )

                    # Rate limiting
                    time.sleep(0.1)

            # Combine DataFrames for each symbol
            final_market_results = {}
            for symbol, dfs in market_results.items():
                if dfs:
                    combined_df = pd.concat(dfs, ignore_index=True)
                    combined_df = combined_df.sort_values("timestamp").reset_index(
                        drop=True
                    )
                    final_market_results[symbol] = combined_df
                    logger.info(
                        f"Combined {len(combined_df)} {market_type} records for {symbol}"
                    )

            results[market_type] = final_market_results
            logger.info(
                f"{market_type.capitalize()} download completed. "
                f"Successfully downloaded data for {len(final_market_results)} symbols"
            )

        return results

    def download_top_500_crypto_data(
        self, days: int = 30, interval: str = "1m", include_futures: bool = True
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        """
        Download data for top 500 cryptocurrencies from both spot and futures markets.

        Args:
            days: Number of days to download
            interval: Kline interval
            include_futures: Whether to include futures data

        Returns:
            Dictionary mapping market_type -> symbol -> DataFrame
        """
        market_types = ["spot"]
        if include_futures:
            market_types.append("futures")

        logger.info(
            f"Starting download for top 500 cryptocurrencies from {market_types} markets"
        )

        return self.download_historical_data(
            symbols=None,  # Will get top symbols automatically
            days=days,
            interval=interval,
            market_types=market_types,
            save_to_db=True,
        )

    def download_daily_data_for_top_500(
        self, years: int = 3, include_futures: bool = True
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        """
        Download daily data for top 500 cryptocurrencies by market cap.

        Args:
            years: Number of years of historical data to download
            include_futures: Whether to include futures data

        Returns:
            Dictionary mapping market_type -> symbol -> DataFrame
        """
        market_types = ["spot"]
        if include_futures:
            market_types.append("futures")

        logger.info(
            f"Starting daily data download for top 500 cryptocurrencies from {market_types} markets"
        )
        logger.info(f"Downloading {years} years of historical daily data")

        return self.download_historical_data(
            symbols=None,  # Will get top symbols automatically
            days=years * 365,  # Convert years to days
            interval="1d",
            market_types=market_types,
            save_to_db=True,
        )

    def close(self):
        """Close the downloader and cleanup resources."""
        self.session.close()
        logger.info("BinanceMarketDownloader closed")
