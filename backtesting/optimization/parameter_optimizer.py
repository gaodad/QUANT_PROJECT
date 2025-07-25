"""
Parameter optimization for trading strategies.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Callable
from datetime import datetime
import itertools
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing

from config.logging import get_logger
from backtesting.backtest_engine import BacktestEngine

logger = get_logger(__name__)


class ParameterOptimizer:
    """Parameter optimization toolkit for trading strategies."""
    
    def __init__(self):
        """Initialize the parameter optimizer."""
        self.optimization_results: List[Dict[str, Any]] = []
        logger.info("Initialized ParameterOptimizer")
    
    def grid_search(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        param_grid: Dict[str, List[Any]],
        optimization_metric: str = 'sharpe_ratio',
        initial_cash: float = 100000.0,
        max_workers: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform grid search optimization.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            param_grid: Parameter grid to search
            optimization_metric: Metric to optimize
            initial_cash: Initial cash for backtesting
            max_workers: Maximum number of parallel workers
            
        Returns:
            Optimization results
        """
        logger.info(f"Starting grid search optimization for {strategy_class.__name__}")
        
        # Generate parameter combinations
        param_names = list(param_grid.keys())
        param_values = list(param_grid.values())
        param_combinations = list(itertools.product(*param_values))
        
        logger.info(f"Testing {len(param_combinations)} parameter combinations")
        
        # Set up parallel processing
        if max_workers is None:
            max_workers = min(multiprocessing.cpu_count(), len(param_combinations))
        
        results = []
        
        # Run optimization
        if max_workers > 1:
            # Parallel execution
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                futures = []
                
                for params in param_combinations:
                    param_dict = dict(zip(param_names, params))
                    future = executor.submit(
                        self._run_single_backtest,
                        strategy_class,
                        data,
                        param_dict,
                        initial_cash
                    )
                    futures.append((future, param_dict))
                
                # Collect results
                for future, param_dict in futures:
                    try:
                        result = future.result()
                        result['parameters'] = param_dict
                        results.append(result)
                    except Exception as e:
                        logger.error(f"Error in backtest with params {param_dict}: {e}")
        else:
            # Sequential execution
            for params in param_combinations:
                param_dict = dict(zip(param_names, params))
                try:
                    result = self._run_single_backtest(
                        strategy_class, data, param_dict, initial_cash
                    )
                    result['parameters'] = param_dict
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error in backtest with params {param_dict}: {e}")
        
        # Find best parameters
        if results:
            best_result = max(results, key=lambda x: x.get(optimization_metric, -np.inf))
            
            optimization_summary = {
                'best_parameters': best_result['parameters'],
                'best_score': best_result.get(optimization_metric, 0),
                'optimization_metric': optimization_metric,
                'total_combinations': len(param_combinations),
                'successful_runs': len(results),
                'all_results': results
            }
            
            logger.info(f"Grid search completed. Best {optimization_metric}: {best_result.get(optimization_metric, 0):.4f}")
            return optimization_summary
        else:
            logger.error("No successful optimization runs")
            return {'error': 'No successful optimization runs'}
    
    def _run_single_backtest(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        parameters: Dict[str, Any],
        initial_cash: float
    ) -> Dict[str, Any]:
        """Run a single backtest with given parameters."""
        try:
            # Create backtest engine
            engine = BacktestEngine(initial_cash=initial_cash)
            
            # Add strategy with parameters
            engine.add_strategy(strategy_class, **parameters)
            
            # Add data
            engine.add_data_from_dataframe(data, 'OPTIMIZATION')
            
            # Run backtest
            results = engine.run()
            
            return results
            
        except Exception as e:
            logger.error(f"Backtest failed with parameters {parameters}: {e}")
            return {'error': str(e)}
    
    def random_search(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        param_distributions: Dict[str, Callable],
        n_iterations: int = 100,
        optimization_metric: str = 'sharpe_ratio',
        initial_cash: float = 100000.0,
        max_workers: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform random search optimization.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            param_distributions: Parameter distributions (functions that return random values)
            n_iterations: Number of random iterations
            optimization_metric: Metric to optimize
            initial_cash: Initial cash for backtesting
            max_workers: Maximum number of parallel workers
            
        Returns:
            Optimization results
        """
        logger.info(f"Starting random search optimization for {strategy_class.__name__}")
        
        # Generate random parameter combinations
        param_combinations = []
        for _ in range(n_iterations):
            params = {}
            for param_name, distribution in param_distributions.items():
                params[param_name] = distribution()
            param_combinations.append(params)
        
        logger.info(f"Testing {len(param_combinations)} random parameter combinations")
        
        # Set up parallel processing
        if max_workers is None:
            max_workers = min(multiprocessing.cpu_count(), len(param_combinations))
        
        results = []
        
        # Run optimization (similar to grid search)
        if max_workers > 1:
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                futures = []
                
                for param_dict in param_combinations:
                    future = executor.submit(
                        self._run_single_backtest,
                        strategy_class,
                        data,
                        param_dict,
                        initial_cash
                    )
                    futures.append((future, param_dict))
                
                for future, param_dict in futures:
                    try:
                        result = future.result()
                        result['parameters'] = param_dict
                        results.append(result)
                    except Exception as e:
                        logger.error(f"Error in backtest with params {param_dict}: {e}")
        else:
            for param_dict in param_combinations:
                try:
                    result = self._run_single_backtest(
                        strategy_class, data, param_dict, initial_cash
                    )
                    result['parameters'] = param_dict
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error in backtest with params {param_dict}: {e}")
        
        # Find best parameters
        if results:
            best_result = max(results, key=lambda x: x.get(optimization_metric, -np.inf))
            
            optimization_summary = {
                'best_parameters': best_result['parameters'],
                'best_score': best_result.get(optimization_metric, 0),
                'optimization_metric': optimization_metric,
                'total_iterations': n_iterations,
                'successful_runs': len(results),
                'all_results': results
            }
            
            logger.info(f"Random search completed. Best {optimization_metric}: {best_result.get(optimization_metric, 0):.4f}")
            return optimization_summary
        else:
            logger.error("No successful optimization runs")
            return {'error': 'No successful optimization runs'}
    
    def bayesian_optimization(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        param_bounds: Dict[str, Tuple[float, float]],
        n_iterations: int = 50,
        optimization_metric: str = 'sharpe_ratio',
        initial_cash: float = 100000.0
    ) -> Dict[str, Any]:
        """
        Perform Bayesian optimization (simplified implementation).
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            param_bounds: Parameter bounds for optimization
            n_iterations: Number of optimization iterations
            optimization_metric: Metric to optimize
            initial_cash: Initial cash for backtesting
            
        Returns:
            Optimization results
        """
        logger.info(f"Starting Bayesian optimization for {strategy_class.__name__}")
        
        # For now, implement as random search within bounds
        # In a full implementation, you would use libraries like scikit-optimize
        
        def random_uniform(bounds):
            return np.random.uniform(bounds[0], bounds[1])
        
        param_distributions = {
            param: lambda b=bounds: random_uniform(b)
            for param, bounds in param_bounds.items()
        }
        
        # Use random search as a simplified Bayesian optimization
        return self.random_search(
            strategy_class=strategy_class,
            data=data,
            param_distributions=param_distributions,
            n_iterations=n_iterations,
            optimization_metric=optimization_metric,
            initial_cash=initial_cash
        )
    
    def walk_forward_optimization(
        self,
        strategy_class: Any,
        data: pd.DataFrame,
        param_grid: Dict[str, List[Any]],
        train_periods: int = 252,
        test_periods: int = 63,
        optimization_metric: str = 'sharpe_ratio'
    ) -> Dict[str, Any]:
        """
        Perform walk-forward optimization.
        
        Args:
            strategy_class: Strategy class to optimize
            data: Market data for backtesting
            param_grid: Parameter grid to search
            train_periods: Number of periods for training
            test_periods: Number of periods for testing
            optimization_metric: Metric to optimize
            
        Returns:
            Walk-forward optimization results
        """
        logger.info(f"Starting walk-forward optimization for {strategy_class.__name__}")
        
        results = []
        total_data_length = len(data)
        
        # Walk through the data
        start_idx = 0
        while start_idx + train_periods + test_periods <= total_data_length:
            # Define train and test periods
            train_end = start_idx + train_periods
            test_end = train_end + test_periods
            
            train_data = data.iloc[start_idx:train_end]
            test_data = data.iloc[train_end:test_end]
            
            # Optimize on training data
            train_optimization = self.grid_search(
                strategy_class=strategy_class,
                data=train_data,
                param_grid=param_grid,
                optimization_metric=optimization_metric,
                max_workers=1  # Sequential for walk-forward
            )
            
            if 'best_parameters' in train_optimization:
                # Test on out-of-sample data
                test_result = self._run_single_backtest(
                    strategy_class=strategy_class,
                    data=test_data,
                    parameters=train_optimization['best_parameters'],
                    initial_cash=100000.0
                )
                
                period_result = {
                    'train_start': start_idx,
                    'train_end': train_end,
                    'test_start': train_end,
                    'test_end': test_end,
                    'best_parameters': train_optimization['best_parameters'],
                    'train_score': train_optimization['best_score'],
                    'test_score': test_result.get(optimization_metric, 0),
                    'test_results': test_result
                }
                
                results.append(period_result)
            
            # Move to next period
            start_idx += test_periods
        
        # Calculate summary statistics
        if results:
            test_scores = [r['test_score'] for r in results]
            summary = {
                'walk_forward_results': results,
                'average_test_score': np.mean(test_scores),
                'std_test_score': np.std(test_scores),
                'min_test_score': np.min(test_scores),
                'max_test_score': np.max(test_scores),
                'total_periods': len(results)
            }
            
            logger.info(f"Walk-forward optimization completed. Average test {optimization_metric}: {np.mean(test_scores):.4f}")
            return summary
        else:
            logger.error("No successful walk-forward periods")
            return {'error': 'No successful walk-forward periods'}


# Global optimizer instance
_optimizer: Optional[ParameterOptimizer] = None


def get_optimizer() -> ParameterOptimizer:
    """Get the global parameter optimizer instance."""
    global _optimizer
    if _optimizer is None:
        _optimizer = ParameterOptimizer()
    return _optimizer
