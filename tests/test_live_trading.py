"""
Unit tests for live trading functionality.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

from live.order_management.order_manager import (
    OrderManager, Order, OrderType, OrderSide, OrderStatus, get_order_manager
)
from live.risk_control.live_risk_manager import (
    LiveRiskManager, RiskAction, get_live_risk_manager
)
from live.trading_interfaces.binance_interface import BinanceTradingInterface


class TestOrderManager:
    """Test cases for OrderManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.order_manager = OrderManager()
    
    def test_initialization(self):
        """Test order manager initialization."""
        assert self.order_manager is not None
        assert hasattr(self.order_manager, 'orders')
        assert hasattr(self.order_manager, 'active_orders')
    
    def test_create_market_order(self):
        """Test market order creation."""
        order = self.order_manager.create_market_order(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            strategy_name='test_strategy'
        )
        
        assert isinstance(order, Order)
        assert order.symbol == 'BTC/USDT'
        assert order.side == OrderSide.BUY
        assert order.order_type == OrderType.MARKET
        assert order.quantity == 0.001
        assert order.strategy_name == 'test_strategy'
        assert order.status == OrderStatus.PENDING
    
    def test_create_limit_order(self):
        """Test limit order creation."""
        order = self.order_manager.create_limit_order(
            symbol='ETH/USDT',
            side=OrderSide.SELL,
            quantity=0.1,
            price=3000.0,
            strategy_name='test_strategy'
        )
        
        assert isinstance(order, Order)
        assert order.symbol == 'ETH/USDT'
        assert order.side == OrderSide.SELL
        assert order.order_type == OrderType.LIMIT
        assert order.quantity == 0.1
        assert order.price == 3000.0
    
    def test_create_stop_loss_order(self):
        """Test stop loss order creation."""
        order = self.order_manager.create_stop_loss_order(
            symbol='BTC/USDT',
            side=OrderSide.SELL,
            quantity=0.001,
            stop_price=45000.0,
            strategy_name='test_strategy'
        )
        
        assert isinstance(order, Order)
        assert order.order_type == OrderType.STOP_LOSS
        assert order.stop_price == 45000.0
    
    def test_submit_order(self):
        """Test order submission."""
        order = self.order_manager.create_market_order(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001
        )
        
        # Submit order
        success = self.order_manager.submit_order(order)
        
        assert success
        assert order.status == OrderStatus.SUBMITTED
        assert order.submitted_at is not None
        assert order.exchange_order_id is not None
        assert order.order_id in self.order_manager.active_orders
    
    def test_cancel_order(self):
        """Test order cancellation."""
        # Create and submit order
        order = self.order_manager.create_limit_order(
            symbol='ETH/USDT',
            side=OrderSide.BUY,
            quantity=0.1,
            price=2500.0
        )
        self.order_manager.submit_order(order)
        
        # Cancel order
        success = self.order_manager.cancel_order(order.order_id)
        
        assert success
        assert order.status == OrderStatus.CANCELLED
        assert order.cancelled_at is not None
        assert order.order_id not in self.order_manager.active_orders
    
    def test_get_orders_by_symbol(self):
        """Test getting orders by symbol."""
        # Create orders for different symbols
        order1 = self.order_manager.create_market_order('BTC/USDT', OrderSide.BUY, 0.001)
        order2 = self.order_manager.create_market_order('ETH/USDT', OrderSide.BUY, 0.1)
        order3 = self.order_manager.create_market_order('BTC/USDT', OrderSide.SELL, 0.001)
        
        # Get orders for BTC/USDT
        btc_orders = self.order_manager.get_orders_by_symbol('BTC/USDT')
        
        assert len(btc_orders) == 2
        assert all(order.symbol == 'BTC/USDT' for order in btc_orders)
    
    def test_get_orders_by_strategy(self):
        """Test getting orders by strategy."""
        # Create orders for different strategies
        order1 = self.order_manager.create_market_order('BTC/USDT', OrderSide.BUY, 0.001, 'strategy1')
        order2 = self.order_manager.create_market_order('ETH/USDT', OrderSide.BUY, 0.1, 'strategy2')
        order3 = self.order_manager.create_market_order('BTC/USDT', OrderSide.SELL, 0.001, 'strategy1')
        
        # Get orders for strategy1
        strategy1_orders = self.order_manager.get_orders_by_strategy('strategy1')
        
        assert len(strategy1_orders) == 2
        assert all(order.strategy_name == 'strategy1' for order in strategy1_orders)
    
    def test_order_monitoring(self):
        """Test order monitoring functionality."""
        # Start monitoring
        self.order_manager.start_monitoring()
        assert self.order_manager.is_monitoring
        
        # Stop monitoring
        self.order_manager.stop_monitoring()
        assert not self.order_manager.is_monitoring
    
    def test_get_order_summary(self):
        """Test order summary statistics."""
        # Create various orders
        order1 = self.order_manager.create_market_order('BTC/USDT', OrderSide.BUY, 0.001)
        order2 = self.order_manager.create_limit_order('ETH/USDT', OrderSide.BUY, 0.1, 2500.0)
        
        self.order_manager.submit_order(order1)
        self.order_manager.submit_order(order2)
        self.order_manager.cancel_order(order2.order_id)
        
        summary = self.order_manager.get_order_summary()
        
        assert 'total_orders' in summary
        assert 'active_orders' in summary
        assert 'filled_orders' in summary
        assert 'cancelled_orders' in summary
        assert summary['total_orders'] == 2
        assert summary['cancelled_orders'] == 1
    
    def test_get_order_manager_singleton(self):
        """Test that get_order_manager returns singleton instance."""
        manager1 = get_order_manager()
        manager2 = get_order_manager()
        assert manager1 is manager2


class TestLiveRiskManager:
    """Test cases for LiveRiskManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.risk_manager = LiveRiskManager()
    
    def test_initialization(self):
        """Test risk manager initialization."""
        assert self.risk_manager is not None
        assert hasattr(self.risk_manager, 'trading_enabled')
        assert hasattr(self.risk_manager, 'emergency_stop_triggered')
        assert self.risk_manager.trading_enabled
        assert not self.risk_manager.emergency_stop_triggered
    
    def test_pre_trade_risk_check_normal(self):
        """Test pre-trade risk check under normal conditions."""
        action, reason = self.risk_manager.pre_trade_risk_check(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0
        )
        
        assert action in [RiskAction.ALLOW, RiskAction.WARN]
        assert isinstance(reason, str)
    
    def test_pre_trade_risk_check_trading_disabled(self):
        """Test pre-trade risk check when trading is disabled."""
        self.risk_manager.trading_enabled = False
        
        action, reason = self.risk_manager.pre_trade_risk_check(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0
        )
        
        assert action == RiskAction.BLOCK
        assert "disabled" in reason.lower()
    
    def test_pre_trade_risk_check_emergency_stop(self):
        """Test pre-trade risk check when emergency stop is triggered."""
        self.risk_manager.emergency_stop_triggered = True
        
        action, reason = self.risk_manager.pre_trade_risk_check(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0
        )
        
        assert action == RiskAction.BLOCK
        assert "emergency" in reason.lower()
    
    def test_post_trade_update(self):
        """Test post-trade update functionality."""
        initial_count = self.risk_manager.daily_trade_count
        
        self.risk_manager.post_trade_update(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            price=50000.0,
            commission=0.5
        )
        
        assert self.risk_manager.daily_trade_count == initial_count + 1
        assert len(self.risk_manager.recent_orders) > 0
    
    def test_trigger_emergency_stop(self):
        """Test emergency stop functionality."""
        assert not self.risk_manager.emergency_stop_triggered
        assert self.risk_manager.trading_enabled
        
        self.risk_manager.trigger_emergency_stop("Test emergency")
        
        assert self.risk_manager.emergency_stop_triggered
        assert not self.risk_manager.trading_enabled
    
    def test_reset_emergency_stop(self):
        """Test emergency stop reset."""
        self.risk_manager.trigger_emergency_stop("Test emergency")
        assert self.risk_manager.emergency_stop_triggered
        
        self.risk_manager.reset_emergency_stop()
        
        assert not self.risk_manager.emergency_stop_triggered
        assert self.risk_manager.trading_enabled
    
    def test_risk_monitoring(self):
        """Test risk monitoring functionality."""
        # Start monitoring
        self.risk_manager.start_monitoring()
        assert self.risk_manager.risk_monitoring_active
        
        # Stop monitoring
        self.risk_manager.stop_monitoring()
        assert not self.risk_manager.risk_monitoring_active
    
    def test_get_risk_status(self):
        """Test risk status retrieval."""
        status = self.risk_manager.get_risk_status()
        
        assert 'trading_enabled' in status
        assert 'emergency_stop_triggered' in status
        assert 'daily_trade_count' in status
        assert 'daily_pnl' in status
        assert 'portfolio_utilization' in status
        assert 'active_positions' in status
    
    def test_get_live_risk_manager_singleton(self):
        """Test that get_live_risk_manager returns singleton instance."""
        manager1 = get_live_risk_manager()
        manager2 = get_live_risk_manager()
        assert manager1 is manager2


class TestBinanceTradingInterface:
    """Test cases for BinanceTradingInterface."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.interface = BinanceTradingInterface()
    
    def test_initialization(self):
        """Test interface initialization."""
        assert self.interface is not None
        assert hasattr(self.interface, 'client')
        assert hasattr(self.interface, 'connected')
    
    def test_connect(self):
        """Test connection to Binance API."""
        # Mock the get_account_info method
        with patch.object(self.interface, 'get_account_info') as mock_account:
            mock_account.return_value = {'account_type': 'SPOT'}
            
            success = self.interface.connect()
            
            assert success
            assert self.interface.is_connected()
    
    def test_disconnect(self):
        """Test disconnection from Binance API."""
        self.interface.connected = True
        self.interface.disconnect()
        
        assert not self.interface.is_connected()
    
    def test_get_account_info(self):
        """Test getting account information."""
        account_info = self.interface.get_account_info()
        
        assert isinstance(account_info, dict)
        assert 'account_type' in account_info
        assert 'balances' in account_info
    
    def test_get_balance(self):
        """Test getting account balance."""
        balances = self.interface.get_balance()
        
        assert isinstance(balances, dict)
        # Check if any balances are returned (mock data)
        if balances:
            for asset, balance in balances.items():
                assert 'free' in balance
                assert 'locked' in balance
                assert 'total' in balance
    
    def test_place_order(self):
        """Test placing an order."""
        order = Order(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            order_type=OrderType.MARKET,
            quantity=0.001
        )
        
        result = self.interface.place_order(order)
        
        assert isinstance(result, dict)
        assert 'symbol' in result
        assert order.status == OrderStatus.SUBMITTED
        assert order.exchange_order_id is not None
    
    def test_cancel_order(self):
        """Test cancelling an order."""
        result = self.interface.cancel_order('12345')
        
        assert isinstance(result, dict)
        assert 'status' in result
    
    def test_get_order_status(self):
        """Test getting order status."""
        result = self.interface.get_order_status('12345')
        
        assert isinstance(result, dict)
        assert 'orderId' in result
        assert 'status' in result
    
    def test_get_market_data(self):
        """Test getting market data."""
        market_data = self.interface.get_market_data('BTCUSDT')
        
        assert isinstance(market_data, dict)
        assert 'symbol' in market_data
        assert 'price' in market_data
    
    def test_get_symbols(self):
        """Test getting available symbols."""
        symbols = self.interface.get_symbols()
        
        assert isinstance(symbols, list)
        assert len(symbols) > 0
        assert 'BTCUSDT' in symbols


class TestLiveTradingIntegration:
    """Integration tests for live trading components."""
    
    def test_order_workflow(self):
        """Test complete order workflow."""
        # Initialize components
        order_manager = OrderManager()
        risk_manager = LiveRiskManager()
        
        # Create order
        order = order_manager.create_market_order(
            symbol='BTC/USDT',
            side=OrderSide.BUY,
            quantity=0.001,
            strategy_name='test_strategy'
        )
        
        # Risk check
        action, reason = risk_manager.pre_trade_risk_check(
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity
        )
        
        if action == RiskAction.ALLOW:
            # Submit order
            success = order_manager.submit_order(order)
            assert success
            
            # Update risk tracking
            risk_manager.post_trade_update(
                symbol=order.symbol,
                side=order.side,
                quantity=order.quantity,
                price=50000.0,
                commission=0.5
            )
        
        # Verify workflow
        assert order.order_id in order_manager.orders
        assert risk_manager.daily_trade_count > 0


if __name__ == "__main__":
    pytest.main([__file__])
