#!/bin/bash
set -e

echo "构建Docker镜像..."
docker-compose build

echo "启动服务..."
docker-compose up -d

echo "等待服务启动..."
sleep 10

echo "检查服务状态..."
docker-compose ps

echo ""
echo "应用已启动，访问地址："
echo "- 直接访问：http://localhost:8080"
echo "- 通过Nginx：http://localhost:80"

echo ""
echo "查看日志："
echo "docker-compose logs -f anonline_v2"

echo ""
echo "停止服务："
echo "docker-compose down"

echo ""
echo "重新构建："
echo "docker-compose down && docker-compose build --no-cache && docker-compose up -d"