#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书电商评论图片处理机器人 - 主应用
FC 部署版本：仅支持淘宝，取消命令无需 @
"""
import os
import sys
import time
import json
import threading
import re
import tempfile  # 跨平台临时目录
from typing import Optional, Dict, Any

# 导入核心模块
from task_manager import TaskManager
from crawlers.comment_crawler import RealTaobaoCrawler
from image_processor.processor import AIImageProcessor
from feishu_api import FeishuClient

# 加载环境变量
def load_env():
    env_file = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    key, value = line.split('=', 1)
                    os.environ[key.strip()] = value.strip()

load_env()

# 初始化核心组件
task_manager = TaskManager()

# 从环境变量读取配置（无默认值，防止密钥泄露）
_app_id = os.getenv('FEISHU_APP_ID')
_app_secret = os.getenv('FEISHU_APP_SECRET')
if not _app_id or not _app_secret:
    print("❌ 缺少飞书配置！请设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
    print("   方法1: 创建 .env 文件（参考 .env.example）")
    print("   方法2: export FEISHU_APP_ID=xxx && export FEISHU_APP_SECRET=xxx")
    sys.exit(1)

feishu_client = FeishuClient(_app_id, _app_secret)

# 取消检查器
def check_cancel(task_id: int) -> bool:
    return task_manager.check_cancel(task_id)

# ========== 会话管理（10分钟休眠机制）==========
# 存储用户/群的会话状态：{user_id: last_active_timestamp}
user_sessions = {}
SESSION_TIMEOUT = 10 * 60  # 10分钟（秒）

def _update_session(user_id: str):
    """更新用户会话活跃时间"""
    user_sessions[user_id] = time.time()
    print(f"  🔄 会话已更新: user={user_id}, expires_at={time.strftime('%H:%M:%S', time.localtime(user_sessions[user_id] + SESSION_TIMEOUT))}")

def _is_session_active(user_id: str) -> bool:
    """检查用户会话是否仍活跃（10分钟内有过交互）"""
    last_active = user_sessions.get(user_id, 0)
    if last_active == 0:
        return False
    return (time.time() - last_active) < SESSION_TIMEOUT

# 保存真实的 chat_id
_CHAT_ID_FILE = os.path.join(tempfile.gettempdir(), 'feishu_bot_chat_id.txt')

def _save_real_chat_id(chat_id: str):
    try:
        with open(_CHAT_ID_FILE, 'w') as f:
            f.write(chat_id)
        print(f"  💾 已记录真实chat_id: {chat_id}")
    except Exception as e:
        print(f"  ⚠️  保存chat_id失败: {e}")

def _get_real_chat_id() -> Optional[str]:
    try:
        if os.path.exists(_CHAT_ID_FILE):
            with open(_CHAT_ID_FILE, 'r') as f:
                return f.read().strip()
    except:
        pass
    return None

# 创建Flask应用
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/')
def index():
    return jsonify({
        "name": "飞书电商评论图片处理机器人",
        "version": "2.0.0",
        "status": "running",
        "support": "仅支持淘宝"
    })

@app.route('/health')
def health():
    return jsonify({"status": "ok", "timestamp": time.time()})

@app.route('/webhook/feishu', methods=['POST'])
def feishu_webhook():
    try:
        data = request.get_json(force=True)
        if 'challenge' in data:
            challenge = data['challenge']
            print(f"✅ URL验证请求: {challenge}")
            return {"challenge": challenge}
        event_type = data.get('header', {}).get('event_type')
        if event_type == 'im.message.receive_v1':
            handle_message_receive(data)
        return {"code": 0}
    except Exception as e:
        print(f"❌ Webhook错误: {e}")
        import traceback
        traceback.print_exc()
        return {"code": -1, "msg": str(e)}

def handle_message_receive(data: Dict):
    try:
        event = data.get('event', {})
        message = event.get('message', {})
        chat_id = message.get('chat_id')
        
        # 正确提取发送者 open_id（从 event.sender，不是 message.sender）
        sender = event.get('sender', {})
        sender_id_obj = sender.get('sender_id', {})
        if isinstance(sender_id_obj, dict):
            user_open_id = sender_id_obj.get('open_id', '')
        else:
            user_open_id = str(sender_id_obj) if sender_id_obj else ''
        
        if not user_open_id:
            print(f"  ⚠️  无法提取用户 open_id，忽略消息")
            return

        print(f"\n{'='*60}")
        print(f"  📨 收到消息: chat_id={chat_id}, sender={user_open_id}")
        print(f"  📦 完整数据: {json.dumps(data, ensure_ascii=False)[:500]}")

        if chat_id:
            _save_real_chat_id(chat_id)

        # 检查消息类型（飞书使用 msg_type）
        msg_type = message.get('msg_type', message.get('message_type', ''))
        if msg_type == 'text':
            content_str = message.get('content', '{}')
            content = json.loads(content_str)
            text = content.get('text', '')
        else:
            print(f"  非文本消息类型: {msg_type}，忽略")
            return

        print(f"  📝 消息文本: [{text[:200]}]")

        # ✅ 优先检查取消命令（无需@机器人）
        if '取消' in text or 'cancel' in text.lower():
            handle_cancel_command(user_open_id, chat_id)
            _update_session(user_open_id)  # 取消命令也更新会话
            return

        # 忽略指令
        if text.strip() in ['忽略', 'ignore']:
            feishu_client.send_text_message(chat_id, "👋 已忽略。")
            return

        # 检查是否@机器人
        mentions = message.get('mentions', [])
        bot_mentioned = False

        for mention in mentions:
            m_key = mention.get('key', '')
            m_name = mention.get('name', '')
            m_id = mention.get('id', {})
            print(f"    👤 mention: key={m_key}, name={m_name}")
            m_open_id = m_id.get('open_id', '')
            if (m_key == '@_user_1' or
                '机器人' in m_name or
                m_open_id.startswith('cli_') or
                'bot' in m_name.lower()):
                bot_mentioned = True
                print(f"    ✅ 检测到@机器人: {m_name}")
                break

        if not bot_mentioned:
            bot_mention_markers = ['@_user_1', '@淘宝拼多多评论区机器人', '@机器人', '@淘宝']
            for marker in bot_mention_markers:
                if marker in text:
                    bot_mentioned = True
                    print(f"    ✅ 文本中检测到机器人标记: {marker}")
                    break

        # ─── 会话超时检查 ───
        was_active = _is_session_active(user_open_id)
        
        if bot_mentioned:
            # @机器人 → 唤醒 / 续期会话
            _update_session(user_open_id)
            if not was_active:
                print(f"  🔔 机器人被唤醒: user={user_open_id}")
            else:
                print(f"  ✅ 会话已续期: user={user_open_id}")
        else:
            # 未 @机器人
            if not was_active:
                # 会话超时 → 检查是否有链接
                has_link = bool(re.search(r'https?://', text))
                if has_link:
                    print(f"  ⏰ 会话已超时但收到链接: user={user_open_id}")
                    feishu_client.send_text_message(chat_id,
                        "⏰ 会话已超时（10分钟无交互），请先 @机器人 唤醒后再发送链接。\n\n"
                        "之后 10 分钟内可直接发送链接，无需重复 @机器人。")
                return
            else:
                print(f"  ✅ 会话活跃中: user={user_open_id}")
                # 会话活跃，允许处理（无需@）
                has_link = bool(re.search(r'https?://', text))
                if not has_link:
                    print(f"  ⚠️  会话活跃但无链接，忽略")
                    return

        product_url = extract_product_url(text)
        if not product_url:
            print(f"  ❌ 未找到商品链接")
            feishu_client.send_text_message(chat_id, "❌ 未找到有效的淘宝商品链接，请检查后重试。")
            return

        platform = identify_platform(product_url)
        if not platform:
            print(f"  ❌ 不支持的平台")
            feishu_client.send_text_message(chat_id, "❌ 暂不支持该平台，目前仅支持淘宝。")
            return

        if platform == 'pdd':
            print(f"  ⚠️  PDD 链接暂不支持")
            feishu_client.send_text_message(chat_id, "⚠️ 拼多多链接暂不支持，请使用淘宝链接。")
            return

        task_id = task_manager.create_task(user_open_id, chat_id, platform, product_url)
        
        # 更新会话（确保任务创建后会话保持活跃）
        _update_session(user_open_id)
        print(f"  ✅ 任务 #{task_id} 已创建，会话已更新")

        feishu_client.send_text_message(
            chat_id,
            f"✅ 任务 #{task_id} 已开始处理！\n平台: {platform}\n预计处理时间: 1-3分钟\n发送【取消】可中断任务（无需@机器人）"
        )

        thread = threading.Thread(target=process_task, args=(task_id,))
        thread.start()

        print(f"✅ 任务 #{task_id} 已创建并开始处理")

    except Exception as e:
        print(f"❌ 处理消息失败: {e}")

def extract_product_url(text: str) -> Optional[str]:
    """从消息中提取商品链接（仅淘宝）"""
    import re

    taobao_patterns = [
        r'https?://item\.taobao\.com/item\.htm\?id=\d+',
        r'https?://detail\.tmall\.com/item\.htm\?id=\d+',
        r'https?://e\.tb\.cn/h\.[a-zA-Z0-9]+',
        r'https?://m\.tb\.cn/h\.[a-zA-Z0-9]+',
        r'https?://taobao\.com/[^\s]+',
    ]

    for pattern in taobao_patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0)

    return None

def identify_platform(url: str) -> Optional[str]:
    """识别电商平台（仅淘宝）"""
    if 'taobao.com' in url or 'tmall.com' in url or 'tb.cn' in url:
        return 'taobao'
    elif 'yangkeduo.com' in url or 'pinduoduo.com' in url:
        return 'pdd'
    else:
        return None

def handle_cancel_command(user_id: str, chat_id: str):
    task_id = task_manager.get_user_current_task(user_id)

    if not task_id:
        print(f"  ❌ 用户无进行中的任务")
        feishu_client.send_text_message(chat_id, "❌ 当前没有进行中的任务。")
        return

    result = task_manager.request_cancel(task_id)

    if result:
        print(f"  🛑 任务 #{task_id} 取消请求已发送")
        feishu_client.send_text_message(chat_id, f"🛑 任务 #{task_id} 正在取消...")
    else:
        print(f"  ❌ 任务 #{task_id} 无法取消")
        feishu_client.send_text_message(chat_id, f"❌ 任务 #{task_id} 无法取消，可能已完成。")

def process_task(task_id: int):
    try:
        task = task_manager.get_task(task_id)
        if not task:
            print(f"❌ 任务 #{task_id} 不存在")
            return

        chat_id = task['chat_id']
        platform = task['platform']
        product_url = task['product_url']

        task_manager.update_task_status(task_id, 'running')

        print(f"\n  🔍 任务 #{task_id}: 开始爬取评论图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在爬取评论图片...")

        temp_dir = os.path.join(tempfile.gettempdir(), f"feishu_bot/{task_id}")
        images_dir = os.path.join(temp_dir, 'images')

        if platform == 'taobao':
            crawler = RealTaobaoCrawler(cancel_checker=lambda: check_cancel(task_id))
            image_paths = crawler.crawl_taobao(product_url, images_dir, max_images=5,
                                               chat_id=chat_id, feishu_client=feishu_client)
        else:
            raise Exception(f"不支持的平台: {platform}")

        if not image_paths:
            raise Exception("未获取到评论图片")

        if check_cancel(task_id):
            print(f"  🛑 任务 #{task_id} 已取消")
            return

        task_manager.update_task_status(task_id, 'running', total_images=len(image_paths))
        print(f"  ✅ 任务 #{task_id}: 爬取完成，获得 {len(image_paths)} 张图片")

        print(f"\n  🖼️  任务 #{task_id}: 开始处理图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在处理图片...")

        processor = AIImageProcessor(cancel_checker=lambda: check_cancel(task_id))
        processed_dir = os.path.join(temp_dir, 'processed')

        processed_images = processor.process_images(
            image_paths,
            processed_dir,
            crop_ratio='4:3',
            upscale_factor=2
        )

        if check_cancel(task_id):
            print(f"  🛑 任务 #{task_id} 已取消")
            return

        print(f"  ✅ 任务 #{task_id}: 处理完成，获得 {len(processed_images)} 张图片")

        for img in processed_images:
            task_manager.add_image(task_id, img)

        print(f"\n  📤 任务 #{task_id}: 开始上传并发送图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在上传图片...")

        success_count = 0
        for i, img_path in enumerate(processed_images):
            if check_cancel(task_id):
                print(f"  🛑 任务 #{task_id} 已取消")
                return

            image_key = feishu_client.upload_image(img_path)

            if image_key:
                result = feishu_client.send_image_message(chat_id, image_key)
                if result:
                    success_count += 1
                    print(f"     ✅ 发送图片 {i+1}/{len(processed_images)}")

            task_manager.update_task_status(task_id, 'running', processed_images=i+1)

        print(f"\n  ✅ 任务 #{task_id}: 全部完成！")
        task_manager.update_task_status(task_id, 'completed', success_images=success_count)

        feishu_client.send_text_message(
            chat_id,
            f"🎉 任务 #{task_id} 处理完成！\n共处理 {len(processed_images)} 张图片，成功发送 {success_count} 张。"
        )

    except Exception as e:
        print(f"❌ 任务 #{task_id} 处理失败: {e}")
        task_manager.update_task_status(task_id, 'failed', error_message=str(e))

        task = task_manager.get_task(task_id)
        if task:
            feishu_client.send_text_message(
                task['chat_id'],
                f"❌ 任务 #{task_id} 处理失败：{str(e)[:100]}"
            )

@app.route('/task/<int:task_id>')
def get_task(task_id: int):
    task = task_manager.get_task(task_id)
    if not task:
        return jsonify({"code": -1, "msg": "任务不存在"}), 404
    return jsonify({"code": 0, "data": task})

@app.route('/tasks')
def list_tasks():
    tasks = task_manager.list_tasks()
    return jsonify({"code": 0, "data": tasks, "count": len(tasks)})

@app.route('/simulate/message', methods=['POST'])
def simulate_message():
    data = request.json or {}
    text = data.get('text', '')
    if not text:
        try:
            content = data.get('content', '{}')
            if isinstance(content, str):
                content = json.loads(content)
            text = content.get('text', '')
        except:
            pass

    mock_event = {
        "header": {"event_type": "im.message.receive_v1"},
        "event": {
            "sender": {
                "sender_id": {"open_id": data.get('user_id', 'ou_test')}
            },
            "message": {
                "msg_type": "text",
                "content": json.dumps({"text": text}),
                "chat_id": data.get('chat_id', 'oc_test'),
                "mentions": [{"key": "@_user_1", "name": "机器人"}]
            }
        }
    }

    handle_message_receive(mock_event)
    return jsonify({"code": 0, "msg": "模拟消息已处理", "text_preview": text[:50]})

@app.route('/simulate/cancel', methods=['POST'])
def simulate_cancel():
    data = request.json
    mock_event = {
        "header": {"event_type": "im.message.receive_v1"},
        "event": {
            "sender": {
                "sender_id": {"open_id": data.get('user_id', 'ou_test')}
            },
            "message": {
                "msg_type": "text",
                "content": json.dumps({"text": "取消"}),
                "chat_id": data.get('chat_id', 'oc_test'),
            }
        }
    }
    handle_message_receive(mock_event)
    return jsonify({"code": 0, "msg": "模拟取消指令已处理"})

@app.route('/e2e/test', methods=['POST'])
def e2e_test():
    data = request.json or {}
    chat_id = data.get('chat_id') or _get_real_chat_id()

    if not chat_id:
        return jsonify({
            "code": -1,
            "msg": "没有可用的chat_id。请先在飞书群中@机器人，或者提供chat_id参数"
        }), 400

    test_url = data.get('url', 'https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui')

    print(f"\n{'='*80}")
    print(f"  🚀 开始真实飞书群E2E测试")
    print(f"  群ID: {chat_id}")
    print(f"  链接: {test_url}")
    print(f"{'='*80}\n")

    mock_event = {
        "header": {"event_type": "im.message.receive_v1"},
        "event": {
            "sender": {
                "sender_id": {"open_id": data.get('user_id', 'ou_e2e_test')}
            },
            "message": {
                "msg_type": "text",
                "content": json.dumps({"text": f"@_user_1 {test_url}"}),
                "chat_id": chat_id,
                "mentions": [{"key": "@_user_1", "name": "机器人"}]
            }
        }
    }

    thread = threading.Thread(target=handle_message_receive, args=(mock_event,))
    thread.start()

    return jsonify({
        "code": 0,
        "msg": f"E2E测试已启动！正在向群 {chat_id} 发送消息...",
        "chat_id": chat_id,
        "url": test_url
    })

@app.route('/e2e/chat_id')
def get_chat_id():
    chat_id = _get_real_chat_id()
    return jsonify({
        "code": 0,
        "chat_id": chat_id,
        "has_chat_id": bool(chat_id)
    })

@app.route('/api/test_send', methods=['POST'])
def api_test_send():
    data = request.json or {}
    chat_id = data.get('chat_id')
    text = data.get('text', '🧪 这是一条E2E测试消息 - 飞书机器人API验证成功！')

    if not chat_id:
        return jsonify({
            "code": -1,
            "msg": "缺少chat_id参数。请提供要发送的群ID"
        }), 400

    print(f"\n  🚀 直接API测试: 向 {chat_id} 发送消息")

    text_ok = feishu_client.send_text_message(chat_id, f"✅ 文本消息测试成功\n\n{text}")

    image_ok = False
    if data.get('test_image'):
        # 尝试从用户提供的路径加载测试图片
        test_img = data.get('test_image_path', '')
        if test_img and os.path.exists(test_img):
            image_key = feishu_client.upload_image(test_img)
            if image_key:
                image_ok = feishu_client.send_image_message(chat_id, image_key)

    return jsonify({
        "code": 0,
        "msg": "API测试完成",
        "text_sent": text_ok,
        "image_sent": image_ok,
        "chat_id": chat_id
    })

if __name__ == '__main__':
    print("=" * 80)
    print("  飞书电商评论图片处理机器人 - 启动中...")
    print("=" * 80)

    print("\n🔍 测试飞书API连接...")
    token = feishu_client.get_access_token()
    if token:
        print("✅ 飞书API连接成功")
    else:
        print("❌ 飞书API连接失败，请检查配置")

    port = int(os.getenv('FLASK_PORT', 8080))
    debug = False

    print(f"\n🚀 启动Flask服务: http://0.0.0.0:{port}")
    print("=" * 80)

    app.run(host='0.0.0.0', port=port, debug=debug, threaded=True)
