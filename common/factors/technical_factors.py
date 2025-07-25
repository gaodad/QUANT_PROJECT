"""
Technical analysis factors for quantitative trading.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, Union, List
from config.logging import get_logger

logger = get_logger(__name__)


class TechnicalFactors:
    """Technical analysis factors calculator."""

    def __init__(self):
        """Initialize technical factors calculator."""
        logger.info("Initialized TechnicalFactors")

    def calculate_all_factors(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all technical factors for the given data.

        Args:
            df: DataFrame with OHLCV data

        Returns:
            DataFrame with all technical factors
        """
        if df.empty:
            return df

        result = df.copy()

        try:
            # Basic features
            result = self.add_basic_features(result)

            # Moving averages
            result = self.add_moving_averages(result)

            # Momentum indicators
            result = self.add_momentum_indicators(result)

            # Volatility indicators
            result = self.add_volatility_indicators(result)

            # Volume indicators
            result = self.add_volume_indicators(result)

            # Trend indicators
            result = self.add_trend_indicators(result)

            # Pattern indicators
            result = self.add_pattern_indicators(result)

            logger.debug(f"Calculated technical factors for {len(result)} records")
            return result

        except Exception as e:
            logger.error(f"Failed to calculate technical factors: {e}")
            raise

    def add_basic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add basic price and volume features."""
        result = df.copy()

        # Price changes
        result["price_change_1d"] = result["close"].diff()
        result["price_change_pct_1d"] = result["close"].pct_change()

        # Price ratios
        if all(col in result.columns for col in ["high", "low", "open", "close"]):
            result["high_low_ratio"] = result["high"] / result["low"]
            result["open_close_ratio"] = result["open"] / result["close"]
            result["high_close_ratio"] = result["high"] / result["close"]
            result["low_close_ratio"] = result["low"] / result["close"]

        # Volume features
        if "volume" in result.columns:
            result["volume_change_1d"] = result["volume"].diff()
            result["volume_change_pct_1d"] = result["volume"].pct_change()

        return result

    def add_moving_averages(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add moving average factors."""
        result = df.copy()

        # Simple Moving Averages
        for period in [5, 10, 20, 50, 100, 200]:
            result[f"sma_{period}"] = result["close"].rolling(period).mean()

        # Exponential Moving Averages
        for period in [5, 10, 20, 50, 100]:
            result[f"ema_{period}"] = result["close"].ewm(span=period).mean()

        # MACD (simplified version)
        ema_12 = result["close"].ewm(span=12).mean()
        ema_26 = result["close"].ewm(span=26).mean()
        result["macd"] = ema_12 - ema_26
        result["macd_signal"] = result["macd"].ewm(span=9).mean()
        result["macd_histogram"] = result["macd"] - result["macd_signal"]

        # Price relative to moving averages
        result["price_to_sma_20"] = result["close"] / result["sma_20"]
        result["price_to_sma_50"] = result["close"] / result["sma_50"]
        result["price_to_ema_20"] = result["close"] / result["ema_20"]

        # Moving average crossovers
        result["sma_5_20_cross"] = np.where(result["sma_5"] > result["sma_20"], 1, 0)
        result["sma_20_50_cross"] = np.where(result["sma_20"] > result["sma_50"], 1, 0)

        return result

    def add_momentum_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add momentum indicators."""
        result = df.copy()

        # Rate of Change
        for period in [5, 10, 20]:
            result[f"roc_{period}"] = result["close"].pct_change(period)

        # Momentum
        for period in [5, 10, 20]:
            result[f"momentum_{period}"] = result["close"] - result["close"].shift(
                period
            )

        # Price changes
        result["price_change_1d"] = result["close"].pct_change(1)
        result["price_change_5d"] = result["close"].pct_change(5)
        result["price_change_20d"] = result["close"].pct_change(20)

        # Cumulative returns
        result["cumulative_return_20d"] = (1 + result["price_change_1d"]).rolling(
            20
        ).apply(np.prod) - 1

        # RSI (Relative Strength Index)
        delta = result["close"].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        result["rsi_14"] = 100 - (100 / (1 + rs))

        # Stochastic Oscillator
        low_14 = result["low"].rolling(14).min()
        high_14 = result["high"].rolling(14).max()
        result["stoch_k"] = 100 * (result["close"] - low_14) / (high_14 - low_14)
        result["stoch_d"] = result["stoch_k"].rolling(3).mean()

        # Williams %R
        result["williams_r"] = -100 * (high_14 - result["close"]) / (high_14 - low_14)

        # Commodity Channel Index (CCI)
        typical_price = (result["high"] + result["low"] + result["close"]) / 3
        sma_tp = typical_price.rolling(20).mean()
        mad = typical_price.rolling(20).apply(lambda x: np.mean(np.abs(x - x.mean())))
        result["cci_20"] = (typical_price - sma_tp) / (0.015 * mad)

        # Money Flow Index (MFI)
        if "volume" in result.columns:
            typical_price = (result["high"] + result["low"] + result["close"]) / 3
            money_flow = typical_price * result["volume"]
            positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0)
            negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0)

            positive_flow_sum = positive_flow.rolling(14).sum()
            negative_flow_sum = negative_flow.rolling(14).sum()

            money_ratio = positive_flow_sum / negative_flow_sum
            result["mfi_14"] = 100 - (100 / (1 + money_ratio))

        # Ultimate Oscillator
        if all(col in result.columns for col in ["high", "low", "close"]):
            bp = result["close"] - np.minimum(result["low"], result["close"].shift(1))
            tr = np.maximum(result["high"], result["close"].shift(1)) - np.minimum(
                result["low"], result["close"].shift(1)
            )

            avg7 = bp.rolling(7).sum() / tr.rolling(7).sum()
            avg14 = bp.rolling(14).sum() / tr.rolling(14).sum()
            avg28 = bp.rolling(28).sum() / tr.rolling(28).sum()

            result["ultimate_osc"] = 100 * (4 * avg7 + 2 * avg14 + avg28) / 7

        return result

    def add_volatility_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volatility indicators."""
        result = df.copy()

        # Calculate price change first
        result["price_change_1d"] = result["close"].pct_change(1)

        # Bollinger Bands
        sma_20 = result["close"].rolling(20).mean()
        std_20 = result["close"].rolling(20).std()
        result["bb_upper"] = sma_20 + (std_20 * 2)
        result["bb_middle"] = sma_20
        result["bb_lower"] = sma_20 - (std_20 * 2)
        result["bb_width"] = (result["bb_upper"] - result["bb_lower"]) / result[
            "bb_middle"
        ]
        result["bb_position"] = (result["close"] - result["bb_lower"]) / (
            result["bb_upper"] - result["bb_lower"]
        )

        # Bollinger Band %B
        result["bb_percent_b"] = (result["close"] - result["bb_lower"]) / (
            result["bb_upper"] - result["bb_lower"]
        )

        # Average True Range
        high_low = result["high"] - result["low"]
        high_close = np.abs(result["high"] - result["close"].shift())
        low_close = np.abs(result["low"] - result["close"].shift())
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        result["atr_14"] = true_range.rolling(14).mean()
        result["atr_20"] = true_range.rolling(20).mean()

        # Normalized ATR
        result["atr_pct_14"] = result["atr_14"] / result["close"]
        result["atr_pct_20"] = result["atr_20"] / result["close"]

        # Volatility (rolling standard deviation)
        result["volatility_20"] = result["price_change_1d"].rolling(20).std()
        result["volatility_50"] = result["price_change_1d"].rolling(50).std()

        # Annualized volatility
        result["volatility_20_annualized"] = result["volatility_20"] * np.sqrt(252)
        result["volatility_50_annualized"] = result["volatility_50"] * np.sqrt(252)

        # High-Low spread
        result["hl_spread"] = (result["high"] - result["low"]) / result["close"]
        result["hl_spread_ma"] = result["hl_spread"].rolling(20).mean()

        # Keltner Channels
        ema_20 = result["close"].ewm(span=20).mean()
        result["kc_upper"] = ema_20 + (2 * result["atr_20"])
        result["kc_middle"] = ema_20
        result["kc_lower"] = ema_20 - (2 * result["atr_20"])
        result["kc_position"] = (result["close"] - result["kc_lower"]) / (
            result["kc_upper"] - result["kc_lower"]
        )

        # Donchian Channels
        result["dc_upper"] = result["high"].rolling(20).max()
        result["dc_lower"] = result["low"].rolling(20).min()
        result["dc_middle"] = (result["dc_upper"] + result["dc_lower"]) / 2
        result["dc_position"] = (result["close"] - result["dc_lower"]) / (
            result["dc_upper"] - result["dc_lower"]
        )

        # Price Distance from Moving Average
        result["price_distance_sma20"] = (
            result["close"] - result["close"].rolling(20).mean()
        ) / result["close"].rolling(20).mean()
        result["price_distance_ema20"] = (
            result["close"] - result["close"].ewm(span=20).mean()
        ) / result["close"].ewm(span=20).mean()

        return result

    def add_volume_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volume-based indicators."""
        result = df.copy()

        # Volume moving averages
        result["volume_sma_20"] = result["volume"].rolling(20).mean()
        result["volume_sma_50"] = result["volume"].rolling(50).mean()
        result["volume_ema_20"] = result["volume"].ewm(span=20).mean()

        # Volume ratio
        result["volume_ratio"] = result["volume"] / result["volume_sma_20"]
        result["volume_ratio_50"] = result["volume"] / result["volume_sma_50"]

        # On Balance Volume
        result["obv"] = (np.sign(result["close"].diff()) * result["volume"]).cumsum()

        # Volume Price Trend
        result["vpt"] = (
            (result["close"] - result["close"].shift(1))
            / result["close"].shift(1)
            * result["volume"]
        ).cumsum()

        # Volume Weighted Average Price
        result["vwap"] = (result["close"] * result["volume"]).rolling(
            20
        ).sum() / result["volume"].rolling(20).sum()

        # Accumulation/Distribution Line
        if all(col in result.columns for col in ["high", "low", "close", "volume"]):
            clv = (
                (result["close"] - result["low"]) - (result["high"] - result["close"])
            ) / (result["high"] - result["low"])
            clv = clv.fillna(0)  # Handle division by zero
            result["ad_line"] = (clv * result["volume"]).cumsum()

        # Chaikin Money Flow
        if all(col in result.columns for col in ["high", "low", "close", "volume"]):
            clv = (
                (result["close"] - result["low"]) - (result["high"] - result["close"])
            ) / (result["high"] - result["low"])
            clv = clv.fillna(0)
            result["cmf_20"] = (clv * result["volume"]).rolling(20).sum() / result[
                "volume"
            ].rolling(20).sum()

        # Force Index
        result["force_index"] = result["volume"] * (
            result["close"] - result["close"].shift(1)
        )
        result["force_index_13"] = result["force_index"].ewm(span=13).mean()

        # Ease of Movement
        if all(col in result.columns for col in ["high", "low", "volume"]):
            distance_moved = (result["high"] + result["low"]) / 2 - (
                result["high"].shift(1) + result["low"].shift(1)
            ) / 2
            box_height = result["volume"] / (result["high"] - result["low"])
            result["eom"] = distance_moved / box_height
            result["eom_14"] = result["eom"].rolling(14).mean()

        # Volume Oscillator
        result["volume_osc"] = (
            (result["volume_sma_20"] - result["volume_sma_50"])
            / result["volume_sma_50"]
        ) * 100

        # Price Volume Trend
        result["pvt"] = (
            (result["close"] - result["close"].shift(1))
            / result["close"].shift(1)
            * result["volume"]
        ).cumsum()

        # Negative Volume Index
        nvi = pd.Series(index=result.index, dtype=float)
        nvi.iloc[0] = 1000
        for i in range(1, len(result)):
            if result["volume"].iloc[i] < result["volume"].iloc[i - 1]:
                nvi.iloc[i] = nvi.iloc[i - 1] * (
                    1 + result["close"].pct_change().iloc[i]
                )
            else:
                nvi.iloc[i] = nvi.iloc[i - 1]
        result["nvi"] = nvi

        # Positive Volume Index
        pvi = pd.Series(index=result.index, dtype=float)
        pvi.iloc[0] = 1000
        for i in range(1, len(result)):
            if result["volume"].iloc[i] > result["volume"].iloc[i - 1]:
                pvi.iloc[i] = pvi.iloc[i - 1] * (
                    1 + result["close"].pct_change().iloc[i]
                )
            else:
                pvi.iloc[i] = pvi.iloc[i - 1]
        result["pvi"] = pvi

        return result

    def add_trend_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add trend-following indicators."""
        result = df.copy()

        # Parabolic SAR (simplified)
        if all(col in result.columns for col in ["high", "low", "close"]):
            af = 0.02  # Acceleration factor
            max_af = 0.2

            sar = pd.Series(index=result.index, dtype=float)
            ep = pd.Series(index=result.index, dtype=float)  # Extreme point
            af_series = pd.Series(index=result.index, dtype=float)

            # Initialize
            sar.iloc[0] = result["low"].iloc[0]
            ep.iloc[0] = result["high"].iloc[0]
            af_series.iloc[0] = af

            for i in range(1, len(result)):
                if i == 1:
                    sar.iloc[i] = sar.iloc[i - 1] + af_series.iloc[i - 1] * (
                        ep.iloc[i - 1] - sar.iloc[i - 1]
                    )
                else:
                    sar.iloc[i] = sar.iloc[i - 1] + af_series.iloc[i - 1] * (
                        ep.iloc[i - 1] - sar.iloc[i - 1]
                    )

                # Simplified logic
                if result["close"].iloc[i] > sar.iloc[i]:
                    ep.iloc[i] = max(ep.iloc[i - 1], result["high"].iloc[i])
                    af_series.iloc[i] = min(af_series.iloc[i - 1] + af, max_af)
                else:
                    ep.iloc[i] = min(ep.iloc[i - 1], result["low"].iloc[i])
                    af_series.iloc[i] = af

            result["sar"] = sar

        # Average Directional Index (ADX)
        if all(col in result.columns for col in ["high", "low", "close"]):
            # True Range
            tr1 = result["high"] - result["low"]
            tr2 = np.abs(result["high"] - result["close"].shift(1))
            tr3 = np.abs(result["low"] - result["close"].shift(1))
            tr = np.maximum(tr1, np.maximum(tr2, tr3))

            # Directional Movement
            dm_plus = np.where(
                (result["high"] - result["high"].shift(1))
                > (result["low"].shift(1) - result["low"]),
                np.maximum(result["high"] - result["high"].shift(1), 0),
                0,
            )
            dm_minus = np.where(
                (result["low"].shift(1) - result["low"])
                > (result["high"] - result["high"].shift(1)),
                np.maximum(result["low"].shift(1) - result["low"], 0),
                0,
            )

            # Smoothed values
            tr_smooth = pd.Series(tr).rolling(14).mean()
            dm_plus_smooth = pd.Series(dm_plus).rolling(14).mean()
            dm_minus_smooth = pd.Series(dm_minus).rolling(14).mean()

            # Directional Indicators
            di_plus = 100 * dm_plus_smooth / tr_smooth
            di_minus = 100 * dm_minus_smooth / tr_smooth

            # ADX
            dx = 100 * np.abs(di_plus - di_minus) / (di_plus + di_minus)
            result["adx"] = dx.rolling(14).mean()
            result["di_plus"] = di_plus
            result["di_minus"] = di_minus

        # Aroon Indicator
        if all(col in result.columns for col in ["high", "low"]):
            period = 25
            aroon_up = pd.Series(index=result.index, dtype=float)
            aroon_down = pd.Series(index=result.index, dtype=float)

            for i in range(period, len(result)):
                high_period = result["high"].iloc[i - period : i + 1]
                low_period = result["low"].iloc[i - period : i + 1]

                days_since_high = period - high_period.argmax()
                days_since_low = period - low_period.argmin()

                aroon_up.iloc[i] = ((period - days_since_high) / period) * 100
                aroon_down.iloc[i] = ((period - days_since_low) / period) * 100

            result["aroon_up"] = aroon_up
            result["aroon_down"] = aroon_down
            result["aroon_osc"] = aroon_up - aroon_down

        # Ichimoku Cloud components
        if all(col in result.columns for col in ["high", "low", "close"]):
            # Tenkan-sen (Conversion Line)
            tenkan_high = result["high"].rolling(9).max()
            tenkan_low = result["low"].rolling(9).min()
            result["tenkan_sen"] = (tenkan_high + tenkan_low) / 2

            # Kijun-sen (Base Line)
            kijun_high = result["high"].rolling(26).max()
            kijun_low = result["low"].rolling(26).min()
            result["kijun_sen"] = (kijun_high + kijun_low) / 2

            # Senkou Span A (Leading Span A)
            result["senkou_span_a"] = (
                (result["tenkan_sen"] + result["kijun_sen"]) / 2
            ).shift(26)

            # Senkou Span B (Leading Span B)
            senkou_high = result["high"].rolling(52).max()
            senkou_low = result["low"].rolling(52).min()
            result["senkou_span_b"] = ((senkou_high + senkou_low) / 2).shift(26)

            # Chikou Span (Lagging Span)
            result["chikou_span"] = result["close"].shift(-26)

        return result

    def add_pattern_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add pattern recognition indicators."""
        result = df.copy()

        # Doji pattern (simplified)
        body_size = np.abs(result["close"] - result["open"])
        candle_range = result["high"] - result["low"]
        result["doji"] = np.where(body_size / candle_range < 0.1, 1, 0)

        # Hammer pattern (simplified)
        lower_shadow = np.where(
            result["close"] > result["open"],
            result["open"] - result["low"],
            result["close"] - result["low"],
        )
        upper_shadow = np.where(
            result["close"] > result["open"],
            result["high"] - result["close"],
            result["high"] - result["open"],
        )

        result["hammer"] = np.where(
            (lower_shadow > 2 * body_size) & (upper_shadow < body_size), 1, 0
        )

        # Shooting star pattern (simplified)
        result["shooting_star"] = np.where(
            (upper_shadow > 2 * body_size) & (lower_shadow < body_size), 1, 0
        )

        # Engulfing patterns
        bullish_engulfing = (
            (result["close"] > result["open"])
            & (result["close"].shift(1) < result["open"].shift(1))
            & (result["open"] < result["close"].shift(1))
            & (result["close"] > result["open"].shift(1))
        )

        bearish_engulfing = (
            (result["close"] < result["open"])
            & (result["close"].shift(1) > result["open"].shift(1))
            & (result["open"] > result["close"].shift(1))
            & (result["close"] < result["open"].shift(1))
        )

        result["bullish_engulfing"] = bullish_engulfing.astype(int)
        result["bearish_engulfing"] = bearish_engulfing.astype(int)

        # Gap analysis
        result["gap_up"] = np.where(result["low"] > result["high"].shift(1), 1, 0)
        result["gap_down"] = np.where(result["high"] < result["low"].shift(1), 1, 0)

        # Inside/Outside bars
        result["inside_bar"] = np.where(
            (result["high"] < result["high"].shift(1))
            & (result["low"] > result["low"].shift(1)),
            1,
            0,
        )
        result["outside_bar"] = np.where(
            (result["high"] > result["high"].shift(1))
            & (result["low"] < result["low"].shift(1)),
            1,
            0,
        )

        # Price action patterns
        result["higher_high"] = np.where(result["high"] > result["high"].shift(1), 1, 0)
        result["lower_low"] = np.where(result["low"] < result["low"].shift(1), 1, 0)
        result["higher_low"] = np.where(
            (result["low"] > result["low"].shift(1))
            & (result["close"] < result["close"].shift(1)),
            1,
            0,
        )
        result["lower_high"] = np.where(
            (result["high"] < result["high"].shift(1))
            & (result["close"] > result["close"].shift(1)),
            1,
            0,
        )

        return result

    def get_factor_names(self) -> Dict[str, List[str]]:
        """
        Get all available factor names organized by category.

        Returns:
            Dictionary of factor categories and their factor names
        """
        return {
            "basic": [
                "price_change_1d",
                "price_change_pct_1d",
                "high_low_ratio",
                "open_close_ratio",
                "high_close_ratio",
                "low_close_ratio",
                "volume_change_1d",
                "volume_change_pct_1d",
            ],
            "moving_averages": [
                "sma_5",
                "sma_10",
                "sma_20",
                "sma_50",
                "sma_100",
                "sma_200",
                "ema_5",
                "ema_10",
                "ema_20",
                "ema_50",
                "ema_100",
                "macd",
                "macd_signal",
                "macd_histogram",
                "price_to_sma_20",
                "price_to_sma_50",
                "price_to_ema_20",
                "sma_5_20_cross",
                "sma_20_50_cross",
            ],
            "momentum": [
                "roc_5",
                "roc_10",
                "roc_20",
                "momentum_5",
                "momentum_10",
                "momentum_20",
                "price_change_1d",
                "price_change_5d",
                "price_change_20d",
                "cumulative_return_20d",
                "rsi_14",
                "stoch_k",
                "stoch_d",
                "williams_r",
                "cci_20",
                "mfi_14",
                "ultimate_osc",
            ],
            "volatility": [
                "bb_upper",
                "bb_middle",
                "bb_lower",
                "bb_width",
                "bb_position",
                "bb_percent_b",
                "atr_14",
                "atr_20",
                "atr_pct_14",
                "atr_pct_20",
                "volatility_20",
                "volatility_50",
                "volatility_20_annualized",
                "volatility_50_annualized",
                "hl_spread",
                "hl_spread_ma",
                "kc_upper",
                "kc_middle",
                "kc_lower",
                "kc_position",
                "dc_upper",
                "dc_lower",
                "dc_middle",
                "dc_position",
                "price_distance_sma20",
                "price_distance_ema20",
            ],
            "volume": [
                "volume_sma_20",
                "volume_sma_50",
                "volume_ema_20",
                "volume_ratio",
                "volume_ratio_50",
                "obv",
                "vpt",
                "vwap",
                "ad_line",
                "cmf_20",
                "force_index",
                "force_index_13",
                "eom",
                "eom_14",
                "volume_osc",
                "pvt",
                "nvi",
                "pvi",
            ],
            "trend": [
                "sar",
                "adx",
                "di_plus",
                "di_minus",
                "aroon_up",
                "aroon_down",
                "aroon_osc",
                "tenkan_sen",
                "kijun_sen",
                "senkou_span_a",
                "senkou_span_b",
                "chikou_span",
            ],
            "patterns": [
                "doji",
                "hammer",
                "shooting_star",
                "bullish_engulfing",
                "bearish_engulfing",
                "gap_up",
                "gap_down",
                "inside_bar",
                "outside_bar",
                "higher_high",
                "lower_low",
                "higher_low",
                "lower_high",
            ],
        }
