# Quantitative Trading Framework - Web UI

一个现代化的Web界面，用于管理和操作量化交易框架的所有功能。

## 🌟 功能特性

### 📊 仪表板概览
- 系统状态实时监控
- 关键指标展示
- 组件健康状态检查

### 📈 数据管理
- 历史数据下载（加密货币、股票）
- 数据库初始化和管理
- 数据源配置

### 🔬 因子分析
- 109+技术指标计算
- 因子有效性分析
- 实时因子监控

### 🎯 策略回测
- 多策略支持（SMA、高级技术分析、均值回归）
- 详细的回测结果展示
- 性能指标分析（夏普比率、最大回撤等）

### 🚀 实时交易
- 实时交易控制面板
- 干运行模式支持
- 交易状态监控
- P&L实时跟踪

### ⚙️ 系统设置
- API密钥配置
- 交易参数设置
- 数据库连接配置

## 🚀 快速开始

### 方法一：使用启动脚本（推荐）

```bash
# 进入web目录
cd web

# 运行启动脚本
python start_web.py
```

启动脚本会自动：
- 检查并安装依赖
- 启动Web服务器
- 打开浏览器

### 方法二：手动启动

```bash
# 安装依赖
pip install -r web/requirements.txt

# 启动服务器
cd web/backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 访问Web界面

- **主界面**: http://localhost:8000
- **API文档**: http://localhost:8000/api/docs
- **ReDoc文档**: http://localhost:8000/api/redoc

## 📱 界面预览

### 主仪表板
- 系统状态卡片
- 快速操作按钮
- 关键指标展示

### 数据管理页面
- 数据下载表单
- 进度监控
- 结果展示

### 回测页面
- 策略选择
- 参数配置
- 结果可视化

### 实时交易页面
- 交易控制面板
- 实时状态监控
- P&L跟踪

## 🛠️ 技术架构

### 后端技术栈
- **FastAPI**: 现代化的Python Web框架
- **Uvicorn**: ASGI服务器
- **Pydantic**: 数据验证和序列化
- **BackgroundTasks**: 异步任务处理

### 前端技术栈
- **React**: 用户界面库
- **Tailwind CSS**: 实用优先的CSS框架
- **Font Awesome**: 图标库
- **原生JavaScript**: 无构建工具的简单部署

### API设计
- RESTful API设计
- 异步任务支持
- 实时状态更新
- 错误处理和验证

## 📋 API端点

### 系统管理
- `GET /api/status` - 获取系统状态
- `POST /api/database/init` - 初始化数据库
- `GET /api/health` - 健康检查

### 数据管理
- `POST /api/data/download` - 下载历史数据
- `GET /api/tasks/{task_id}` - 获取任务状态

### 因子分析
- `POST /api/factors/calculate` - 计算技术因子
- `GET /api/factors/list` - 获取可用因子列表

### 策略回测
- `POST /api/backtest/run` - 运行策略回测
- `GET /api/strategies/list` - 获取可用策略列表

### 实时交易
- `POST /api/trading/start` - 启动实时交易
- `POST /api/trading/stop/{task_id}` - 停止实时交易
- `GET /api/trading/status/{task_id}` - 获取交易状态

## 🔧 配置说明

### 环境变量
```bash
# 数据库配置
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=9000

# Binance API配置
BINANCE_API_KEY=your_api_key
BINANCE_SECRET_KEY=your_secret_key
BINANCE_TESTNET=true

# 交易配置
MAX_POSITION_SIZE=0.1
STOP_LOSS=0.02
TAKE_PROFIT=0.04
```

### 开发模式
```bash
# 启动开发服务器（自动重载）
cd web/backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 🚨 注意事项

1. **安全性**: 在生产环境中，请确保：
   - 使用HTTPS
   - 配置正确的CORS策略
   - 保护API密钥

2. **性能**: 
   - 大量数据处理使用后台任务
   - 实时更新通过轮询实现
   - 考虑使用WebSocket进行实时通信

3. **依赖**: 
   - 确保量化交易框架的所有依赖已安装
   - Web UI依赖于主框架的功能模块

## 🔄 更新和维护

### 添加新功能
1. 在后端添加新的API端点
2. 在前端添加对应的UI组件
3. 更新API文档

### 部署到生产环境
```bash
# 使用Gunicorn部署
pip install gunicorn
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:8000
```

## 📞 支持和反馈

如果您遇到问题或有改进建议，请：
1. 检查控制台错误信息
2. 查看API文档
3. 提交Issue或Pull Request

---

**享受您的量化交易之旅！** 🚀📈
