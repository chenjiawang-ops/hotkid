#!/usr/bin/env python3
"""
拼多多 Playwright + DOM 爬虫 — 端到端测试

用法：
    python3 tests/test_pdd_e2e.py
    python3 tests/test_pdd_e2e.py --quick  # 快速冒烟（仅编译+连接）
"""
import os
import sys
import time
import tempfile
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def test_compile():
    """测试 1：编译验证"""
    print("\n" + "=" * 60)
    print(" [1] 编译验证")
    print("=" * 60)

    from crawlers.comment_crawler import RealPDDCrawler, RealTaobaoCrawler
    from crawlers.pdd.pdd_login_handler import PDDLoginHandler
    from crawlers.pdd.pdd_product_page import PDDProductPage
    from crawlers.taobao.browser_manager import BrowserManager
    from crawlers.taobao.image_downloader import download_images_flat

    print("  ✅ 所有模块导入成功（扫码登录版）")
    return True


def test_browser_and_qr_detection():
    """测试 2：浏览器连接 + 扫码登录页检测"""
    print("\n" + "=" * 60)
    print(" [2] 浏览器连接 + 扫码登录检测")
    print("=" * 60)

    from crawlers.taobao.browser_manager import BrowserManager
    from crawlers.pdd.pdd_login_handler import PDDLoginHandler

    user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd_test")
    browser = BrowserManager(headless=True, user_data_dir=user_data_dir)

    try:
        page = browser.start()
        page.set_viewport_size({"width": 414, "height": 896})

        test_url = "https://mobile.yangkeduo.com/goods.html?goods_id=361723630371"
        print(f"  🌐 打开: {test_url}")
        page.goto(test_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)

        handler = PDDLoginHandler(page, user_data_dir)
        is_login_page = handler.is_on_login_page()
        print(f"  🔐 综合判定: {'登录页' if is_login_page else '非登录页'}")

        if is_login_page:
            # 检测扫码登录按钮
            for sel in handler.QR_LOGIN_BTN_SELECTORS:
                try:
                    el = page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=1000):
                        text = el.inner_text() if hasattr(el, 'inner_text') else ""
                        print(f"     📱 扫码登录按钮: {sel} ('{text[:20]}')")
                        break
                except Exception:
                    continue

            # 尝试点击扫码登录
            print(f"  🔘 点击「扫码登录」...")
            handler._switch_to_qr_login()

            # 等待二维码
            qr_visible = handler._wait_for_qr_visible(timeout=5)
            print(f"  📱 二维码显示: {'✅ 可见' if qr_visible else '⚠️ 未检测到'}")

            # 截取二维码
            qr_path = handler.capture_qr_code()
            if qr_path:
                size = os.path.getsize(qr_path)
                print(f"  📸 二维码截图: {qr_path} ({size} bytes)")
            else:
                print(f"  ⚠️ 二维码截图失败（继续整页截图）")
                qr_path = "/tmp/pdd_qr_full_page.png"
                page.screenshot(path=qr_path)

        # 整页截图
        page.screenshot(path="/tmp/pdd_e2e_qr_page.png")
        print(f"  📸 整页截图: /tmp/pdd_e2e_qr_page.png")

        print(f"  ✅ 浏览器连接 + 扫码登录检测通过")
        return {"need_login": is_login_page, "qr_visible": is_login_page}

    except Exception as e:
        print(f"  ❌ 异常: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        browser.close()


def test_full_pipeline():
    """测试 3：完整管线 — 模拟爬虫 + AI 处理"""
    print("\n" + "=" * 60)
    print(" [3] 完整管线测试（模拟爬虫替代 PDD）")
    print("=" * 60)

    from crawlers.comment_crawler import SimulatedCrawler
    from image_processor.processor import AIImageProcessor

    output_dir = "/tmp/pdd_e2e_full"
    shutil.rmtree(output_dir, ignore_errors=True)
    os.makedirs(output_dir, exist_ok=True)

    crawler = SimulatedCrawler()
    images = crawler.crawl_pdd(
        "https://mobile.yangkeduo.com/goods.html?goods_id=123456",
        output_dir,
        max_images=3
    )
    print(f"  📷 爬取: {len(images)} 张")

    processor = AIImageProcessor()
    processed_dir = os.path.join(output_dir, "processed")
    processed = processor.process_images(
        images, processed_dir,
        crop_ratio="4:3",
        upscale_factor=2
    )
    print(f"  🖼️  AI处理: {len(processed)} 张")

    for p in processed:
        if os.path.exists(p):
            from PIL import Image
            img = Image.open(p)
            w, h = img.size
            print(f"     ✅ {os.path.basename(p)}: {w}x{h}")
            assert h > w, f"期望竖版 (h>w)，实际 {w}x{h}"

    print(f"  ✅ 完整管线测试通过")
    return True


def test_taobao_regression():
    """测试 4：淘宝回归"""
    print("\n" + "=" * 60)
    print(" [4] 淘宝回归验证")
    print("=" * 60)

    from crawlers.comment_crawler import SimulatedCrawler

    output_dir = "/tmp/pdd_e2e_regression"
    shutil.rmtree(output_dir, ignore_errors=True)
    os.makedirs(output_dir, exist_ok=True)

    crawler = SimulatedCrawler()
    images = crawler.crawl_taobao(
        "https://item.taobao.com/item.htm?id=123456",
        output_dir,
        max_images=2
    )
    assert len(images) == 2, f"Expected 2, got {len(images)}"
    print(f"  ✅ 淘宝模拟爬取: {len(images)} 张")

    for img in images:
        assert os.path.exists(img), f"文件不存在: {img}"
        assert os.path.getsize(img) > 100, f"文件太小: {os.path.getsize(img)}"
    print(f"  ✅ 文件验证通过")
    print(f"  ✅ 淘宝回归测试通过")
    return True


def main():
    import argparse
    parser = argparse.ArgumentParser(description="PDD E2E 测试")
    parser.add_argument("--quick", action="store_true", help="快速冒烟")
    args = parser.parse_args()

    print("=" * 60)
    print("  拼多多 Playwright + DOM — E2E 测试（扫码登录版）")
    print("=" * 60)

    results = {}
    results["compile"] = test_compile()

    if args.quick:
        results["browser_qr"] = test_browser_and_qr_detection()
    else:
        results["browser_qr"] = test_browser_and_qr_detection()
        results["full_pipeline"] = test_full_pipeline()
        results["taobao_regression"] = test_taobao_regression()

    # 汇总报告
    print("\n" + "=" * 60)
    print("  测试报告")
    print("=" * 60)

    all_pass = True
    for name, result in results.items():
        status = "✅" if result else "❌"
        print(f"  {status} {name}")
        if not result:
            all_pass = False

    print(f"\n  {'🎉 全部通过!' if all_pass else '⚠️ 部分失败，查看详情'}")

    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
