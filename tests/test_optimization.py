"""
Unit tests for strategy optimization.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from unittest.mock import Mock, patch

from backtesting.optimization.parameter_optimizer import ParameterOptimizer, get_optimizer
from backtesting.strategies.base_strategy import BaseStrategy


class MockStrategy(BaseStrategy):
    """Mock strategy for testing."""
    
    params = (('param1', 10), ('param2', 0.5))
    
    def __init__(self):
        super().__init__()
        self.param1 = self.params.param1
        self.param2 = self.params.param2
    
    def strategy_logic(self):
        """Mock strategy logic."""
        pass


class TestParameterOptimizer:
    """Test cases for ParameterOptimizer."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.optimizer = ParameterOptimizer()
        
        # Create sample data
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        np.random.seed(42)
        
        prices = [100]
        for _ in range(99):
            prices.append(prices[-1] * (1 + np.random.normal(0, 0.02)))
        
        self.sample_data = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p * 1.02 for p in prices],
            'low': [p * 0.98 for p in prices],
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        })
    
    def test_initialization(self):
        """Test optimizer initialization."""
        assert self.optimizer is not None
        assert hasattr(self.optimizer, 'optimization_results')
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_run_single_backtest(self, mock_engine_class):
        """Test single backtest execution."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05
        }
        
        # Test single backtest
        result = self.optimizer._run_single_backtest(
            MockStrategy,
            self.sample_data,
            {'param1': 20, 'param2': 0.3},
            100000.0
        )
        
        assert 'total_return' in result
        assert 'sharpe_ratio' in result
        assert 'max_drawdown' in result
        mock_engine.add_strategy.assert_called_once()
        mock_engine.run.assert_called_once()
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_grid_search(self, mock_engine_class):
        """Test grid search optimization."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05
        }
        
        # Define parameter grid
        param_grid = {
            'param1': [10, 20, 30],
            'param2': [0.3, 0.5, 0.7]
        }
        
        # Run grid search
        result = self.optimizer.grid_search(
            MockStrategy,
            self.sample_data,
            param_grid,
            optimization_metric='sharpe_ratio',
            max_workers=1  # Sequential for testing
        )
        
        assert 'best_parameters' in result
        assert 'best_score' in result
        assert 'optimization_metric' in result
        assert 'total_combinations' in result
        assert result['total_combinations'] == 9  # 3 * 3
        assert result['optimization_metric'] == 'sharpe_ratio'
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_random_search(self, mock_engine_class):
        """Test random search optimization."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05
        }
        
        # Define parameter distributions
        param_distributions = {
            'param1': lambda: np.random.randint(10, 50),
            'param2': lambda: np.random.uniform(0.1, 1.0)
        }
        
        # Run random search
        result = self.optimizer.random_search(
            MockStrategy,
            self.sample_data,
            param_distributions,
            n_iterations=5,
            optimization_metric='sharpe_ratio',
            max_workers=1
        )
        
        assert 'best_parameters' in result
        assert 'best_score' in result
        assert 'total_iterations' in result
        assert result['total_iterations'] == 5
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_bayesian_optimization(self, mock_engine_class):
        """Test Bayesian optimization."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05
        }
        
        # Define parameter bounds
        param_bounds = {
            'param1': (10, 50),
            'param2': (0.1, 1.0)
        }
        
        # Run Bayesian optimization
        result = self.optimizer.bayesian_optimization(
            MockStrategy,
            self.sample_data,
            param_bounds,
            n_iterations=5,
            optimization_metric='sharpe_ratio'
        )
        
        assert 'best_parameters' in result
        assert 'best_score' in result
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_walk_forward_optimization(self, mock_engine_class):
        """Test walk-forward optimization."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05
        }
        
        # Mock grid search method
        with patch.object(self.optimizer, 'grid_search') as mock_grid_search:
            mock_grid_search.return_value = {
                'best_parameters': {'param1': 20, 'param2': 0.5},
                'best_score': 1.2
            }
            
            # Define parameter grid
            param_grid = {
                'param1': [10, 20, 30],
                'param2': [0.3, 0.5, 0.7]
            }
            
            # Run walk-forward optimization
            result = self.optimizer.walk_forward_optimization(
                MockStrategy,
                self.sample_data,
                param_grid,
                train_periods=50,
                test_periods=20,
                optimization_metric='sharpe_ratio'
            )
            
            assert 'walk_forward_results' in result
            assert 'average_test_score' in result
            assert 'total_periods' in result
    
    def test_optimization_with_errors(self):
        """Test optimization with backtest errors."""
        # Mock a failing backtest
        with patch.object(self.optimizer, '_run_single_backtest') as mock_backtest:
            mock_backtest.return_value = {'error': 'Backtest failed'}
            
            param_grid = {
                'param1': [10, 20],
                'param2': [0.3, 0.5]
            }
            
            result = self.optimizer.grid_search(
                MockStrategy,
                self.sample_data,
                param_grid,
                max_workers=1
            )
            
            # Should handle errors gracefully
            assert 'error' in result or 'successful_runs' in result
    
    def test_get_optimizer_singleton(self):
        """Test that get_optimizer returns singleton instance."""
        optimizer1 = get_optimizer()
        optimizer2 = get_optimizer()
        assert optimizer1 is optimizer2


class TestOptimizationIntegration:
    """Integration tests for optimization."""
    
    def test_end_to_end_optimization(self):
        """Test complete optimization workflow."""
        # Create sample data
        dates = pd.date_range('2023-01-01', periods=200, freq='D')
        np.random.seed(42)
        
        prices = [100]
        for _ in range(199):
            prices.append(prices[-1] * (1 + np.random.normal(0, 0.01)))
        
        sample_data = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p * 1.01 for p in prices],
            'low': [p * 0.99 for p in prices],
            'close': prices,
            'volume': np.random.randint(1000, 10000, 200)
        })
        
        # Mock the backtest engine to avoid actual backtesting
        with patch('backtesting.optimization.parameter_optimizer.BacktestEngine') as mock_engine_class:
            mock_engine = Mock()
            mock_engine_class.return_value = mock_engine
            
            # Mock different results for different parameters
            def mock_run():
                return {
                    'total_return': np.random.uniform(0.05, 0.25),
                    'sharpe_ratio': np.random.uniform(0.5, 2.0),
                    'max_drawdown': np.random.uniform(0.02, 0.15)
                }
            
            mock_engine.run.side_effect = mock_run
            
            # Run optimization
            optimizer = ParameterOptimizer()
            param_grid = {
                'param1': [10, 20, 30],
                'param2': [0.3, 0.5, 0.7]
            }
            
            result = optimizer.grid_search(
                MockStrategy,
                sample_data,
                param_grid,
                optimization_metric='sharpe_ratio',
                max_workers=1
            )
            
            # Verify results
            assert 'best_parameters' in result
            assert 'best_score' in result
            assert 'all_results' in result
            assert len(result['all_results']) == 9  # 3 * 3 combinations
            
            # Best parameters should be within the grid
            best_params = result['best_parameters']
            assert best_params['param1'] in [10, 20, 30]
            assert best_params['param2'] in [0.3, 0.5, 0.7]


class TestOptimizationMetrics:
    """Test optimization with different metrics."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.optimizer = ParameterOptimizer()
        
        # Create sample data
        self.sample_data = pd.DataFrame({
            'timestamp': pd.date_range('2023-01-01', periods=50, freq='D'),
            'open': range(100, 150),
            'high': range(105, 155),
            'low': range(95, 145),
            'close': range(102, 152),
            'volume': range(1000, 1050)
        })
    
    @patch('backtesting.optimization.parameter_optimizer.BacktestEngine')
    def test_optimization_with_different_metrics(self, mock_engine_class):
        """Test optimization with different optimization metrics."""
        # Mock backtest engine
        mock_engine = Mock()
        mock_engine_class.return_value = mock_engine
        mock_engine.run.return_value = {
            'total_return': 0.15,
            'sharpe_ratio': 1.2,
            'max_drawdown': 0.05,
            'calmar_ratio': 3.0
        }
        
        param_grid = {'param1': [10, 20]}
        
        # Test with different metrics
        metrics = ['total_return', 'sharpe_ratio', 'calmar_ratio']
        
        for metric in metrics:
            result = self.optimizer.grid_search(
                MockStrategy,
                self.sample_data,
                param_grid,
                optimization_metric=metric,
                max_workers=1
            )
            
            assert result['optimization_metric'] == metric
            assert 'best_score' in result


if __name__ == "__main__":
    pytest.main([__file__])
