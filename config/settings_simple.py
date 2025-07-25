"""
Simplified configuration settings for the quantitative trading framework.
"""

import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class DatabaseSettings:
    """Database configuration settings."""

    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_user: str = "default"
    clickhouse_password: str = "gaoyang11235"
    clickhouse_database: str = "quant_trading"


@dataclass
class BinanceSettings:
    """Binance API configuration settings."""

    api_key: str = ""
    api_secret: str = ""
    testnet: bool = True
    base_url: str = "https://api.binance.com"


@dataclass
class StockSettings:
    """Stock market API configuration settings."""

    tushare_token: str = ""
    akshare_enabled: bool = True


@dataclass
class TradingSettings:
    """Trading configuration settings."""

    max_position_size: float = 0.1
    max_daily_loss: float = 0.02
    stop_loss_pct: float = 0.05
    take_profit_pct: float = 0.10
    commission_rate: float = 0.001
    slippage: float = 0.0005


@dataclass
class BacktestSettings:
    """Backtesting configuration settings."""

    initial_cash: float = 100000.0
    start_date: str = "2020-01-01"
    end_date: str = "2023-12-31"
    benchmark: str = "SPY"


@dataclass
class ModelSettings:
    """Machine learning model configuration settings."""

    train_test_split: float = 0.8
    validation_split: float = 0.2
    random_state: int = 42
    xgb_n_estimators: int = 100
    lgb_n_estimators: int = 100


@dataclass
class LoggingSettings:
    """Logging configuration settings."""

    log_level: str = "INFO"
    log_file: str = "logs/quant_framework.log"
    log_rotation: str = "1 day"
    log_retention: str = "30 days"


@dataclass
class Settings:
    """Main settings class that combines all configuration sections."""

    # Project settings
    project_name: str = "Quantitative Trading Framework"
    version: str = "0.1.0"
    debug: bool = False

    # Data directories
    data_dir: Path = Path("data")
    models_dir: Path = Path("models")
    logs_dir: Path = Path("logs")
    reports_dir: Path = Path("reports")

    # Configuration sections
    database: DatabaseSettings = None
    binance: BinanceSettings = None
    stock: StockSettings = None
    trading: TradingSettings = None
    backtest: BacktestSettings = None
    model: ModelSettings = None
    logging: LoggingSettings = None

    def __post_init__(self):
        """Initialize sub-settings and create directories."""
        if self.database is None:
            self.database = DatabaseSettings()
        if self.binance is None:
            self.binance = BinanceSettings()
        if self.stock is None:
            self.stock = StockSettings()
        if self.trading is None:
            self.trading = TradingSettings()
        if self.backtest is None:
            self.backtest = BacktestSettings()
        if self.model is None:
            self.model = ModelSettings()
        if self.logging is None:
            self.logging = LoggingSettings()

        # Load from environment variables
        self._load_from_env()

        # Create directories if they don't exist
        for directory in [
            self.data_dir,
            self.models_dir,
            self.logs_dir,
            self.reports_dir,
        ]:
            directory.mkdir(parents=True, exist_ok=True)

    def _load_from_env(self):
        """Load settings from environment variables."""
        # Database settings
        self.database.clickhouse_host = os.getenv(
            "CLICKHOUSE_HOST", self.database.clickhouse_host
        )
        self.database.clickhouse_port = int(
            os.getenv("CLICKHOUSE_PORT", self.database.clickhouse_port)
        )
        self.database.clickhouse_user = os.getenv(
            "CLICKHOUSE_USER", self.database.clickhouse_user
        )
        self.database.clickhouse_password = os.getenv(
            "CLICKHOUSE_PASSWORD", self.database.clickhouse_password
        )
        self.database.clickhouse_database = os.getenv(
            "CLICKHOUSE_DATABASE", self.database.clickhouse_database
        )

        # Binance settings
        self.binance.api_key = os.getenv("BINANCE_API_KEY", self.binance.api_key)
        self.binance.api_secret = os.getenv(
            "BINANCE_API_SECRET", self.binance.api_secret
        )
        self.binance.testnet = os.getenv("BINANCE_TESTNET", "true").lower() == "true"

        # Stock settings
        self.stock.tushare_token = os.getenv("TUSHARE_TOKEN", self.stock.tushare_token)

        # Trading settings
        self.trading.max_position_size = float(
            os.getenv("TRADING_MAX_POSITION_SIZE", self.trading.max_position_size)
        )
        self.trading.stop_loss_pct = float(
            os.getenv("TRADING_STOP_LOSS_PCT", self.trading.stop_loss_pct)
        )

        # Logging settings
        self.logging.log_level = os.getenv("LOG_LEVEL", self.logging.log_level)
        self.logging.log_file = os.getenv("LOG_FILE", self.logging.log_file)


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get the global settings instance."""
    return settings


def update_settings(**kwargs) -> None:
    """Update global settings."""
    global settings
    for key, value in kwargs.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
