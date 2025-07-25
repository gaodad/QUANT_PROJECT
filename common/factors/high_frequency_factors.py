"""
High-frequency technical factors for 1-minute data.
Specialized factors for intraday trading and high-frequency analysis.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from config.logging import get_logger

# Try to import talib, use fallback if not available
try:
    import talib

    HAS_TALIB = True
except ImportError:
    HAS_TALIB = False
    print("Warning: TA-Lib not available, using simplified calculations")

logger = get_logger(__name__)


class HighFrequencyFactors:
    """Calculate high-frequency technical factors for 1-minute data."""

    def __init__(self):
        """Initialize the high-frequency factors calculator."""
        logger.info("Initialized HighFrequencyFactors")

    def calculate_all_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all high-frequency factors.

        Args:
            df: DataFrame with OHLCV data

        Returns:
            DataFrame with all factors added
        """
        if df.empty:
            return df

        result_df = df.copy()

        # Basic price factors
        result_df = self.add_price_factors(result_df)

        # Volume factors
        result_df = self.add_volume_factors(result_df)

        # Momentum factors
        result_df = self.add_momentum_factors(result_df)

        # Volatility factors
        result_df = self.add_volatility_factors(result_df)

        # Microstructure factors
        result_df = self.add_microstructure_factors(result_df)

        # Intraday patterns
        result_df = self.add_intraday_patterns(result_df)

        logger.info(
            f"Calculated {len(result_df.columns) - len(df.columns)} high-frequency factors"
        )
        return result_df

    def add_price_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add price-based factors."""
        # Returns at different frequencies
        df["return_1m"] = df["close"].pct_change()
        df["return_5m"] = df["close"].pct_change(5)
        df["return_15m"] = df["close"].pct_change(15)
        df["return_30m"] = df["close"].pct_change(30)
        df["return_60m"] = df["close"].pct_change(60)

        # Log returns
        df["log_return_1m"] = np.log(df["close"] / df["close"].shift(1))
        df["log_return_5m"] = np.log(df["close"] / df["close"].shift(5))

        # Price position within the bar
        df["price_position"] = (df["close"] - df["low"]) / (df["high"] - df["low"])
        df["price_position"] = df["price_position"].fillna(0.5)

        # Gap analysis
        df["gap"] = (df["open"] - df["close"].shift(1)) / df["close"].shift(1)
        df["gap_size"] = np.abs(df["gap"])

        # High-low spread
        df["hl_spread"] = (df["high"] - df["low"]) / df["close"]
        df["oc_spread"] = np.abs(df["open"] - df["close"]) / df["close"]

        return df

    def add_volume_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volume-based factors."""
        # Volume moving averages
        df["volume_ma_5"] = df["volume"].rolling(5).mean()
        df["volume_ma_15"] = df["volume"].rolling(15).mean()
        df["volume_ma_30"] = df["volume"].rolling(30).mean()

        # Volume ratios
        df["volume_ratio_5"] = df["volume"] / df["volume_ma_5"]
        df["volume_ratio_15"] = df["volume"] / df["volume_ma_15"]
        df["volume_ratio_30"] = df["volume"] / df["volume_ma_30"]

        # Volume-weighted price
        df["vwap_5"] = (df["close"] * df["volume"]).rolling(5).sum() / df[
            "volume"
        ].rolling(5).sum()
        df["vwap_15"] = (df["close"] * df["volume"]).rolling(15).sum() / df[
            "volume"
        ].rolling(15).sum()
        df["vwap_30"] = (df["close"] * df["volume"]).rolling(30).sum() / df[
            "volume"
        ].rolling(30).sum()

        # Price vs VWAP
        df["price_vs_vwap_5"] = (df["close"] - df["vwap_5"]) / df["vwap_5"]
        df["price_vs_vwap_15"] = (df["close"] - df["vwap_15"]) / df["vwap_15"]
        df["price_vs_vwap_30"] = (df["close"] - df["vwap_30"]) / df["vwap_30"]

        # Volume surge detection
        df["volume_surge"] = (df["volume"] > df["volume_ma_15"] * 2).astype(int)

        # On-balance volume
        df["obv"] = (df["volume"] * np.sign(df["return_1m"])).cumsum()
        df["obv_ma_15"] = df["obv"].rolling(15).mean()
        df["obv_divergence"] = df["obv"] - df["obv_ma_15"]

        return df

    def add_momentum_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add momentum factors."""
        # RSI at different periods
        df["rsi_5"] = talib.RSI(df["close"].values, timeperiod=5)
        df["rsi_14"] = talib.RSI(df["close"].values, timeperiod=14)
        df["rsi_30"] = talib.RSI(df["close"].values, timeperiod=30)

        # MACD
        macd, macd_signal, macd_hist = talib.MACD(
            df["close"].values, fastperiod=12, slowperiod=26, signalperiod=9
        )
        df["macd"] = macd
        df["macd_signal"] = macd_signal
        df["macd_histogram"] = macd_hist

        # Stochastic
        slowk, slowd = talib.STOCH(
            df["high"].values,
            df["low"].values,
            df["close"].values,
            fastk_period=5,
            slowk_period=3,
            slowd_period=3,
        )
        df["stoch_k"] = slowk
        df["stoch_d"] = slowd

        # Williams %R
        df["williams_r"] = talib.WILLR(
            df["high"].values, df["low"].values, df["close"].values, timeperiod=14
        )

        # Rate of change
        df["roc_5"] = talib.ROC(df["close"].values, timeperiod=5)
        df["roc_15"] = talib.ROC(df["close"].values, timeperiod=15)

        # Momentum oscillator
        df["momentum_5"] = df["close"] / df["close"].shift(5) - 1
        df["momentum_15"] = df["close"] / df["close"].shift(15) - 1

        return df

    def add_volatility_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volatility factors."""
        # Realized volatility at different windows
        df["volatility_5"] = df["return_1m"].rolling(5).std() * np.sqrt(
            60 * 24 * 365
        )  # Annualized
        df["volatility_15"] = df["return_1m"].rolling(15).std() * np.sqrt(60 * 24 * 365)
        df["volatility_30"] = df["return_1m"].rolling(30).std() * np.sqrt(60 * 24 * 365)
        df["volatility_60"] = df["return_1m"].rolling(60).std() * np.sqrt(60 * 24 * 365)

        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = talib.BBANDS(
            df["close"].values, timeperiod=20, nbdevup=2, nbdevdn=2
        )
        df["bb_upper"] = bb_upper
        df["bb_middle"] = bb_middle
        df["bb_lower"] = bb_lower
        df["bb_width"] = (bb_upper - bb_lower) / bb_middle
        df["bb_position"] = (df["close"] - bb_lower) / (bb_upper - bb_lower)

        # Average True Range
        df["atr_5"] = talib.ATR(
            df["high"].values, df["low"].values, df["close"].values, timeperiod=5
        )
        df["atr_14"] = talib.ATR(
            df["high"].values, df["low"].values, df["close"].values, timeperiod=14
        )

        # Volatility ratio
        df["volatility_ratio"] = df["volatility_5"] / df["volatility_30"]

        # Garman-Klass volatility estimator
        df["gk_volatility"] = (
            np.log(df["high"] / df["low"]) ** 2 / 2
            - (2 * np.log(2) - 1) * np.log(df["close"] / df["open"]) ** 2
        )
        df["gk_volatility_ma"] = df["gk_volatility"].rolling(15).mean()

        return df

    def add_microstructure_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add microstructure factors."""
        # Trade intensity (using trade_count if available)
        if "trade_count" in df.columns:
            df["trade_intensity"] = (
                df["trade_count"] / df["trade_count"].rolling(15).mean()
            )
            df["avg_trade_size"] = df["volume"] / df["trade_count"]
            df["avg_trade_size_ma"] = df["avg_trade_size"].rolling(15).mean()
            df["trade_size_ratio"] = df["avg_trade_size"] / df["avg_trade_size_ma"]

        # Price impact measures
        df["price_impact"] = np.abs(df["return_1m"]) / (
            df["volume"] / df["volume"].rolling(15).mean()
        )

        # Bid-ask spread proxy (using high-low)
        df["spread_proxy"] = (df["high"] - df["low"]) / df["close"]
        df["spread_ma"] = df["spread_proxy"].rolling(15).mean()
        df["spread_ratio"] = df["spread_proxy"] / df["spread_ma"]

        # Order flow imbalance proxy
        df["flow_imbalance"] = np.where(
            df["return_1m"] > 0, df["volume"], -df["volume"]
        )
        df["flow_imbalance_5"] = df["flow_imbalance"].rolling(5).sum()
        df["flow_imbalance_15"] = df["flow_imbalance"].rolling(15).sum()

        return df

    def add_intraday_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add intraday pattern factors."""
        # Time-based features
        df["hour"] = df["timestamp"].dt.hour
        df["minute"] = df["timestamp"].dt.minute
        df["day_of_week"] = df["timestamp"].dt.dayofweek

        # Session indicators
        df["is_asian_session"] = ((df["hour"] >= 0) & (df["hour"] < 8)).astype(int)
        df["is_european_session"] = ((df["hour"] >= 8) & (df["hour"] < 16)).astype(int)
        df["is_us_session"] = ((df["hour"] >= 16) & (df["hour"] < 24)).astype(int)

        # Market open/close effects
        df["is_market_open"] = ((df["hour"] >= 9) & (df["hour"] < 16)).astype(int)
        df["minutes_from_open"] = np.where(
            df["is_market_open"], (df["hour"] - 9) * 60 + df["minute"], np.nan
        )

        # Intraday momentum
        df["intraday_high"] = df.groupby(df["timestamp"].dt.date)["high"].cummax()
        df["intraday_low"] = df.groupby(df["timestamp"].dt.date)["low"].cummin()
        df["intraday_range"] = df["intraday_high"] - df["intraday_low"]
        df["intraday_position"] = (df["close"] - df["intraday_low"]) / df[
            "intraday_range"
        ]

        # Volume patterns
        df["hourly_volume_avg"] = df.groupby(df["hour"])["volume"].transform("mean")
        df["volume_vs_hourly_avg"] = df["volume"] / df["hourly_volume_avg"]

        return df

    def get_factor_names(self) -> Dict[str, List[str]]:
        """Get names of all factors by category."""
        return {
            "price": [
                "return_1m",
                "return_5m",
                "return_15m",
                "return_30m",
                "return_60m",
                "log_return_1m",
                "log_return_5m",
                "price_position",
                "gap",
                "gap_size",
                "hl_spread",
                "oc_spread",
            ],
            "volume": [
                "volume_ma_5",
                "volume_ma_15",
                "volume_ma_30",
                "volume_ratio_5",
                "volume_ratio_15",
                "volume_ratio_30",
                "vwap_5",
                "vwap_15",
                "vwap_30",
                "price_vs_vwap_5",
                "price_vs_vwap_15",
                "price_vs_vwap_30",
                "volume_surge",
                "obv",
                "obv_ma_15",
                "obv_divergence",
            ],
            "momentum": [
                "rsi_5",
                "rsi_14",
                "rsi_30",
                "macd",
                "macd_signal",
                "macd_histogram",
                "stoch_k",
                "stoch_d",
                "williams_r",
                "roc_5",
                "roc_15",
                "momentum_5",
                "momentum_15",
            ],
            "volatility": [
                "volatility_5",
                "volatility_15",
                "volatility_30",
                "volatility_60",
                "bb_upper",
                "bb_middle",
                "bb_lower",
                "bb_width",
                "bb_position",
                "atr_5",
                "atr_14",
                "volatility_ratio",
                "gk_volatility",
                "gk_volatility_ma",
            ],
            "microstructure": [
                "trade_intensity",
                "avg_trade_size",
                "avg_trade_size_ma",
                "trade_size_ratio",
                "price_impact",
                "spread_proxy",
                "spread_ma",
                "spread_ratio",
                "flow_imbalance",
                "flow_imbalance_5",
                "flow_imbalance_15",
            ],
            "intraday": [
                "hour",
                "minute",
                "day_of_week",
                "is_asian_session",
                "is_european_session",
                "is_us_session",
                "is_market_open",
                "minutes_from_open",
                "intraday_high",
                "intraday_low",
                "intraday_range",
                "intraday_position",
                "hourly_volume_avg",
                "volume_vs_hourly_avg",
            ],
        }


def get_high_frequency_factors() -> HighFrequencyFactors:
    """Get the high-frequency factors calculator instance."""
    return HighFrequencyFactors()
