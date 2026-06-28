"""
测试拼多多页面在 Playwright headless 下能否正常渲染
"""
import asyncio
from playwright.async_api import async_playwright

PDD_GOODS_ID = "361723630371"  # 测试用商品ID
PDD_URL = f"https://mobile.yangkeduo.com/goods.html?goods_id={PDD_GOODS_ID}"


async def test_pdd_headless():
    async with async_playwright() as p:
        # 启动浏览器，模拟移动端
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 414, "height": 896},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                       "Version/17.0 Mobile/15E148 Safari/604.1",
        )
        page = await context.new_page()

        print(f"🌐 打开页面: {PDD_URL}")
        try:
            resp = await page.goto(PDD_URL, wait_until="networkidle", timeout=30000)
            print(f"   响应状态: {resp.status}")
        except Exception as e:
            print(f"   ❌ 页面加载异常: {e}")
            # 截图看看
            await page.screenshot(path="/tmp/pdd_headless_error.png", full_page=False)
            print(f"   📸 截图已保存: /tmp/pdd_headless_error.png")

        await page.wait_for_timeout(2000)

        # 检查是否跳转到登录页
        url = page.url
        title = await page.title()
        print(f"   最终 URL: {url}")
        print(f"   页面标题: {title}")

        is_login = "login" in url.lower()
        print(f"   是否跳到登录页: {is_login}")

        if is_login:
            print(f"\n🔐 确认：拼多多和淘宝一样，未登录直接跳登录页")
        else:
            # 页面正常渲染，看看有没有图片
            print(f"\n✅ 页面似乎正常加载，检查图片元素...")
            images = await page.evaluate("""() => {
                return Array.from(document.querySelectorAll('img'))
                    .filter(img => img.naturalWidth > 0)
                    .slice(0, 10)
                    .map(img => ({
                        src: img.src?.substring(0, 120),
                        width: img.naturalWidth,
                        height: img.naturalHeight,
                        alt: img.alt?.substring(0, 50),
                    }));
            }""")
            print(f"   找到 {len(images)} 张可见图片:")
            for i, img in enumerate(images):
                print(f"     [{i}] {img['width']}x{img['height']} {img['src']}")

        # 截图
        await page.screenshot(path="/tmp/pdd_headless_result.png", full_page=True)
        print(f"\n📸 完整截图: /tmp/pdd_headless_result.png")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_pdd_headless())
