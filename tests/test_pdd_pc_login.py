"""
测试拼多多PC端登录页面是否有扫码选项
"""
import asyncio
from playwright.async_api import async_playwright


async def test_pc_login():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # PC 浏览器配置
        pc_context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        pc_page = await pc_context.new_page()

        # 尝试 PC 端商品页
        print("🖥️ PC端商品页...")
        await pc_page.goto("https://www.yangkeduo.com/goods.html?goods_id=361723630371",
                          wait_until="networkidle", timeout=30000)
        await pc_page.wait_for_timeout(2000)
        print(f"   URL: {pc_page.url}")
        print(f"   标题: {await pc_page.title()}")

        # 检查页面内容
        page_text = await pc_page.evaluate("""() => {
            const text = document.body.innerText;
            return {
                has_login: text.includes('登录') || text.includes('Login'),
                has_qr: text.includes('二维码') || text.includes('扫码') || text.includes('QR'),
                has_phone: text.includes('手机') || text.includes('短信'),
                sample: text.substring(0, 300),
            };
        }""")
        print(f"   含登录字样: {page_text['has_login']}")
        print(f"   含二维码/扫码: {page_text['has_qr']}")
        print(f"   含手机/短信: {page_text['has_phone']}")
        print(f"   页面文字: {page_text['sample'][:200]}")

        await pc_page.screenshot(path="/tmp/pdd_pc_page.png", full_page=True)
        print(f"   📸 /tmp/pdd_pc_page.png")

        # 如果跳登录页，截图看有没有二维码
        if "login" in pc_page.url.lower() or page_text['has_login']:
            print("\n📸 登录页特写...")
            # 尝试找二维码区域
            qr_img = await pc_page.query_selector('img[src*="qr"], .qrcode, [class*="qr"], [class*="code"]')
            if qr_img:
                print("   ✅ 发现二维码元素！")
                await qr_img.screenshot(path="/tmp/pdd_pc_qr.png")
                print("   📸 /tmp/pdd_pc_qr.png")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_pc_login())
