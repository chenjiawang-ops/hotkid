"""
测试通过首页搜索进入商品页是否需要登录
"""
import asyncio
from playwright.async_api import async_playwright


async def test_search_flow():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 414, "height": 896},
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                       "Version/17.0 Mobile/15E148 Safari/604.1",
        )
        page = await context.new_page()

        # 1. 打开首页
        print("🏠 打开首页...")
        await page.goto("https://mobile.yangkeduo.com/", wait_until="networkidle", timeout=30000)
        await page.wait_for_timeout(2000)
        print(f"   URL: {page.url}")
        print(f"   标题: {await page.title()}")

        # 截图首页
        await page.screenshot(path="/tmp/pdd_homepage.png", full_page=True)
        print(f"   📸 /tmp/pdd_homepage.png")

        # 2. 看看首页有没有搜索框和商品入口
        search_exists = await page.evaluate("""() => {
            const inputs = document.querySelectorAll('input, [contenteditable]');
            const links = document.querySelectorAll('a[href*="goods"]');
            return {
                inputs: inputs.length,
                goods_links: links.length,
                sample_links: Array.from(links).slice(0, 5).map(a => a.href?.substring(0, 100)),
            };
        }""")
        print(f"\n   搜索框数: {search_exists['inputs']}")
        print(f"   商品链接数: {search_exists['goods_links']}")
        for link in search_exists['sample_links']:
            print(f"     → {link}")

        # 3. 尝试点击第一个商品链接
        goods_links = await page.query_selector_all('a[href*="goods"]')
        if len(goods_links) > 0:
            print(f"\n🖱️ 点击第一个商品链接...")
            await goods_links[0].click()
            await page.wait_for_timeout(3000)
            print(f"   跳转后 URL: {page.url[:100]}")
            title = await page.title()
            is_login = "login" in page.url.lower()
            print(f"   标题: {title}")
            print(f"   是否需要登录: {is_login}")

            if not is_login:
                print(f"   ✅ 首页进入商品页不需要登录！")
                await page.screenshot(path="/tmp/pdd_product_from_home.png", full_page=True)
                # 检查图片
                imgs = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('img'))
                        .filter(i => i.naturalWidth > 0)
                        .slice(0, 8)
                        .map(i => ({
                            w: i.naturalWidth, h: i.naturalHeight,
                            src: i.src?.substring(0, 100),
                        }));
                }""")
                print(f"   页面图片: {len(imgs)} 张")
                for img in imgs:
                    print(f"     {img['w']}x{img['h']} {img['src']}")
            else:
                print(f"   ❌ 仍然需要登录")
        else:
            print(f"\n⚠️ 首页没有找到商品链接")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_search_flow())
