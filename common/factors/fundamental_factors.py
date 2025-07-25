"""
Fundamental factors for stock analysis.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime

from config.logging import get_logger

logger = get_logger(__name__)


class FundamentalFactors:
    """Fundamental factors calculation for stocks."""

    def __init__(self):
        """Initialize fundamental factors calculator."""
        logger.info("Initialized FundamentalFactors")

    def calculate_valuation_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate valuation factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with valuation factors
        """
        result = data.copy()

        # PE ratio (Price to Earnings)
        if "market_cap" in data.columns and "net_income" in data.columns:
            result["pe_ratio"] = data["market_cap"] / data["net_income"]

        # PB ratio (Price to Book)
        if "market_cap" in data.columns and "book_value" in data.columns:
            result["pb_ratio"] = data["market_cap"] / data["book_value"]

        # PS ratio (Price to Sales)
        if "market_cap" in data.columns and "revenue" in data.columns:
            result["ps_ratio"] = data["market_cap"] / data["revenue"]

        # EV/EBITDA
        if all(
            col in data.columns
            for col in ["market_cap", "total_debt", "cash", "ebitda"]
        ):
            enterprise_value = data["market_cap"] + data["total_debt"] - data["cash"]
            result["ev_ebitda"] = enterprise_value / data["ebitda"]

        # Dividend yield
        if "dividend_per_share" in data.columns and "price" in data.columns:
            result["dividend_yield"] = data["dividend_per_share"] / data["price"]

        logger.debug("Calculated valuation factors")
        return result

    def calculate_profitability_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate profitability factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with profitability factors
        """
        result = data.copy()

        # ROE (Return on Equity)
        if "net_income" in data.columns and "shareholders_equity" in data.columns:
            result["roe"] = data["net_income"] / data["shareholders_equity"]

        # ROA (Return on Assets)
        if "net_income" in data.columns and "total_assets" in data.columns:
            result["roa"] = data["net_income"] / data["total_assets"]

        # ROIC (Return on Invested Capital)
        if all(
            col in data.columns
            for col in ["net_income", "total_assets", "cash", "current_liabilities"]
        ):
            invested_capital = (
                data["total_assets"] - data["cash"] - data["current_liabilities"]
            )
            result["roic"] = data["net_income"] / invested_capital

        # Gross margin
        if "gross_profit" in data.columns and "revenue" in data.columns:
            result["gross_margin"] = data["gross_profit"] / data["revenue"]

        # Operating margin
        if "operating_income" in data.columns and "revenue" in data.columns:
            result["operating_margin"] = data["operating_income"] / data["revenue"]

        # Net margin
        if "net_income" in data.columns and "revenue" in data.columns:
            result["net_margin"] = data["net_income"] / data["revenue"]

        logger.debug("Calculated profitability factors")
        return result

    def calculate_growth_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate growth factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with growth factors
        """
        result = data.copy()

        # Revenue growth
        if "revenue" in data.columns:
            result["revenue_growth"] = data["revenue"].pct_change(
                periods=4
            )  # YoY growth
            result["revenue_growth_3y"] = data["revenue"].pct_change(
                periods=12
            )  # 3-year growth

        # Earnings growth
        if "net_income" in data.columns:
            result["earnings_growth"] = data["net_income"].pct_change(periods=4)
            result["earnings_growth_3y"] = data["net_income"].pct_change(periods=12)

        # Book value growth
        if "book_value" in data.columns:
            result["book_value_growth"] = data["book_value"].pct_change(periods=4)

        # Asset growth
        if "total_assets" in data.columns:
            result["asset_growth"] = data["total_assets"].pct_change(periods=4)

        logger.debug("Calculated growth factors")
        return result

    def calculate_leverage_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate leverage factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with leverage factors
        """
        result = data.copy()

        # Debt to equity ratio
        if "total_debt" in data.columns and "shareholders_equity" in data.columns:
            result["debt_to_equity"] = data["total_debt"] / data["shareholders_equity"]

        # Debt to assets ratio
        if "total_debt" in data.columns and "total_assets" in data.columns:
            result["debt_to_assets"] = data["total_debt"] / data["total_assets"]

        # Interest coverage ratio
        if "operating_income" in data.columns and "interest_expense" in data.columns:
            result["interest_coverage"] = (
                data["operating_income"] / data["interest_expense"]
            )

        # Current ratio
        if "current_assets" in data.columns and "current_liabilities" in data.columns:
            result["current_ratio"] = (
                data["current_assets"] / data["current_liabilities"]
            )

        # Quick ratio
        if all(
            col in data.columns
            for col in ["current_assets", "inventory", "current_liabilities"]
        ):
            result["quick_ratio"] = (data["current_assets"] - data["inventory"]) / data[
                "current_liabilities"
            ]

        logger.debug("Calculated leverage factors")
        return result

    def calculate_efficiency_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate efficiency factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with efficiency factors
        """
        result = data.copy()

        # Asset turnover
        if "revenue" in data.columns and "total_assets" in data.columns:
            result["asset_turnover"] = data["revenue"] / data["total_assets"]

        # Inventory turnover
        if "cost_of_goods_sold" in data.columns and "inventory" in data.columns:
            result["inventory_turnover"] = (
                data["cost_of_goods_sold"] / data["inventory"]
            )

        # Receivables turnover
        if "revenue" in data.columns and "accounts_receivable" in data.columns:
            result["receivables_turnover"] = (
                data["revenue"] / data["accounts_receivable"]
            )

        # Working capital turnover
        if all(
            col in data.columns
            for col in ["revenue", "current_assets", "current_liabilities"]
        ):
            working_capital = data["current_assets"] - data["current_liabilities"]
            result["working_capital_turnover"] = data["revenue"] / working_capital

        logger.debug("Calculated efficiency factors")
        return result

    def calculate_quality_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate quality factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with quality factors
        """
        result = data.copy()

        # Piotroski F-Score components
        if "net_income" in data.columns:
            result["positive_net_income"] = (data["net_income"] > 0).astype(int)

        if "operating_cash_flow" in data.columns:
            result["positive_operating_cf"] = (data["operating_cash_flow"] > 0).astype(
                int
            )

        if "roe" in result.columns:
            result["roe_improvement"] = (result["roe"].diff() > 0).astype(int)

        if "operating_cash_flow" in data.columns and "net_income" in data.columns:
            result["cf_vs_ni"] = (
                data["operating_cash_flow"] > data["net_income"]
            ).astype(int)

        # Altman Z-Score components
        if all(
            col in data.columns
            for col in [
                "working_capital",
                "total_assets",
                "retained_earnings",
                "ebit",
                "market_cap",
                "total_liabilities",
                "revenue",
            ]
        ):
            wc_ta = (data["current_assets"] - data["current_liabilities"]) / data[
                "total_assets"
            ]
            re_ta = data["retained_earnings"] / data["total_assets"]
            ebit_ta = data["ebit"] / data["total_assets"]
            me_tl = data["market_cap"] / data["total_liabilities"]
            sales_ta = data["revenue"] / data["total_assets"]

            result["altman_z_score"] = (
                1.2 * wc_ta + 1.4 * re_ta + 3.3 * ebit_ta + 0.6 * me_tl + 1.0 * sales_ta
            )

        logger.debug("Calculated quality factors")
        return result

    def calculate_all_fundamental_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all fundamental factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with all fundamental factors
        """
        logger.info("Calculating all fundamental factors")

        result = data.copy()

        # Calculate all factor categories
        result = self.calculate_valuation_factors(result)
        result = self.calculate_profitability_factors(result)
        result = self.calculate_growth_factors(result)
        result = self.calculate_leverage_factors(result)
        result = self.calculate_efficiency_factors(result)
        result = self.calculate_quality_factors(result)
        result = self.calculate_momentum_factors(result)
        result = self.calculate_size_factors(result)

        logger.info(
            f"Calculated {len(result.columns) - len(data.columns)} fundamental factors"
        )
        return result

    def calculate_momentum_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate momentum factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with momentum factors
        """
        result = data.copy()

        # Price momentum
        if "price" in data.columns:
            result["price_momentum_1m"] = data["price"].pct_change(21)  # 1 month
            result["price_momentum_3m"] = data["price"].pct_change(63)  # 3 months
            result["price_momentum_6m"] = data["price"].pct_change(126)  # 6 months
            result["price_momentum_12m"] = data["price"].pct_change(252)  # 12 months

        # Earnings momentum
        if "eps" in data.columns:
            result["eps_momentum_1q"] = data["eps"].pct_change(1)
            result["eps_momentum_1y"] = data["eps"].pct_change(4)

        # Revenue momentum
        if "revenue" in data.columns:
            result["revenue_momentum_1q"] = data["revenue"].pct_change(1)
            result["revenue_momentum_1y"] = data["revenue"].pct_change(4)

        # Analyst revisions (mock data - would need actual analyst data)
        if "eps_estimate" in data.columns:
            result["eps_revision"] = data["eps_estimate"].pct_change(1)

        logger.debug("Calculated momentum factors")
        return result

    def calculate_size_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate size factors.

        Args:
            data: DataFrame with financial data

        Returns:
            DataFrame with size factors
        """
        result = data.copy()

        # Market cap based size
        if "market_cap" in data.columns:
            result["log_market_cap"] = np.log(data["market_cap"])

            # Size quintiles (would need cross-sectional data)
            result["market_cap_rank"] = data["market_cap"].rank(pct=True)

        # Enterprise value
        if all(col in data.columns for col in ["market_cap", "total_debt", "cash"]):
            result["enterprise_value"] = (
                data["market_cap"] + data["total_debt"] - data["cash"]
            )
            result["log_enterprise_value"] = np.log(result["enterprise_value"])

        # Asset size
        if "total_assets" in data.columns:
            result["log_total_assets"] = np.log(data["total_assets"])
            result["asset_rank"] = data["total_assets"].rank(pct=True)

        # Revenue size
        if "revenue" in data.columns:
            result["log_revenue"] = np.log(data["revenue"])
            result["revenue_rank"] = data["revenue"].rank(pct=True)

        logger.debug("Calculated size factors")
        return result

    def get_factor_names(self) -> List[str]:
        """Get list of all fundamental factor names."""
        return [
            # Valuation
            "pe_ratio",
            "pb_ratio",
            "ps_ratio",
            "ev_ebitda",
            "dividend_yield",
            # Profitability
            "roe",
            "roa",
            "roic",
            "gross_margin",
            "operating_margin",
            "net_margin",
            # Growth
            "revenue_growth",
            "revenue_growth_3y",
            "earnings_growth",
            "earnings_growth_3y",
            "book_value_growth",
            "asset_growth",
            # Leverage
            "debt_to_equity",
            "debt_to_assets",
            "interest_coverage",
            "current_ratio",
            "quick_ratio",
            # Efficiency
            "asset_turnover",
            "inventory_turnover",
            "receivables_turnover",
            "working_capital_turnover",
            # Quality
            "positive_net_income",
            "positive_operating_cf",
            "roe_improvement",
            "cf_vs_ni",
            "altman_z_score",
            # Momentum
            "price_momentum_1m",
            "price_momentum_3m",
            "price_momentum_6m",
            "price_momentum_12m",
            "eps_momentum_1q",
            "eps_momentum_1y",
            "revenue_momentum_1q",
            "revenue_momentum_1y",
            "eps_revision",
            # Size
            "log_market_cap",
            "market_cap_rank",
            "enterprise_value",
            "log_enterprise_value",
            "log_total_assets",
            "asset_rank",
            "log_revenue",
            "revenue_rank",
        ]


# Global fundamental factors instance
_fundamental_factors: Optional[FundamentalFactors] = None


def get_fundamental_factors() -> FundamentalFactors:
    """Get the global fundamental factors instance."""
    global _fundamental_factors
    if _fundamental_factors is None:
        _fundamental_factors = FundamentalFactors()
    return _fundamental_factors
