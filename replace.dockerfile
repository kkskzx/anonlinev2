FROM ubuntu:20.04

# 避免交互式安装时的提示
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Asia/Shanghai

# 更新系统并安装基础依赖
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    wget \
    curl \
    unzip \
    gcc \
    g++ \
    make \
    gfortran \
    libgfortran5 \
    libc6-dev \
    zlib1g-dev \
    libffi-dev \
    libssl-dev \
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

# 先复制requirements.txt（如果存在）以利用Docker缓存
COPY requirements.txt* ./

# 创建Python虚拟环境并安装依赖
RUN python3 -m venv .venv
RUN .venv/bin/pip install --upgrade pip

# 如果有requirements.txt则使用，否则安装基础依赖
RUN if [ -f requirements.txt ]; then \
        .venv/bin/pip install -r requirements.txt; \
    else \
        .venv/bin/pip install \
            Flask==2.3.3 \
            Flask-SQLAlchemy==3.0.5 \
            Flask-Login==0.6.3 \
            Werkzeug==2.3.7 \
            matplotlib==3.7.2 \
            numpy==1.24.3 \
            pandas==2.0.3 \
            requests==2.31.0; \
    fi

# 复制项目文件
COPY . /app/

# 设置anubis二进制权限
RUN if [ -f /app/anubis ]; then chmod +x /app/anubis; fi

# 创建必要的目录并设置权限
RUN mkdir -p /app/uploads /app/static /app/templates && \
    chmod 755 /app/uploads

# 初始化数据库
RUN .venv/bin/python createdb.py

# 暴露端口
EXPOSE 8080

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/ || exit 1

# 启动应用
CMD [".venv/bin/python", "app1.py"]