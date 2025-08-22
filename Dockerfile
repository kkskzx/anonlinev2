FROM python:3.9-slim

# 避免交互式安装时的提示
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Asia/Shanghai
ENV PYTHONUNBUFFERED=1

# 更新系统并安装基础依赖
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    make \
    gfortran \
    libgfortran5 \
    wget \
    curl \
    unzip \
    && rm -rf /var/lib/apt/lists/*

# 安装中文字体支持（用于matplotlib绘图）
RUN apt-get update && apt-get install -y \
    fonts-noto-cjk \
    fonts-wqy-zenhei \
    fonts-wqy-microhei \
    fontconfig \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

# 设置工作目录
WORKDIR /app

# 复制requirements.txt并安装Python依赖
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# 复制项目文件
COPY . .

# 设置anubis二进制权限（如果存在）
RUN if [ -f anubis ]; then chmod +x anubis; fi

# 创建必要的目录
RUN mkdir -p uploads static templates config instance && \
    chmod 755 uploads

# 暴露端口
EXPOSE 8080

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8080/ || exit 1

# 使用非root用户运行应用（安全最佳实践）
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

# 启动应用
CMD ["python", "app1.py"]