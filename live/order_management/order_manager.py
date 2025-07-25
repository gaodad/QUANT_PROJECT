"""
Order management system for live trading.
"""

import uuid
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum
import threading
import time

from config.settings_simple import get_settings
from config.logging import get_logger
from common.data_sources.binance_client import get_client as get_binance_client
from common.database.clickhouse_client import get_client as get_db_client

logger = get_logger(__name__)


class OrderType(Enum):
    """Order type enumeration."""
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"
    STOP_LIMIT = "stop_limit"


class OrderSide(Enum):
    """Order side enumeration."""
    BUY = "buy"
    SELL = "sell"


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class Order:
    """Order class representing a trading order."""
    
    def __init__(
        self,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        time_in_force: str = "GTC",
        strategy_name: str = "default"
    ):
        """
        Initialize an order.
        
        Args:
            symbol: Trading symbol
            side: Order side (buy/sell)
            order_type: Order type
            quantity: Order quantity
            price: Limit price (for limit orders)
            stop_price: Stop price (for stop orders)
            time_in_force: Time in force (GTC, IOC, FOK)
            strategy_name: Name of the strategy placing the order
        """
        self.order_id = str(uuid.uuid4())
        self.symbol = symbol
        self.side = side
        self.order_type = order_type
        self.quantity = quantity
        self.price = price
        self.stop_price = stop_price
        self.time_in_force = time_in_force
        self.strategy_name = strategy_name
        
        # Order tracking
        self.status = OrderStatus.PENDING
        self.filled_quantity = 0.0
        self.avg_fill_price = 0.0
        self.commission = 0.0
        self.exchange_order_id: Optional[str] = None
        
        # Timestamps
        self.created_at = datetime.now()
        self.submitted_at: Optional[datetime] = None
        self.filled_at: Optional[datetime] = None
        self.cancelled_at: Optional[datetime] = None
        
        # Callbacks
        self.on_fill_callback: Optional[Callable] = None
        self.on_cancel_callback: Optional[Callable] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert order to dictionary."""
        return {
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'order_type': self.order_type.value,
            'quantity': self.quantity,
            'price': self.price,
            'stop_price': self.stop_price,
            'time_in_force': self.time_in_force,
            'strategy_name': self.strategy_name,
            'status': self.status.value,
            'filled_quantity': self.filled_quantity,
            'avg_fill_price': self.avg_fill_price,
            'commission': self.commission,
            'exchange_order_id': self.exchange_order_id,
            'created_at': self.created_at,
            'submitted_at': self.submitted_at,
            'filled_at': self.filled_at,
            'cancelled_at': self.cancelled_at
        }


class OrderManager:
    """Order management system for live trading."""
    
    def __init__(self):
        """Initialize the order manager."""
        self.settings = get_settings()
        self.binance_client = get_binance_client()
        self.db_client = get_db_client()
        
        # Order tracking
        self.orders: Dict[str, Order] = {}
        self.active_orders: Dict[str, Order] = {}
        
        # Order monitoring
        self.is_monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        logger.info("Initialized OrderManager")
    
    def create_market_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        strategy_name: str = "default"
    ) -> Order:
        """
        Create a market order.
        
        Args:
            symbol: Trading symbol
            side: Order side
            quantity: Order quantity
            strategy_name: Strategy name
            
        Returns:
            Created order
        """
        order = Order(
            symbol=symbol,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            strategy_name=strategy_name
        )
        
        self.orders[order.order_id] = order
        logger.info(f"Created market order: {order.order_id} {symbol} {side.value} {quantity}")
        
        return order
    
    def create_limit_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        price: float,
        strategy_name: str = "default",
        time_in_force: str = "GTC"
    ) -> Order:
        """
        Create a limit order.
        
        Args:
            symbol: Trading symbol
            side: Order side
            quantity: Order quantity
            price: Limit price
            strategy_name: Strategy name
            time_in_force: Time in force
            
        Returns:
            Created order
        """
        order = Order(
            symbol=symbol,
            side=side,
            order_type=OrderType.LIMIT,
            quantity=quantity,
            price=price,
            strategy_name=strategy_name,
            time_in_force=time_in_force
        )
        
        self.orders[order.order_id] = order
        logger.info(f"Created limit order: {order.order_id} {symbol} {side.value} {quantity} @ {price}")
        
        return order
    
    def create_stop_loss_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: float,
        stop_price: float,
        strategy_name: str = "default"
    ) -> Order:
        """
        Create a stop loss order.
        
        Args:
            symbol: Trading symbol
            side: Order side
            quantity: Order quantity
            stop_price: Stop price
            strategy_name: Strategy name
            
        Returns:
            Created order
        """
        order = Order(
            symbol=symbol,
            side=side,
            order_type=OrderType.STOP_LOSS,
            quantity=quantity,
            stop_price=stop_price,
            strategy_name=strategy_name
        )
        
        self.orders[order.order_id] = order
        logger.info(f"Created stop loss order: {order.order_id} {symbol} {side.value} {quantity} @ {stop_price}")
        
        return order
    
    def submit_order(self, order: Order) -> bool:
        """
        Submit an order to the exchange.
        
        Args:
            order: Order to submit
            
        Returns:
            True if submission successful, False otherwise
        """
        try:
            logger.info(f"Submitting order: {order.order_id}")
            
            # TODO: Implement actual exchange submission
            # For now, simulate order submission
            order.status = OrderStatus.SUBMITTED
            order.submitted_at = datetime.now()
            order.exchange_order_id = f"EXCHANGE_{order.order_id[:8]}"
            
            # Add to active orders
            self.active_orders[order.order_id] = order
            
            # Simulate immediate fill for market orders
            if order.order_type == OrderType.MARKET:
                self._simulate_order_fill(order)
            
            logger.info(f"Order submitted successfully: {order.order_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to submit order {order.order_id}: {e}")
            order.status = OrderStatus.REJECTED
            return False
    
    def cancel_order(self, order_id: str) -> bool:
        """
        Cancel an order.
        
        Args:
            order_id: Order ID to cancel
            
        Returns:
            True if cancellation successful, False otherwise
        """
        if order_id not in self.orders:
            logger.warning(f"Order not found: {order_id}")
            return False
        
        order = self.orders[order_id]
        
        if order.status not in [OrderStatus.SUBMITTED, OrderStatus.PARTIALLY_FILLED]:
            logger.warning(f"Cannot cancel order in status {order.status.value}: {order_id}")
            return False
        
        try:
            logger.info(f"Cancelling order: {order_id}")
            
            # TODO: Implement actual exchange cancellation
            order.status = OrderStatus.CANCELLED
            order.cancelled_at = datetime.now()
            
            # Remove from active orders
            if order_id in self.active_orders:
                del self.active_orders[order_id]
            
            # Call cancel callback if set
            if order.on_cancel_callback:
                order.on_cancel_callback(order)
            
            logger.info(f"Order cancelled successfully: {order_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False
    
    def _simulate_order_fill(self, order: Order) -> None:
        """Simulate order fill for testing purposes."""
        try:
            # Get current market price (simulated)
            current_price = 50000.0  # Placeholder price
            
            # Simulate fill
            order.filled_quantity = order.quantity
            order.avg_fill_price = current_price
            order.commission = order.quantity * current_price * 0.001  # 0.1% commission
            order.status = OrderStatus.FILLED
            order.filled_at = datetime.now()
            
            # Remove from active orders
            if order.order_id in self.active_orders:
                del self.active_orders[order.order_id]
            
            # Save trade to database
            self._save_trade(order)
            
            # Call fill callback if set
            if order.on_fill_callback:
                order.on_fill_callback(order)
            
            logger.info(f"Order filled: {order.order_id} {order.filled_quantity} @ {order.avg_fill_price}")
            
        except Exception as e:
            logger.error(f"Error simulating order fill: {e}")
    
    def _save_trade(self, order: Order) -> None:
        """Save completed trade to database."""
        try:
            trade_data = {
                'trade_id': f"TRADE_{order.order_id}",
                'timestamp': order.filled_at,
                'symbol': order.symbol,
                'market': 'crypto',  # Assuming crypto for now
                'side': order.side.value,
                'quantity': order.filled_quantity,
                'price': order.avg_fill_price,
                'commission': order.commission,
                'strategy_name': order.strategy_name,
                'order_id': order.order_id
            }
            
            # TODO: Implement actual database insertion
            # self.db_client.insert_trades(pd.DataFrame([trade_data]))
            
            logger.debug(f"Trade saved to database: {trade_data['trade_id']}")
            
        except Exception as e:
            logger.error(f"Failed to save trade: {e}")
    
    def get_order(self, order_id: str) -> Optional[Order]:
        """Get order by ID."""
        return self.orders.get(order_id)
    
    def get_orders_by_symbol(self, symbol: str) -> List[Order]:
        """Get all orders for a symbol."""
        return [order for order in self.orders.values() if order.symbol == symbol]
    
    def get_orders_by_strategy(self, strategy_name: str) -> List[Order]:
        """Get all orders for a strategy."""
        return [order for order in self.orders.values() if order.strategy_name == strategy_name]
    
    def get_active_orders(self) -> List[Order]:
        """Get all active orders."""
        return list(self.active_orders.values())
    
    def start_monitoring(self) -> None:
        """Start order monitoring thread."""
        if self.is_monitoring:
            logger.warning("Order monitoring is already running")
            return
        
        self.is_monitoring = True
        self.monitor_thread = threading.Thread(target=self._monitor_orders)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        
        logger.info("Order monitoring started")
    
    def stop_monitoring(self) -> None:
        """Stop order monitoring thread."""
        if not self.is_monitoring:
            logger.warning("Order monitoring is not running")
            return
        
        self.is_monitoring = False
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=5)
        
        logger.info("Order monitoring stopped")
    
    def _monitor_orders(self) -> None:
        """Monitor active orders for updates."""
        logger.info("Starting order monitoring loop")
        
        while self.is_monitoring:
            try:
                # Check active orders for updates
                for order_id, order in list(self.active_orders.items()):
                    # TODO: Implement actual order status checking with exchange
                    # For now, just log active orders
                    logger.debug(f"Monitoring order: {order_id} - {order.status.value}")
                
                time.sleep(1)  # Check every second
                
            except Exception as e:
                logger.error(f"Error in order monitoring: {e}")
                time.sleep(5)  # Wait longer on error
        
        logger.info("Order monitoring loop stopped")
    
    def get_order_summary(self) -> Dict[str, Any]:
        """Get order summary statistics."""
        total_orders = len(self.orders)
        active_orders = len(self.active_orders)
        filled_orders = len([o for o in self.orders.values() if o.status == OrderStatus.FILLED])
        cancelled_orders = len([o for o in self.orders.values() if o.status == OrderStatus.CANCELLED])
        
        return {
            'total_orders': total_orders,
            'active_orders': active_orders,
            'filled_orders': filled_orders,
            'cancelled_orders': cancelled_orders,
            'fill_rate': (filled_orders / total_orders * 100) if total_orders > 0 else 0
        }


# Global order manager instance
_order_manager: Optional[OrderManager] = None


def get_order_manager() -> OrderManager:
    """Get the global order manager instance."""
    global _order_manager
    if _order_manager is None:
        _order_manager = OrderManager()
    return _order_manager
