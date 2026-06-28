# ============================================================
# 飞书电商评论图片处理机器人 — FC Custom Container
# 基于 Python 3.9 + Playwright + Chromium Headless Shell
# ============================================================

FROM python:3.9-slim

LABEL maintainer="Feishu Bot"
LABEL description="飞书群机器人 - 淘宝/拼多多评论图片抓取+AI处理"

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV DEBIAN_FRONTEND=noninteractive
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright-browsers
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=0

WORKDIR /app

# ============================================================
# 阶段1: 安装系统依赖（Chromium所需的库）
# ============================================================
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Chromium 核心依赖
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libepoxy0 \
    libgbm1 \
    libglib2.0-0 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libx11-6 \
    libx11-xcb1 \
    libxcb-dri3-0 \
    libxcb1 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxi6 \
    libxkbcommon0 \
    libxrandr2 \
    libxrender1 \
    libxss1 \
    libxtst6 \
    fonts-liberation \
    libu2f-udev \
    libvulkan1 \
    xdg-utils \
    # 通用工具
    curl \
    ca-certificates \
    # 清理缓存
    && rm -rf /var/lib/apt/lists/*

# ============================================================
# 阶段2: 安装 Python 依赖
# ============================================================
COPY requirements-docker.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# ============================================================
# 阶段3: 安装 Playwright + Chromium（仅 headless shell）
# ============================================================
RUN python -m playwright install --with-deps chromium-headless-shell

# ============================================================
# 阶段4: 复制应用代码
# ============================================================
# 核心模块
COPY feishu_api.py /app/
COPY task_manager.py /app/

# 爬虫模块
COPY crawlers/ /app/crawlers/

# 图片处理器
COPY image_processor/ /app/image_processor/

# FC 部署模块（OSS 任务管理）
COPY fc_deploy/ /app/fc_deploy/

# 应用入口
COPY fc_app_container.py /app/

# ============================================================
# 阶段5: 运行时配置
# ============================================================

# FC Custom Container 默认端口
EXPOSE 9000

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:9000/health || exit 1

# 启动 Flask 应用（监听 0.0.0.0:9000）
CMD ["python", "fc_app_container.py"]
