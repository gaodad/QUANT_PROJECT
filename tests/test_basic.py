"""
Basic functionality tests for the quantitative trading framework.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Import modules to test
from config.settings_simple import get_settings
from common.factors.technical_factors import TechnicalFactors


class TestSettings:
    """Test configuration settings."""

    def test_settings_initialization(self):
        """Test that settings can be initialized."""
        settings = get_settings()
        assert settings is not None
        assert hasattr(settings, "database")
        assert hasattr(settings, "binance")
        assert hasattr(settings, "trading")

    def test_database_settings(self):
        """Test database settings."""
        settings = get_settings()
        assert settings.database.clickhouse_host is not None
        assert settings.database.clickhouse_port > 0
        assert settings.database.clickhouse_database is not None


class TestTechnicalFactors:
    """Test technical factors calculation."""

    def setup_method(self):
        """Setup test data."""
        self.technical_factors = TechnicalFactors()

        # Create sample OHLCV data
        dates = pd.date_range(start="2023-01-01", end="2023-12-31", freq="D")
        np.random.seed(42)

        # Generate realistic price data
        initial_price = 100
        returns = np.random.normal(0.001, 0.02, len(dates))
        prices = [initial_price]

        for ret in returns[1:]:
            prices.append(prices[-1] * (1 + ret))

        self.sample_data = pd.DataFrame(
            {
                "timestamp": dates,
                "open": prices,
                "high": [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
                "low": [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
                "close": prices,
                "volume": np.random.randint(1000, 10000, len(dates)),
            }
        )

        # Ensure high >= close >= low and high >= open >= low
        for i in range(len(self.sample_data)):
            row = self.sample_data.iloc[i]
            high = max(row["open"], row["close"], row["high"])
            low = min(row["open"], row["close"], row["low"])
            self.sample_data.at[i, "high"] = high
            self.sample_data.at[i, "low"] = low

    def test_moving_averages(self):
        """Test moving average calculation."""
        result = self.technical_factors.add_moving_averages(self.sample_data)

        # Check that moving averages are calculated
        assert "sma_20" in result.columns
        assert "ema_20" in result.columns
        assert "macd" in result.columns

        # Check that values are reasonable
        assert not result["sma_20"].isna().all()
        assert not result["ema_20"].isna().all()

    def test_momentum_indicators(self):
        """Test momentum indicators calculation."""
        result = self.technical_factors.add_momentum_indicators(self.sample_data)

        # Check that momentum indicators are calculated
        assert "roc_20" in result.columns
        assert "momentum_20" in result.columns
        assert "price_change_1d" in result.columns
        assert "rsi_14" in result.columns

        # Check that values are reasonable
        assert not result["price_change_1d"].isna().all()

    def test_volatility_indicators(self):
        """Test volatility indicators calculation."""
        result = self.technical_factors.add_volatility_indicators(self.sample_data)

        # Check that volatility indicators are calculated
        assert "bb_upper" in result.columns
        assert "bb_lower" in result.columns
        assert "atr_14" in result.columns

        # Check that Bollinger Bands make sense
        valid_rows = ~(result["bb_upper"].isna() | result["bb_lower"].isna())
        if valid_rows.any():
            assert (
                result.loc[valid_rows, "bb_upper"] >= result.loc[valid_rows, "bb_lower"]
            ).all()

    def test_volume_indicators(self):
        """Test volume indicators calculation."""
        result = self.technical_factors.add_volume_indicators(self.sample_data)

        # Check that volume indicators are calculated
        assert "volume_sma_20" in result.columns
        assert "obv" in result.columns
        assert "vwap" in result.columns

    def test_calculate_all_factors(self):
        """Test calculation of all factors."""
        result = self.technical_factors.calculate_all_factors(self.sample_data)

        # Check that result has more columns than input
        assert len(result.columns) > len(self.sample_data.columns)

        # Check that original columns are preserved
        for col in self.sample_data.columns:
            assert col in result.columns

        # Check that some key factors are present
        key_factors = ["sma_20", "rsi_14", "bb_upper", "volume_sma_20"]
        for factor in key_factors:
            assert factor in result.columns

    def test_get_factor_names(self):
        """Test getting factor names."""
        factor_names = self.technical_factors.get_factor_names()

        assert isinstance(factor_names, dict)
        assert "moving_averages" in factor_names
        assert "momentum" in factor_names
        assert "volatility" in factor_names

        # Check that factor names are lists of strings
        for category, names in factor_names.items():
            assert isinstance(names, list)
            assert all(isinstance(name, str) for name in names)


if __name__ == "__main__":
    pytest.main([__file__])
