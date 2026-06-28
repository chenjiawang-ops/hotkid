#!/bin/bash
# ============================================================
# CloudShell 一键构建脚本
# 在阿里云 CloudShell 中运行（已内置 Docker + aliyun CLI）
#
# 用法:
#   bash cloudshell_build.sh [ACCOUNT_ID] [REGION]
#
# 前置条件:
#   - CloudShell 中已配置 aliyun CLI
#   - s.yaml 已存在
# ============================================================

set -euo pipefail

ACCOUNT_ID="${1:-}"
REGION="${2:-cn-hangzhou}"
ACR_REGISTRY="registry.${REGION}.aliyuncs.com"
ACR_NAMESPACE="feishu-bot"
ACR_REPO="feishu-bot-container"
IMAGE_TAG="${3:-latest}"
IMAGE_FULL="${ACR_REGISTRY}/${ACR_NAMESPACE}/${ACR_REPO}:${IMAGE_TAG}"

echo "========================================="
echo "  飞书机器人 - CloudShell 构建与部署"
echo "  镜像: ${IMAGE_FULL}"
echo "========================================="
echo ""

# 步骤1: 登录 ACR
echo "[1/5] 登录 ACR..."
if [ -n "${ALIBABA_CLOUD_ACCESS_KEY_ID:-}" ] && [ -n "${ALIBABA_CLOUD_ACCESS_KEY_SECRET:-}" ]; then
    echo "$ALIBABA_CLOUD_ACCESS_KEY_SECRET" | docker login \
        --username="$ALIBABA_CLOUD_ACCESS_KEY_ID" \
        --password-stdin \
        "$ACR_REGISTRY"
else
    aliyun cr GetAuthorizationToken | \
        python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('data',{}).get('authorizationToken',''))" | \
        docker login --username=cr_temp_user --password-stdin "$ACR_REGISTRY"
fi
echo "✅ ACR 登录成功"

# 步骤2: 构建 Docker 镜像
echo ""
echo "[2/5] 构建 Docker 镜像 (~10分钟，首次)..."
docker build \
    --platform linux/amd64 \
    --tag "$IMAGE_FULL" \
    --no-cache \
    --file Dockerfile \
    .
echo "✅ 构建完成"

# 步骤3: 推送镜像
echo ""
echo "[3/5] 推送镜像到 ACR..."
docker push "$IMAGE_FULL"
echo "✅ 推送完成"

# 步骤4: 配置 s 工具
echo ""
echo "[4/5] 配置 Serverless Devs..."
which s || npm install -g @serverless-devs/s

if [ -n "$ACCOUNT_ID" ]; then
    s config add \
        --AccountID "$ACCOUNT_ID" \
        --AccessKeyID "${ALIBABA_CLOUD_ACCESS_KEY_ID:-}" \
        --AccessKeySecret "${ALIBABA_CLOUD_ACCESS_KEY_SECRET:-}" \
        -a default
fi
echo "✅ s 配置完成"

# 步骤5: 部署到 FC
echo ""
echo "[5/5] 部署到 FC..."
s deploy --use-local -y
echo "✅ 部署完成"

echo ""
echo "========================================="
echo "  部署完成！"
echo "  请在 FC 控制台查看 HTTP 触发器 URL"
echo "========================================="
