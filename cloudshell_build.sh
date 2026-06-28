#!/bin/bash
# ============================================================
# CloudShell 一键构建脚本
# 在阿里云 CloudShell 中运行，自动构建并推送 Docker 镜像
# ============================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}============================================================${NC}"
echo -e "${BLUE}  飞书机器人 — CloudShell 云端构建${NC}"
echo -e "${BLUE}============================================================${NC}"

# ============================================================
# Step 1: 检查环境
# ============================================================
echo -e "\n${YELLOW}[1/5] 检查环境...${NC}"

# 检查 Docker
if command -v docker &> /dev/null; then
    echo -e "  ${GREEN}✅ Docker 已安装 ($(docker --version | head -1))${NC}"
    DOCKER_AVAILABLE=true
else
    echo -e "  ${YELLOW}⚠️  Docker 未安装，尝试安装...${NC}"
    
    # 检测发行版
    if [ -f /etc/alpine-release ]; then
        # Alpine (CloudShell 通常是 Alpine)
        echo "  → 检测到 Alpine Linux，使用 apk 安装 Docker..."
        sudo apk add --no-cache docker docker-cli-compose 2>/dev/null || {
            echo -e "  ${RED}❌ Docker 安装失败${NC}"
            echo -e "  ${YELLOW}💡 CloudShell 可能不支持 Docker，请使用方案 A (GitHub + ACR 自动构建)${NC}"
            echo -e "  ${YELLOW}   详见 DEPLOY_CLOUD.md${NC}"
            exit 1
        }
        sudo rc-update add docker boot 2>/dev/null
        sudo rc-service docker start 2>/dev/null || sudo dockerd &
        sleep 3
        DOCKER_AVAILABLE=true
        
    elif [ -f /etc/debian_version ]; then
        echo "  → 检测到 Debian/Ubuntu，使用 apt 安装 Docker..."
        sudo apt-get update -qq
        sudo apt-get install -y -qq docker.io 2>/dev/null
        sudo systemctl start docker 2>/dev/null
        sleep 3
        DOCKER_AVAILABLE=true
        
    else
        echo -e "  ${RED}❌ 未知 Linux 发行版，无法自动安装 Docker${NC}"
        exit 1
    fi
    
    echo -e "  ${GREEN}✅ Docker 安装完成${NC}"
fi

# ============================================================
# Step 2: 检查必要文件
# ============================================================
echo -e "\n${YELLOW}[2/5] 检查必要文件...${NC}"

REQUIRED_FILES=("Dockerfile" "fc_app_container.py" "feishu_api.py" "requirements-docker.txt")
MISSING=()
for f in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$f" ]; then
        MISSING+=("$f")
    fi
done

if [ ${#MISSING[@]} -gt 0 ]; then
    echo -e "  ${RED}❌ 缺少文件: ${MISSING[*]}${NC}"
    echo -e "  ${YELLOW}💡 请确保已在源码目录下运行此脚本${NC}"
    exit 1
fi
echo -e "  ${GREEN}✅ 所有必要文件就绪${NC}"

# ============================================================
# Step 3: 配置 ACR 信息
# ============================================================
echo -e "\n${YELLOW}[3/5] 配置 ACR 信息...${NC}"

# ACR 配置（根据你的实际情况修改）
ACR_REGISTRY="${ACR_REGISTRY:-registry.cn-hangzhou.aliyuncs.com}"
ACR_NAMESPACE="${ACR_NAMESPACE:-feishu-bot}"
ACR_REPO="${ACR_REPO:-processor}"
ACR_TAG="${ACR_TAG:-latest}"

FULL_IMAGE="${ACR_REGISTRY}/${ACR_NAMESPACE}/${ACR_REPO}:${ACR_TAG}"
echo -e "  镜像: ${BLUE}${FULL_IMAGE}${NC}"

# ACR 登录
echo ""
echo -e "  ${YELLOW}🔑 请输入 ACR 登录信息：${NC}"
echo -e "  (用户名即阿里云账号，密码可在 ACR 控制台「访问凭证」获取)"
echo ""

if [ -z "$ACR_USERNAME" ]; then
    read -p "  ACR 用户名: " ACR_USERNAME
fi
if [ -z "$ACR_PASSWORD" ]; then
    read -s -p "  ACR 密码: " ACR_PASSWORD
    echo
fi

echo -e "\n  → 登录 ACR..."
echo "$ACR_PASSWORD" | docker login --username="$ACR_USERNAME" --password-stdin "$ACR_REGISTRY" 2>&1 | tail -1
echo -e "  ${GREEN}✅ ACR 登录成功${NC}"

# ============================================================
# Step 4: 构建镜像
# ============================================================
echo -e "\n${YELLOW}[4/5] 构建 Docker 镜像...${NC}"
echo -e "  ⏳ 这需要约 15-25 分钟（下载基础镜像+Chromium）..."
echo -e "  💡 过程中可安全关闭浏览器，不会中断构建"

START_TIME=$(date +%s)

docker build \
    --build-arg BUILDKIT_INLINE_CACHE=1 \
    -t "$FULL_IMAGE" \
    -f Dockerfile \
    . 2>&1 | while IFS= read -r line; do
    if [[ "$line" == Step* ]] || [[ "$line" == *"Successfully"* ]] || [[ "$line" == *"ERROR"* ]]; then
        echo "  $line"
    fi
done

BUILD_STATUS=${PIPESTATUS[0]}
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

if [ $BUILD_STATUS -ne 0 ]; then
    echo -e "  ${RED}❌ 构建失败！${NC}"
    exit 1
fi

echo -e "  ${GREEN}✅ 构建完成 (耗时 ${DURATION} 秒 / $((DURATION/60)) 分钟)${NC}"

# ============================================================
# Step 5: 推送镜像到 ACR
# ============================================================
echo -e "\n${YELLOW}[5/5] 推送镜像到 ACR...${NC}"

docker push "$FULL_IMAGE" 2>&1 | tail -3

PUSH_STATUS=${PIPESTATUS[0]}
if [ $PUSH_STATUS -ne 0 ]; then
    echo -e "  ${RED}❌ 推送失败！${NC}"
    exit 1
fi

echo -e "  ${GREEN}✅ 推送成功${NC}"

# ============================================================
# 完成
# ============================================================
echo -e "\n${BLUE}============================================================${NC}"
echo -e "${GREEN}  🎉 镜像已构建并推送成功！${NC}"
echo -e "${BLUE}============================================================${NC}"
echo ""
echo -e "  镜像地址: ${GREEN}${FULL_IMAGE}${NC}"
echo ""
echo -e "  ${YELLOW}下一步：${NC}"
echo -e "  1. 打开 FC 控制台: https://fcnext.console.aliyun.com"
echo -e "  2. 进入服务: feishu-bot-service"
echo -e "  3. 创建函数 → 使用容器镜像 → 选择上述镜像"
echo -e "  4. 配置环境变量:"
echo -e "     FEISHU_APP_ID = cli_aab41bffbd389bc0"
echo -e "     FEISHU_APP_SECRET = <你的飞书密钥>"
echo -e "  5. 配置 HTTP 触发器 → 端口 9000"
echo ""
echo -e "  详细步骤请参考: ${BLUE}DEPLOY_CLOUD.md${NC}"
