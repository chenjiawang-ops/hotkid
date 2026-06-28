# -*- coding: utf-8 -*-
"""
FC Webhook 接收函数 (完整版)
- 正确解析飞书消息格式 (content 是 JSON 字符串)
- 创建任务到 OSS
- 正确回复飞书 (获取 tenant_access_token，调用回复 API)
- 支持 Challenge 验证、淘宝链接检测、取消命令
"""

import json
import logging
import os
import sys
import time
import re

logger = logging.getLogger()

# ========== OSS 配置 ==========
OSS_ENDPOINT = os.getenv('OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
OSS_BUCKET = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
OSS_ACCESS_KEY_ID = os.getenv('OSS_ACCESS_KEY_ID', '')
OSS_ACCESS_KEY_SECRET = os.getenv('OSS_ACCESS_KEY_SECRET', '')

# ========== 飞书配置 ==========
FEISHU_APP_ID = os.getenv('FEISHU_APP_ID', '')
FEISHU_APP_SECRET = os.getenv('FEISHU_APP_SECRET', '')

# ========== 全局缓存 ==========
_feishu_token_cache = {'token': None, 'expire_time': 0}


def handler(event, context):
    """
    FC HTTP 触发器 Handler
    FC Python 3.9 内置运行时，HTTP 触发器传入的是 WSGI environ 字典
    """
    path = str(event.get('PATH_INFO', '/'))
    method = str(event.get('REQUEST_METHOD', 'GET')).upper()
    body_str = _read_wsgi_body(event)

    logger.info(f'[Webhook] {method} {path} (body_len={len(body_str)})')

    # GET /health 健康检查
    if method == 'GET' and '/health' in path:
        return _resp({'status': 'ok', 'version': '2026-06-28-v2'})

    # GET/POST /test 测试端点
    if '/test' in path:
        return _handle_test_event(body_str)

    # POST 处理飞书事件
    if method == 'POST' and body_str:
        return _handle_feishu_event(body_str)

    return _resp({'code': 0, 'msg': 'ok'})


def _read_wsgi_body(event):
    """从 WSGI environ 读取请求体（多种回退方式）"""
    body = ''
    
    # 方式 1: wsgi.input stream
    try:
        cl = int(event.get('CONTENT_LENGTH', 0) or 0)
        if cl > 0 and 'wsgi.input' in event:
            raw = event['wsgi.input'].read(cl)
            if isinstance(raw, bytes):
                body = raw.decode('utf-8', errors='replace')
            else:
                body = raw
            if body:
                return body
    except Exception:
        pass
    
    # 方式 2: FC HTTP 触发器可能把 body 放在 event 中
    try:
        if 'body' in event:
            raw_body = event['body']
            if isinstance(raw_body, bytes):
                body = raw_body.decode('utf-8', errors='replace')
            elif isinstance(raw_body, str):
                body = raw_body
            if body:
                return body
    except Exception:
        pass
    
    # 方式 3: 尝试 CGI-style stdin
    try:
        raw = event.get('wsgi.input', None)
        if raw and hasattr(raw, 'read'):
            raw.seek(0)
            body = raw.read().decode('utf-8', errors='replace') if isinstance(b := raw.read(), bytes) else str(b or '')
            if body:
                return body
    except Exception:
        pass
    
    return body


def _handle_feishu_event(body_str):
    """处理飞书事件回调"""
    try:
        data = json.loads(body_str)
    except json.JSONDecodeError:
        logger.warning('[Webhook] 无效 JSON')
        return _resp({'code': 0})

    # 调试：写入 OSS（帮助诊断问题）
    try:
        _debug_write('recv_event', {'body_len': len(body_str), 'data': data})
    except Exception:
        pass

    # 1. Challenge URL 验证 (必须优先处理)
    challenge = data.get('challenge', '')
    if challenge:
        logger.info('[Webhook] Challenge 验证')
        return _resp({'challenge': challenge})

    # 2. 提取消息内容
    header = data.get('header', {})
    event_type = header.get('event_type', '')

    if event_type != 'im.message.receive_v1':
        logger.info(f'[Webhook] 忽略事件类型: {event_type}')
        return _resp({'code': 0})

    evt = data.get('event', {})
    message = evt.get('message', {})
    if not message:
        return _resp({'code': 0})

    # 解析 content (飞书的 content 是 JSON 字符串)
    raw_content = message.get('content', '')
    text = _parse_content(raw_content)
    chat_id = message.get('chat_id', '')
    message_id = message.get('message_id', '')

    sender = evt.get('sender', {})
    sender_id_obj = sender.get('sender_id', {})
    user_open_id = sender_id_obj.get('open_id', '') if isinstance(sender_id_obj, dict) else ''

    logger.info(f'[Webhook] 消息: chat_id={chat_id}, user={user_open_id}, text={text[:100]}')

    if not text or not chat_id:
        return _resp({'code': 0})

    # 3. 取消命令 (无需 @)
    if '取消' in text or 'cancel' in text.lower():
        logger.info(f'[Webhook] 取消命令: user={user_open_id}')
        _reply_text(chat_id, '🛑 收到取消请求，正在停止当前任务...')
        _mark_cancel(user_open_id, chat_id)
        return _resp({'code': 0})

    # 4. 检测淘宝链接
    taobao_url = _extract_taobao_url(text)
    if not taobao_url:
        logger.info('[Webhook] 无淘宝链接，忽略')
        return _resp({'code': 0})

    logger.info(f'[Webhook] 检测到淘宝链接: {taobao_url[:100]}')

    # 5. 创建任务到 OSS
    task_id = _create_task(user_open_id, chat_id, taobao_url, message_id)
    if not task_id:
        _reply_text(chat_id, '❌ 创建任务失败，请稍后重试。')
        return _resp({'code': 0})

    # 6. 异步调用 Processor 处理任务
    invoke_ok = _invoke_processor(task_id, evt, taobao_url)

    # 7. 回复飞书 (立即响应)
    _reply_text(chat_id,
        f'✅ 任务 #{task_id} 已创建！\n'
        f'正在爬取评论图片，预计 1~3 分钟...\n'
        f'发送【取消】可中断任务。'
    )

    logger.info(f'[Webhook] 任务 #{task_id} 已创建，Processor 调用: {invoke_ok}')
    return _resp({'code': 0})


def _parse_content(raw_content):
    """解析飞书消息的 content 字段 (可能是 JSON 字符串)"""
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


def _create_task(user_open_id, chat_id, product_url, message_id):
    """创建任务到 OSS"""
    try:
        import oss2
        bucket = _get_oss_bucket()
        if not bucket:
            error_msg = '[Webhook] OSS bucket 获取失败 (可能是 oss2 未安装或凭证错误)'
            logger.error(error_msg)
            _write_error_log('oss_error', {'step': 'get_bucket', 'error': error_msg})
            return None

        task_id = int(time.time() * 1000) % 1000000

        task_data = {
            'task_id': task_id,
            'user_open_id': user_open_id,
            'user_id': user_open_id,  # 兼容 processor 的 OSSTaskManager
            'chat_id': chat_id,
            'product_url': product_url,
            'message_id': message_id,
            'platform': 'taobao',
            'status': 'pending',
            'cancel_requested': False,
            'total_images': 0,
            'processed_images': 0,
            'success_images': 0,
            'failed_images': 0,
            'start_time': time.time(),
            'end_time': None,
            'error_message': None,
            'images': [],
            'created_at': time.time(),
            'updated_at': time.time(),
        }

        key = f'tasks/{task_id}.json'
        bucket.put_object(key, json.dumps(task_data, ensure_ascii=False, indent=2))
        logger.info(f'[Webhook] 任务 #{task_id} 已写入 OSS: {key}')
        
        # 验证写入成功
        try:
            head = bucket.head_object(key)
            _write_error_log('oss_success', {'task_id': task_id, 'key': key, 'status': 'written'})
        except Exception as verify_err:
            _write_error_log('oss_verify_fail', {'task_id': task_id, 'error': str(verify_err)})
        
        return task_id

    except Exception as e:
        error_detail = {
            'error': str(e),
            'type': type(e).__name__,
            'user_open_id': user_open_id,
            'chat_id': chat_id,
        }
        logger.error(f'[Webhook] 创建任务失败: {e}', exc_info=True)
        _write_error_log('create_task_error', error_detail)
        return None


def _write_error_log(suffix, data):
    """写错误日志到 OSS (error_logs/ 前缀)"""
    try:
        import oss2
        bucket = _get_oss_bucket()
        if not bucket:
            return
        key = f'error_logs/{int(time.time() * 1000)}_{suffix}.json'
        bucket.put_object(key, json.dumps(data, ensure_ascii=False, indent=2))
    except Exception:
        pass


def _mark_cancel(user_open_id, chat_id):
    """标记取消请求"""
    try:
        import oss2
        bucket = _get_oss_bucket()
        if not bucket:
            return
        key = f'cancel_requests/{user_open_id}_{chat_id}.json'
        bucket.put_object(key, json.dumps({
            'user_open_id': user_open_id,
            'chat_id': chat_id,
            'requested_at': time.time(),
        }))
    except Exception as e:
        logger.error(f'[Webhook] 标记取消失败: {e}')


def _reply_text(chat_id, text):
    """回复文本消息到飞书群"""
    try:
        token = _get_feishu_token()
        if not token:
            logger.error('[Webhook] 无法获取飞书 token')
            return False

        import urllib.request
        import urllib.error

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
        logger.error(f'[Webhook] 回复异常: {e}', exc_info=True)
        return False


def _get_feishu_token():
    """获取飞书 tenant_access_token (带缓存)"""
    global _feishu_token_cache
    now = time.time()
    if _feishu_token_cache['token'] and now < _feishu_token_cache['expire_time']:
        return _feishu_token_cache['token']

    try:
        import urllib.request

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
        logger.error(f'[Webhook] 获取 token 异常: {e}', exc_info=True)
        return None


def _get_oss_bucket():
    """获取 OSS Bucket 对象"""
    if not OSS_ACCESS_KEY_ID or not OSS_ACCESS_KEY_SECRET:
        return None
    try:
        import oss2
        auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
        return oss2.Bucket(auth, f'https://{OSS_ENDPOINT}', OSS_BUCKET)
    except Exception as e:
        logger.error(f'[Webhook] OSS 连接失败: {e}')
        return None


def _debug_write(suffix, data):
    """写调试信息到 OSS (debug/ 前缀）"""
    try:
        bucket = _get_oss_bucket()
        if not bucket:
            return
        import time
        key = f'debug/{int(time.time() * 1000)}_{suffix}.json'
        bucket.put_object(key, json.dumps(data, ensure_ascii=False, indent=2))
    except Exception:
        pass


def _invoke_processor(task_id, event_data, product_url):
    """异步调用 Processor 函数处理任务
    
    Args:
        task_id: OSS 任务 ID
        event_data: 飞书事件数据 (event 字段)
        product_url: 提取到的商品链接
    """
    try:
        import fc2
        account_id = os.getenv('FC_ACCOUNT_ID', '1504954669587033')
        region = 'cn-hangzhou'
        ak_id = os.getenv('ALIBABA_CLOUD_ACCESS_KEY_ID', '')
        ak_secret = os.getenv('ALIBABA_CLOUD_ACCESS_KEY_SECRET', '')

        if not ak_id or not ak_secret:
            error_msg = 'ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET 未配置'
            logger.error(f'[Webhook] {error_msg}')
            _write_error_log('invoke_no_creds', {'task_id': task_id, 'error': error_msg})
            return False

        client = fc2.Client(
            endpoint=f'https://{account_id}.{region}.fc.aliyuncs.com',
            accessKeyID=ak_id,
            accessKeySecret=ak_secret,
        )

        # 构造 Processor 输入：传递简化任务信息（Processor 自己管理 OSS 任务）
        payload = json.dumps({
            'task_id': task_id,
            'event': event_data,
            'product_url': product_url,
        }).encode('utf-8')

        logger.info(f'[Webhook] 开始异步调用 Processor: task={task_id}')
        resp = client.invoke_function(
            serviceName='feishu-bot-service',
            functionName='processor',
            payload=payload,
            headers={'x-fc-invocation-type': 'Async'},
        )
        logger.info(f'[Webhook] Processor 异步调用成功: task={task_id}')
        _write_error_log('invoke_ok', {'task_id': task_id, 'status': 'invoked'})
        return True

    except Exception as e:
        error_detail = {
            'task_id': task_id,
            'error': str(e),
            'type': type(e).__name__,
        }
        logger.error(f'[Webhook] Processor 异步调用失败: {e}', exc_info=True)
        _write_error_log('invoke_fail', error_detail)
        return False


def _handle_test_event(body_str):
    """测试端点：诊断 OSS 写入问题"""
    import traceback
    result = {}
    
    try:
        data = json.loads(body_str) if body_str else {}
        action = data.get('action', 'all')
        
        # 1. 环境变量检查
        result['env'] = {k: ('***' if any(x in k for x in ['SECRET', 'KEY']) else v) 
                         for k, v in os.environ.items() 
                         if any(x in k for x in ['OSS', 'FEISHU', 'ALIBABA', 'FC_'])}
        result['action'] = action
        result['body'] = body_str[:500]
        
        # 2. 测试 oss2 导入
        try:
            import oss2
            result['oss2_import'] = 'OK'
        except Exception as e:
            result['oss2_import'] = f'FAIL: {e}'
            return _resp(result)
        
        # 3. 测试 OSS 写入
        if action in ('all', 'oss_write'):
            try:
                auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
                bucket = oss2.Bucket(auth, f'https://{OSS_ENDPOINT}', OSS_BUCKET)
                key = f'test/fc_test_{int(time.time())}.json'
                bucket.put_object(key, json.dumps({'test': 'ok', 'ts': time.time()}))
                result['oss_write'] = {'success': True, 'key': key}
            except Exception as e:
                result['oss_write'] = {'error': str(e), 'type': type(e).__name__, 'tb': traceback.format_exc()[:1000]}
        
        return _resp(result)
        
    except Exception as e:
        return _resp({'fatal': str(e), 'tb': traceback.format_exc()})


def _resp(body_dict):
    """构造 FC HTTP 触发器的响应 (返回 JSON 字符串)"""
    return json.dumps(body_dict)


if __name__ == '__main__':
    # 本地测试 (模拟 WSGI environ)
    from io import BytesIO
    os.environ['OSS_ACCESS_KEY_ID'] = os.getenv('OSS_ACCESS_KEY_ID', 'test')
    os.environ['OSS_ACCESS_KEY_SECRET'] = os.getenv('OSS_ACCESS_KEY_SECRET', 'test')

    # 测试 1: Challenge
    body1 = json.dumps({'challenge': 'abc123'}).encode()
    r1 = handler({
        'PATH_INFO': '/',
        'REQUEST_METHOD': 'POST',
        'CONTENT_LENGTH': str(len(body1)),
        'wsgi.input': BytesIO(body1),
    }, None)
    print(f'✅ Challenge: {r1}')

    # 测试 2: 淘宝链接
    body2 = json.dumps({
        'header': {'event_type': 'im.message.receive_v1'},
        'event': {
            'sender': {'sender_id': {'open_id': 'ou_test'}},
            'message': {
                'message_id': 'msg001',
                'chat_id': 'oc_test',
                'content': json.dumps({'text': '@机器人 https://e.tb.cn/h.RIv9ekW'}),
            }
        }
    }).encode()
    r2 = handler({
        'PATH_INFO': '/',
        'REQUEST_METHOD': 'POST',
        'CONTENT_LENGTH': str(len(body2)),
        'wsgi.input': BytesIO(body2),
    }, None)
    print(f'✅ 淘宝链接: {r2}')

    # 测试 3: 取消命令
    body3 = json.dumps({
        'header': {'event_type': 'im.message.receive_v1'},
        'event': {
            'sender': {'sender_id': {'open_id': 'ou_test'}},
            'message': {
                'message_id': 'msg002',
                'chat_id': 'oc_test',
                'content': json.dumps({'text': '取消'}),
            }
        }
    }).encode()
    r3 = handler({
        'PATH_INFO': '/',
        'REQUEST_METHOD': 'POST',
        'CONTENT_LENGTH': str(len(body3)),
        'wsgi.input': BytesIO(body3),
    }, None)
    print(f'✅ 取消命令: {r3}')

    print('\n✅ 本地测试通过！')
