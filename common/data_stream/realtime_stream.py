"""
Real-time data streaming module for market data.
"""

import asyncio
import json
import websocket
import threading
import time
from typing import Dict, List, Callable, Optional, Any
from datetime import datetime
from queue import Queue
import pandas as pd

from config.settings_simple import get_settings
from config.logging import get_logger
from common.database.clickhouse_client import get_client as get_db_client

logger = get_logger(__name__)


class RealtimeDataStream:
    """Real-time market data streaming client."""
    
    def __init__(self):
        """Initialize the real-time data stream."""
        self.settings = get_settings()
        self.db_client = get_db_client()
        
        # WebSocket connections
        self.ws_connections: Dict[str, websocket.WebSocketApp] = {}
        self.is_running = False
        
        # Data queues
        self.data_queue = Queue()
        self.subscribers: Dict[str, List[Callable]] = {}
        
        # Threading
        self.worker_thread: Optional[threading.Thread] = None
        self.processor_thread: Optional[threading.Thread] = None
        
        logger.info("Initialized RealtimeDataStream")
    
    def subscribe_crypto_ticker(
        self,
        symbols: List[str],
        callback: Optional[Callable] = None
    ) -> None:
        """
        Subscribe to crypto ticker updates.
        
        Args:
            symbols: List of crypto symbols to subscribe
            callback: Optional callback function for data processing
        """
        logger.info(f"Subscribing to crypto ticker for {len(symbols)} symbols")
        
        # Convert symbols to Binance format
        binance_symbols = [symbol.replace('/', '').lower() for symbol in symbols]
        
        # Create WebSocket URL
        streams = [f"{symbol}@ticker" for symbol in binance_symbols]
        ws_url = f"wss://stream.binance.com:9443/ws/{'/'.join(streams)}"
        
        # Register callback
        if callback:
            for symbol in symbols:
                if symbol not in self.subscribers:
                    self.subscribers[symbol] = []
                self.subscribers[symbol].append(callback)
        
        # Create WebSocket connection
        def on_message(ws, message):
            try:
                data = json.loads(message)
                self._process_crypto_ticker(data)
            except Exception as e:
                logger.error(f"Error processing crypto ticker message: {e}")
        
        def on_error(ws, error):
            logger.error(f"Crypto ticker WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            logger.warning("Crypto ticker WebSocket connection closed")
        
        def on_open(ws):
            logger.info("Crypto ticker WebSocket connection opened")
        
        ws = websocket.WebSocketApp(
            ws_url,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )
        
        self.ws_connections['crypto_ticker'] = ws
    
    def subscribe_crypto_klines(
        self,
        symbols: List[str],
        interval: str = '1m',
        callback: Optional[Callable] = None
    ) -> None:
        """
        Subscribe to crypto kline updates.
        
        Args:
            symbols: List of crypto symbols to subscribe
            interval: Kline interval (1m, 5m, 15m, 1h, etc.)
            callback: Optional callback function for data processing
        """
        logger.info(f"Subscribing to crypto klines for {len(symbols)} symbols, interval {interval}")
        
        # Convert symbols to Binance format
        binance_symbols = [symbol.replace('/', '').lower() for symbol in symbols]
        
        # Create WebSocket URL
        streams = [f"{symbol}@kline_{interval}" for symbol in binance_symbols]
        ws_url = f"wss://stream.binance.com:9443/ws/{'/'.join(streams)}"
        
        # Register callback
        if callback:
            for symbol in symbols:
                key = f"{symbol}_kline_{interval}"
                if key not in self.subscribers:
                    self.subscribers[key] = []
                self.subscribers[key].append(callback)
        
        # Create WebSocket connection
        def on_message(ws, message):
            try:
                data = json.loads(message)
                self._process_crypto_kline(data)
            except Exception as e:
                logger.error(f"Error processing crypto kline message: {e}")
        
        def on_error(ws, error):
            logger.error(f"Crypto kline WebSocket error: {error}")
        
        def on_close(ws, close_status_code, close_msg):
            logger.warning("Crypto kline WebSocket connection closed")
        
        def on_open(ws):
            logger.info("Crypto kline WebSocket connection opened")
        
        ws = websocket.WebSocketApp(
            ws_url,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
            on_open=on_open
        )
        
        self.ws_connections[f'crypto_kline_{interval}'] = ws
    
    def _process_crypto_ticker(self, data: Dict[str, Any]) -> None:
        """Process crypto ticker data."""
        try:
            # Extract ticker information
            symbol = data.get('s', '').upper()
            if '/' not in symbol and len(symbol) > 3:
                # Convert BTCUSDT to BTC/USDT format
                if symbol.endswith('USDT'):
                    symbol = f"{symbol[:-4]}/USDT"
                elif symbol.endswith('BTC'):
                    symbol = f"{symbol[:-3]}/BTC"
                elif symbol.endswith('ETH'):
                    symbol = f"{symbol[:-3]}/ETH"
            
            ticker_data = {
                'timestamp': datetime.fromtimestamp(data.get('E', 0) / 1000),
                'symbol': symbol,
                'market': 'crypto',
                'last_price': float(data.get('c', 0)),
                'bid_price': float(data.get('b', 0)),
                'ask_price': float(data.get('a', 0)),
                'volume_24h': float(data.get('v', 0)),
                'change_24h': float(data.get('P', 0)),
                'change_percent_24h': float(data.get('P', 0))
            }
            
            # Add to queue for processing
            self.data_queue.put(('ticker', ticker_data))
            
            # Call subscribers
            if symbol in self.subscribers:
                for callback in self.subscribers[symbol]:
                    try:
                        callback(ticker_data)
                    except Exception as e:
                        logger.error(f"Error in ticker callback: {e}")
        
        except Exception as e:
            logger.error(f"Error processing crypto ticker data: {e}")
    
    def _process_crypto_kline(self, data: Dict[str, Any]) -> None:
        """Process crypto kline data."""
        try:
            kline_data = data.get('k', {})
            
            # Extract kline information
            symbol = kline_data.get('s', '').upper()
            if '/' not in symbol and len(symbol) > 3:
                # Convert BTCUSDT to BTC/USDT format
                if symbol.endswith('USDT'):
                    symbol = f"{symbol[:-4]}/USDT"
            
            kline_info = {
                'timestamp': datetime.fromtimestamp(kline_data.get('t', 0) / 1000),
                'symbol': symbol,
                'interval': kline_data.get('i', ''),
                'open': float(kline_data.get('o', 0)),
                'high': float(kline_data.get('h', 0)),
                'low': float(kline_data.get('l', 0)),
                'close': float(kline_data.get('c', 0)),
                'volume': float(kline_data.get('v', 0)),
                'quote_volume': float(kline_data.get('q', 0)),
                'trades_count': int(kline_data.get('n', 0)),
                'is_closed': kline_data.get('x', False)
            }
            
            # Only process closed klines
            if kline_info['is_closed']:
                # Add to queue for processing
                self.data_queue.put(('kline', kline_info))
                
                # Call subscribers
                key = f"{symbol}_kline_{kline_info['interval']}"
                if key in self.subscribers:
                    for callback in self.subscribers[key]:
                        try:
                            callback(kline_info)
                        except Exception as e:
                            logger.error(f"Error in kline callback: {e}")
        
        except Exception as e:
            logger.error(f"Error processing crypto kline data: {e}")
    
    def _data_processor(self) -> None:
        """Process data from the queue and save to database."""
        logger.info("Starting data processor thread")
        
        while self.is_running:
            try:
                if not self.data_queue.empty():
                    data_type, data = self.data_queue.get(timeout=1)
                    
                    if data_type == 'ticker':
                        # Save ticker data to database
                        df = pd.DataFrame([data])
                        # TODO: Implement actual database insertion
                        # self.db_client.insert_dataframe(df, 'realtime_quotes')
                        logger.debug(f"Processed ticker data for {data['symbol']}")
                    
                    elif data_type == 'kline':
                        # Save kline data to database
                        df = pd.DataFrame([data])
                        # TODO: Implement actual database insertion
                        # self.db_client.insert_dataframe(df, 'crypto_klines')
                        logger.debug(f"Processed kline data for {data['symbol']}")
                
                else:
                    time.sleep(0.1)
            
            except Exception as e:
                logger.error(f"Error in data processor: {e}")
                time.sleep(1)
        
        logger.info("Data processor thread stopped")
    
    def start(self) -> None:
        """Start the real-time data stream."""
        if self.is_running:
            logger.warning("Data stream is already running")
            return
        
        logger.info("Starting real-time data stream")
        self.is_running = True
        
        # Start data processor thread
        self.processor_thread = threading.Thread(target=self._data_processor)
        self.processor_thread.daemon = True
        self.processor_thread.start()
        
        # Start WebSocket connections
        for name, ws in self.ws_connections.items():
            def run_ws():
                try:
                    ws.run_forever()
                except Exception as e:
                    logger.error(f"Error running WebSocket {name}: {e}")
            
            thread = threading.Thread(target=run_ws)
            thread.daemon = True
            thread.start()
        
        logger.info("Real-time data stream started")
    
    def stop(self) -> None:
        """Stop the real-time data stream."""
        if not self.is_running:
            logger.warning("Data stream is not running")
            return
        
        logger.info("Stopping real-time data stream")
        self.is_running = False
        
        # Close WebSocket connections
        for name, ws in self.ws_connections.items():
            try:
                ws.close()
                logger.info(f"Closed WebSocket connection: {name}")
            except Exception as e:
                logger.error(f"Error closing WebSocket {name}: {e}")
        
        # Wait for threads to finish
        if self.processor_thread and self.processor_thread.is_alive():
            self.processor_thread.join(timeout=5)
        
        logger.info("Real-time data stream stopped")
    
    def get_latest_data(self, symbol: str, data_type: str = 'ticker') -> Optional[Dict[str, Any]]:
        """
        Get the latest data for a symbol.
        
        Args:
            symbol: Symbol to get data for
            data_type: Type of data ('ticker', 'kline')
            
        Returns:
            Latest data or None if not available
        """
        # TODO: Implement actual database query for latest data
        logger.debug(f"Getting latest {data_type} data for {symbol}")
        return None


# Global stream instance
_stream: Optional[RealtimeDataStream] = None


def get_stream() -> RealtimeDataStream:
    """Get the global real-time data stream instance."""
    global _stream
    if _stream is None:
        _stream = RealtimeDataStream()
    return _stream
