#!/bin/bash
# 构建 webhook 部署包 (包含依赖)

set -e
cd "$(dirname "$0")/webhook"

PACKAGE_DIR="/tmp/fc_webhook_build"
ZIP_FILE="/tmp/fc_webhook.zip"

echo "=== 构建 Webhook 部署包 ==="

# 清理并创建构建目录
rm -rf "$PACKAGE_DIR"
mkdir -p "$PACKAGE_DIR"

# 复制源码
cp index.py "$PACKAGE_DIR/"

# 安装依赖 (oss2 需要)
echo "正在安装 oss2..."
pip3 install oss2 -t "$PACKAGE_DIR" -q

# 清理无用文件
find "$PACKAGE_DIR" -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
find "$PACKAGE_DIR" -type f -name "*.pyc" -delete 2>/dev/null || true

# 打包
echo "正在打包..."
cd "$PACKAGE_DIR"
zip -r "$ZIP_FILE" . -x "*.dist-info/*" "*.egg-info/*"

echo "✅ 部署包已生成: $ZIP_FILE"
ls -lh "$ZIP_FILE"
