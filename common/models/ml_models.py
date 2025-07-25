"""
Machine learning models for quantitative trading predictions.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Union
from datetime import datetime
import pickle
import joblib
from pathlib import Path

from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.svm import SVR, SVC
from sklearn.metrics import mean_squared_error, accuracy_score, classification_report
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.preprocessing import StandardScaler, LabelEncoder

from config.settings_simple import get_settings
from config.logging import get_logger

logger = get_logger(__name__)


class MLModelManager:
    """Machine learning model manager for trading predictions."""
    
    def __init__(self):
        """Initialize the ML model manager."""
        self.settings = get_settings()
        self.models: Dict[str, Any] = {}
        self.scalers: Dict[str, StandardScaler] = {}
        self.encoders: Dict[str, LabelEncoder] = {}
        self.model_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Model directory
        self.model_dir = Path(self.settings.models_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info("Initialized MLModelManager")
    
    def create_regression_model(
        self,
        model_type: str = 'random_forest',
        **kwargs
    ) -> Any:
        """
        Create a regression model.
        
        Args:
            model_type: Type of model ('random_forest', 'linear', 'svr')
            **kwargs: Model parameters
            
        Returns:
            Initialized model
        """
        if model_type == 'random_forest':
            model = RandomForestRegressor(
                n_estimators=kwargs.get('n_estimators', 100),
                max_depth=kwargs.get('max_depth', None),
                random_state=kwargs.get('random_state', 42),
                n_jobs=kwargs.get('n_jobs', -1)
            )
        elif model_type == 'linear':
            model = LinearRegression()
        elif model_type == 'svr':
            model = SVR(
                kernel=kwargs.get('kernel', 'rbf'),
                C=kwargs.get('C', 1.0),
                gamma=kwargs.get('gamma', 'scale')
            )
        else:
            raise ValueError(f"Unsupported regression model type: {model_type}")
        
        logger.info(f"Created {model_type} regression model")
        return model
    
    def create_classification_model(
        self,
        model_type: str = 'random_forest',
        **kwargs
    ) -> Any:
        """
        Create a classification model.
        
        Args:
            model_type: Type of model ('random_forest', 'logistic', 'svc')
            **kwargs: Model parameters
            
        Returns:
            Initialized model
        """
        if model_type == 'random_forest':
            model = RandomForestClassifier(
                n_estimators=kwargs.get('n_estimators', 100),
                max_depth=kwargs.get('max_depth', None),
                random_state=kwargs.get('random_state', 42),
                n_jobs=kwargs.get('n_jobs', -1)
            )
        elif model_type == 'logistic':
            model = LogisticRegression(
                random_state=kwargs.get('random_state', 42),
                max_iter=kwargs.get('max_iter', 1000)
            )
        elif model_type == 'svc':
            model = SVC(
                kernel=kwargs.get('kernel', 'rbf'),
                C=kwargs.get('C', 1.0),
                gamma=kwargs.get('gamma', 'scale'),
                random_state=kwargs.get('random_state', 42)
            )
        else:
            raise ValueError(f"Unsupported classification model type: {model_type}")
        
        logger.info(f"Created {model_type} classification model")
        return model
    
    def prepare_features(
        self,
        data: pd.DataFrame,
        target_column: str,
        feature_columns: Optional[List[str]] = None,
        scale_features: bool = True
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        Prepare features and target for model training.
        
        Args:
            data: Input DataFrame
            target_column: Name of target column
            feature_columns: List of feature columns (if None, use all except target)
            scale_features: Whether to scale features
            
        Returns:
            Tuple of (features, target, feature_names)
        """
        # Select feature columns
        if feature_columns is None:
            feature_columns = [col for col in data.columns if col != target_column]
        
        # Extract features and target
        X = data[feature_columns].fillna(0).values
        y = data[target_column].fillna(0).values
        
        # Scale features if requested
        if scale_features:
            scaler_key = f"scaler_{hash(str(feature_columns))}"
            if scaler_key not in self.scalers:
                self.scalers[scaler_key] = StandardScaler()
                X = self.scalers[scaler_key].fit_transform(X)
            else:
                X = self.scalers[scaler_key].transform(X)
        
        logger.info(f"Prepared features: {X.shape}, target: {y.shape}")
        return X, y, feature_columns
    
    def train_model(
        self,
        model_name: str,
        data: pd.DataFrame,
        target_column: str,
        model_type: str = 'random_forest',
        task_type: str = 'regression',
        feature_columns: Optional[List[str]] = None,
        test_size: float = 0.2,
        **model_kwargs
    ) -> Dict[str, Any]:
        """
        Train a machine learning model.
        
        Args:
            model_name: Name to save the model
            data: Training data
            target_column: Target column name
            model_type: Type of model
            task_type: 'regression' or 'classification'
            feature_columns: Feature columns to use
            test_size: Test set size
            **model_kwargs: Model parameters
            
        Returns:
            Training results
        """
        logger.info(f"Training {task_type} model: {model_name}")
        
        # Prepare features
        X, y, feature_names = self.prepare_features(
            data, target_column, feature_columns
        )
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )
        
        # Create model
        if task_type == 'regression':
            model = self.create_regression_model(model_type, **model_kwargs)
        else:
            model = self.create_classification_model(model_type, **model_kwargs)
        
        # Train model
        model.fit(X_train, y_train)
        
        # Make predictions
        y_pred_train = model.predict(X_train)
        y_pred_test = model.predict(X_test)
        
        # Calculate metrics
        if task_type == 'regression':
            train_score = mean_squared_error(y_train, y_pred_train)
            test_score = mean_squared_error(y_test, y_pred_test)
            score_name = 'MSE'
        else:
            train_score = accuracy_score(y_train, y_pred_train)
            test_score = accuracy_score(y_test, y_pred_test)
            score_name = 'Accuracy'
        
        # Store model and metadata
        self.models[model_name] = model
        self.model_metadata[model_name] = {
            'model_type': model_type,
            'task_type': task_type,
            'feature_names': feature_names,
            'target_column': target_column,
            'train_score': train_score,
            'test_score': test_score,
            'score_name': score_name,
            'trained_at': datetime.now(),
            'data_shape': data.shape
        }
        
        results = {
            'model_name': model_name,
            'train_score': train_score,
            'test_score': test_score,
            'score_name': score_name,
            'feature_importance': self._get_feature_importance(model, feature_names)
        }
        
        logger.info(f"Model trained successfully. {score_name} - Train: {train_score:.4f}, Test: {test_score:.4f}")
        return results
    
    def _get_feature_importance(
        self,
        model: Any,
        feature_names: List[str]
    ) -> Optional[Dict[str, float]]:
        """Get feature importance from model."""
        try:
            if hasattr(model, 'feature_importances_'):
                importance = model.feature_importances_
                return dict(zip(feature_names, importance))
            elif hasattr(model, 'coef_'):
                importance = np.abs(model.coef_).flatten()
                return dict(zip(feature_names, importance))
        except Exception as e:
            logger.warning(f"Could not extract feature importance: {e}")
        
        return None
    
    def predict(
        self,
        model_name: str,
        data: pd.DataFrame
    ) -> np.ndarray:
        """
        Make predictions using a trained model.
        
        Args:
            model_name: Name of the trained model
            data: Input data for prediction
            
        Returns:
            Predictions array
        """
        if model_name not in self.models:
            raise ValueError(f"Model {model_name} not found")
        
        model = self.models[model_name]
        metadata = self.model_metadata[model_name]
        
        # Prepare features
        X, _, _ = self.prepare_features(
            data, 
            metadata['target_column'],
            metadata['feature_names'],
            scale_features=True
        )
        
        # Make predictions
        predictions = model.predict(X)
        
        logger.debug(f"Made {len(predictions)} predictions with model {model_name}")
        return predictions
    
    def save_model(self, model_name: str, filepath: Optional[str] = None) -> str:
        """
        Save a trained model to disk.
        
        Args:
            model_name: Name of the model to save
            filepath: Optional custom filepath
            
        Returns:
            Path where model was saved
        """
        if model_name not in self.models:
            raise ValueError(f"Model {model_name} not found")
        
        if filepath is None:
            filepath = self.model_dir / f"{model_name}.joblib"
        
        # Save model and metadata
        model_data = {
            'model': self.models[model_name],
            'metadata': self.model_metadata[model_name],
            'scalers': {k: v for k, v in self.scalers.items()},
            'encoders': {k: v for k, v in self.encoders.items()}
        }
        
        joblib.dump(model_data, filepath)
        logger.info(f"Model {model_name} saved to {filepath}")
        
        return str(filepath)
    
    def load_model(self, model_name: str, filepath: str) -> None:
        """
        Load a trained model from disk.
        
        Args:
            model_name: Name to assign to the loaded model
            filepath: Path to the model file
        """
        model_data = joblib.load(filepath)
        
        self.models[model_name] = model_data['model']
        self.model_metadata[model_name] = model_data['metadata']
        self.scalers.update(model_data.get('scalers', {}))
        self.encoders.update(model_data.get('encoders', {}))
        
        logger.info(f"Model {model_name} loaded from {filepath}")
    
    def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """Get information about a trained model."""
        if model_name not in self.models:
            raise ValueError(f"Model {model_name} not found")
        
        return self.model_metadata[model_name].copy()
    
    def list_models(self) -> List[str]:
        """List all trained models."""
        return list(self.models.keys())


# Global model manager instance
_model_manager: Optional[MLModelManager] = None


def get_model_manager() -> MLModelManager:
    """Get the global ML model manager instance."""
    global _model_manager
    if _model_manager is None:
        _model_manager = MLModelManager()
    return _model_manager
