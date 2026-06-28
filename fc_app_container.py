#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书电商评论图片处理机器人 — FC Custom Container 统一入口

功能：
1. 接收飞书 Webhook 事件（URL 验证 + 消息接收）
2. 淘宝链接爬取 → AI 智能裁剪 → 飞书群发送
3. 会话管理（10 分钟超时）
4. 健康检查

运行环境：
- Docker Container (基于 Dockerfile)
- FC Custom Container Runtime
- 监听 0.0.0.0:9000
"""

import sys
import os

# 添加 fc_deploy 到路径（OSS 任务管理器）
sys.path.insert(0, '/app/fc_deploy')

import json
import time
import re
import logging
import hashlib
import tempfile
import threading
from typing import Optional, Dict, Any

from flask import Flask, request, jsonify

# ============================================================
# 日志配置
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# ============================================================
# 配置（从环境变量读取，FC 控制台设置）
# ============================================================
FEISHU_APP_ID = os.getenv('FEISHU_APP_ID', '')
FEISHU_APP_SECRET = os.getenv('FEISHU_APP_SECRET', '')

# 会话超时（秒）
SESSION_TIMEOUT = int(os.getenv('SESSION_TIMEOUT', '600'))

# 飞书事件校验 Token
FEISHU_VERIFICATION_TOKEN = os.getenv('FEISHU_VERIFICATION_TOKEN', '')

# FC Custom Container 端口
PORT = int(os.getenv('FC_SERVER_PORT', '9000'))

# ============================================================
# Flask 应用
# ============================================================
app = Flask(__name__)

# ============================================================
# 会话管理
# ============================================================
user_sessions: Dict[str, float] = {}
user_pending_links: Dict[str, str] = {}

def _update_session(user_id: str):
    user_sessions[user_id] = time.time()

def _is_session_active(user_id: str) -> bool:
    last = user_sessions.get(user_id, 0)
    return (time.time() - last) < SESSION_TIMEOUT

# ============================================================
# 组件初始化（惰性加载，减少冷启动时间）
# ============================================================
_feishu_client = None
_feishu_token_time = 0
_feishu_token_lock = threading.Lock()

def _get_feishu_client():
    """惰性初始化飞书客户端"""
    global _feishu_client, _feishu_token_time
    now = time.time()
    if _feishu_client is not None and (now - _feishu_token_time) < 3600:
        return _feishu_client
    
    with _feishu_token_lock:
        if _feishu_client is not None and (now - _feishu_token_time) < 3600:
            return _feishu_client
        
        from feishu_api import FeishuClient
        _feishu_client = FeishuClient(FEISHU_APP_ID, FEISHU_APP_SECRET)
        _feishu_token_time = now
        return _feishu_client

# ============================================================
# 健康检查
# ============================================================
@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'ok',
        'version': '2026-06-28-container-v1',
        'timestamp': int(time.time()),
        'chromium': _check_chromium()
    })

def _check_chromium() -> bool:
    """检查 Chromium 是否就绪"""
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            browser.close()
            return True
    except Exception:
        return False

# ============================================================
# 飞书 Webhook 入口
# ============================================================
@app.route('/webhook/feishu', methods=['POST'])
def webhook_feishu():
    """
    飞书事件订阅入口
    
    处理两种事件类型：
    1. url_verification — URL 验证（飞书配置 webhook 时触发）
    2. im.message.receive_v1 — 接收群消息
    """
    try:
        body = request.get_json(force=True)
        logger.info(f"收到飞书事件: type={body.get('type', 'unknown')}")
        
        # URL 验证
        if body.get('type') == 'url_verification':
            challenge = body.get('challenge', '')
            logger.info(f"URL 验证 challenge={challenge}")
            return jsonify({'challenge': challenge})
        
        # 事件回调
        if body.get('type') == 'event_callback':
            return _handle_event_callback(body)
        
        return jsonify({'code': 0, 'msg': 'ok'})
        
    except Exception as e:
        logger.error(f"Webhook 处理异常: {e}", exc_info=True)
        return jsonify({'code': -1, 'msg': str(e)}), 500

def _handle_event_callback(body: dict):
    """处理飞书事件回调 — 完整会话管理
    
    会话状态机：
    1. 休眠态：10分钟无交互 → 需 @机器人 唤醒
    2. 活跃态：@机器人后10分钟内 → 可直接发链接
    3. 取消/忽略：任何状态均可
    """
    event = body.get('event', {})
    header = body.get('header', {})
    event_type = header.get('event_type', '')
    
    # 只处理消息接收事件
    if event_type != 'im.message.receive_v1':
        return jsonify({'code': 0, 'msg': f'event_type={event_type} ignored'})
    
    message = event.get('message', {})
    msg_type = message.get('msg_type', '')
    chat_id = message.get('chat_id', '')
    content = message.get('content', '{}')
    
    # 提取发送者
    sender_obj = event.get('sender', {})
    sender_id_obj = sender_obj.get('sender_id', {})
    user_open_id = sender_id_obj.get('open_id', sender_id_obj.get('user_id', 'unknown'))
    
    logger.info(f"收到消息: chat_id={chat_id}, user={user_open_id[:12]}..., type={msg_type}")
    
    if msg_type != 'text':
        return jsonify({'code': 0, 'msg': 'non-text ignored'})
    
    # 解析文本内容
    try:
        content_obj = json.loads(content)
        text = content_obj.get('text', '')
    except:
        content_obj = {}
        text = content
    
    text_stripped = text.strip()
    logger.info(f"消息文本: {text_stripped[:200]}")
    
    # ─── 取消/忽略指令 — 任何时候都生效 ───
    if '取消' in text_stripped or '停止' in text_stripped:
        _handle_cancel(chat_id, user_open_id)
        return jsonify({'code': 0, 'msg': 'cancel'})
    
    if text_stripped in ['忽略', 'ignore']:
        _send_text(chat_id, "👋 已忽略。")
        user_pending_links.pop(user_open_id, None)
        return jsonify({'code': 0, 'msg': 'ignore'})
    
    # ─── 检查是否 @ 了机器人 ───
    is_at_bot = _check_at_bot(text_stripped, content_obj, event)
    was_active = _is_session_active(user_open_id)
    
    if is_at_bot:
        # @ 机器人 → 唤醒 / 续期会话
        _update_session(user_open_id)
        
        link = _extract_link(text_stripped)
        if link:
            # @bot + 链接 → 直接处理
            logger.info(f"@bot + 链接: {link[:80]}")
            _process_link_in_background(chat_id, user_open_id, link)
        else:
            # @bot 无链接 → 提示引导
            if not was_active:
                logger.info(f"唤醒会话: user={user_open_id[:12]}")
                _send_text(chat_id, 
                    "🔔 机器人已唤醒！请发送淘宝商品链接。\n\n"
                    "支持格式：\n"
                    "• https://item.taobao.com/item.htm?id=xxx\n"
                    "• https://e.tb.cn/h.xxx\n"
                    "• 淘宝分享短链\n\n"
                    "⏰ 10分钟无交互将自动休眠，需重新 @机器人 唤醒。")
            else:
                _send_text(chat_id, 
                    "你好！请发送淘宝商品链接，我会帮你抓取评论图片并智能处理。\n\n"
                    "支持格式：\n"
                    "• https://item.taobao.com/item.htm?id=xxx\n"
                    "• https://e.tb.cn/h.xxx\n"
                    "• 淘宝分享短链")
        return jsonify({'code': 0, 'msg': 'mentioned'})
    
    # ─── 未 @ 机器人 ───
    if was_active:
        # 会话活跃 → 检查链接
        link = _extract_link(text_stripped)
        if link:
            logger.info(f"会话活跃+链接: {link[:80]}")
            _update_session(user_open_id)
            _process_link_in_background(chat_id, user_open_id, link)
        # else: 忽略非链接消息（不打扰用户）
    else:
        # 会话超时 → 检查是否是发链接（提醒用户需要@bot）
        link = _extract_link(text_stripped)
        if link:
            logger.info(f"会话超时但收到链接: user={user_open_id[:12]}")
            _send_text(chat_id,
                "⏰ 会话已超时（10分钟无交互），请先 @机器人 唤醒后再发送链接。\n\n"
                "之后 10 分钟内可直接发送链接，无需重复 @机器人。")
        # else: 完全忽略
    
    return jsonify({'code': 0, 'msg': 'ok'})

def _check_at_bot(text: str, content_obj: dict, event: dict) -> bool:
    """检查消息是否 @ 了机器人
    
    飞书 @机器人 的几种形式：
    1. event.message.mentions 中包含 @_user_1 或机器人名称
    2. content 中包含 at 字段
    3. 文本中包含 @机器人 关键词
    """
    # 检查 event 中的 mentions (最可靠)
    message = event.get('message', {})
    mentions = message.get('mentions', [])
    for m in mentions:
        m_key = m.get('key', '')
        m_name = m.get('name', '')
        m_id = m.get('id', {})
        m_open_id = m_id.get('open_id', '') if isinstance(m_id, dict) else ''
        if (m_key == '@_user_1' or
            '机器人' in m_name or
            'bot' in m_name.lower() or
            m_open_id.startswith('cli_')):
            logger.info(f"检测到@机器人: key={m_key}, name={m_name}")
            return True
    
    # 检查 content 中的 at 字段
    if isinstance(content_obj, dict):
        if 'at' in content_obj:
            return True
        # 一些旧版飞书文本中的 @ 标记
        text_attrs = content_obj.get('text_attrs', [])
        if text_attrs:
            return True
    
    # 文本关键词回退
    if '@机器人' in text or '@bot' in text.lower() or '@_user_1' in text:
        return True
    
    return False

def _handle_cancel(chat_id: str, user_id: str):
    """处理取消指令"""
    user_pending_links.pop(user_id, None)
    _send_text(chat_id, "🛑 已收到取消指令。如有进行中的任务将在当前步骤完成后终止。")

def _extract_link(text: str) -> Optional[str]:
    """从文本中提取淘宝/拼多多链接"""
    patterns = [
        r'https?://item\.taobao\.com/item\.htm\?id=\d+[^\s]*',
        r'https?://detail\.tmall\.com/item\.htm\?id=\d+[^\s]*',
        r'https?://e\.tb\.cn/h\.[a-zA-Z0-9]+[^\s]*',
        r'https?://m\.tb\.cn/h\.[a-zA-Z0-9]+[^\s]*',
        r'https?://mobile\.yangkeduo\.com/goods[^\s]*',
        r'https?://yangkeduo\.com/goods[^\s]*',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0).strip()
    return None

def _identify_platform(url: str) -> str:
    """识别电商平台"""
    if 'taobao.com' in url or 'tmall.com' in url or 'tb.cn' in url:
        return 'taobao'
    elif 'yangkeduo.com' in url or 'pinduoduo.com' in url:
        return 'pdd'
    return 'unknown'

# ============================================================
# 后台任务处理
# ============================================================
def _process_link_in_background(chat_id: str, user_id: str, link: str):
    """在后台线程处理链接（避免阻塞 webhook 响应）"""
    
    def _do_process():
        try:
            logger.info(f"开始后台处理: chat_id={chat_id}, link={link[:80]}")
            
            platform = _identify_platform(link)
            _send_text(chat_id, f"🔍 检测到{_platform_name(platform)}链接，开始抓取评论图片...")
            
            # 1. 爬取图片
            image_paths = _crawl_product_images(link, platform)
            if not image_paths:
                _send_text(chat_id, f"❌ 未能从{_platform_name(platform)}获取评论图片，请检查链接是否有效。")
                return
            
            _send_text(chat_id, f"📷 已获取 {len(image_paths)} 张图片，正在 AI 智能处理...")
            
            # 2. AI 处理
            processed = _process_images_with_ai(image_paths, chat_id)
            if not processed:
                _send_text(chat_id, "❌ 图片处理失败。")
                return
            
            # 3. 发送到飞书群
            client = _get_feishu_client()
            success = 0
            for i, img_path in enumerate(processed):
                try:
                    image_key = client.upload_image(img_path)
                    if image_key:
                        result = client.send_image_message(chat_id, image_key)
                        if result:
                            success += 1
                            logger.info(f"发送图片 {i+1}/{len(processed)} 成功")
                    else:
                        logger.error(f"上传图片 {i+1} 失败")
                except Exception as e:
                    logger.error(f"发送图片 {i+1} 异常: {e}")
            
            # 4. 完成通知
            _send_text(chat_id, f"🎉 处理完成！共处理 {len(processed)} 张图片，成功发送 {success} 张。")
            
            # 5. 清理临时文件
            for p in image_paths + processed:
                try:
                    if os.path.exists(p):
                        os.remove(p)
                except:
                    pass
                    
        except Exception as e:
            logger.error(f"后台处理异常: {e}", exc_info=True)
            try:
                _send_text(chat_id, f"❌ 处理失败：{str(e)[:200]}")
            except:
                pass
    
    thread = threading.Thread(target=_do_process, daemon=True)
    thread.start()

def _platform_name(platform: str) -> str:
    return {'taobao': '淘宝', 'pdd': '拼多多'}.get(platform, platform)

# ============================================================
# 图片爬取
# ============================================================
def _crawl_product_images(url: str, platform: str) -> list:
    """
    使用 Playwright + RealTaobaoCrawler 爬取商品图片
    
    Returns:
        图片文件路径列表
    """
    output_dir = tempfile.mkdtemp(prefix='feishu_crawl_')
    
    try:
        if platform == 'taobao':
            from crawlers.comment_crawler import RealTaobaoCrawler
            crawler = RealTaobaoCrawler()
            images = crawler.crawl_taobao(url, output_dir, max_images=5)
        elif platform == 'pdd':
            from crawlers.comment_crawler import RealPDDCrawler
            crawler = RealPDDCrawler()
            images = crawler.crawl_pdd(url, output_dir, max_images=5)
        else:
            logger.warning(f"不支持的平台: {platform}")
            return []
        
        logger.info(f"爬取完成: {len(images)} 张图片 -> {output_dir}")
        return images
        
    except Exception as e:
        logger.error(f"爬取失败: {e}", exc_info=True)
        return []

# ============================================================
# AI 图片处理
# ============================================================
def _process_images_with_ai(image_paths: list, chat_id: str = '') -> list:
    """
    使用 AIImageProcessor 处理图片（智能裁剪 + 高清放大）
    
    Returns:
        处理后的图片路径列表
    """
    from image_processor.processor import AIImageProcessor
    
    output_dir = tempfile.mkdtemp(prefix='feishu_processed_')
    processor = AIImageProcessor()
    processed = []
    
    for i, img_path in enumerate(image_paths):
        try:
            output_path = os.path.join(output_dir, f'processed_{i+1}_{int(time.time())}.jpg')
            result = processor.ai_smart_crop(
                img_path, output_path,
                ratio='4:3',
                target_size=1600
            )
            if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
                processed.append(output_path)
                logger.info(f"AI处理 {i+1}/{len(image_paths)}: {os.path.getsize(output_path)} bytes")
            else:
                logger.warning(f"AI处理 {i+1} 输出为空")
        except Exception as e:
            logger.error(f"AI处理 {i+1} 异常: {e}")
    
    return processed

# ============================================================
# 飞书消息发送
# ============================================================
def _send_text(chat_id: str, text: str):
    """发送文本消息到飞书群"""
    try:
        client = _get_feishu_client()
        client.send_text_message(chat_id, text)
    except Exception as e:
        logger.error(f"发送消息失败: {e}")

# ============================================================
# 启动
# ============================================================
if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("飞书电商评论图片处理机器人 v1.0 (FC Container)")
    logger.info(f"监听端口: {PORT}")
    logger.info(f"会话超时: {SESSION_TIMEOUT}s")
    logger.info("=" * 60)
    
    # 检查关键配置
    if not FEISHU_APP_ID or not FEISHU_APP_SECRET:
        logger.warning("⚠️  飞书 APP_ID/APP_SECRET 未配置，请在环境变量中设置")
    else:
        logger.info(f"✅ 飞书 APP_ID: {FEISHU_APP_ID[:10]}...")
    
    # 启动 Flask（FC Custom Container 模式）
    app.run(
        host='0.0.0.0',
        port=PORT,
        debug=False,
        threaded=True,
    )
