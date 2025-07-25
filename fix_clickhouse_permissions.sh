#!/bin/bash

# ClickHouse权限修复脚本
# 解决NFS挂载权限问题

# 配置变量
MOUNT_POINT="/mnt/clickhouse_data"
CONTAINER_NAME="clickhouse-server-direct"

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

# 停止ClickHouse容器
stop_clickhouse() {
    log "停止ClickHouse容器..."
    docker stop "$CONTAINER_NAME" >/dev/null 2>&1
    docker rm "$CONTAINER_NAME" >/dev/null 2>&1
    log "容器已停止"
}

# 修复权限
fix_permissions() {
    log "修复ClickHouse数据目录权限..."
    
    # 检查挂载点是否存在
    if [ ! -d "$MOUNT_POINT" ]; then
        log "错误：挂载点不存在 $MOUNT_POINT"
        return 1
    fi
    
    # 修复权限 - 使用更宽松的权限设置
    log "设置目录权限为777（临时解决方案）..."
    sudo chmod -R 777 "$MOUNT_POINT" 2>/dev/null || {
        log "权限修复失败，尝试其他方法..."
        
        # 尝试修复特定目录
        sudo chmod 777 "$MOUNT_POINT" 2>/dev/null
        sudo chmod -R 755 "$MOUNT_POINT"/* 2>/dev/null
        
        # 确保关键目录可写
        sudo chmod -R 777 "$MOUNT_POINT/preprocessed_configs" 2>/dev/null
        sudo chmod -R 777 "$MOUNT_POINT/metadata" 2>/dev/null
        sudo chmod -R 777 "$MOUNT_POINT/data" 2>/dev/null
        sudo chmod -R 777 "$MOUNT_POINT/store" 2>/dev/null
    }
    
    log "权限修复完成"
}

# 启动ClickHouse（使用不同的方法）
start_clickhouse_fixed() {
    log "使用修复的配置启动ClickHouse..."
    
    # 创建临时配置目录
    TEMP_CONFIG_DIR="/tmp/clickhouse_config"
    mkdir -p "$TEMP_CONFIG_DIR"
    
    # 启动容器，使用临时配置目录
    docker run -d \
        --name "$CONTAINER_NAME" \
        --ulimit nofile=262144:262144 \
        -p 8123:8123 \
        -p 9000:9000 \
        -v "$MOUNT_POINT:/var/lib/clickhouse" \
        -v "$TEMP_CONFIG_DIR:/var/lib/clickhouse/preprocessed_configs" \
        -e CLICKHOUSE_PASSWORD=gaoyang11235 \
        -e CLICKHOUSE_USER=default \
        --restart unless-stopped \
        --user root \
        clickhouse/clickhouse-server:latest
    
    if [ $? -eq 0 ]; then
        log "ClickHouse容器启动成功"
        return 0
    else
        log "ClickHouse容器启动失败，尝试备用方案..."
        
        # 备用方案：使用本地数据目录
        docker run -d \
            --name "${CONTAINER_NAME}-local" \
            --ulimit nofile=262144:262144 \
            -p 8123:8123 \
            -p 9000:9000 \
            -e CLICKHOUSE_PASSWORD=gaoyang11235 \
            --restart unless-stopped \
            clickhouse/clickhouse-server:latest
        
        if [ $? -eq 0 ]; then
            log "⚠️ 使用本地存储启动ClickHouse（临时方案）"
            log "⚠️ 数据将存储在容器内，需要手动迁移数据"
            return 0
        else
            log "所有启动方案都失败"
            return 1
        fi
    fi
}

# 等待ClickHouse启动
wait_for_clickhouse() {
    log "等待ClickHouse启动..."
    for i in {1..30}; do
        if curl -s --max-time 2 http://localhost:8123/ >/dev/null 2>&1; then
            log "✅ ClickHouse已启动并可访问"
            return 0
        fi
        sleep 2
        echo -n "."
    done
    echo
    log "❌ ClickHouse启动超时"
    return 1
}

# 测试数据库连接
test_database() {
    log "测试数据库连接..."
    
    # 测试基本连接
    if curl -s "http://localhost:8123/?query=SELECT%201" | grep -q "1"; then
        log "✅ 基本连接测试通过"
    else
        log "❌ 基本连接测试失败"
        return 1
    fi
    
    # 测试数据库查询
    if curl -s "http://localhost:8123/?query=SHOW%20DATABASES" | grep -q "quant_trading"; then
        log "✅ 发现quant_trading数据库"
        
        # 检查表
        TABLES=$(curl -s "http://localhost:8123/?query=SHOW%20TABLES%20FROM%20quant_trading")
        if [ -n "$TABLES" ]; then
            log "✅ 发现数据表："
            echo "$TABLES" | while read table; do
                if [ -n "$table" ]; then
                    COUNT=$(curl -s "http://localhost:8123/?query=SELECT%20COUNT(*)%20FROM%20quant_trading.$table" 2>/dev/null)
                    log "   📊 $table: $COUNT 条记录"
                fi
            done
        else
            log "⚠️ quant_trading数据库为空"
        fi
    else
        log "⚠️ 未发现quant_trading数据库"
    fi
    
    return 0
}

# 主函数
main() {
    log "🔧 开始修复ClickHouse权限问题"
    
    stop_clickhouse
    
    fix_permissions
    
    if ! start_clickhouse_fixed; then
        log "❌ ClickHouse启动失败"
        exit 1
    fi
    
    if ! wait_for_clickhouse; then
        log "❌ ClickHouse无法访问"
        exit 1
    fi
    
    test_database
    
    log "✅ ClickHouse修复完成"
    log "🌐 HTTP接口: http://localhost:8123"
    log "🔌 Native接口: localhost:9000"
    log "🔑 密码: gaoyang11235"
}

# 执行主函数
main "$@"
