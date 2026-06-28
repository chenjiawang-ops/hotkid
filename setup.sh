#!/bin/bash
# ==============================================
# 飞书电商评论图片处理机器人 - 一键安装脚本
# ==============================================
# 用法: bash setup.sh
# 适用于: macOS / Linux (Windows 请使用 WSL)

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "=============================================="
echo "  飞书电商评论图片处理机器人 - 安装向导"
echo "=============================================="

# ── 检测 Python ──
echo ""
echo "[1/5] 检测 Python 环境..."
PYTHON=""
for py in python3.11 python3.10 python3.9 python3; do
    if command -v $py &> /dev/null; then
        PYTHON=$py
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo -e "${RED}❌ 未找到 Python 3.9+，请先安装 Python${NC}"
    exit 1
fi
echo -e "${GREEN}✅ 找到 Python: $($PYTHON --version)${NC}"

# ── 安装 Python 依赖 ──
echo ""
echo "[2/5] 安装 Python 依赖..."
$PYTHON -m pip install --quiet flask requests Pillow opencv-python-headless opencv-contrib-python-headless 2>&1 | tail -1

# 尝试安装可选依赖
$PYTHON -m pip install --quiet playwright 2>/dev/null && echo -e "${GREEN}✅ Playwright 已安装${NC}" || echo -e "${YELLOW}⚠️  Playwright 安装失败（非必需，仅爬虫需要）${NC}"
$PYTHON -m pip install --quiet oss2 2>/dev/null && echo -e "${GREEN}✅ 阿里云 OSS SDK 已安装${NC}" || echo -e "${YELLOW}⚠️  OSS SDK 安装失败（仅 FC 部署需要）${NC}"

# ── 安装 Playwright Chromium（可选）──
echo ""
echo "[3/5] 安装 Playwright Chromium 浏览器..."
if $PYTHON -c "import playwright" 2>/dev/null; then
    $PYTHON -m playwright install chromium 2>&1 | tail -2 && \
        echo -e "${GREEN}✅ Chromium 已安装${NC}" || \
        echo -e "${YELLOW}⚠️  Chromium 安装失败，爬虫功能将不可用${NC}"
else
    echo -e "${YELLOW}⚠️  跳过（Playwright 未安装）${NC}"
fi

# ── 配置环境变量 ──
echo ""
echo "[4/5] 配置环境变量..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}⚠️  已创建 .env 文件，请编辑填入你的飞书配置:${NC}"
    echo "   飞书开放平台: https://open.feishu.cn/app"
    echo "   需要填入 FEISHU_APP_ID 和 FEISHU_APP_SECRET"
    echo ""
    echo "   编辑命令: nano .env"
else
    echo -e "${GREEN}✅ .env 文件已存在${NC}"
fi

# ── 验证配置 ──
echo ""
echo "[5/5] 验证配置..."
source .env 2>/dev/null || true

if [ -z "$FEISHU_APP_ID" ] || [ "$FEISHU_APP_ID" = "your_app_id_here" ]; then
    echo -e "${YELLOW}⚠️  飞书应用 ID 未配置${NC}"
else
    echo -e "${GREEN}✅ FEISHU_APP_ID: ${FEISHU_APP_ID:0:10}...${NC}"
fi

if [ -z "$FEISHU_APP_SECRET" ] || [ "$FEISHU_APP_SECRET" = "your_app_secret_here" ]; then
    echo -e "${YELLOW}⚠️  飞书应用密钥未配置${NC}"
else
    echo -e "${GREEN}✅ FEISHU_APP_SECRET: ${FEISHU_APP_SECRET:0:8}...${NC}"
fi

# ── 完成 ──
echo ""
echo "=============================================="
echo -e "${GREEN}✅ 安装完成！${NC}"
echo ""
echo "启动命令:"
echo "  $PYTHON app.py"
echo ""
echo "端到端测试:"
echo "  $PYTHON test_e2e_full.py"
echo ""
echo "需要配置飞书开放平台 Webhook URL:"
echo "  https://webhook-feishu-service-ichdehhyzm.cn-hangzhou.fcapp.run/webhook/feishu"
echo "=============================================="
