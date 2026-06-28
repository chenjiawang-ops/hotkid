#!/usr/bin/env python3
"""诊断：点击「手机登录」后 PDD 页面实际展示什么"""
import os, sys, time, json, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

USER_DATA_DIR = os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_diag_v1")
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        USER_DATA_DIR,
        headless=False,
        viewport={'width': 390, 'height': 844},
        user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1',
        args=[
            '--no-sandbox',
            '--disable-setuid-sandbox',
        ],
    )
    page = context.pages[0] if context.pages else context.new_page()
    
    print("=" * 60)
    print("PDD 登录页诊断 — 点击「手机登录」后状态")
    print("=" * 60)
    
    # 1. 导航
    print("\n[1] 导航到 PDD...")
    page.goto(PDD_URL, wait_until='domcontentloaded', timeout=30000)
    page.wait_for_timeout(4000)
    print(f"    URL: {page.url[:120]}")
    page.screenshot(path="/tmp/diag_step1_initial.png")
    print(f"    截图: /tmp/diag_step1_initial.png")
    
    # 2. 尝试点击「手机登录」
    print("\n[2] 寻找「手机登录」按钮...")
    for sel in [
        'button:has-text("手机登录")',
        '.login-btn:has-text("手机")',
        'div:has-text("手机登录")',
        'a:has-text("手机登录")',
        'span:has-text("手机登录")',
    ]:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=1500):
                text = el.inner_text(timeout=500).strip()
                print(f"    找到: {sel} text=\"{text}\"")
                el.click(timeout=5000)
                print(f"    已点击")
                page.wait_for_timeout(4000)
                break
        except Exception as e:
            continue
    else:
        print("    未找到「手机登录」按钮！")
    
    # 3. 截图
    page.screenshot(path="/tmp/diag_step2_after_click.png")
    print(f"\n[3] 点击后截图: /tmp/diag_step2_after_click.png")
    print(f"    URL: {page.url[:150]}")
    print(f"    Title: {page.title()}")
    
    # 4. DOM 详细分析
    print("\n[4] DOM 分析:")
    result = page.evaluate("""() => {
        const info = [];
        info.push('=== 页面标题 ===');
        info.push(document.title);
        
        info.push('=== URL ===');
        info.push(window.location.href.substring(0, 200));
        
        info.push('=== 所有可见交互元素 ===');
        const interactive = document.querySelectorAll('button, a, input, [onclick], [class*="btn"], [class*="button"]');
        const seen = new Set();
        interactive.forEach(el => {
            const rect = el.getBoundingClientRect();
            if (rect.width > 20 && rect.height > 10) {
                const text = (el.innerText || el.value || el.placeholder || '').trim();
                const key = el.tagName + ':' + text.substring(0, 30);
                if (!seen.has(key) && text) {
                    seen.add(key);
                    info.push(`[${el.tagName}] "${text.substring(0, 60)}" class="${el.className}" size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)}`);
                }
            }
        });
        
        info.push('=== 所有 img 元素 ===');
        document.querySelectorAll('img').forEach((img, i) => {
            const rect = img.getBoundingClientRect();
            const src = (img.src || '').substring(0, 100);
            info.push(`img[${i}]: visible=${rect.width>0&&rect.height>0} size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} src="${src}"`);
        });
        
        info.push('=== 所有 canvas 元素 ===');
        document.querySelectorAll('canvas').forEach((c, i) => {
            const rect = c.getBoundingClientRect();
            info.push(`canvas[${i}]: size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} class="${c.className}"`);
        });
        
        info.push('=== 含 qr/code/scan 的元素 ===');
        document.querySelectorAll('[class*="qr"],[class*="code"],[class*="scan"],[id*="qr"],[id*="code"],[id*="scan"]').forEach(el => {
            const rect = el.getBoundingClientRect();
            info.push(`tag=${el.tagName} class="${el.className}" id="${el.id}" size=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} visible=${rect.width>0}`);
        });
        
        info.push('=== 页面文本前500字 ===');
        info.push((document.body?.innerText || '').substring(0, 500));
        
        return info.join('\\n');
    }""")
    print(result)
    
    # 5. 尝试寻找和点击「扫码登录」
    print("\n[5] 寻找「扫码登录」...")
    for sel in [
        'button:has-text("扫码登录")',
        '.login-tab:has-text("扫码登录")',
        'div:has-text("扫码登录")',
        '[data-tab="qrcode"]',
        '.tab-qrcode',
        '.qrcode-tab',
        'a:has-text("扫码")',
        'span:has-text("扫码登录")',
        'button:has-text("扫码")',
        'div:has-text("扫码")',
        '[class*="qrcode"]',
        '[class*="qr" i]',
        '[class*="scan" i]',
    ]:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=1000):
                text = el.inner_text(timeout=500).strip()
                print(f"    找到:「{text}」 via {sel}")
                el.click(timeout=3000)
                page.wait_for_timeout(3000)
                break
        except Exception:
            continue
    else:
        print("    未找到扫码登录入口！可能被风控了")
    
    # 6. 最终截图
    page.screenshot(path="/tmp/diag_step3_final.png")
    print(f"\n[6] 最终截图: /tmp/diag_step3_final.png")
    print(f"    最终 URL: {page.url[:150]}")
    
    # 7. 最终 DOM
    final_text = page.evaluate("() => (document.body?.innerText || '').substring(0, 1000)")
    print(f"\n[7] 最终页面文本:")
    print(final_text)
    
    context.close()
    print("\n✅ 诊断完成")
