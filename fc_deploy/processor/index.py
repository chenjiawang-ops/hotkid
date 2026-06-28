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
    
    Args:
        event: 触发事件 (Webhook 函数传递的消息数据)
        context: FC 上下文对象
    
    Returns:
        处理结果
    """
    try:
        logger.info(f"收到异步调用事件: {str(event)[:500]}")
        
        # 1. 解析事件数据
        if isinstance(event, str):
            data = json.loads(event)
        else:
            data = event
        
        # 2. 初始化 OSS TaskManager
        task_manager = init_task_manager()
        if not task_manager:
            logger.error("❌ 初始化 TaskManager 失败")
            return {"code": -1, "msg": "Failed to initialize TaskManager"}
        
        # 3. 解析飞书消息
        event_data = data.get('event', {})
        message = event_data.get('message', {})
        chat_id = message.get('chat_id')
        sender_obj = message.get('sender', {})
        sender_id = sender_obj.get('sender_id') or sender_obj.get('open_id', 'unknown')
        
        logger.info(f"解析消息: chat_id={chat_id}, sender={sender_id}")
        
        # 4. 获取消息内容
        if message.get('message_type') == 'text':
            content_str = message.get('content', '{}')
            content = json.loads(content_str)
            text = content.get('text', '')
        else:
            logger.warning(f"非文本消息类型: {message.get('message_type')}")
            return {"code": -1, "msg": "Non-text message not supported"}
        
        logger.info(f"消息文本: {text[:200]}")
        
        # 5. 检查是否取消指令
        if '取消' in text:
            handle_cancel_command(sender_id, chat_id, task_manager)
            return {"code": 0, "msg": "Cancel command processed"}
        
        # 6. 提取商品链接 (只支持淘宝)
        product_url = extract_product_url(text)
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
        
        # 8. 创建任务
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
    爬取评论图片
    
    使用 Playwright 爬取淘宝评论图片
    注意：需要在 FC 函数中包含 Playwright 浏览器依赖
    """
    try:
        logger.info(f"任务 #{task_id}: 开始爬取 {platform} 评论图片...")
        
        # TODO: 实际需要导入并使用 RealTaobaoCrawler
        # 由于 FC 环境的限制，需要特殊处理 Playwright 依赖
        
        # 方案1：在函数代码中打包 Playwright 浏览器 (使用 Custom Runtime)
        # 方案2：使用 OSS 存储的登录态 Cookie
        
        # 这里是占位实现，实际需要：
        # 1. 导入 RealTaobaoCrawler
        # 2. 初始化 Playwright
        # 3. 加载 Cookie (从 OSS)
        # 4. 爬取评论图片
        # 5. 下载图片到 /tmp 目录
        # 6. 返回图片路径列表
        
        logger.warning("⚠️  爬取逻辑尚未完全实现，需要在 FC 环境中适配 Playwright")
        
        # 模拟返回 (测试用)
        # 实际应该调用 RealTaobaoCrawler
        return []  # 返回空列表，实际应该返回图片路径列表
        
    except Exception as e:
        logger.error(f"❌ 爬取图片失败: {e}", exc_info=True)
        raise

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
