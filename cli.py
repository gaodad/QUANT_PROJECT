#!/usr/bin/env python3
"""
Command line interface for the quantitative trading framework.
"""

import typer
import pandas as pd
import time
from datetime import datetime, timedelta
from typing import Optional, List
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

from config.settings_simple import get_settings
from config.logging import get_logger
from common.database.clickhouse_client import initialize_database

app = typer.Typer(help="Quantitative Trading Framework CLI")
console = Console()
logger = get_logger(__name__)


@app.command()
def init_db():
    """Initialize the database and create tables."""
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Initializing database...", total=None)
            initialize_database()
            progress.update(task, description="Database initialized successfully!")

        console.print("✅ Database initialization completed", style="green")

    except Exception as e:
        console.print(f"❌ Database initialization failed: {e}", style="red")
        raise typer.Exit(1)


@app.command()
def show_status():
    """Show framework status and statistics."""
    try:
        # Create status table
        table = Table(title="Quantitative Trading Framework Status")
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Details", style="yellow")

        # Check configuration
        settings = get_settings()
        table.add_row("Configuration", "✅ Loaded", f"Project: {settings.project_name}")
        table.add_row(
            "Database Config",
            "✅ Ready",
            f"Host: {settings.database.clickhouse_host}:{settings.database.clickhouse_port}",
        )
        table.add_row(
            "Binance Config", "✅ Ready", f"Testnet: {settings.binance.testnet}"
        )
        table.add_row(
            "Trading Config",
            "✅ Ready",
            f"Max Position: {settings.trading.max_position_size}",
        )

        console.print(table)

    except Exception as e:
        console.print(f"❌ Failed to get status: {e}", style="red")
        raise typer.Exit(1)


@app.command()
def run_example():
    """Run a simple example workflow."""
    try:
        console.print("🚀 Running example workflow...", style="blue")

        # Initialize database
        console.print("1. Initializing database...")
        initialize_database()

        # Create sample data
        console.print("2. Creating sample data...")
        dates = pd.date_range(start="2023-01-01", end="2023-12-31", freq="D")
        import numpy as np

        np.random.seed(42)

        # Generate realistic price data
        initial_price = 100
        returns = np.random.normal(0.001, 0.02, len(dates))
        prices = [initial_price]

        for ret in returns[1:]:
            prices.append(prices[-1] * (1 + ret))

        sample_data = pd.DataFrame(
            {
                "timestamp": dates,
                "open": prices,
                "high": [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
                "low": [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
                "close": prices,
                "volume": np.random.randint(1000, 10000, len(dates)),
            }
        )

        # Ensure OHLC relationships are correct
        for i in range(len(sample_data)):
            row = sample_data.iloc[i]
            high = max(row["open"], row["close"], row["high"])
            low = min(row["open"], row["close"], row["low"])
            sample_data.at[i, "high"] = high
            sample_data.at[i, "low"] = low

        # Calculate technical factors
        console.print("3. Calculating technical factors...")
        from common.factors.technical_factors import TechnicalFactors

        tech_factors = TechnicalFactors()
        result = tech_factors.calculate_all_factors(sample_data)

        console.print("✅ Example workflow completed successfully!", style="green")
        console.print(f"Generated {len(sample_data)} data points", style="cyan")
        console.print(
            f"Calculated {len(result.columns) - len(sample_data.columns)} technical factors",
            style="cyan",
        )

        # Show sample results
        console.print("\n📊 Sample results (last 5 days):")
        display_columns = ["timestamp", "close", "sma_20", "rsi_14", "bb_position"]
        available_columns = [col for col in display_columns if col in result.columns]
        if available_columns:
            sample_result = result[available_columns].tail()
            for _, row in sample_result.iterrows():
                console.print(
                    f"  {row['timestamp'].strftime('%Y-%m-%d')}: Close={row['close']:.2f}",
                    style="dim",
                )

    except Exception as e:
        console.print(f"❌ Example workflow failed: {e}", style="red")
        import traceback

        traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def test_backtest():
    """Test the backtesting functionality."""
    try:
        console.print("🎯 Testing backtest functionality...", style="blue")

        # Create sample data
        dates = pd.date_range(start="2023-01-01", end="2023-06-30", freq="D")
        import numpy as np

        np.random.seed(42)

        # Generate price data
        initial_price = 100
        returns = np.random.normal(0.001, 0.02, len(dates))
        prices = [initial_price]

        for ret in returns[1:]:
            prices.append(prices[-1] * (1 + ret))

        sample_data = pd.DataFrame(
            {
                "timestamp": dates,
                "open": prices,
                "high": [p * (1 + abs(np.random.normal(0, 0.01))) for p in prices],
                "low": [p * (1 - abs(np.random.normal(0, 0.01))) for p in prices],
                "close": prices,
                "volume": np.random.randint(1000, 10000, len(dates)),
            }
        )

        # Ensure OHLC relationships
        for i in range(len(sample_data)):
            row = sample_data.iloc[i]
            high = max(row["open"], row["close"], row["high"])
            low = min(row["open"], row["close"], row["low"])
            sample_data.at[i, "high"] = high
            sample_data.at[i, "low"] = low

        # Create a simple strategy
        from backtesting.strategies.base_strategy import BaseStrategy
        import backtrader as bt

        class SimpleMAStrategy(BaseStrategy):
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

        # Run backtest
        from backtesting.backtest_engine import BacktestEngine

        engine = BacktestEngine()
        engine.add_strategy(SimpleMAStrategy, ma_period=20)
        engine.add_data_from_dataframe(sample_data, "TEST")

        results = engine.run()

        console.print("✅ Backtest completed successfully!", style="green")
        console.print(f"Initial Cash: ${results['initial_cash']:,.2f}", style="cyan")
        console.print(f"Final Value: ${results['final_value']:,.2f}", style="cyan")
        console.print(f"Total Return: {results['total_return']:.2%}", style="cyan")

    except Exception as e:
        console.print(f"❌ Backtest test failed: {e}", style="red")
        import traceback

        traceback.print_exc()
        raise typer.Exit(1)


@app.command()
def info():
    """Show framework information."""
    console.print("🚀 Quantitative Trading Framework", style="bold blue")
    console.print("=" * 50)

    console.print("\n📋 Main Features:")
    features = [
        "• Multi-source data collection (Binance, A-shares)",
        "• High-performance ClickHouse database",
        "• 60+ technical indicators and factors",
        "• Professional backtesting with backtrader",
        "• Risk management and position sizing",
        "• Automated trading execution",
        "• Performance analysis and reporting",
    ]

    for feature in features:
        console.print(f"  {feature}")

    console.print("\n🛠️ Quick Commands:")
    commands = [
        "quant init-db          # Initialize database",
        "quant show-status      # Show system status",
        "quant run-example      # Run example workflow",
        "quant test-backtest    # Test backtesting",
        "quant info             # Show this information",
    ]

    for command in commands:
        console.print(f"  {command}", style="dim")


@app.command()
def init_db():
    """Initialize the database and create tables."""
    console.print("🗄️ Initializing database...", style="bold blue")

    try:
        from common.database.clickhouse_client import initialize_database

        initialize_database()
        console.print("✅ Database initialized successfully!", style="bold green")
    except Exception as e:
        console.print(f"❌ Failed to initialize database: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def download_data(
    market: str = typer.Option("crypto", help="Market type (crypto/stock)"),
    symbols: str = typer.Option("", help="Comma-separated symbols"),
    popular: bool = typer.Option(False, help="Download popular symbols"),
    days: int = typer.Option(30, help="Number of days of historical data"),
    save_db: bool = typer.Option(True, help="Save to database"),
):
    """Download historical market data."""
    console.print(f"📥 Downloading {market} data...", style="bold blue")

    try:
        from common.data_downloader.historical_downloader import get_downloader

        downloader = get_downloader()

        if market == "crypto":
            if popular:
                results = downloader.download_popular_crypto_data(days=days)
            else:
                symbol_list = (
                    symbols.split(",") if symbols else ["BTC/USDT", "ETH/USDT"]
                )
                results = downloader.download_crypto_data(
                    symbols=symbol_list, save_to_db=save_db
                )
        elif market == "stock":
            if popular:
                results = downloader.download_popular_stock_data(days=days)
            else:
                symbol_list = symbols.split(",") if symbols else ["000001", "600519"]
                results = downloader.download_stock_data(
                    symbols=symbol_list, save_to_db=save_db
                )
        else:
            console.print(f"❌ Unsupported market: {market}", style="bold red")
            raise typer.Exit(1)

        console.print(f"✅ Downloaded {len(results)} datasets", style="bold green")

        # Show summary
        total_records = sum(len(df) for df in results.values())
        console.print(f"📊 Total records: {total_records:,}")

    except Exception as e:
        console.print(f"❌ Failed to download data: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def calculate_factors(
    market: str = typer.Option("crypto", help="Market type (crypto/stock)"),
    symbols: str = typer.Option("", help="Comma-separated symbols"),
    factor_types: str = typer.Option(
        "technical", help="Factor types (technical,volume_price,momentum)"
    ),
    days: int = typer.Option(30, help="Number of days to calculate"),
):
    """Calculate factors for symbols."""
    console.print(f"🧮 Calculating factors for {market} market...", style="bold blue")

    try:
        from common.factors.technical_factors import TechnicalFactors
        from common.data_downloader.historical_downloader import download_sample_data

        # Get sample data
        data_dict = download_sample_data()

        if not data_dict:
            console.print(
                "❌ No data available for factor calculation", style="bold red"
            )
            raise typer.Exit(1)

        tech_factors = TechnicalFactors()
        total_factors = 0

        for symbol, df in data_dict.items():
            if not df.empty:
                result = tech_factors.calculate_all_factors(df)
                factors_added = len(result.columns) - len(df.columns)
                total_factors += factors_added
                console.print(f"📈 {symbol}: {factors_added} factors calculated")

        console.print(
            f"✅ Total factors calculated: {total_factors}", style="bold green"
        )

    except Exception as e:
        console.print(f"❌ Failed to calculate factors: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def analyze_factors(
    symbol: str = typer.Option("BTC/USDT", help="Symbol to analyze"),
    periods: int = typer.Option(1, help="Forward periods for returns"),
):
    """Analyze factor effectiveness."""
    console.print(f"🔍 Analyzing factors for {symbol}...", style="bold blue")

    try:
        from common.factor_analysis.factor_analyzer import get_analyzer
        from common.data_downloader.historical_downloader import download_sample_data
        from common.factors.technical_factors import TechnicalFactors

        # Get sample data
        data_dict = download_sample_data()

        if symbol not in data_dict:
            console.print(f"❌ No data available for {symbol}", style="bold red")
            raise typer.Exit(1)

        # Calculate factors
        tech_factors = TechnicalFactors()
        factor_data = tech_factors.calculate_all_factors(data_dict[symbol])

        # Analyze factors
        analyzer = get_analyzer()
        report = analyzer.generate_factor_report(
            factor_data=factor_data,
            price_data=data_dict[symbol],
            forward_periods=periods,
        )

        # Display results
        console.print(f"📊 Factor Analysis Report for {symbol}", style="bold cyan")
        console.print(f"Total factors: {report['data_info']['total_factors']}")
        console.print(f"Observations: {report['data_info']['total_observations']}")

        # Show top factors by IC
        ic_results = report["ic_analysis"]
        top_factors = sorted(
            ic_results.items(), key=lambda x: abs(x[1]["ic"]), reverse=True
        )[:5]

        console.print(
            "\n🏆 Top 5 Factors by Information Coefficient:", style="bold yellow"
        )
        for factor, metrics in top_factors:
            console.print(
                f"  {factor}: IC = {metrics['ic']:.4f} (p = {metrics['p_value']:.4f})"
            )

        console.print("✅ Factor analysis completed", style="bold green")

    except Exception as e:
        console.print(f"❌ Failed to analyze factors: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def run_backtest(
    strategy_name: str = typer.Option("SMA", help="Strategy name to backtest"),
    symbol: str = typer.Option("BTC/USDT", help="Symbol to backtest"),
    initial_cash: float = typer.Option(100000.0, help="Initial cash amount"),
    start_date: str = typer.Option("", help="Start date (YYYY-MM-DD)"),
    end_date: str = typer.Option("", help="End date (YYYY-MM-DD)"),
):
    """Run strategy backtest."""
    console.print(
        f"🔄 Running backtest for {strategy_name} strategy...", style="bold blue"
    )

    try:
        from backtesting.backtest_engine import BacktestEngine
        from backtesting.strategies.base_strategy import BaseStrategy
        from common.data_downloader.historical_downloader import download_sample_data
        import backtrader as bt

        # Get sample data
        data_dict = download_sample_data()

        if symbol not in data_dict:
            console.print(f"❌ No data available for {symbol}", style="bold red")
            raise typer.Exit(1)

        data = data_dict[symbol]
        console.print(f"Using {len(data)} data points for {symbol}")

        # Create backtest engine
        engine = BacktestEngine(initial_cash=initial_cash)

        # Add strategy based on strategy_name
        if strategy_name.upper() == "SMA":
            # Simple Moving Average Strategy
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

        elif strategy_name.upper() == "ADVANCED":
            # Advanced Technical Strategy
            try:
                from backtesting.strategies.advanced_technical_strategy import (
                    AdvancedTechnicalStrategy,
                )

                engine.add_strategy(AdvancedTechnicalStrategy)
            except ImportError:
                console.print("❌ Advanced strategy not available", style="bold red")
                raise typer.Exit(1)

        elif strategy_name.upper() == "MEANREVERSION":
            # Mean Reversion Strategy
            try:
                from backtesting.strategies.mean_reversion_strategy import (
                    MeanReversionStrategy,
                )

                engine.add_strategy(MeanReversionStrategy)
            except ImportError:
                console.print(
                    "❌ Mean reversion strategy not available", style="bold red"
                )
                raise typer.Exit(1)
        else:
            console.print(f"❌ Unknown strategy: {strategy_name}", style="bold red")
            console.print("Available strategies: SMA, ADVANCED, MEANREVERSION")
            raise typer.Exit(1)

        # Add data
        engine.add_data_from_dataframe(data, symbol)

        # Run backtest
        results = engine.run()

        # Display results
        console.print(f"✅ Backtest completed!", style="bold green")
        console.print(f"Initial Cash: ${initial_cash:,.2f}")
        console.print(f"Final Value: ${results.get('final_value', 0):,.2f}")
        console.print(f"Total Return: {results.get('total_return', 0):.2%}")
        console.print(f"Sharpe Ratio: {results.get('sharpe_ratio', 0):.4f}")
        console.print(f"Max Drawdown: {results.get('max_drawdown', 0):.2%}")
        console.print(f"Total Trades: {results.get('total_trades', 0)}")

    except Exception as e:
        console.print(f"❌ Failed to run backtest: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def live_trading(
    strategy_name: str = typer.Option("SMA", help="Strategy name for live trading"),
    symbols: str = typer.Option("BTC/USDT", help="Comma-separated symbols to trade"),
    dry_run: bool = typer.Option(True, help="Run in dry-run mode (no real trades)"),
):
    """Start live trading."""
    if dry_run:
        console.print(
            f"🔄 Starting live trading (DRY RUN) for {strategy_name}...",
            style="bold blue",
        )
    else:
        console.print(
            f"⚠️ Starting LIVE TRADING for {strategy_name}...", style="bold red"
        )
        confirm = typer.confirm(
            "Are you sure you want to start live trading with real money?"
        )
        if not confirm:
            console.print("Live trading cancelled", style="yellow")
            raise typer.Exit(0)

    try:
        from live.order_management.order_manager import get_order_manager
        from live.risk_control.live_risk_manager import get_live_risk_manager
        from live.trading_interfaces.binance_interface import BinanceTradingInterface

        # Initialize components
        order_manager = get_order_manager()
        risk_manager = get_live_risk_manager()
        trading_interface = BinanceTradingInterface()

        # Connect to exchange
        if not dry_run:
            success = trading_interface.connect()
            if not success:
                console.print("❌ Failed to connect to exchange", style="bold red")
                raise typer.Exit(1)
            console.print("✅ Connected to exchange", style="bold green")

        # Start risk monitoring
        risk_manager.start_monitoring()
        console.print("✅ Risk monitoring started", style="bold green")

        # Start order monitoring
        order_manager.start_monitoring()
        console.print("✅ Order monitoring started", style="bold green")

        symbol_list = symbols.split(",")
        console.print(
            f"📈 Monitoring {len(symbol_list)} symbols: {', '.join(symbol_list)}"
        )

        if dry_run:
            console.print(
                "🔄 Live trading simulation running... (Press Ctrl+C to stop)",
                style="bold cyan",
            )
        else:
            console.print(
                "🚀 Live trading active... (Press Ctrl+C to stop)", style="bold green"
            )

        # Simulate trading loop
        import time

        try:
            while True:
                # Get risk status
                risk_status = risk_manager.get_risk_status()
                order_summary = order_manager.get_order_summary()

                console.print(
                    f"Status: Trading={risk_status['trading_enabled']}, "
                    f"Daily Trades={risk_status['daily_trade_count']}, "
                    f"Active Orders={order_summary['active_orders']}"
                )

                time.sleep(10)  # Update every 10 seconds

        except KeyboardInterrupt:
            console.print("\n🛑 Stopping live trading...", style="bold yellow")

        # Cleanup
        risk_manager.stop_monitoring()
        order_manager.stop_monitoring()

        if not dry_run:
            trading_interface.disconnect()

        console.print("✅ Live trading stopped", style="bold green")

    except Exception as e:
        console.print(f"❌ Failed to start live trading: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def run_tests(
    test_module: str = typer.Option("", help="Specific test module to run"),
    verbose: bool = typer.Option(False, help="Verbose output"),
):
    """Run unit tests."""
    console.print("🧪 Running unit tests...", style="bold blue")

    try:
        import subprocess
        import sys

        # Build pytest command
        cmd = [sys.executable, "-m", "pytest"]

        if test_module:
            cmd.append(f"tests/test_{test_module}.py")
        else:
            cmd.append("tests/")

        if verbose:
            cmd.append("-v")

        cmd.extend(["-x", "--tb=short"])  # Stop on first failure, short traceback

        # Run tests
        result = subprocess.run(cmd, capture_output=True, text=True)

        # Display output
        if result.stdout:
            console.print(result.stdout)

        if result.stderr:
            console.print(result.stderr, style="red")

        if result.returncode == 0:
            console.print("✅ All tests passed!", style="bold green")
        else:
            console.print(
                f"❌ Tests failed with exit code {result.returncode}", style="bold red"
            )
            raise typer.Exit(result.returncode)

    except Exception as e:
        console.print(f"❌ Failed to run tests: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def train_model(
    model_name: str = typer.Option("default_model", help="Name for the trained model"),
    model_type: str = typer.Option(
        "random_forest", help="Model type (random_forest, linear, svr)"
    ),
    task_type: str = typer.Option(
        "regression", help="Task type (regression, classification)"
    ),
    target_periods: int = typer.Option(1, help="Forward periods for target variable"),
):
    """Train a machine learning model."""
    console.print(f"🤖 Training {task_type} model: {model_name}...", style="bold blue")

    try:
        from common.models.ml_models import get_model_manager
        from common.models.feature_engineering import get_feature_engineer
        from common.data_downloader.historical_downloader import download_sample_data

        # Get sample data
        data_dict = download_sample_data()

        if not data_dict:
            console.print("❌ No data available for model training", style="bold red")
            raise typer.Exit(1)

        # Use first available dataset
        symbol, data = next(iter(data_dict.items()))
        console.print(f"Using data from {symbol} ({len(data)} records)")

        # Feature engineering
        feature_engineer = get_feature_engineer()
        engineered_data = feature_engineer.engineer_all_features(
            data,
            target_type="return" if task_type == "regression" else "direction",
            forward_periods=target_periods,
        )

        console.print(f"Engineered {len(engineered_data.columns)} features")

        # Train model
        model_manager = get_model_manager()
        result = model_manager.train_model(
            model_name=model_name,
            data=engineered_data,
            target_column="target",
            model_type=model_type,
            task_type=task_type,
        )

        # Display results
        console.print(f"✅ Model trained successfully!", style="bold green")
        console.print(f"Model type: {model_type}")
        console.print(f"Task type: {task_type}")
        console.print(f"Train score: {result['train_score']:.4f}")
        console.print(f"Test score: {result['test_score']:.4f}")

        # Show feature importance if available
        if result["feature_importance"]:
            top_features = sorted(
                result["feature_importance"].items(), key=lambda x: x[1], reverse=True
            )[:5]

            console.print("\n🏆 Top 5 Important Features:", style="bold yellow")
            for feature, importance in top_features:
                console.print(f"  {feature}: {importance:.4f}")

    except Exception as e:
        console.print(f"❌ Failed to train model: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def optimize_strategy(
    strategy_name: str = typer.Option("SMA", help="Strategy name to optimize"),
    optimization_method: str = typer.Option(
        "grid", help="Optimization method (grid, random, bayesian)"
    ),
    iterations: int = typer.Option(
        20, help="Number of iterations for random/bayesian search"
    ),
):
    """Optimize strategy parameters."""
    console.print(
        f"⚡ Optimizing {strategy_name} strategy using {optimization_method} search...",
        style="bold blue",
    )

    try:
        from backtesting.optimization.parameter_optimizer import get_optimizer
        from backtesting.strategies.base_strategy import BaseStrategy
        from common.data_downloader.historical_downloader import download_sample_data
        import backtrader as bt

        # Get sample data
        data_dict = download_sample_data()

        if not data_dict:
            console.print("❌ No data available for optimization", style="bold red")
            raise typer.Exit(1)

        # Use first available dataset
        symbol, data = next(iter(data_dict.items()))
        console.print(f"Using data from {symbol} ({len(data)} records)")

        # Define a simple strategy for optimization
        class OptimizationStrategy(BaseStrategy):
            params = (("ma_period", 20), ("threshold", 0.01))

            def __init__(self):
                super().__init__()
                self.sma = bt.indicators.SimpleMovingAverage(
                    self.datas[0].close, period=self.params.ma_period
                )

            def strategy_logic(self):
                if (
                    self.datas[0].close[0] > self.sma[0] * (1 + self.params.threshold)
                    and not self.position
                ):
                    self.buy_signal()
                elif (
                    self.datas[0].close[0] < self.sma[0] * (1 - self.params.threshold)
                    and self.position
                ):
                    self.sell_signal()

        # Get optimizer
        optimizer = get_optimizer()

        if optimization_method == "grid":
            # Grid search
            param_grid = {
                "ma_period": [10, 20, 30, 50],
                "threshold": [0.005, 0.01, 0.02, 0.03],
            }

            result = optimizer.grid_search(
                OptimizationStrategy,
                data,
                param_grid,
                optimization_metric="sharpe_ratio",
                max_workers=2,
            )

        elif optimization_method == "random":
            # Random search
            import numpy as np

            param_distributions = {
                "ma_period": lambda: np.random.randint(5, 100),
                "threshold": lambda: np.random.uniform(0.001, 0.05),
            }

            result = optimizer.random_search(
                OptimizationStrategy,
                data,
                param_distributions,
                n_iterations=iterations,
                optimization_metric="sharpe_ratio",
                max_workers=2,
            )

        else:  # bayesian
            # Bayesian optimization
            param_bounds = {"ma_period": (5, 100), "threshold": (0.001, 0.05)}

            result = optimizer.bayesian_optimization(
                OptimizationStrategy,
                data,
                param_bounds,
                n_iterations=iterations,
                optimization_metric="sharpe_ratio",
            )

        # Display results
        if "best_parameters" in result:
            console.print(f"✅ Optimization completed!", style="bold green")
            console.print(f"Best Sharpe ratio: {result['best_score']:.4f}")
            console.print(f"Best parameters:")
            for param, value in result["best_parameters"].items():
                console.print(f"  {param}: {value}")
            console.print(
                f"Total combinations tested: {result.get('total_combinations', result.get('total_iterations', 'N/A'))}"
            )
        else:
            console.print(
                f"❌ Optimization failed: {result.get('error', 'Unknown error')}",
                style="bold red",
            )

    except Exception as e:
        console.print(f"❌ Failed to optimize strategy: {e}", style="bold red")
        raise typer.Exit(1)


@app.command()
def download_binance_vision(
    symbols: int = typer.Option(500, help="Number of top symbols to download"),
    days: int = typer.Option(30, help="Number of days to download"),
    interval: str = typer.Option("1m", help="Kline interval (1m, 5m, 1h, 1d)"),
    max_workers: int = typer.Option(5, help="Maximum concurrent downloads"),
    save_db: bool = typer.Option(True, help="Save data to database"),
):
    """Download historical data from Binance Vision."""
    try:
        from common.data_downloader.binance_vision_downloader import (
            BinanceVisionDownloader,
        )

        console.print("🚀 Starting Binance Vision data download...")
        console.print(
            f"📊 Parameters: {symbols} symbols, {days} days, {interval} interval"
        )

        # Initialize downloader
        downloader = BinanceVisionDownloader(max_workers=max_workers)

        # Get top symbols
        console.print("🔍 Getting top trading symbols...")
        top_symbols = downloader.get_top_symbols(symbols)
        console.print(f"✅ Found {len(top_symbols)} symbols to download")

        # Download data
        console.print("📥 Starting bulk download...")
        start_time = time.time()

        results = downloader.download_historical_data(
            symbols=top_symbols, days=days, interval=interval, save_to_db=save_db
        )

        end_time = time.time()
        duration = end_time - start_time

        # Summary
        total_records = sum(len(df) for df in results.values())
        console.print("\n✅ Download completed!")
        console.print(f"📊 Summary:")
        console.print(f"   • Symbols processed: {len(results)}")
        console.print(f"   • Total records: {total_records:,}")
        console.print(f"   • Duration: {duration:.1f} seconds")
        console.print(
            f"   • Average speed: {total_records/duration:.0f} records/second"
        )

        if save_db:
            console.print(f"💾 Data saved to database table: crypto_klines_1m")

        # Show sample data
        if results:
            sample_symbol = list(results.keys())[0]
            sample_df = results[sample_symbol]
            console.print(f"\n📈 Sample data for {sample_symbol}:")
            console.print(f"   • Records: {len(sample_df)}")
            console.print(
                f"   • Date range: {sample_df['timestamp'].min()} to {sample_df['timestamp'].max()}"
            )
            console.print(
                f"   • Price range: ${sample_df['low'].min():.2f} - ${sample_df['high'].max():.2f}"
            )

    except Exception as e:
        console.print(f"❌ Failed to download Binance Vision data: {e}")
        raise typer.Exit(1)


def main():
    """Main CLI entry point."""
    app()


if __name__ == "__main__":
    main()
