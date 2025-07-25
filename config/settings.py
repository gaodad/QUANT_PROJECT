"""
Global configuration settings for the quantitative trading framework.
"""

from pathlib import Path
from typing import Optional
from pydantic import Field, ConfigDict
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class DatabaseSettings(BaseSettings):
    """Database configuration settings."""

    model_config = ConfigDict(env_prefix="DB_")

    # ClickHouse settings
    clickhouse_host: str = Field(default="localhost")
    clickhouse_port: int = Field(default=9000)
    clickhouse_user: str = Field(default="default")
    clickhouse_password: str = Field(default="")
    clickhouse_database: str = Field(default="quant_db")


class BinanceSettings(BaseSettings):
    """Binance API configuration settings."""

    api_key: str = Field(default="", env="BINANCE_API_KEY")
    api_secret: str = Field(default="", env="BINANCE_API_SECRET")
    testnet: bool = Field(default=True, env="BINANCE_TESTNET")
    base_url: str = Field(default="https://api.binance.com", env="BINANCE_BASE_URL")

    class Config:
        env_prefix = "BINANCE_"


class StockSettings(BaseSettings):
    """Stock market API configuration settings."""

    # A股数据源配置
    tushare_token: str = Field(default="", env="TUSHARE_TOKEN")
    akshare_enabled: bool = Field(default=True, env="AKSHARE_ENABLED")

    class Config:
        env_prefix = "STOCK_"


class TradingSettings(BaseSettings):
    """Trading configuration settings."""

    # Risk management
    max_position_size: float = Field(
        default=0.1, description="Maximum position size as fraction of portfolio"
    )
    max_daily_loss: float = Field(
        default=0.02, description="Maximum daily loss as fraction of portfolio"
    )
    stop_loss_pct: float = Field(
        default=0.05, description="Default stop loss percentage"
    )
    take_profit_pct: float = Field(
        default=0.10, description="Default take profit percentage"
    )

    # Trading parameters
    commission_rate: float = Field(
        default=0.001, description="Commission rate for trading"
    )
    slippage: float = Field(default=0.0005, description="Slippage assumption")

    class Config:
        env_prefix = "TRADING_"


class BacktestSettings(BaseSettings):
    """Backtesting configuration settings."""

    initial_cash: float = Field(
        default=100000.0, description="Initial cash for backtesting"
    )
    start_date: str = Field(
        default="2020-01-01", description="Default backtest start date"
    )
    end_date: str = Field(default="2023-12-31", description="Default backtest end date")
    benchmark: str = Field(default="SPY", description="Benchmark symbol for comparison")

    class Config:
        env_prefix = "BACKTEST_"


class ModelSettings(BaseSettings):
    """Machine learning model configuration settings."""

    # Model training
    train_test_split: float = Field(default=0.8, description="Train/test split ratio")
    validation_split: float = Field(default=0.2, description="Validation split ratio")
    random_state: int = Field(
        default=42, description="Random state for reproducibility"
    )

    # Model parameters
    xgb_n_estimators: int = Field(
        default=100, description="XGBoost number of estimators"
    )
    lgb_n_estimators: int = Field(
        default=100, description="LightGBM number of estimators"
    )

    class Config:
        env_prefix = "MODEL_"


class LoggingSettings(BaseSettings):
    """Logging configuration settings."""

    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_file: str = Field(default="logs/quant_framework.log", env="LOG_FILE")
    log_rotation: str = Field(default="1 day", env="LOG_ROTATION")
    log_retention: str = Field(default="30 days", env="LOG_RETENTION")

    class Config:
        env_prefix = "LOG_"


class Settings(BaseSettings):
    """Main settings class that combines all configuration sections."""

    # Project settings
    project_name: str = "Quantitative Trading Framework"
    version: str = "0.1.0"
    debug: bool = Field(default=False, env="DEBUG")

    # Data directories
    data_dir: Path = Field(default=Path("data"), description="Data storage directory")
    models_dir: Path = Field(
        default=Path("models"), description="Model storage directory"
    )
    logs_dir: Path = Field(default=Path("logs"), description="Logs directory")
    reports_dir: Path = Field(default=Path("reports"), description="Reports directory")

    # Configuration sections
    database: DatabaseSettings = DatabaseSettings()
    binance: BinanceSettings = BinanceSettings()
    stock: StockSettings = StockSettings()
    trading: TradingSettings = TradingSettings()
    backtest: BacktestSettings = BacktestSettings()
    model: ModelSettings = ModelSettings()
    logging: LoggingSettings = LoggingSettings()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Create directories if they don't exist
        for directory in [
            self.data_dir,
            self.models_dir,
            self.logs_dir,
            self.reports_dir,
        ]:
            directory.mkdir(parents=True, exist_ok=True)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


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
