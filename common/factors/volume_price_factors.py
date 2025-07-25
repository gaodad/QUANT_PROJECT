"""
Volume-price factors for market analysis.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
from datetime import datetime

from config.logging import get_logger

logger = get_logger(__name__)


class VolumePriceFactors:
    """Volume-price factors calculation."""
    
    def __init__(self):
        """Initialize volume-price factors calculator."""
        logger.info("Initialized VolumePriceFactors")
    
    def calculate_volume_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate volume-based factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with volume factors
        """
        result = data.copy()
        
        if 'volume' not in data.columns:
            logger.warning("Volume column not found, skipping volume factors")
            return result
        
        # Volume moving averages
        result['volume_sma_5'] = data['volume'].rolling(5).mean()
        result['volume_sma_10'] = data['volume'].rolling(10).mean()
        result['volume_sma_20'] = data['volume'].rolling(20).mean()
        result['volume_sma_50'] = data['volume'].rolling(50).mean()
        
        # Volume ratios
        result['volume_ratio_5'] = data['volume'] / result['volume_sma_5']
        result['volume_ratio_10'] = data['volume'] / result['volume_sma_10']
        result['volume_ratio_20'] = data['volume'] / result['volume_sma_20']
        
        # Volume momentum
        result['volume_momentum_5'] = data['volume'] / data['volume'].shift(5)
        result['volume_momentum_10'] = data['volume'] / data['volume'].shift(10)
        
        # Volume rate of change
        result['volume_roc_5'] = data['volume'].pct_change(5)
        result['volume_roc_10'] = data['volume'].pct_change(10)
        
        # Volume standard deviation
        result['volume_std_5'] = data['volume'].rolling(5).std()
        result['volume_std_10'] = data['volume'].rolling(10).std()
        result['volume_std_20'] = data['volume'].rolling(20).std()
        
        # Volume coefficient of variation
        result['volume_cv_5'] = result['volume_std_5'] / result['volume_sma_5']
        result['volume_cv_10'] = result['volume_std_10'] / result['volume_sma_10']
        result['volume_cv_20'] = result['volume_std_20'] / result['volume_sma_20']
        
        logger.debug("Calculated volume factors")
        return result
    
    def calculate_price_volume_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate price-volume interaction factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with price-volume factors
        """
        result = data.copy()
        
        if not all(col in data.columns for col in ['close', 'volume']):
            logger.warning("Required columns not found, skipping price-volume factors")
            return result
        
        # Price-volume correlation
        result['pv_corr_5'] = data['close'].rolling(5).corr(data['volume'])
        result['pv_corr_10'] = data['close'].rolling(10).corr(data['volume'])
        result['pv_corr_20'] = data['close'].rolling(20).corr(data['volume'])
        
        # Volume-weighted price change
        price_change = data['close'].pct_change()
        result['vwpc_5'] = (price_change * data['volume']).rolling(5).sum() / data['volume'].rolling(5).sum()
        result['vwpc_10'] = (price_change * data['volume']).rolling(10).sum() / data['volume'].rolling(10).sum()
        
        # Price-volume trend
        result['pv_trend_5'] = (data['close'].rolling(5).mean() * data['volume'].rolling(5).mean()).pct_change()
        result['pv_trend_10'] = (data['close'].rolling(10).mean() * data['volume'].rolling(10).mean()).pct_change()
        
        # Volume-price ratio
        result['vp_ratio'] = data['volume'] / data['close']
        result['vp_ratio_sma_5'] = result['vp_ratio'].rolling(5).mean()
        result['vp_ratio_sma_10'] = result['vp_ratio'].rolling(10).mean()
        
        # Relative volume-price strength
        result['rvps_5'] = (data['volume'] / data['volume'].rolling(5).mean()) * (data['close'] / data['close'].rolling(5).mean())
        result['rvps_10'] = (data['volume'] / data['volume'].rolling(10).mean()) * (data['close'] / data['close'].rolling(10).mean())
        
        logger.debug("Calculated price-volume factors")
        return result
    
    def calculate_money_flow_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate money flow factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with money flow factors
        """
        result = data.copy()
        
        if not all(col in data.columns for col in ['high', 'low', 'close', 'volume']):
            logger.warning("Required columns not found, skipping money flow factors")
            return result
        
        # Typical price
        typical_price = (data['high'] + data['low'] + data['close']) / 3
        
        # Money flow
        money_flow = typical_price * data['volume']
        result['money_flow'] = money_flow
        
        # Money flow index (MFI)
        positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0)
        negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0)
        
        positive_flow_sum = positive_flow.rolling(14).sum()
        negative_flow_sum = negative_flow.rolling(14).sum()
        
        money_ratio = positive_flow_sum / negative_flow_sum
        result['mfi'] = 100 - (100 / (1 + money_ratio))
        
        # Chaikin money flow (CMF)
        if 'high' in data.columns and 'low' in data.columns:
            clv = ((data['close'] - data['low']) - (data['high'] - data['close'])) / (data['high'] - data['low'])
            clv = clv.fillna(0)  # Handle division by zero
            
            result['cmf_10'] = (clv * data['volume']).rolling(10).sum() / data['volume'].rolling(10).sum()
            result['cmf_20'] = (clv * data['volume']).rolling(20).sum() / data['volume'].rolling(20).sum()
        
        # Money flow momentum
        result['mf_momentum_5'] = money_flow.pct_change(5)
        result['mf_momentum_10'] = money_flow.pct_change(10)
        
        # Money flow moving averages
        result['mf_sma_5'] = money_flow.rolling(5).mean()
        result['mf_sma_10'] = money_flow.rolling(10).mean()
        result['mf_sma_20'] = money_flow.rolling(20).mean()
        
        # Money flow ratios
        result['mf_ratio_5'] = money_flow / result['mf_sma_5']
        result['mf_ratio_10'] = money_flow / result['mf_sma_10']
        
        logger.debug("Calculated money flow factors")
        return result
    
    def calculate_accumulation_distribution_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate accumulation/distribution factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with accumulation/distribution factors
        """
        result = data.copy()
        
        if not all(col in data.columns for col in ['high', 'low', 'close', 'volume']):
            logger.warning("Required columns not found, skipping A/D factors")
            return result
        
        # Accumulation/Distribution Line
        clv = ((data['close'] - data['low']) - (data['high'] - data['close'])) / (data['high'] - data['low'])
        clv = clv.fillna(0)
        
        ad_volume = clv * data['volume']
        result['ad_line'] = ad_volume.cumsum()
        
        # A/D oscillator
        result['ad_osc_3_10'] = result['ad_line'].ewm(span=3).mean() - result['ad_line'].ewm(span=10).mean()
        result['ad_osc_5_20'] = result['ad_line'].ewm(span=5).mean() - result['ad_line'].ewm(span=20).mean()
        
        # A/D momentum
        result['ad_momentum_5'] = result['ad_line'].pct_change(5)
        result['ad_momentum_10'] = result['ad_line'].pct_change(10)
        
        # Williams A/D
        williams_ad = data['close'].diff() * data['volume']
        result['williams_ad'] = williams_ad.cumsum()
        
        # Volume-weighted A/D
        result['vwad'] = (ad_volume / data['volume']).rolling(10).mean()
        
        logger.debug("Calculated accumulation/distribution factors")
        return result
    
    def calculate_volume_profile_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate volume profile factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with volume profile factors
        """
        result = data.copy()
        
        if not all(col in data.columns for col in ['high', 'low', 'close', 'volume']):
            logger.warning("Required columns not found, skipping volume profile factors")
            return result
        
        # Volume at price levels (simplified)
        price_range = data['high'] - data['low']
        avg_price = (data['high'] + data['low'] + data['close']) / 3
        
        # Volume distribution
        result['volume_at_high'] = data['volume'] * ((data['close'] - data['low']) / price_range)
        result['volume_at_low'] = data['volume'] * ((data['high'] - data['close']) / price_range)
        
        # Volume-weighted average price (VWAP)
        typical_price = (data['high'] + data['low'] + data['close']) / 3
        vwap_num = (typical_price * data['volume']).rolling(20).sum()
        vwap_den = data['volume'].rolling(20).sum()
        result['vwap_20'] = vwap_num / vwap_den
        
        # VWAP bands
        vwap_std = ((typical_price - result['vwap_20']) ** 2 * data['volume']).rolling(20).sum() / vwap_den
        vwap_std = np.sqrt(vwap_std)
        
        result['vwap_upper'] = result['vwap_20'] + vwap_std
        result['vwap_lower'] = result['vwap_20'] - vwap_std
        
        # VWAP position
        result['vwap_position'] = (data['close'] - result['vwap_lower']) / (result['vwap_upper'] - result['vwap_lower'])
        
        # Volume-weighted momentum
        result['vw_momentum_5'] = ((data['close'].pct_change() * data['volume']).rolling(5).sum() / 
                                  data['volume'].rolling(5).sum())
        result['vw_momentum_10'] = ((data['close'].pct_change() * data['volume']).rolling(10).sum() / 
                                   data['volume'].rolling(10).sum())
        
        logger.debug("Calculated volume profile factors")
        return result
    
    def calculate_all_volume_price_factors(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all volume-price factors.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            DataFrame with all volume-price factors
        """
        logger.info("Calculating all volume-price factors")
        
        result = data.copy()
        
        # Calculate all factor categories
        result = self.calculate_volume_factors(result)
        result = self.calculate_price_volume_factors(result)
        result = self.calculate_money_flow_factors(result)
        result = self.calculate_accumulation_distribution_factors(result)
        result = self.calculate_volume_profile_factors(result)
        
        logger.info(f"Calculated {len(result.columns) - len(data.columns)} volume-price factors")
        return result
    
    def get_factor_names(self) -> List[str]:
        """Get list of all volume-price factor names."""
        return [
            # Volume factors
            'volume_sma_5', 'volume_sma_10', 'volume_sma_20', 'volume_sma_50',
            'volume_ratio_5', 'volume_ratio_10', 'volume_ratio_20',
            'volume_momentum_5', 'volume_momentum_10',
            'volume_roc_5', 'volume_roc_10',
            'volume_std_5', 'volume_std_10', 'volume_std_20',
            'volume_cv_5', 'volume_cv_10', 'volume_cv_20',
            
            # Price-volume factors
            'pv_corr_5', 'pv_corr_10', 'pv_corr_20',
            'vwpc_5', 'vwpc_10',
            'pv_trend_5', 'pv_trend_10',
            'vp_ratio', 'vp_ratio_sma_5', 'vp_ratio_sma_10',
            'rvps_5', 'rvps_10',
            
            # Money flow factors
            'money_flow', 'mfi', 'cmf_10', 'cmf_20',
            'mf_momentum_5', 'mf_momentum_10',
            'mf_sma_5', 'mf_sma_10', 'mf_sma_20',
            'mf_ratio_5', 'mf_ratio_10',
            
            # A/D factors
            'ad_line', 'ad_osc_3_10', 'ad_osc_5_20',
            'ad_momentum_5', 'ad_momentum_10',
            'williams_ad', 'vwad',
            
            # Volume profile factors
            'volume_at_high', 'volume_at_low',
            'vwap_20', 'vwap_upper', 'vwap_lower', 'vwap_position',
            'vw_momentum_5', 'vw_momentum_10'
        ]


# Global volume-price factors instance
_volume_price_factors: Optional[VolumePriceFactors] = None


def get_volume_price_factors() -> VolumePriceFactors:
    """Get the global volume-price factors instance."""
    global _volume_price_factors
    if _volume_price_factors is None:
        _volume_price_factors = VolumePriceFactors()
    return _volume_price_factors
