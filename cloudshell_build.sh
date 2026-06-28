#!/bin/bash
# ============================================================
# 飞书Bot 纯云端构建 & 推送脚本
# 在阿里云 CloudShell 中运行: https://shell.aliyun.com
#
# 前置条件:
#   1. 已激活 ACR 个人版: https://cr.console.aliyun.com/cn-hangzhou/namespaces
#   2. 代码已推送到 Gitee: https://gitee.com/hotkidddd/feishu-bot
#
# 无需本地安装任何工具，全程在云端完成
# ============================================================
set -e

# ─── ACR 个人版配置 ───
ACR_REGISTRY="crpi-orqw81u1jm5ur8o0.cn-hangzhou.personal.cr.aliyuncs.com"
ACR_NAMESPACE="feishu-bot"
ACR_REPO="feishu-bot-container"
ACR_USERNAME="dingtalk_ccazuv"
ACR_PASSWORD="Aming0610."

# ─── Gitee 配置 ───
GITEE_TOKEN="9af3ad02b698600cda25ea0ad4a040a0"
GITEE_REPO="https://hotkidddd:${GITEE_TOKEN}@gitee.com/hotkidddd/feishu-bot.git"

IMAGE_FULL="${ACR_REGISTRY}/${ACR_NAMESPACE}/${ACR_REPO}:latest"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo ""
echo -e "${CYAN}========================================"
echo "  飞书Bot 纯云端 Docker 构建"
echo "  运行环境: CloudShell"
echo "  目标: ACR 个人版"
echo "========================================${NC}"
echo ""
echo -e "  Registry : ${ACR_REGISTRY}"
echo -e "  命名空间  : ${ACR_NAMESPACE}"
echo -e "  仓库      : ${ACR_REPO}"
echo ""

# ── Step 0: 环境检查 ──
echo -e "${YELLOW}[0/5] 环境检查...${NC}"

# 检查 Docker
if command -v docker &>/dev/null; then
    DOCKER_VERSION=$(docker --version 2>/dev/null || echo "unknown")
    echo -e "${GREEN}  ✅ Docker 已安装: ${DOCKER_VERSION}${NC}"
    
    # 尝试启动 dockerd（如果未运行）
    if ! docker info &>/dev/null 2>&1; then
        echo -e "${YELLOW}  Docker daemon 未运行，尝试启动...${NC}"
        if command -v sudo &>/dev/null; then
            sudo dockerd &>/tmp/dockerd.log &
        else
            dockerd &>/tmp/dockerd.log &
        fi
        # 等待 Docker daemon 就绪
        for i in $(seq 1 30); do
            if docker info &>/dev/null 2>&1; then
                echo -e "${GREEN}  ✅ Docker daemon 已启动${NC}"
                break
            fi
            sleep 1
        done
        if ! docker info &>/dev/null 2>&1; then
            echo -e "${RED}  ❌ Docker daemon 启动失败${NC}"
            echo ""
            echo "  CloudShell 可能不支持 Docker。"
            echo "  请使用备用方案：GitHub Actions 云端构建。"
            echo "  (联系 WorkBuddy 使用 GitHub Actions workflow)"
            exit 1
        fi
    else
        echo -e "${GREEN}  ✅ Docker daemon 运行中${NC}"
    fi
else
    echo -e "${RED}  ❌ Docker 未安装${NC}"
    echo ""
    echo "  CloudShell 不支持 Docker，请使用备用方案。"
    exit 1
fi
echo ""

# ── Step 1: ACR 登录 ──
echo -e "${YELLOW}[1/5] 登录 ACR 个人版...${NC}"
echo "${ACR_PASSWORD}" | docker login \
    --username="${ACR_USERNAME}" \
    --password-stdin \
    "${ACR_REGISTRY}" 2>&1 | tail -1
if [ $? -ne 0 ]; then
    echo -e "${RED}  ❌ ACR 登录失败${NC}"
    exit 1
fi
echo -e "${GREEN}  ✅ ACR 登录成功${NC}"
echo ""

# ── Step 2: 克隆代码 ──
echo -e "${YELLOW}[2/5] 克隆 Gitee 代码...${NC}"
BUILD_DIR="/tmp/feishu-bot-build-$$"
rm -rf "${BUILD_DIR}" 2>/dev/null || true
git clone --depth 1 "${GITEE_REPO}" "${BUILD_DIR}" 2>&1 | tail -3
COMMIT_MSG=$(git -C "${BUILD_DIR}" log -1 --format='%h - %s')
echo -e "${GREEN}  ✅ 代码就绪: ${COMMIT_MSG}${NC}"
echo ""

# ── Step 3: Docker 构建 ──
echo -e "${YELLOW}[3/5] Docker 构建 (预计 3-8 分钟)...${NC}"
echo "  📦 基础镜像: python:3.9-slim"
echo "  📦 Playwright + Chromium Headless Shell"
echo ""

cd "${BUILD_DIR}"

docker build \
    --platform linux/amd64 \
    -t "${IMAGE_FULL}" \
    --progress=plain \
    -f Dockerfile . 2>&1 | \
    grep -E "^(#[0-9]|Step|Successfully|DONE|ERROR|sha256:)" | head -30

BUILD_EXIT=${PIPESTATUS[0]}
if [ ${BUILD_EXIT} -ne 0 ]; then
    echo ""
    echo -e "${RED}  ❌ Docker 构建失败 (exit code: ${BUILD_EXIT})${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}  ✅ Docker 构建完成${NC}"
docker images "${IMAGE_FULL}" --format "  📊 镜像大小: {{.Size}}"
echo ""

# ── Step 4: 推送到 ACR ──
echo -e "${YELLOW}[4/5] 推送镜像到 ACR...${NC}"
docker push "${IMAGE_FULL}" 2>&1 | tail -5
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    echo -e "${RED}  ❌ 推送失败${NC}"
    exit 1
fi
echo -e "${GREEN}  ✅ 镜像已推送到 ACR${NC}"
echo ""

# ── Step 5: 清理 ──
echo -e "${YELLOW}[5/5] 清理构建文件...${NC}"
rm -rf "${BUILD_DIR}"
echo -e "${GREEN}  ✅ 清理完成${NC}"
echo ""

# ── 完成 ──
echo -e "${CYAN}========================================"
echo -e "  ${GREEN}🎉 纯云端构建完成！${NC}"
echo ""
echo "  镜像地址:"
echo "    ${IMAGE_FULL}"
echo ""
echo "  下一步 (本地执行 s deploy):"
echo "    cd feishu_bot_v2"
echo "    source .env"
echo "    s deploy -t s.yaml"
echo -e "${CYAN}========================================${NC}"
echo ""
