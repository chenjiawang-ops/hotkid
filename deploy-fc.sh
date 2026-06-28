#!/bin/bash
# ============================================================
# 飞书 Bot FC Container — 构建和部署脚本
# ============================================================
set -e

# ============================================================
# 配置（请根据实际情况修改）
# ============================================================
REGION="cn-hangzhou"
ACR_NAMESPACE="feishu-bot"           # ACR 命名空间
IMAGE_NAME="feishu-bot-processor"    # 镜像名称
IMAGE_TAG="v1"

# ACR 仓库地址格式: registry.cn-hangzhou.aliyuncs.com/<namespace>/<repo>
ACR_REPO="registry.${REGION}.aliyuncs.com/${ACR_NAMESPACE}/${IMAGE_NAME}"

# FC 服务配置
FC_SERVICE_NAME="feishu-bot-service"
FC_FUNCTION_NAME="processor-container"

# 构建平台（FC 只支持 amd64）
PLATFORM="linux/amd64"

# ============================================================
# 颜色输出
# ============================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; }
step()  { echo -e "\n${BLUE}============================================================${NC}"; echo -e "${BLUE}  STEP: $1${NC}"; echo -e "${BLUE}============================================================${NC}"; }

# ============================================================
# 使用说明
# ============================================================
usage() {
    echo "用法: $0 <命令>"
    echo ""
    echo "=== 本地 Docker 模式（需要 Docker）==="
    echo "  build        构建 Docker 镜像（本地）"
    echo "  push         推送镜像到 ACR"
    echo "  deploy       部署到 FC（通过 Serverless Devs）"
    echo "  all          构建 + 推送 + 部署"
    echo "  test-local   本地测试运行容器"
    echo "  clean        清理本地构建缓存"
    echo ""
    echo "=== 完全云端模式（零本地 Docker）==="
    echo "  cloud-upload   打包源码并上传到 OSS"
    echo "  cloud-info     查看云端部署选项和详细步骤"
    echo ""
    echo "环境变量:"
    echo "  ACR_USERNAME    ACR 用户名（推送时需要）"
    echo "  ACR_PASSWORD    ACR 密码（推送时需要）"
    echo "  FEISHU_APP_ID   飞书应用 ID（运行时需要）"
    echo "  FEISHU_APP_SECRET 飞书应用密钥（运行时需要）"
    echo "  OSS_BUCKET      OSS Bucket 名称（cloud-upload 需要）"
    echo ""
    echo "示例:"
    echo "  $0 build"
    echo "  ACR_USERNAME=xxx ACR_PASSWORD=xxx $0 push"
    echo "  FEISHU_APP_ID=xxx FEISHU_APP_SECRET=xxx $0 test-local"
    echo "  $0 cloud-upload          # 上传到 OSS，然后在 CloudShell 构建"
}

# ============================================================
# 构建镜像
# ============================================================
build() {
    step "构建 Docker 镜像 (platform=${PLATFORM})"
    
    docker build \
        --platform "${PLATFORM}" \
        --tag "${ACR_REPO}:${IMAGE_TAG}" \
        --tag "${ACR_REPO}:latest" \
        --build-arg BUILDKIT_INLINE_CACHE=1 \
        .
    
    info "构建完成！镜像大小:"
    docker images "${ACR_REPO}" --format "table {{.Repository}}:{{.Tag}}\t{{.Size}}"
}

# ============================================================
# 本地测试运行
# ============================================================
test_local() {
    step "本地测试运行容器"
    
    if [ -z "$FEISHU_APP_ID" ] || [ -z "$FEISHU_APP_SECRET" ]; then
        warn "FEISHU_APP_ID 或 FEISHU_APP_SECRET 未设置"
        warn "请设置环境变量后重试:"
        warn "  FEISHU_APP_ID=xxx FEISHU_APP_SECRET=xxx $0 test-local"
        exit 1
    fi
    
    docker run --rm -it \
        --platform "${PLATFORM}" \
        -p 9000:9000 \
        -e FEISHU_APP_ID="${FEISHU_APP_ID}" \
        -e FEISHU_APP_SECRET="${FEISHU_APP_SECRET}" \
        "${ACR_REPO}:${IMAGE_TAG}"
}

# ============================================================
# 推送镜像
# ============================================================
push() {
    step "推送镜像到 ACR"
    
    if [ -z "$ACR_USERNAME" ] || [ -z "$ACR_PASSWORD" ]; then
        error "ACR_USERNAME 或 ACR_PASSWORD 未设置"
        echo ""
        echo "获取 ACR 凭证:"
        echo "  1. 登录阿里云控制台 → 容器镜像服务 ACR"
        echo "  2. 个人版 → 访问凭证 → 设置固定密码"
        echo "  3. 用户名: 阿里云账号"
        echo "  4. 密码: 设置的固定密码"
        exit 1
    fi
    
    # 登录 ACR
    echo "$ACR_PASSWORD" | docker login \
        --username="${ACR_USERNAME}" \
        --password-stdin \
        "registry.${REGION}.aliyuncs.com"
    
    # 推送
    docker push "${ACR_REPO}:${IMAGE_TAG}"
    docker push "${ACR_REPO}:latest"
    
    info "推送完成！"
    info "镜像地址: ${ACR_REPO}:${IMAGE_TAG}"
}

# ============================================================
# 部署到 FC
# ============================================================
deploy() {
    step "部署到 FC (Custom Container)"
    
    warn "此步骤需要 Serverless Devs (s) 工具"
    warn "如果未安装，请运行: npm install -g @serverless-devs/s"
    echo ""
    
    cat > /tmp/s.yaml << 'YAML_EOF'
edition: 3.0.0
name: feishu-bot-container

access: default

vars:
  region: "{{REGION}}"

resources:
  feishu-bot-processor:
    component: fc3
    props:
      region: ${vars.region}
      functionName: "{{FC_FUNCTION_NAME}}"
      description: "飞书电商评论图片处理机器人"
      runtime: custom-container
      handler: index.handler
      memorySize: 1024
      timeout: 600
      cpu: 1
      diskSize: 512
      instanceConcurrency: 5
      customContainerConfig:
        image: "{{ACR_REPO}}:{{IMAGE_TAG}}"
        accelerationType: Default
        port: 9000
        command: ["python"]
        args: ["fc_app_container.py"]
      environmentVariables:
        FEISHU_APP_ID: "${env.FEISHU_APP_ID}"
        FEISHU_APP_SECRET: "${env.FEISHU_APP_SECRET}"
      triggers:
        - triggerName: http-trigger
          triggerType: http
          qualifier: LATEST
          triggerConfig:
            methods: ["GET", "POST"]
            authType: anonymous
            disableURLInternet: false
YAML_EOF
    
    # 替换模板变量
    sed -i '' "s|{{REGION}}|${REGION}|g" /tmp/s.yaml
    sed -i '' "s|{{FC_FUNCTION_NAME}}|${FC_FUNCTION_NAME}|g" /tmp/s.yaml
    sed -i '' "s|{{ACR_REPO}}|${ACR_REPO}|g" /tmp/s.yaml
    sed -i '' "s|{{IMAGE_TAG}}|${IMAGE_TAG}|g" /tmp/s.yaml
    
    info "部署配置已生成: /tmp/s.yaml"
    echo ""
    echo "运行以下命令部署:"
    echo "  s deploy -t /tmp/s.yaml"
    echo ""
    echo "或者在 FC 控制台手动配置:"
    echo "  1. 创建/更新函数 → 选择「自定义容器」"
    echo "  2. 镜像地址: ${ACR_REPO}:${IMAGE_TAG}"
    echo "  3. 监听端口: 9000"
    echo "  4. 启动命令: python fc_app_container.py"
    echo "  5. 设置环境变量: FEISHU_APP_ID, FEISHU_APP_SECRET"
}

# ============================================================
# 清理
# ============================================================
clean() {
    step "清理本地构建缓存"
    docker rmi "${ACR_REPO}:${IMAGE_TAG}" 2>/dev/null || true
    docker rmi "${ACR_REPO}:latest" 2>/dev/null || true
    docker builder prune -f
    info "清理完成"
}

# ============================================================
# 完全云端模式：上传源码到 OSS
# ============================================================
cloud_upload() {
    step "打包源码并上传到 OSS"
    
    info "运行 upload_to_oss.py ..."
    python3 upload_to_oss.py
}

# ============================================================
# 完全云端模式：显示部署选项
# ============================================================
cloud_info() {
    cat << 'CLOUD_EOF'

╔══════════════════════════════════════════════════════════════╗
║           完全云端部署（零本地 Docker）                         ║
╚══════════════════════════════════════════════════════════════╝

🎯 三种云端方案，按推荐度排序：

┌─────────────────────────────────────────────────────────────┐
│ 方案 A (⭐⭐⭐ 推荐)：GitHub + ACR 自动构建                    │
├─────────────────────────────────────────────────────────────┤
│ 本地需要：git（已安装）                                       │
│ 需要创建：GitHub 免费私有仓库                                  │
│ 云端自动：代码推送 → ACR 自动构建 → 生成镜像                   │
│                                                             │
│ 步骤：                                                       │
│  1. 创建 GitHub 私有仓库 feishu-bot-fc                       │
│  2. git push 代码到 GitHub                                  │
│  3. ACR 绑定 GitHub → 自动构建                                │
│  4. FC 使用镜像 → 完成！                                     │
│                                                             │
│ 详见: DEPLOY_CLOUD.md (方案 A)                               │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ 方案 B (⭐⭐)：OSS + CloudShell 手动构建                       │
├─────────────────────────────────────────────────────────────┤
│ 本地需要：浏览器                                              │
│ 云端工具：CloudShell（免费）                                   │
│                                                             │
│ 步骤：                                                       │
│  1. 运行: $0 cloud-upload                                  │
│  2. 打开阿里云控制台 → CloudShell                             │
│  3. 复制粘贴 wget 命令下载源码                                │
│  4. 运行: bash cloudshell_build.sh                          │
│  5. FC 使用镜像 → 完成！                                     │
│                                                             │
│ 详见: DEPLOY_CLOUD.md (方案 B)                               │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│ 方案 C (⭐)：临时 ECS 构建                                     │
├─────────────────────────────────────────────────────────────┤
│ 本地需要：SSH 客户端                                          │
│ 成本：~0.1 元/小时（按量付费 ECS）                             │
│                                                             │
│ 详见: DEPLOY_CLOUD.md (方案 C)                               │
└─────────────────────────────────────────────────────────────┘

💡 推荐方案 A，一次配置永久自动构建。

CLOUD_EOF
}

# ============================================================
# 主流程
# ============================================================
case "${1:-}" in
    build)
        build
        ;;
    push)
        push
        ;;
    deploy)
        deploy
        ;;
    test-local)
        build
        test_local
        ;;
    all)
        build
        push
        deploy
        ;;
    clean)
        clean
        ;;
    cloud-upload)
        cloud_upload
        ;;
    cloud-info)
        cloud_info
        ;;
    *)
        usage
        ;;
esac
