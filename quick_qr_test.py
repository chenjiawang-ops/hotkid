#!/usr/bin/env python3
"""
快速测试 PDD 二维码截图 - 简化版
"""
import os, sys, time, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, os.path.dirname(__file__))
from crawlers.taobao.browser_manager import BrowserManager
from crawlers.pdd.pdd_login_handler import PDDLoginHandler

user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd_qr2")
browser = BrowserManager(headless=True, user_data_dir=user_data_dir)
page = browser.start()
page.set_viewport_size({"width": 414, "height": 896})
page.set_extra_http_headers({"User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"})

# 加载 + 切换扫码 + 关闭弹窗
url = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
print(f"1. 加载: {url[:50]}")
page.goto(url, wait_until="domcontentloaded", timeout=30000)
page.wait_for_timeout(3000)

handler = PDDLoginHandler(page, user_data_dir)
handler.is_on_login_page()

print("2. 切换扫码登录...")
handler._switch_to_qr_login()

print("3. 关闭弹窗...")
handler._dismiss_security_popup()
page.wait_for_timeout(2000)

print("4. 尝试截图二维码元素...")
qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_element.png")
found = False
for sel in PDDLoginHandler.QR_CODE_SELECTORS:
    try:
        el = page.locator(sel).first
        if el.count() > 0 and el.is_visible(timeout=2000):
            el.screenshot(path=qr_path)
            sz = os.path.getsize(qr_path)
            print(f"   ✅ {sel} → {qr_path} ({sz} bytes)")
            found = True
            break
    except Exception as e:
        continue

if not found:
    print("   ❌ 所有选择器均失败，截取整页")
    qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_fullpage.png")
    page.screenshot(path=qr_path)
    print(f"   整页截图: {qr_path}")

browser.close()
print("✅ 完成")
