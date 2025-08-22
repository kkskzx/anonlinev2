# anonline_v2 Docker 部署指南

## 项目概述
anonline_v2 是一个基于 Flask 的 GNSS 数据处理 Web 应用，支持用户上传、数据处理、图表生成等功能。

## 快速开始

### 1. 前置要求
- Docker 20.0+
- Docker Compose 2.0+

### 2. 部署步骤

#### Windows 用户：
```batch
# 运行部署脚本
build.bat
```

#### Linux/Mac 用户：
```bash
# 给脚本执行权限
chmod +x build.sh

# 运行部署脚本
./build.sh
```

#### 手动部署：
```bash
# 构建并启动服务
docker-compose up -d --build

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f anonline_v2
```

### 3. 访问应用
- 直接访问：http://localhost:8080
- 通过 Nginx：http://localhost:80

## 配置说明

### 环境变量配置
在 `.env` 文件中配置以下变量：

```env
# Flask 应用配置
SECRET_KEY=your-super-secret-key-change-this-in-production
FLASK_ENV=production
FLASK_DEBUG=False

# 数据库配置
SQLALCHEMY_DATABASE_URI=sqlite:///users.db

# 其他配置
UPLOAD_FOLDER=uploads
MAX_CONTENT_LENGTH=104857600  # 100MB
PORT=8080
```

### 数据持久化
- 用户上传文件：存储在 `uploads_data` Docker volume
- 数据库文件：存储在 `db_data` Docker volume

## 常用命令

### 服务管理
```bash
# 启动服务
docker-compose up -d

# 停止服务
docker-compose down

# 重启服务
docker-compose restart

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f anonline_v2
```

### 数据管理
```bash
# 备份数据库
docker cp anonline_v2:/app/instance/users.db ./backup/

# 备份上传文件
docker run --rm -v uploads_data:/data -v $(pwd):/backup alpine tar czf /backup/uploads_backup.tar.gz -C /data .

# 进入容器
docker-compose exec anonline_v2 bash
```

### 更新部署
```bash
# 拉取最新代码后重新构建
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

## 架构说明

### 服务组件
1. **anonline_v2**: 主应用容器
   - Python Flask 应用
   - GNSS 数据处理 (anubis)
   - 图表生成 (matplotlib)

2. **nginx**: 反向代理（可选）
   - 负载均衡
   - 静态文件缓存
   - SSL 终止

### 网络配置
- 应用端口：8080
- Nginx 端口：80, 443
- 内部网络：anonline_network

### 资源限制
- 内存限制：2GB
- CPU 限制：1 核
- 内存预留：512MB
- CPU 预留：0.5 核

## 生产环境优化

### 安全配置
1. 修改默认密钥：
   ```bash
   # 生成随机密钥
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

2. 启用 HTTPS：
   - 配置 SSL 证书
   - 取消注释 nginx.conf 中的 HTTPS 配置

3. 配置防火墙规则

### 监控和日志
```bash
# 查看资源使用情况
docker stats anonline_v2

# 查看健康检查状态
docker inspect anonline_v2 | grep Health -A 10

# 设置日志轮转
# 在 docker-compose.yaml 中添加 logging 配置
```

### 备份策略
```bash
# 创建备份脚本
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
mkdir -p ./backups/$DATE

# 备份数据库
docker cp anonline_v2:/app/instance/users.db ./backups/$DATE/

# 备份上传文件
docker run --rm -v uploads_data:/data -v $(pwd)/backups/$DATE:/backup alpine \
  tar czf /backup/uploads.tar.gz -C /data .
```

## 故障排除

### 常见问题

1. **容器启动失败**
   ```bash
   # 查看详细错误信息
   docker-compose logs anonline_v2
   
   # 检查端口占用
   netstat -tulpn | grep :8080
   ```

2. **数据库连接问题**
   ```bash
   # 检查数据库文件权限
   docker-compose exec anonline_v2 ls -la instance/
   
   # 重新初始化数据库
   docker-compose exec anonline_v2 python createdb.py
   ```

3. **文件上传失败**
   ```bash
   # 检查上传目录权限
   docker-compose exec anonline_v2 ls -la uploads/
   
   # 修复权限
   docker-compose exec anonline_v2 chmod 755 uploads/
   ```

4. **anubis 权限问题**
   ```bash
   # 检查 anubis 权限
   docker-compose exec anonline_v2 ls -la anubis
   
   # 修复权限
   docker-compose exec anonline_v2 chmod +x anubis
   ```

### 性能优化
1. 调整资源限制
2. 启用 Nginx 缓存
3. 使用 SSD 存储
4. 配置数据库连接池

## 联系信息
如有问题，请联系开发团队。