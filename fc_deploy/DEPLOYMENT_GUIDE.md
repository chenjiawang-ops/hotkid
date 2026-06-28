# 阿里云 FC 部署指南

## 准备工作

### 1. 安装阿里云 CLI
```bash
# 安装阿里云 CLI
pip install aliyun-cli

# 配置认证
aliyun configure
```

### 2. 创建 OSS Bucket (用于存储任务状态)
```bash
# 创建 bucket (替换为你的 bucket 名称)
aliyun oss mb oss://feishu-bot-tasks --region cn-hangzhou

# 设置公共读权限（可选）
aliyun oss put-bucket-acl oss://feishu-bot-tasks private
```

### 3. 创建 FC 服务
```bash
# 创建服务
aliyun fc CreateService \
  --ServiceName feishu-bot-service \
  --Description "飞书电商评论图片处理机器人" \
  --RegionId cn-hangzhou
```

## 部署 Webhook 函数（接收飞书回调）

### 1. 打包函数代码
```bash
# 进入 webhook 目录
cd fc_deploy/webhook

# 打包（包含依赖）
zip -r webhook.zip index.py
```

### 2. 部署函数
```bash
aliyun fc CreateFunction \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-webhook \
  --Runtime python3.9 \
  --Handler index.handler \
  --Code ZipFile=webhook.zip \
  --RegionId cn-hangzhou
```

### 3. 创建 HTTP 触发器
```bash
aliyun fc CreateTrigger \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-webhook \
  --TriggerName http-trigger \
  --TriggerType http \
  --TriggerConfig '{"authType":"anonymous","methods":["POST"]}' \
  --RegionId cn-hangzhou
```

### 4. 配置环境变量
```bash
aliyun fc UpdateFunction \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-webhook \
  --EnvironmentVariables '{
    "ACCOUNT_ID": "你的阿里云账号ID",
    "REGION": "cn-hangzhou",
    "FC_SERVICE_NAME": "feishu-bot-service",
    "PROCESSOR_FUNCTION_NAME": "feishu-bot-processor",
    "FC_ACCESS_KEY_ID": "你的ACCESS_KEY_ID",
    "FC_ACCESS_KEY_SECRET": "你的ACCESS_KEY_SECRET"
  }' \
  --RegionId cn-hangzhou
```

## 部署 Processor 函数（异步处理任务）

### 1. 安装依赖并打包
```bash
# 进入 processor 目录
cd ../processor

# 安装依赖到本地目录
pip install -t . -r requirements.txt

# 打包
zip -r processor.zip . -x "*.pyc" "__pycache__/*"
```

**requirements.txt 内容：**
```
requests
opencv-python-headless
Pillow
oss2
```

### 2. 部署函数
```bash
aliyun fc CreateFunction \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-processor \
  --Runtime python3.9 \
  --Handler index.handler \
  --Code ZipFile=processor.zip \
  --Timeout 1800 \  # 30 分钟（异步执行最长 30 分钟）
  --RegionId cn-hangzhou
```

### 3. 配置环境变量
```bash
aliyun fc UpdateFunction \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-processor \
  --EnvironmentVariables '{
    "OSS_ENDPOINT": "oss-cn-hangzhou.aliyuncs.com",
    "OSS_BUCKET": "feishu-bot-tasks",
    "OSS_ACCESS_KEY_ID": "你的OSS_ACCESS_KEY_ID",
    "OSS_ACCESS_KEY_SECRET": "你的OSS_ACCESS_KEY_SECRET",
    "FEISHU_APP_ID": "你的飞书APP_ID",
    "FEISHU_APP_SECRET": "你的飞书APP_SECRET"
  }' \
  --RegionId cn-hangzhou
```

## 关键配置说明

### 1. FC 执行时长限制
- **同步调用（HTTP Trigger）**: 最大 10 分钟
- **异步调用**: 最大 30 分钟

解决方案：Webhook 函数立即返回 200，然后异步调用 Processor 函数处理任务。

### 2. Playwright 依赖（如果需要真实爬取）
FC 环境默认不包含 Chromium 浏览器。有两种方案：

**方案 A：使用 Custom Runtime + 打包 Chromium（推荐）**
1. 使用 `playwright install chromium` 下载浏览器
2. 将浏览器可执行文件打包到函数代码
3. 设置 `PLAYWRIGHT_BROWSERS_PATH` 环境变量

**方案 B：使用层（Layer）**
1. 创建自定义层，包含 Playwright 和 Chromium
2. 在函数配置中绑定层

### 3. OSS 状态管理
由于 FC 是多实例的，内存状态无法共享。使用 OSS 存储任务状态：
- 每个任务存储为一个 JSON 文件：`oss://bucket/tasks/{task_id}.json`
- `OSSTaskManager` 提供原子操作（带重试机制）

## 测试部署

### 1. 获取 Webhook URL
在 FC 控制台找到 Webhook 函数的 HTTP 触发器 URL，格式类似：
```
https://<account-id>.<region>.fc.aliyuncs.com/2021-04-06/proxy/feishu-bot-service/feishu-bot-webhook/webhook/feishu
```

### 2. 在飞书开放平台配置回调地址
1. 登录飞书开放平台
2. 进入应用 → 事件订阅 → 请求网址配置
3. 填写 Webhook URL
4. 飞书会发送验证请求，`app.py` 已处理 `challenge` 验证

### 3. 测试
在飞书群中 @ 机器人 + 发送淘宝链接，观察是否正确处理。

## 监控和日志

### 查看函数日志
```bash
# 查看 Webhook 函数日志
aliyun fc GetFunctionLogs \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-webhook \
  --RegionId cn-hangzhou

# 查看 Processor 函数日志
aliyun fc GetFunctionLogs \
  --ServiceName feishu-bot-service \
  --FunctionName feishu-bot-processor \
  --RegionId cn-hangzhou
```

### 配置日志投递到 SLS（可选）
在 FC 控制台配置日志投递，方便长期保存和查询。

## 成本估算

### FC 费用
- 无请求时：0 元
- 有请求时：按调用次数和执行时间计费
- 预估：10000 次调用 ≈ 几元

### OSS 费用
- 存储费用：约 0.12 元/GB/月
- 请求费用：约 0.01 元/万次请求

## 后续优化

1. **使用 Custom Runtime**: 支持更复杂的依赖（如 Playwright + Chromium）
2. **配置自动伸缩**: 根据请求量自动调整实例数
3. **使用 Table Store 替代 OSS**: 更适合频繁读写的任务状态
4. **添加错误处理和重试**: 提高系统稳定性
5. **监控和告警**: 配置关键指标的告警通知

## 故障排查

### 1. Webhook 返回 502
- 检查函数是否启动成功
- 查看函数日志

### 2. Processor 函数没有执行
- 检查 Webhook 函数是否正确异步调用
- 检查 FC 访问凭证是否正确

### 3. 任务状态丢失
- 检查 OSS 配置是否正确
- 检查 `OSSTaskManager` 的错误处理

## 总结

完成以上步骤后，你的飞书机器人就可以在阿里云 FC 上稳定运行了。即使更换设备，只要能访问飞书，就可以使用机器人处理商品评论图片。
