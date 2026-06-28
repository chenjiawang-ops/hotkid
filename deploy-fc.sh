#!/bin/bash
# ============================================================
# 飞书机器人 FC 一键部署脚本
# 
# 用法:
#   方式1 - 环境变量:
#     export ALIBABA_CLOUD_ACCOUNT_ID="1504954669587033"
#     export ALIBABA_CLOUD_ACCESS_KEY_ID="LTAI..."
#     export ALIBABA_CLOUD_ACCESS_KEY_SECRET="..."
#     export FEISHU_APP_ID="cli_aab41bffbd389bc0"
#     export FEISHU_APP_SECRET="..."
#     ./deploy-fc.sh
#
#   方式2 - 交互式:
#     ./deploy-fc.sh --interactive
#
# 前置条件:
#   - Docker 已安装并运行
#   - 阿里云 ACR 已开通
#   - fc_app_container.py 已就绪
# ============================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# ============================================================
# 颜色输出
# ============================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}[INFO]${NC}  $1"; }
log_ok()    { echo -e "${GREEN}[OK]${NC}    $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ============================================================
# 配置变量
# ============================================================
ACCOUNT_ID="${ALIBABA_CLOUD_ACCOUNT_ID:-}"
ACCESS_KEY_ID="${ALIBABA_CLOUD_ACCESS_KEY_ID:-}"
ACCESS_KEY_SECRET="${ALIBABA_CLOUD_ACCESS_KEY_SECRET:-}"

REGION="${ALIBABA_CLOUD_REGION:-cn-hangzhou}"
ACR_REGISTRY="registry.${REGION}.aliyuncs.com"
ACR_NAMESPACE="${ACR_NAMESPACE:-feishu-bot}"
ACR_REPO="${ACR_REPO:-feishu-bot-container}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
IMAGE_FULL="${ACR_REGISTRY}/${ACR_NAMESPACE}/${ACR_REPO}:${IMAGE_TAG}"

FC_SERVICE="${FC_SERVICE:-feishu-bot-service}"
FC_FUNCTION="${FC_FUNCTION:-feishu-bot-container}"

FEISHU_APP_ID="${FEISHU_APP_ID:-}"
FEISHU_APP_SECRET="${FEISHU_APP_SECRET:-}"

# ============================================================
# 参数解析
# ============================================================
INTERACTIVE=false
SKIP_BUILD=false
SKIP_PUSH=false
DRY_RUN=false

for arg in "$@"; do
    case $arg in
        --interactive|-i) INTERACTIVE=true ;;
        --skip-build)     SKIP_BUILD=true ;;
        --skip-push)      SKIP_PUSH=true ;;
        --dry-run)        DRY_RUN=true ;;
        --help|-h)
            echo "飞书机器人 FC 一键部署脚本"
            echo ""
            echo "用法: ./deploy-fc.sh [选项]"
            echo ""
            echo "选项:"
            echo "  --interactive, -i  交互式输入配置"
            echo "  --skip-build       跳过 Docker 构建"
            echo "  --skip-push        跳过镜像推送"
            echo "  --dry-run          仅验证配置，不实际执行"
            echo "  --help, -h         显示帮助"
            exit 0
            ;;
    esac
done

# ============================================================
# 交互式输入
# ============================================================
interactive_input() {
    echo ""
    echo "=========================================="
    echo "  飞书机器人 FC 部署 - 交互式配置"
    echo "=========================================="
    echo ""

    if [ -z "$ACCOUNT_ID" ]; then
        read -p "阿里云 Account ID: " ACCOUNT_ID
    fi
    if [ -z "$ACCESS_KEY_ID" ]; then
        read -p "阿里云 AccessKey ID: " ACCESS_KEY_ID
    fi
    if [ -z "$ACCESS_KEY_SECRET" ]; then
        read -s -p "阿里云 AccessKey Secret: " ACCESS_KEY_SECRET
        echo ""
    fi
    if [ -z "$FEISHU_APP_ID" ]; then
        read -p "飞书 APP ID: " FEISHU_APP_ID
    fi
    if [ -z "$FEISHU_APP_SECRET" ]; then
        read -s -p "飞书 APP Secret: " FEISHU_APP_SECRET
        echo ""
    fi
}

# ============================================================
# 验证前置条件
# ============================================================
check_prerequisites() {
    log_info "检查前置条件..."

    # 检查 Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker 未安装，请先安装 Docker"
        exit 1
    fi
    log_ok "Docker: $(docker --version)"

    # 检查必需文件
    for f in Dockerfile fc_app_container.py feishu_api.py task_manager.py; do
        if [ ! -f "$f" ]; then
            log_error "缺少文件: $f"
            exit 1
        fi
    done
    log_ok "核心文件完整"

    # 检查凭据
    if [ -z "$ACCOUNT_ID" ]; then
        log_error "缺少 ALIBABA_CLOUD_ACCOUNT_ID"
        exit 1
    fi
    if [ -z "$ACCESS_KEY_ID" ] || [ -z "$ACCESS_KEY_SECRET" ]; then
        log_error "缺少阿里云 AccessKey"
        exit 1
    fi
    if [ -z "$FEISHU_APP_ID" ] || [ -z "$FEISHU_APP_SECRET" ]; then
        log_warn "飞书凭据未设置，部署后需手动在 FC 控制台配置环境变量"
    fi
    log_ok "配置检查通过"
}

# ============================================================
# 步骤1: 登录 ACR
# ============================================================
login_acr() {
    log_info "步骤1/5: 登录 ACR ($ACR_REGISTRY)..."
    echo "$ACCESS_KEY_SECRET" | docker login \
        --username="$ACCESS_KEY_ID" \
        --password-stdin \
        "$ACR_REGISTRY" 2>/dev/null
    log_ok "ACR 登录成功"
}

# ============================================================
# 步骤2: 构建 Docker 镜像
# ============================================================
build_image() {
    if [ "$SKIP_BUILD" = true ]; then
        log_info "步骤2/5: 跳过 Docker 构建"
        return
    fi

    log_info "步骤2/5: 构建 Docker 镜像..."
    log_info "镜像标签: $IMAGE_FULL"

    docker build \
        --platform linux/amd64 \
        --tag "$IMAGE_FULL" \
        --build-arg BUILDKIT_INLINE_CACHE=1 \
        --file Dockerfile \
        . 2>&1 | tail -5

    log_ok "Docker 镜像构建完成"

    # 显示镜像大小
    local size=$(docker images "$IMAGE_FULL" --format "{{.Size}}" | head -1)
    log_info "镜像大小: $size"
}

# ============================================================
# 步骤3: 推送镜像到 ACR
# ============================================================
push_image() {
    if [ "$SKIP_PUSH" = true ]; then
        log_info "步骤3/5: 跳过镜像推送"
        return
    fi

    log_info "步骤3/5: 推送镜像到 ACR..."
    docker push "$IMAGE_FULL" 2>&1 | tail -3
    log_ok "镜像推送完成"
}

# ============================================================
# 步骤4: 部署到 FC
# ============================================================
deploy_to_fc() {
    log_info "步骤4/5: 部署到函数计算..."

    # 准备环境变量文件供 s deploy 使用
    cat > /tmp/feishu_bot_deploy.env << EOF
ALIBABA_CLOUD_ACCOUNT_ID=${ACCOUNT_ID}
FEISHU_APP_ID=${FEISHU_APP_ID}
FEISHU_APP_SECRET=${FEISHU_APP_SECRET}
EOF

    # 使用 Serverless Devs 部署
    if command -v s &> /dev/null; then
        log_info "使用 Serverless Devs (s) 部署..."
        source /tmp/feishu_bot_deploy.env

        # 配置 s 认证
        s config add \
            --AccountID "$ACCOUNT_ID" \
            --AccessKeyID "$ACCESS_KEY_ID" \
            --AccessKeySecret "$ACCESS_KEY_SECRET" \
            -a default 2>/dev/null || true

        # 部署
        s deploy --use-local -y
    else
        log_warn "Serverless Devs (s) 未安装，跳过自动部署"
        log_info "请手动在 FC 控制台部署，或安装 s 工具:"
        log_info "  npm install -g @serverless-devs/s"
        log_info "  s config add --AccountID $ACCOUNT_ID --AccessKeyID $ACCESS_KEY_ID --AccessKeySecret <SK>"
        log_info "  s deploy"
    fi

    rm -f /tmp/feishu_bot_deploy.env
}

# ============================================================
# 步骤5: 验证部署
# ============================================================
verify_deployment() {
    log_info "步骤5/5: 验证部署..."

    # 获取函数 URL
    if command -v s &> /dev/null && command -v jq &> /dev/null; then
        local url=$(s info 2>/dev/null | grep -o '"url": *"[^"]*"' | head -1 | cut -d'"' -f4 || echo "")
        if [ -n "$url" ]; then
            log_ok "Webhook URL: ${url}/webhook/feishu"
            echo ""
            echo "=========================================="
            echo "  下一步操作:"
            echo "=========================================="
            echo ""
            echo "1. 在飞书开放平台配置 Webhook URL:"
            echo "   ${url}/webhook/feishu"
            echo ""
            echo "2. 在飞书群中 @机器人 发送测试链接:"
            echo "   https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"
            echo ""
            echo "3. 验证：机器人应回复并发送处理后的图片"
            echo "=========================================="
        fi
    else
        log_info "请通过 FC 控制台获取 HTTP 触发器 URL，然后:"
        log_info "1. 在飞书开放平台 -> 事件订阅 -> 请求网址填入:"
        log_info "   https://<触发器URL>/webhook/feishu"
        log_info "2. 订阅事件: im.message.receive_v1"
        log_info "3. 权限: 获取群消息、发送消息、上传图片"
        echo ""
    fi
}

# ============================================================
# 主流程
# ============================================================
main() {
    echo ""
    echo "=========================================="
    echo "  飞书机器人 FC Custom Container 部署"
    echo "  镜像: $ACR_REGISTRY/$ACR_NAMESPACE/$ACR_REPO"
    echo "=========================================="
    echo ""

    if [ "$INTERACTIVE" = true ]; then
        interactive_input
    fi

    if [ "$DRY_RUN" = true ]; then
        log_info "=== 预检模式 (DRY RUN) ==="
        check_prerequisites
        log_ok "所有检查通过，配置如下:"
        echo "  Account ID:     ${ACCOUNT_ID:0:5}****"
        echo "  AccessKey ID:   ${ACCESS_KEY_ID:0:5}****"
        echo "  ACR Registry:   $ACR_REGISTRY"
        echo "  ACR Repo:       $ACR_NAMESPACE/$ACR_REPO"
        echo "  FC Service:     $FC_SERVICE"
        echo "  FC Function:    $FC_FUNCTION"
        echo "  Image:          $IMAGE_FULL"
        exit 0
    fi

    check_prerequisites
    login_acr
    build_image
    push_image
    deploy_to_fc
    verify_deployment

    echo ""
    log_ok "部署流程完成！"
}

main "$@"
