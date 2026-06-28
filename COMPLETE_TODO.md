# 飞书电商评论图片处理机器人 — 完整待办清单与交付文档

> 更新时间：2026-06-28 12:00  
> 当前状态：✅ P0/P1 已全部完成，待 FC 云端部署

---

## 一、已完成事项

### P0 — 安全清理 ✅

| # | 事项 | 操作 | 验证 |
|---|------|------|------|
| 1 | 删除含密钥的 fc_deploy 脚本 | 删除 deploy.py, deploy_simple.py, deploy_fc2.py, deploy_webhook.py, deploy_via_api.py, build_and_deploy.py | `grep -rn 'UKYhXz\|ZIEitP' --include='*.py'` → 无结果 |
| 2 | 清理测试脚本硬编码密钥 | 批量移除 7 个测试脚本中的默认密钥值 | `grep -rn '7c0sbala' --include='*.py'` → 无结果 |
| 3 | 清理文档中的密钥 | 替换 9 个 .md 文件中的密钥为 [已移除] | `grep -rn '7c0sbala\|LTAI5t' --include='*.md'` → 仅历史引用 |
| 4 | 删除 app.py.bak | 备份文件含密钥 | 文件已删除 |
| 5 | 删除 configure_feishu.sh | v1 配置脚本含 AppID/Secret/Token | 文件已删除 |
| 6 | 更新 .gitignore | 增加 `**/.env`, `*.bak`, `*.orig` | `.gitignore` 已验证 |
| 7 | 更新 TODO.md | 移除旧凭证信息，改为架构说明 | 文件已重写 |

### P1 — 路径独立化 ✅

| # | 事项 | 操作 | 验证 |
|---|------|------|------|
| 8 | 移除 app.py 硬编码 `/tmp/` 路径 | `api_test_send` 改为从参数读取 | `grep '/tmp/' app.py` 仅剩 tempfile.gettempdir() |
| 9 | 确认核心模块使用 tempfile | app.py, fc_app_container.py 已全部使用 `tempfile.gettempdir()` | 代码审查通过 |

### P2 — 会话/UX 优化 ✅

| # | 事项 | 操作 | 验证 |
|---|------|------|------|
| 10 | 重写 fc_app_container.py 会话管理 | 完整状态机：休眠→@bot唤醒→活跃→10min超时→休眠 | 代码逻辑审查 |
| 11 | 同步 app.py 会话 UX | 统一超时提示语、唤醒消息、忽略指令处理 | 代码逻辑审查 |
| 12 | 修复 E2E 测试 mock 事件格式 | sender_id 改为 dict 格式 `{"open_id": "..."}` | E2E 测试通过 |
| 13 | 增加 "忽略" 指令处理 | 任何时候发送 "忽略" 即可中止交互 | 代码已实现 |

### P3 — E2E 测试 ✅

| # | 事项 | 操作 | 验证 |
|---|------|------|------|
| 14 | 完整端到端测试 | 淘宝短链 → 爬取 → AI处理 → 飞书群发送 | ✅ 全部通过 |

**E2E 测试详情：**

```
测试链接: https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui
任务编号: #1001

步骤 1 — 短链解析:
  输入: https://e.tb.cn/h.RIv9ekWXRkPcmmz
  输出: https://item.taobao.com/item.htm?id=1001329850283
  商品ID: 1001329850283
  ✅ 通过

步骤 2 — 浏览器爬取:
  登录态: ✅ Cookie 有效，无需扫码
  主图: ✅ main_1.webp
  评论图: ✅ comment_1.jpg (1条带图评论)
  总计: 2 张图片
  耗时: 8.1s
  ✅ 通过

步骤 3 — AI 智能处理:
  主图 1170×1159: 检测到文字内容 → 跳过旋转 → 宽松比例裁剪 → 3198×3552
  评论图 1894×1134: 检测到文字内容 → 跳过旋转 → 竖版裁剪 → 3198×4264
  处理: 2/2 成功
  耗时: 2.6s
  ✅ 通过

步骤 4 — 飞书群发送:
  图片 1/2: ✅ img_v3_02133_f74aea9b
  图片 2/2: ✅ img_v3_02133_72b86996
  文本通知: ✅
  发送: 2/2 成功
  耗时: 5.3s
  ✅ 通过

总耗时: 16.1s
成功率: 100% (2/2)
```

---

## 二、待办事项（按优先级排列）

### P2 — FC 云端部署 🔜

| # | 事项 | 操作 | 前置条件 | 验证方式 |
|---|------|------|---------|---------|
| 15 | **获取阿里云 ACR 实例** | 登录阿里云控制台 → 容器镜像服务 → 创建个人实例（免费） | 阿里云账号 | ACR 控制台可见实例地址 |
| 16 | **创建 ACR 命名空间和仓库** | 命名空间 `feishu-bot`，仓库 `processor` | ACR 实例 | `docker login` 成功 |
| 17 | **构建 Docker 镜像** | 方案A: GitHub Actions（推荐，完全云端）| GitHub 仓库 + ACR 密码 | Actions 日志显示推送成功 |
| | | 方案B: 阿里云 CloudShell（浏览器操作）| 浏览器 | `docker push` 成功 |
| 18 | **FC Custom Container 部署** | FC 控制台 → 创建函数 → 使用容器镜像 → 选择 ACR 镜像 | ACR 镜像就绪 | FC 函数状态为 "已部署" |
| 19 | **配置 FC 环境变量** | 在 FC 控制台设置: FEISHU_APP_ID, FEISHU_APP_SECRET | 已重置的飞书密钥 | 函数启动日志无报错 |
| 20 | **配置 HTTP 触发器** | FC 触发器 → HTTP 触发器 → 认证方式: 无需认证 → 方法: GET+POST | FC 函数部署成功 | 浏览器访问返回 JSON |
| 21 | **飞书开放平台配置 Webhook** | 在飞书开放平台 → 事件订阅 → 配置请求地址为 FC URL | HTTP 触发器 URL | 飞书 URL 验证通过 |
| 22 | **生产 E2E 验证** | 在真实飞书群 @机器人 + 发链接，验证完整流程 | 飞书配置完成 | 图片成功发送到群 |

### P3 — 安全加固 🔜

| # | 事项 | 操作 | 前置条件 | 验证方式 |
|---|------|------|---------|---------|
| 23 | **重置飞书 App Secret** | 飞书开放平台 → 应用凭证 → 重置 Secret | - | 新 Secret 可用 |
| 24 | **重置/删除泄露的阿里云 AK** | 阿里云 RAM 控制台 → 禁用泄露的 AccessKey (LTAI5tAQcCD... 和 LTAI5t63...) | 新 AK 创建备用 | 旧 AK 调用 API 返回 403 |
| 25 | **将 .env 加入 .gitignore 并清理 git 历史** | 确认 .env 不在 git 跟踪中；如已提交，使用 `git filter-branch` 清理 | 仓库有 git | `.env` 不在 `git ls-files` 中 |

### P4 — 代码整理（可选）

| # | 事项 | 操作 | 验证方式 |
|---|------|------|---------|
| 26 | 清理冗余测试脚本 | 将 `diag_*.py`, `debug_*.py` 移至 `debug/` 目录或删除 | 根目录文件数减少 |
| 27 | 统一 app.py 和 fc_app_container.py | 考虑将两者合并为单一入口，通过环境变量控制行为 | 两端行为一致 |
| 28 | 删除 v1 项目 (feishu_comment_bot) | 确认不再需要后移除，避免混淆 | 项目目录清理 |

---

## 三、FC 部署前置条件清单

### 必须满足的条件

| 条件 | 说明 | 如何获取 |
|------|------|---------|
| 阿里云账号 | 已实名认证 | 注册 aliyun.com |
| 容器镜像服务 (ACR) | 免费个人版即可 | 控制台开通 |
| 函数计算 (FC) 服务 | 已开通，区域 cn-hangzhou | 控制台开通 |
| 飞书开放平台应用 | 已创建，获得 App ID 和 App Secret | 飞书开放平台 |
| 飞书机器人已添加到群 | 群中有机器人成员 | 飞书群设置 → 添加机器人 |

### 架构调整点

1. **从双函数 → 单容器**：旧的 webhook + processor 双函数方案已废弃，统一为 Custom Container 单容器方案
2. **端口确认**：FC Custom Container 默认端口 9000（Dockerfile 中 EXPOSE 9000，fc_app_container.py 监听 9000）
3. **内存要求**：建议 2GB+（Chromium headless 需要约 500MB，图片处理需要约 300MB）
4. **超时设置**：建议 600s+（淘宝爬虫可能需要 30-120s，包含扫码登录等待）
5. **镜像大小**：约 500MB（Python 3.9-slim + Playwright + Chromium Headless Shell + OpenCV）

### FC 部署限制

| 限制项 | 值 | 说明 |
|--------|-----|------|
| 镜像大小上限 | 10GB | 足够（实际 ~500MB） |
| 单次调用最大内存 | 8GB | 满足需求（建议 2GB） |
| 单次调用最大超时 | 3600s (1h) | 满足需求（爬虫+处理约 30s） |
| 并发实例数 | 默认 100 | 小规模使用足够 |
| 冷启动延迟 | ~5-15s | 首次调用需拉取镜像 |

---

## 四、用户交互流程

### 完整交互状态机

```
                    @机器人 + 链接
    ┌──────────────────────────────────┐
    │                                  │
    ▼                                  │
 [休眠态]  ──@机器人──▶  [唤醒]  ──发链接──▶  [处理中]  ──▶  [完成]
    ▲                      │                         │
    │                      │ @机器人（无链接）        │ 取消
    │                      ▼                         ▼
    │                  [提示发链接]              [任务取消]
    │                      │
    │         10分钟无交互   │
    └──────────────────────┘
```

### 各状态消息模板

| 触发条件 | 机器人回复 |
|---------|-----------|
| @机器人 + 链接（休眠→唤醒） | `🔔 机器人已唤醒！请发送淘宝商品链接。` → 开始处理 |
| @机器人 + 链接（已活跃） | 直接开始处理 |
| @机器人（无链接，唤醒） | `🔔 机器人已唤醒！请发送淘宝商品链接。...` |
| @机器人（无链接，活跃） | `你好！请发送淘宝商品链接...` |
| 发链接（活跃中） | 直接开始处理（无需 @机器人） |
| 发链接（已超时） | `⏰ 会话已超时...请先 @机器人 唤醒` |
| 发 "取消" | `🛑 已收到取消指令...` |
| 发 "忽略" | `👋 已忽略。` |
| 10分钟无交互 | 自动进入休眠（无消息） |

---

## 五、快速启动指南

### 本地开发

```bash
# 1. 复制环境变量模板
cp .env.example .env
# 编辑 .env，填入真实的 FEISHU_APP_ID 和 FEISHU_APP_SECRET

# 2. 安装依赖（系统 Python 3.11）
pip install flask requests pillow playwright opencv-python opencv-contrib-python
python -m playwright install chromium

# 3. 启动
python app.py

# 4. E2E 测试
curl -X POST http://localhost:8080/e2e/test \
  -H "Content-Type: application/json" \
  -d '{"chat_id":"oc_YOUR_CHAT_ID","url":"https://e.tb.cn/h.xxx"}'
```

### FC 云端部署

```bash
# 详细步骤见 DEPLOY_CLOUD.md
# 方案A: GitHub + ACR 自动构建（推荐）
# 方案B: CloudShell 浏览器构建
# 方案C: 临时 ECS 构建
```

---

## 六、项目文件结构

```
feishu_bot_v2/
├── app.py                  # 本地开发入口（Flask，端口 8080）
├── fc_app_container.py     # FC Custom Container 入口（Flask，端口 9000）
├── feishu_api.py           # 飞书 API 客户端（Token 管理 + 消息/图片发送）
├── task_manager.py         # 任务管理器（内存版）
├── Dockerfile              # Docker 镜像构建文件
├── .env.example            # 环境变量模板（无密钥）
├── .gitignore              # Git 忽略规则
├── requirements-docker.txt # Docker 环境 Python 依赖
├── setup.sh                # 本地环境初始化脚本
│
├── crawlers/
│   ├── comment_crawler.py  # RealTaobaoCrawler + RealPDDCrawler
│   ├── taobao/             # 淘宝爬虫子模块
│   └── pdd/                # 拼多多爬虫子模块
│
├── image_processor/
│   └── processor.py        # AIImageProcessor（AI裁剪 + HD放大）
│
├── fc_deploy/              # FC 部署相关
│   ├── webhook/            # 旧 Webhook 函数（参考）
│   ├── processor/          # 旧 Processor 函数（参考）
│   └── oss_task_manager.py # OSS 任务管理器
│
└── tests/                  # 测试文件
    ├── test_e2e_regression.py
    └── test_taobao_e2e.py
```

---

## 七、下一步行动

**立即可做（不依赖外部）：**
- [x] P0 安全清理
- [x] P1 路径独立化
- [x] P2 会话/UX 优化
- [x] P3 E2E 测试

**需要用户操作：**
- [ ] 重置飞书 App Secret（安全）
- [ ] 禁用泄露的阿里云 AccessKey（安全）
- [ ] 开通 ACR 容器镜像服务
- [ ] 构建 Docker 镜像并推送到 ACR
- [ ] FC Custom Container 部署
- [ ] 飞书开放平台配置 Webhook URL
- [ ] 生产环境 E2E 验证
