"""
Performance analysis module for backtesting results.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import seaborn as sns

from config.logging import get_logger

logger = get_logger(__name__)


class PerformanceAnalyzer:
    """Performance analysis toolkit for trading strategies."""
    
    def __init__(self):
        """Initialize the performance analyzer."""
        logger.info("Initialized PerformanceAnalyzer")
    
    def calculate_returns(self, portfolio_values: pd.Series) -> pd.Series:
        """
        Calculate returns from portfolio values.
        
        Args:
            portfolio_values: Series of portfolio values over time
            
        Returns:
            Series of returns
        """
        returns = portfolio_values.pct_change().dropna()
        return returns
    
    def calculate_sharpe_ratio(
        self,
        returns: pd.Series,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252
    ) -> float:
        """
        Calculate Sharpe ratio.
        
        Args:
            returns: Series of returns
            risk_free_rate: Annual risk-free rate
            periods_per_year: Number of periods per year
            
        Returns:
            Sharpe ratio
        """
        if len(returns) == 0 or returns.std() == 0:
            return 0.0
        
        excess_returns = returns - (risk_free_rate / periods_per_year)
        sharpe = excess_returns.mean() / returns.std() * np.sqrt(periods_per_year)
        return sharpe
    
    def calculate_sortino_ratio(
        self,
        returns: pd.Series,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252
    ) -> float:
        """
        Calculate Sortino ratio.
        
        Args:
            returns: Series of returns
            risk_free_rate: Annual risk-free rate
            periods_per_year: Number of periods per year
            
        Returns:
            Sortino ratio
        """
        if len(returns) == 0:
            return 0.0
        
        excess_returns = returns - (risk_free_rate / periods_per_year)
        downside_returns = returns[returns < 0]
        
        if len(downside_returns) == 0 or downside_returns.std() == 0:
            return float('inf') if excess_returns.mean() > 0 else 0.0
        
        sortino = excess_returns.mean() / downside_returns.std() * np.sqrt(periods_per_year)
        return sortino
    
    def calculate_max_drawdown(self, portfolio_values: pd.Series) -> Dict[str, Any]:
        """
        Calculate maximum drawdown.
        
        Args:
            portfolio_values: Series of portfolio values over time
            
        Returns:
            Dictionary with drawdown metrics
        """
        if len(portfolio_values) == 0:
            return {'max_drawdown': 0.0, 'max_drawdown_duration': 0}
        
        # Calculate running maximum
        running_max = portfolio_values.expanding().max()
        
        # Calculate drawdown
        drawdown = (portfolio_values - running_max) / running_max
        
        # Find maximum drawdown
        max_drawdown = drawdown.min()
        
        # Calculate drawdown duration
        drawdown_start = None
        max_duration = 0
        current_duration = 0
        
        for i, dd in enumerate(drawdown):
            if dd < 0:
                if drawdown_start is None:
                    drawdown_start = i
                current_duration = i - drawdown_start + 1
            else:
                if current_duration > max_duration:
                    max_duration = current_duration
                drawdown_start = None
                current_duration = 0
        
        # Check if we ended in a drawdown
        if current_duration > max_duration:
            max_duration = current_duration
        
        return {
            'max_drawdown': abs(max_drawdown),
            'max_drawdown_duration': max_duration,
            'drawdown_series': drawdown
        }
    
    def calculate_calmar_ratio(
        self,
        returns: pd.Series,
        portfolio_values: pd.Series,
        periods_per_year: int = 252
    ) -> float:
        """
        Calculate Calmar ratio (annual return / max drawdown).
        
        Args:
            returns: Series of returns
            portfolio_values: Series of portfolio values
            periods_per_year: Number of periods per year
            
        Returns:
            Calmar ratio
        """
        if len(returns) == 0:
            return 0.0
        
        annual_return = returns.mean() * periods_per_year
        max_dd = self.calculate_max_drawdown(portfolio_values)['max_drawdown']
        
        if max_dd == 0:
            return float('inf') if annual_return > 0 else 0.0
        
        return annual_return / max_dd
    
    def calculate_win_rate(self, returns: pd.Series) -> float:
        """
        Calculate win rate (percentage of positive returns).
        
        Args:
            returns: Series of returns
            
        Returns:
            Win rate as percentage
        """
        if len(returns) == 0:
            return 0.0
        
        winning_trades = (returns > 0).sum()
        total_trades = len(returns)
        
        return (winning_trades / total_trades) * 100
    
    def calculate_profit_factor(self, returns: pd.Series) -> float:
        """
        Calculate profit factor (gross profit / gross loss).
        
        Args:
            returns: Series of returns
            
        Returns:
            Profit factor
        """
        if len(returns) == 0:
            return 0.0
        
        gross_profit = returns[returns > 0].sum()
        gross_loss = abs(returns[returns < 0].sum())
        
        if gross_loss == 0:
            return float('inf') if gross_profit > 0 else 0.0
        
        return gross_profit / gross_loss
    
    def calculate_var(
        self,
        returns: pd.Series,
        confidence_level: float = 0.05
    ) -> float:
        """
        Calculate Value at Risk (VaR).
        
        Args:
            returns: Series of returns
            confidence_level: Confidence level (e.g., 0.05 for 95% VaR)
            
        Returns:
            VaR value
        """
        if len(returns) == 0:
            return 0.0
        
        return np.percentile(returns, confidence_level * 100)
    
    def calculate_cvar(
        self,
        returns: pd.Series,
        confidence_level: float = 0.05
    ) -> float:
        """
        Calculate Conditional Value at Risk (CVaR).
        
        Args:
            returns: Series of returns
            confidence_level: Confidence level
            
        Returns:
            CVaR value
        """
        if len(returns) == 0:
            return 0.0
        
        var = self.calculate_var(returns, confidence_level)
        cvar = returns[returns <= var].mean()
        
        return cvar if not np.isnan(cvar) else 0.0
    
    def calculate_beta(
        self,
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series
    ) -> float:
        """
        Calculate beta relative to benchmark.
        
        Args:
            strategy_returns: Strategy returns
            benchmark_returns: Benchmark returns
            
        Returns:
            Beta value
        """
        if len(strategy_returns) == 0 or len(benchmark_returns) == 0:
            return 0.0
        
        # Align the series
        aligned_data = pd.DataFrame({
            'strategy': strategy_returns,
            'benchmark': benchmark_returns
        }).dropna()
        
        if len(aligned_data) < 2:
            return 0.0
        
        covariance = aligned_data['strategy'].cov(aligned_data['benchmark'])
        benchmark_variance = aligned_data['benchmark'].var()
        
        if benchmark_variance == 0:
            return 0.0
        
        return covariance / benchmark_variance
    
    def calculate_alpha(
        self,
        strategy_returns: pd.Series,
        benchmark_returns: pd.Series,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252
    ) -> float:
        """
        Calculate alpha relative to benchmark.
        
        Args:
            strategy_returns: Strategy returns
            benchmark_returns: Benchmark returns
            risk_free_rate: Annual risk-free rate
            periods_per_year: Number of periods per year
            
        Returns:
            Alpha value
        """
        if len(strategy_returns) == 0 or len(benchmark_returns) == 0:
            return 0.0
        
        # Calculate beta
        beta = self.calculate_beta(strategy_returns, benchmark_returns)
        
        # Calculate average returns
        strategy_avg_return = strategy_returns.mean() * periods_per_year
        benchmark_avg_return = benchmark_returns.mean() * periods_per_year
        
        # Calculate alpha
        alpha = strategy_avg_return - (risk_free_rate + beta * (benchmark_avg_return - risk_free_rate))
        
        return alpha
    
    def generate_performance_report(
        self,
        portfolio_values: pd.Series,
        benchmark_values: Optional[pd.Series] = None,
        risk_free_rate: float = 0.02,
        periods_per_year: int = 252
    ) -> Dict[str, Any]:
        """
        Generate comprehensive performance report.
        
        Args:
            portfolio_values: Series of portfolio values
            benchmark_values: Optional benchmark values
            risk_free_rate: Annual risk-free rate
            periods_per_year: Number of periods per year
            
        Returns:
            Dictionary with performance metrics
        """
        logger.info("Generating performance report")
        
        if len(portfolio_values) == 0:
            return {'error': 'No portfolio data provided'}
        
        # Calculate returns
        returns = self.calculate_returns(portfolio_values)
        
        # Basic metrics
        total_return = (portfolio_values.iloc[-1] / portfolio_values.iloc[0] - 1) * 100
        annual_return = returns.mean() * periods_per_year * 100
        annual_volatility = returns.std() * np.sqrt(periods_per_year) * 100
        
        # Risk metrics
        sharpe_ratio = self.calculate_sharpe_ratio(returns, risk_free_rate, periods_per_year)
        sortino_ratio = self.calculate_sortino_ratio(returns, risk_free_rate, periods_per_year)
        max_dd_info = self.calculate_max_drawdown(portfolio_values)
        calmar_ratio = self.calculate_calmar_ratio(returns, portfolio_values, periods_per_year)
        
        # Trading metrics
        win_rate = self.calculate_win_rate(returns)
        profit_factor = self.calculate_profit_factor(returns)
        var_95 = self.calculate_var(returns, 0.05) * 100
        cvar_95 = self.calculate_cvar(returns, 0.05) * 100
        
        report = {
            'return_metrics': {
                'total_return': total_return,
                'annual_return': annual_return,
                'annual_volatility': annual_volatility
            },
            'risk_metrics': {
                'sharpe_ratio': sharpe_ratio,
                'sortino_ratio': sortino_ratio,
                'max_drawdown': max_dd_info['max_drawdown'] * 100,
                'max_drawdown_duration': max_dd_info['max_drawdown_duration'],
                'calmar_ratio': calmar_ratio,
                'var_95': var_95,
                'cvar_95': cvar_95
            },
            'trading_metrics': {
                'win_rate': win_rate,
                'profit_factor': profit_factor,
                'total_trades': len(returns),
                'avg_trade_return': returns.mean() * 100
            },
            'period_info': {
                'start_date': portfolio_values.index[0],
                'end_date': portfolio_values.index[-1],
                'total_days': len(portfolio_values)
            }
        }
        
        # Add benchmark comparison if provided
        if benchmark_values is not None and len(benchmark_values) > 0:
            benchmark_returns = self.calculate_returns(benchmark_values)
            beta = self.calculate_beta(returns, benchmark_returns)
            alpha = self.calculate_alpha(returns, benchmark_returns, risk_free_rate, periods_per_year)
            
            benchmark_total_return = (benchmark_values.iloc[-1] / benchmark_values.iloc[0] - 1) * 100
            
            report['benchmark_comparison'] = {
                'beta': beta,
                'alpha': alpha * 100,
                'benchmark_total_return': benchmark_total_return,
                'excess_return': total_return - benchmark_total_return
            }
        
        logger.info("Performance report generated successfully")
        return report


# Global analyzer instance
_analyzer: Optional[PerformanceAnalyzer] = None


def get_analyzer() -> PerformanceAnalyzer:
    """Get the global performance analyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = PerformanceAnalyzer()
    return _analyzer
