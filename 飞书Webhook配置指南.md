# 飞书机器人Webhook配置指南

## 公网访问URL

**Webhook地址：**
```
https://619da4dccc08b4.lhr.life/webhook/feishu
```

> ⚠️ 注意：localhost.run的免费域名是临时的，重启隧道后会变化。生产环境建议使用：
> - ngrok（注册账号可获取固定域名）
> - 云服务器（固定公网IP）

---

## 飞书开放平台配置步骤

### 1. 进入应用管理

访问：https://open.feishu.cn/app

找到应用：**cli_aab41bffbd389bc0**

---

### 2. 配置事件订阅 - 请求网址

在左侧菜单：**事件订阅** → **请求网址**

1. 在 **"请求网址URL"** 输入框粘贴：
   ```
   https://619da4dccc08b4.lhr.life/webhook/feishu
   ```

2. 点击 **"添加"** 按钮

3. **验证成功提示**：
   - 如果显示 ✅ **"验证通过"**，说明配置成功
   - 如果失败，检查：
     - Flask应用是否正在运行
     - localhost.run隧道是否正常（`cat /tmp/localhost_run.log`）
     - 防火墙是否阻止

---

### 3. 添加订阅事件

在 **"事件"** 标签页，添加以下事件：

| 事件 | 说明 |
|------|------|
| `im.message.receive_v1` | 接收消息（必须） |

**操作：**
1. 点击 **"添加事件"**
2. 搜索并勾选 `im.message.receive_v1`
3. 保存

---

### 4. 发布版本

配置完成后：

1. 点击页面右上角 **"创建版本"**
2. 填写版本说明（如：v1.0 - 初始版本）
3. 提交审核
4. 审核通过后，点击 **"启用"**

---

## 本地服务启动

### 方式1：使用启动脚本（推荐）

```bash
cd /Users/hotkid/WorkBuddy/2026-06-26-23-20-37/feishu_bot_v2
chmod +x run.sh
./run.sh
```

### 方式2：手动启动

```bash
cd /Users/hotkid/WorkBuddy/2026-06-26-23-20-37/feishu_bot_v2
/Library/Frameworks/Python.framework/Versions/3.11/bin/python3 app.py
```

### 方式3：启动公网隧道（必需）

在另一个终端窗口运行：

```bash
ssh -o StrictHostKeyChecking=no -R 80:localhost:8080 localhost.run
```

输出示例：
```
https://xxxx.lhr.life tunneled with tls termination
```

**复制这个URL，替换Webhook配置中的域名！**

---

## 测试验证

### 1. 健康检查

```bash
curl http://localhost:8080/health
```

预期响应：
```json
{"status": "ok", "timestamp": 1782...}
```

### 2. Webhook验证测试

```bash
curl -X POST http://localhost:8080/webhook/feishu \
  -H "Content-Type: application/json" \
  -d '{"challenge":"test123"}'
```

预期响应：
```json
{"challenge": "test123"}
```

### 3. 模拟消息测试

```bash
curl -X POST http://localhost:8080/simulate/message \
  -H "Content-Type: application/json" \
  -d '{"text":"@机器人 https://item.taobao.com/item.htm?id=123456"}'
```

---

## 常见问题

### Q1: Webhook验证失败

**排查步骤：**
1. 检查Flask是否运行：`curl http://localhost:8080/health`
2. 检查隧道是否连通：`cat /tmp/localhost_run.log`
3. 查看Flask日志：`tail -f /tmp/flask.log`

### Q2: 隧道域名变化

localhost.run免费版每次重启都会更换域名。解决：
- 方案1：每次重启后更新飞书Webhook配置
- 方案2：注册localhost.run账号获取固定域名
- 方案3：使用ngrok（有免费套餐）
- 方案4：部署到云服务器

### Q3: 机器人收不到消息

**检查：**
1. 事件订阅是否启用
2. 应用版本是否已发布并启用
3. 机器人是否在群聊中被@提及
4. 查看Flask日志确认是否收到Webhook请求

---

## 项目文件结构

```
feishu_bot_v2/
├── app.py                    # 主应用（已启用真实图片处理）
├── feishu_api.py            # 飞书API客户端
├── task_manager.py          # 任务管理
├── crawlers/
│   └── comment_crawler.py  # 爬虫（当前为模拟版）
├── image_processor/
│   └── processor.py        # 图片处理（真实Pillow处理）
├── run.sh                  # 启动脚本
├── .env                    # 环境变量配置
└── README.md               # 项目说明
```

---

## 功能特性

✅ **已实现：**
- 飞书Webhook接收与验证
- 淘宝/拼多多链接识别
- 模拟评论图片爬取
- 真实图片裁剪（Pillow）
- 真实图片放大（2x, Lanczos算法）
- 任务取消功能
- 飞书消息发送

⚠️ **待完善（可选）：**
- 真实淘宝/拼多多爬虫（反爬虫难度高）
- AI图片筛选（需要接入视觉AI）
- 批量任务队列优化
- 数据库持久化（当前为内存存储）

---

## 联系方式

- App ID: `cli_aab41bffbd389bc0`
- App Secret: `[已移除 - 请从环境变量获取]`
- 开放平台：https://open.feishu.cn/app
