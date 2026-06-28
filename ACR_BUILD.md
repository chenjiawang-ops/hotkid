# ============================================================
# ACR 自动构建配置说明
# Gitee 仓库 → ACR 镜像 → FC Custom Container
# ============================================================
#
# 1. 登录 ACR 控制台: https://cr.console.aliyun.com
# 2. 创建命名空间: feishu-bot
# 3. 创建镜像仓库: feishu-bot-container (私有)
# 4. 代码源: Gitee
# 5. 构建设置:

# ─── 代码源配置 ───
# 平台: Gitee (码云)
# 仓库地址: https://gitee.com/hotkidddd/feishu-bot
# 命名空间: hotkidddd
# 仓库名称: feishu-bot
#
# ─── 构建规则 ───
# 类型: Tag (标签触发)
# Tag 正则: v.*
# Dockerfile 目录: /
# Dockerfile 文件名: Dockerfile
# 镜像版本: ${tag}
#
# ─── 自动构建触发 ───
# 推送 tag 触发:
#   git tag v2.0.0
#   git push origin v2.0.0
#
# ─── 注意事项 ───
# - ACR 构建是免费的（每月有一定额度）
# - 首次构建约 10-15 分钟（下载依赖）
# - 后续构建利用缓存，约 3-5 分钟
# - 镜像大小约 500-800MB
