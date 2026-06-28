# FC Custom Container 部署指南

## 架构概述

```
飞书群 @机器人 + 淘宝链接
    ↓
FC Custom Container (Flask on :9000)
    ├── /webhook/feishu  ← 飞书事件订阅
    ├── /health           ← 健康检查
    └── 后台线程处理:
        ├── RealTaobaoCrawler (Playwright + Chromium Headless Shell)
        ├── AIImageProcessor (OpenCV SIFT + Pillow 放大)
        └── FeishuClient (上传图片 + 发送消息)
```

## 前置条件

1. **Docker** (本地构建) 或直接使用 ACR 在线构建
2. **阿里云 ACR** (容器镜像服务，个人版免费)
3. **FC 开通** 在 cn-hangzhou 区域
4. **飞书应用** 已配置事件订阅和权限

## 构建和部署

### 方式1: 本地 Docker 构建 + 推送

```bash
# 1. 配置环境变量
export FEISHU_APP_ID="cli_aab41bffbd389bc0"
export FEISHU_APP_SECRET="你的飞书密钥"

# 2. 构建镜像
./deploy-fc.sh build

# 3. 本地测试
./deploy-fc.sh test-local

# 4. 推送到 ACR
export ACR_USERNAME="你的阿里云账号"
export ACR_PASSWORD="ACR固定密码"
./deploy-fc.sh push

# 5. 部署到 FC
./deploy-fc.sh deploy
```

### 方式2: FC 控制台创建

1. **创建 ACR 仓库**: 容器镜像服务 → 个人版 → 创建镜像仓库
2. **推送镜像**: 见上方步骤 4
3. **FC 控制台**: 创建函数 → 选择「自定义容器」
   - 镜像地址: `registry.cn-hangzhou.aliyuncs.com/feishu-bot/feishu-bot-processor:v1`
   - 监听端口: `9000`
   - 启动命令: `python fc_app_container.py`
   - 内存: `1024 MB`
   - 超时: `600 秒`
   - 环境变量: `FEISHU_APP_ID`, `FEISHU_APP_SECRET`
4. **HTTP 触发器**: 创建 HTTP 触发器，认证方式选 anonymous
5. **配置飞书**: 将 HTTP 触发器的 URL 填入飞书事件订阅

## 镜像大小预估

| 组件 | 大小 |
|------|------|
| Python 3.9-slim 基础 | ~50MB |
| Chromium Headless Shell | ~130MB (压缩) |
| 系统依赖 (libgtk等) | ~80MB |
| Python 包 (opencv等) | ~40MB |
| 应用代码 | ~1MB |
| **总计** | **~300MB** (压缩后约 120MB) |

完全在 FC 自定义容器 10GB 限制内。

## 已知限制

1. **首次扫码登录**: 淘宝登录需扫码，Cookie 持久化在 /tmp，容器重启后失效（需重新扫码）
2. **冷启动**: 首次拉取镜像约 30-60 秒，建议设置预留实例
3. **磁盘限制**: /tmp 可用空间 512MB（FC 默认），大量图片处理需注意

## 环境变量

| 变量 | 必填 | 说明 |
|------|------|------|
| FEISHU_APP_ID | 是 | 飞书应用 ID |
| FEISHU_APP_SECRET | 是 | 飞书应用密钥 |
| SESSION_TIMEOUT | 否 | 会话超时秒数，默认 600 |
| PLAYWRIGHT_BROWSERS_PATH | 否 | 浏览器路径，默认 /opt/playwright-browsers |
