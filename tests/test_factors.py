"""
Unit tests for factor calculation and analysis.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from common.factors.technical_factors import TechnicalFactors
from common.factor_analysis.factor_analyzer import FactorAnalyzer, get_analyzer


class TestTechnicalFactors:
    """Test cases for TechnicalFactors."""

    def setup_method(self):
        """Set up test fixtures."""
        self.technical_factors = TechnicalFactors()

        # Create sample OHLCV data
        dates = pd.date_range("2023-01-01", periods=100, freq="D")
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

        # Ensure OHLC relationships are correct
        for i in range(len(self.sample_data)):
            row = self.sample_data.iloc[i]
            high = max(row["open"], row["close"], row["high"])
            low = min(row["open"], row["close"], row["low"])
            self.sample_data.at[i, "high"] = high
            self.sample_data.at[i, "low"] = low

    def test_initialization(self):
        """Test TechnicalFactors initialization."""
        assert self.technical_factors is not None
        assert hasattr(self.technical_factors, "calculate_all_factors")

    def test_add_basic_features(self):
        """Test basic feature calculation."""
        result = self.technical_factors.add_basic_features(self.sample_data)

        # Check that new columns are added
        assert "price_change_1d" in result.columns
        assert "price_change_pct_1d" in result.columns
        assert "high_low_ratio" in result.columns
        assert "open_close_ratio" in result.columns

        # Check data types and ranges
        assert result["price_change_pct_1d"].dtype == float
        assert not result["high_low_ratio"].isnull().all()

    def test_add_moving_averages(self):
        """Test moving average calculation."""
        result = self.technical_factors.add_moving_averages(self.sample_data)

        # Check that moving average columns are added
        expected_columns = [
            "sma_5",
            "sma_10",
            "sma_20",
            "sma_50",
            "ema_5",
            "ema_10",
            "macd",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check that values are reasonable
        assert result["sma_20"].iloc[-1] > 0
        assert not result["ema_5"].isnull().all()

    def test_add_momentum_indicators(self):
        """Test momentum indicator calculation."""
        result = self.technical_factors.add_momentum_indicators(self.sample_data)

        # Check that momentum columns are added
        expected_columns = [
            "roc_5",
            "roc_10",
            "momentum_5",
            "momentum_10",
            "rsi_14",
            "stoch_k",
            "stoch_d",
            "williams_r",
            "cci_20",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check RSI is in valid range
        rsi_values = result["rsi_14"].dropna()
        if len(rsi_values) > 0:
            assert rsi_values.min() >= 0
            assert rsi_values.max() <= 100

    def test_add_volatility_indicators(self):
        """Test volatility indicator calculation."""
        result = self.technical_factors.add_volatility_indicators(self.sample_data)

        # Check that volatility columns are added
        expected_columns = [
            "bb_upper",
            "bb_middle",
            "bb_lower",
            "bb_width",
            "bb_position",
            "atr_14",
            "atr_20",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check Bollinger Band relationships
        bb_data = result[["bb_upper", "bb_middle", "bb_lower"]].dropna()
        if len(bb_data) > 0:
            assert (bb_data["bb_upper"] >= bb_data["bb_middle"]).all()
            assert (bb_data["bb_middle"] >= bb_data["bb_lower"]).all()

    def test_add_volume_indicators(self):
        """Test volume indicator calculation."""
        result = self.technical_factors.add_volume_indicators(self.sample_data)

        # Check that volume columns are added
        expected_columns = [
            "obv",
            "vpt",
            "vwap",
            "volume_sma_20",
            "cmf_20",
            "force_index",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check that volume indicators are calculated
        assert not result["obv"].isnull().all()
        assert not result["vwap"].isnull().all()

    def test_add_trend_indicators(self):
        """Test trend indicator calculation."""
        result = self.technical_factors.add_trend_indicators(self.sample_data)

        # Check that trend columns are added
        expected_columns = [
            "adx",
            "sar",
            "aroon_up",
            "aroon_down",
            "aroon_osc",
            "tenkan_sen",
            "kijun_sen",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check ADX is in valid range
        adx_values = result["adx"].dropna()
        if len(adx_values) > 0:
            assert adx_values.min() >= 0

    def test_add_pattern_indicators(self):
        """Test pattern indicator calculation."""
        result = self.technical_factors.add_pattern_indicators(self.sample_data)

        # Check that pattern columns are added
        expected_columns = [
            "doji",
            "hammer",
            "shooting_star",
            "bullish_engulfing",
            "bearish_engulfing",
        ]
        for col in expected_columns:
            assert col in result.columns

        # Check pattern values are binary
        for col in expected_columns:
            pattern_values = result[col].dropna()
            if len(pattern_values) > 0:
                assert pattern_values.isin([0, 1]).all()

    def test_calculate_all_factors(self):
        """Test calculation of all factors."""
        result = self.technical_factors.calculate_all_factors(self.sample_data)

        # Check that result has more columns than input
        assert len(result.columns) > len(self.sample_data.columns)

        # Check that original columns are preserved
        for col in self.sample_data.columns:
            assert col in result.columns

        # Check that some key factors are present
        key_factors = ["sma_20", "rsi_14", "bb_upper", "macd", "obv"]
        for factor in key_factors:
            assert factor in result.columns

    def test_get_factor_names(self):
        """Test getting factor names."""
        factor_names = self.technical_factors.get_factor_names()

        assert isinstance(factor_names, dict)
        assert len(factor_names) > 0
        assert "moving_averages" in factor_names
        assert "momentum" in factor_names
        assert "volatility" in factor_names
        assert "volume" in factor_names
        assert "trend" in factor_names
        assert "patterns" in factor_names

        # Check specific factors exist
        assert "sma_20" in factor_names["moving_averages"]
        assert "rsi_14" in factor_names["momentum"]

    def test_empty_dataframe(self):
        """Test handling of empty DataFrame."""
        empty_df = pd.DataFrame()
        result = self.technical_factors.calculate_all_factors(empty_df)
        assert result.empty

    def test_insufficient_data(self):
        """Test handling of insufficient data."""
        small_df = self.sample_data.head(5)  # Only 5 rows
        result = self.technical_factors.calculate_all_factors(small_df)

        # Should not raise an exception
        assert len(result) == len(small_df)

        # Some factors may be NaN due to insufficient data
        assert result["sma_20"].isnull().sum() > 0


class TestFactorAnalyzer:
    """Test cases for FactorAnalyzer."""

    def setup_method(self):
        """Set up test fixtures."""
        self.analyzer = FactorAnalyzer()

        # Create sample factor data
        dates = pd.date_range("2023-01-01", periods=50, freq="D")
        np.random.seed(42)

        self.factor_data = pd.DataFrame(
            {
                "timestamp": dates,
                "symbol": ["BTC/USDT"] * len(dates),
                "sma_20": np.random.normal(50000, 1000, len(dates)),
                "rsi_14": np.random.uniform(20, 80, len(dates)),
                "bb_position": np.random.uniform(0, 1, len(dates)),
                "volume_sma_ratio": np.random.uniform(0.5, 2.0, len(dates)),
            }
        )

        # Create sample price data
        prices = np.random.normal(50000, 1000, len(dates))
        self.price_data = pd.DataFrame({"timestamp": dates, "close": prices})

    def test_initialization(self):
        """Test FactorAnalyzer initialization."""
        assert self.analyzer is not None
        assert hasattr(self.analyzer, "calculate_factor_returns")

    def test_calculate_factor_returns(self):
        """Test factor returns calculation."""
        result = self.analyzer.calculate_factor_returns(
            self.factor_data, self.price_data, forward_periods=1
        )

        # Check that forward_return column is added
        assert "forward_return" in result.columns

        # Check that result has fewer rows due to forward looking
        assert len(result) <= len(self.factor_data)

    def test_factor_ic_analysis(self):
        """Test Information Coefficient analysis."""
        # Add forward returns to factor data
        factor_returns = self.analyzer.calculate_factor_returns(
            self.factor_data, self.price_data, forward_periods=1
        )

        ic_results = self.analyzer.factor_ic_analysis(factor_returns)

        # Check that IC results are returned for each factor
        factor_columns = ["sma_20", "rsi_14", "bb_position", "volume_sma_ratio"]
        for factor in factor_columns:
            assert factor in ic_results
            assert "ic" in ic_results[factor]
            assert "p_value" in ic_results[factor]
            assert "abs_ic" in ic_results[factor]
            assert "significant" in ic_results[factor]

    def test_factor_turnover_analysis(self):
        """Test factor turnover analysis."""
        turnover_results = self.analyzer.factor_turnover_analysis(self.factor_data)

        # Check that turnover results are returned for each factor
        factor_columns = ["sma_20", "rsi_14", "bb_position", "volume_sma_ratio"]
        for factor in factor_columns:
            assert factor in turnover_results
            assert isinstance(turnover_results[factor], float)
            assert 0 <= turnover_results[factor] <= 1

    def test_factor_pca_analysis(self):
        """Test PCA analysis."""
        pca_results = self.analyzer.factor_pca_analysis(self.factor_data)

        # Check that PCA results contain expected keys
        expected_keys = [
            "explained_variance_ratio",
            "cumulative_variance_ratio",
            "components",
            "feature_names",
            "loadings",
        ]
        for key in expected_keys:
            assert key in pca_results

        # Check dimensions
        assert len(pca_results["explained_variance_ratio"]) > 0
        assert len(pca_results["feature_names"]) == 4  # 4 factor columns

    def test_factor_clustering(self):
        """Test factor clustering."""
        clustering_results = self.analyzer.factor_clustering(
            self.factor_data, n_clusters=2
        )

        # Check that clustering results contain expected keys
        expected_keys = ["cluster_labels", "factor_clusters", "cluster_centers"]
        for key in expected_keys:
            assert key in clustering_results

        # Check that all factors are assigned to clusters
        factor_columns = ["sma_20", "rsi_14", "bb_position", "volume_sma_ratio"]
        for factor in factor_columns:
            assert factor in clustering_results["factor_clusters"]

    def test_generate_factor_report(self):
        """Test comprehensive factor report generation."""
        report = self.analyzer.generate_factor_report(
            self.factor_data, self.price_data, forward_periods=1
        )

        # Check that report contains all expected sections
        expected_sections = [
            "summary_statistics",
            "ic_analysis",
            "turnover_analysis",
            "pca_analysis",
            "clustering_analysis",
            "data_info",
        ]
        for section in expected_sections:
            assert section in report

        # Check data info
        assert "total_observations" in report["data_info"]
        assert "total_factors" in report["data_info"]
        assert "date_range" in report["data_info"]

    def test_get_analyzer_singleton(self):
        """Test that get_analyzer returns singleton instance."""
        analyzer1 = get_analyzer()
        analyzer2 = get_analyzer()
        assert analyzer1 is analyzer2


class TestFactorIntegration:
    """Integration tests for factor calculation and analysis."""

    def test_end_to_end_factor_workflow(self):
        """Test complete factor workflow from calculation to analysis."""
        # Create sample data
        dates = pd.date_range("2023-01-01", periods=100, freq="D")
        np.random.seed(42)

        prices = [100]
        for _ in range(99):
            prices.append(prices[-1] * (1 + np.random.normal(0, 0.02)))

        sample_data = pd.DataFrame(
            {
                "timestamp": dates,
                "open": prices,
                "high": [p * 1.02 for p in prices],
                "low": [p * 0.98 for p in prices],
                "close": prices,
                "volume": np.random.randint(1000, 10000, len(dates)),
            }
        )

        # Calculate factors
        tech_factors = TechnicalFactors()
        factor_data = tech_factors.calculate_all_factors(sample_data)

        # Analyze factors
        analyzer = FactorAnalyzer()
        report = analyzer.generate_factor_report(
            factor_data, sample_data, forward_periods=1
        )

        # Verify end-to-end workflow
        assert len(factor_data.columns) > len(sample_data.columns)
        assert "ic_analysis" in report
        assert "summary_statistics" in report
        assert report["data_info"]["total_factors"] > 0


if __name__ == "__main__":
    pytest.main([__file__])
