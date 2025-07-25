"""
Unit tests for data downloader functionality.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

from common.data_downloader.historical_downloader import (
    HistoricalDownloader, get_downloader, download_sample_data
)


class TestHistoricalDownloader:
    """Test cases for HistoricalDownloader."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.downloader = HistoricalDownloader()
    
    def test_initialization(self):
        """Test downloader initialization."""
        assert self.downloader is not None
        assert hasattr(self.downloader, 'binance_client')
        assert hasattr(self.downloader, 'stock_client')
        assert hasattr(self.downloader, 'db_client')
    
    @patch('common.data_downloader.historical_downloader.get_binance_client')
    def test_download_crypto_data(self, mock_binance_client):
        """Test crypto data download."""
        # Mock binance client
        mock_client = Mock()
        mock_binance_client.return_value = mock_client
        
        # Create sample data
        sample_data = pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=10, freq='H'),
            'symbol': ['BTC/USDT'] * 10,
            'interval': ['1h'] * 10,
            'open': range(50000, 50010),
            'high': range(50100, 50110),
            'low': range(49900, 49910),
            'close': range(50050, 50060),
            'volume': range(100, 110)
        })
        
        mock_client.get_klines.return_value = sample_data
        
        # Test download
        result = self.downloader.download_crypto_data(
            symbols=['BTC/USDT'],
            intervals=['1h'],
            save_to_db=False
        )
        
        assert isinstance(result, dict)
        assert 'BTC/USDT_1h' in result
        assert len(result['BTC/USDT_1h']) == 10
    
    @patch('common.data_downloader.historical_downloader.get_stock_client')
    def test_download_stock_data(self, mock_stock_client):
        """Test stock data download."""
        # Mock stock client
        mock_client = Mock()
        mock_stock_client.return_value = mock_client
        
        # Create sample data
        sample_data = pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=10, freq='D'),
            'symbol': ['000001'] * 10,
            'market': ['A股'] * 10,
            'open': range(10, 20),
            'high': range(11, 21),
            'low': range(9, 19),
            'close': range(10, 20),
            'volume': range(1000000, 1000010)
        })
        
        mock_client.get_klines.return_value = sample_data
        
        # Test download
        result = self.downloader.download_stock_data(
            symbols=['000001'],
            market='A股',
            save_to_db=False
        )
        
        assert isinstance(result, dict)
        assert '000001' in result
        assert len(result['000001']) == 10
    
    def test_download_popular_crypto_data(self):
        """Test popular crypto data download."""
        with patch.object(self.downloader, 'download_crypto_data') as mock_download:
            mock_download.return_value = {'BTC/USDT_1h': pd.DataFrame()}
            
            result = self.downloader.download_popular_crypto_data(days=7)
            
            mock_download.assert_called_once()
            assert isinstance(result, dict)
    
    def test_download_popular_stock_data(self):
        """Test popular stock data download."""
        with patch.object(self.downloader, 'download_stock_data') as mock_download:
            mock_download.return_value = {'000001': pd.DataFrame()}
            
            result = self.downloader.download_popular_stock_data(market='A股', days=30)
            
            mock_download.assert_called_once()
            assert isinstance(result, dict)
    
    def test_get_download_status(self):
        """Test download status retrieval."""
        status = self.downloader.get_download_status()
        
        assert isinstance(status, dict)
        assert 'crypto_symbols_count' in status
        assert 'stock_symbols_count' in status
        assert 'total_records' in status
    
    def test_get_downloader_singleton(self):
        """Test that get_downloader returns singleton instance."""
        downloader1 = get_downloader()
        downloader2 = get_downloader()
        assert downloader1 is downloader2
    
    def test_download_sample_data(self):
        """Test sample data download."""
        with patch('common.data_downloader.historical_downloader.get_downloader') as mock_get_downloader:
            mock_downloader = Mock()
            mock_get_downloader.return_value = mock_downloader
            
            # Mock return values
            mock_downloader.download_crypto_data.return_value = {'BTC/USDT_1h': pd.DataFrame()}
            mock_downloader.download_stock_data.return_value = {'000001': pd.DataFrame()}
            
            result = download_sample_data()
            
            assert isinstance(result, dict)
            mock_downloader.download_crypto_data.assert_called_once()
            mock_downloader.download_stock_data.assert_called_once()


class TestDataDownloaderIntegration:
    """Integration tests for data downloader."""
    
    def test_end_to_end_crypto_download(self):
        """Test end-to-end crypto data download."""
        downloader = HistoricalDownloader()
        
        # Test with mock data (since we don't have real API keys)
        with patch.object(downloader.binance_client, 'get_klines') as mock_get_klines:
            sample_data = pd.DataFrame({
                'timestamp': pd.date_range('2023-01-01', periods=5, freq='H'),
                'symbol': ['BTC/USDT'] * 5,
                'interval': ['1h'] * 5,
                'open': [50000, 50100, 50200, 50300, 50400],
                'high': [50100, 50200, 50300, 50400, 50500],
                'low': [49900, 50000, 50100, 50200, 50300],
                'close': [50050, 50150, 50250, 50350, 50450],
                'volume': [100, 110, 120, 130, 140]
            })
            
            mock_get_klines.return_value = sample_data
            
            result = downloader.download_crypto_data(
                symbols=['BTC/USDT'],
                intervals=['1h'],
                start_date=datetime.now() - timedelta(days=1),
                end_date=datetime.now(),
                save_to_db=False
            )
            
            assert len(result) == 1
            assert 'BTC/USDT_1h' in result
            assert len(result['BTC/USDT_1h']) == 5
            assert all(col in result['BTC/USDT_1h'].columns for col in ['open', 'high', 'low', 'close', 'volume'])
    
    def test_end_to_end_stock_download(self):
        """Test end-to-end stock data download."""
        downloader = HistoricalDownloader()
        
        # Test with mock data
        with patch.object(downloader.stock_client, 'get_klines') as mock_get_klines:
            sample_data = pd.DataFrame({
                'timestamp': pd.date_range('2023-01-01', periods=5, freq='D'),
                'symbol': ['000001'] * 5,
                'market': ['A股'] * 5,
                'open': [10.0, 10.1, 10.2, 10.3, 10.4],
                'high': [10.2, 10.3, 10.4, 10.5, 10.6],
                'low': [9.8, 9.9, 10.0, 10.1, 10.2],
                'close': [10.1, 10.2, 10.3, 10.4, 10.5],
                'volume': [1000000, 1100000, 1200000, 1300000, 1400000]
            })
            
            mock_get_klines.return_value = sample_data
            
            result = downloader.download_stock_data(
                symbols=['000001'],
                market='A股',
                start_date='2023-01-01',
                end_date='2023-01-05',
                save_to_db=False
            )
            
            assert len(result) == 1
            assert '000001' in result
            assert len(result['000001']) == 5
            assert all(col in result['000001'].columns for col in ['open', 'high', 'low', 'close', 'volume'])


class TestDataDownloaderErrorHandling:
    """Test error handling in data downloader."""
    
    def test_download_with_invalid_symbols(self):
        """Test download with invalid symbols."""
        downloader = HistoricalDownloader()
        
        with patch.object(downloader.binance_client, 'get_klines') as mock_get_klines:
            mock_get_klines.side_effect = Exception("Invalid symbol")
            
            result = downloader.download_crypto_data(
                symbols=['INVALID/SYMBOL'],
                intervals=['1h'],
                save_to_db=False
            )
            
            # Should handle error gracefully
            assert isinstance(result, dict)
            assert len(result) == 0
    
    def test_download_with_network_error(self):
        """Test download with network error."""
        downloader = HistoricalDownloader()
        
        with patch.object(downloader.binance_client, 'get_klines') as mock_get_klines:
            mock_get_klines.side_effect = ConnectionError("Network error")
            
            result = downloader.download_crypto_data(
                symbols=['BTC/USDT'],
                intervals=['1h'],
                save_to_db=False
            )
            
            # Should handle error gracefully
            assert isinstance(result, dict)
            assert len(result) == 0
    
    def test_download_with_empty_data(self):
        """Test download with empty data response."""
        downloader = HistoricalDownloader()
        
        with patch.object(downloader.binance_client, 'get_klines') as mock_get_klines:
            mock_get_klines.return_value = pd.DataFrame()  # Empty DataFrame
            
            result = downloader.download_crypto_data(
                symbols=['BTC/USDT'],
                intervals=['1h'],
                save_to_db=False
            )
            
            # Should handle empty data gracefully
            assert isinstance(result, dict)
            assert len(result) == 0


if __name__ == "__main__":
    pytest.main([__file__])
