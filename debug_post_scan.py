#!/usr/bin/env python3
"""诊断：扫码后 PDD 页面的实际状态"""
import os, sys, time
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

USER_DATA_DIR = "/tmp/feishu_bot_pdd_persistent_v2"

with sync_playwright() as p:
    browser = p.chromium.launch_persistent_context(
        USER_DATA_DIR,
        headless=False,
        viewport={'width': 390, 'height': 844},
        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
        args=['--no-sandbox', '--disable-setuid-sandbox'],
    )
    page = browser.pages[0] if browser.pages else browser.new_page()
    
    # 检查当前 URL
    print(f"当前 URL: {page.url}")
    
    # 如果没有打开商品页，导航过去
    if 'yangkeduo' not in page.url:
        print("导航到 PDD 商品页...")
        page.goto('https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT', wait_until='domcontentloaded', timeout=30000)
        page.wait_for_timeout(3000)
        print(f"导航后 URL: {page.url}")
    
    # 截图
    screenshot_path = "/tmp/pdd_post_scan_debug.png"
    page.screenshot(path=screenshot_path, full_page=False)
    print(f"截图: {screenshot_path}")
    
    # 分析 DOM
    result = page.evaluate("""() => {
        const info = [];
        info.push('URL: ' + window.location.href);
        info.push('Title: ' + document.title);
        info.push('');
        
        // 检查登录相关元素
        const loginIndicators = document.querySelectorAll(
            '[class*="login"], [class*="Login"], #login, ' +
            'button:has-text("登录"), a:has-text("登录"), ' +
            'button:has-text("登陆"), a:has-text("登陆"), ' +
            '[class*="qrcode"], [class*="qr-code"], [class*="qr_code"], ' +
            '.qr-code-box, img[class*="qr"]'
        );
        info.push('=== 登录相关元素 (' + loginIndicators.length + ' 个) ===');
        loginIndicators.forEach(el => {
            const rect = el.getBoundingClientRect();
            info.push(`tag=${el.tagName} class="${el.className}" visible=${rect.width>0&&rect.height>0} size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} text="${(el.innerText||'').substring(0,50)}"`);
        });
        
        // 检查商品相关元素
        const productIndicators = document.querySelectorAll(
            '[class*="goods"], [class*="product"], [class*="detail"], ' +
            'h1, .price, [class*="price"], .title, [class*="title"], ' +
            '[class*="comment"], [class*="review"], .evaluate'
        );
        info.push('=== 商品相关元素 (' + productIndicators.length + ' 个) ===');
        productIndicators.forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 0 && rect.height > 0) {
                info.push(`tag=${el.tagName} class="${el.className}" size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} text="${(el.innerText||'').substring(0,80)}"`);
            }
        });
        
        // 检查所有可见的大文本区域
        const allDivs = document.querySelectorAll('div, section, span');
        const textBlocks = [];
        allDivs.forEach(el => {
            const rect = el.getBoundingClientRect();
            const text = (el.innerText || '').trim();
            if (rect.width > 100 && rect.height > 20 && text.length > 10 && text.length < 200) {
                textBlocks.push(text);
            }
        });
        info.push('=== 可见文本块 (前10个) ===');
        textBlocks.slice(0, 10).forEach(t => info.push('  "' + t + '"'));
        
        return info.join('\\n');
    }""")
    print(result)
    
    browser.close()
    print("\n✅ 诊断完成")
