# 阿里云函数计算 (FC) 部署架构设计

## 当前状态

| 组件 | 状态 | URL/配置 |
|------|------|---------|
| FC Webhook 函数 | ✅ 已部署 | `https://webhook-feishu-service-ichdehhyzm.cn-hangzhou.fcapp.run/webhook/feishu` |
| FC Processor 函数 | ⚠️ 占位符 | 未集成真实爬虫 |
| OSS Bucket | ✅ 可用 | `feishu-bot-tasks` (cn-hangzhou) |
| 飞书开放平台 | ✅ 已配置 | 应用ID: `cli_aab41bffbd389bc0` |

## 核心矛盾

**Playwright + Chromium 打包后 > 200MB**，超出 FC 标准函数限制：
- FC 标准函数：代码包 ≤ 500MB（解压后），但依赖和 Runtime 也算
- FC Custom Container：镜像 ≤ 10GB，无代码包限制

## 方案对比

### 方案 A：FC Custom Container（全 Serverless，推荐长期方案）

```
┌─────────────────────────────────────────────┐
│  飞书群 → @机器人 + 链接                      │
└────────────────────┬────────────────────────┘
                     ↓
┌─────────────────────────────────────────────┐
│  FC Webhook 函数 (轻量)                      │
│  - 接收飞书事件                              │
│  - 写入任务到 OSS                            │
│  - 异步触发 Processor                        │
└────────────────────┬────────────────────────┘
                     ↓
┌─────────────────────────────────────────────┐
│  FC Custom Container Processor              │
│  - Docker 镜像 (~800MB)                      │
│  - Playwright + Chromium + Python           │
│  - OpenCV + SIFT + MSER                     │
│  - 从 OSS 读任务 → 爬取 → AI处理 → 飞书发送   │
│  - 最大 30min 执行时间                        │
└─────────────────────────────────────────────┘
```

**前置条件**：
1. 阿里云容器镜像服务 (ACR) 开通
2. Docker 环境用于构建镜像
3. FC 服务角色有 ACR 读取权限

**成本**：
- FC Custom Container: ¥0.000127/GB·秒 (1GB 内存)
- 每次调用 ~30-60s: ¥0.004-0.008
- 月预估 (1000次): ¥4-8

**限制**：
- 冷启动时间 5-15s（镜像拉取 + 初始化）
- 需要维护 Dockerfile 和镜像更新
```

### 方案 B：混合架构（推荐当前方案）

```
┌─────────────────────────────────────────────┐
│  飞书群 → @机器人 + 链接                      │
└────────────────────┬────────────────────────┘
                     ↓
┌─────────────────────────────────────────────┐
│  FC Webhook 函数 (轻量, 已部署 ✅)            │
│  - 接收事件 + 解析链接 + 创建任务              │
│  - 写入任务 JSON 到 OSS                      │
│  - 回复"任务已接收"                           │
└────────────────────┬────────────────────────┘
                     ↓ OSS (任务队列)
┌─────────────────────────────────────────────┐
│  本地 Processor Daemon（任意电脑持续运行）      │
│  - 轮询 OSS 新任务 (每10s)                    │
│  - Playwright 爬取评论图片                    │
│  - AI 智能裁剪 + 高清放大                     │
│  - 飞书 API 上传图片 + 发送消息               │
│  - 更新 OSS 任务状态                          │
└─────────────────────────────────────────────┘
```

**前置条件**：
1. 一台持续运行的电脑 (macOS/Linux/Windows)
2. Playwright + Chromium 已安装
3. 阿里云 OSS 访问权限
4. 飞书 API 密钥已配置

**成本**：
- FC Webhook: ~¥0 (免费额度内)
- 电脑电费: ~¥20-50/月
- OSS: ~¥0 (少量任务)

**优势**：
- 立即可用，无需 Docker/ACR
- 低成本
- 调试方便

**劣势**：
- 电脑关机则无法处理
- 需要本地持续运行
```

### 方案 C：ECS + FC（中等方案）

用一台 ECS（云服务器，¥50-100/月）替代本地电脑，其余架构同方案 B。

## 推荐执行路径

### 短期（本周可用）：方案 B 混合架构
1. 配置 FC Webhook 写入任务到 OSS
2. 编写 `processor_daemon.py` 本地轮询
3. 本地持续运行即可

### 长期（生产环境）：方案 A Custom Container
1. 编写 Dockerfile
2. 构建镜像 → 推送 ACR
3. 创建 FC Custom Container 函数
4. 全部 Serverless，无需本地电脑

## Dockerfile 示例 (方案 A)

```dockerfile
FROM python:3.11-slim

# 安装 Chromium 依赖
RUN apt-get update && apt-get install -y \
    wget gnupg ca-certificates fonts-liberation \
    libasound2 libatk-bridge2.0-0 libcups2 libdrm2 \
    libgbm1 libnspr4 libnss3 libxcomposite1 libxdamage1 \
    libxrandr2 xdg-utils \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.fc.txt .
RUN pip install --no-cache-dir -r requirements.fc.txt

# 安装 Playwright Chromium
RUN python -m playwright install chromium
RUN python -m playwright install-deps chromium

# 复制代码
COPY . /app
WORKDIR /app

# 入口
CMD ["python", "-u", "app.py"]
```

## 实施清单

- [ ] 方案 A: 创建 ACR 仓库并推送镜像
- [ ] 方案 A: 在 FC 控制台创建 Custom Container 函数
- [ ] 方案 B: 编写 `processor_daemon.py` 轮询 OSS
- [ ] 方案 B: 修改 FC Webhook 写入 OSS 任务
