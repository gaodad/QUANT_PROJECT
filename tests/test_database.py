"""
Unit tests for database functionality.
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from common.database.clickhouse_client import ClickHouseClient, get_client, initialize_database


class TestClickHouseClient:
    """Test cases for ClickHouseClient."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.client = ClickHouseClient()
    
    def test_client_initialization(self):
        """Test client initialization."""
        assert self.client.host == "localhost"
        assert self.client.port == 9000
        assert self.client.database == "quant_db"
        assert self.client.user == "default"
    
    def test_create_database(self):
        """Test database creation."""
        # Should not raise an exception
        self.client.create_database()
    
    def test_create_tables(self):
        """Test table creation."""
        # Should not raise an exception
        self.client.create_tables()
    
    def test_execute_query(self):
        """Test query execution."""
        result = self.client.execute("SELECT 1")
        assert result is None  # Mock implementation returns None
    
    def test_insert_dataframe(self):
        """Test DataFrame insertion."""
        df = pd.DataFrame({
            'timestamp': [datetime.now()],
            'symbol': ['BTC/USDT'],
            'price': [50000.0]
        })
        
        # Should not raise an exception
        self.client.insert_dataframe(df, 'test_table')
    
    def test_query_to_dataframe(self):
        """Test query to DataFrame."""
        result = self.client.query_to_dataframe("SELECT * FROM test_table")
        assert isinstance(result, pd.DataFrame)
        assert result.empty  # Mock implementation returns empty DataFrame
    
    def test_insert_crypto_klines(self):
        """Test crypto klines insertion."""
        df = pd.DataFrame({
            'timestamp': [datetime.now()],
            'symbol': ['BTC/USDT'],
            'interval': ['1h'],
            'open': [50000.0],
            'high': [51000.0],
            'low': [49000.0],
            'close': [50500.0],
            'volume': [100.0]
        })
        
        # Should not raise an exception
        self.client.insert_crypto_klines(df)
    
    def test_insert_stock_klines(self):
        """Test stock klines insertion."""
        df = pd.DataFrame({
            'timestamp': [datetime.now().date()],
            'symbol': ['000001'],
            'market': ['A股'],
            'open': [10.0],
            'high': [11.0],
            'low': [9.0],
            'close': [10.5],
            'volume': [1000000]
        })
        
        # Should not raise an exception
        self.client.insert_stock_klines(df)
    
    def test_insert_factors(self):
        """Test factors insertion."""
        df = pd.DataFrame({
            'timestamp': [datetime.now()],
            'symbol': ['BTC/USDT'],
            'market': ['crypto'],
            'factor_name': ['sma_20'],
            'factor_value': [50000.0],
            'factor_category': ['technical']
        })
        
        # Should not raise an exception
        self.client.insert_factors(df)
    
    def test_get_crypto_klines(self):
        """Test crypto klines retrieval."""
        result = self.client.get_crypto_klines(
            symbol='BTC/USDT',
            interval='1h',
            start_time=datetime.now() - timedelta(days=1),
            end_time=datetime.now(),
            limit=100
        )
        assert isinstance(result, pd.DataFrame)
    
    def test_get_stock_klines(self):
        """Test stock klines retrieval."""
        result = self.client.get_stock_klines(
            symbol='000001',
            start_time=datetime.now() - timedelta(days=30),
            end_time=datetime.now(),
            limit=100
        )
        assert isinstance(result, pd.DataFrame)
    
    def test_get_factors(self):
        """Test factors retrieval."""
        result = self.client.get_factors(
            symbol='BTC/USDT',
            factor_names=['sma_20', 'rsi_14'],
            start_time=datetime.now() - timedelta(days=7),
            end_time=datetime.now()
        )
        assert isinstance(result, pd.DataFrame)
    
    def test_close_connection(self):
        """Test connection closing."""
        # Should not raise an exception
        self.client.close()


class TestDatabaseUtilities:
    """Test cases for database utility functions."""
    
    def test_get_client_singleton(self):
        """Test that get_client returns singleton instance."""
        client1 = get_client()
        client2 = get_client()
        assert client1 is client2
    
    def test_initialize_database(self):
        """Test database initialization."""
        # Should not raise an exception
        initialize_database()


class TestDatabaseIntegration:
    """Integration tests for database functionality."""
    
    @pytest.fixture
    def sample_crypto_data(self):
        """Sample crypto data for testing."""
        return pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=10, freq='H'),
            'symbol': ['BTC/USDT'] * 10,
            'interval': ['1h'] * 10,
            'open': [50000 + i * 100 for i in range(10)],
            'high': [50100 + i * 100 for i in range(10)],
            'low': [49900 + i * 100 for i in range(10)],
            'close': [50050 + i * 100 for i in range(10)],
            'volume': [100 + i * 10 for i in range(10)],
            'quote_volume': [5000000 + i * 100000 for i in range(10)],
            'trades_count': [1000 + i * 10 for i in range(10)],
            'taker_buy_base_volume': [50 + i * 5 for i in range(10)],
            'taker_buy_quote_volume': [2500000 + i * 50000 for i in range(10)]
        })
    
    @pytest.fixture
    def sample_stock_data(self):
        """Sample stock data for testing."""
        return pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=10, freq='D'),
            'symbol': ['000001'] * 10,
            'market': ['A股'] * 10,
            'open': [10.0 + i * 0.1 for i in range(10)],
            'high': [10.2 + i * 0.1 for i in range(10)],
            'low': [9.8 + i * 0.1 for i in range(10)],
            'close': [10.1 + i * 0.1 for i in range(10)],
            'volume': [1000000 + i * 100000 for i in range(10)],
            'amount': [10000000 + i * 1000000 for i in range(10)],
            'turnover_rate': [0.05 + i * 0.01 for i in range(10)],
            'pe_ratio': [15.0 + i * 0.5 for i in range(10)],
            'pb_ratio': [1.5 + i * 0.1 for i in range(10)]
        })
    
    def test_crypto_data_workflow(self, sample_crypto_data):
        """Test complete crypto data workflow."""
        client = get_client()
        
        # Insert data
        client.insert_crypto_klines(sample_crypto_data)
        
        # Query data
        result = client.get_crypto_klines(
            symbol='BTC/USDT',
            interval='1h',
            limit=5
        )
        
        # Verify result structure
        assert isinstance(result, pd.DataFrame)
    
    def test_stock_data_workflow(self, sample_stock_data):
        """Test complete stock data workflow."""
        client = get_client()
        
        # Insert data
        client.insert_stock_klines(sample_stock_data)
        
        # Query data
        result = client.get_stock_klines(
            symbol='000001',
            limit=5
        )
        
        # Verify result structure
        assert isinstance(result, pd.DataFrame)
    
    def test_factor_data_workflow(self):
        """Test complete factor data workflow."""
        client = get_client()
        
        # Create sample factor data
        factor_data = pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=5, freq='D'),
            'symbol': ['BTC/USDT'] * 5,
            'market': ['crypto'] * 5,
            'factor_name': ['sma_20'] * 5,
            'factor_value': [50000 + i * 100 for i in range(5)],
            'factor_category': ['technical'] * 5
        })
        
        # Insert data
        client.insert_factors(factor_data)
        
        # Query data
        result = client.get_factors(
            symbol='BTC/USDT',
            factor_names=['sma_20']
        )
        
        # Verify result structure
        assert isinstance(result, pd.DataFrame)


if __name__ == "__main__":
    pytest.main([__file__])
