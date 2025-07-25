#!/usr/bin/env python3
"""
数据库恢复脚本 - 从NAS上的数据恢复ClickHouse数据库
"""

import requests
import time
import os

# ClickHouse连接配置
CLICKHOUSE_URL = "http://localhost:8123"
CLICKHOUSE_USER = "default"
CLICKHOUSE_PASSWORD = "gaoyang11235"

def execute_query(query, params=None):
    """执行ClickHouse查询"""
    try:
        auth = (CLICKHOUSE_USER, CLICKHOUSE_PASSWORD)
        response = requests.post(CLICKHOUSE_URL, auth=auth, data=query, params=params)
        if response.status_code == 200:
            return response.text.strip()
        else:
            print(f"❌ 查询失败: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return None

def create_database():
    """创建quant_trading数据库"""
    print("📊 创建quant_trading数据库...")
    
    query = "CREATE DATABASE IF NOT EXISTS quant_trading"
    result = execute_query(query)
    if result is not None:
        print("✅ 数据库创建成功")
        return True
    return False

def create_tables():
    """创建所有必要的表"""
    print("🔨 创建数据表...")
    
    tables = {
        "crypto_klines_1d": """
        CREATE TABLE IF NOT EXISTS quant_trading.crypto_klines_1d (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYear(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """,
        
        "crypto_klines_1m": """
        CREATE TABLE IF NOT EXISTS quant_trading.crypto_klines_1m (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYYYYMM(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """,
        
        "futures_klines_1d": """
        CREATE TABLE IF NOT EXISTS quant_trading.futures_klines_1d (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYear(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """,
        
        "futures_klines_1m": """
        CREATE TABLE IF NOT EXISTS quant_trading.futures_klines_1m (
            timestamp DateTime64(3),
            symbol String,
            interval String,
            open Float64,
            high Float64,
            low Float64,
            close Float64,
            volume Float64,
            quote_volume Float64,
            trade_count UInt64,
            taker_buy_base_volume Float64,
            taker_buy_quote_volume Float64,
            date Date MATERIALIZED toDate(timestamp)
        ) ENGINE = MergeTree()
        PARTITION BY (symbol, toYYYYMM(timestamp))
        ORDER BY (symbol, timestamp)
        SETTINGS index_granularity = 8192
        """
    }
    
    for table_name, create_sql in tables.items():
        print(f"   创建表 {table_name}...")
        result = execute_query(create_sql)
        if result is not None:
            print(f"   ✅ {table_name} 创建成功")
        else:
            print(f"   ❌ {table_name} 创建失败")
            return False
    
    return True

def check_recovery_status():
    """检查恢复状态"""
    print("🔍 检查数据库状态...")
    
    # 检查数据库
    databases = execute_query("SHOW DATABASES")
    if databases and "quant_trading" in databases:
        print("✅ quant_trading数据库存在")
    else:
        print("❌ quant_trading数据库不存在")
        return False
    
    # 检查表
    tables = execute_query("SHOW TABLES FROM quant_trading")
    if tables:
        print("📊 发现的表:")
        for table in tables.split('\n'):
            if table.strip():
                count = execute_query(f"SELECT COUNT(*) FROM quant_trading.{table.strip()}")
                print(f"   📈 {table.strip()}: {count} 条记录")
    else:
        print("⚠️ 没有发现表")
    
    return True

def main():
    """主函数"""
    print("🔧 ClickHouse数据库恢复工具")
    print("=" * 50)
    
    # 测试连接
    print("🔌 测试ClickHouse连接...")
    result = execute_query("SELECT 1")
    if result != "1":
        print("❌ ClickHouse连接失败")
        return
    print("✅ ClickHouse连接成功")
    
    # 创建数据库
    if not create_database():
        print("❌ 数据库创建失败")
        return
    
    # 创建表
    if not create_tables():
        print("❌ 表创建失败")
        return
    
    # 检查状态
    check_recovery_status()
    
    print("\n" + "=" * 50)
    print("✅ 数据库结构恢复完成！")
    print("💡 现在您可以:")
    print("   1. 使用断点续传下载脚本重新下载数据")
    print("   2. 或者尝试从备份中恢复数据")
    print("🌐 ClickHouse访问地址: http://localhost:8123")
    print("🔑 用户名: default, 密码: gaoyang11235")

if __name__ == "__main__":
    main()
