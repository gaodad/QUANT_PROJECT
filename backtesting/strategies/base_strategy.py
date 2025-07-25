"""
Base strategy class for all trading strategies.
"""

import backtrader as bt
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, Union, List
from datetime import datetime
from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class BaseStrategy(bt.Strategy):
    """Base strategy class with common functionality."""

    # Default parameters
    params = (
        ("max_position_size", 0.1),  # Maximum position size as fraction of portfolio
        ("stop_loss_pct", 0.05),  # Stop loss percentage
        ("take_profit_pct", 0.10),  # Take profit percentage
        ("risk_per_trade", 0.02),  # Risk per trade as fraction of portfolio
        ("enable_stop_loss", True),  # Enable stop loss
        ("enable_take_profit", True),  # Enable take profit
        ("min_trade_amount", 100),  # Minimum trade amount
        ("max_trades_per_day", 5),  # Maximum trades per day
        ("debug", False),  # Debug mode
    )

    def __init__(self):
        """Initialize base strategy."""
        self.settings = get_settings()

        # Strategy state
        self.order = None
        self.trade_count = 0
        self.daily_trades = 0
        self.last_trade_date = None

        # Performance tracking
        self.trades_log = []
        self.signals_log = []

        logger.info(f"Initialized {self.__class__.__name__} strategy")

    def log(self, txt: str, dt: Optional[datetime] = None) -> None:
        """Log message with timestamp."""
        dt = dt or self.datas[0].datetime.date(0)
        if self.params.debug:
            print(f"{dt.isoformat()}: {txt}")
        logger.debug(f"{dt.isoformat()}: {txt}")

    def notify_order(self, order: bt.Order) -> None:
        """Handle order notifications."""
        if order.status in [order.Submitted, order.Accepted]:
            return

        if order.status in [order.Completed]:
            if order.isbuy():
                self.log(
                    f"BUY EXECUTED: Price: {order.executed.price:.2f}, "
                    f"Cost: {order.executed.value:.2f}, "
                    f"Comm: {order.executed.comm:.2f}"
                )
            elif order.issell():
                self.log(
                    f"SELL EXECUTED: Price: {order.executed.price:.2f}, "
                    f"Cost: {order.executed.value:.2f}, "
                    f"Comm: {order.executed.comm:.2f}"
                )

        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f"Order {order.status}")

        self.order = None

    def notify_trade(self, trade: bt.Trade) -> None:
        """Handle trade notifications."""
        if not trade.isclosed:
            return

        self.log(f"TRADE PROFIT: Gross: {trade.pnl:.2f}, Net: {trade.pnlcomm:.2f}")

        # Log trade details
        trade_info = {
            "datetime": self.datas[0].datetime.date(0),
            "symbol": self.datas[0]._name,
            "pnl": trade.pnl,
            "pnlcomm": trade.pnlcomm,
            "size": trade.size,
            "price": trade.price,
            "value": trade.value,
        }
        self.trades_log.append(trade_info)
        self.trade_count += 1

    def next(self) -> None:
        """Main strategy logic - to be implemented by subclasses."""
        # Reset daily trade count if new day
        current_date = self.datas[0].datetime.date(0)
        if self.last_trade_date != current_date:
            self.daily_trades = 0
            self.last_trade_date = current_date

        # Check if we have pending orders
        if self.order:
            return

        # Check daily trade limit
        if self.daily_trades >= self.params.max_trades_per_day:
            return

        # Call strategy-specific logic
        self.strategy_logic()

    def strategy_logic(self) -> None:
        """Strategy-specific logic - to be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement strategy_logic method")

    def buy_signal(
        self,
        size: Optional[float] = None,
        price: Optional[float] = None,
        signal_name: str = "BUY",
    ) -> bt.Order:
        """Generate buy signal."""
        if self.position.size > 0:
            self.log(f"Already in long position, skipping {signal_name}")
            return None

        # Calculate position size
        if size is None:
            size = self._calculate_position_size()

        if size <= 0:
            self.log(f"Invalid position size: {size}")
            return None

        # Place order
        if price is None:
            order = self.buy(size=size)
            self.log(f"{signal_name}: Market Buy {size:.4f} shares")
        else:
            order = self.buy(size=size, price=price)
            self.log(f"{signal_name}: Limit Buy {size:.4f} shares at {price:.2f}")

        self.daily_trades += 1
        return order

    def sell_signal(
        self,
        size: Optional[float] = None,
        price: Optional[float] = None,
        signal_name: str = "SELL",
    ) -> bt.Order:
        """Generate sell signal."""
        if self.position.size <= 0:
            self.log(f"No position to sell, skipping {signal_name}")
            return None

        # Calculate sell size
        if size is None:
            size = abs(self.position.size)

        # Place order
        if price is None:
            order = self.sell(size=size)
            self.log(f"{signal_name}: Market Sell {size:.4f} shares")
        else:
            order = self.sell(size=size, price=price)
            self.log(f"{signal_name}: Limit Sell {size:.4f} shares at {price:.2f}")

        self.daily_trades += 1
        return order

    def _calculate_position_size(self) -> float:
        """Calculate position size based on risk management rules."""
        try:
            # Get current portfolio value
            portfolio_value = self.broker.getvalue()

            # Calculate maximum position value
            max_position_value = portfolio_value * self.params.max_position_size

            # Get current price
            current_price = self.datas[0].close[0]

            # Calculate maximum shares
            max_shares = max_position_value / current_price

            # Apply minimum trade amount constraint
            min_shares = self.params.min_trade_amount / current_price

            return max(min_shares, max_shares)

        except Exception as e:
            logger.error(f"Error calculating position size: {e}")
            return 1.0

    def get_trades_dataframe(self) -> pd.DataFrame:
        """Get trades as DataFrame."""
        return pd.DataFrame(self.trades_log)

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get basic performance metrics."""
        if not self.trades_log:
            return {}

        trades_df = self.get_trades_dataframe()

        total_trades = len(trades_df)
        winning_trades = len(trades_df[trades_df["pnlcomm"] > 0])
        losing_trades = len(trades_df[trades_df["pnlcomm"] < 0])

        win_rate = winning_trades / total_trades if total_trades > 0 else 0

        avg_win = (
            trades_df[trades_df["pnlcomm"] > 0]["pnlcomm"].mean()
            if winning_trades > 0
            else 0
        )
        avg_loss = (
            trades_df[trades_df["pnlcomm"] < 0]["pnlcomm"].mean()
            if losing_trades > 0
            else 0
        )

        profit_factor = (
            abs(avg_win * winning_trades / (avg_loss * losing_trades))
            if avg_loss != 0 and losing_trades > 0
            else float("inf")
        )

        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "total_pnl": trades_df["pnlcomm"].sum(),
        }
