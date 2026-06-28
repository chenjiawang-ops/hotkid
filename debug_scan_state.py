#!/usr/bin/env python3
"""
Debug: 检测 PDD 扫码后页面变化
"""
import os, sys, time, tempfile

for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, os.path.dirname(__file__))

from crawlers.taobao.browser_manager import BrowserManager
from crawlers.pdd.pdd_login_handler import PDDLoginHandler

USER_DATA_DIR = os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_persistent")
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

def main():
    print("=" * 60)
    print("PDD 扫码后页面状态检测")
    print("=" * 60)

    browser = BrowserManager(headless=True, user_data_dir=USER_DATA_DIR)
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
    })

    print("\n1. 访问 PDD 页面...")
    page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)

    handler = PDDLoginHandler(page, USER_DATA_DIR)

    # 打印初始状态
    url = page.url
    title = page.title()
    is_login = handler.is_on_login_page()
    print(f"   初始 URL: {url[:120]}")
    print(f"   初始 Title: {title[:100]}")
    print(f"   是否登录页: {is_login}")

    if is_login:
        print("\n2. 切换到扫码登录 + 关闭弹窗...")
        handler._switch_to_qr_login()
        handler._dismiss_security_popup()
        page.wait_for_timeout(2000)

        # 截取当前状态
        page.screenshot(path=os.path.join(tempfile.gettempdir(), "pdd_before_scan.png"))
        print("   ✅ 已截取扫码前状态")

        # 检查二维码元素
        print("\n3. 检查二维码元素...")
        qr_info = page.evaluate("""() => {
            const qrEls = document.querySelectorAll('[class*="qr"]');
            const results = [];
            qrEls.forEach((el, i) => {
                const rect = el.getBoundingClientRect();
                results.push({
                    index: i,
                    tag: el.tagName,
                    className: el.className,
                    visible: rect.width > 0 && rect.height > 0,
                    size: `${Math.round(rect.width)}x${Math.round(rect.height)}`,
                    src: el.tagName === 'IMG' ? (el.src||'').substring(0,100) : 'N/A'
                });
            });
            return results;
        }""")
        for qr in qr_info:
            print(f"   [{qr['index']}] <{qr['tag']}> class='{qr['className']}' size={qr['size']} visible={qr['visible']} src='{qr['src']}'")

        print("\n4. 开始检测循环（每 3 秒检测一次，共 20 轮）...")
        print("   请扫码后观察输出变化...")

        prev_url = url
        for i in range(20):
            time.sleep(3)
            current_url = page.url
            current_title = page.title()
            is_still_login = handler.is_on_login_page()

            # 检查页面变化
            changes = []

            if current_url != prev_url:
                changes.append(f"URL 变化: {current_url[:100]}")
                prev_url = current_url

            # JS 检查页面关键元素
            page_state = page.evaluate("""() => {
                // 检查是否有"登录成功"文本
                const bodyText = document.body ? document.body.innerText.substring(0, 500) : '';
                const hasLoginSuccess = bodyText.includes('登录成功') || bodyText.includes('登陆成功');
                
                // 检查 QR code 元素
                const qrImg = document.querySelector('img[class*="qr"]');
                const qrSrc = qrImg ? (qrImg.src||'').substring(0,100) : '';
                
                // 检查是否有商品内容
                const hasProductContent = bodyText.length > 200 && !bodyText.includes('登录') && !bodyText.includes('登陆');
                
                return {hasLoginSuccess, qrSrc, hasProductContent, title: document.title};
            }""")

            if page_state['hasLoginSuccess']:
                changes.append("检测到'登录成功'文本！")

            # 打印状态
            print(f"   [{i+1:2d}] URL匹配登录页={is_still_login} | 登录成功文本={page_state['hasLoginSuccess']} | 商品内容={page_state['hasProductContent']}")

            if changes:
                for c in changes:
                    print(f"      >>> {c}")

            # 如果检测到登录成功，截取页面
            if page_state['hasLoginSuccess'] or not is_still_login:
                page.screenshot(path=os.path.join(tempfile.gettempdir(), "pdd_after_scan.png"))
                print(f"   ✅ 已截取登录后状态")

                # 尝试获取完整页面内容
                body = page.evaluate("() => document.body ? document.body.innerText.substring(0, 800) : 'NO BODY'")
                print(f"\n📄 登录后页面内容 (前800字符):")
                print(body)
                break

    # 检查登录状态是否被保存
    print("\n5. 检查 cookie 保存状态...")
    state_path = os.path.join(USER_DATA_DIR, "pdd_storage_state.json")
    if os.path.exists(state_path):
        import json
        with open(state_path) as f:
            state = json.load(f)
        cookies = state.get('cookies', [])
        print(f"   已保存 {len(cookies)} 个 cookies")
        for c in cookies:
            print(f"     {c.get('domain','?')}: {c.get('name','?')}={c.get('value','?')[:30]}")
    else:
        print("   未找到保存文件")

    browser.close()

if __name__ == '__main__':
    main()
