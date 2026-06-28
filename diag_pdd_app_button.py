#!/usr/bin/env python3
"""诊断2：点击「打开拼多多APP」看是否出现二维码"""
import os, sys, time, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

USER_DATA_DIR = os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_diag_v2")
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        USER_DATA_DIR,
        headless=False,
        viewport={'width': 390, 'height': 844},
        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
        args=['--no-sandbox', '--disable-setuid-sandbox'],
    )
    page = context.pages[0] if context.pages else context.new_page()
    
    print("=" * 60)
    print("诊断2: 点击「打开拼多多APP」按钮")
    print("=" * 60)
    
    page.goto(PDD_URL, wait_until='domcontentloaded', timeout=30000)
    page.wait_for_timeout(4000)
    page.screenshot(path="/tmp/diag2_step0.png")
    print("Step 0: 初始页面截图 saved")
    
    # 尝试点击「打开拼多多APP」
    print("\n寻找「打开拼多多APP」按钮...")
    found = False
    for sel in [
        'span:has-text("打开拼多多APP")',
        'button:has-text("打开拼多多")',
        'div:has-text("打开拼多多APP")',
        'a:has-text("打开拼多多")',
        '.btn-text:has-text("打开")',
        '[class*="app"]:has-text("打开")',
    ]:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=2000):
                text = el.inner_text(timeout=500).strip()
                print(f"找到: {sel} text=\"{text[:80]}\"")
                el.click(timeout=5000)
                print("已点击!")
                found = True
                page.wait_for_timeout(5000)
                break
        except Exception as e:
            print(f"  尝试 {sel}: {e}")
            continue
    
    if not found:
        print("未找到「打开拼多多APP」可点击元素")
    
    # 截图点击后状态
    page.screenshot(path="/tmp/diag2_step1.png")
    print(f"\n点击后截图: /tmp/diag2_step1.png")
    print(f"URL: {page.url[:200]}")
    
    # 分析新页面
    result = page.evaluate("""() => {
        const info = [];
        info.push('URL: ' + window.location.href.substring(0, 200));
        info.push('Title: ' + document.title);
        info.push('');
        
        // 寻找二维码
        const qrEls = document.querySelectorAll('img[class*="qr"], canvas, .qr-code-box, [class*="qrcode"], [class*="qr_code"]');
        info.push('QR相关元素: ' + qrEls.length + ' 个');
        qrEls.forEach(el => {
            const rect = el.getBoundingClientRect();
            info.push(`  tag=${el.tagName} class="${el.className}" size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} src="${(el.src||'').substring(0,80)}"`);
        });
        
        // 所有可见按钮
        const btns = document.querySelectorAll('button, [role="button"], .btn, [class*="button"]');
        info.push('可见按钮:');
        btns.forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 30 && rect.height > 15) {
                info.push(`  [${el.tagName}] "${(el.innerText||'').substring(0,60)}" class="${el.className}"`);
            }
        });
        
        info.push('');
        info.push('页面文本 (前800字):');
        info.push((document.body?.innerText || '').substring(0, 800));
        
        return info.join('\\n');
    }""")
    print("\nDOM分析:")
    print(result)
    
    context.close()
    print("\n✅ 诊断2完成")
