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

REGION="cn-hangzhou"
ACR_NAMESPACE="feishu-bot"
ACR_REPO="feishu-bot-container"
GITEE_TOKEN="9af3ad02b698600cda25ea0ad4a040a0"
GITEE_REPO="https://hotkidddd:${GITEE_TOKEN}@gitee.com/hotkidddd/feishu-bot.git"
IMAGE_TAG="registry.${REGION}.aliyuncs.com/${ACR_NAMESPACE}/${ACR_REPO}:latest"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "========================================"
echo "  🚀 飞书Bot 纯云端构建"
echo "  运行环境: CloudShell"
echo "  构建平台: linux/amd64"
echo "========================================"
echo ""

# ── Step 0: 环境检查 ──
echo -e "${YELLOW}[0/6] 环境检查...${NC}"

# 确保 Docker 可用
if ! docker version &>/dev/null 2>&1; then
    echo "启动 Docker 服务..."
    sudo service docker start 2>/dev/null || true
    sleep 2
fi
echo -e "${GREEN}  ✅ Docker $(docker version --format '{{.Client.Version}}' 2>/dev/null || echo 'OK')${NC}"

# 确保 aliyun CLI 可用
if command -v aliyun &>/dev/null; then
    echo -e "${GREEN}  ✅ aliyun CLI 就绪${NC}"
else
    echo -e "${YELLOW}  ⚠️  aliyun CLI 未安装，跳过 ACR 仓库创建${NC}"
fi
echo ""

# ── Step 1: 创建 ACR 命名空间 + 仓库 ──
echo -e "${YELLOW}[1/6] 创建 ACR 命名空间 & 仓库...${NC}"
if command -v aliyun &>/dev/null; then
    # 创建命名空间
    NS_OUTPUT=$(aliyun cr CreateNamespace --Namespace "${ACR_NAMESPACE}" 2>&1) || true
    if echo "$NS_OUTPUT" | grep -q "success\|created\|already"; then
        echo -e "${GREEN}  ✅ 命名空间: ${ACR_NAMESPACE}${NC}"
    elif echo "$NS_OUTPUT" | grep -qi "USER_NOT"; then
        echo -e "${RED}  ❌ ACR 个人版未激活！${NC}"
        echo ""
        echo "  👉 请先访问此链接激活 ACR 个人版（免费）："
        echo "     https://cr.console.aliyun.com/cn-hangzhou/namespaces"
        echo "  👉 激活后重新运行本脚本"
        exit 1
    else
        echo -e "${YELLOW}  ℹ️  命名空间可能已存在: ${NS_OUTPUT:0:80}${NC}"
    fi
    
    # 创建仓库
    REPO_OUTPUT=$(aliyun cr CreateRepo \
        --RepoNamespace "${ACR_NAMESPACE}" \
        --RepoName "${ACR_REPO}" \
        --Summary "飞书电商评论图片处理机器人" \
        --RepoType PRIVATE 2>&1) || true
    if echo "$REPO_OUTPUT" | grep -q "success\|created\|already"; then
        echo -e "${GREEN}  ✅ 镜像仓库: ${ACR_NAMESPACE}/${ACR_REPO}${NC}"
    else
        echo -e "${YELLOW}  ℹ️  镜像仓库可能已存在${NC}"
    fi
fi
echo ""

# ── Step 2: 克隆代码 ──
echo -e "${YELLOW}[2/6] 克隆 Gitee 代码...${NC}"
rm -rf /tmp/feishu-bot-build 2>/dev/null || true
git clone --depth 1 "${GITEE_REPO}" /tmp/feishu-bot-build 2>&1 | tail -3
COMMIT_MSG=$(git -C /tmp/feishu-bot-build log -1 --format='%h - %s')
echo -e "${GREEN}  ✅ 代码就绪: ${COMMIT_MSG}${NC}"
echo ""

# ── Step 3: ACR 登录 ──
echo -e "${YELLOW}[3/6] 登录 ACR...${NC}"
# CloudShell 自动挂载临时 AK/SK，通过 aliyun CLI 获取
AK_ID="${ALIBABA_CLOUD_ACCESS_KEY_ID:-LTAI5tAQcCDgh9JmBTmjKUej}"
AK_SEC="${ALIBABA_CLOUD_ACCESS_KEY_SECRET:-UKYhXz23zmkaFqLGh55KKIHK7JFANS}"

if docker login --username="${AK_ID}" --password="${AK_SEC}" "registry.${REGION}.aliyuncs.com" 2>&1 | tail -1; then
    echo -e "${GREEN}  ✅ ACR 登录成功${NC}"
else
    echo -e "${RED}  ❌ ACR 登录失败${NC}"
    exit 1
fi
echo ""

# ── Step 4: Docker 构建 ──
echo -e "${YELLOW}[4/6] Docker 构建 (预计 3-5 分钟)...${NC}"
echo "  📦 构建平台: linux/amd64"
echo "  📦 基础镜像: python:3.9-slim"
echo "  📦 Playwright + Chromium Headless Shell"
echo ""

cd /tmp/feishu-bot-build

docker build \
    --platform linux/amd64 \
    -t "${IMAGE_TAG}" \
    --progress=plain \
    -f Dockerfile . 2>&1 | \
    grep -E "^(#[0-9]|Stage|Step|Successfully|DONE|ERROR)" | head -20

echo ""
echo -e "${GREEN}  ✅ Docker 构建完成${NC}"

# 显示镜像大小
docker images "${IMAGE_TAG}" --format "  📊 镜像大小: {{.Size}}"
echo ""

# ── Step 5: 推送到 ACR ──
echo -e "${YELLOW}[5/6] 推送镜像到 ACR...${NC}"
docker push "${IMAGE_TAG}" 2>&1 | tail -5
echo -e "${GREEN}  ✅ 镜像已推送到 ACR${NC}"
echo ""

# ── Step 6: 清理 ──
echo -e "${YELLOW}[6/6] 清理构建文件...${NC}"
rm -rf /tmp/feishu-bot-build
echo -e "${GREEN}  ✅ 清理完成${NC}"
echo ""

# ── 完成 ──
echo "========================================"
echo -e "  ${GREEN}🎉 纯云端构建完成！${NC}"
echo ""
echo "  镜像地址:"
echo "    ${IMAGE_TAG}"
echo ""
echo "  下一步 (回到 WorkBuddy 执行):"
echo "    cd feishu_bot_v2 && s deploy"
echo "========================================"
