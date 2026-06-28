#!/usr/bin/env python3
"""
PDD 登录可视化调试 - 非headless模式
实时观察页面变化，找到登录检测失败的原因
"""
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright
from feishu_api import FeishuClient

def debug_pdd_login_visual():
    print("=" * 60)
    print("  PDD 登录可视化调试（非headless模式）")
    print("=" * 60)
    print("\n📝 浏览器窗口将打开，请观察页面变化")
    print("📝 扫码后，观察控制台输出的检测结果\n")

    user_data_dir = "/tmp/feishu_bot_playwright_pdd"
    chat_id = "oc_dca9df926dc6d8548845b7f382ff95a2"

    # 初始化飞书客户端
    print("1. 初始化飞书客户端...")
    # 从环境变量或配置文件读取
    import json
    config_path = os.path.join(os.path.dirname(__file__), 'feishu_config.json')
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config = json.load(f)
        feishu_client = FeishuClient(
            app_id=config.get('app_id'),
            app_secret=config.get('app_secret')
        )
    else:
        # 直接使用app.py中的配置
        from app import app as flask_app
        feishu_client = FeishuClient(
            app_id=flask_app.config.get('FEISHU_APP_ID'),
            app_secret=flask_app.config.get('FEISHU_APP_SECRET')
        )
    
    if not feishu_client.access_token:
        print("  ❌ 飞书客户端初始化失败")
        return False
    print("  ✅ 飞书连接成功")

    with sync_playwright() as p:
        # 非headless模式启动
        print("\n2. 启动浏览器（非headless模式，您将看到浏览器窗口）...")
        context = p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False,  # 关键：非headless
            slow_mo=100,     # 慢速执行，方便观察
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
        )
        page = context.pages[0] if context.pages else context.new_page()

        # 打开登录页
        print("\n3. 打开PDD登录页...")
        page.goto("https://mobile.yangkeduo.com/login.html", timeout=30000)
        page.wait_for_timeout(3000)
        print(f"  ✅ 页面加载完成: {page.url}")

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
        qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_debug.png")

        try:
            # 尝试截图二维码元素
            qr_img = page.locator('img[class*="qr-code"]').first
            if qr_img.count() > 0:
                qr_img.screenshot(path=qr_path)
                print(f"  ✅ 二维码已截图: {qr_path}")
            else:
                # 截取整页
                page.screenshot(path=qr_path)
                print(f"  ✅ 页面已截图: {qr_path}")
        except Exception as e:
            page.screenshot(path=qr_path)
            print(f"  ✅ 页面已截图（备用）: {qr_path}")

        # 发送到飞书
        feishu_client.send_text_message(
            chat_id,
            "⚠️ 【调试模式】请用拼多多 APP 扫描下方二维码\n浏览器窗口已打开，请观察页面变化"
        )
        image_key = feishu_client.upload_image(qr_path)
        if image_key:
            feishu_client.send_image_message(chat_id, image_key)
            print("  ✅ 二维码已发送到飞书群")

        # 开始轮询检测登录
        print("\n6. 开始检测登录状态（请扫码...）")
        print("  🔍 每2秒检查一次，按 Ctrl+C 可手动停止\n")

        max_wait = 120
        deadline = time.time() + max_wait
        poll_count = 0

        while time.time() < deadline:
            poll_count += 1
            elapsed = int(time.time() - (deadline - max_wait))

            try:
                current_url = (page.url or "").lower()

                # 清除控制台输出（每10次清除一次）
                if poll_count % 10 == 0:
                    os.system('clear' if os.name == 'posix' else 'cls')
                    print("=" * 60)
                    print(f"  检测中... 已等待 {elapsed}s / {max_wait}s")
                    print("=" * 60)

                # 检测1: URL变化
                if 'login' not in current_url and ('goods' in current_url or 'home' in current_url or 'personal' in current_url):
                    print(f"\n  ✅ 检测1: URL已跳转到非登录页！")
                    print(f"  ✅ 新URL: {page.url}")
                    print(f"\n  🎉 登录成功！正在保存登录态...")
                    context.storage_state(path=os.path.join(user_data_dir, "storage_state.json"))
                    print(f"  💾 登录态已保存！")
                    feishu_client.send_text_message(chat_id, "✅ 调试模式：登录成功！登录态已保存")
                    return True

                # 检测2: Cookie
                cookies = context.cookies()
                cookie_names = [c['name'] for c in cookies]
                key_cookies = ['pdd_user_id', 'PDD_USER_ID', 'pdd_user_uin', 'uin']
                found_key = [c for c in key_cookies if c in cookie_names]

                if found_key and poll_count % 5 == 0:
                    print(f"  🔍 检测2: 发现关键Cookie: {found_key}")

                # 检测3: 页面文本
                try:
                    body_text = page.evaluate("() => document.body ? document.body.innerText.substring(0, 2000) : ''")
                    if '扫码成功' in body_text or '登录成功' in body_text:
                        print(f"\n  ✅ 检测3: 页面显示登录成功文本！")
                        print(f"\n  🎉 登录成功！正在保存登录态...")
                        context.storage_state(path=os.path.join(user_data_dir, "storage_state.json"))
                        print(f"  💾 登录态已保存！")
                        feishu_client.send_text_message(chat_id, "✅ 调试模式：登录成功！登录态已保存")
                        return True
                except Exception:
                    pass

                # 实时输出（每10秒一次）
                if poll_count % 5 == 0:
                    print(f"  ⏱ {elapsed}s | URL: {current_url[:60]}")
                    print(f"  🔍 Cookie数量: {len(cookies)} | 关键: {found_key}")

            except Exception as e:
                if poll_count % 10 == 0:
                    print(f"  ⚠️ 检测异常: {e}")

            time.sleep(2)

        print("\n  ❌ 检测超时（120秒）")
        print("\n  📝 请检查浏览器窗口，告诉我页面显示了什么")
        print("  📝 如果已登录成功，我会手动保存登录态\n")

        # 等待用户确认
        input("  按 Enter 键退出（浏览器将关闭）...")

        return False

if __name__ == "__main__":
    try:
        debug_pdd_login_visual()
    except KeyboardInterrupt:
        print("\n\n  👋 用户中断")
    except Exception as e:
        print(f"\n\n  ❌ 异常: {e}")
        import traceback
        traceback.print_exc()
