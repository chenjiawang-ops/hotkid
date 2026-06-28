# 飞书电商评论图片处理机器人 - 阿里云 FC 部署方案

## 目录
- [项目背景](#项目背景)
- [架构设计](#架构设计)
- [核心难点解决方案](#核心难点解决方案)
- [函数拆分设计](#函数拆分设计)
- [状态持久化方案](#状态持久化方案)
- [Playwright 打包方案](#playwright-打包方案)
- [部署步骤](#部署步骤)
- [费用估算](#费用估算)
- [测试验证](#测试验证)

---

## 项目背景

### 当前架构问题
1. **FC 执行时长限制**：同步 10min，异步 30min
2. **Playwright 依赖**：需要 Chromium 浏览器
3. **状态管理**：当前 TaskManager 是内存 dict，FC 多实例不共享
4. **用户要求**：换一台设备，在飞书群丢链接也能用（即服务必须在云端）

### 技术栈
- **Web 框架**：Flask
- **爬虫**：Playwright (Chromium)
- **图片处理**：OpenCV (AIImageProcessor)
- **API 调用**：requests (飞书 API)
- **部署目标**：阿里云函数计算 (FC)

---

## 架构设计

### 整体架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        飞书开放平台                              │
│  (用户@机器人 + 商品链接) → Webhook → 阿里云 FC                 │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
            ┌────────────────────────────┐
            │  FC 函数1: Webhook 接收函数  │
            │  (HTTP Trigger, 同步)       │
            │  - 接收飞书 webhook          │
            │  - 验证签名                  │
            │  - 立刻返回 200             │
            │  - 调用 FC 异步函数          │
            └────────────┬─────────────────┘
                         │ FC 异步调用
                         ▼
            ┌────────────────────────────┐
            │ FC 函数2: 异步处理任务函数   │
            │ (异步调用, 30min 超时)      │
            │ - 爬取评论图片 (Playwright) │
            │ - 处理图片 (OpenCV)         │
            │ - 上传并发送 (飞书 API)     │
            │ - 状态持久化 (OSS)          │
            └────────────────────────────┘
                         │
                         ▼
            ┌────────────────────────────┐
            │   OSS 状态存储              │
            │   (JSON 文件)              │
            └────────────────────────────┘
```

### 核心设计原则
1. **快速响应**：Webhook 接收函数必须在 3 秒内返回 200，否则飞书会重试
2. **异步处理**：耗时的爬取和处理任务放在异步函数中
3. **状态共享**：使用 OSS 存储任务状态，支持多实例共享
4. **无状态函数**：FC 函数本身不保存状态，所有状态都存在 OSS

---

## 核心难点解决方案

### 难点1：FC 执行时长限制

**问题**：
- 同步调用：最大 10 分钟
- 异步调用：最大 30 分钟
- 爬取 + 处理 + 上传可能需要 3-5 分钟

**解决方案**：
```
Webhook 接收函数 (同步)
  ↓ 立刻返回 200
  ↓ 调用异步函数
异步处理任务函数 (异步，30min 超时)
  ↓ 执行所有耗时操作
  ↓ 爬取、处理、上传
```

**关键代码逻辑**：
```python
# Webhook 接收函数
def handler(request):
    # 1. 解析飞书 webhook 数据
    data = json.loads(request.body)
    
    # 2. 立刻返回 200 (必须在 3 秒内)
    response = {"code": 0}
    
    # 3. 异步调用处理函数在后台执行
    fc_client.invoke_function(
        function_name='process-task',
        invocation_type='Async',  # 异步调用
        payload=json.dumps(data)
    )
    
    return response
```

### 难点2：Playwright 依赖 (Chromium 浏览器)

**问题**：
- Playwright 需要 Chromium 浏览器
- FC 默认环境没有浏览器
- 需要打包浏览器到函数包或使用层

**解决方案选项**：

#### 方案A：使用自定义层 (推荐)
1. 下载 Playwright 的 Chromium 到本地
2. 打包成 FC Layer (最大 250MB)
3. 函数引用该 Layer

**优点**：函数包体积小，分层复用
**缺点**：Chromium ~150MB + Playwright ~50MB = ~200MB，接近层大小限制

#### 方案B：打包到函数包
1. 将 Chromium 和 Playwright 打包到函数 zip
2. 函数启动时设置环境变量 `PLAYWRIGHT_BROWSERS_PATH`

**优点**：简单直接
**缺点**：函数包可能超过 250MB 限制

#### 方案C：使用阿里云 Serverless Devs 工具 + 官方 Chromium Layer
1. 使用 serverless-devs 的 fc-kits 工具
2. 自动安装 Chromium 依赖

**优点**：官方支持，自动化程度高
**缺点**：需要学习 serverless-devs

**推荐方案**：方案A (自定义层) + 使用 Playwright 的 `chromium` 可执行文件

**具体步骤**：
```bash
# 1. 本地安装 Playwright 和 Chromium
pip install playwright
playwright install chromium --with-deps

# 2. 找到 Chromium 路径
# macOS: ~/Library/Caches/ms-playwright/chromium-1105
# Linux: ~/.cache/ms-playwright/chromium-1105

# 3. 打包成 Layer
# 目录结构:
# layer/
#   └── chromium/
#       └── chrome-linux/
#           └── chrome (可执行文件)

# 4. 上传 Layer 到 FC
```

**FC 函数代码中使用**：
```python
import playwright
from playwright.sync_api import sync_playwright

# 设置 Chromium 路径 (Layer 挂载路径)
chromium_path = "/opt/chromium/chrome-linux/chrome"
playwright.sync_api.chromium.launch(executable_path=chromium_path)
```

### 难点3：状态管理 (多实例不共享)

**问题**：
- 当前 TaskManager 使用内存 dict
- FC 多实例部署时，每个实例有自己的内存
- 任务状态无法共享

**解决方案选项**：

#### 方案1：OSS 存储 JSON 文件 (MVP, 推荐)
- 每个任务一个 JSON 文件：`oss://bucket/tasks/{task_id}.json`
- 优点：简单，无需额外服务
- 缺点：无锁机制，可能并发冲突

#### 方案2：Table Store (OTS)
- 阿里云表格存储
- 优点：高性能，支持原子操作
- 缺点：需要额外配置和费用

#### 方案3：Redis (云数据库 Redis 版)
- 优点：高性能，支持原子操作
- 缺点：需要额外费用

**推荐方案**：方案1 (OSS) 作为 MVP，后续升级到方案2 (OTS)

**OSS 状态管理实现**：
```python
import json
import oss2

class OSSTaskManager:
    def __init__(self, bucket):
        self.bucket = bucket
    
    def create_task(self, user_id, chat_id, platform, product_url):
        task_id = int(time.time() * 1000)  # 使用时间戳作为 ID
        task = {
            "task_id": task_id,
            "user_id": user_id,
            "chat_id": chat_id,
            "platform": platform,
            "product_url": product_url,
            "status": "pending",
            "cancel_requested": False,
            # ... 其他字段
        }
        # 保存到 OSS
        key = f"tasks/{task_id}.json"
        self.bucket.put_object(key, json.dumps(task))
        return task_id
    
    def get_task(self, task_id):
        key = f"tasks/{task_id}.json"
        try:
            result = self.bucket.get_object(key)
            return json.loads(result.read())
        except:
            return None
    
    def update_task_status(self, task_id, status, **kwargs):
        task = self.get_task(task_id)
        if not task:
            return False
        task["status"] = status
        task.update(kwargs)
        key = f"tasks/{task_id}.json"
        self.bucket.put_object(key, json.dumps(task))
        return True
```

**并发冲突处理** (简单版)：
- 读取 → 修改 → 写回
- 如果写回失败 (因为其他人修改了)，重试 3 次

---

## 函数拆分设计

### 函数1：Webhook 接收函数

**职责**：
1. 接收飞书 webhook 请求
2. 验证请求签名 (可选，提高安全性)
3. 解析消息内容
4. 立刻返回 200 (避免飞书重试)
5. 调用异步处理函数在后台执行任务

**触发器**：HTTP Trigger (同步)

**超时时间**：10 秒 (必须快速返回)

**代码示例**：
```python
# fc_webhook_handler.py
import json
import requests
from fc_client import FCClient

def handler(environ, start_response):
    """FC HTTP Trigger 入口函数"""
    
    # 1. 读取请求体
    try:
        request_body = environ['wsgi.input'].read().decode('utf-8')
        data = json.loads(request_body)
    except Exception as e:
        start_response('400 Bad Request', [('Content-Type', 'application/json')])
        return [json.dumps({"code": -1, "msg": "Invalid request"}).encode()]
    
    # 2. 处理飞书 URL 验证
    if 'challenge' in data:
        challenge = data['challenge']
        start_response('200 OK', [('Content-Type', 'application/json')])
        return [json.dumps({"challenge": challenge}).encode()]
    
    # 3. 解析事件
    event_type = data.get('header', {}).get('event_type')
    if event_type != 'im.message.receive_v1':
        start_response('200 OK', [('Content-Type', 'application/json')])
        return [json.dumps({"code": 0}).encode()]
    
    # 4. 立刻返回 200 (重要！)
    start_response('200 OK', [('Content-Type', 'application/json')])
    response = [json.dumps({"code": 0}).encode()]
    
    # 5. 异步调用处理函数 (在后台执行)
    # 注意：这里不能直接调用，需要返回响应后再调用
    # FC 提供了 fc.context 来异步调用其他函数
    invoke_async_processor(data)
    
    return response

def invoke_async_processor(data):
    """异步调用处理函数在后台执行"""
    try:
        # 使用 FC SDK 调用异步函数
        # 需要在 FC 控制台配置 "允许函数互相调用" 权限
        import os
        account_id = os.getenv('ACCOUNT_ID')
        region = os.getenv('REGION', 'cn-hangzhou')
        function_name = 'feishu-bot-processor'  # 异步处理函数的名称
        
        # 调用 FC API
        url = f"https://{account_id}.{region}.fc.aliyuncs.com/2021-04-06/services/{{service_name}}/functions/{function_name}/invocations"
        
        # 异步调用 (InvocationType=Async)
        headers = {
            'Content-Type': 'application/json',
            'X-Fc-Invocation-Type': 'Async'
        }
        
        # 注意：实际实现需要使用 FC SDK 或 aliyun-fc Python SDK
        # 这里只是伪代码
        pass
    except Exception as e:
        print(f"异步调用失败: {e}")
```

**注意事项**：
- 必须在 3 秒内返回 200，否则飞书会重试
- 不能在 handler 函数中直接执行耗时操作
- 需要配置 FC 函数的 "允许函数互相调用" 权限

### 函数2：异步处理任务函数

**职责**：
1. 接收 Webhook 函数传递的消息数据
2. 爬取评论图片 (Playwright)
3. 处理图片 (OpenCV)
4. 上传图片到飞书 (requests)
5. 发送消息到飞书群
6. 更新任务状态到 OSS

**触发器**：由 Webhook 函数异步调用

**超时时间**：30 分钟 (异步调用最长)

**代码示例**：
```python
# fc_processor.py
import json
import os
import time
import oss2
from playwright.sync_api import sync_playwright
from image_processor.processor import AIImageProcessor
from feishu_api import FeishuClient

def handler(event, context):
    """FC 异步函数入口"""
    
    # 1. 解析事件数据
    try:
        data = json.loads(event)
    except:
        data = event
    
    # 2. 初始化 OSS TaskManager
    endpoint = os.getenv('OSS_ENDPOINT')
    bucket_name = os.getenv('OSS_BUCKET')
    access_key_id = os.getenv('OSS_ACCESS_KEY_ID')
    access_key_secret = os.getenv('OSS_ACCESS_KEY_SECRET')
    
    auth = oss2.Auth(access_key_id, access_key_secret)
    bucket = oss2.Bucket(auth, endpoint, bucket_name)
    task_manager = OSSTaskManager(bucket)
    
    # 3. 解析飞书消息
    event_data = data.get('event', {})
    message = event_data.get('message', {})
    chat_id = message.get('chat_id')
    sender_id = message.get('sender', {}).get('sender_id')
    
    # 4. 提取商品链接
    content_str = message.get('content', '{}')
    content = json.loads(content_str)
    text = content.get('text', '')
    
    product_url = extract_product_url(text)
    if not product_url:
        feishu_client = FeishuClient(...)
        feishu_client.send_text_message(chat_id, "❌ 未找到有效的商品链接")
        return {"code": -1, "msg": "No product URL found"}
    
    # 5. 创建任务
    platform = identify_platform(product_url)
    task_id = task_manager.create_task(sender_id, chat_id, platform, product_url)
    
    # 6. 发送开始通知
    feishu_client = FeishuClient(...)
    feishu_client.send_text_message(chat_id, f"✅ 任务 #{task_id} 已开始处理！")
    
    # 7. 爬取评论图片
    task_manager.update_task_status(task_id, 'running')
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(product_url)
        # ... 爬取逻辑
        browser.close()
    
    # 8. 处理图片
    processor = AIImageProcessor()
    processed_images = processor.process_images(image_paths, ...)
    
    # 9. 上传并发送
    for img_path in processed_images:
        image_key = feishu_client.upload_image(img_path)
        feishu_client.send_image_message(chat_id, image_key)
    
    # 10. 更新任务状态
    task_manager.update_task_status(task_id, 'completed')
    
    return {"code": 0, "task_id": task_id}
```

---

## 状态持久化方案

### MVP 方案：OSS 存储 JSON 文件

**优点**：
- 简单，无需额外服务
- OSS 本身是高可用、持久化的
- 成本低 (OSS 标准存储 0.12 元/GB/月)

**缺点**：
- 无锁机制，可能并发冲突
- 读取和写入有延迟 (毫秒级)

**文件结构**：
```
oss://bucket/
  └── tasks/
      ├── 1700000000000.json
      ├── 1700000001000.json
      └── ...
```

**JSON 文件内容**：
```json
{
  "task_id": 1700000000000,
  "user_id": "ou_xxx",
  "chat_id": "oc_xxx",
  "platform": "taobao",
  "product_url": "https://item.taobao.com/item.htm?id=123",
  "status": "running",
  "cancel_requested": false,
  "total_images": 5,
  "processed_images": 2,
  "success_images": 0,
  "start_time": 1700000000.000,
  "end_time": null,
  "error_message": null,
  "images": []
}
```

**并发冲突处理** (重试机制)：
```python
def update_task_status(self, task_id, status, **kwargs):
    """更新任务状态 (带重试)"""
    max_retries = 3
    for i in range(max_retries):
        task = self.get_task(task_id)
        if not task:
            return False
        
        task["status"] = status
        task.update(kwargs)
        
        try:
            key = f"tasks/{task_id}.json"
            self.bucket.put_object(key, json.dumps(task))
            return True
        except oss2.exceptions.RequestError as e:
            if i == max_retries - 1:
                raise
            time.sleep(0.1)  # 等待 100ms 后重试
```

### 升级方案：Table Store (OTS)

**优点**：
- 支持原子操作 (Atomic Increment)
- 高性能 (毫秒级延迟)
- 无并发冲突问题

**表结构设计**：
```
Table Name: tasks
Primary Key: task_id (Integer)
Columns:
  - user_id (String)
  - chat_id (String)
  - platform (String)
  - product_url (String)
  - status (String)
  - cancel_requested (Integer)  # 0=False, 1=True
  - total_images (Integer)
  - processed_images (Integer)
  - success_images (Integer)
  - start_time (Integer)
  - end_time (Integer)
  - error_message (String)
  - images (String)  # JSON 数组
```

**成本**：
- 写入 CU: 0.004 元/万次
- 读取 CU: 0.006 元/万次
- 数据存储: 0.6 元/GB/月

---

## Playwright 打包方案

### 方案选择：自定义层 (Layer)

**原因**：
- 函数包体积限制：250MB (压缩前) / 500MB (解压后)
- Chromium ~150MB + Playwright ~50MB = ~200MB
- 使用层可以节省函数包空间，且可以复用

### 打包步骤

#### 步骤1：下载 Chromium

```bash
# 在本地 (macOS) 下载 Chromium
pip install playwright
playwright install chromium --with-deps

# Chromium 路径 (macOS)
# ~/Library/Caches/ms-playwright/chromium-1105/chrome-mac/Chromium.app/Contents/MacOS/Chromium

# 注意：macOS 的 Chromium 不能在 Linux (FC) 上运行
# 需要在 Linux 环境 (Docker) 中下载 Linux 版本的 Chromium
```

#### 步骤2：使用 Docker 下载 Linux 版 Chromium

```bash
# 启动一个 Linux 容器
docker run -it --rm -v $(pwd):/workspace python:3.9 bash

# 在容器内
pip install playwright
playwright install chromium --with-deps

# Chromium 路径 (Linux)
# /root/.cache/ms-playwright/chromium-1105/chrome-linux/chrome

# 打包
cd /root/.cache/ms-playwright/
tar -czf /workspace/chromium.tar.gz chromium-1105/
```

#### 步骤3：创建 FC Layer

```bash
# 解压并组织目录结构
mkdir -p layer/chromium/chrome-linux
tar -xzf chromium.tar.gz -C layer/chromium/

# 目录结构应该是：
# layer/
#   └── chromium/
#       └── chrome-linux/
#           ├── chrome (可执行文件)
#           ├── chrome_sandbox
#           └── ...

# 打包成 zip
cd layer
zip -r ../chromium-layer.zip .

# 上传到 FC
# 在 FC 控制台 -> 层 -> 创建层
# 上传 chromium-layer.zip
# 兼容运行时: Python 3.9
```

#### 步骤4：在函数中使用 Layer

```python
# fc_processor.py
import os
from playwright.sync_api import sync_playwright

def handler(event, context):
    # Layer 挂载路径: /opt
    chromium_path = "/opt/chromium/chrome-linux/chrome"
    
    with sync_playwright() as p:
        # 指定 Chromium 路径
        browser = p.chromium.launch(
            headless=True,
            executable_path=chromium_path,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        # ... 使用 browser
```

### 备选方案：使用 serverless-devs

```bash
# 安装 serverless-devs
npm install @serverless-devs/s -g

# 初始化项目
s init fc-kits

# 配置 playwight + chromium
# 在 s.yaml 中添加：
# componenets:
#   chromium:
#     component: fc-kits@0.0.1
#     props:
#       type: playwright
```

---

## 部署步骤

### 前置条件
1. 阿里云账号
2. 开通函数计算 (FC) 服务
3. 开通对象存储 (OSS) 服务
4. 安装阿里云 CLI 或 Serverless Devs

### 步骤1：创建 OSS Bucket

```bash
# 使用阿里云 CLI
aliyun oss mb oss://feishu-bot-tasks --region cn-hangzhou

# 或者在 OSS 控制台创建
# Bucket 名称: feishu-bot-tasks
# 地域: 华东 1 (杭州)
# 存储类型: 标准存储
```

### 步骤2：创建 FC 服务

```bash
# 使用阿里云 CLI
aliyun fc CreateService --ServiceName feishu-bot-service --Description "飞书电商评论图片处理机器人"

# 或者在 FC 控制台创建
# 服务名称: feishu-bot-service
# 描述: 飞书电商评论图片处理机器人
```

### 步骤3：创建 Layer (Playwright + Chromium)

参考 [Playwright 打包方案](#playwright-打包方案)

### 步骤4：部署 Webhook 接收函数

```bash
# 1. 创建函数包
mkdir -p fc_webhook
cd fc_webhook

# 2. 安装依赖
pip install flask requests -t .

# 3. 复制代码
cp ../app.py .
cp ../feishu_api.py .

# 4. 打包
zip -r ../webhook-function.zip .

# 5. 创建函数 (FC 控制台)
# 函数名称: feishu-bot-webhook
# 运行时: Python 3.9
# 代码包: webhook-function.zip
# 触发器: HTTP Trigger
#   - 认证方式: 无需认证
#   - 方法: POST
```

**函数配置**：
```yaml
# s.yaml (使用 Serverless Devs)
edition: 1.0.0
name: feishu-bot
access: default

services:
  webhook:
    component: devsapp/fc
    props:
      region: cn-hangzhou
      service:
        name: feishu-bot-service
      function:
        name: feishu-bot-webhook
        runtime: python3.9
        codeUri: ./fc_webhook
        handler: app.handler
        memorySize: 128
        timeout: 10
      triggers:
        - name: http-trigger
          type: http
          config:
            authType: anonymous
            methods:
              - POST
```

### 步骤5：部署异步处理任务函数

```bash
# 1. 创建函数包
mkdir -p fc_processor
cd fc_processor

# 2. 安装依赖 (包括 Playwright)
pip install flask requests opencv-python playwright -t .

# 注意：playwright 包很大，可能需要先安装到本地再复制

# 3. 复制代码
cp ../app.py .
cp ../feishu_api.py .
cp -r ../crawlers .
cp -r ../image_processor .

# 4. 打包
zip -r ../processor-function.zip .

# 5. 创建函数 (FC 控制台)
# 函数名称: feishu-bot-processor
# 运行时: Python 3.9
# 代码包: processor-function.zip
# 层: chromium-layer (创建的 Layer)
# 内存: 1024 MB (处理图片需要更多内存)
# 超时时间: 1800 秒 (30 分钟)
# 环境变量:
#   - OSS_ENDPOINT: oss-cn-hangzhou.aliyuncs.com
#   - OSS_BUCKET: feishu-bot-tasks
#   - OSS_ACCESS_KEY_ID: <your_access_key_id>
#   - OSS_ACCESS_KEY_SECRET: <your_access_key_secret>
#   - FEISHU_APP_ID: <your_feishu_app_id>
#   - FEISHU_APP_SECRET: <your_feishu_app_secret>
```

**函数配置**：
```yaml
# s.yaml
  processor:
    component: devsapp/fc
    props:
      region: cn-hangzhou
      service:
        name: feishu-bot-service
      function:
        name: feishu-bot-processor
        runtime: python3.9
        codeUri: ./fc_processor
        handler: fc_processor.handler
        memorySize: 1024
        timeout: 1800
        layers:
          - acs:fc:cn-hangzhou:layerversion/your-layer-id
        environmentVariables:
          OSS_ENDPOINT: oss-cn-hangzhou.aliyuncs.com
          OSS_BUCKET: feishu-bot-tasks
          OSS_ACCESS_KEY_ID: ${env(OSS_ACCESS_KEY_ID)}
          OSS_ACCESS_KEY_SECRET: ${env(OSS_ACCESS_KEY_SECRET)}
          FEISHU_APP_ID: ${env(FEISHU_APP_ID)}
          FEISHU_APP_SECRET: ${env(FEISHU_APP_SECRET)}
```

### 步骤6：配置函数权限

```bash
# 授予 FC 函数访问 OSS 的权限
# 在 RAM 控制台创建角色：
# 角色名称: fc-oss-access-role
# 信任主体: 函数计算
# 权限策略: AliyunOSSFullAccess (或自定义最小化权限)

# 将角色绑定到 FC 服务
aliyun fc UpdateService --ServiceName feishu-bot-service --Role fc-oss-access-role
```

### 步骤7：测试

```bash
# 1. 测试 Webhook 函数
curl -X POST https://<webhook-url> \
  -H "Content-Type: application/json" \
  -d '{
    "header": {"event_type": "im.message.receive_v1"},
    "event": {
      "message": {
        "message_type": "text",
        "content": "{\"text\": \"@机器人 https://item.taobao.com/item.htm?id=123\"}",
        "chat_id": "oc_test",
        "sender": {"sender_id": "ou_test"}
      }
    }
  }'

# 2. 检查 OSS 是否创建了任务文件
aliyun oss ls oss://feishu-bot-tasks/tasks/

# 3. 在飞书群中测试
# @机器人 + 商品链接
```

---

## 费用估算

### 费用组成

#### 1. 函数计算 (FC)
- **调用次数**：假设每天 100 次调用
- **执行时长**：
  - Webhook 函数：平均 0.5 秒
  - 处理任务函数：平均 3 分钟 (180 秒)
- **内存**：
  - Webhook 函数：128 MB
  - 处理任务函数：1024 MB

**计算公式**：
```
费用 = 调用次数 × (内存 × 时长 ÷ 1000) × 单价
```

**单价** (按量付费)：
- 调用次数：0.009 元/万次
- 执行时长：0.000110592 元/GB-秒

**月费用估算**：
```
Webhook 函数:
  调用次数: 100次/天 × 30天 = 3000次/月
  费用: 3000 ÷ 10000 × 0.009 = 0.0027 元
  
  执行时长: 3000次 × 0.5秒 × 0.128GB = 192 GB-秒
  费用: 192 × 0.000110592 = 0.021 元

处理任务函数:
  调用次数: 100次/天 × 30天 = 3000次/月
  费用: 3000 ÷ 10000 × 0.009 = 0.0027 元
  
  执行时长: 3000次 × 180秒 × 1GB = 540000 GB-秒
  费用: 540000 × 0.000110592 = 59.72 元

FC 总费用: 0.0027 + 0.021 + 0.0027 + 59.72 = 59.75 元/月
```

**优化建议**：
- 使用资源包：100 GB-秒/月 免费额度
- 预留实例：如果调用量稳定，可以购买预留实例 (更便宜)

#### 2. 对象存储 (OSS)
- **存储容量**：假设每个任务 1KB，每天 100 个任务，存储 30 天
  - 100 × 30 × 1KB = 3MB
- **请求次数**：每次调用 2 次读写 (创建 + 更新)
  - 100次/天 × 30天 × 2 = 6000次/月

**单价**：
- 存储：0.12 元/GB/月
- 读请求：0.01 元/万次
- 写请求：0.01 元/万次

**月费用估算**：
```
存储费用: 0.003GB × 0.12 = 0.00036 元
读请求: 3000 ÷ 10000 × 0.01 = 0.003 元
写请求: 3000 ÷ 10000 × 0.01 = 0.003 元

OSS 总费用: 0.006 元/月
```

#### 3. 公网流出流量
- 假设每次调用需要下载 5MB 图片，上传 1MB 图片
- 每天 100 次调用

**单价**：0.50 元/GB

**月费用估算**：
```
流量: 100次/天 × 30天 × 6MB = 18GB/月
费用: 18 × 0.50 = 9 元/月
```

### 总费用估算

| 服务 | 月费用 (元) |
|------|-------------|
| FC (按量付费) | 59.75 |
| OSS | 0.006 |
| 公网流量 | 9 |
| **合计** | **68.76** |

**使用资源包后的费用**：
- FC 资源包 (100 GB-秒/月免费)：减免 ~0.01 元
- FC 预留实例 (如果有稳定调用量)：可以更便宜
- **实际费用**: ~68 元/月

**优化后费用** (使用预留实例)：
- 如果有稳定调用量，购买预留实例可以更便宜
- 预估费用: ~30-40 元/月

---

## 测试验证

### 本地测试

```bash
# 1. 测试 Webhook 函数
python fc_webhook/app.py

# 2. 使用 curl 测试
curl -X POST <

### 单元测试

```python
# test_fc.py
import unittest
from fc_webhook.app import handler

class TestWebhookHandler(unittest.TestCase):
    def test_url_verification(self):
        """测试飞书 URL 验证"""
        event = {"challenge": "test_challenge"}
        result = handler(event, None)
        self.assertEqual(result["challenge"], "test_challenge")
    
    def test_message_processing(self):
        """测试消息处理"""
        event = {
            "header": {"event_type": "im.message.receive_v1"},
            "event": {
                "message": {
                    "message_type": "text",
                    "content": "{\"text\": \"@机器人 https://item.taobao.com/item.htm?id=123\"}",
                    "chat_id": "oc_test",
                    "sender": {"sender_id": "ou_test"}
                }
            }
        }
        result = handler(event, None)
        self.assertEqual(result["code"], 0)

if __name__ == "__main__":
    unittest.main()
```

### 集成测试

```bash
# 1. 部署到 FC
s deploy

# 2. 获取 Webhook URL
WEBHOOK_URL=$(s info | grep "webhook-url")

# 3. 测试 Webhook
curl -X POST $WEBHOOK_URL \
  -H "Content-Type: application/json" \
  -d @test_event.json

# 4. 检查 OSS
aliyun oss cat oss://feishu-bot-tasks/tasks/$(date +%s)000.json

# 5. 检查飞书群是否收到消息
```

### 端到端测试

1. 在飞书开放平台配置 Webhook URL
2. 在飞书群中 @机器人 + 商品链接
3. 验证：
   - 机器人立刻回复 "任务已开始处理"
   - 3-5 分钟后收到处理后的图片
   - OSS 中有任务状态文件
   - 可以查询任务状态

---

## 部署检查清单

- [ ] 创建 OSS Bucket
- [ ] 创建 FC 服务
- [ ] 创建 Layer (Playwright + Chromium)
- [ ] 部署 Webhook 接收函数
- [ ] 部署异步处理任务函数
- [ ] 配置函数环境变量
- [ ] 配置函数权限 (RAM 角色)
- [ ] 配置飞书 Webhook URL
- [ ] 测试 Webhook 接收
- [ ] 测试异步任务处理
- [ ] 测试端到端流程
- [ ] 监控和日志配置

---

## 常见问题

### Q1: FC 函数无法启动 Playwright (Chromium 找不到)

**解决方法**：
1. 检查 Layer 是否正确挂载 (路径: /opt)
2. 检查 Chromium 路径是否正确
3. 添加 `--no-sandbox` 参数
4. 在 FC 控制台查看函数日志

### Q2: 函数执行超时

**解决方法**：
1. 增加函数超时时间 (最大 30 分钟)
2. 优化代码 (减少不必要的等待)
3. 使用异步调用 (不阻塞 Webhook 返回)

### Q3: OSS 权限错误

**解决方法**：
1. 检查 RAM 角色是否正确绑定到 FC 服务
2. 检查环境变量中的 OSS Access Key 是否正确
3. 在 FC 控制台配置 "服务角色"

### Q4: 飞书 API 调用失败

**解决方法**：
1. 检查 FEISHU_APP_ID 和 FEISHU_APP_SECRET 是否正确
2. 检查 FC 函数是否有公网访问权限
3. 在函数配置中开启 "允许公网访问"

---

## 后续优化

1. **使用 Table Store 替换 OSS**：解决并发冲突问题
2. **使用 Redis 缓存 access_token**：避免每次调用都获取 token
3. **使用消息队列 (MNS)**：解耦 Webhook 接收和任务处理
4. **使用 CDN 加速图片下载**：减少公网流量费用
5. **监控和告警**：配置日志服务 (SLS) 和告警

---

## 总结

本方案通过将 Flask 应用拆分为两个 FC 函数 (Webhook 接收 + 异步处理)，解决了 FC 执行时长限制的问题。使用 OSS 存储任务状态，解决了多实例状态共享的问题。使用自定义 Layer 打包 Playwright 和 Chromium，解决了浏览器依赖的问题。

**关键要点**：
1. Webhook 函数必须快速返回 200 (3 秒内)
2. 使用 FC 异步调用来处理耗时任务
3. 使用 OSS (或 Table Store) 持久化任务状态
4. 使用 Layer 打包 Playwright 和 Chromium
5. 配置足够的函数内存和超时时间

**预估费用**：~68 元/月 (按量付费)，使用资源包后可降至 ~30-40 元/月。

---

**文档版本**: v1.0
**最后更新**: 2026-06-28
**作者**: CodeBuddy Code (阿里云 FC 部署专家)
