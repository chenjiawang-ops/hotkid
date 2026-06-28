#!/usr/bin/env python3
"""测试：PDD是否展示二维码？纯诊断"""
import os, sys, time, json, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

with sync_playwright() as p:
    # 使用 launch() 而非 launch_persistent_context
    # 这样可以更容易地修改底层浏览器行为
    browser = p.chromium.launch(
        headless=False,
        args=[
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-blink-features=AutomationControlled",
        ],
    )
    
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
    )
    
    # 关键：在页面创建之前注入脚本，隐藏自动化特征
    context.add_init_script("""
        // 隐藏 webdriver 标志
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        // 模拟 Chrome 的 chrome 对象
        window.chrome = {runtime: {}};
        // 修改 plugins
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
        // 修改 permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
            Promise.resolve({state: Notification.permission}) :
            originalQuery(parameters)
        );
    """)
    
    page = context.new_page()
    
    print("=" * 60)
    print("PDD 二维码诊断（init_script 隐藏 webdriver）")
    print("=" * 60)
    
    # 导航前检测
    detection = page.evaluate("""() => ({
        webdriver: navigator.webdriver,
        plugins: navigator.plugins.length,
        chrome: typeof window.chrome,
    })""")
    print(f"导航前检测: {json.dumps(detection, ensure_ascii=False)}")
    
    # 导航
    page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(5000)
    
    # 截图
    page.screenshot(path="/tmp/pdd_stealth_test.png")
    print("截图: /tmp/pdd_stealth_test.png")
    print(f"URL: {page.url[:150]}")
    
    # 检测登录方式
    result = page.evaluate("""() => {
        const info = [];
        
        // 是否有扫码
        const qrBtns = document.querySelectorAll('[class*="qr"], button:has-text("扫码"), span:has-text("扫码"), div:has-text("扫码")');
        info.push('扫码相关元素: ' + qrBtns.length);
        
        // 是否有 SMS
        const smsEls = document.querySelectorAll('input[placeholder*="手机"], input[placeholder*="号码"], input[type="tel"]');
        info.push('SMS手机输入框: ' + smsEls.length);
        
        // 所有可见的交互按钮
        const allEls = document.querySelectorAll('button, [onclick], [class*="btn"]');
        const visibleBtns = [];
        allEls.forEach(el => {
            const rect = el.getBoundingClientRect();
            const text = (el.innerText || '').trim();
            if (rect.width > 40 && rect.height > 20 && text) {
                visibleBtns.push('[' + el.tagName + '] "' + text.substring(0, 50) + '"');
            }
        });
        info.push('可见按钮: ' + visibleBtns.join(' | '));
        
        // 页面文本
        info.push('页面文本(前300字): ' + (document.body?.innerText || '').substring(0, 300));
        
        return info.join('\\n');
    }""")
    print("\n页面分析:")
    print(result)
    
    # 尝试点击「扫码登录」(如果存在)
    found_qr = False
    for sel in [
        'button:has-text("扫码登录")', 'span:has-text("扫码登录")',
        'div:has-text("扫码")', 'a:has-text("扫码")',
        '[class*="qrcode"]', '.qr-code-box',
        'img[class*="qr"]', 
    ]:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=2000):
                text = el.inner_text(timeout=500).strip()
                print(f"\n找到扫码入口: {sel} (text=\"{text[:50]}\")")
                el.click(timeout=5000)
                page.wait_for_timeout(4000)
                page.screenshot(path="/tmp/pdd_qr_after_click.png")
                print(f"点击后截图: /tmp/pdd_qr_after_click.png")
                found_qr = True
                break
        except Exception:
            continue
    
    if not found_qr:
        print("\n❌ 未找到扫码入口！PDD确实没有展示二维码选项")
        print("   可能原因: 风控/Bot检测/区域限制")
    
    browser.close()
    print("\n✅ 诊断完成")
