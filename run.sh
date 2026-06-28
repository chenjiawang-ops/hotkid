#!/bin/bash
# 飞书机器人启动脚本（使用系统Python以确保Pillow正常工作）

echo "🚀 启动飞书电商评论图片处理机器人..."
echo ""

# 检查系统Python
SYSTEM_PYTHON="/Library/Frameworks/Python.framework/Versions/3.11/bin/python3"

if [ ! -f "$SYSTEM_PYTHON" ]; then
    echo "❌ 未找到系统Python: $SYSTEM_PYTHON"
    echo "请安装Python 3.11或更新脚本中的路径"
    exit 1
fi

echo "✅ 使用Python: $SYSTEM_PYTHON"
$SYSTEM_PYTHON --version

# 检查Pillow
echo ""
echo "检查依赖..."
$SYSTEM_PYTHON -c "from PIL import Image; print('✅ Pillow已安装')" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "⚠️  Pillow未安装，正在安装..."
    $SYSTEM_PYTHON -m pip install Pillow
fi

# 检查Flask
$SYSTEM_PYTHON -c "import flask; print('✅ Flask已安装')" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "⚠️  Flask未安装，正在安装..."
    $SYSTEM_PYTHON -m pip install Flask
fi

echo ""
echo "启动Flask应用..."
cd "$(dirname "$0")"
$SYSTEM_PYTHON app.py
