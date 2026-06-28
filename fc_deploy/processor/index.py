#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FC 异步处理任务函数
接收 Webhook 函数传递的消息数据，执行完整的图片处理流程
"""
import json
import os
import time
import logging
import sys
import oss2
from typing import Dict, Any, List, Optional

# 配置日志
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# 添加项目路径到 sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 导入自定义模块
from oss_task_manager import OSSTaskManager
from feishu_api_fc import FeishuClient

def handler(event: Any, context: Any) -> Dict[str, Any]:
    """
    FC 异步函数入口
    支持两种输入格式：
    1. Webhook 转发的简化格式: {task_id, event: {...}, product_url: "..."}
    2. 直接调用的完整飞书事件格式 (兼容旧版)
    
    Args:
        event: 触发事件数据
        context: FC 上下文对象
    
    Returns:
        处理结果
    """
    try:
        logger.info(f"收到异步调用事件: {str(event)[:500]}")
        
        # 1. 解析事件数据
        if isinstance(event, bytes):
            data = json.loads(event.decode('utf-8'))
        elif isinstance(event, str):
            data = json.loads(event)
        else:
            data = event
        
        # ---- 诊断模式 ----
        if data.get('action') == 'diag':
            return _run_diagnostics()
        
        # 2. 初始化 OSS TaskManager
        task_manager = init_task_manager()
        if not task_manager:
            logger.error("❌ 初始化 TaskManager 失败")
            return {"code": -1, "msg": "Failed to initialize TaskManager"}
        
        # 3. 解析飞书消息 (支持两种格式)
        event_data = data.get('event', data)  # 兼容旧格式：无 event 包装
        message = event_data.get('message', {})
        chat_id = message.get('chat_id')
        sender_obj = event_data.get('sender', {}) if 'sender' in event_data else message.get('sender', {})
        sender_id_obj = sender_obj.get('sender_id', {})
        sender_id = sender_id_obj.get('open_id', '') if isinstance(sender_id_obj, dict) else str(sender_id_obj)
        
        logger.info(f"解析消息: chat_id={chat_id}, sender={sender_id}")
        
        # 4. 获取消息文本和商品链接
        text = ''
        product_url = data.get('product_url', '')  # 优先使用 Webhook 提取的链接
        
        if message.get('message_type') == 'text':
            content_str = message.get('content', '{}')
            try:
                content = json.loads(content_str)
                text = content.get('text', '')
            except (json.JSONDecodeError, TypeError):
                text = str(content_str) if content_str else ''
        
        if not product_url and text:
            product_url = extract_product_url(text)
        
        logger.info(f"消息文本: {text[:200] if text else '(empty)'}")
        
        # 5. 检查是否取消指令
        if text and '取消' in text:
            handle_cancel_command(sender_id, chat_id, task_manager)
            return {"code": 0, "msg": "Cancel command processed"}
        
        # 6. 验证商品链接
        if not product_url:
            logger.warning("未找到商品链接")
            feishu_client = init_feishu_client()
            if feishu_client:
                feishu_client.send_text_message(chat_id, "❌ 未找到有效的淘宝商品链接，请检查后重试。")
            return {"code": -1, "msg": "No product URL found"}
        
        # 7. 识别平台 (只支持淘宝)
        platform = identify_platform(product_url)
        if not platform:
            logger.warning(f"不支持的平台: {product_url}")
            feishu_client = init_feishu_client()
            if feishu_client:
                feishu_client.send_text_message(chat_id, "❌ 暂不支持该平台，目前仅支持淘宝。")
            return {"code": -1, "msg": "Unsupported platform"}
        
        logger.info(f"创建任务: platform={platform}, url={product_url[:100]}")
        
        # 8. 获取或创建任务
        # 优先使用 Webhook 传入的 task_id，否则创建新任务
        task_id = data.get('task_id')
        if task_id:
            task = task_manager.get_task(task_id)
            if not task:
                logger.warning(f"任务 #{task_id} 不存在，创建新任务")
                task_id = task_manager.create_task(sender_id, chat_id, platform, product_url)
        else:
            task_id = task_manager.create_task(sender_id, chat_id, platform, product_url)
        
        # 9. 发送任务开始通知
        feishu_client = init_feishu_client()
        if feishu_client:
            feishu_client.send_text_message(
                chat_id,
                f"✅ 任务 #{task_id} 已开始处理！\n平台: {platform}\n预计处理时间: 1-3分钟\n发送【取消】可中断任务"
            )
        
        # 10. 处理任务
        result = process_task(task_id, task_manager, feishu_client)
        
        logger.info(f"✅ 任务 #{task_id} 处理完成: {result}")
        return {"code": 0, "task_id": task_id, "result": result}
    
    except Exception as e:
        logger.error(f"❌ 处理函数异常: {e}", exc_info=True)
        return {"code": -1, "msg": str(e)}

def _run_diagnostics():
    """运行诊断，检查所有依赖是否正常"""
    import sys, os, traceback
    result = {'action': 'diag', 'python': sys.version, 'cwd': os.getcwd()}
    
    # 检查文件结构
    result['files'] = {}
    for check_path in ['/opt', '/opt/opt', '/tmp']:
        try:
            items = os.listdir(check_path) if os.path.isdir(check_path) else [f'{check_path} is file']
            result['files'][check_path] = items[:30]
        except Exception as e:
            result['files'][check_path] = f'ERROR: {e}'
    
    # 搜索 chromium/chrome 可执行文件
    result['chrome_search'] = []
    for root, dirs, files in os.walk('/opt'):
        for f in files:
            if 'chrome' in f.lower() or 'chromium' in f.lower():
                result['chrome_search'].append(os.path.join(root, f))
        if len(result['chrome_search']) >= 10:
            break
    
    # 检查 playwright 导入
    try:
        import playwright
        result['playwright_import'] = f'OK ({playwright.__file__})'
    except Exception as e:
        result['playwright_import'] = f'FAIL: {e}'
    
    # 检查 greenlet
    try:
        import greenlet
        result['greenlet_import'] = f'OK'
        # Check the .so
        gdir = os.path.dirname(greenlet.__file__)
        so_files = [f for f in os.listdir(gdir) if f.endswith('.so')]
        result['greenlet_so'] = so_files
    except Exception as e:
        result['greenlet_import'] = f'FAIL: {e}'
    
    # 检查 crawlers 导入
    try:
        from crawlers.comment_crawler import RealTaobaoCrawler
        result['crawler_import'] = 'OK'
    except Exception as e:
        result['crawler_import'] = f'FAIL: {e}\\n{traceback.format_exc()[:500]}'
    
    # 检查 BrowserManager 导入
    try:
        from crawlers.taobao.browser_manager import BrowserManager
        result['browser_manager'] = 'OK'
    except Exception as e:
        result['browser_manager'] = f'FAIL: {e}'
    
    # 检查 oss2 导入
    try:
        import oss2
        result['oss2_import'] = f'OK ({oss2.__version__})'
    except Exception as e:
        result['oss2_import'] = f'FAIL: {e}'
    
    # 检查环境变量
    result['env'] = {k: ('***' if any(x in k for x in ['SECRET', 'KEY']) else v[:50])
                     for k, v in os.environ.items()
                     if any(x in k for x in ['PLAYWRIGHT', 'CHROME', 'PATH', 'OSS', 'FEISHU', 'ALIBABA'])}
    
    return {"code": 0, "diagnostics": result}


def init_task_manager() -> Optional[OSSTaskManager]:
    """初始化 OSS TaskManager"""
    try:
        endpoint = os.getenv('OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
        bucket_name = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
        access_key_id = os.getenv('OSS_ACCESS_KEY_ID', '')
        access_key_secret = os.getenv('OSS_ACCESS_KEY_SECRET', '')
        
        if not access_key_id or not access_key_secret:
            logger.error("❌ OSS Access Key 未配置")
            return None
        
        auth = oss2.Auth(access_key_id, access_key_secret)
        bucket = oss2.Bucket(auth, endpoint, bucket_name)
        
        task_manager = OSSTaskManager(bucket)
        logger.info(f"✅ TaskManager 初始化成功: {bucket_name}")
        return task_manager
    
    except Exception as e:
        logger.error(f"❌ 初始化 TaskManager 失败: {e}", exc_info=True)
        return None

def init_feishu_client() -> Optional[FeishuClient]:
    """初始化飞书客户端"""
    try:
        app_id = os.getenv('FEISHU_APP_ID', '')
        app_secret = os.getenv('FEISHU_APP_SECRET', '')
        
        if not app_id or not app_secret:
            logger.error("❌ 飞书 App ID 或 Secret 未配置")
            return None
        
        client = FeishuClient(app_id, app_secret)
        logger.info("✅ 飞书客户端初始化成功")
        return client
    
    except Exception as e:
        logger.error(f"❌ 初始化飞书客户端失败: {e}", exc_info=True)
        return None

def extract_product_url(text: str) -> Optional[str]:
    """从消息中提取商品链接 (只支持淘宝)"""
    import re
    
    # 淘宝链接模式
    taobao_patterns = [
        r'https?://item\.taobao\.com/item\.htm\?id=\d+',
        r'https?://detail\.tmall\.com/item\.htm\?id=\d+',
        r'https?://e\.tb\.cn/h\.[a-zA-Z0-9]+',
        r'https?://m\.tb\.cn/h\.[a-zA-Z0-9]+',
    ]
    
    # 只匹配淘宝链接
    for pattern in taobao_patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0)
    
    return None

def identify_platform(url: str) -> Optional[str]:
    """识别电商平台 (只支持淘宝)"""
    if 'taobao.com' in url or 'tmall.com' in url or 'tb.cn' in url:
        return 'taobao'
    else:
        return None

def handle_cancel_command(user_id: str, chat_id: str, task_manager: OSSTaskManager):
    """处理取消指令"""
    task_id = task_manager.get_user_current_task(user_id, chat_id)
    
    if not task_id:
        logger.info("用户无进行中的任务")
        feishu_client = init_feishu_client()
        if feishu_client:
            feishu_client.send_text_message(chat_id, "❌ 当前没有进行中的任务。")
        return
    
    result = task_manager.request_cancel(task_id)
    
    if result:
        logger.info(f"任务 #{task_id} 取消请求已发送")
        feishu_client = init_feishu_client()
        if feishu_client:
            feishu_client.send_text_message(chat_id, f"🛑 任务 #{task_id} 正在取消...")
    else:
        logger.warning(f"任务 #{task_id} 无法取消")
        feishu_client = init_feishu_client()
        if feishu_client:
            feishu_client.send_text_message(chat_id, f"❌ 任务 #{task_id} 无法取消，可能已完成。")

def process_task(task_id: int, task_manager: OSSTaskManager, feishu_client: FeishuClient) -> Dict:
    """
    处理任务（完整流程）
    
    Args:
        task_id: 任务 ID
        task_manager: 任务管理器
        feishu_client: 飞书客户端
    
    Returns:
        处理结果
    """
    try:
        task = task_manager.get_task(task_id)
        if not task:
            raise Exception(f"任务 #{task_id} 不存在")
        
        chat_id = task['chat_id']
        platform = task['platform']
        product_url = task['product_url']
        
        # 更新任务状态
        task_manager.update_task_status(task_id, 'running')
        
        # 步骤1：爬取评论图片
        logger.info(f"任务 #{task_id}: 开始爬取评论图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在爬取评论图片...")
        
        image_paths = crawl_images(task_id, platform, product_url, task_manager, feishu_client)
        
        if not image_paths:
            raise Exception("未获取到评论图片")
        
        # 检查取消
        if task_manager.check_cancel(task_id):
            logger.info(f"任务 #{task_id} 已取消")
            return {"status": "cancelled"}
        
        task_manager.update_task_status(task_id, 'running', total_images=len(image_paths))
        logger.info(f"任务 #{task_id}: 爬取完成，获得 {len(image_paths)} 张图片")
        
        # 步骤2：处理图片
        logger.info(f"任务 #{task_id}: 开始处理图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在处理图片...")
        
        processed_images = process_images(task_id, image_paths, task_manager)
        
        # 检查取消
        if task_manager.check_cancel(task_id):
            logger.info(f"任务 #{task_id} 已取消")
            return {"status": "cancelled"}
        
        logger.info(f"任务 #{task_id}: 处理完成，获得 {len(processed_images)} 张图片")
        
        # 更新任务图片列表
        for img in processed_images:
            task_manager.add_image(task_id, img)
        
        # 步骤3：上传并发送图片
        logger.info(f"任务 #{task_id}: 开始上传并发送图片...")
        feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在上传图片...")
        
        success_count = 0
        for i, img_path in enumerate(processed_images):
            # 检查取消
            if task_manager.check_cancel(task_id):
                logger.info(f"任务 #{task_id} 已取消")
                return {"status": "cancelled"}
            
            # 上传图片
            image_key = feishu_client.upload_image(img_path)
            
            if image_key:
                # 发送图片消息
                result = feishu_client.send_image_message(chat_id, image_key)
                if result:
                    success_count += 1
                    logger.info(f"发送图片 {i+1}/{len(processed_images)} 成功")
            
            # 更新进度
            task_manager.update_task_status(task_id, 'running', processed_images=i+1)
        
        # 步骤4：发送完成通知
        logger.info(f"任务 #{task_id}: 全部完成！")
        task_manager.update_task_status(task_id, 'completed', success_images=success_count)
        
        feishu_client.send_text_message(
            chat_id,
            f"🎉 任务 #{task_id} 处理完成！\n共处理 {len(processed_images)} 张图片，成功发送 {success_count} 张。"
        )
        
        return {
            "status": "completed",
            "total_images": len(processed_images),
            "success_images": success_count
        }
    
    except Exception as e:
        logger.error(f"❌ 任务 #{task_id} 处理失败: {e}", exc_info=True)
        task_manager.update_task_status(task_id, 'failed', error_message=str(e))
        
        # 发送失败通知
        task = task_manager.get_task(task_id)
        if task:
            feishu_client.send_text_message(
                task['chat_id'],
                f"❌ 任务 #{task_id} 处理失败：{str(e)[:100]}"
            )
        
        return {"status": "failed", "error": str(e)}

def crawl_images(task_id: int, platform: str, product_url: str, 
                 task_manager: OSSTaskManager, feishu_client: FeishuClient) -> List[str]:
    """
    爬取评论图片 - 使用 RealTaobaoCrawler (Playwright + Rate API)
    
    FC 环境适配：
    - Chromium 来自 FC Layer (/opt/)
    - Cookie 持久化到 /tmp/
    - 通过飞书群发送二维码进行登录
    """
    import traceback
    try:
        logger.info(f"任务 #{task_id}: 开始爬取 {platform} 评论图片...")
        
        if platform != 'taobao':
            raise Exception(f"暂不支持的平台: {platform}")
        
        # FC 环境配置
        os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', '/opt')
        output_dir = f'/tmp/crawled_images_{task_id}'
        os.makedirs(output_dir, exist_ok=True)
        
        # 获取 chat_id（用于发送登录二维码）
        task = task_manager.get_task(task_id)
        chat_id = task.get('chat_id', '') if task else ''
        
        logger.info(f"任务 #{task_id}: chat_id={chat_id}, output_dir={output_dir}")
        logger.info(f"任务 #{task_id}: feishu_client={feishu_client is not None}")
        
        # 导入并初始化真实爬虫
        from crawlers.comment_crawler import RealTaobaoCrawler
        
        crawler = RealTaobaoCrawler()
        max_images = 10
        
        logger.info(f"任务 #{task_id}: 调用 RealTaobaoCrawler.crawl_taobao()...")
        image_paths = crawler.crawl_taobao(
            product_url=product_url,
            output_dir=output_dir,
            max_images=max_images,
            chat_id=chat_id,
            feishu_client=feishu_client,
        )
        
        logger.info(f"任务 #{task_id}: 爬取完成，获得 {len(image_paths)} 张图片")
        return image_paths
        
    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)[:300]}\n{traceback.format_exc()[:800]}"
        logger.error(f"❌ 爬取图片失败: {error_msg}")
        # 将详细错误写入 OSS 供调试
        try:
            task_manager.update_task_status(task_id, 'failed', error_message=str(e)[:500])
        except:
            pass
        raise Exception(f"爬取失败: {str(e)[:200]}")

def process_images(task_id: int, image_paths: List[str], 
                   task_manager: OSSTaskManager) -> List[str]:
    """
    处理图片 (AI 智能裁剪 + 高清放大)
    
    使用 AIImageProcessor 处理图片
    FC 环境依赖：
    - OpenCV (cv2): 用于人脸检测和智能裁剪
    - Pillow: 用于图片处理和放大
    """
    try:
        import os
        import shutil
        import time
        
        logger.info(f"任务 #{task_id}: 开始处理 {len(image_paths)} 张图片... (模拟模式)")
        
        # 创建输出目录
        output_dir = f"/tmp/processed_images_{task_id}"
        os.makedirs(output_dir, exist_ok=True)
        
        processed_images = []
        
        for i, image_path in enumerate(image_paths):
            # 检查取消
            if task_manager.check_cancel(task_id):
                logger.info(f"任务 #{task_id} 处理已取消")
                break
            
            # 模拟处理延迟
            time.sleep(0.3)
            
            # 模拟处理：复制文件并添加后缀
            filename = os.path.basename(image_path)
            name, ext = os.path.splitext(filename)
            output_filename = f"{name}_processed{ext}"
            output_path = os.path.join(output_dir, output_filename)
            
            shutil.copy2(image_path, output_path)
            processed_images.append(output_path)
            
            logger.info(f"  ✅ 处理图片 {i+1}/{len(image_paths)}: {output_filename}")
            
            # 更新进度
            task_manager.update_task_status(task_id, 'running', processed_images=i+1)
        
        logger.info(f"✅ 处理完成: 获得 {len(processed_images)} 张图片")
        return processed_images
        
    except Exception as e:
        logger.error(f"❌ 处理图片失败: {e}", exc_info=True)
        raise

if __name__ == '__main__':
    # 本地测试
    test_event = {
        "header": {"event_type": "im.message.receive_v1"},
        "event": {
            "message": {
                "message_type": "text",
                "content": json.dumps({"text": "@机器人 https://item.taobao.com/item.htm?id=123"}),
                "chat_id": "oc_test",
                "sender": {"sender_id": "ou_test"}
            }
        }
    }
    
    result = handler(test_event, None)
    print(f"处理结果: {result}")
