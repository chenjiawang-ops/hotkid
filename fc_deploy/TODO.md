# 阿里云 FC 部署 - 架构迁移说明

## 架构变更 (2026-06-28)

### 旧架构 (已废弃)
- 两个独立 FC 函数: webhook + processor
- 通过 fc2 SDK / REST API 部署
- 需要手动打包 zip + 依赖

### 新架构 (Custom Container)
- 统一 Docker 容器入口: `fc_app_container.py`
- 基于 Dockerfile 构建 → ACR → FC Custom Container 部署
- 单容器包含 Flask + Playwright + Chromium + AI 处理

## 关键文件

| 文件 | 用途 |
|------|------|
| `fc_app_container.py` | 容器统一入口 (Flask HTTP Server) |
| `../Dockerfile` | Docker 镜像构建文件 |
| `fc_deploy/webhook/index.py` | 旧版 Webhook 函数 (参考) |
| `fc_deploy/processor/index.py` | 旧版 Processor 函数 (参考) |
| `fc_deploy/oss_task_manager.py` | OSS 任务管理器 (可选) |
| `fc_deploy/processor/feishu_api_fc.py` | FC 版飞书客户端 (参考) |

## 部署流程

详细步骤见: `../DEPLOY_CLOUD.md`

1. 构建 Docker 镜像 (本地或 GitHub Actions / CloudShell)
2. 推送到 ACR (阿里云容器镜像服务)
3. FC Custom Container 部署
4. 在 FC 控制台配置环境变量 (FEISHU_APP_ID, FEISHU_APP_SECRET)
5. 在飞书开放平台配置 Webhook URL

## 技术要点

**FC Custom Container**: 
- 端口: 9000 (在 FC 控制台配置)
- 内存: 建议 2GB+ (Chromium 需要)
- 超时: 建议 600s+ (爬虫可能需要时间)
- 镜像大小: ~500MB (Python + Playwright + Chromium)
