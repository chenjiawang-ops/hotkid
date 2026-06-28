#!/usr/bin/env python3
"""
直接测试 PDD 扫码登录流程 - 不依赖 Flask
模拟完整的飞书群扫码登录：截取二维码 → 发送到飞书群 → 等待扫码
"""
import os
import sys
import time
import tempfile

# 去掉代理（内部调用 localhost + Feishu API）
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

sys.path.insert(0, os.path.dirname(__file__))

from task_manager import TaskManager
from feishu_api import FeishuClient
from crawlers.comment_crawler import RealPDDCrawler

# 测试参数
PRODUCT_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
CHAT_ID = "oc_dca9df926dc6d8548845b7f382ff95a2"

def no_cancel():
    return False

def main():
    print("=" * 80)
    print("  PDD 扫码登录直连测试")
    print("=" * 80)

    # 初始化飞书客户端
    print("\n1. 初始化飞书客户端...")
    feishu_client = FeishuClient(
        os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0'),
        os.getenv('FEISHU_APP_SECRET', '')
    )
    token = feishu_client.get_access_token()
    if not token:
        print("❌ 飞书API连接失败")
        return
    print(f"✅ 飞书API连接成功")

    # 先发一条测试消息确认飞书群能收到
    print("\n2. 发送测试消息到飞书群...")
    ok = feishu_client.send_text_message(CHAT_ID, "🧪 PDD 扫码登录测试启动...")
    print(f"   发送结果: {'✅ 成功' if ok else '❌ 失败'}")

    if not ok:
        print("❌ 无法发送飞书消息，请检查配置")
        return

    # 创建任务
    print("\n3. 创建测试任务...")
    tm = TaskManager()
    task_id = tm.create_task("ou_test", CHAT_ID, "pdd", PRODUCT_URL)
    tm.update_task_status(task_id, 'running')
    print(f"   任务 #{task_id} 已创建")

    # 启动 PDD 爬虫（包含登录流程）
    print("\n4. 启动 PDD 爬虫（含登录流程）...")
    crawler = RealPDDCrawler(cancel_checker=no_cancel)
    output_dir = os.path.join(tempfile.gettempdir(), f"feishu_bot/{task_id}/images")
    
    images = crawler.crawl_pdd(
        PRODUCT_URL, 
        output_dir, 
        max_images=5,
        chat_id=CHAT_ID,
        feishu_client=feishu_client
    )
    
    print(f"\n✅ 测试完成，获取 {len(images)} 张图片")
    
    # 更新任务
    if images:
        tm.update_task_status(task_id, 'completed', success_images=len(images), total_images=len(images))
    else:
        tm.update_task_status(task_id, 'completed', error_message="未获取到图片（可能未登录）")

if __name__ == '__main__':
    main()
