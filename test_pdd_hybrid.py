#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试 PDD 混合登录（优先二维码，降级到短信）"""
import os
import sys
import time
import json

# 清理代理
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

sys.path.insert(0, '/Users/hotkid/WorkBuddy/2026-06-26-23-20-37/feishu_bot_v2')

from crawlers.pdd.pdd_login_handler import PDDLoginHandler
from crawlers.taobao.browser_manager import BrowserManager

# 飞书客户端（用于发送消息）
import importlib.util
feishu_api_path = '/Users/hotkid/WorkBuddy/2026-06-26-23-20-37/feishu_bot_v2/feishu_api.py'
spec = importlib.util.spec_from_file_location("feishu_api", feishu_api_path)
feishu_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feishu_module)
FeishuClient = feishu_module.FeishuClient

def test_pdd_hybrid_login():
    print("=" * 60)
    print("  测试 PDD 混合登录（二维码优先 + 短信降级）")
    print("=" * 60)

    chat_id = "oc_dca9df926dc6d8548845b7f382ff95a2"

    # 1. 初始化飞书客户端
    print("\n1. 初始化飞书客户端...")
    feishu_client = FeishuClient(
        os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0'),
        os.getenv('FEISHU_APP_SECRET', '')
    )
    if not feishu_client.get_access_token():
        print("  ❌ 飞书连接失败")
        return False
    print("  ✅ 飞书连接成功")

    # 2. 启动浏览器
    print("\n2. 启动 Playwright 浏览器...")
    user_data_dir = "/tmp/feishu_bot_pdd_test"
    os.makedirs(user_data_dir, exist_ok=True)

    bm = BrowserManager(headless=True, user_data_dir=user_data_dir)
    page = bm.start()  # returns Page directly

    # 3. 打开 PDD 登录页
    print("\n3. 打开 PDD 登录页...")
    page.goto(
        "https://mobile.yangkeduo.com/login.html",
        wait_until="domcontentloaded",
        timeout=30000
    )
    page.wait_for_timeout(3000)
    print(f"  ✅ 页面加载完成: {page.url[:80]}")

    # 4. 创建登录处理器
    print("\n4. 创建 PDDLoginHandler...")
    handler = PDDLoginHandler(
        page=page,
        user_data_dir=user_data_dir,
        chat_id=chat_id,
        feishu_client=feishu_client,
        max_wait_sec=120
    )

    # 5. 执行登录流程（混合方案）
    print("\n5. 执行登录流程（优先二维码，失败则短信）...")
    print("=" * 60)
    result = handler.handle_login(cancel_checker=None)
    print("=" * 60)

    if result:
        print("\n✅ 登录成功！")
        # 保存 cookie
        handler.save_storage_state()
        # 截图当前页面
        screenshot_path = "/tmp/pdd_login_success.png"
        page.screenshot(path=screenshot_path)
        print(f"  截图已保存: {screenshot_path}")
    else:
        print("\n❌ 登录失败")

    # 6. 关闭浏览器
    print("\n6. 关闭浏览器...")
    bm.close()
    print("  ✅ 完成")

    return result

if __name__ == "__main__":
    try:
        success = test_pdd_hybrid_login()
        if success:
            print("\n🎉 测试通过！")
        else:
            print("\n❌ 测试失败")
    except Exception as e:
        import traceback
        print(f"\n❌ 测试异常: {e}")
        traceback.print_exc()
