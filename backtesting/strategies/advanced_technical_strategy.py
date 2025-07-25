"""
Advanced technical analysis strategy using multiple indicators.
"""

import backtrader as bt
import numpy as np
from typing import Dict, Any, Optional
from config.logging import get_logger

logger = get_logger(__name__)


class AdvancedTechnicalStrategy(bt.Strategy):
    """
    Advanced technical strategy using multiple indicators:
    - RSI for momentum
    - Bollinger Bands for volatility
    - MACD for trend
    - Stochastic for overbought/oversold
    - ADX for trend strength
    - Volume indicators for confirmation
    """
    
    params = (
        # RSI parameters
        ('rsi_period', 14),
        ('rsi_overbought', 70),
        ('rsi_oversold', 30),
        
        # Bollinger Bands parameters
        ('bb_period', 20),
        ('bb_std', 2),
        
        # MACD parameters
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_signal', 9),
        
        # Stochastic parameters
        ('stoch_period', 14),
        ('stoch_k_period', 3),
        ('stoch_d_period', 3),
        
        # ADX parameters
        ('adx_period', 14),
        ('adx_threshold', 25),
        
        # Volume parameters
        ('volume_period', 20),
        
        # Position sizing
        ('position_size', 0.95),
        
        # Risk management
        ('stop_loss', 0.02),
        ('take_profit', 0.04),
    )
    
    def __init__(self):
        """Initialize strategy indicators."""
        self.dataclose = self.datas[0].close
        self.datahigh = self.datas[0].high
        self.datalow = self.datas[0].low
        self.datavolume = self.datas[0].volume
        
        # RSI
        self.rsi = bt.indicators.RSI(
            self.dataclose, 
            period=self.params.rsi_period
        )
        
        # Bollinger Bands
        self.bb = bt.indicators.BollingerBands(
            self.dataclose,
            period=self.params.bb_period,
            devfactor=self.params.bb_std
        )
        
        # MACD
        self.macd = bt.indicators.MACD(
            self.dataclose,
            period_me1=self.params.macd_fast,
            period_me2=self.params.macd_slow,
            period_signal=self.params.macd_signal
        )
        
        # Stochastic
        self.stoch = bt.indicators.Stochastic(
            self.datas[0],
            period=self.params.stoch_period,
            period_dfast=self.params.stoch_k_period,
            period_dslow=self.params.stoch_d_period
        )
        
        # ADX
        self.adx = bt.indicators.AverageDirectionalMovementIndex(
            self.datas[0],
            period=self.params.adx_period
        )
        
        # Volume indicators
        self.volume_sma = bt.indicators.SMA(
            self.datavolume,
            period=self.params.volume_period
        )
        
        # Moving averages for trend
        self.sma_fast = bt.indicators.SMA(self.dataclose, period=10)
        self.sma_slow = bt.indicators.SMA(self.dataclose, period=30)
        
        # Track orders and positions
        self.order = None
        self.buy_price = None
        self.buy_comm = None
        
        # Performance tracking
        self.trade_count = 0
        self.win_count = 0
        
        logger.info("Initialized AdvancedTechnicalStrategy")
    
    def notify_order(self, order):
        """Handle order notifications."""
        if order.status in [order.Submitted, order.Accepted]:
            return
        
        if order.status in [order.Completed]:
            if order.isbuy():
                self.buy_price = order.executed.price
                self.buy_comm = order.executed.comm
                logger.debug(f"BUY EXECUTED: Price={order.executed.price:.2f}, "
                           f"Cost={order.executed.value:.2f}, Comm={order.executed.comm:.2f}")
            else:
                logger.debug(f"SELL EXECUTED: Price={order.executed.price:.2f}, "
                           f"Cost={order.executed.value:.2f}, Comm={order.executed.comm:.2f}")
                
                # Calculate P&L
                if self.buy_price:
                    pnl = order.executed.price - self.buy_price
                    if pnl > 0:
                        self.win_count += 1
                    self.trade_count += 1
                    
                    logger.debug(f"TRADE P&L: {pnl:.2f}, Win Rate: {self.win_count/self.trade_count:.2%}")
        
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            logger.warning(f"Order {order.status}")
        
        self.order = None
    
    def next(self):
        """Execute strategy logic."""
        if self.order:
            return
        
        # Get current values
        current_rsi = self.rsi[0]
        current_bb_top = self.bb.top[0]
        current_bb_bot = self.bb.bot[0]
        current_price = self.dataclose[0]
        current_macd = self.macd.macd[0]
        current_macd_signal = self.macd.signal[0]
        current_stoch_k = self.stoch.percK[0]
        current_adx = self.adx[0]
        current_volume = self.datavolume[0]
        volume_avg = self.volume_sma[0]
        
        # Check if we have enough data
        if (len(self.data) < max(self.params.rsi_period, self.params.bb_period, 
                                self.params.adx_period, self.params.volume_period)):
            return
        
        # Position sizing
        position_size = self.broker.getvalue() * self.params.position_size / current_price
        
        if not self.position:
            # Entry conditions - all must be true for a buy signal
            buy_conditions = [
                # RSI oversold but recovering
                current_rsi < self.params.rsi_oversold and current_rsi > self.rsi[-1],
                
                # Price near lower Bollinger Band
                current_price <= current_bb_bot * 1.02,
                
                # MACD bullish crossover
                current_macd > current_macd_signal and self.macd.macd[-1] <= self.macd.signal[-1],
                
                # Stochastic oversold
                current_stoch_k < 20,
                
                # Strong trend (ADX)
                current_adx > self.params.adx_threshold,
                
                # Volume confirmation
                current_volume > volume_avg * 1.2,
                
                # Price above fast MA
                current_price > self.sma_fast[0]
            ]
            
            if sum(buy_conditions) >= 5:  # At least 5 out of 7 conditions
                self.order = self.buy(size=position_size)
                logger.info(f"BUY SIGNAL: Price={current_price:.2f}, RSI={current_rsi:.1f}, "
                          f"MACD={current_macd:.3f}, Stoch={current_stoch_k:.1f}, ADX={current_adx:.1f}")
        
        else:
            # Exit conditions
            sell_conditions = [
                # RSI overbought
                current_rsi > self.params.rsi_overbought,
                
                # Price near upper Bollinger Band
                current_price >= current_bb_top * 0.98,
                
                # MACD bearish crossover
                current_macd < current_macd_signal and self.macd.macd[-1] >= self.macd.signal[-1],
                
                # Stochastic overbought
                current_stoch_k > 80,
                
                # Price below fast MA
                current_price < self.sma_fast[0],
                
                # Stop loss
                current_price <= self.buy_price * (1 - self.params.stop_loss),
                
                # Take profit
                current_price >= self.buy_price * (1 + self.params.take_profit)
            ]
            
            if any(sell_conditions):
                self.order = self.sell(size=self.position.size)
                reason = "Unknown"
                if sell_conditions[0]: reason = "RSI Overbought"
                elif sell_conditions[1]: reason = "BB Upper"
                elif sell_conditions[2]: reason = "MACD Bearish"
                elif sell_conditions[3]: reason = "Stoch Overbought"
                elif sell_conditions[4]: reason = "Below Fast MA"
                elif sell_conditions[5]: reason = "Stop Loss"
                elif sell_conditions[6]: reason = "Take Profit"
                
                logger.info(f"SELL SIGNAL ({reason}): Price={current_price:.2f}, "
                          f"RSI={current_rsi:.1f}, MACD={current_macd:.3f}")
    
    def stop(self):
        """Called when strategy stops."""
        final_value = self.broker.getvalue()
        logger.info(f"Strategy completed. Final value: ${final_value:,.2f}")
        if self.trade_count > 0:
            logger.info(f"Total trades: {self.trade_count}, Win rate: {self.win_count/self.trade_count:.2%}")
