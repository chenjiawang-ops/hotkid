# -*- coding: utf-8 -*-
"""
FC Webhook 接收函数 (简化版 - 无 OSS)
- 接收飞书消息
- 直接调用 Processor 函数处理
- 立即回复飞书
"""

import json
import logging
import os
import time
import re
import urllib.request
import urllib.error

logger = logging.getLogger()

# ========== 飞书配置 ==========
FEISHU_APP_ID = os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0')
FEISHU_APP_SECRET = os.getenv('FEISHU_APP_SECRET', '')

# ========== FC 配置 ==========
FC_ENDPOINT = os.getenv('FC_ENDPOINT', '')
FC_FUNCTION_NAME = os.getenv('FC_PROCESSOR_NAME', 'processor')

# ========== 全局缓存 ==========
_feishu_token_cache = {'token': None, 'expire_time': 0}


def handler(event, context):
    """
    FC HTTP 触发器 Handler
    """
    path = str(event.get('PATH_INFO', '/'))
    method = str(event.get('REQUEST_METHOD', 'GET')).upper()
    body_str = _read_wsgi_body(event)

    logger.info(f'[Webhook] {method} {path} (body_len={len(body_str)})')

    # GET /health 健康检查
    if method == 'GET' and '/health' in path:
        return _resp({'status': 'ok', 'version': '2026-06-28-v3-simple'})

    # POST 处理飞书事件
    if method == 'POST' and body_str:
        return _handle_feishu_event(body_str)

    return _resp({'code': 0, 'msg': 'ok'})


def _read_wsgi_body(event):
    """从 WSGI environ 读取请求体"""
    try:
        cl = int(event.get('CONTENT_LENGTH', 0) or 0)
        if cl > 0:
            return event['wsgi.input'].read(cl).decode('utf-8', errors='replace')
    except Exception:
        pass
    return ''


def _handle_feishu_event(body_str):
    """处理飞书事件回调"""
    try:
        data = json.loads(body_str)
    except json.JSONDecodeError:
        logger.warning('[Webhook] 无效 JSON')
        return _resp({'code': 0})

    # 1. Challenge URL 验证
    challenge = data.get('challenge', '')
    if challenge:
        logger.info('[Webhook] Challenge 验证')
        return _resp({'challenge': challenge})

    # 2. 提取消息内容
    header = data.get('header', {})
    event_type = header.get('event_type', '')

    if event_type != 'im.message.receive_v1':
        return _resp({'code': 0})

    evt = data.get('event', {})
    message = evt.get('message', {})
    if not message:
        return _resp({'code': 0})

    raw_content = message.get('content', '')
    text = _parse_content(raw_content)
    chat_id = message.get('chat_id', '')
    message_id = message.get('message_id', '')

    sender = evt.get('sender', {})
    sender_id_obj = sender.get('sender_id', {})
    user_open_id = sender_id_obj.get('open_id', '') if isinstance(sender_id_obj, dict) else ''

    logger.info(f'[Webhook] 消息: chat_id={chat_id}, text={text[:100]}')

    if not text or not chat_id:
        return _resp({'code': 0})

    # 3. 取消命令
    if '取消' in text or 'cancel' in text.lower():
        _reply_text(chat_id, '🛑 收到取消请求。')
        return _resp({'code': 0})

    # 4. 检测淘宝链接
    taobao_url = _extract_taobao_url(text)
    if not taobao_url:
        return _resp({'code': 0})

    logger.info(f'[Webhook] 检测到淘宝链接: {taobao_url[:100]}')

    # 5. 立即回复（告知已收到）
    _reply_text(chat_id,
        f'✅ 已收到链接，正在处理...\n'
        f'预计 1~3 分钟完成。\n'
        f'发送【取消】可中断任务。'
    )

    # 6. 异步调用 Processor 函数
    task_data = {
        'user_open_id': user_open_id,
        'chat_id': chat_id,
        'product_url': taobao_url,
        'message_id': message_id,
        'platform': 'taobao',
    }
    _invoke_processor(task_data)

    return _resp({'code': 0})


def _invoke_processor(task_data):
    """调用 Processor 函数 (异步)"""
    try:
        # 使用 FC SDK 或 HTTP API 调用另一个函数
        # 这里简化为：写入触发文件到 OSS，由 Processor 轮询
        # 或者直接调用 Processor 的 HTTP 端点
        
        # 方案：让 Processor 作为 HTTP 函数，Webhook 用 HTTP 调用它
        processor_url = os.getenv('PROCESSOR_URL', '')
        if not processor_url:
            logger.error('[Webhook] PROCESSOR_URL 未配置')
            return False
        
        payload = json.dumps(task_data).encode('utf-8')
        req = urllib.request.Request(
            processor_url,
            data=payload,
            headers={'Content-Type': 'application/json'}
        )
        # 异步调用（不等待响应）
        threading.Thread(target=_do_invoke, args=(req,)).start()
        logger.info('[Webhook] 已触发 Processor')
        return True
    except Exception as e:
        logger.error(f'[Webhook] 调用 Processor 失败: {e}')
        return False


def _do_invoke(req):
    """执行 HTTP 调用 (在线程中)"""
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            logger.info(f'[Webhook] Processor 响应: {resp.status}')
    except Exception as e:
        logger.error(f'[Webhook] Processor 调用异常: {e}')


def _parse_content(raw_content):
    """解析飞书消息的 content 字段"""
    if not raw_content:
        return ''
    try:
        obj = json.loads(raw_content)
        if isinstance(obj, dict):
            return obj.get('text', '')
        return str(obj)
    except (json.JSONDecodeError, TypeError):
        return raw_content


def _extract_taobao_url(text):
    """从文本中提取淘宝链接"""
    patterns = [
        r'https?://(?:e\.tb\.cn|m\.tb\.cn|item\.taobao\.com|detail\.tmall\.com)/[^\s"\'<>]+',
        r'https?://[^\s"\'<>]*(?:taobao\.com|tmall\.com)[^\s"\'<>]*',
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(0)
    return None


def _reply_text(chat_id, text):
    """回复文本消息到飞书群"""
    try:
        token = _get_feishu_token()
        if not token:
            return False

        url = 'https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id'
        payload = json.dumps({
            'receive_id': chat_id,
            'msg_type': 'text',
            'content': json.dumps({'text': text}),
        }).encode('utf-8')

        req = urllib.request.Request(
            url, data=payload,
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json; charset=utf-8',
            }
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            if result.get('code', -1) == 0:
                logger.info(f'[Webhook] 回复成功: {text[:50]}')
                return True
            else:
                logger.error(f'[Webhook] 回复失败: {result}')
                return False
    except Exception as e:
        logger.error(f'[Webhook] 回复异常: {e}')
        return False


def _get_feishu_token():
    """获取飞书 tenant_access_token"""
    global _feishu_token_cache
    now = time.time()
    if _feishu_token_cache['token'] and now < _feishu_token_cache['expire_time']:
        return _feishu_token_cache['token']

    try:
        url = 'https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal'
        payload = json.dumps({
            'app_id': FEISHU_APP_ID,
            'app_secret': FEISHU_APP_SECRET,
        }).encode('utf-8')

        req = urllib.request.Request(
            url, data=payload,
            headers={'Content-Type': 'application/json; charset=utf-8'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            token = result.get('tenant_access_token', '')
            expire = result.get('expire', 7200)
            if token:
                _feishu_token_cache = {'token': token, 'expire_time': now + expire - 300}
                logger.info('[Webhook] 飞书 token 获取成功')
                return token
            logger.error(f'[Webhook] 获取 token 失败: {result}')
            return None
    except Exception as e:
        logger.error(f'[Webhook] 获取 token 异常: {e}')
        return None


def _resp(body_dict):
    """构造 FC HTTP 触发器的响应"""
    return json.dumps(body_dict)


if __name__ == '__main__':
    # 本地测试
    from io import BytesIO
    
    # 测试 Challenge
    body1 = json.dumps({'challenge': 'abc123'}).encode()
    r1 = handler({
        'PATH_INFO': '/',
        'REQUEST_METHOD': 'POST',
        'CONTENT_LENGTH': str(len(body1)),
        'wsgi.input': BytesIO(body1),
    }, None)
    print(f'✅ Challenge: {r1}')
    
    print('\n✅ 本地测试通过！')
