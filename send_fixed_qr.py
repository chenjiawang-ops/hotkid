#!/usr/bin/env python3
"""
发送修复后的 PDD 二维码到飞书群
"""
import os, sys, time, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, os.path.dirname(__file__))

from feishu_api import FeishuClient
from crawlers.taobao.browser_manager import BrowserManager
from crawlers.pdd.pdd_login_handler import PDDLoginHandler

CHAT_ID = "oc_dca9df926dc6d8548845b7f382ff95a2"

def main():
    print("=" * 60)
    print("  发送修复后的 PDD 二维码")
    print("=" * 60)

    # 1. 初始化飞书
    print("\n1. 连接飞书...")
    feishu_client = FeishuClient(
        os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0'),
        os.getenv('FEISHU_APP_SECRET', '')
    )
    if not feishu_client.get_access_token():
        print("❌ 飞书连接失败")
        return
    print("   ✅ 飞书连接成功")

    # 2. 发送提示
    feishu_client.send_text_message(
        CHAT_ID,
        "🔄 已修复二维码截图，请用拼多多 APP 扫描（修复了图片清晰度问题）\n"
        "⏰ 请在 120 秒内完成扫码"
    )
    print("   ✅ 发送提示消息")

    # 3. 启动浏览器获取二维码
    print("\n2. 获取 PDD 二维码...")
    user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd_v2")
    browser = BrowserManager(headless=True, user_data_dir=user_data_dir)
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})
    page.set_extra_http_headers({"User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"})

    url = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
    page.goto(url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)

    handler = PDDLoginHandler(page, user_data_dir)
    handler._switch_to_qr_login()
    handler._dismiss_security_popup()
    page.wait_for_timeout(2000)

    # 4. 截图二维码
    qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_fixed.png")
    found = False
    for sel in PDDLoginHandler.QR_CODE_SELECTORS:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=2000):
                el.screenshot(path=qr_path)
                sz = os.path.getsize(qr_path)
                print(f"   ✅ 二维码截图成功: {sz} bytes")
                found = True
                break
        except:
            continue

    if not found:
        print("   ⚠️ 使用整页截图")
        qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_full.png")
        page.screenshot(path=qr_path)

    browser.close()

    # 5. 发送二维码
    print("\n3. 发送二维码到飞书群...")
    image_key = feishu_client.upload_image(qr_path)
    if image_key:
        feishu_client.send_image_message(CHAT_ID, image_key)
        print("   ✅ 二维码已发送到飞书群")

    # 6. 等待登录
    print("\n4. 等待扫码 (120秒)...")
    print("   ⏳ 请在飞书查看二维码并扫码...")

    # 重启浏览器等待登录
    print("   🌐 重新连接检测登录状态...")
    browser2 = BrowserManager(headless=True, user_data_dir=user_data_dir)
    page2 = browser2.start()
    page2.set_viewport_size({"width": 414, "height": 896})
    page2.set_extra_http_headers({"User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"})
    page2.goto(url, wait_until="domcontentloaded", timeout=30000)

    handler2 = PDDLoginHandler(page2, user_data_dir, chat_id=CHAT_ID, feishu_client=feishu_client)
    if handler2.is_on_login_page():
        success = handler2.poll_for_login(poll_interval=2.0)
        if success:
            handler2.save_storage_state()
            print("   ✅ 登录成功，已保存 cookie")
        else:
            print("   ❌ 登录超时")
            feishu_client.send_text_message(CHAT_ID, "❌ 登录超时，请重新尝试")
    else:
        print("   ✅ 检测到已登录（cookie 有效）")

    browser2.close()
    print("\n✅ 完成")

if __name__ == '__main__':
    main()
