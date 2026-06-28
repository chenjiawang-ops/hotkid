#!/bin/bash
# -*- coding: utf-8 -*-
"""
FC 部署脚本
自动部署 Webhook 接收函数和异步处理任务函数
"""
set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查环境变量
check_env() {
    log_info "检查环境变量..."
    
    required_vars=(
        "ACCOUNT_ID"
        "REGION"
        "OSS_ENDPOINT"
        "OSS_BUCKET"
        "OSS_ACCESS_KEY_ID"
        "OSS_ACCESS_KEY_SECRET"
        "FEISHU_APP_ID"
        "FEISHU_APP_SECRET"
    )
    
    missing_vars=()
    
    for var in "${required_vars[@]}"; do
        if [ -z "${!var}" ]; then
            missing_vars+=("$var")
        fi
    done
    
    if [ ${#missing_vars[@]} -ne 0 ]; then
        log_error "以下环境变量未设置:"
        for var in "${missing_vars[@]}"; do
            echo "  - $var"
        done
        echo ""
        echo "请创建 .env 文件或在环境变量中设置这些值"
        exit 1
    fi
    
    log_info "环境变量检查通过"
}

# 创建或加载 .env 文件
load_env() {
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    env_file="$script_dir/../.env"
    
    if [ -f "$env_file" ]; then
        log_info "加载环境变量: $env_file"
        source "$env_file"
    else
        log_warn "未找到 .env 文件: $env_file"
        log_warn "将从环境变量中读取配置"
    fi
}

# 创建 OSS Bucket
create_oss_bucket() {
    log_info "创建 OSS Bucket: $OSS_BUCKET"
    
    # 检查 bucket 是否存在
    if ossutil ls "oss://$OSS_BUCKET" 2>/dev/null; then
        log_info "OSS Bucket 已存在: $OSS_BUCKET"
    else
        log_info "创建 OSS Bucket..."
        ossutil mb "oss://$OSS_BUCKET" --region "$REGION"
        log_info "✅ OSS Bucket 创建成功"
    fi
    
    # 创建 tasks/ 目录
    log_info "创建 tasks/ 目录..."
    echo "{}" | ossutil put - "oss://$OSS_BUCKET/tasks/.keep" 2>/dev/null || true
    
    log_info "✅ OSS Bucket 初始化完成"
}

# 创建 FC 服务
create_fc_service() {
    log_info "创建 FC 服务: $FC_SERVICE_NAME"
    
    # 使用阿里云 CLI 创建服务
    if aliyun fc GetService --ServiceName "$FC_SERVICE_NAME" 2>/dev/null; then
        log_info "FC 服务已存在: $FC_SERVICE_NAME"
    else
        log_info "创建 FC 服务..."
        aliyun fc CreateService \
            --ServiceName "$FC_SERVICE_NAME" \
            --Description "飞书电商评论图片处理机器人"
        log_info "✅ FC 服务创建成功"
    fi
}

# 打包 Webhook 函数
package_webhook_function() {
    log_info "打包 Webhook 接收函数..."
    
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    webhook_dir="$script_dir/../webhook"
    output_dir="$script_dir/../dist"
    
    mkdir -p "$output_dir"
    
    # 创建临时目录
    temp_dir=$(mktemp -d)
    log_info "临时目录: $temp_dir"
    
    # 安装依赖
    log_info "安装依赖..."
    pip install flask requests -t "$temp_dir/"
    
    # 复制代码
    log_info "复制代码..."
    cp "$webhook_dir/index.py" "$temp_dir/"
    
    # 打包
    log_info "打包..."
    cd "$temp_dir"
    zip -r "$output_dir/webhook-function.zip" ./*
    cd - > /dev/null
    
    # 清理
    rm -rf "$temp_dir"
    
    log_info "✅ Webhook 函数打包完成: $output_dir/webhook-function.zip"
}

# 打包 Processor 函数
package_processor_function() {
    log_info "打包异步处理任务函数..."
    
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    processor_dir="$script_dir/../processor"
    output_dir="$script_dir/../dist"
    project_dir="$script_dir/../../"
    
    mkdir -p "$output_dir"
    
    # 创建临时目录
    temp_dir=$(mktemp -d)
    log_info "临时目录: $temp_dir"
    
    # 安装依赖
    log_info "安装依赖..."
    pip install requests opencv-python-headless playwright -t "$temp_dir/"
    
    # 复制代码
    log_info "复制代码..."
    cp "$processor_dir/index.py" "$temp_dir/"
    cp "$processor_dir/feishu_api_fc.py" "$temp_dir/"
    cp "$script_dir/../oss_task_manager.py" "$temp_dir/"
    
    # 复制原项目代码 (如果需要)
    if [ -d "$project_dir/crawlers" ]; then
        cp -r "$project_dir/crawlers" "$temp_dir/"
    fi
    
    if [ -d "$project_dir/image_processor" ]; then
        cp -r "$project_dir/image_processor" "$temp_dir/"
    fi
    
    # 打包
    log_info "打包..."
    cd "$temp_dir"
    zip -r "$output_dir/processor-function.zip" ./*
    cd - > /dev/null
    
    # 清理
    rm -rf "$temp_dir"
    
    log_info "✅ Processor 函数打包完成: $output_dir/processor-function.zip"
}

# 部署 Webhook 函数
deploy_webhook_function() {
    log_info "部署 Webhook 接收函数..."
    
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    zip_file="$script_dir/../dist/webhook-function.zip"
    
    if [ ! -f "$zip_file" ]; then
        log_error "函数包不存在: $zip_file"
        log_error "请先运行 package_webhook_function"
        exit 1
    fi
    
    # 使用阿里云 CLI 创建或更新函数
    if aliyun fc GetFunction --ServiceName "$FC_SERVICE_NAME" --FunctionName "$WEBHOOK_FUNCTION_NAME" 2>/dev/null; then
        log_info "更新 Webhook 函数..."
        aliyun fc UpdateFunction \
            --ServiceName "$FC_SERVICE_NAME" \
            --FunctionName "$WEBHOOK_FUNCTION_NAME" \
            --Code "{\"ZipFile\": \"$(base64 $zip_file)\"}" \
            --Runtime python3.9 \
            --Handler "index.handler" \
            --MemorySize 128 \
            --Timeout 10
    else
        log_info "创建 Webhook 函数..."
        aliyun fc CreateFunction \
            --ServiceName "$FC_SERVICE_NAME" \
            --FunctionName "$WEBHOOK_FUNCTION_NAME" \
            --Code "{\"ZipFile\": \"$(base64 $zip_file)\"}" \
            --Runtime python3.9 \
            --Handler "index.handler" \
            --MemorySize 128 \
            --Timeout 10
    fi
    
    log_info "✅ Webhook 函数部署完成"
}

# 部署 Processor 函数
deploy_processor_function() {
    log_info "部署异步处理任务函数..."
    
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    zip_file="$script_dir/../dist/processor-function.zip"
    
    if [ ! -f "$zip_file" ]; then
        log_error "函数包不存在: $zip_file"
        log_error "请先运行 package_processor_function"
        exit 1
    fi
    
    # 使用阿里云 CLI 创建或更新函数
    if aliyun fc GetFunction --ServiceName "$FC_SERVICE_NAME" --FunctionName "$PROCESSOR_FUNCTION_NAME" 2>/dev/null; then
        log_info "更新 Processor 函数..."
        aliyun fc UpdateFunction \
            --ServiceName "$FC_SERVICE_NAME" \
            --FunctionName "$PROCESSOR_FUNCTION_NAME" \
            --Code "{\"ZipFile\": \"$(base64 $zip_file)\"}" \
            --Runtime python3.9 \
            --Handler "index.handler" \
            --MemorySize 1024 \
            --Timeout 1800 \
            --EnvironmentVariables "{
                \"OSS_ENDPOINT\": \"$OSS_ENDPOINT\",
                \"OSS_BUCKET\": \"$OSS_BUCKET\",
                \"OSS_ACCESS_KEY_ID\": \"$OSS_ACCESS_KEY_ID\",
                \"OSS_ACCESS_KEY_SECRET\": \"$OSS_ACCESS_KEY_SECRET\",
                \"FEISHU_APP_ID\": \"$FEISHU_APP_ID\",
                \"FEISHU_APP_SECRET\": \"$FEISHU_APP_SECRET\"
            }"
    else
        log_info "创建 Processor 函数..."
        aliyun fc CreateFunction \
            --ServiceName "$FC_SERVICE_NAME" \
            --FunctionName "$PROCESSOR_FUNCTION_NAME" \
            --Code "{\"ZipFile\": \"$(base64 $zip_file)\"}" \
            --Runtime python3.9 \
            --Handler "index.handler" \
            --MemorySize 1024 \
            --Timeout 1800 \
            --EnvironmentVariables "{
                \"OSS_ENDPOINT\": \"$OSS_ENDPOINT\",
                \"OSS_BUCKET\": \"$OSS_BUCKET\",
                \"OSS_ACCESS_KEY_ID\": \"$OSS_ACCESS_KEY_ID\",
                \"OSS_ACCESS_KEY_SECRET\": \"$OSS_ACCESS_KEY_SECRET\",
                \"FEISHU_APP_ID\": \"$FEISHU_APP_ID\",
                \"FEISHU_APP_SECRET\": \"$FEISHU_APP_SECRET\"
            }"
    fi
    
    log_info "✅ Processor 函数部署完成"
}

# 创建 HTTP Trigger
create_http_trigger() {
    log_info "创建 HTTP Trigger..."
    
    # 检查 trigger 是否存在
    if aliyun fc GetTrigger --ServiceName "$FC_SERVICE_NAME" --FunctionName "$WEBHOOK_FUNCTION_NAME" --TriggerName http-trigger 2>/dev/null; then
        log_info "HTTP Trigger 已存在"
    else
        log_info "创建 HTTP Trigger..."
        aliyun fc CreateTrigger \
            --ServiceName "$FC_SERVICE_NAME" \
            --FunctionName "$WEBHOOK_FUNCTION_NAME" \
            --TriggerName http-trigger \
            --TriggerType http \
            --TriggerConfig '{"authType": "anonymous", "methods": ["POST"]}'
    fi
    
    log_info "✅ HTTP Trigger 创建完成"
}

# 获取 Webhook URL
get_webhook_url() {
    log_info "获取 Webhook URL..."
    
    # 使用阿里云 CLI 获取函数信息
    result=$(aliyun fc GetFunction --ServiceName "$FC_SERVICE_NAME" --FunctionName "$WEBHOOK_FUNCTION_NAME")
    
    # 解析 URL (需要根据实际输出格式调整)
    # 通常是: https://<account-id>.<region>.fc.aliyuncs.com/2021-04-06/services/<service>/functions/<function>/invocations
    
    log_info "Webhook URL: https://<your-account-id>.<region>.fc.aliyuncs.com/..."
    log_warn "请在飞书开放平台配置此 URL"
}

# 主函数
main() {
    log_info "开始部署飞书电商评论图片处理机器人..."
    echo ""
    
    # 加载环境变量
    load_env
    
    # 检查环境变量
    check_env
    
    # 设置默认值
    FC_SERVICE_NAME=${FC_SERVICE_NAME:-"feishu-bot-service"}
    WEBHOOK_FUNCTION_NAME=${WEBHOOK_FUNCTION_NAME:-"feishu-bot-webhook"}
    PROCESSOR_FUNCTION_NAME=${PROCESSOR_FUNCTION_NAME:-"feishu-bot-processor"}
    REGION=${REGION:-"cn-hangzhou"}
    
    # 步骤1：创建 OSS Bucket
    log_info "步骤1/6: 创建 OSS Bucket"
    create_oss_bucket
    echo ""
    
    # 步骤2：创建 FC 服务
    log_info "步骤2/6: 创建 FC 服务"
    create_fc_service
    echo ""
    
    # 步骤3：打包 Webhook 函数
    log_info "步骤3/6: 打包 Webhook 函数"
    package_webhook_function
    echo ""
    
    # 步骤4：打包 Processor 函数
    log_info "步骤4/6: 打包 Processor 函数"
    package_processor_function
    echo ""
    
    # 步骤5：部署函数
    log_info "步骤5/6: 部署函数"
    deploy_webhook_function
    deploy_processor_function
    echo ""
    
    # 步骤6：创建 Trigger
    log_info "步骤6/6: 创建 HTTP Trigger"
    create_http_trigger
    echo ""
    
    # 获取 Webhook URL
    get_webhook_url
    echo ""
    
    log_info "✅ 部署完成！"
    log_info "请查看上方 Webhook URL，并在飞书开放平台配置"
}

# 执行主函数
main "$@"
