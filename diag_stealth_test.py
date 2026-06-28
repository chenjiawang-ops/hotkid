#!/usr/bin/env python3
"""诊断3：检测浏览器是否被标记为自动化，尝试 stealth 绕过"""
import os, sys, time, json, tempfile
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, '.')

from playwright.sync_api import sync_playwright

PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"

# 尝试 3 种不同的配置
configs = [
    {
        "name": "默认配置（无stealth）",
        "user_data_dir": os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_test1"),
        "args": ["--no-sandbox", "--disable-setuid-sandbox"],
    },
    {
        "name": "禁用webdriver标志",
        "user_data_dir": os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_test2"),
        "args": [
            "--no-sandbox", "--disable-setuid-sandbox",
            "--disable-blink-features=AutomationControlled",
            "--disable-features=IsolateOrigins,site-per-process",
        ],
    },
    {
        "name": "完整stealth参数",
        "user_data_dir": os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_test3"),
        "args": [
            "--no-sandbox", "--disable-setuid-sandbox",
            "--disable-blink-features=AutomationControlled",
            "--disable-features=IsolateOrigins,site-per-process",
            "--disable-infobars",
            "--window-size=390,844",
            "--disable-dev-shm-usage",
            "--disable-accelerated-2d-canvas",
            "--no-first-run",
            "--no-zygote",
            "--disable-gpu",
        ],
    },
]

for cfg in configs:
    print("=" * 60)
    print(f"测试: {cfg['name']}")
    print("=" * 60)
    
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            cfg["user_data_dir"],
            headless=False,
            viewport={"width": 390, "height": 844},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1",
            args=cfg["args"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        
        # 修改 navigator.webdriver
        page.evaluate("""() => {
            Object.defineProperty(navigator, 'webdriver', {get: () => false});
            // 修改 plugins 数组长度（真实浏览器 > 0）
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3]});
            // 修改 languages
            Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
        }""")
        
        # 检查detection状态
        detection = page.evaluate("""() => ({
            webdriver: navigator.webdriver,
            plugins: navigator.plugins.length,
            languages: navigator.languages,
            hardwareConcurrency: navigator.hardwareConcurrency,
            platform: navigator.platform,
            vendor: navigator.vendor,
        })""")
        print(f"指纹检测: {json.dumps(detection, ensure_ascii=False)}")
        
        # 导航到PDD
        page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(5000)
        
        # 分析页面
        has_qr = page.evaluate("""() => {
            const qrEls = document.querySelectorAll(
                'img[class*="qr"], canvas, .qr-code-box, [class*="qrcode"], [class*="qr_code"], ' +
                'button:has-text("扫码"), span:has-text("扫码"), div:has-text("扫码")'
            );
            return qrEls.length;
        }""")
        
        has_sms = page.evaluate("""() => {
            const inputs = document.querySelectorAll('input[type="tel"], input[placeholder*="手机"], input[placeholder*="号码"]');
            return inputs.length;
        }""")
        
        page_text = page.evaluate("() => (document.body?.innerText || '').substring(0, 300)")
        
        print(f"页面含QR/SMS: QR={has_qr} SMS输入框={has_sms}")
        print(f"页面文本: {page_text[:200]}")
        
        # 尝试找扫码
        found_qr = False
        for sel in [
            'button:has-text("扫码登录")', 'span:has-text("扫码登录")',
            'div:has-text("扫码登录")', 'a:has-text("扫码")',
            'img[class*="qr-code"]', '.qr-code-box',
        ]:
            try:
                el = page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1000):
                    print(f"  ✅ 找到扫码入口: {sel}")
                    found_qr = True
                    break
            except Exception:
                continue
        
        if not found_qr:
            print(f"  ❌ 无扫码入口，被风控了")
        
        context.close()
        print()
