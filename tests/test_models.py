"""
Unit tests for machine learning models.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime
from unittest.mock import Mock, patch
from sklearn.ensemble import RandomForestRegressor

from common.models.ml_models import MLModelManager, get_model_manager
from common.models.feature_engineering import FeatureEngineer, get_feature_engineer


class TestMLModelManager:
    """Test cases for MLModelManager."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.model_manager = MLModelManager()
        
        # Create sample data
        np.random.seed(42)
        self.sample_data = pd.DataFrame({
            'feature1': np.random.normal(0, 1, 100),
            'feature2': np.random.normal(0, 1, 100),
            'feature3': np.random.normal(0, 1, 100),
            'target': np.random.normal(0, 1, 100)
        })
    
    def test_initialization(self):
        """Test model manager initialization."""
        assert self.model_manager is not None
        assert hasattr(self.model_manager, 'models')
        assert hasattr(self.model_manager, 'scalers')
        assert hasattr(self.model_manager, 'model_metadata')
    
    def test_create_regression_model(self):
        """Test regression model creation."""
        # Test Random Forest
        rf_model = self.model_manager.create_regression_model('random_forest')
        assert isinstance(rf_model, RandomForestRegressor)
        
        # Test Linear Regression
        lr_model = self.model_manager.create_regression_model('linear')
        assert lr_model is not None
        
        # Test invalid model type
        with pytest.raises(ValueError):
            self.model_manager.create_regression_model('invalid_type')
    
    def test_create_classification_model(self):
        """Test classification model creation."""
        # Test Random Forest
        rf_model = self.model_manager.create_classification_model('random_forest')
        assert rf_model is not None
        
        # Test Logistic Regression
        lr_model = self.model_manager.create_classification_model('logistic')
        assert lr_model is not None
        
        # Test invalid model type
        with pytest.raises(ValueError):
            self.model_manager.create_classification_model('invalid_type')
    
    def test_prepare_features(self):
        """Test feature preparation."""
        X, y, feature_names = self.model_manager.prepare_features(
            self.sample_data, 'target'
        )
        
        assert X.shape[0] == len(self.sample_data)
        assert X.shape[1] == 3  # 3 feature columns
        assert len(y) == len(self.sample_data)
        assert len(feature_names) == 3
        assert 'target' not in feature_names
    
    def test_train_regression_model(self):
        """Test regression model training."""
        result = self.model_manager.train_model(
            model_name='test_regression',
            data=self.sample_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression',
            test_size=0.2
        )
        
        assert 'model_name' in result
        assert 'train_score' in result
        assert 'test_score' in result
        assert 'feature_importance' in result
        assert 'test_regression' in self.model_manager.models
        assert 'test_regression' in self.model_manager.model_metadata
    
    def test_train_classification_model(self):
        """Test classification model training."""
        # Create binary classification target
        classification_data = self.sample_data.copy()
        classification_data['target'] = (classification_data['target'] > 0).astype(int)
        
        result = self.model_manager.train_model(
            model_name='test_classification',
            data=classification_data,
            target_column='target',
            model_type='random_forest',
            task_type='classification',
            test_size=0.2
        )
        
        assert 'model_name' in result
        assert 'train_score' in result
        assert 'test_score' in result
        assert 'test_classification' in self.model_manager.models
    
    def test_predict(self):
        """Test model prediction."""
        # Train a model first
        self.model_manager.train_model(
            model_name='test_predict',
            data=self.sample_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression'
        )
        
        # Make predictions
        predictions = self.model_manager.predict('test_predict', self.sample_data)
        
        assert len(predictions) == len(self.sample_data)
        assert isinstance(predictions, np.ndarray)
    
    def test_save_and_load_model(self):
        """Test model saving and loading."""
        # Train a model
        self.model_manager.train_model(
            model_name='test_save_load',
            data=self.sample_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression'
        )
        
        # Save model
        filepath = self.model_manager.save_model('test_save_load')
        assert filepath is not None
        
        # Create new manager and load model
        new_manager = MLModelManager()
        new_manager.load_model('loaded_model', filepath)
        
        assert 'loaded_model' in new_manager.models
        assert 'loaded_model' in new_manager.model_metadata
    
    def test_get_model_info(self):
        """Test model info retrieval."""
        # Train a model first
        self.model_manager.train_model(
            model_name='test_info',
            data=self.sample_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression'
        )
        
        info = self.model_manager.get_model_info('test_info')
        
        assert 'model_type' in info
        assert 'task_type' in info
        assert 'feature_names' in info
        assert 'trained_at' in info
    
    def test_list_models(self):
        """Test model listing."""
        # Initially empty
        models = self.model_manager.list_models()
        initial_count = len(models)
        
        # Train a model
        self.model_manager.train_model(
            model_name='test_list',
            data=self.sample_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression'
        )
        
        # Check list
        models = self.model_manager.list_models()
        assert len(models) == initial_count + 1
        assert 'test_list' in models
    
    def test_get_model_manager_singleton(self):
        """Test that get_model_manager returns singleton instance."""
        manager1 = get_model_manager()
        manager2 = get_model_manager()
        assert manager1 is manager2


class TestFeatureEngineer:
    """Test cases for FeatureEngineer."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.feature_engineer = FeatureEngineer()
        
        # Create sample OHLCV data
        dates = pd.date_range('2023-01-01', periods=50, freq='D')
        np.random.seed(42)
        
        prices = [100]
        for _ in range(49):
            prices.append(prices[-1] * (1 + np.random.normal(0, 0.02)))
        
        self.sample_data = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p * 1.02 for p in prices],
            'low': [p * 0.98 for p in prices],
            'close': prices,
            'volume': np.random.randint(1000, 10000, 50)
        })
    
    def test_initialization(self):
        """Test feature engineer initialization."""
        assert self.feature_engineer is not None
        assert hasattr(self.feature_engineer, 'technical_factors')
    
    def test_create_lag_features(self):
        """Test lag feature creation."""
        result = self.feature_engineer.create_lag_features(
            self.sample_data, ['close'], [1, 2, 3]
        )
        
        assert 'close_lag_1' in result.columns
        assert 'close_lag_2' in result.columns
        assert 'close_lag_3' in result.columns
        assert len(result) == len(self.sample_data)
    
    def test_create_rolling_features(self):
        """Test rolling feature creation."""
        result = self.feature_engineer.create_rolling_features(
            self.sample_data, ['close'], [5, 10], ['mean', 'std']
        )
        
        assert 'close_rolling_5_mean' in result.columns
        assert 'close_rolling_5_std' in result.columns
        assert 'close_rolling_10_mean' in result.columns
        assert 'close_rolling_10_std' in result.columns
    
    def test_create_ratio_features(self):
        """Test ratio feature creation."""
        result = self.feature_engineer.create_ratio_features(self.sample_data)
        
        assert 'high_low_ratio' in result.columns
        assert 'close_open_ratio' in result.columns
        assert 'volume_price_ratio' in result.columns
    
    def test_create_return_features(self):
        """Test return feature creation."""
        result = self.feature_engineer.create_return_features(
            self.sample_data, periods=[1, 2, 5]
        )
        
        assert 'return_1d' in result.columns
        assert 'return_2d' in result.columns
        assert 'return_5d' in result.columns
        assert 'log_return_1d' in result.columns
    
    def test_create_volatility_features(self):
        """Test volatility feature creation."""
        result = self.feature_engineer.create_volatility_features(
            self.sample_data, windows=[5, 10]
        )
        
        assert 'volatility_5d' in result.columns
        assert 'volatility_10d' in result.columns
        assert 'realized_vol_5d' in result.columns
    
    def test_create_momentum_features(self):
        """Test momentum feature creation."""
        result = self.feature_engineer.create_momentum_features(
            self.sample_data, periods=[5, 10]
        )
        
        assert 'momentum_5d' in result.columns
        assert 'momentum_10d' in result.columns
        assert 'roc_5d' in result.columns
        assert 'rsi_5d' in result.columns
    
    def test_create_target_variable(self):
        """Test target variable creation."""
        # Test return target
        result = self.feature_engineer.create_target_variable(
            self.sample_data, target_type='return', forward_periods=1
        )
        assert 'target' in result.columns
        
        # Test direction target
        result = self.feature_engineer.create_target_variable(
            self.sample_data, target_type='direction', forward_periods=1
        )
        assert 'target' in result.columns
        assert result['target'].dtype == int
    
    def test_engineer_all_features(self):
        """Test comprehensive feature engineering."""
        result = self.feature_engineer.engineer_all_features(
            self.sample_data, target_type='return', forward_periods=1
        )
        
        # Should have many more columns than original
        assert len(result.columns) > len(self.sample_data.columns)
        assert 'target' in result.columns
        
        # Should have fewer rows due to NaN removal
        assert len(result) <= len(self.sample_data)
    
    def test_select_features(self):
        """Test feature selection."""
        # First engineer features
        engineered_data = self.feature_engineer.engineer_all_features(
            self.sample_data, target_type='return', forward_periods=1
        )
        
        # Select features
        selected_features = self.feature_engineer.select_features(
            engineered_data, max_features=10
        )
        
        assert isinstance(selected_features, list)
        assert len(selected_features) <= 10
        assert 'target' not in selected_features
        assert 'timestamp' not in selected_features
    
    def test_get_feature_engineer_singleton(self):
        """Test that get_feature_engineer returns singleton instance."""
        engineer1 = get_feature_engineer()
        engineer2 = get_feature_engineer()
        assert engineer1 is engineer2


class TestModelIntegration:
    """Integration tests for ML models and feature engineering."""
    
    def test_end_to_end_ml_workflow(self):
        """Test complete ML workflow from feature engineering to prediction."""
        # Create sample data
        dates = pd.date_range('2023-01-01', periods=100, freq='D')
        np.random.seed(42)
        
        prices = [100]
        for _ in range(99):
            prices.append(prices[-1] * (1 + np.random.normal(0, 0.02)))
        
        sample_data = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p * 1.02 for p in prices],
            'low': [p * 0.98 for p in prices],
            'close': prices,
            'volume': np.random.randint(1000, 10000, 100)
        })
        
        # Feature engineering
        feature_engineer = FeatureEngineer()
        engineered_data = feature_engineer.engineer_all_features(
            sample_data, target_type='return', forward_periods=1, include_technical=False
        )
        
        # Model training
        model_manager = MLModelManager()
        result = model_manager.train_model(
            model_name='integration_test',
            data=engineered_data,
            target_column='target',
            model_type='random_forest',
            task_type='regression'
        )
        
        # Prediction
        predictions = model_manager.predict('integration_test', engineered_data)
        
        # Verify workflow
        assert len(engineered_data.columns) > len(sample_data.columns)
        assert 'train_score' in result
        assert 'test_score' in result
        assert len(predictions) == len(engineered_data)


if __name__ == "__main__":
    pytest.main([__file__])
