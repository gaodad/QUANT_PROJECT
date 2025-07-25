# 量化交易框架 (Quantitative Trading Framework)

一个完整的量化交易框架，支持加密货币和A股市场的数据获取、因子分析、策略回测和实盘交易。

## 🚀 特性

### 数据层
- **多数据源支持**: Binance API、A股数据接口 (akshare, tushare)
- **高性能存储**: ClickHouse 数据库
- **历史数据下载**: 自动化批量下载历史行情数据
- **实时数据流**: WebSocket 实时行情推送

### 因子库
- **技术指标因子**: 移动平均、RSI、MACD、布林带等 60+ 技术指标
- **量价因子**: 成交量、价格动量、资金流向因子
- **基本面因子**: 财务指标、估值因子 (A股)
- **因子计算引擎**: 批量并行计算，支持增量更新

### 策略框架
- **回测引擎**: 基于 backtrader 的专业回测框架
- **策略基类**: 内置风险管理、仓位管理
- **性能分析**: 夏普比率、最大回撤、胜率等指标
- **参数优化**: 网格搜索、遗传算法优化

### 交易系统
- **订单管理**: 智能订单路由、状态跟踪
- **风控系统**: 实时风险监控、止损止盈
- **交易接口**: Binance、券商接口封装

## 📦 安装

### 环境要求
- Python 3.9+
- Conda 环境管理
- ClickHouse 数据库 (可选)

### 安装步骤

1. **激活 conda 环境**
```bash
conda activate quant-env
```

2. **安装依赖**
```bash
pip install -e .
```

3. **配置环境变量**
```bash
cp .env.example .env
# 编辑 .env 文件，填入你的 API 密钥
```

4. **初始化数据库** (可选)
```bash
python cli.py init-db
```

## 🎯 快速开始

### 1. 查看框架信息
```bash
python cli.py info
```

### 2. 运行示例工作流
```bash
python cli.py run-example
```

### 3. 测试回测功能
```bash
python cli.py test-backtest
```

### 4. 查看系统状态
```bash
python cli.py show-status
```

## 📊 使用示例

### 技术因子计算
```python
from common.factors.technical_factors import TechnicalFactors
import pandas as pd

# 创建示例数据
data = pd.DataFrame({
    'timestamp': pd.date_range('2023-01-01', periods=100),
    'open': range(100, 200),
    'high': range(105, 205),
    'low': range(95, 195),
    'close': range(102, 202),
    'volume': range(1000, 1100)
})

# 计算技术因子
tech_factors = TechnicalFactors()
result = tech_factors.calculate_all_factors(data)

print(f"原始列数: {len(data.columns)}")
print(f"添加因子后: {len(result.columns)}")
```

### 策略回测
```python
from backtesting.backtest_engine import BacktestEngine
from backtesting.strategies.base_strategy import BaseStrategy
import backtrader as bt

# 定义简单移动平均策略
class SMAStrategy(BaseStrategy):
    params = (('ma_period', 20),)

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

# 运行回测
engine = BacktestEngine()
engine.add_strategy(SMAStrategy, ma_period=20)
engine.add_data_from_dataframe(data, 'TEST')
results = engine.run()

print(f"总收益: {results['total_return']:.2%}")
```

## 🏗️ 项目结构

```
quant_project/
├── config/                 # 配置文件
│   ├── settings.py         # 全局配置
│   └── logging.py          # 日志配置
├── common/                 # 公共模块
│   ├── database/           # 数据库客户端
│   ├── data_sources/       # 数据源接口
│   ├── factors/            # 因子库
│   └── models/             # 机器学习模型
├── backtesting/            # 回测系统
│   ├── strategies/         # 交易策略
│   └── performance/        # 性能分析
├── live/                   # 实盘交易
├── tests/                  # 测试文件
├── cli.py                  # 命令行工具
└── README.md
```

## 🧪 测试

运行测试套件：
```bash
pytest tests/ -v
```

## 🔧 配置说明

主要配置项在 `.env` 文件中：

```bash
# 数据库配置
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9000
CLICKHOUSE_DATABASE=quant_db

# Binance API
BINANCE_API_KEY=your_api_key
BINANCE_API_SECRET=your_api_secret
BINANCE_TESTNET=true

# 风险管理
TRADING_MAX_POSITION_SIZE=0.1
TRADING_STOP_LOSS_PCT=0.05
TRADING_TAKE_PROFIT_PCT=0.10
```

## 📈 技术指标

框架内置 60+ 技术指标，包括：

- **移动平均**: SMA, EMA, WMA, MACD
- **动量指标**: ROC, Momentum, RSI
- **波动率**: 布林带, ATR, 波动率
- **成交量**: OBV, VPT, VWAP, CMF
- **趋势指标**: ADX, SAR, CCI, Aroon
- **震荡指标**: Stochastic, Williams %R, MFI

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License

## ⚠️ 免责声明

本框架仅供学习和研究使用。实盘交易有风险，投资需谨慎。
