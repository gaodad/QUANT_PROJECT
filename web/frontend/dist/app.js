// React components for the Quantitative Trading Framework Web UI

const { useState, useEffect, useCallback } = React;

// API utility functions
const api = {
  baseUrl: '',

  async get(endpoint) {
    const response = await fetch(`${this.baseUrl}/api${endpoint}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  },

  async post(endpoint, data) {
    const response = await fetch(`${this.baseUrl}/api${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }
};

// Main Dashboard Component
function Dashboard() {
  const [activeTab, setActiveTab] = useState('overview');
  const [systemStatus, setSystemStatus] = useState([]);
  const [loading, setLoading] = useState(false);

  const loadSystemStatus = useCallback(async () => {
    try {
      setLoading(true);
      const status = await api.get('/status');
      setSystemStatus(status);
    } catch (error) {
      console.error('Failed to load system status:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSystemStatus();
  }, [loadSystemStatus]);

  const tabs = [
    { id: 'overview', name: 'Overview', icon: 'fas fa-tachometer-alt' },
    { id: 'data', name: 'Data Management', icon: 'fas fa-database' },
    { id: 'factors', name: 'Factor Analysis', icon: 'fas fa-chart-line' },
    { id: 'backtest', name: 'Backtesting', icon: 'fas fa-history' },
    { id: 'live', name: 'Live Trading', icon: 'fas fa-broadcast-tower' },
    { id: 'settings', name: 'Settings', icon: 'fas fa-cog' }
  ];

  return (
    <div className="min-h-screen bg-gray-100">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-4">
            <div className="flex items-center">
              <i className="fas fa-chart-line text-blue-600 text-2xl mr-3"></i>
              <h1 className="text-2xl font-bold text-gray-900">Quantitative Trading Framework</h1>
            </div>
            <div className="flex items-center space-x-4">
              <button
                onClick={loadSystemStatus}
                className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 transition-colors"
                disabled={loading}
              >
                <i className="fas fa-sync-alt mr-2"></i>
                {loading ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex">
          {/* Sidebar */}
          <div className="w-64 bg-white rounded-lg shadow-sm mr-8">
            <nav className="p-4">
              {tabs.map(tab => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`w-full text-left px-4 py-3 rounded-md mb-2 transition-colors ${activeTab === tab.id
                      ? 'bg-blue-600 text-white'
                      : 'text-gray-700 hover:bg-gray-100'
                    }`}
                >
                  <i className={`${tab.icon} mr-3`}></i>
                  {tab.name}
                </button>
              ))}
            </nav>
          </div>

          {/* Main Content */}
          <div className="flex-1">
            {activeTab === 'overview' && <OverviewTab systemStatus={systemStatus} />}
            {activeTab === 'data' && <DataManagementTab />}
            {activeTab === 'factors' && <FactorAnalysisTab />}
            {activeTab === 'backtest' && <BacktestingTab />}
            {activeTab === 'live' && <LiveTradingTab />}
            {activeTab === 'settings' && <SettingsTab />}
          </div>
        </div>
      </div>
    </div>
  );
}

// Overview Tab Component
function OverviewTab({ systemStatus }) {
  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">System Status</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {systemStatus.map((item, index) => (
            <div key={index} className="border rounded-lg p-4">
              <div className="flex items-center justify-between">
                <h3 className="font-medium text-gray-900">{item.component}</h3>
                <span className="text-sm">{item.status}</span>
              </div>
              <p className="text-sm text-gray-600 mt-1">{item.details}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-lg shadow-sm p-6">
          <div className="flex items-center">
            <i className="fas fa-database text-blue-600 text-2xl mr-4"></i>
            <div>
              <h3 className="text-lg font-semibold">Data Sources</h3>
              <p className="text-gray-600">Binance, A-shares</p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-sm p-6">
          <div className="flex items-center">
            <i className="fas fa-chart-bar text-green-600 text-2xl mr-4"></i>
            <div>
              <h3 className="text-lg font-semibold">Technical Indicators</h3>
              <p className="text-gray-600">109+ Factors</p>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-sm p-6">
          <div className="flex items-center">
            <i className="fas fa-robot text-purple-600 text-2xl mr-4"></i>
            <div>
              <h3 className="text-lg font-semibold">Strategies</h3>
              <p className="text-gray-600">SMA, Advanced, ML</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// Data Management Tab Component
function DataManagementTab() {
  const [downloadForm, setDownloadForm] = useState({
    market: 'crypto',
    symbols: 'BTC/USDT,ETH/USDT',
    days: 30,
    save_db: true
  });
  const [downloading, setDownloading] = useState(false);
  const [downloadResult, setDownloadResult] = useState(null);

  const handleDownload = async () => {
    try {
      setDownloading(true);
      setDownloadResult(null);

      const symbols = downloadForm.symbols.split(',').map(s => s.trim());
      const response = await api.post('/data/download', {
        market: downloadForm.market,
        symbols: symbols,
        days: downloadForm.days,
        save_db: downloadForm.save_db
      });

      // Poll for task completion
      const taskId = response.task_id;
      const pollInterval = setInterval(async () => {
        try {
          const taskStatus = await api.get(`/tasks/${taskId}`);
          if (taskStatus.status === 'completed') {
            setDownloadResult(taskStatus.result);
            setDownloading(false);
            clearInterval(pollInterval);
          } else if (taskStatus.status === 'failed') {
            setDownloadResult({ success: false, message: taskStatus.error });
            setDownloading(false);
            clearInterval(pollInterval);
          }
        } catch (error) {
          console.error('Failed to poll task status:', error);
          setDownloading(false);
          clearInterval(pollInterval);
        }
      }, 2000);

    } catch (error) {
      console.error('Download failed:', error);
      setDownloadResult({ success: false, message: error.message });
      setDownloading(false);
    }
  };

  const initializeDatabase = async () => {
    try {
      await api.post('/database/init');
      alert('Database initialized successfully!');
    } catch (error) {
      alert(`Failed to initialize database: ${error.message}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Database Management</h2>
        <button
          onClick={initializeDatabase}
          className="bg-green-600 text-white px-4 py-2 rounded-md hover:bg-green-700 transition-colors"
        >
          <i className="fas fa-database mr-2"></i>
          Initialize Database
        </button>
      </div>

      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Download Historical Data</h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Market</label>
            <select
              value={downloadForm.market}
              onChange={(e) => setDownloadForm({ ...downloadForm, market: e.target.value })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            >
              <option value="crypto">Cryptocurrency</option>
              <option value="stock">Stock Market</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Days</label>
            <input
              type="number"
              value={downloadForm.days}
              onChange={(e) => setDownloadForm({ ...downloadForm, days: parseInt(e.target.value) })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
              min="1"
              max="365"
            />
          </div>
        </div>

        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">Symbols (comma-separated)</label>
          <input
            type="text"
            value={downloadForm.symbols}
            onChange={(e) => setDownloadForm({ ...downloadForm, symbols: e.target.value })}
            className="w-full border border-gray-300 rounded-md px-3 py-2"
            placeholder="BTC/USDT,ETH/USDT"
          />
        </div>

        <div className="mb-4">
          <label className="flex items-center">
            <input
              type="checkbox"
              checked={downloadForm.save_db}
              onChange={(e) => setDownloadForm({ ...downloadForm, save_db: e.target.checked })}
              className="mr-2"
            />
            Save to Database
          </label>
        </div>

        <button
          onClick={handleDownload}
          disabled={downloading}
          className="bg-blue-600 text-white px-6 py-2 rounded-md hover:bg-blue-700 transition-colors disabled:opacity-50"
        >
          <i className="fas fa-download mr-2"></i>
          {downloading ? 'Downloading...' : 'Download Data'}
        </button>

        {downloadResult && (
          <div className={`mt-4 p-4 rounded-md ${downloadResult.success ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
            <p>{downloadResult.message}</p>
            {downloadResult.success && (
              <div className="mt-2 text-sm">
                <p>Datasets: {downloadResult.datasets}</p>
                <p>Total Records: {downloadResult.total_records?.toLocaleString()}</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// Factor Analysis Tab Component
function FactorAnalysisTab() {
  const [calculating, setCalculating] = useState(false);
  const [calculationResult, setCalculationResult] = useState(null);

  const calculateFactors = async () => {
    try {
      setCalculating(true);
      setCalculationResult(null);

      const response = await api.post('/factors/calculate', {
        symbols: ['BTC/USDT', 'ETH/USDT'],
        factor_types: ['technical', 'momentum', 'volatility', 'volume']
      });

      // Poll for task completion
      const taskId = response.task_id;
      const pollInterval = setInterval(async () => {
        try {
          const taskStatus = await api.get(`/tasks/${taskId}`);
          if (taskStatus.status === 'completed') {
            setCalculationResult(taskStatus.result);
            setCalculating(false);
            clearInterval(pollInterval);
          } else if (taskStatus.status === 'failed') {
            setCalculationResult({ success: false, message: taskStatus.error });
            setCalculating(false);
            clearInterval(pollInterval);
          }
        } catch (error) {
          console.error('Failed to poll task status:', error);
          setCalculating(false);
          clearInterval(pollInterval);
        }
      }, 2000);

    } catch (error) {
      console.error('Factor calculation failed:', error);
      setCalculationResult({ success: false, message: error.message });
      setCalculating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Technical Factor Analysis</h2>

        <div className="mb-4">
          <h3 className="text-lg font-medium mb-2">Available Factor Categories</h3>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            {[
              'Basic Indicators', 'Moving Averages', 'Momentum',
              'Volatility', 'Volume', 'Trend', 'Patterns'
            ].map(category => (
              <div key={category} className="border rounded-lg p-3 text-center">
                <i className="fas fa-chart-line text-blue-600 mb-2"></i>
                <p className="text-sm font-medium">{category}</p>
              </div>
            ))}
          </div>
        </div>

        <button
          onClick={calculateFactors}
          disabled={calculating}
          className="bg-purple-600 text-white px-6 py-2 rounded-md hover:bg-purple-700 transition-colors disabled:opacity-50"
        >
          <i className="fas fa-calculator mr-2"></i>
          {calculating ? 'Calculating...' : 'Calculate All Factors'}
        </button>

        {calculationResult && (
          <div className={`mt-4 p-4 rounded-md ${calculationResult.success ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
            <p>{calculationResult.message}</p>
            {calculationResult.success && (
              <div className="mt-2">
                <p className="font-medium">Total Factors: {calculationResult.total_factors}</p>
                <div className="mt-2 text-sm">
                  {Object.entries(calculationResult.results || {}).map(([symbol, count]) => (
                    <p key={symbol}>{symbol}: {count} factors</p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// Backtesting Tab Component
function BacktestingTab() {
  const [backtestForm, setBacktestForm] = useState({
    strategy_name: 'SMA',
    symbol: 'BTC/USDT',
    initial_cash: 100000,
    start_date: '',
    end_date: ''
  });
  const [backtesting, setBacktesting] = useState(false);
  const [backtestResult, setBacktestResult] = useState(null);

  const runBacktest = async () => {
    try {
      setBacktesting(true);
      setBacktestResult(null);

      const result = await api.post('/backtest/run', backtestForm);
      setBacktestResult(result);

    } catch (error) {
      console.error('Backtest failed:', error);
      setBacktestResult({
        success: false,
        message: error.message,
        initial_cash: backtestForm.initial_cash,
        final_value: backtestForm.initial_cash,
        total_return: 0,
        sharpe_ratio: 0,
        max_drawdown: 0,
        total_trades: 0
      });
    } finally {
      setBacktesting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Strategy Backtesting</h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Strategy</label>
            <select
              value={backtestForm.strategy_name}
              onChange={(e) => setBacktestForm({ ...backtestForm, strategy_name: e.target.value })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            >
              <option value="SMA">Simple Moving Average</option>
              <option value="ADVANCED">Advanced Technical</option>
              <option value="MEANREVERSION">Mean Reversion</option>
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Symbol</label>
            <input
              type="text"
              value={backtestForm.symbol}
              onChange={(e) => setBacktestForm({ ...backtestForm, symbol: e.target.value })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
              placeholder="BTC/USDT"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Initial Cash</label>
            <input
              type="number"
              value={backtestForm.initial_cash}
              onChange={(e) => setBacktestForm({ ...backtestForm, initial_cash: parseFloat(e.target.value) })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
              min="1000"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Start Date</label>
            <input
              type="date"
              value={backtestForm.start_date}
              onChange={(e) => setBacktestForm({ ...backtestForm, start_date: e.target.value })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">End Date</label>
            <input
              type="date"
              value={backtestForm.end_date}
              onChange={(e) => setBacktestForm({ ...backtestForm, end_date: e.target.value })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>
        </div>

        <button
          onClick={runBacktest}
          disabled={backtesting}
          className="bg-indigo-600 text-white px-6 py-2 rounded-md hover:bg-indigo-700 transition-colors disabled:opacity-50"
        >
          <i className="fas fa-play mr-2"></i>
          {backtesting ? 'Running Backtest...' : 'Run Backtest'}
        </button>

        {backtestResult && (
          <div className="mt-6">
            <h3 className="text-lg font-semibold mb-4">Backtest Results</h3>
            <div className={`p-4 rounded-md mb-4 ${backtestResult.success ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
              <p>{backtestResult.message}</p>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Initial Cash</h4>
                <p className="text-2xl font-bold text-blue-600">${backtestResult.initial_cash?.toLocaleString()}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Final Value</h4>
                <p className="text-2xl font-bold text-green-600">${backtestResult.final_value?.toLocaleString()}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Total Return</h4>
                <p className={`text-2xl font-bold ${backtestResult.total_return >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                  {(backtestResult.total_return * 100)?.toFixed(2)}%
                </p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Sharpe Ratio</h4>
                <p className="text-2xl font-bold text-purple-600">{backtestResult.sharpe_ratio?.toFixed(3)}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Max Drawdown</h4>
                <p className="text-2xl font-bold text-red-600">{(backtestResult.max_drawdown * 100)?.toFixed(2)}%</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Total Trades</h4>
                <p className="text-2xl font-bold text-gray-600">{backtestResult.total_trades}</p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// Live Trading Tab Component
function LiveTradingTab() {
  const [tradingForm, setTradingForm] = useState({
    strategy_name: 'SMA',
    symbols: 'BTC/USDT,ETH/USDT',
    dry_run: true
  });
  const [isTrading, setIsTrading] = useState(false);
  const [tradingStatus, setTradingStatus] = useState(null);

  const startTrading = async () => {
    try {
      setIsTrading(true);
      const symbols = tradingForm.symbols.split(',').map(s => s.trim());

      // This would start live trading - for demo purposes, we'll simulate
      setTradingStatus({
        active: true,
        strategy: tradingForm.strategy_name,
        symbols: symbols,
        dry_run: tradingForm.dry_run,
        start_time: new Date().toISOString(),
        daily_trades: 0,
        active_orders: 0,
        pnl: 0
      });

    } catch (error) {
      console.error('Failed to start trading:', error);
      setIsTrading(false);
    }
  };

  const stopTrading = () => {
    setIsTrading(false);
    setTradingStatus(null);
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Live Trading Control</h2>

        {!isTrading ? (
          <div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Strategy</label>
                <select
                  value={tradingForm.strategy_name}
                  onChange={(e) => setTradingForm({ ...tradingForm, strategy_name: e.target.value })}
                  className="w-full border border-gray-300 rounded-md px-3 py-2"
                >
                  <option value="SMA">Simple Moving Average</option>
                  <option value="ADVANCED">Advanced Technical</option>
                  <option value="MEANREVERSION">Mean Reversion</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">Symbols</label>
                <input
                  type="text"
                  value={tradingForm.symbols}
                  onChange={(e) => setTradingForm({ ...tradingForm, symbols: e.target.value })}
                  className="w-full border border-gray-300 rounded-md px-3 py-2"
                  placeholder="BTC/USDT,ETH/USDT"
                />
              </div>
            </div>

            <div className="mb-4">
              <label className="flex items-center">
                <input
                  type="checkbox"
                  checked={tradingForm.dry_run}
                  onChange={(e) => setTradingForm({ ...tradingForm, dry_run: e.target.checked })}
                  className="mr-2"
                />
                Dry Run Mode (No Real Trades)
              </label>
            </div>

            <button
              onClick={startTrading}
              className={`px-6 py-2 rounded-md text-white transition-colors ${tradingForm.dry_run
                  ? 'bg-blue-600 hover:bg-blue-700'
                  : 'bg-red-600 hover:bg-red-700'
                }`}
            >
              <i className="fas fa-play mr-2"></i>
              Start {tradingForm.dry_run ? 'Simulation' : 'Live Trading'}
            </button>
          </div>
        ) : (
          <div>
            <div className="bg-green-100 border border-green-400 text-green-700 px-4 py-3 rounded mb-4">
              <div className="flex items-center justify-between">
                <div>
                  <strong>Trading Active</strong> - {tradingStatus?.strategy} Strategy
                  {tradingStatus?.dry_run && <span className="ml-2 text-sm">(Simulation Mode)</span>}
                </div>
                <button
                  onClick={stopTrading}
                  className="bg-red-600 text-white px-4 py-2 rounded-md hover:bg-red-700 transition-colors"
                >
                  <i className="fas fa-stop mr-2"></i>
                  Stop Trading
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Symbols</h4>
                <p className="text-sm text-gray-600">{tradingStatus?.symbols?.join(', ')}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Daily Trades</h4>
                <p className="text-2xl font-bold text-blue-600">{tradingStatus?.daily_trades}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">Active Orders</h4>
                <p className="text-2xl font-bold text-orange-600">{tradingStatus?.active_orders}</p>
              </div>

              <div className="bg-gray-50 p-4 rounded-lg">
                <h4 className="font-medium text-gray-900">P&L</h4>
                <p className={`text-2xl font-bold ${tradingStatus?.pnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                  ${tradingStatus?.pnl?.toFixed(2)}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// Settings Tab Component
function SettingsTab() {
  const [settings, setSettings] = useState({
    api_keys: {
      binance_api_key: '',
      binance_secret_key: ''
    },
    trading: {
      max_position_size: 0.1,
      stop_loss: 0.02,
      take_profit: 0.04
    },
    database: {
      host: 'localhost',
      port: 9000
    }
  });

  const saveSettings = () => {
    // In a real app, this would save to backend
    alert('Settings saved successfully!');
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">API Configuration</h2>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Binance API Key</label>
            <input
              type="password"
              value={settings.api_keys.binance_api_key}
              onChange={(e) => setSettings({
                ...settings,
                api_keys: { ...settings.api_keys, binance_api_key: e.target.value }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
              placeholder="Enter your Binance API key"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Binance Secret Key</label>
            <input
              type="password"
              value={settings.api_keys.binance_secret_key}
              onChange={(e) => setSettings({
                ...settings,
                api_keys: { ...settings.api_keys, binance_secret_key: e.target.value }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
              placeholder="Enter your Binance secret key"
            />
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Trading Configuration</h2>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Max Position Size</label>
            <input
              type="number"
              step="0.01"
              value={settings.trading.max_position_size}
              onChange={(e) => setSettings({
                ...settings,
                trading: { ...settings.trading, max_position_size: parseFloat(e.target.value) }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Stop Loss (%)</label>
            <input
              type="number"
              step="0.01"
              value={settings.trading.stop_loss * 100}
              onChange={(e) => setSettings({
                ...settings,
                trading: { ...settings.trading, stop_loss: parseFloat(e.target.value) / 100 }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Take Profit (%)</label>
            <input
              type="number"
              step="0.01"
              value={settings.trading.take_profit * 100}
              onChange={(e) => setSettings({
                ...settings,
                trading: { ...settings.trading, take_profit: parseFloat(e.target.value) / 100 }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-xl font-semibold mb-4">Database Configuration</h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Host</label>
            <input
              type="text"
              value={settings.database.host}
              onChange={(e) => setSettings({
                ...settings,
                database: { ...settings.database, host: e.target.value }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Port</label>
            <input
              type="number"
              value={settings.database.port}
              onChange={(e) => setSettings({
                ...settings,
                database: { ...settings.database, port: parseInt(e.target.value) }
              })}
              className="w-full border border-gray-300 rounded-md px-3 py-2"
            />
          </div>
        </div>
      </div>

      <button
        onClick={saveSettings}
        className="bg-green-600 text-white px-6 py-2 rounded-md hover:bg-green-700 transition-colors"
      >
        <i className="fas fa-save mr-2"></i>
        Save Settings
      </button>
    </div>
  );
}

// Render the main application
ReactDOM.render(<Dashboard />, document.getElementById('root'));
