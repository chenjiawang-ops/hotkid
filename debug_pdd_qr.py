#!/usr/bin/env python3
"""
调试 PDD 扫码登录页面 — 查看页面 DOM 结构，找出二维码元素
"""
import os
import sys
import time
import tempfile

for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

sys.path.insert(0, os.path.dirname(__file__))

from crawlers.taobao.browser_manager import BrowserManager

def main():
    print("=" * 80)
    print("  PDD 二维码元素调试")
    print("=" * 80)

    user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd_debug")
    browser = BrowserManager(headless=True, user_data_dir=user_data_dir)
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    })

    # 1. 加载 PDD 页面
    url = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
    print(f"\n1. 加载页面: {url[:60]}")
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)

    # 2. 点击「扫码登录」
    print("\n2. 尝试切换到扫码登录...")
    from crawlers.pdd.pdd_login_handler import PDDLoginHandler
    handler = PDDLoginHandler(page, user_data_dir)
    handler._switch_to_qr_login()

    # 3. 关闭弹窗
    print("\n3. 关闭安全弹窗...")
    handler._dismiss_security_popup()
    page.wait_for_timeout(2000)

    # 4. 截取二维码 — 使用修复后的选择器
    print("\n4. 使用修复后的选择器截取二维码...")
    from crawlers.pdd.pdd_login_handler import PDDLoginHandler
    qr_path = handler.capture_qr_code()
    if qr_path:
        size = os.path.getsize(qr_path)
        print(f"   二维码截图: {qr_path} ({size} bytes)")
    else:
        print(f"   ❌ 截取失败")
    
    browser.close()
    print("\n✅ 调试完成")

if __name__ == '__main__':
    main()
