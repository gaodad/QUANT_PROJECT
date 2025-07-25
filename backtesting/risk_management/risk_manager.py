"""
Risk management module for trading strategies.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from enum import Enum

from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class RiskLevel(Enum):
    """Risk level enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PositionSizeMethod(Enum):
    """Position sizing method enumeration."""
    FIXED = "fixed"
    PERCENT_RISK = "percent_risk"
    KELLY = "kelly"
    VOLATILITY_TARGET = "volatility_target"


class RiskManager:
    """Risk management system for trading strategies."""
    
    def __init__(self):
        """Initialize the risk manager."""
        self.settings = get_settings()
        
        # Risk parameters from settings
        self.max_position_size = self.settings.trading.max_position_size
        self.max_daily_loss = self.settings.trading.max_daily_loss
        self.stop_loss_pct = self.settings.trading.stop_loss_pct
        self.take_profit_pct = self.settings.trading.take_profit_pct
        
        # Risk tracking
        self.daily_pnl = 0.0
        self.portfolio_value = 100000.0  # Default portfolio value
        self.positions: Dict[str, Dict[str, Any]] = {}
        self.risk_alerts: List[Dict[str, Any]] = []
        
        logger.info("Initialized RiskManager")
    
    def set_portfolio_value(self, value: float) -> None:
        """Set current portfolio value."""
        self.portfolio_value = value
        logger.debug(f"Portfolio value set to ${value:,.2f}")
    
    def calculate_position_size(
        self,
        symbol: str,
        entry_price: float,
        stop_loss_price: Optional[float] = None,
        method: PositionSizeMethod = PositionSizeMethod.PERCENT_RISK,
        risk_per_trade: float = 0.02,
        volatility: Optional[float] = None
    ) -> float:
        """
        Calculate position size based on risk management rules.
        
        Args:
            symbol: Trading symbol
            entry_price: Entry price for the position
            stop_loss_price: Stop loss price
            method: Position sizing method
            risk_per_trade: Risk per trade as percentage of portfolio
            volatility: Asset volatility (for volatility targeting)
            
        Returns:
            Position size in base currency
        """
        if method == PositionSizeMethod.FIXED:
            # Fixed position size
            position_size = self.portfolio_value * self.max_position_size
        
        elif method == PositionSizeMethod.PERCENT_RISK:
            # Risk-based position sizing
            if stop_loss_price is None:
                # Use default stop loss
                stop_loss_price = entry_price * (1 - self.stop_loss_pct)
            
            risk_per_share = abs(entry_price - stop_loss_price)
            if risk_per_share > 0:
                max_risk_amount = self.portfolio_value * risk_per_trade
                shares = max_risk_amount / risk_per_share
                position_size = min(shares * entry_price, self.portfolio_value * self.max_position_size)
            else:
                position_size = self.portfolio_value * self.max_position_size
        
        elif method == PositionSizeMethod.KELLY:
            # Kelly criterion (simplified)
            # Requires historical win rate and average win/loss
            # For now, use conservative estimate
            kelly_fraction = 0.25  # Conservative Kelly fraction
            position_size = self.portfolio_value * min(kelly_fraction, self.max_position_size)
        
        elif method == PositionSizeMethod.VOLATILITY_TARGET:
            # Volatility targeting
            if volatility is None:
                volatility = 0.02  # Default 2% daily volatility
            
            target_volatility = 0.15  # Target 15% annual volatility
            volatility_scalar = target_volatility / (volatility * np.sqrt(252))
            position_size = self.portfolio_value * min(volatility_scalar, self.max_position_size)
        
        else:
            position_size = self.portfolio_value * self.max_position_size
        
        # Ensure position size doesn't exceed maximum
        max_position_value = self.portfolio_value * self.max_position_size
        position_size = min(position_size, max_position_value)
        
        logger.debug(f"Calculated position size for {symbol}: ${position_size:,.2f}")
        return position_size
    
    def check_position_limits(
        self,
        symbol: str,
        position_size: float,
        side: str = 'long'
    ) -> Tuple[bool, str]:
        """
        Check if position size is within limits.
        
        Args:
            symbol: Trading symbol
            position_size: Proposed position size
            side: Position side ('long' or 'short')
            
        Returns:
            Tuple of (is_allowed, reason)
        """
        # Check maximum position size
        max_position_value = self.portfolio_value * self.max_position_size
        if position_size > max_position_value:
            return False, f"Position size ${position_size:,.2f} exceeds maximum ${max_position_value:,.2f}"
        
        # Check if we already have a position in this symbol
        if symbol in self.positions:
            current_position = self.positions[symbol]
            if current_position['side'] == side:
                total_position = current_position['size'] + position_size
                if total_position > max_position_value:
                    return False, f"Total position would exceed maximum: ${total_position:,.2f}"
        
        # Check portfolio concentration
        total_position_value = sum(pos['size'] for pos in self.positions.values())
        if (total_position_value + position_size) > self.portfolio_value * 0.95:
            return False, "Portfolio would be over-leveraged"
        
        return True, "Position size approved"
    
    def check_daily_loss_limit(self, current_pnl: float) -> Tuple[bool, str]:
        """
        Check if daily loss limit is exceeded.
        
        Args:
            current_pnl: Current daily P&L
            
        Returns:
            Tuple of (is_within_limit, message)
        """
        max_daily_loss_amount = self.portfolio_value * self.max_daily_loss
        
        if current_pnl < -max_daily_loss_amount:
            return False, f"Daily loss limit exceeded: ${current_pnl:,.2f} < ${-max_daily_loss_amount:,.2f}"
        
        # Warning at 75% of limit
        warning_threshold = max_daily_loss_amount * 0.75
        if current_pnl < -warning_threshold:
            return True, f"Warning: Approaching daily loss limit (${current_pnl:,.2f})"
        
        return True, "Daily loss within limits"
    
    def calculate_stop_loss(
        self,
        entry_price: float,
        side: str = 'long',
        method: str = 'percentage'
    ) -> float:
        """
        Calculate stop loss price.
        
        Args:
            entry_price: Entry price
            side: Position side ('long' or 'short')
            method: Stop loss method ('percentage', 'atr', 'support_resistance')
            
        Returns:
            Stop loss price
        """
        if method == 'percentage':
            if side == 'long':
                stop_loss = entry_price * (1 - self.stop_loss_pct)
            else:  # short
                stop_loss = entry_price * (1 + self.stop_loss_pct)
        else:
            # For now, default to percentage method
            # TODO: Implement ATR and support/resistance methods
            if side == 'long':
                stop_loss = entry_price * (1 - self.stop_loss_pct)
            else:
                stop_loss = entry_price * (1 + self.stop_loss_pct)
        
        return stop_loss
    
    def calculate_take_profit(
        self,
        entry_price: float,
        side: str = 'long',
        risk_reward_ratio: float = 2.0
    ) -> float:
        """
        Calculate take profit price.
        
        Args:
            entry_price: Entry price
            side: Position side ('long' or 'short')
            risk_reward_ratio: Risk-reward ratio
            
        Returns:
            Take profit price
        """
        stop_loss = self.calculate_stop_loss(entry_price, side)
        risk_amount = abs(entry_price - stop_loss)
        reward_amount = risk_amount * risk_reward_ratio
        
        if side == 'long':
            take_profit = entry_price + reward_amount
        else:  # short
            take_profit = entry_price - reward_amount
        
        return take_profit
    
    def add_position(
        self,
        symbol: str,
        size: float,
        entry_price: float,
        side: str = 'long',
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None
    ) -> None:
        """
        Add a new position to risk tracking.
        
        Args:
            symbol: Trading symbol
            size: Position size
            entry_price: Entry price
            side: Position side
            stop_loss: Stop loss price
            take_profit: Take profit price
        """
        if stop_loss is None:
            stop_loss = self.calculate_stop_loss(entry_price, side)
        
        if take_profit is None:
            take_profit = self.calculate_take_profit(entry_price, side)
        
        self.positions[symbol] = {
            'size': size,
            'entry_price': entry_price,
            'side': side,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'timestamp': datetime.now()
        }
        
        logger.info(f"Added position: {symbol} {side} ${size:,.2f} @ ${entry_price:.4f}")
    
    def remove_position(self, symbol: str) -> None:
        """Remove a position from risk tracking."""
        if symbol in self.positions:
            del self.positions[symbol]
            logger.info(f"Removed position: {symbol}")
    
    def update_position_price(self, symbol: str, current_price: float) -> Dict[str, Any]:
        """
        Update position with current price and check risk levels.
        
        Args:
            symbol: Trading symbol
            current_price: Current market price
            
        Returns:
            Dictionary with position status and alerts
        """
        if symbol not in self.positions:
            return {'error': f'No position found for {symbol}'}
        
        position = self.positions[symbol]
        entry_price = position['entry_price']
        side = position['side']
        
        # Calculate unrealized P&L
        if side == 'long':
            unrealized_pnl = (current_price - entry_price) * (position['size'] / entry_price)
        else:  # short
            unrealized_pnl = (entry_price - current_price) * (position['size'] / entry_price)
        
        # Calculate percentage change
        pnl_percentage = (unrealized_pnl / position['size']) * 100
        
        # Check stop loss and take profit
        alerts = []
        risk_level = RiskLevel.LOW
        
        if side == 'long':
            if current_price <= position['stop_loss']:
                alerts.append({
                    'type': 'stop_loss_hit',
                    'message': f'Stop loss hit for {symbol}: ${current_price:.4f} <= ${position["stop_loss"]:.4f}',
                    'severity': 'critical'
                })
                risk_level = RiskLevel.CRITICAL
            elif current_price >= position['take_profit']:
                alerts.append({
                    'type': 'take_profit_hit',
                    'message': f'Take profit hit for {symbol}: ${current_price:.4f} >= ${position["take_profit"]:.4f}',
                    'severity': 'info'
                })
        else:  # short
            if current_price >= position['stop_loss']:
                alerts.append({
                    'type': 'stop_loss_hit',
                    'message': f'Stop loss hit for {symbol}: ${current_price:.4f} >= ${position["stop_loss"]:.4f}',
                    'severity': 'critical'
                })
                risk_level = RiskLevel.CRITICAL
            elif current_price <= position['take_profit']:
                alerts.append({
                    'type': 'take_profit_hit',
                    'message': f'Take profit hit for {symbol}: ${current_price:.4f} <= ${position["take_profit"]:.4f}',
                    'severity': 'info'
                })
        
        # Risk level based on P&L
        if pnl_percentage < -10:
            risk_level = RiskLevel.HIGH
        elif pnl_percentage < -5:
            risk_level = RiskLevel.MEDIUM
        
        return {
            'symbol': symbol,
            'current_price': current_price,
            'unrealized_pnl': unrealized_pnl,
            'pnl_percentage': pnl_percentage,
            'risk_level': risk_level.value,
            'alerts': alerts
        }
    
    def get_portfolio_risk_summary(self) -> Dict[str, Any]:
        """
        Get overall portfolio risk summary.
        
        Returns:
            Dictionary with portfolio risk metrics
        """
        total_position_value = sum(pos['size'] for pos in self.positions.values())
        portfolio_utilization = (total_position_value / self.portfolio_value) * 100
        
        # Calculate portfolio beta (simplified)
        # In a real implementation, this would use actual market data
        portfolio_beta = 1.0  # Placeholder
        
        summary = {
            'portfolio_value': self.portfolio_value,
            'total_position_value': total_position_value,
            'portfolio_utilization': portfolio_utilization,
            'number_of_positions': len(self.positions),
            'daily_pnl': self.daily_pnl,
            'max_daily_loss_limit': self.portfolio_value * self.max_daily_loss,
            'portfolio_beta': portfolio_beta,
            'risk_alerts_count': len(self.risk_alerts)
        }
        
        return summary


# Global risk manager instance
_risk_manager: Optional[RiskManager] = None


def get_risk_manager() -> RiskManager:
    """Get the global risk manager instance."""
    global _risk_manager
    if _risk_manager is None:
        _risk_manager = RiskManager()
    return _risk_manager
