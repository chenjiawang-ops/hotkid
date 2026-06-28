#!/usr/bin/env python3
"""
PDD 登录态诊断工具
检查当前是否有有效的PDD登录态，如果有就保存
"""
import sys
import os
import time

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright
from feishu_api import FeishuClient

def check_pdd_login_state():
    """检查PDD登录态"""
    print("=" * 60)
    print("  PDD 登录态诊断工具")
    print("=" * 60)

    user_data_dir = "/tmp/feishu_bot_playwright_pdd"
    chat_id = "oc_dca9df926dc6d8548845b7f382ff95a2"

    # 初始化飞书客户端
    print("\n1. 初始化飞书客户端...")
    from app import app
    feishu_client = FeishuClient(
        app.config['FEISHU_APP_ID'],
        app.config['FEISHU_APP_SECRET']
    )
    if not feishu_client.access_token:
        print("  ❌ 飞书客户端初始化失败")
        return False
    print("  ✅ 飞书连接成功")

    with sync_playwright() as p:
        # 启动浏览器（使用已有的user_data_dir）
        print(f"\n2. 启动 Playwright 浏览器（使用 {user_data_dir}）...")

        # 检查是否有 storage_state.json
        state_path = os.path.join(user_data_dir, "storage_state.json")
        if os.path.exists(state_path):
            print(f"  ✅ 找到 storage_state.json，将加载已保存的登录态")
            context = p.chromium.launch_persistent_context(
                user_data_dir,
                headless=True,
                state=state_path,
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
            )
        else:
            print(f"  ⚠️ 未找到 storage_state.json，将启动新会话")
            context = p.chromium.launch_persistent_context(
                user_data_dir,
                headless=True,
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
            )

        page = context.pages[0] if context.pages else context.new_page()

        # 访问PDD商品页，检查是否需要登录
        test_url = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
        print(f"\n3. 访问测试商品页...")
        print(f"  URL: {test_url}")

        try:
            page.goto(test_url, timeout=30000)
            page.wait_for_timeout(3000)

            current_url = page.url
            print(f"  ✅ 页面加载完成")
            print(f"  📍 当前 URL: {current_url}")

            # 检查是否需要登录
            from crawlers.pdd.pdd_login_handler import PDDLoginHandler
            handler = PDDLoginHandler(page, user_data_dir, chat_id, feishu_client)

            if handler.is_on_login_page():
                print(f"\n  ❌ 当前在登录页，需要重新登录")
                print(f"\n4. 启动二维码登录流程...")

                # 生成二维码
                qr_path = handler.capture_qr_code()
                if qr_path:
                    print(f"  ✅ 二维码已生成: {qr_path}")
                    handler.send_qr_to_feishu(qr_path)
                    print(f"  📱 请在飞书群中扫码登录...")

                    # 等待扫码
                    if handler.poll_for_login():
                        print(f"\n  ✅ 登录成功！")
                        handler.save_storage_state()
                        print(f"  💾 登录态已保存")
                        return True
                    else:
                        print(f"\n  ❌ 登录超时")
                        return False
                else:
                    print(f"  ❌ 二维码生成失败")
                    return False
            else:
                print(f"\n  ✅ 不在登录页，可能已登录！")
                print(f"\n4. 检测登录态...")

                # 检测Cookie
                cookies = page.context.cookies()
                cookie_names = [c['name'] for c in cookies]
                print(f"  🔍 Cookie 数量: {len(cookies)}")
                print(f"  🔍 关键 Cookie: {[c['name'] for c in cookies if c['name'] in ['pdd_user_id', 'PDD_USER_ID', 'pdd_user_uin', 'uin', 'pdd_token', 'api_uid']]}")

                # 检测页面是否显示用户信息
                try:
                    body_text = page.evaluate("() => document.body ? document.body.innerText.substring(0, 5000) : ''")
                    if '我的订单' in body_text or '个人中心' in body_text or '退出登录' in body_text:
                        print(f"  ✅ 页面检测到已登录状态")
                        print(f"\n  🎉 登录态有效！")
                        print(f"\n5. 保存登录态...")
                        handler.save_storage_state()
                        print(f"  💾 登录态已保存")
                        return True
                except Exception as e:
                    print(f"  ⚠️ 检测页面状态失败: {e}")

                # 尝试访问个人中心
                print(f"\n5. 尝试访问个人中心...")
                page.goto("https://mobile.yangkeduo.com/personal.html", timeout=15000)
                page.wait_for_timeout(3000)

                if not handler.is_on_login_page():
                    print(f"  ✅ 可以访问个人中心，登录态有效！")
                    handler.save_storage_state()
                    print(f"  💾 登录态已保存")
                    return True
                else:
                    print(f"  ❌ 无法访问个人中心，登录态无效")
                    return False

        except Exception as e:
            print(f"\n  ❌ 诊断异常: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            context.close()

if __name__ == "__main__":
    success = check_pdd_login_state()
    if success:
        print("\n" + "=" * 60)
        print("  ✅ 诊断完成：登录态有效并已保存")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("  ❌ 诊断完成：需要重新登录")
        print("=" * 60)
