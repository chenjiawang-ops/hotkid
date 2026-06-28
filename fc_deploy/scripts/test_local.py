#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地测试脚本
模拟 FC 环境测试 Webhook 和 Processor 函数
"""
import os
import sys
import json
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 添加项目路径
script_dir = os.path.dirname(os.path.abspath(__file__))
fc_deploy_dir = os.path.dirname(script_dir)
sys.path.insert(0, fc_deploy_dir)
sys.path.insert(0, os.path.join(fc_deploy_dir, 'webhook'))
sys.path.insert(0, os.path.join(fc_deploy_dir, 'processor'))

def test_webhook_handler():
    """测试 Webhook 接收函数"""
    logger.info("=" * 80)
    logger.info("测试 Webhook 接收函数")
    logger.info("=" * 80)
    
    try:
        from webhook.index import handler
        
        # 模拟飞书 URL 验证请求
        logger.info("\n1. 测试 URL 验证...")
        environ = {
            'REQUEST_METHOD': 'POST',
            'CONTENT_LENGTH': str(len(json.dumps({"challenge": "test_challenge"}))),
            'wsgi.input': type('Input', (), {
                'read': lambda self, n=None: json.dumps({"challenge": "test_challenge"}).encode()
            })()
        }
        
        response = handler(environ, lambda status, headers: logger.info(f"Status: {status}"))
        logger.info(f"Response: {response}")
        
        # 模拟飞书消息接收请求
        logger.info("\n2. 测试消息接收...")
        test_data = {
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
        
        environ = {
            'REQUEST_METHOD': 'POST',
            'CONTENT_LENGTH': str(len(json.dumps(test_data))),
            'wsgi.input': type('Input', (), {
                'read': lambda self, n=None: json.dumps(test_data).encode()
            })()
        }
        
        response = handler(environ, lambda status, headers: logger.info(f"Status: {status}"))
        logger.info(f"Response: {response}")
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ Webhook 函数测试通过")
        logger.info("=" * 80)
        return True
    
    except Exception as e:
        logger.error(f"❌ Webhook 函数测试失败: {e}", exc_info=True)
        return False

def test_processor_handler():
    """测试异步处理任务函数"""
    logger.info("=" * 80)
    logger.info("测试异步处理任务函数")
    logger.info("=" * 80)
    
    try:
        from processor.index import handler
        
        # 模拟飞书消息事件
        logger.info("\n1. 测试任务处理...")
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
        
        # 调用 handler
        result = handler(test_event, None)
        logger.info(f"处理结果: {result}")
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ Processor 函数测试通过")
        logger.info("=" * 80)
        return True
    
    except Exception as e:
        logger.error(f"❌ Processor 函数测试失败: {e}", exc_info=True)
        return False

def test_oss_task_manager():
    """测试 OSS TaskManager"""
    logger.info("=" * 80)
    logger.info("测试 OSS TaskManager")
    logger.info("=" * 80)
    
    try:
        from oss_task_manager import OSSTaskManager
        import oss2
        
        # 检查环境变量
        endpoint = os.getenv('OSS_ENDPOINT')
        bucket_name = os.getenv('OSS_BUCKET')
        access_key_id = os.getenv('OSS_ACCESS_KEY_ID')
        access_key_secret = os.getenv('OSS_ACCESS_KEY_SECRET')
        
        if not all([endpoint, bucket_name, access_key_id, access_key_secret]):
            logger.warning("⚠️  OSS 环境变量未配置，跳过测试")
            return True
        
        # 初始化 OSS Bucket
        auth = oss2.Auth(access_key_id, access_key_secret)
        bucket = oss2.Bucket(auth, endpoint, bucket_name)
        
        # 创建 TaskManager
        tm = OSSTaskManager(bucket)
        
        # 测试创建任务
        logger.info("\n1. 测试创建任务...")
        task_id = tm.create_task("user_001", "chat_001", "taobao", "https://item.taobao.com/item.htm?id=123")
        logger.info(f"✅ 任务创建成功: #{task_id}")
        
        # 测试获取任务
        logger.info("\n2. 测试获取任务...")
        task = tm.get_task(task_id)
        assert task is not None
        assert task["platform"] == "taobao"
        logger.info(f"✅ 任务获取成功: {task['platform']}")
        
        # 测试更新状态
        logger.info("\n3. 测试更新任务状态...")
        result = tm.update_task_status(task_id, "running", total_images=10)
        assert result is True
        task = tm.get_task(task_id)
        assert task["status"] == "running"
        logger.info(f"✅ 状态更新成功: {task['status']}")
        
        # 测试取消请求
        logger.info("\n4. 测试取消任务...")
        result = tm.request_cancel(task_id)
        assert result is True
        assert tm.check_cancel(task_id) is True
        logger.info(f"✅ 取消请求成功")
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ OSS TaskManager 测试通过")
        logger.info("=" * 80)
        return True
    
    except Exception as e:
        logger.error(f"❌ OSS TaskManager 测试失败: {e}", exc_info=True)
        return False

def test_feishu_api():
    """测试飞书 API 客户端"""
    logger.info("=" * 80)
    logger.info("测试飞书 API 客户端")
    logger.info("=" * 80)
    
    try:
        from processor.feishu_api_fc import FeishuClient
        
        # 检查环境变量
        app_id = os.getenv('FEISHU_APP_ID')
        app_secret = os.getenv('FEISHU_APP_SECRET')
        
        if not app_id or not app_secret:
            logger.warning("⚠️  飞书环境变量未配置，跳过测试")
            return True
        
        # 创建客户端
        client = FeishuClient(app_id, app_secret)
        
        # 测试获取 token
        logger.info("\n1. 测试获取 access_token...")
        token = client.get_access_token()
        if token:
            logger.info(f"✅ Token 获取成功: {token[:20]}...")
        else:
            logger.warning("⚠️  Token 获取失败，请检查 App ID 和 Secret")
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ 飞书 API 客户端测试完成")
        logger.info("=" * 80)
        return True
    
    except Exception as e:
        logger.error(f"❌ 飞书 API 客户端测试失败: {e}", exc_info=True)
        return False

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='本地测试 FC 函数')
    parser.add_argument('--all', action='store_true', help='运行所有测试')
    parser.add_argument('--webhook', action='store_true', help='测试 Webhook 函数')
    parser.add_argument('--processor', action='store_true', help='测试 Processor 函数')
    parser.add_argument('--task-manager', action='store_true', help='测试 OSS TaskManager')
    parser.add_argument('--feishu-api', action='store_true', help='测试飞书 API')
    
    args = parser.parse_args()
    
    # 如果没有指定测试项，默认运行所有测试
    if not any([args.all, args.webhook, args.processor, args.task_manager, args.feishu_api]):
        args.all = True
    
    results = []
    
    if args.all or args.webhook:
        results.append(("Webhook 函数", test_webhook_handler()))
    
    if args.all or args.processor:
        results.append(("Processor 函数", test_processor_handler()))
    
    if args.all or args.task_manager:
        results.append(("OSS TaskManager", test_oss_task_manager()))
    
    if args.all or args.feishu_api:
        results.append(("飞书 API", test_feishu_api()))
    
    # 打印测试结果
    logger.info("\n" + "=" * 80)
    logger.info("测试结果汇总")
    logger.info("=" * 80)
    
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        logger.info(f"{name}: {status}")
    
    # 返回退出码
    failed = sum(0 if r else 1 for _, r in results)
    return 0 if failed == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
