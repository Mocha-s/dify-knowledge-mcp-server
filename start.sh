#!/bin/bash

# Dify Knowledge MCP Server - 快速启动脚本

echo "🚀 Dify Knowledge MCP Server - 快速启动"
echo "========================================"

# 检查环境文件
if [ ! -f .env ]; then
    echo "⚠️  未找到 .env 文件，从模板创建..."
    cp .env.example .env
    echo "✅ 已创建 .env 文件，请编辑配置后重新运行"
    echo "📝 必需配置: DIFY_API_KEY"
    exit 1
fi

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装，请先安装 Docker"
    exit 1
fi

# 检查 Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose 未安装，请先安装 Docker Compose"
    exit 1
fi

echo "🔧 启动 Dify MCP Server..."
docker-compose up -d

echo "⏳ 等待服务启动..."
sleep 10

# 健康检查
if curl -f http://localhost:8000/health &> /dev/null; then
    echo "✅ 服务启动成功！"
    echo "🌐 访问地址: http://localhost:8000"
    echo "🏥 健康检查: http://localhost:8000/health"
    echo "📊 状态页面: http://localhost:8000/status"
else
    echo "❌ 服务启动失败，请检查日志："
    docker-compose logs
fi