# 完全云端部署指南（零本地 Docker）

> 🎯 目标：不安装 Docker，100% 云端构建镜像并部署到 FC

---

## 方案选择

| 方案 | 本地需要 | 云端做什么 | 难度 |
|------|---------|-----------|------|
| **A: GitHub + ACR 自动构建** | git（你已有） | ACR 自动构建 Docker → FC 部署 | ⭐ 最简单 |
| **B: CloudShell 手动构建** | 浏览器 | 上传代码 → CloudShell 构建 → 推送 ACR | ⭐⭐ |
| **C: OSS + 临时 ECS** | SSH 客户端 | 临时 ECS 构建 → 推送 ACR | ⭐⭐⭐ |

---

## 方案 A（推荐）：GitHub 私有仓库 + ACR 自动构建

### 前提
- GitHub 账号（免费）
- 本地已安装 git

### 步骤 1：创建 GitHub 私有仓库

```
1. 打开 https://github.com/new
2. Repository name: feishu-bot-fc
3. 选择 Private（私有）
4. 不要勾选 "Add a README file"
5. 点击 "Create repository"
```

### 步骤 2：推送代码

```bash
cd /path/to/feishu_bot_v2

git init
git add Dockerfile .dockerignore fc_app_container.py \
        feishu_api.py task_manager.py requirements-docker.txt \
        crawlers/ image_processor/ fc_deploy/
git commit -m "Initial commit: FC custom container deployment"

git remote add origin https://github.com/<你的用户名>/feishu-bot-fc.git
git push -u origin main
```

### 步骤 3：ACR 绑定 GitHub

```
1. 打开 https://cr.console.aliyun.com（区域选 cn-hangzhou）
2. 左侧 → 实例列表 → 点击个人版实例
3. 左侧 → 仓库管理 → 代码源
4. 点击 GitHub 旁的「绑定账号」→ 授权登录
```

### 步骤 4：创建 ACR 镜像仓库 + 配置自动构建

```
1. 左侧 → 仓库管理 → 镜像仓库 → 创建镜像仓库
2. 填写：
   - 命名空间：feishu-bot
   - 仓库名称：processor
   - 仓库类型：私有
   - 摘要：飞书机器人FC容器镜像
3. 下一步 → 代码源：
   - 代码源：GitHub
   - 选择仓库：feishu-bot-fc
   - ✅ 勾选「代码变更时自动构建镜像」
   - ❌ 不勾选「海外机器构建」
   - ❌ 不勾选「不使用缓存」
4. 创建镜像仓库
5. 进入仓库 → 左侧「构建」→ 添加规则：
   - 类型：Branch
   - Branch/Tag：main
   - 构建上下文目录：/
   - Dockerfile文件名：Dockerfile
   - 镜像版本：latest
6. 点击「立即构建」
```

### 步骤 5：等待构建完成

构建约需 15-25 分钟（需要下载基础镜像 + Chromium + Python 依赖）。

构建完成后在「镜像版本」中查看。

### 步骤 6：部署到 FC

```
1. 打开 https://fcnext.console.aliyun.com（cn-hangzhou）
2. 进入服务：feishu-bot-service
3. 创建函数 → 使用容器镜像
4. 选择镜像：
   - 镜像类型：容器镜像服务
   - 选择刚才构建的镜像：feishu-bot/processor:latest
5. 配置：
   - 内存：2048 MB（推荐）
   - 超时时间：600 秒
   - 实例并发：1
   - 监听端口：9000
6. 环境变量：
   FEISHU_APP_ID = cli_aab41bffbd389bc0
   FEISHU_APP_SECRET = [已移除 - 请从环境变量获取]
7. 触发器：HTTP 触发器
   - 请求方法：ALL
   - 认证方式：无需认证
8. 创建
```

### 步骤 7：配置飞书 Webhook

将 FC 提供的 URL（如 `https://xxx.cn-hangzhou.fcapp.run/webhook/feishu`）配置到飞书开放平台 → 事件订阅。

---

## 方案 B（备选）：CloudShell 手动构建

如果不想创建 GitHub 账号，可以用阿里云 CloudShell。

### 步骤 1：上传代码到 OSS

```bash
# 在本地打包代码
cd /path/to/feishu_bot_v2
tar -czf feishu-bot-source.tar.gz \
    Dockerfile .dockerignore fc_app_container.py \
    feishu_api.py task_manager.py requirements-docker.txt \
    crawlers/ image_processor/ fc_deploy/
```

然后上传到 OSS：`oss://feishu-bot-tasks/source/feishu-bot-source.tar.gz`

### 步骤 2：打开 CloudShell

1. 登录阿里云控制台
2. 点击顶部工具栏的 CloudShell 图标 ☁️
3. 等待初始化

### 步骤 3：在 CloudShell 中构建

```bash
# 下载源码
wget -O source.tar.gz "https://feishu-bot-tasks.oss-cn-hangzhou.aliyuncs.com/source/feishu-bot-source.tar.gz"
tar -xzf source.tar.gz

# 安装 Docker（CloudShell 可能已预装）
which docker || (apk add docker && rc-update add docker boot && rc-service docker start)

# 登录 ACR
docker login --username=<阿里云账号> registry.cn-hangzhou.aliyuncs.com

# 构建并推送
docker build -t registry.cn-hangzhou.aliyuncs.com/feishu-bot/processor:latest .
docker push registry.cn-hangzhou.aliyuncs.com/feishu-bot/processor:latest
```

### 步骤 4：部署到 FC

同方案 A 的步骤 6。

---

## 方案 C（高级）：临时 ECS 构建

适用于需要完全控制构建环境的场景。

```bash
# 1. 创建最低配 ECS（按量付费，约 0.1 元/小时）
# 2. SSH 登录
# 3. 安装 Docker
# 4. 拉取代码 → docker build → docker push
# 5. 释放 ECS
```

---

## 常见问题

### Q: 构建超时（30分钟不够）？
A: 个人版构建超时 30 分钟，首次构建下载 Chromium 可能较慢。建议：
- 关闭「不使用缓存」（默认），第二次构建会快很多
- 如需更长时间，考虑升级企业版

### Q: 构建失败（内存不足）？
A: 确保 Dockerfile 中使用了 `--no-cache-dir`（已有），减少中间层大小。

### Q: 能不用任何外部平台（包括 GitHub）吗？
A: 可以，使用方案 B（CloudShell + OSS）。

---

## 部署后的验证

```bash
# 健康检查
curl https://<FC-URL>/health

# 应该返回: {"status":"ok","mode":"container"}

# 测试 webhook（模拟飞书消息）
curl -X POST https://<FC-URL>/webhook/feishu \
  -H "Content-Type: application/json" \
  -d '{"challenge":"test123","type":"url_verification"}'

# 应该返回: {"challenge":"test123"}
```
