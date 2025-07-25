"""
FastAPI backend for the Quantitative Trading Framework Web UI.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import asyncio
import json
import os
import sys
import pandas as pd
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from config.settings import get_settings
from config.logging import get_logger

logger = get_logger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Quantitative Trading Framework",
    description="Professional quantitative trading platform with advanced analytics",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files
static_path = Path(__file__).parent.parent / "frontend" / "dist"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=static_path), name="static")

# Global state for background tasks
background_tasks_status = {}


# Pydantic models for API requests/responses
class SystemStatus(BaseModel):
    component: str
    status: str
    details: str


class BacktestRequest(BaseModel):
    strategy_name: str = "SMA"
    symbol: str = "BTC/USDT"
    initial_cash: float = 100000.0
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class BacktestResult(BaseModel):
    initial_cash: float
    final_value: float
    total_return: float
    sharpe_ratio: float
    max_drawdown: float
    total_trades: int
    success: bool
    message: str


class DataDownloadRequest(BaseModel):
    market: str = "crypto"
    symbols: List[str] = ["BTC/USDT", "ETH/USDT"]
    days: int = 30
    save_db: bool = True


class LiveTradingRequest(BaseModel):
    strategy_name: str = "SMA"
    symbols: List[str] = ["BTC/USDT"]
    dry_run: bool = True


class FactorCalculationRequest(BaseModel):
    symbols: List[str] = ["BTC/USDT"]
    factor_types: List[str] = ["technical", "momentum", "volatility"]


# API Routes


@app.get("/")
async def read_root():
    """Serve the main web application."""
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Quantitative Trading Framework</title>
        <script src="https://unpkg.com/react@18/umd/react.development.js"></script>
        <script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
        <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
        <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    </head>
    <body>
        <div id="root"></div>
        <script type="text/babel" src="/static/app.js"></script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)


@app.get("/api/status", response_model=List[SystemStatus])
async def get_system_status():
    """Get system status information."""
    try:
        settings = get_settings()

        status_items = [
            SystemStatus(
                component="Configuration",
                status="✅ Loaded",
                details=f"Project: {settings.project_name}",
            ),
            SystemStatus(
                component="Database Config",
                status="✅ Ready",
                details=f"Host: {settings.database.clickhouse_host}:{settings.database.clickhouse_port}",
            ),
            SystemStatus(
                component="Binance Config",
                status="✅ Ready",
                details=f"Testnet: {settings.binance.testnet}",
            ),
            SystemStatus(
                component="Trading Config",
                status="✅ Ready",
                details=f"Max Position: {settings.trading.max_position_size}",
            ),
        ]

        return status_items

    except Exception as e:
        logger.error(f"Failed to get system status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/database/init")
async def initialize_database():
    """Initialize the database."""
    try:
        from common.database.clickhouse_client import initialize_database

        initialize_database()
        return {"success": True, "message": "Database initialized successfully"}

    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/data/download")
async def download_data(
    request: DataDownloadRequest, background_tasks: BackgroundTasks
):
    """Download historical market data."""
    task_id = f"download_{request.market}_{len(request.symbols)}"

    def download_task():
        try:
            from common.data_downloader.historical_downloader import get_downloader

            downloader = get_downloader()

            if request.market == "crypto":
                results = downloader.download_crypto_data(
                    symbols=request.symbols, save_to_db=request.save_db
                )
            elif request.market == "stock":
                results = downloader.download_stock_data(
                    symbols=request.symbols, save_to_db=request.save_db
                )
            else:
                raise ValueError(f"Unsupported market: {request.market}")

            total_records = sum(len(df) for df in results.values())

            background_tasks_status[task_id] = {
                "status": "completed",
                "result": {
                    "success": True,
                    "datasets": len(results),
                    "total_records": total_records,
                    "message": f"Downloaded {len(results)} datasets with {total_records:,} records",
                },
            }

        except Exception as e:
            background_tasks_status[task_id] = {"status": "failed", "error": str(e)}

    background_tasks_status[task_id] = {"status": "running"}
    background_tasks.add_task(download_task)

    return {"task_id": task_id, "status": "started"}


@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get the status of a background task."""
    if task_id not in background_tasks_status:
        raise HTTPException(status_code=404, detail="Task not found")

    return background_tasks_status[task_id]


@app.post("/api/factors/calculate")
async def calculate_factors(
    request: FactorCalculationRequest, background_tasks: BackgroundTasks
):
    """Calculate technical factors."""
    task_id = f"factors_{len(request.symbols)}"

    def calculate_task():
        try:
            from common.factors.technical_factors import TechnicalFactors
            from common.data_downloader.historical_downloader import (
                download_sample_data,
            )

            # Get sample data
            data_dict = download_sample_data()

            if not data_dict:
                raise ValueError("No data available for factor calculation")

            tech_factors = TechnicalFactors()
            total_factors = 0
            results = {}

            for symbol, df in data_dict.items():
                if not df.empty:
                    result = tech_factors.calculate_all_factors(df)
                    factors_added = len(result.columns) - len(df.columns)
                    total_factors += factors_added
                    results[symbol] = factors_added

            background_tasks_status[task_id] = {
                "status": "completed",
                "result": {
                    "success": True,
                    "total_factors": total_factors,
                    "results": results,
                    "message": f"Calculated {total_factors} factors across {len(results)} symbols",
                },
            }

        except Exception as e:
            background_tasks_status[task_id] = {"status": "failed", "error": str(e)}

    background_tasks_status[task_id] = {"status": "running"}
    background_tasks.add_task(calculate_task)

    return {"task_id": task_id, "status": "started"}


@app.post("/api/backtest/run", response_model=BacktestResult)
async def run_backtest(request: BacktestRequest):
    """Run a strategy backtest."""
    try:
        from backtesting.backtest_engine import BacktestEngine
        from backtesting.strategies.base_strategy import BaseStrategy
        from common.data_downloader.historical_downloader import download_sample_data
        import backtrader as bt

        # Get sample data
        data_dict = download_sample_data()

        if not data_dict:
            return BacktestResult(
                initial_cash=request.initial_cash,
                final_value=request.initial_cash,
                total_return=0.0,
                sharpe_ratio=0.0,
                max_drawdown=0.0,
                total_trades=0,
                success=False,
                message="No data available for backtesting",
            )

        # Use first available dataset or specified symbol
        if request.symbol in data_dict:
            data = data_dict[request.symbol]
        else:
            symbol, data = next(iter(data_dict.items()))
            request.symbol = symbol

        # Create backtest engine
        engine = BacktestEngine(initial_cash=request.initial_cash)

        # Add strategy based on strategy_name
        if request.strategy_name.upper() == "SMA":

            class TestStrategy(BaseStrategy):
                params = (("ma_period", 20),)

                def __init__(self):
                    super().__init__()
                    self.sma = bt.indicators.SimpleMovingAverage(
                        self.datas[0].close, period=self.params.ma_period
                    )

                def strategy_logic(self):
                    if self.datas[0].close[0] > self.sma[0] and not self.position:
                        self.buy_signal()
                    elif self.datas[0].close[0] < self.sma[0] and self.position:
                        self.sell_signal()

            engine.add_strategy(TestStrategy)

        elif request.strategy_name.upper() == "ADVANCED":
            try:
                from backtesting.strategies.advanced_technical_strategy import (
                    AdvancedTechnicalStrategy,
                )

                engine.add_strategy(AdvancedTechnicalStrategy)
            except ImportError:
                return BacktestResult(
                    initial_cash=request.initial_cash,
                    final_value=request.initial_cash,
                    total_return=0.0,
                    sharpe_ratio=0.0,
                    max_drawdown=0.0,
                    total_trades=0,
                    success=False,
                    message="Advanced strategy not available",
                )
        else:
            return BacktestResult(
                initial_cash=request.initial_cash,
                final_value=request.initial_cash,
                total_return=0.0,
                sharpe_ratio=0.0,
                max_drawdown=0.0,
                total_trades=0,
                success=False,
                message=f"Unknown strategy: {request.strategy_name}",
            )

        # Add data and run backtest
        engine.add_data_from_dataframe(data, request.symbol)
        results = engine.run()

        return BacktestResult(
            initial_cash=results["initial_cash"],
            final_value=results["final_value"],
            total_return=results["total_return"],
            sharpe_ratio=results.get("sharpe_ratio", 0.0),
            max_drawdown=results.get("max_drawdown", 0.0),
            total_trades=results.get("total_trades", 0),
            success=True,
            message=f"Backtest completed successfully for {request.symbol}",
        )

    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        return BacktestResult(
            initial_cash=request.initial_cash,
            final_value=request.initial_cash,
            total_return=0.0,
            sharpe_ratio=0.0,
            max_drawdown=0.0,
            total_trades=0,
            success=False,
            message=f"Backtest failed: {str(e)}",
        )


@app.post("/api/trading/start")
async def start_live_trading(
    request: LiveTradingRequest, background_tasks: BackgroundTasks
):
    """Start live trading."""
    task_id = f"trading_{request.strategy_name}_{len(request.symbols)}"

    def trading_task():
        try:
            # This would start actual live trading
            # For demo purposes, we'll simulate the trading process
            import time
            import random

            # Simulate trading initialization
            time.sleep(2)

            # Simulate some trading activity
            trades_count = 0
            pnl = 0.0

            for i in range(10):  # Simulate 10 trading cycles
                time.sleep(1)

                # Simulate random trading activity
                if random.random() > 0.7:  # 30% chance of trade
                    trades_count += 1
                    trade_pnl = random.uniform(-100, 200)  # Random P&L
                    pnl += trade_pnl

                # Update status
                background_tasks_status[task_id] = {
                    "status": "running",
                    "data": {
                        "strategy": request.strategy_name,
                        "symbols": request.symbols,
                        "dry_run": request.dry_run,
                        "trades_count": trades_count,
                        "pnl": pnl,
                        "active_orders": random.randint(0, 3),
                        "uptime": i + 1,
                    },
                }

            # Mark as completed
            background_tasks_status[task_id] = {
                "status": "completed",
                "result": {
                    "success": True,
                    "final_trades": trades_count,
                    "final_pnl": pnl,
                    "message": f"Trading session completed. {trades_count} trades executed.",
                },
            }

        except Exception as e:
            background_tasks_status[task_id] = {"status": "failed", "error": str(e)}

    background_tasks_status[task_id] = {"status": "starting"}
    background_tasks.add_task(trading_task)

    return {"task_id": task_id, "status": "started"}


@app.post("/api/trading/stop/{task_id}")
async def stop_live_trading(task_id: str):
    """Stop live trading."""
    if task_id in background_tasks_status:
        background_tasks_status[task_id]["status"] = "stopped"
        return {"success": True, "message": "Trading stopped"}
    else:
        raise HTTPException(status_code=404, detail="Trading session not found")


@app.get("/api/trading/status/{task_id}")
async def get_trading_status(task_id: str):
    """Get live trading status."""
    if task_id not in background_tasks_status:
        raise HTTPException(status_code=404, detail="Trading session not found")

    return background_tasks_status[task_id]


@app.get("/api/factors/list")
async def list_available_factors():
    """Get list of available technical factors."""
    try:
        from common.factors.technical_factors import TechnicalFactors

        tech_factors = TechnicalFactors()
        factor_names = tech_factors.get_factor_names()

        return {
            "success": True,
            "factors": factor_names,
            "total_count": sum(len(factors) for factors in factor_names.values()),
        }

    except Exception as e:
        logger.error(f"Failed to get factor list: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/strategies/list")
async def list_available_strategies():
    """Get list of available trading strategies."""
    strategies = [
        {
            "name": "SMA",
            "display_name": "Simple Moving Average",
            "description": "Basic trend-following strategy using moving average crossovers",
            "parameters": ["ma_period"],
        },
        {
            "name": "ADVANCED",
            "display_name": "Advanced Technical",
            "description": "Multi-indicator strategy using RSI, Bollinger Bands, MACD, and more",
            "parameters": ["rsi_period", "bb_period", "macd_fast", "macd_slow"],
        },
        {
            "name": "MEANREVERSION",
            "display_name": "Mean Reversion",
            "description": "Strategy that trades against the trend, expecting price reversals",
            "parameters": ["lookback_period", "threshold"],
        },
    ]

    return {"success": True, "strategies": strategies, "count": len(strategies)}


@app.post("/api/data/download-binance-vision")
async def download_binance_vision_data(
    request: DataDownloadRequest, background_tasks: BackgroundTasks
):
    """Download historical data from Binance Vision."""
    task_id = f"binance_vision_{len(request.symbols)}_{request.days}"

    def download_task():
        try:
            from common.data_downloader.binance_vision_downloader import (
                BinanceVisionDownloader,
            )

            # Initialize downloader
            downloader = BinanceVisionDownloader(max_workers=5)

            # Get symbols
            if not request.symbols or request.symbols == [""]:
                symbols = downloader.get_top_symbols(500)
            else:
                symbols = request.symbols

            # Download data
            results = downloader.download_historical_data(
                symbols=symbols,
                days=request.days,
                interval="1m",
                save_to_db=request.save_db,
            )

            # Calculate summary
            total_records = sum(len(df) for df in results.values())

            background_tasks_status[task_id] = {
                "status": "completed",
                "result": {
                    "success": True,
                    "message": f"Successfully downloaded data for {len(results)} symbols",
                    "datasets": len(results),
                    "total_records": total_records,
                    "symbols": list(results.keys())[:10],  # First 10 symbols
                },
            }

        except Exception as e:
            background_tasks_status[task_id] = {"status": "failed", "error": str(e)}

    background_tasks_status[task_id] = {"status": "starting"}
    background_tasks.add_task(download_task)

    return {"task_id": task_id, "status": "started"}


@app.post("/api/factors/calculate-hf")
async def calculate_high_frequency_factors(
    request: FactorCalculationRequest, background_tasks: BackgroundTasks
):
    """Calculate high-frequency factors for 1-minute data."""
    task_id = f"hf_factors_{len(request.symbols)}"

    def factor_calculation_task():
        try:
            from common.factors.high_frequency_factors import get_high_frequency_factors
            from common.data_downloader.historical_downloader import (
                download_sample_data,
            )

            # Get data (in real implementation, this would query the database)
            data_dict = download_sample_data()

            if not data_dict:
                raise Exception("No data available for factor calculation")

            hf_factors = get_high_frequency_factors()
            results = {}

            for symbol in request.symbols:
                if symbol in data_dict:
                    df = data_dict[symbol]
                    # Add timestamp column if not present
                    if "timestamp" not in df.columns:
                        df["timestamp"] = pd.date_range(
                            start="2024-01-01", periods=len(df), freq="1min"
                        )

                    factor_df = hf_factors.calculate_all_factors(df)
                    results[symbol] = len(factor_df.columns) - len(df.columns)

            total_factors = sum(results.values())

            background_tasks_status[task_id] = {
                "status": "completed",
                "result": {
                    "success": True,
                    "message": f"Calculated high-frequency factors for {len(results)} symbols",
                    "total_factors": total_factors,
                    "results": results,
                },
            }

        except Exception as e:
            background_tasks_status[task_id] = {"status": "failed", "error": str(e)}

    background_tasks_status[task_id] = {"status": "starting"}
    background_tasks.add_task(factor_calculation_task)

    return {"task_id": task_id, "status": "started"}


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": "2024-01-01T00:00:00Z",
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
