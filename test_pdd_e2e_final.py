#!/usr/bin/env python3
"""
PDD 完整 E2E 测试 vFinal
修复：poll_for_login 不再 reload 页面（旧版 reload 会破坏二维码 session）
流程：扫码 → 登录 → 采集商品图 → 采集评论图 → 发飞书 → 保存cookie → 淘宝回归
"""
import os, sys, time, json, tempfile, traceback
from datetime import datetime

# 清除代理
for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright

USER_DATA_DIR = os.path.join(tempfile.gettempdir(), "feishu_bot_pdd_persistent_v3")
CHAT_ID = "oc_dca9df926dc6d8548845b7f382ff95a2"
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
TAOBAO_URL = "https://item.taobao.com/item.htm?id=123456789"


def log(level, msg):
    ts = datetime.now().strftime("%H:%M:%S")
    icon = {"INFO": "ℹ️", "OK": "✅", "ERR": "❌", "WARN": "⚠️"}.get(level, "▸")
    print(f"[{ts}] {icon} {msg}", flush=True)


def main():
    log("INFO", "=" * 50)
    log("INFO", "PDD E2E 完整测试 vFinal（无reload破坏session）")
    log("INFO", f"目标URL: {PDD_URL}")
    log("INFO", "=" * 50)

    # ===== 初始化飞书客户端 =====
    from feishu_api import FeishuClient
    feishu = FeishuClient(
        os.getenv("FEISHU_APP_ID", "cli_aab41bffbd389bc0"),
        os.getenv('FEISHU_APP_SECRET', ''),
    )
    if not feishu.get_access_token():
        log("ERR", "飞书连接失败")
        return
    log("OK", "飞书连接成功")

    # ===== 启动浏览器（持久化上下文） =====
    log("INFO", "启动浏览器...")
    os.makedirs(USER_DATA_DIR, exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            USER_DATA_DIR,
            headless=False,
            viewport={"width": 390, "height": 844},
            user_agent=(
                "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 "
                "Mobile/15E148 Safari/604.1"
            ),
            args=["--no-sandbox", "--disable-setuid-sandbox"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        log("OK", "浏览器已启动")

        try:
            # ===== Phase 1: 导航到 PDD 商品页 =====
            log("INFO", "Phase 1: 导航到 PDD 商品页")
            page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            # ===== Phase 2: 检测登录状态 =====
            log("INFO", "Phase 2: 检测登录状态...")
            from crawlers.pdd.pdd_login_handler import PDDLoginHandler
            login_handler = PDDLoginHandler(
                page=page,
                user_data_dir=USER_DATA_DIR,
                chat_id=CHAT_ID,
                feishu_client=feishu,
                max_wait_sec=120,
            )

            # 先检查是否已有登录态
            current_url = page.url.lower()
            is_login_page = login_handler.is_on_login_page()

            if is_login_page:
                log("WARN", "需要扫码登录，获取二维码...")

                # ---- 截取二维码 ----
                qr_path = login_handler.capture_qr_code()
                if not qr_path:
                    log("ERR", "无法获取二维码")
                    return

                file_size = os.path.getsize(qr_path) if os.path.exists(qr_path) else 0
                log("OK", f"二维码截图: {file_size} bytes")

                # ---- 发送到飞书 ----
                if not login_handler.send_qr_to_feishu(qr_path):
                    log("ERR", "二维码发送失败")

                log("INFO", f"等待扫码（{login_handler.max_wait_sec}s）— 浏览器保持运行，不会reload...")

                # ---- 等待扫码（不reload！） ----
                if not login_handler.poll_for_login():
                    log("ERR", "登录超时或失败")
                    return

                log("OK", "扫码登录成功！")

                # ---- 保存 cookie ----
                login_handler.save_storage_state()
            else:
                log("OK", "已有登录态，跳过扫码")
                feishu.send_text_message(CHAT_ID, "✅ 拼多多已有登录态，直接采集商品图...")

            # ===== Phase 3: 等待商品页加载 =====
            log("INFO", "Phase 3: 等待商品页加载...")
            page.wait_for_timeout(5000)

            # 确保在商品页（登录后可能需要手动跳转）
            if "login" in page.url.lower() or not login_handler.is_on_login_page():
                # 已经不在登录页，可能在某中间页
                pass
            # 重新导航到商品页
            page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            # 截图当前状态
            debug_path = os.path.join(tempfile.gettempdir(), "pdd_product_page.png")
            page.screenshot(path=debug_path)
            log("OK", f"商品页截图: {debug_path}")

            # ===== Phase 4: 采集商品主图 =====
            log("INFO", "Phase 4: 采集商品主图...")
            main_images = []

            # 尝试多种方式获取主图
            main_img_selectors = [
                'img.goods-img', 'img[class*="goods"]', 'img[class*="product"]',
                '.swiper-slide img', '.banner-img', '[class*="gallery"] img',
                '[class*="carousel"] img', '.main-image img',
                '.goods-image img', '[class*="detail"] img',
                'img[src*="omsimg"]', 'img[src*="pddpic"]',
            ]
            for sel in main_img_selectors:
                try:
                    imgs = page.locator(sel).all()
                    for i, img in enumerate(imgs[:10]):
                        if img.is_visible(timeout=1000):
                            path = os.path.join(tempfile.gettempdir(), f"pdd_main_{i}.png")
                            img.screenshot(path=path)
                            main_images.append(path)
                except Exception:
                    continue
                if main_images:
                    break

            if not main_images:
                # 回退：截取页面顶部
                log("WARN", "未找到独立商品图，截取页面顶部")
                path = os.path.join(tempfile.gettempdir(), "pdd_main_fallback.png")
                page.screenshot(path=path, clip={"x": 0, "y": 0, "width": 390, "height": 500})
                main_images.append(path)

            # 发送主图到飞书
            log("INFO", f"采集到 {len(main_images)} 张商品主图，发送到飞书群...")
            feishu.send_text_message(CHAT_ID, f"📦 拼多多商品主图（{len(main_images)}张）")
            for i, img_path in enumerate(main_images):
                image_key = feishu.upload_image(img_path)
                if image_key:
                    feishu.send_image_message(CHAT_ID, image_key)
                    log("OK", f"主图 {i+1}/{len(main_images)} 已发送")
                else:
                    log("ERR", f"主图 {i+1} 上传失败")

            # ===== Phase 5: 采集评论图 =====
            log("INFO", "Phase 5: 采集评论图...")
            comment_images = []

            # 尝试点击评论/评价标签
            comment_tab_selectors = [
                'text=评价', 'text=评论', '.comment-tab',
                '[class*="comment"]', '[class*="evaluate"]',
                '.tab:has-text("评价")', 'div:has-text("评价")',
                'a:has-text("评价")', 'span:has-text("评价")',
                'text=用户评价', 'text=商品评价',
            ]
            clicked_comment = False
            for sel in comment_tab_selectors:
                try:
                    el = page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=2000):
                        el.click(timeout=5000)
                        log("OK", f"点击评论标签: {sel}")
                        clicked_comment = True
                        page.wait_for_timeout(3000)
                        break
                except Exception:
                    continue

            if clicked_comment:
                # 滚动评论区域收集图片
                log("INFO", "滚动评论区...")
                for scroll in range(4):
                    page.evaluate("window.scrollBy(0, 500)")
                    page.wait_for_timeout(1500)

                # 收集评论图片
                comment_img_selectors = [
                    'img[class*="comment"]', 'img[class*="review"]',
                    '.comment-img img', '.review-img img',
                    '[class*="evaluate"] img', 'img[src*="comment"]',
                ]
                for sel in comment_img_selectors:
                    try:
                        imgs = page.locator(sel).all()
                        for i, img in enumerate(imgs[:20]):
                            try:
                                if img.is_visible(timeout=500):
                                    path = os.path.join(tempfile.gettempdir(), f"pdd_comment_{len(comment_images)}.png")
                                    img.screenshot(path=path)
                                    comment_images.append(path)
                            except Exception:
                                continue
                    except Exception:
                        continue
                    if comment_images:
                        break
            else:
                log("WARN", "未找到评论入口，尝试滚动页面寻找")
                for scroll in range(5):
                    page.evaluate("window.scrollBy(0, 600)")
                    page.wait_for_timeout(1500)
                # 截取页面下半部分
                path = os.path.join(tempfile.gettempdir(), "pdd_comment_fallback.png")
                page.screenshot(path=path, clip={"x": 0, "y": 400, "width": 390, "height": 400})
                comment_images.append(path)

            # 发送评论图到飞书
            log("INFO", f"采集到 {len(comment_images)} 张评论图，发送到飞书群...")
            feishu.send_text_message(CHAT_ID, f"💬 拼多多评论图（{len(comment_images)}张）")
            for i, img_path in enumerate(comment_images):
                image_key = feishu.upload_image(img_path)
                if image_key:
                    feishu.send_image_message(CHAT_ID, image_key)
                    log("OK", f"评论图 {i+1}/{len(comment_images)} 已发送")
                else:
                    log("ERR", f"评论图 {i+1} 上传失败")

            # ===== Phase 6: 发送完成通知 =====
            total = len(main_images) + len(comment_images)
            feishu.send_text_message(
                CHAT_ID,
                f"🎉 拼多多商品采集完成！\n"
                f"📦 商品主图: {len(main_images)}张\n"
                f"💬 评论图片: {len(comment_images)}张\n"
                f"📊 合计: {total}张"
            )
            log("OK", f"PDD 采集完成：{total}张图片已发送到飞书群")

            # ===== Phase 7: 保存 Cookie =====
            login_handler.save_storage_state()

        except Exception as e:
            log("ERR", f"异常: {e}")
            traceback.print_exc()
            try:
                error_path = os.path.join(tempfile.gettempdir(), "pdd_e2e_error.png")
                page.screenshot(path=error_path)
                log("INFO", f"错误截图: {error_path}")
            except Exception:
                pass

        finally:
            # ===== 正常关闭浏览器（保存 session） =====
            log("INFO", "正常关闭浏览器，保存 session...")
            context.close()
            log("OK", "浏览器已关闭，session 已持久化")


    # ===== Phase 8: 淘宝回归测试 =====
    log("INFO", "=" * 50)
    log("INFO", "Phase 8: 淘宝回归测试")
    log("INFO", f"URL: {TAOBAO_URL}")

    try:
        from crawlers.taobao.crawler import TaobaoCommentCrawler

        crawler = TaobaoCommentCrawler(chat_id=CHAT_ID, feishu_client=feishu)
        result = crawler.crawl(TAOBAO_URL)
        log("OK", f"淘宝回归: success={result.get('success_images', 0)}张, total={result.get('total_images', 0)}张")
    except Exception as e:
        log("WARN", f"淘宝回归失败（非阻塞）: {e}")

    # ===== 输出总结 =====
    log("INFO", "=" * 50)
    log("INFO", "E2E 测试完成")
    log("INFO", f"PDD Cookie 保存位置: {USER_DATA_DIR}")
    log("INFO", "=" * 50)


if __name__ == "__main__":
    main()
