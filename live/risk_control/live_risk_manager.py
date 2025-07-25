"""
Live trading risk management system.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from enum import Enum
import threading
import time

from config.settings_simple import get_settings
from config.logging import get_logger
from backtesting.risk_management.risk_manager import RiskManager, RiskLevel
from live.order_management.order_manager import get_order_manager, OrderSide

logger = get_logger(__name__)


class RiskAction(Enum):
    """Risk action enumeration."""
    ALLOW = "allow"
    WARN = "warn"
    BLOCK = "block"
    EMERGENCY_STOP = "emergency_stop"


class LiveRiskManager(RiskManager):
    """Live trading risk management system."""
    
    def __init__(self):
        """Initialize the live risk manager."""
        super().__init__()
        
        self.order_manager = get_order_manager()
        
        # Live trading specific settings
        self.emergency_stop_triggered = False
        self.trading_enabled = True
        self.risk_monitoring_active = False
        
        # Risk limits
        self.max_orders_per_minute = 10
        self.max_daily_trades = 100
        self.max_position_concentration = 0.3  # Max 30% in single position
        
        # Tracking
        self.recent_orders: List[Dict[str, Any]] = []
        self.daily_trade_count = 0
        self.last_reset_date = datetime.now().date()
        
        # Monitoring thread
        self.monitor_thread: Optional[threading.Thread] = None
        
        logger.info("Initialized LiveRiskManager")
    
    def start_monitoring(self) -> None:
        """Start real-time risk monitoring."""
        if self.risk_monitoring_active:
            logger.warning("Risk monitoring is already active")
            return
        
        self.risk_monitoring_active = True
        self.monitor_thread = threading.Thread(target=self._risk_monitoring_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
        logger.info("Live risk monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop real-time risk monitoring."""
        if not self.risk_monitoring_active:
            logger.warning("Risk monitoring is not active")
            return
        
        self.risk_monitoring_active = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)
        
        logger.info("Live risk monitoring stopped")
    
    def _risk_monitoring_loop(self) -> None:
        """Main risk monitoring loop."""
        logger.info("Starting risk monitoring loop")
        
        while self.risk_monitoring_active:
            try:
                # Reset daily counters if new day
                self._check_daily_reset()
                
                # Monitor portfolio risk
                self._monitor_portfolio_risk()
                
                # Monitor order flow
                self._monitor_order_flow()
                
                # Check emergency conditions
                self._check_emergency_conditions()
                
                time.sleep(1)  # Check every second
                
            except Exception as e:
                logger.error(f"Error in risk monitoring loop: {e}")
                time.sleep(5)
        
        logger.info("Risk monitoring loop stopped")
    
    def _check_daily_reset(self) -> None:
        """Reset daily counters if new day."""
        current_date = datetime.now().date()
        if current_date > self.last_reset_date:
            self.daily_trade_count = 0
            self.daily_pnl = 0.0
            self.last_reset_date = current_date
            logger.info("Daily risk counters reset")
    
    def _monitor_portfolio_risk(self) -> None:
        """Monitor overall portfolio risk."""
        try:
            # Check portfolio concentration
            if self.positions:
                total_value = sum(pos['size'] for pos in self.positions.values())
                
                for symbol, position in self.positions.items():
                    concentration = position['size'] / total_value
                    if concentration > self.max_position_concentration:
                        self._trigger_risk_alert(
                            f"Position concentration exceeded for {symbol}: {concentration:.2%}",
                            RiskLevel.HIGH
                        )
            
            # Check daily loss limit
            is_within_limit, message = self.check_daily_loss_limit(self.daily_pnl)
            if not is_within_limit:
                self._trigger_risk_alert(message, RiskLevel.CRITICAL)
        
        except Exception as e:
            logger.error(f"Error monitoring portfolio risk: {e}")
    
    def _monitor_order_flow(self) -> None:
        """Monitor order flow for unusual activity."""
        try:
            # Clean old orders (older than 1 minute)
            cutoff_time = datetime.now() - timedelta(minutes=1)
            self.recent_orders = [
                order for order in self.recent_orders 
                if order['timestamp'] > cutoff_time
            ]
            
            # Check order rate
            if len(self.recent_orders) > self.max_orders_per_minute:
                self._trigger_risk_alert(
                    f"Order rate exceeded: {len(self.recent_orders)} orders in last minute",
                    RiskLevel.HIGH
                )
            
            # Check daily trade count
            if self.daily_trade_count > self.max_daily_trades:
                self._trigger_risk_alert(
                    f"Daily trade limit exceeded: {self.daily_trade_count} trades",
                    RiskLevel.CRITICAL
                )
        
        except Exception as e:
            logger.error(f"Error monitoring order flow: {e}")
    
    def _check_emergency_conditions(self) -> None:
        """Check for emergency stop conditions."""
        try:
            # Check if emergency stop is already triggered
            if self.emergency_stop_triggered:
                return
            
            # Emergency conditions
            emergency_conditions = [
                self.daily_pnl < -self.portfolio_value * 0.1,  # 10% daily loss
                len(self.positions) > 20,  # Too many positions
                not self.trading_enabled  # Trading manually disabled
            ]
            
            if any(emergency_conditions):
                self.trigger_emergency_stop("Emergency conditions detected")
        
        except Exception as e:
            logger.error(f"Error checking emergency conditions: {e}")
    
    def _trigger_risk_alert(self, message: str, level: RiskLevel) -> None:
        """Trigger a risk alert."""
        alert = {
            'timestamp': datetime.now(),
            'level': level.value,
            'message': message
        }
        
        self.risk_alerts.append(alert)
        
        if level == RiskLevel.CRITICAL:
            logger.critical(f"CRITICAL RISK ALERT: {message}")
        elif level == RiskLevel.HIGH:
            logger.error(f"HIGH RISK ALERT: {message}")
        else:
            logger.warning(f"RISK ALERT: {message}")
    
    def pre_trade_risk_check(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        price: Optional[float] = None
    ) -> Tuple[RiskAction, str]:
        """
        Perform pre-trade risk check.
        
        Args:
            symbol: Trading symbol
            side: Order side
            quantity: Order quantity
            price: Order price (if limit order)
            
        Returns:
            Tuple of (risk_action, reason)
        """
        # Check if trading is enabled
        if not self.trading_enabled:
            return RiskAction.BLOCK, "Trading is disabled"
        
        # Check if emergency stop is triggered
        if self.emergency_stop_triggered:
            return RiskAction.BLOCK, "Emergency stop is active"
        
        # Calculate position size
        if price is None:
            # For market orders, estimate with current price
            position_size = quantity * 50000  # Placeholder price
        else:
            position_size = quantity * price
        
        # Check position size limits
        is_allowed, reason = self.check_position_limits(symbol, position_size, side.value)
        if not is_allowed:
            return RiskAction.BLOCK, reason
        
        # Check daily loss limit
        is_within_limit, message = self.check_daily_loss_limit(self.daily_pnl)
        if not is_within_limit:
            return RiskAction.BLOCK, message
        
        # Check order rate
        recent_order_count = len([
            order for order in self.recent_orders
            if order['timestamp'] > datetime.now() - timedelta(minutes=1)
        ])
        
        if recent_order_count >= self.max_orders_per_minute:
            return RiskAction.BLOCK, "Order rate limit exceeded"
        
        # Check daily trade count
        if self.daily_trade_count >= self.max_daily_trades:
            return RiskAction.BLOCK, "Daily trade limit exceeded"
        
        # Warning conditions
        warning_conditions = [
            position_size > self.portfolio_value * 0.05,  # Large position
            self.daily_pnl < -self.portfolio_value * 0.02,  # Significant daily loss
            len(self.positions) > 10  # Many positions
        ]
        
        if any(warning_conditions):
            return RiskAction.WARN, "Trade approved with warnings"
        
        return RiskAction.ALLOW, "Trade approved"
    
    def post_trade_update(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        price: float,
        commission: float = 0.0
    ) -> None:
        """
        Update risk tracking after trade execution.
        
        Args:
            symbol: Trading symbol
            side: Order side
            quantity: Executed quantity
            price: Execution price
            commission: Commission paid
        """
        # Record order
        order_record = {
            'timestamp': datetime.now(),
            'symbol': symbol,
            'side': side.value,
            'quantity': quantity,
            'price': price,
            'commission': commission
        }
        self.recent_orders.append(order_record)
        
        # Update daily trade count
        self.daily_trade_count += 1
        
        # Update positions
        position_size = quantity * price
        if side == OrderSide.BUY:
            self.add_position(symbol, position_size, price, 'long')
        else:
            # For sell orders, reduce or close position
            if symbol in self.positions:
                current_size = self.positions[symbol]['size']
                if position_size >= current_size:
                    self.remove_position(symbol)
                else:
                    self.positions[symbol]['size'] -= position_size
        
        # Update daily P&L (simplified)
        trade_pnl = 0.0  # Would calculate based on position changes
        self.daily_pnl += trade_pnl - commission
        
        logger.info(f"Post-trade update: {symbol} {side.value} {quantity} @ {price}")
    
    def trigger_emergency_stop(self, reason: str) -> None:
        """
        Trigger emergency stop for all trading.
        
        Args:
            reason: Reason for emergency stop
        """
        if self.emergency_stop_triggered:
            return
        
        self.emergency_stop_triggered = True
        self.trading_enabled = False
        
        logger.critical(f"EMERGENCY STOP TRIGGERED: {reason}")
        
        # Cancel all active orders
        try:
            active_orders = self.order_manager.get_active_orders()
            for order in active_orders:
                self.order_manager.cancel_order(order.order_id)
                logger.info(f"Cancelled order {order.order_id} due to emergency stop")
        except Exception as e:
            logger.error(f"Error cancelling orders during emergency stop: {e}")
        
        # Send alert
        self._trigger_risk_alert(f"Emergency stop triggered: {reason}", RiskLevel.CRITICAL)
    
    def reset_emergency_stop(self) -> None:
        """Reset emergency stop (manual intervention required)."""
        self.emergency_stop_triggered = False
        self.trading_enabled = True
        logger.warning("Emergency stop reset - trading re-enabled")
    
    def get_risk_status(self) -> Dict[str, Any]:
        """Get current risk status."""
        return {
            'trading_enabled': self.trading_enabled,
            'emergency_stop_triggered': self.emergency_stop_triggered,
            'risk_monitoring_active': self.risk_monitoring_active,
            'daily_trade_count': self.daily_trade_count,
            'daily_pnl': self.daily_pnl,
            'portfolio_utilization': (sum(pos['size'] for pos in self.positions.values()) / self.portfolio_value) * 100,
            'active_positions': len(self.positions),
            'recent_alerts': len([alert for alert in self.risk_alerts if alert['timestamp'] > datetime.now() - timedelta(hours=1)])
        }


# Global live risk manager instance
_live_risk_manager: Optional[LiveRiskManager] = None


def get_live_risk_manager() -> LiveRiskManager:
    """Get the global live risk manager instance."""
    global _live_risk_manager
    if _live_risk_manager is None:
        _live_risk_manager = LiveRiskManager()
    return _live_risk_manager
