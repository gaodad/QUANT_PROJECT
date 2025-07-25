"""
Setup script for the Quantitative Trading Framework.
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="quant-trading-framework",
    version="0.1.0",
    author="Quantitative Trading Team",
    author_email="team@quanttrading.com",
    description="A comprehensive quantitative trading framework",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/your-username/quant-trading-framework",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Financial and Insurance Industry",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Office/Business :: Financial :: Investment",
    ],
    python_requires=">=3.9",
    install_requires=[
        # Core dependencies
        "numpy>=1.21.0",
        "pandas>=1.5.0",
        "scipy>=1.9.0",
        
        # Trading and backtesting
        "backtrader>=1.9.76",
        
        # Configuration and utilities
        "python-dotenv>=1.0.0",
        "loguru>=0.7.0",
        "typer>=0.9.0",
        "rich>=13.0.0",
        
        # Testing
        "pytest>=7.4.0",
    ],
    extras_require={
        "full": [
            # Additional trading libraries
            "ccxt>=4.0.0",
            "yfinance>=0.2.0",
            "akshare>=1.9.0",
            
            # Database
            "clickhouse-driver>=0.2.6",
            "clickhouse-connect>=0.6.0",
            "sqlalchemy>=2.0.0",
            
            # Machine Learning
            "scikit-learn>=1.3.0",
            "xgboost>=1.7.0",
            "lightgbm>=4.0.0",
            
            # Technical Analysis
            "ta-lib>=0.4.25",
            "pandas-ta>=0.3.14b",
            
            # Data processing
            "requests>=2.31.0",
            "websocket-client>=1.6.0",
            "aiohttp>=3.8.0",
            
            # Visualization
            "matplotlib>=3.7.0",
            "seaborn>=0.12.0",
            "plotly>=5.15.0",
            
            # Configuration
            "pydantic>=2.0.0",
            "pydantic-settings>=2.0.0",
            
            # Testing and development
            "pytest-asyncio>=0.21.0",
            "pytest-cov>=4.1.0",
        ],
        "dev": [
            "black>=23.0.0",
            "isort>=5.12.0",
            "flake8>=6.0.0",
            "mypy>=1.5.0",
            "pre-commit>=3.3.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "quant=cli:app",
        ],
    },
    include_package_data=True,
    package_data={
        "": ["*.md", "*.txt", "*.yml", "*.yaml"],
    },
)
