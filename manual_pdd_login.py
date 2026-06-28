#!/usr/bin/env python3
"""
PDD 手动确认登录脚本
打开浏览器 -> 用户扫码 -> 手动确认 -> 保存登录态
"""
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright
from feishu_api import FeishuClient

def manual_pdd_login():
    print("=" * 60)
    print("  PDD 手动确认登录")
    print("=" * 60)
    print("\n📝 流程：")
    print("  1. 浏览器将打开（非headless模式）")
    print("  2. 请在浏览器中完成扫码登录")
    print("  3. 登录成功后，回到这里按回车")
    print("  4. 脚本将保存登录态\n")

    user_data_dir = "/tmp/feishu_bot_playwright_pdd"
    chat_id = "oc_dca9df926dc6d8548845b7f382ff95a2"

    # 初始化飞书客户端
    print("1. 初始化飞书客户端...")
    try:
        from app import app as flask_app
        feishu_client = FeishuClient(
            app_id=flask_app.config.get('FEISHU_APP_ID'),
            app_secret=flask_app.config.get('FEISHU_APP_SECRET')
        )
        if not feishu_client.access_token:
            print("  ⚠️ 飞书客户端初始化失败，将跳过飞书通知")
            feishu_client = None
        else:
            print("  ✅ 飞书连接成功")
    except Exception as e:
        print(f"  ⚠️ 飞书客户端初始化失败: {e}，将跳过飞书通知")
        feishu_client = None

    with sync_playwright() as p:
        # 非headless模式
        print("\n2. 启动浏览器（非headless模式）...")
        context = p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
        )
        page = context.pages[0] if context.pages else context.new_page()

        # 打开登录页
        print("\n3. 打开PDD登录页...")
        page.goto("https://mobile.yangkeduo.com/login.html", timeout=30000)
        page.wait_for_timeout(3000)

        # 尝试切换到扫码登录
        print("\n4. 尝试切换到扫码登录模式...")
        try:
            qr_btn = page.locator('span:has-text("扫码登录")').first
            if qr_btn.count() > 0 and qr_btn.is_visible(timeout=2000):
                qr_btn.click()
                print("  ✅ 已点击「扫码登录」")
                page.wait_for_timeout(2000)
        except Exception as e:
            print(f"  ⚠️ 切换扫码登录失败: {e}")

        # 截取二维码并发送到飞书
        print("\n5. 截取二维码并发送到飞书群...")
        import tempfile
        qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_manual.png")

        try:
            qr_img = page.locator('img[class*="qr-code"]').first
            if qr_img.count() > 0:
                qr_img.screenshot(path=qr_path)
            else:
                page.screenshot(path=qr_path)
            print(f"  ✅ 二维码/页面已截图: {qr_path}")
        except Exception:
            page.screenshot(path=qr_path)
            print(f"  ✅ 页面已截图: {qr_path}")

        if feishu_client:
            try:
                feishu_client.send_text_message(
                    chat_id,
                    "⚠️ 请用拼多多 APP 扫描下方二维码登陆\n（手动确认模式）"
                )
                image_key = feishu_client.upload_image(qr_path)
                if image_key:
                    feishu_client.send_image_message(chat_id, image_key)
                    print("  ✅ 二维码已发送到飞书群")
            except Exception as e:
                print(f"  ⚠️ 发送飞书消息失败: {e}")

        # 等待用户手动确认
        print("\n" + "=" * 60)
        print("  📱 请在浏览器窗口中完成扫码登录")
        print("  📱 登录成功后，回到这里按回车键")
        print("=" * 60 + "\n")
        input("  按回车键确认登录已完成...")

        # 用户确认后，保存登录态
        print("\n6. 保存登录态...")
        try:
            state_path = os.path.join(user_data_dir, "storage_state.json")
            context.storage_state(path=state_path)
            print(f"  ✅ 登录态已保存: {state_path}")

            # 验证登录态
            print("\n7. 验证登录态...")
            cookies = context.cookies()
            cookie_names = [c['name'] for c in cookies]
            key_cookies = ['pdd_user_id', 'PDD_USER_ID', 'pdd_user_uin', 'uin', 'pdd_token']
            found = [c for c in key_cookies if c in cookie_names]

            if found:
                print(f"  ✅ 发现关键Cookie: {found}")
                print(f"  ✅ 登录态有效！")
            else:
                print(f"  ⚠️ 未找到关键Cookie，登录态可能无效")
                print(f"  🔍 所有Cookie: {cookie_names[:10]}...")

            # 尝试访问商品页验证
            print("\n8. 尝试访问商品页验证...")
            page.goto("https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT", timeout=15000)
            page.wait_for_timeout(3000)

            current_url = page.url
            if 'login' not in current_url.lower():
                print(f"  ✅ 可以访问商品页，登录态有效！")
                print(f"  📍 URL: {current_url}")
            else:
                print(f"  ❌ 仍跳转到登录页，登录态无效")
                print(f"  📍 URL: {current_url}")

        except Exception as e:
            print(f"  ❌ 保存登录态失败: {e}")
            import traceback
            traceback.print_exc()

        print("\n" + "=" * 60)
        print("  完成！浏览器将在 5 秒后关闭")
        print("=" * 60)
        time.sleep(5)
        context.close()

if __name__ == "__main__":
    try:
        manual_pdd_login()
    except KeyboardInterrupt:
        print("\n\n  👋 用户中断")
    except Exception as e:
        print(f"\n\n  ❌ 异常: {e}")
        import traceback
        traceback.print_exc()
