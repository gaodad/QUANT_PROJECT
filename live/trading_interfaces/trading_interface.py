"""
Abstract trading interface for live trading.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
import pandas as pd

from live.order_management.order_manager import Order, OrderType, OrderSide


class TradingInterface(ABC):
    """Abstract base class for trading interfaces."""
    
    @abstractmethod
    def connect(self) -> bool:
        """
        Connect to the trading platform.
        
        Returns:
            True if connection successful, False otherwise
        """
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """Disconnect from the trading platform."""
        pass
    
    @abstractmethod
    def is_connected(self) -> bool:
        """
        Check if connected to the trading platform.
        
        Returns:
            True if connected, False otherwise
        """
        pass
    
    @abstractmethod
    def get_account_info(self) -> Dict[str, Any]:
        """
        Get account information.
        
        Returns:
            Dictionary with account information
        """
        pass
    
    @abstractmethod
    def get_balance(self) -> Dict[str, float]:
        """
        Get account balance.
        
        Returns:
            Dictionary with asset balances
        """
        pass
    
    @abstractmethod
    def get_positions(self) -> List[Dict[str, Any]]:
        """
        Get current positions.
        
        Returns:
            List of position dictionaries
        """
        pass
    
    @abstractmethod
    def place_order(self, order: Order) -> Dict[str, Any]:
        """
        Place an order on the exchange.
        
        Args:
            order: Order object to place
            
        Returns:
            Dictionary with order placement result
        """
        pass
    
    @abstractmethod
    def cancel_order(self, order_id: str) -> Dict[str, Any]:
        """
        Cancel an order.
        
        Args:
            order_id: ID of the order to cancel
            
        Returns:
            Dictionary with cancellation result
        """
        pass
    
    @abstractmethod
    def get_order_status(self, order_id: str) -> Dict[str, Any]:
        """
        Get order status.
        
        Args:
            order_id: ID of the order
            
        Returns:
            Dictionary with order status
        """
        pass
    
    @abstractmethod
    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get open orders.
        
        Args:
            symbol: Optional symbol filter
            
        Returns:
            List of open order dictionaries
        """
        pass
    
    @abstractmethod
    def get_trade_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get trade history.
        
        Args:
            symbol: Optional symbol filter
            limit: Maximum number of trades to return
            
        Returns:
            List of trade dictionaries
        """
        pass
    
    @abstractmethod
    def get_market_data(self, symbol: str) -> Dict[str, Any]:
        """
        Get current market data for a symbol.
        
        Args:
            symbol: Trading symbol
            
        Returns:
            Dictionary with market data
        """
        pass
    
    @abstractmethod
    def get_symbols(self) -> List[str]:
        """
        Get list of available trading symbols.
        
        Returns:
            List of symbol strings
        """
        pass
