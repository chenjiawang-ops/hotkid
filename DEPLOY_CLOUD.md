# 完全云端部署指南（零本地 Docker）

> 🎯 目标：不安装 Docker，100% 云端构建镜像并部署到 FC  
> ✅ 源码永久托管：Gitee 私有仓库 `gitee.com/hotkidddd/feishu-bot`  
> ✅ 无过期 URL 依赖：Gitee → ACR → FC 全链路永久有效

---

## 方案选择

| 方案 | 本地需要 | 云端做什么 | 长期稳定性 |
|------|---------|-----------|-----------|
| **A: Gitee + ACR 自动构建** | git（你已有） | ACR 自动构建 Docker → FC 部署 | ✅ 永久 |

> ⚠️ 方案 B/C（CloudShell/ECS）已废弃。OSS 签名 URL 只是临时传输，不应用于长期部署。

---

## 方案 A：Gitee 私有仓库 + ACR 自动构建

### 当前状态

```
✅ Gitee 仓库已创建: https://gitee.com/hotkidddd/feishu-bot
✅ 代码已推送 (108 objects, 97 files, 221KB)
✅ 仓库为私有（公开需 2FA 认证）
⏳ 待配置 ACR 自动构建
⏳ 待 FC 部署
```

### 步骤 1：开通 ACR 容器镜像服务

1. 打开 https://cr.console.aliyun.com（区域选 cn-hangzhou）
2. 如果首次使用，点击「开通容器镜像服务」
3. 选择「个人版」（免费，每月 10GB 免费存储）
4. 设置 Registry 登录密码（记住这个密码，后续需要）

完成后你会得到 ACR 实例地址，格式：`registry.cn-hangzhou.aliyuncs.com`

### 步骤 2：绑定 Gitee 代码源

1. ACR 控制台 → 左侧「代码源」
2. 点击 Gitee 旁的「绑定账号」
3. 用 Gitee 账号 `hotkidddd` 授权登录
4. 授权后可见仓库 `hotkidddd/feishu-bot`

### 步骤 3：创建 ACR 镜像仓库 + 配置自动构建

1. ACR 控制台 → 左侧「镜像仓库」→ 创建镜像仓库
2. 填写：
   - 命名空间：`feishu-bot`
   - 仓库名称：`processor`
   - 仓库类型：私有
   - 摘要：飞书机器人FC容器镜像
3. 下一步 → 代码源：
   - 代码源：Gitee
   - 选择仓库：`hotkidddd/feishu-bot`
   - ✅ 勾选「代码变更时自动构建镜像」
   - ❌ 不勾选「海外机器构建」
4. 创建镜像仓库
5. 进入仓库 → 左侧「构建」→ 添加规则：
   - 类型：Branch
   - Branch/Tag：`main`
   - 构建上下文目录：`/`
   - Dockerfile 文件名：`Dockerfile`
   - 镜像版本：`latest`
6. 点击「立即构建」

### 步骤 4：等待构建完成

构建约需 **15-25 分钟**（需要下载 Python + Playwright + Chromium + OpenCV）。

构建完成后在「镜像版本」中看到 `latest` 状态为「成功」即可。

### 步骤 5：FC Custom Container 部署

1. 打开 https://fcnext.console.aliyun.com（cn-hangzhou）
2. 进入服务：`feishu-bot-service`（如不存在则创建）
3. 创建函数 → 使用容器镜像
4. 选择镜像：
   - 镜像类型：容器镜像服务
   - 选择：`feishu-bot/processor:latest`
5. 配置：
   ```
   内存：2048 MB
   超时时间：600 秒
   实例并发：1
   监听端口：9000
   ```
6. 环境变量：
   ```
   FEISHU_APP_ID = cli_aab41bffbd389bc0
   FEISHU_APP_SECRET = 你的飞书 App Secret
   ```
7. 触发器：HTTP 触发器
   - 请求方法：ALL
   - 认证方式：无需认证
8. 创建并记录 HTTP 触发器 URL（如 `https://xxx.cn-hangzhou.fcapp.run`）

### 步骤 6：配置飞书 Webhook

1. 飞书开放平台 → 事件订阅
2. 请求地址配置为：`https://<FC-URL>/webhook/feishu`
3. 添加事件：`im.message.receive_v1`（接收消息）
4. 保存，飞书会向你的 URL 发送 challenge 验证

### 步骤 7：验证

```bash
# 健康检查
curl https://<FC-URL>/health
# 返回: {"status":"ok","mode":"container"}

# 在飞书群里 @机器人 + 发淘宝链接测试
```

---

## 部署链路（长期稳定）

```
用户 @机器人 + 发链接
    ↓
飞书开放平台 → HTTP POST (Webhook)
    ↓
FC Custom Container (feishu-bot/processor:latest)
    ├── Flask HTTP Server (端口 9000)
    ├── Playwright + Chromium → 爬取淘宝/拼多多
    ├── OpenCV + Pillow → AI 智能裁剪 + HD 放大
    └── 飞书 API → 发送图片到群
    ↑
ACR 自动构建 (registry.cn-hangzhou.aliyuncs.com)
    ↑
Gitee 仓库 (永久源码托管，无过期问题)
    ↑
git push (开发时推送代码)
```

## 常见问题

### Q: OSS 签名 URL 7天过期怎么办？
A: **不再需要 OSS URL**。源码已托管在 Gitee 私有仓库，这是永久存储。ACR 直接从 Gitee 拉取代码构建，不会有任何过期问题。

### Q: 代码更新后如何部署？
A: 只需 `git push` 到 Gitee → ACR 自动检测变更 → 自动重新构建镜像 → FC 重新部署（配置自动部署后）。

### Q: 构建超时（30分钟不够）？
A: 个人版构建超时 30 分钟，首次构建可能较慢（下载大文件）。确保 Dockerfile 中已使用 `--no-cache-dir`（已配置），第二次增量构建会快很多。

### Q: 如果需要公开仓库？
A: Gitee 要求 2FA 或绑定第三方账号才能创建公开仓库。进入 https://gitee.com/hotkidddd/edit → 绑定微信/QQ/钉钉 后再改为公开。

---

## 部署后维护

### ACR 自动重新部署（推荐）

构建成功后，可配置 FC 自动追踪镜像更新：
- FC 控制台 → 函数配置 → 勾选「启用镜像加速」和「自动更新镜像」

### 回滚

ACR 保留最近 30 个镜像版本，可在 FC 控制台选择历史版本回滚。

### 监控

阿里云 FC 控制台提供：
- 调用次数、错误率、延迟等监控指标
- 日志服务 SLS（实时查看容器日志）
- 告警配置（错误率超阈值自动通知）
