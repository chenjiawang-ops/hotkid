# ============================================================
# 飞书电商评论图片处理机器人 — FC Custom Container
# 基于 Python 3.9 + Playwright + Chromium Headless Shell
#
# 构建: docker build --platform linux/amd64 -t feishu-bot .
# 运行: docker run -p 9000:9000 --env-file .env feishu-bot
# ============================================================

FROM python:3.9-slim

LABEL maintainer="Feishu Bot"
LABEL description="飞书群机器人 - 淘宝/拼多多评论图片抓取+AI处理"
LABEL version="2026-06-28-v2"

# ============================================================
# 环境变量
# ============================================================
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive \
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright-browsers \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=0 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FC_SERVER_PORT=9000 \
    TZ=Asia/Shanghai

WORKDIR /app

# ============================================================
# 阶段1: 安装系统依赖（Chromium Headless Shell 所需共享库）
# ============================================================
RUN apt-get update && apt-get install -y --no-install-recommends \
    libasound2 libatk-bridge2.0-0 libatk1.0-0 libatspi2.0-0 \
    libcups2 libdbus-1-3 libdrm2 libepoxy0 libgbm1 libglib2.0-0 \
    libgtk-3-0 libnspr4 libnss3 libpango-1.0-0 libpangocairo-1.0-0 \
    libx11-6 libx11-xcb1 libxcb-dri3-0 libxcb1 libxcomposite1 \
    libxcursor1 libxdamage1 libxext6 libxfixes3 libxi6 libxkbcommon0 \
    libxrandr2 libxrender1 libxss1 libxtst6 \
    fonts-liberation libu2f-udev libvulkan1 xdg-utils \
    curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*

# ============================================================
# 阶段2: Python 依赖（先复制 requirements 利用层缓存）
# ============================================================
COPY requirements-docker.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && rm -rf /root/.cache/pip

# ============================================================
# 阶段3: Playwright + Chromium Headless Shell
# ============================================================
RUN python -m playwright install --with-deps chromium-headless-shell \
    && rm -rf /root/.cache/ms-playwright

# ============================================================
# 阶段4: 应用代码（分层复制，代码变更不破坏依赖缓存）
# ============================================================
COPY feishu_api.py task_manager.py /app/
COPY crawlers/ /app/crawlers/
COPY image_processor/ /app/image_processor/
COPY fc_app_container.py /app/
COPY fc_deploy/ /app/fc_deploy/

# ============================================================
# 阶段5: 运行时
# ============================================================
EXPOSE 9000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=30s \
    CMD curl -sf http://localhost:9000/health || exit 1

CMD ["python", "fc_app_container.py"]
