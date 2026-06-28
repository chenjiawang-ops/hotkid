#!/usr/bin/env python3
"""最终诊断：PDD 页面到底展示了什么（修复 JS 错误）"""
import os, sys, time, json, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=False,
        args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-blink-features=AutomationControlled"],
    )
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
    )
    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        window.chrome = {runtime: {}};
        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
    """)
    page = context.new_page()
    
    print("=" * 60)
    print("PDD 页面最终诊断")
    print("=" * 60)
    
    page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(5000)
    
    page.screenshot(path="/tmp/pdd_final_diag.png")
    print("截图: /tmp/pdd_final_diag.png")
    print(f"URL: {page.url[:200]}\n")
    
    # JS 分析（只用标准选择器）
    result = page.evaluate("""() => {
        const info = [];
        
        // 所有按钮和可点击元素
        const buttons = document.querySelectorAll('button, [onclick], [role="button"], [class*="btn-"],[class*="btn "], div.btn, span.btn');
        info.push('=== 可见按钮/交互元素 ===');
        buttons.forEach(el => {
            const rect = el.getBoundingClientRect();
            const text = (el.innerText || el.value || '').trim();
            if (rect.width > 30 && rect.height > 15 && text) {
                info.push('  [' + el.tagName + '] "' + text.substring(0,60) + '" class="' + (el.className||'').substring(0,60) + '"');
            }
        });
        
        // 所有 input
        const inputs = document.querySelectorAll('input');
        info.push('=== 输入框 ===');
        inputs.forEach(el => {
            const rect = el.getBoundingClientRect();
            info.push('  type=' + el.type + ' placeholder="' + (el.placeholder||'') + '" class="' + (el.className||'') + '" id="' + (el.id||'') + '" visible=' + (rect.width>0));
        });
        
        // img 元素
        const imgs = document.querySelectorAll('img');
        info.push('=== 图片 ===');
        imgs.forEach((el,i) => {
            const rect = el.getBoundingClientRect();
            info.push('  img[' + i + '] size=' + rect.width.toFixed(0) + 'x' + rect.height.toFixed(0) + ' src="' + (el.src||'').substring(0,100) + '"');
        });
        
        // 扫码相关
        info.push('=== 扫码相关 ===');
        const qr = document.querySelectorAll('[class*="qr"], [class*="QR"]');
        qr.forEach(el => {
            const rect = el.getBoundingClientRect();
            info.push('  tag=' + el.tagName + ' class="' + (el.className||'') + '" size=' + rect.width.toFixed(0) + 'x' + rect.height.toFixed(0));
        });
        
        // 完整页面文本
        info.push('=== 页面文本 ===');
        info.push((document.body?.innerText || '').substring(0, 500));
        
        return info.join('\\n');
    }""")
    print(result)
    
    # 现在用 Playwright 选择器找扫码
    print("\n=== 用 Playwright 选择器搜索 ===")
    for sel in [
        'button:has-text("扫码登录")',
        'span:has-text("扫码登录")',
        'div:has-text("扫码")',
        'a:has-text("扫码")',
        '[class*="qrcode"]',
        'img[class*="qr"]',
        '.qr-code-box',
        'button:has-text("扫码")',
        'span:has-text("扫码")',
    ]:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=500):
                text = el.inner_text(timeout=300).strip()
                print(f"  ✅ {sel}: \"{text[:60]}\"")
        except Exception:
            pass
    else:
        print("  (扫描完成)")
    
    browser.close()
    print("\n✅ 诊断完成")
