"""
Factor analysis module for quantitative trading.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from scipy import stats
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans

from config.logging import get_logger
from common.factors.technical_factors import TechnicalFactors
from common.database.clickhouse_client import get_client as get_db_client

logger = get_logger(__name__)


class FactorAnalyzer:
    """Factor analysis and evaluation toolkit."""
    
    def __init__(self):
        """Initialize the factor analyzer."""
        self.technical_factors = TechnicalFactors()
        self.db_client = get_db_client()
        self.scaler = StandardScaler()
        
        logger.info("Initialized FactorAnalyzer")
    
    def calculate_factor_returns(
        self,
        factor_data: pd.DataFrame,
        price_data: pd.DataFrame,
        forward_periods: int = 1
    ) -> pd.DataFrame:
        """
        Calculate factor returns for analysis.
        
        Args:
            factor_data: DataFrame with factor values
            price_data: DataFrame with price data
            forward_periods: Number of periods to look forward for returns
            
        Returns:
            DataFrame with factor returns
        """
        logger.info(f"Calculating factor returns with {forward_periods} forward periods")
        
        # Calculate forward returns
        returns = price_data['close'].pct_change(forward_periods).shift(-forward_periods)
        
        # Merge factor data with returns
        result = factor_data.copy()
        result['forward_return'] = returns
        
        # Remove rows with missing returns
        result = result.dropna(subset=['forward_return'])
        
        logger.info(f"Calculated factor returns for {len(result)} observations")
        return result
    
    def factor_ic_analysis(
        self,
        factor_data: pd.DataFrame,
        method: str = 'pearson'
    ) -> Dict[str, float]:
        """
        Calculate Information Coefficient (IC) for factors.
        
        Args:
            factor_data: DataFrame with factors and forward returns
            method: Correlation method ('pearson', 'spearman', 'kendall')
            
        Returns:
            Dictionary with IC values for each factor
        """
        logger.info(f"Calculating IC analysis using {method} correlation")
        
        if 'forward_return' not in factor_data.columns:
            raise ValueError("forward_return column is required for IC analysis")
        
        ic_results = {}
        factor_columns = [col for col in factor_data.columns 
                         if col not in ['timestamp', 'symbol', 'forward_return']]
        
        for factor in factor_columns:
            try:
                if method == 'pearson':
                    ic, p_value = stats.pearsonr(
                        factor_data[factor].dropna(),
                        factor_data.loc[factor_data[factor].notna(), 'forward_return']
                    )
                elif method == 'spearman':
                    ic, p_value = stats.spearmanr(
                        factor_data[factor].dropna(),
                        factor_data.loc[factor_data[factor].notna(), 'forward_return']
                    )
                else:
                    ic, p_value = stats.kendalltau(
                        factor_data[factor].dropna(),
                        factor_data.loc[factor_data[factor].notna(), 'forward_return']
                    )
                
                ic_results[factor] = {
                    'ic': ic,
                    'p_value': p_value,
                    'abs_ic': abs(ic),
                    'significant': p_value < 0.05
                }
                
            except Exception as e:
                logger.warning(f"Failed to calculate IC for {factor}: {e}")
                ic_results[factor] = {
                    'ic': 0.0,
                    'p_value': 1.0,
                    'abs_ic': 0.0,
                    'significant': False
                }
        
        logger.info(f"Completed IC analysis for {len(ic_results)} factors")
        return ic_results
    
    def factor_turnover_analysis(
        self,
        factor_data: pd.DataFrame,
        quantiles: int = 5
    ) -> Dict[str, float]:
        """
        Analyze factor turnover (stability).
        
        Args:
            factor_data: DataFrame with factor values over time
            quantiles: Number of quantiles for analysis
            
        Returns:
            Dictionary with turnover metrics for each factor
        """
        logger.info(f"Calculating factor turnover analysis with {quantiles} quantiles")
        
        turnover_results = {}
        factor_columns = [col for col in factor_data.columns 
                         if col not in ['timestamp', 'symbol', 'forward_return']]
        
        for factor in factor_columns:
            try:
                # Sort data by timestamp
                sorted_data = factor_data.sort_values('timestamp')
                
                # Calculate quantile ranks
                sorted_data[f'{factor}_rank'] = sorted_data.groupby('timestamp')[factor].rank(
                    method='first', pct=True
                )
                
                # Assign quantiles
                sorted_data[f'{factor}_quantile'] = pd.cut(
                    sorted_data[f'{factor}_rank'],
                    bins=quantiles,
                    labels=range(1, quantiles + 1),
                    include_lowest=True
                )
                
                # Calculate turnover between periods
                turnover_rates = []
                timestamps = sorted(sorted_data['timestamp'].unique())
                
                for i in range(1, len(timestamps)):
                    prev_period = sorted_data[sorted_data['timestamp'] == timestamps[i-1]]
                    curr_period = sorted_data[sorted_data['timestamp'] == timestamps[i]]
                    
                    # Find common symbols
                    common_symbols = set(prev_period['symbol']) & set(curr_period['symbol'])
                    
                    if len(common_symbols) > 0:
                        prev_quantiles = prev_period[prev_period['symbol'].isin(common_symbols)].set_index('symbol')[f'{factor}_quantile']
                        curr_quantiles = curr_period[curr_period['symbol'].isin(common_symbols)].set_index('symbol')[f'{factor}_quantile']
                        
                        # Calculate turnover rate
                        changed = (prev_quantiles != curr_quantiles).sum()
                        total = len(common_symbols)
                        turnover_rate = changed / total if total > 0 else 0
                        turnover_rates.append(turnover_rate)
                
                avg_turnover = np.mean(turnover_rates) if turnover_rates else 0
                turnover_results[factor] = avg_turnover
                
            except Exception as e:
                logger.warning(f"Failed to calculate turnover for {factor}: {e}")
                turnover_results[factor] = 0.0
        
        logger.info(f"Completed turnover analysis for {len(turnover_results)} factors")
        return turnover_results
    
    def factor_pca_analysis(
        self,
        factor_data: pd.DataFrame,
        n_components: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform PCA analysis on factors.
        
        Args:
            factor_data: DataFrame with factor values
            n_components: Number of principal components
            
        Returns:
            Dictionary with PCA results
        """
        logger.info("Performing PCA analysis on factors")
        
        factor_columns = [col for col in factor_data.columns 
                         if col not in ['timestamp', 'symbol', 'forward_return']]
        
        # Prepare data for PCA
        factor_matrix = factor_data[factor_columns].fillna(0)
        
        # Standardize the data
        factor_matrix_scaled = self.scaler.fit_transform(factor_matrix)
        
        # Perform PCA
        if n_components is None:
            n_components = min(len(factor_columns), factor_matrix.shape[0] // 2)
        
        pca = PCA(n_components=n_components)
        principal_components = pca.fit_transform(factor_matrix_scaled)
        
        # Create results
        results = {
            'explained_variance_ratio': pca.explained_variance_ratio_,
            'cumulative_variance_ratio': np.cumsum(pca.explained_variance_ratio_),
            'components': pca.components_,
            'feature_names': factor_columns,
            'principal_components': principal_components,
            'n_components': n_components
        }
        
        # Factor loadings
        loadings = pd.DataFrame(
            pca.components_.T,
            columns=[f'PC{i+1}' for i in range(n_components)],
            index=factor_columns
        )
        results['loadings'] = loadings
        
        logger.info(f"PCA analysis completed. Explained variance: {pca.explained_variance_ratio_[:3]}")
        return results
    
    def factor_clustering(
        self,
        factor_data: pd.DataFrame,
        n_clusters: int = 5,
        method: str = 'kmeans'
    ) -> Dict[str, Any]:
        """
        Cluster factors based on their characteristics.
        
        Args:
            factor_data: DataFrame with factor values
            n_clusters: Number of clusters
            method: Clustering method ('kmeans')
            
        Returns:
            Dictionary with clustering results
        """
        logger.info(f"Performing factor clustering with {n_clusters} clusters using {method}")
        
        factor_columns = [col for col in factor_data.columns 
                         if col not in ['timestamp', 'symbol', 'forward_return']]
        
        # Prepare correlation matrix
        correlation_matrix = factor_data[factor_columns].corr().fillna(0)
        
        if method == 'kmeans':
            # Use correlation matrix for clustering
            kmeans = KMeans(n_clusters=n_clusters, random_state=42)
            cluster_labels = kmeans.fit_predict(correlation_matrix)
            
            # Create cluster mapping
            factor_clusters = {}
            for i, factor in enumerate(factor_columns):
                factor_clusters[factor] = int(cluster_labels[i])
            
            results = {
                'cluster_labels': cluster_labels,
                'factor_clusters': factor_clusters,
                'cluster_centers': kmeans.cluster_centers_,
                'inertia': kmeans.inertia_
            }
        else:
            raise ValueError(f"Unsupported clustering method: {method}")
        
        logger.info(f"Factor clustering completed. Clusters: {set(cluster_labels)}")
        return results
    
    def generate_factor_report(
        self,
        factor_data: pd.DataFrame,
        price_data: pd.DataFrame,
        forward_periods: int = 1
    ) -> Dict[str, Any]:
        """
        Generate comprehensive factor analysis report.
        
        Args:
            factor_data: DataFrame with factor values
            price_data: DataFrame with price data
            forward_periods: Number of periods for forward returns
            
        Returns:
            Dictionary with complete factor analysis results
        """
        logger.info("Generating comprehensive factor analysis report")
        
        # Calculate factor returns
        factor_returns = self.calculate_factor_returns(
            factor_data, price_data, forward_periods
        )
        
        # IC Analysis
        ic_results = self.factor_ic_analysis(factor_returns)
        
        # Turnover Analysis
        turnover_results = self.factor_turnover_analysis(factor_data)
        
        # PCA Analysis
        pca_results = self.factor_pca_analysis(factor_data)
        
        # Clustering Analysis
        clustering_results = self.factor_clustering(factor_data)
        
        # Summary statistics
        factor_columns = [col for col in factor_data.columns 
                         if col not in ['timestamp', 'symbol', 'forward_return']]
        
        summary_stats = {}
        for factor in factor_columns:
            stats_dict = {
                'mean': factor_data[factor].mean(),
                'std': factor_data[factor].std(),
                'min': factor_data[factor].min(),
                'max': factor_data[factor].max(),
                'skewness': factor_data[factor].skew(),
                'kurtosis': factor_data[factor].kurtosis(),
                'missing_ratio': factor_data[factor].isnull().mean()
            }
            summary_stats[factor] = stats_dict
        
        report = {
            'summary_statistics': summary_stats,
            'ic_analysis': ic_results,
            'turnover_analysis': turnover_results,
            'pca_analysis': pca_results,
            'clustering_analysis': clustering_results,
            'data_info': {
                'total_observations': len(factor_data),
                'total_factors': len(factor_columns),
                'date_range': {
                    'start': factor_data['timestamp'].min(),
                    'end': factor_data['timestamp'].max()
                }
            }
        }
        
        logger.info("Factor analysis report generated successfully")
        return report


# Global analyzer instance
_analyzer: Optional[FactorAnalyzer] = None


def get_analyzer() -> FactorAnalyzer:
    """Get the global factor analyzer instance."""
    global _analyzer
    if _analyzer is None:
        _analyzer = FactorAnalyzer()
    return _analyzer
