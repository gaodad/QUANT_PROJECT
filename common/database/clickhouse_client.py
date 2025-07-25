"""
ClickHouse database client for storing and retrieving market data.
"""

import pandas as pd
import threading
from typing import List, Dict, Any, Optional
from datetime import datetime, date
from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class ClickHouseClient:
    """ClickHouse database client for market data operations."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
    ):
        """
        Initialize ClickHouse client.

        Args:
            host: ClickHouse host
            port: ClickHouse port
            username: Username
            password: Password
            database: Database name
        """
        settings = get_settings()

        self.host = host or settings.database.clickhouse_host
        self.port = port or settings.database.clickhouse_port
        self.username = username or settings.database.clickhouse_user
        self.password = password or settings.database.clickhouse_password
        self.database = database or settings.database.clickhouse_database

        self.client = None
        self._lock = threading.Lock()  # Thread lock for concurrent access
        logger.info(f"Initialized ClickHouse client config for {self.host}:{self.port}")

    def _connect(self) -> None:
        """Establish connection to ClickHouse."""
        try:
            import clickhouse_connect

            # First connect without specifying database to create it if needed
            self.client = clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
            )
            logger.info(f"Connected to ClickHouse at {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to ClickHouse: {e}")
            raise

    def execute(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> Any:
        """Execute a query."""
        if self.client is None:
            self._connect()

        logger.debug(f"Executing query: {query}")
        try:
            result = self.client.command(query, parameters=parameters)
            return result
        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            raise

    def insert_dataframe(self, table: str, df: pd.DataFrame) -> None:
        """Insert DataFrame into table with thread safety."""
        with self._lock:  # Ensure thread-safe database access
            if self.client is None:
                self._connect()

            # Ensure we're using the correct database
            full_table_name = f"{self.database}.{table}"
            logger.debug(f"Inserting {len(df)} rows into {full_table_name}")
            try:
                self.client.insert_df(full_table_name, df)
                logger.info(
                    f"✅ Successfully inserted {len(df)} rows into {full_table_name}"
                )
            except Exception as e:
                logger.error(f"❌ Failed to insert data into {full_table_name}: {e}")
                # Log DataFrame info for debugging
                logger.debug(f"DataFrame columns: {list(df.columns)}")
                logger.debug(f"DataFrame dtypes: {df.dtypes.to_dict()}")
                if not df.empty:
                    logger.debug(f"Sample data:\n{df.head(2)}")
                raise

    def query_to_dataframe(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> pd.DataFrame:
        """Execute query and return result as DataFrame."""
        if self.client is None:
            self._connect()

        logger.debug(f"Executing query to DataFrame: {query}")
        try:
            result = self.client.query_df(query, parameters=parameters)
            return result
        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            raise

    def execute_query(
        self, query: str, parameters: Optional[Dict[str, Any]] = None
    ) -> List[Dict]:
        """Execute query and return result as list of dictionaries."""
        if self.client is None:
            self._connect()

        logger.debug(f"Executing query: {query}")
        try:
            result = self.client.query(query, parameters=parameters)
            return result.result_rows
        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            raise

    def create_database(self) -> None:
        """Create the database if it doesn't exist."""
        if self.client is None:
            self._connect()

        logger.info(f"Creating database {self.database}")
        try:
            self.execute(f"CREATE DATABASE IF NOT EXISTS {self.database}")
            logger.info(f"Database {self.database} created successfully")

            # Reconnect to the specific database
            import clickhouse_connect

            self.client = clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                database=self.database,
            )
            logger.info(f"Reconnected to database {self.database}")
        except Exception as e:
            logger.error(f"Failed to create database {self.database}: {e}")
            raise

    def create_tables(self) -> None:
        """Create all necessary tables for the framework."""
        # 加密货币K线数据表
        crypto_klines_sql = """
        CREATE TABLE IF NOT EXISTS crypto_klines (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, interval, timestamp)
        SETTINGS index_granularity = 8192
        """

        # A股K线数据表
        stock_klines_sql = """
        CREATE TABLE IF NOT EXISTS stock_klines (
            timestamp Date,
            symbol String,
            market String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume UInt64,
            amount Float64,
            turnover_rate Float64,
            pe_ratio Float64,
            pb_ratio Float64,
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, market, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 因子数据表
        factors_sql = """
        CREATE TABLE IF NOT EXISTS factors (
            timestamp DateTime,
            symbol String,
            market String,
            factor_name String,
            factor_value Float64,
            factor_category String,
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, market, factor_name, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 交易记录表
        trades_sql = """
        CREATE TABLE IF NOT EXISTS trades (
            trade_id String,
            timestamp DateTime64(3),
            symbol String,
            market String,
            side Enum8('buy' = 1, 'sell' = 2),
            quantity Float64,
            price Float64,
            commission Float64,
            strategy_name String,
            order_id String,
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, market, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 持仓表
        positions_sql = """
        CREATE TABLE IF NOT EXISTS positions (
            timestamp DateTime,
            symbol String,
            market String,
            quantity Float64,
            avg_price Float64,
            market_value Float64,
            unrealized_pnl Float64,
            strategy_name String,
            created_at DateTime DEFAULT now()
        ) ENGINE = ReplacingMergeTree(created_at)
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, market, strategy_name, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 组合表现表
        portfolio_sql = """
        CREATE TABLE IF NOT EXISTS portfolio (
            timestamp DateTime,
            strategy_name String,
            total_value Float64,
            cash Float64,
            positions_value Float64,
            daily_return Float64,
            cumulative_return Float64,
            max_drawdown Float64,
            sharpe_ratio Float64,
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (strategy_name, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 实时行情表
        realtime_quotes_sql = """
        CREATE TABLE IF NOT EXISTS realtime_quotes (
            timestamp DateTime64(3),
            symbol String,
            market String,
            bid_price Float64,
            ask_price Float64,
            last_price Float64,
            volume_24h Float64,
            change_24h Float64,
            change_percent_24h Float64,
            created_at DateTime DEFAULT now()
        ) ENGINE = ReplacingMergeTree(created_at)
        PARTITION BY toYYYYMM(timestamp)
        ORDER BY (symbol, market, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 1分钟K线数据表（专门用于高频数据）
        crypto_klines_1m_sql = """
        CREATE TABLE IF NOT EXISTS crypto_klines_1m (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYYYYMM(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 期货K线数据表
        futures_klines_sql = """
        CREATE TABLE IF NOT EXISTS futures_klines (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp),
            created_at DateTime DEFAULT now()
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYYYYMM(timestamp))
        ORDER BY (symbol, interval, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 期货1分钟K线数据表
        futures_klines_1m_sql = """
        CREATE TABLE IF NOT EXISTS futures_klines_1m (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYYYYMM(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 现货日频K线数据表
        crypto_klines_1d_sql = """
        CREATE TABLE IF NOT EXISTS crypto_klines_1d (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYear(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """

        # 期货日频K线数据表
        futures_klines_1d_sql = """
        CREATE TABLE IF NOT EXISTS futures_klines_1d (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYear(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """

        tables_sql = {
            "crypto_klines": crypto_klines_sql,
            "crypto_klines_1m": crypto_klines_1m_sql,
            "crypto_klines_1d": crypto_klines_1d_sql,
            "futures_klines": futures_klines_sql,
            "futures_klines_1m": futures_klines_1m_sql,
            "futures_klines_1d": futures_klines_1d_sql,
            "stock_klines": stock_klines_sql,
            "factors": factors_sql,
            "trades": trades_sql,
            "positions": positions_sql,
            "portfolio": portfolio_sql,
            "realtime_quotes": realtime_quotes_sql,
        }

        for table_name, sql in tables_sql.items():
            try:
                logger.info(f"Creating table {table_name}")
                self.execute(sql)
                logger.info(f"Table {table_name} created successfully")
            except Exception as e:
                logger.error(f"Failed to create table {table_name}: {e}")
                raise

    def insert_crypto_klines(self, df: pd.DataFrame) -> None:
        """Insert crypto kline data."""
        if df.empty:
            return
        logger.info(f"Inserting {len(df)} crypto kline records")
        self.insert_dataframe("crypto_klines", df)

    def insert_data(self, table_name: str, data_tuples: List[tuple]) -> None:
        """Insert data tuples into specified table."""
        if not data_tuples:
            return
        logger.info(f"Inserting {len(data_tuples)} records into {table_name}")
        # Convert tuples to DataFrame for insertion
        # This is a simplified approach - in practice you'd need column names
        df = pd.DataFrame(data_tuples)
        self.insert_dataframe(table_name, df)

    def insert_stock_klines(self, df: pd.DataFrame) -> None:
        """Insert stock kline data."""
        if df.empty:
            return
        logger.info(f"Inserting {len(df)} stock kline records")
        self.insert_dataframe("stock_klines", df)

    def insert_factors(self, df: pd.DataFrame) -> None:
        """Insert factor data."""
        if df.empty:
            return
        logger.info(f"Inserting {len(df)} factor records")
        self.insert_dataframe("factors", df)

    def insert_trades(self, df: pd.DataFrame) -> None:
        """Insert trade data."""
        if df.empty:
            return
        logger.info(f"Inserting {len(df)} trade records")
        self.insert_dataframe("trades", df)

    def get_crypto_klines(
        self,
        symbol: str,
        interval: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        """Get crypto kline data."""
        conditions = [f"symbol = '{symbol}'", f"interval = '{interval}'"]

        if start_time:
            conditions.append(f"timestamp >= '{start_time}'")
        if end_time:
            conditions.append(f"timestamp <= '{end_time}'")

        where_clause = " AND ".join(conditions)
        limit_clause = f" LIMIT {limit}" if limit else ""

        query = f"""
        SELECT * FROM crypto_klines
        WHERE {where_clause}
        ORDER BY timestamp DESC
        {limit_clause}
        """

        logger.debug(f"Getting crypto klines for {symbol} {interval}")
        return self.query_to_dataframe(query)

    def get_stock_klines(
        self,
        symbol: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        """Get stock kline data."""
        conditions = [f"symbol = '{symbol}'"]

        if start_time:
            conditions.append(f"timestamp >= '{start_time}'")
        if end_time:
            conditions.append(f"timestamp <= '{end_time}'")

        where_clause = " AND ".join(conditions)
        limit_clause = f" LIMIT {limit}" if limit else ""

        query = f"""
        SELECT * FROM stock_klines
        WHERE {where_clause}
        ORDER BY timestamp DESC
        {limit_clause}
        """

        logger.debug(f"Getting stock klines for {symbol}")
        return self.query_to_dataframe(query)

    def get_factors(
        self,
        symbol: str,
        factor_names: Optional[List[str]] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> pd.DataFrame:
        """Get factor data."""
        conditions = [f"symbol = '{symbol}'"]

        if factor_names:
            factor_list = "', '".join(factor_names)
            conditions.append(f"factor_name IN ('{factor_list}')")
        if start_time:
            conditions.append(f"timestamp >= '{start_time}'")
        if end_time:
            conditions.append(f"timestamp <= '{end_time}'")

        where_clause = " AND ".join(conditions)

        query = f"""
        SELECT * FROM factors
        WHERE {where_clause}
        ORDER BY timestamp DESC, factor_name
        """

        logger.debug(f"Getting factors for {symbol}")
        return self.query_to_dataframe(query)

    def close(self) -> None:
        """Close the database connection."""
        logger.info("Would close ClickHouse connection")


# Global client instance
_client: Optional[ClickHouseClient] = None


def get_client() -> ClickHouseClient:
    """Get the global ClickHouse client instance."""
    global _client
    if _client is None:
        _client = ClickHouseClient()
    return _client


def initialize_database() -> None:
    """Initialize the database and create all tables."""
    client = get_client()
    client.create_database()
    client.create_tables()
    logger.info("Database initialized successfully")
