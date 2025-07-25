#!/bin/bash

# ClickHouse 直连NAS启动脚本
# 确保NFS挂载并启动ClickHouse容器，数据直接存储在NAS上

# 配置变量
NAS_IP="192.168.3.186"
NFS_EXPORT="/volume1/quant_data"
MOUNT_POINT="/mnt/clickhouse_data"
CONTAINER_NAME="clickhouse-server-direct"
CLICKHOUSE_DATA_DIR="/mnt/clickhouse_data/databases/clickhouse_direct"

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

# 检查NFS挂载
check_nfs_mount() {
    if mountpoint -q "$MOUNT_POINT"; then
        log "NFS已挂载"
        return 0
    fi
    
    log "NFS未挂载，尝试挂载..."
    sudo mount -t nfs "$NAS_IP:$NFS_EXPORT" "$MOUNT_POINT"
    
    if [ $? -eq 0 ]; then
        log "NFS挂载成功"
        return 0
    else
        log "NFS挂载失败"
        return 1
    fi
}

# 创建ClickHouse数据目录
create_clickhouse_dir() {
    if [ ! -d "$CLICKHOUSE_DATA_DIR" ]; then
        log "创建ClickHouse数据目录: $CLICKHOUSE_DATA_DIR"
        mkdir -p "$CLICKHOUSE_DATA_DIR"
    fi
    
    # 设置权限
    if command -v clickhouse >/dev/null 2>&1; then
        sudo chown -R clickhouse:clickhouse "$CLICKHOUSE_DATA_DIR"
        log "设置ClickHouse目录权限"
    fi
}

# 启动ClickHouse容器
start_clickhouse() {
    # 检查容器是否已经运行
    if docker ps | grep -q "$CONTAINER_NAME"; then
        log "ClickHouse容器已在运行"
        return 0
    fi
    
    # 停止并删除已存在的容器
    if docker ps -a | grep -q "$CONTAINER_NAME"; then
        log "停止并删除已存在的容器"
        docker stop "$CONTAINER_NAME" >/dev/null 2>&1
        docker rm "$CONTAINER_NAME" >/dev/null 2>&1
    fi
    
    log "启动ClickHouse容器，数据直接存储在NAS"
    # 使用root用户运行以避免权限问题，并设置宽松的权限
    chmod -R 777 "$CLICKHOUSE_DATA_DIR" 2>/dev/null || true
    docker run -d \
        --name "$CONTAINER_NAME" \
        --ulimit nofile=262144:262144 \
        -p 8123:8123 \
        -p 9000:9000 \
        -v "$CLICKHOUSE_DATA_DIR:/var/lib/clickhouse" \
        -e CLICKHOUSE_PASSWORD=gaoyang11235 \
        --user root \
        --restart unless-stopped \
        clickhouse/clickhouse-server:latest
    
    if [ $? -eq 0 ]; then
        log "ClickHouse容器启动成功"
        return 0
    else
        log "ClickHouse容器启动失败"
        return 1
    fi
}

# 等待ClickHouse启动
wait_for_clickhouse() {
    log "等待ClickHouse启动..."
    for i in {1..30}; do
        if curl -s --max-time 2 http://localhost:8123/ >/dev/null 2>&1; then
            log "ClickHouse已启动并可访问"
            return 0
        fi
        sleep 2
    done
    log "ClickHouse启动超时"
    return 1
}

# 验证数据存储
verify_storage() {
    log "验证数据存储位置..."
    if [ -d "$CLICKHOUSE_DATA_DIR/data" ]; then
        log "✅ 数据确实存储在NAS上: $CLICKHOUSE_DATA_DIR"
        return 0
    else
        log "❌ 数据目录不存在"
        return 1
    fi
}

# 主函数
main() {
    log "开始启动ClickHouse直连NAS模式"
    
    if ! check_nfs_mount; then
        log "NFS挂载失败，退出"
        exit 1
    fi
    
#    create_clickhouse_dir
    
    if ! start_clickhouse; then
        log "ClickHouse启动失败，退出"
        exit 1
    fi
    
    if ! wait_for_clickhouse; then
        log "ClickHouse无法访问，退出"
        exit 1
    fi
    
    verify_storage
    
    log "✅ ClickHouse直连NAS启动完成"
    log "📊 数据实时存储在NAS: $CLICKHOUSE_DATA_DIR"
    log "🌐 HTTP接口: http://localhost:8123"
    log "🔌 Native接口: localhost:9000"
    log "🔑 密码: gaoyang11235"
}

# 执行主函数
main "$@"
