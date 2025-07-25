"""
Feature engineering module for machine learning models.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta

from config.logging import get_logger
from common.factors.technical_factors import TechnicalFactors

logger = get_logger(__name__)


class FeatureEngineer:
    """Feature engineering toolkit for ML models."""
    
    def __init__(self):
        """Initialize the feature engineer."""
        self.technical_factors = TechnicalFactors()
        logger.info("Initialized FeatureEngineer")
    
    def create_lag_features(
        self,
        data: pd.DataFrame,
        columns: List[str],
        lags: List[int] = [1, 2, 3, 5, 10]
    ) -> pd.DataFrame:
        """
        Create lag features for specified columns.
        
        Args:
            data: Input DataFrame
            columns: Columns to create lags for
            lags: List of lag periods
            
        Returns:
            DataFrame with lag features
        """
        result = data.copy()
        
        for col in columns:
            if col in data.columns:
                for lag in lags:
                    result[f'{col}_lag_{lag}'] = data[col].shift(lag)
        
        logger.info(f"Created lag features for {len(columns)} columns with {len(lags)} lags")
        return result
    
    def create_rolling_features(
        self,
        data: pd.DataFrame,
        columns: List[str],
        windows: List[int] = [5, 10, 20, 50],
        functions: List[str] = ['mean', 'std', 'min', 'max']
    ) -> pd.DataFrame:
        """
        Create rolling window features.
        
        Args:
            data: Input DataFrame
            columns: Columns to create rolling features for
            windows: Rolling window sizes
            functions: Statistical functions to apply
            
        Returns:
            DataFrame with rolling features
        """
        result = data.copy()
        
        for col in columns:
            if col in data.columns:
                for window in windows:
                    for func in functions:
                        if func == 'mean':
                            result[f'{col}_rolling_{window}_mean'] = data[col].rolling(window).mean()
                        elif func == 'std':
                            result[f'{col}_rolling_{window}_std'] = data[col].rolling(window).std()
                        elif func == 'min':
                            result[f'{col}_rolling_{window}_min'] = data[col].rolling(window).min()
                        elif func == 'max':
                            result[f'{col}_rolling_{window}_max'] = data[col].rolling(window).max()
                        elif func == 'sum':
                            result[f'{col}_rolling_{window}_sum'] = data[col].rolling(window).sum()
        
        logger.info(f"Created rolling features for {len(columns)} columns")
        return result
    
    def create_ratio_features(
        self,
        data: pd.DataFrame,
        price_columns: List[str] = ['open', 'high', 'low', 'close']
    ) -> pd.DataFrame:
        """
        Create ratio features between price columns.
        
        Args:
            data: Input DataFrame
            price_columns: Price columns to create ratios for
            
        Returns:
            DataFrame with ratio features
        """
        result = data.copy()
        
        # Price ratios
        if all(col in data.columns for col in price_columns):
            result['high_low_ratio'] = data['high'] / data['low']
            result['close_open_ratio'] = data['close'] / data['open']
            result['high_close_ratio'] = data['high'] / data['close']
            result['low_close_ratio'] = data['low'] / data['close']
        
        # Volume ratios (if volume exists)
        if 'volume' in data.columns and 'close' in data.columns:
            result['volume_price_ratio'] = data['volume'] / data['close']
            
            # Volume moving average ratios
            if len(data) >= 20:
                volume_ma_20 = data['volume'].rolling(20).mean()
                result['volume_ma_ratio'] = data['volume'] / volume_ma_20
        
        logger.info("Created ratio features")
        return result
    
    def create_return_features(
        self,
        data: pd.DataFrame,
        price_column: str = 'close',
        periods: List[int] = [1, 2, 3, 5, 10, 20]
    ) -> pd.DataFrame:
        """
        Create return features for different periods.
        
        Args:
            data: Input DataFrame
            price_column: Price column to calculate returns for
            periods: Return periods
            
        Returns:
            DataFrame with return features
        """
        result = data.copy()
        
        if price_column in data.columns:
            for period in periods:
                # Simple returns
                result[f'return_{period}d'] = data[price_column].pct_change(period)
                
                # Log returns
                result[f'log_return_{period}d'] = np.log(data[price_column] / data[price_column].shift(period))
                
                # Cumulative returns
                result[f'cum_return_{period}d'] = (1 + result[f'return_{period}d']).rolling(period).apply(np.prod) - 1
        
        logger.info(f"Created return features for {len(periods)} periods")
        return result
    
    def create_volatility_features(
        self,
        data: pd.DataFrame,
        price_column: str = 'close',
        windows: List[int] = [5, 10, 20, 50]
    ) -> pd.DataFrame:
        """
        Create volatility features.
        
        Args:
            data: Input DataFrame
            price_column: Price column to calculate volatility for
            windows: Volatility calculation windows
            
        Returns:
            DataFrame with volatility features
        """
        result = data.copy()
        
        if price_column in data.columns:
            # Calculate returns first
            returns = data[price_column].pct_change()
            
            for window in windows:
                # Rolling volatility
                result[f'volatility_{window}d'] = returns.rolling(window).std()
                
                # Realized volatility (sum of squared returns)
                result[f'realized_vol_{window}d'] = (returns ** 2).rolling(window).sum()
                
                # GARCH-like volatility (exponentially weighted)
                result[f'ewm_vol_{window}d'] = returns.ewm(span=window).std()
        
        logger.info(f"Created volatility features for {len(windows)} windows")
        return result
    
    def create_momentum_features(
        self,
        data: pd.DataFrame,
        price_column: str = 'close',
        periods: List[int] = [5, 10, 20, 50]
    ) -> pd.DataFrame:
        """
        Create momentum features.
        
        Args:
            data: Input DataFrame
            price_column: Price column to calculate momentum for
            periods: Momentum calculation periods
            
        Returns:
            DataFrame with momentum features
        """
        result = data.copy()
        
        if price_column in data.columns:
            for period in periods:
                # Price momentum
                result[f'momentum_{period}d'] = data[price_column] / data[price_column].shift(period) - 1
                
                # Rate of change
                result[f'roc_{period}d'] = (data[price_column] - data[price_column].shift(period)) / data[price_column].shift(period)
                
                # Relative strength
                gains = data[price_column].diff().where(data[price_column].diff() > 0, 0)
                losses = -data[price_column].diff().where(data[price_column].diff() < 0, 0)
                
                avg_gains = gains.rolling(period).mean()
                avg_losses = losses.rolling(period).mean()
                
                rs = avg_gains / avg_losses
                result[f'rsi_{period}d'] = 100 - (100 / (1 + rs))
        
        logger.info(f"Created momentum features for {len(periods)} periods")
        return result
    
    def create_target_variable(
        self,
        data: pd.DataFrame,
        price_column: str = 'close',
        target_type: str = 'return',
        forward_periods: int = 1,
        classification_threshold: Optional[float] = None
    ) -> pd.DataFrame:
        """
        Create target variable for ML models.
        
        Args:
            data: Input DataFrame
            price_column: Price column to use
            target_type: 'return', 'price', or 'direction'
            forward_periods: Number of periods to look forward
            classification_threshold: Threshold for classification (if target_type='direction')
            
        Returns:
            DataFrame with target variable
        """
        result = data.copy()
        
        if price_column in data.columns:
            if target_type == 'return':
                # Forward return
                result['target'] = data[price_column].pct_change(forward_periods).shift(-forward_periods)
            
            elif target_type == 'price':
                # Forward price
                result['target'] = data[price_column].shift(-forward_periods)
            
            elif target_type == 'direction':
                # Price direction (up/down)
                forward_return = data[price_column].pct_change(forward_periods).shift(-forward_periods)
                
                if classification_threshold is None:
                    classification_threshold = 0.0
                
                result['target'] = (forward_return > classification_threshold).astype(int)
            
            else:
                raise ValueError(f"Unsupported target_type: {target_type}")
        
        logger.info(f"Created {target_type} target variable with {forward_periods} forward periods")
        return result
    
    def engineer_all_features(
        self,
        data: pd.DataFrame,
        target_type: str = 'return',
        forward_periods: int = 1,
        include_technical: bool = True
    ) -> pd.DataFrame:
        """
        Engineer all features for ML model training.
        
        Args:
            data: Input OHLCV data
            target_type: Type of target variable
            forward_periods: Forward periods for target
            include_technical: Whether to include technical indicators
            
        Returns:
            DataFrame with all engineered features
        """
        logger.info("Engineering all features for ML model")
        
        result = data.copy()
        
        # Add technical indicators if requested
        if include_technical:
            result = self.technical_factors.calculate_all_factors(result)
        
        # Price columns for feature engineering
        price_columns = ['open', 'high', 'low', 'close']
        available_price_columns = [col for col in price_columns if col in result.columns]
        
        # Create lag features
        result = self.create_lag_features(result, available_price_columns + ['volume'] if 'volume' in result.columns else available_price_columns)
        
        # Create rolling features
        result = self.create_rolling_features(result, available_price_columns)
        
        # Create ratio features
        result = self.create_ratio_features(result, available_price_columns)
        
        # Create return features
        result = self.create_return_features(result)
        
        # Create volatility features
        result = self.create_volatility_features(result)
        
        # Create momentum features
        result = self.create_momentum_features(result)
        
        # Create target variable
        result = self.create_target_variable(result, target_type=target_type, forward_periods=forward_periods)
        
        # Remove rows with missing target
        result = result.dropna(subset=['target'])
        
        logger.info(f"Feature engineering completed. Final shape: {result.shape}")
        return result
    
    def select_features(
        self,
        data: pd.DataFrame,
        target_column: str = 'target',
        method: str = 'correlation',
        max_features: int = 50
    ) -> List[str]:
        """
        Select best features for model training.
        
        Args:
            data: Input DataFrame with features
            target_column: Target column name
            method: Feature selection method
            max_features: Maximum number of features to select
            
        Returns:
            List of selected feature names
        """
        feature_columns = [col for col in data.columns if col != target_column and col != 'timestamp']
        
        if method == 'correlation':
            # Select features based on correlation with target
            correlations = data[feature_columns].corrwith(data[target_column]).abs()
            selected_features = correlations.nlargest(max_features).index.tolist()
        
        elif method == 'variance':
            # Select features with highest variance
            variances = data[feature_columns].var()
            selected_features = variances.nlargest(max_features).index.tolist()
        
        else:
            # Default: use all features (limited by max_features)
            selected_features = feature_columns[:max_features]
        
        logger.info(f"Selected {len(selected_features)} features using {method} method")
        return selected_features


# Global feature engineer instance
_feature_engineer: Optional[FeatureEngineer] = None


def get_feature_engineer() -> FeatureEngineer:
    """Get the global feature engineer instance."""
    global _feature_engineer
    if _feature_engineer is None:
        _feature_engineer = FeatureEngineer()
    return _feature_engineer
