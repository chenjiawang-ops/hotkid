"""
测试拼多多多种登录方式，看有没有扫码入口
"""
import asyncio
from playwright.async_api import async_playwright

URLS = [
    # 移动端商品页
    "https://mobile.yangkeduo.com/goods1.html?goods_id=361723630371",
    # 移动端首页
    "https://mobile.yangkeduo.com/",
    # PC版（如果有）
    "https://www.yangkeduo.com/",
    # 多多进宝
    "https://jinbao.pinduoduo.com/",
]


async def test_pages():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 414, "height": 896},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                       "Version/17.0 Mobile/15E148 Safari/604.1",
        )
        page = await context.new_page()

        for url in URLS:
            print(f"\n{'='*60}")
            print(f"🌐 {url}")
            try:
                resp = await page.goto(url, wait_until="networkidle", timeout=30000)
                print(f"   状态: {resp.status}")
            except Exception as e:
                print(f"   ❌ 异常: {e}")
                continue
            await page.wait_for_timeout(2000)

            final_url = page.url
            title = await page.title()
            is_login = "login" in final_url.lower()

            print(f"   最终 URL: {final_url[:100]}")
            print(f"   标题: {title}")
            print(f"   登录页: {is_login}")

            # 如果是登录页，检查有没有二维码
            if is_login:
                has_qr = await page.evaluate("""() => {
                    const html = document.body.innerText;
                    return html.includes('扫') || html.includes('码') || html.includes('二维');
                }""")
                # 查所有可见文字
                text = await page.evaluate("""() => document.body.innerText.substring(0, 500)""")
                print(f"   页面文字片段: {text[:200]}")
                print(f"   含扫码字样: {has_qr}")

                # 截图
                path = f"/tmp/pdd_login_{url.split('/')[2]}.png"
                await page.screenshot(path=path, full_page=True)
                print(f"   📸 {path}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_pages())
