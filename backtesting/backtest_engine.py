"""
Backtesting engine based on backtrader framework.
"""

import backtrader as bt
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, Union, List, Type
from datetime import datetime, timedelta
from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class BacktestEngine:
    """Backtesting engine for strategy evaluation."""

    def __init__(
        self, initial_cash: Optional[float] = None, commission: Optional[float] = None
    ):
        """
        Initialize backtest engine.

        Args:
            initial_cash: Initial cash amount
            commission: Commission rate
        """
        self.settings = get_settings()

        self.initial_cash = initial_cash or self.settings.backtest.initial_cash
        self.commission = commission or self.settings.trading.commission_rate

        # Initialize cerebro
        self.cerebro = bt.Cerebro()
        self.cerebro.broker.setcash(self.initial_cash)
        self.cerebro.broker.setcommission(commission=self.commission)

        # Add analyzers
        self.cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe")
        self.cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
        self.cerebro.addanalyzer(bt.analyzers.Returns, _name="returns")
        self.cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

        self.results = None

        logger.info(
            f"Initialized BacktestEngine with ${self.initial_cash:,.2f} initial cash"
        )

    def add_strategy(self, strategy_class, **kwargs) -> None:
        """
        Add a strategy to the backtest.

        Args:
            strategy_class: Strategy class to add
            **kwargs: Strategy parameters
        """
        self.cerebro.addstrategy(strategy_class, **kwargs)
        logger.info(f"Added strategy: {strategy_class.__name__}")

    def add_data_from_dataframe(self, df: pd.DataFrame, symbol: str) -> None:
        """
        Add data from a pandas DataFrame.

        Args:
            df: DataFrame with OHLCV data
            symbol: Symbol name
        """
        try:
            if df.empty:
                raise ValueError(f"Empty DataFrame for {symbol}")

            # Prepare DataFrame for backtrader
            bt_df = df.copy()
            if "timestamp" in bt_df.columns:
                bt_df = bt_df.set_index("timestamp")
            bt_df.index = pd.to_datetime(bt_df.index)
            bt_df = bt_df.sort_index()

            # Create backtrader data feed
            data = bt.feeds.PandasData(
                dataname=bt_df,
                datetime=None,  # Use index
                open="open",
                high="high",
                low="low",
                close="close",
                volume="volume",
                openinterest=None,
            )

            self.cerebro.adddata(data, name=symbol)
            logger.info(f"Added DataFrame data for {symbol}: {len(df)} records")

        except Exception as e:
            logger.error(f"Failed to add DataFrame data for {symbol}: {e}")
            raise

    def run(self, plot: bool = False, **kwargs) -> Dict[str, Any]:
        """
        Run the backtest.

        Args:
            plot: Whether to plot results
            **kwargs: Additional parameters for cerebro.run()

        Returns:
            Backtest results
        """
        try:
            logger.info("Starting backtest...")

            # Run backtest
            self.results = self.cerebro.run(**kwargs)

            # Extract results
            strategy_results = self.results[0]

            # Get analyzer results
            analyzers = {
                "sharpe": strategy_results.analyzers.sharpe.get_analysis(),
                "drawdown": strategy_results.analyzers.drawdown.get_analysis(),
                "returns": strategy_results.analyzers.returns.get_analysis(),
                "trades": strategy_results.analyzers.trades.get_analysis(),
            }

            # Calculate additional metrics
            final_value = self.cerebro.broker.getvalue()
            total_return = (final_value - self.initial_cash) / self.initial_cash

            # Extract key metrics with safe defaults
            sharpe_ratio = analyzers["sharpe"].get("sharperatio", 0.0)
            if sharpe_ratio is None:
                sharpe_ratio = 0.0

            max_drawdown = analyzers["drawdown"].get("max", {}).get("drawdown", 0.0)
            if max_drawdown is None:
                max_drawdown = 0.0

            total_trades = analyzers["trades"].get("total", {}).get("total", 0)
            if total_trades is None:
                total_trades = 0

            results = {
                "initial_cash": self.initial_cash,
                "final_value": final_value,
                "total_return": total_return,
                "sharpe_ratio": sharpe_ratio,
                "max_drawdown": max_drawdown,
                "total_trades": total_trades,
                "analyzers": analyzers,
                "strategy": strategy_results,
            }

            logger.info(
                f"Backtest completed. Final value: ${final_value:,.2f}, "
                f"Total return: {total_return:.2%}"
            )

            if plot:
                self.plot_results()

            return results

        except Exception as e:
            logger.error(f"Backtest failed: {e}")
            raise

    def plot_results(self, **kwargs) -> None:
        """Plot backtest results."""
        try:
            self.cerebro.plot(**kwargs)
            logger.info("Plotted backtest results")
        except Exception as e:
            logger.error(f"Failed to plot results: {e}")

    def reset(self) -> None:
        """Reset the backtest engine."""
        self.cerebro = bt.Cerebro()
        self.cerebro.broker.setcash(self.initial_cash)
        self.cerebro.broker.setcommission(commission=self.commission)

        # Re-add analyzers
        self.cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name="sharpe")
        self.cerebro.addanalyzer(bt.analyzers.DrawDown, _name="drawdown")
        self.cerebro.addanalyzer(bt.analyzers.Returns, _name="returns")
        self.cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name="trades")

        self.results = None
        logger.info("Reset backtest engine")


# Global engine instance
_engine: Optional[BacktestEngine] = None


def get_engine() -> BacktestEngine:
    """Get the global BacktestEngine instance."""
    global _engine
    if _engine is None:
        _engine = BacktestEngine()
    return _engine
