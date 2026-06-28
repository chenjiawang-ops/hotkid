#!/usr/bin/env python3
"""
验证 PDD 登录态并执行完整流程（单浏览器不关闭）
"""
import os, sys, time, tempfile, json

for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, os.path.dirname(__file__))

from feishu_api import FeishuClient
from crawlers.taobao.browser_manager import BrowserManager
from crawlers.pdd.pdd_login_handler import PDDLoginHandler

CHAT_ID = "oc_dca9df926dc6d8548845b7f382ff95a2"
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
USER_DATA_DIR = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd_v3")

def main():
    print("=" * 60)
    print("  PDD 单浏览器登录 + 流程验证")
    print("=" * 60)

    # 1. 初始化飞书
    print("\n1. 连接飞书...")
    feishu = FeishuClient(
        os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0'),
        os.getenv('FEISHU_APP_SECRET', '')
    )
    if not feishu.get_access_token():
        print("❌ 飞书连接失败")
        return
    print("   ✅ 飞书连接成功")

    # 2. 启动浏览器（单实例，不关闭）
    print("\n2. 启动浏览器...")
    browser = BrowserManager(headless=True, user_data_dir=USER_DATA_DIR)
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})
    page.set_extra_http_headers({"User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"})
    print("   ✅ 浏览器已启动")

    # 3. 访问 PDD 页面，检查登录状态
    print("\n3. 访问 PDD 商品页...")
    page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)

    handler = PDDLoginHandler(page, USER_DATA_DIR, chat_id=CHAT_ID, feishu_client=feishu)

    login_ok = False
    if not handler.is_on_login_page():
        print("   ✅ 已有有效登录态！")
        login_ok = True
    else:
        print("   ⚠️ 需要扫码登录")
        
        # 切换扫码登录 + 关闭弹窗
        handler._switch_to_qr_login()
        handler._dismiss_security_popup()
        page.wait_for_timeout(2000)

        # 截取二维码
        qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_live.png")
        found = False
        for sel in PDDLoginHandler.QR_CODE_SELECTORS:
            try:
                el = page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=2000):
                    el.screenshot(path=qr_path)
                    sz = os.path.getsize(qr_path)
                    print(f"   ✅ 二维码截图: {sz} bytes")
                    found = True
                    break
            except:
                continue

        if not found:
            qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_live.png")
            page.screenshot(path=qr_path)

        # 发送到飞书
        feishu.send_text_message(CHAT_ID,
            "⚠️ 拼多多登陆已失效，请用拼多多 APP 扫描下方二维码重新登陆\n"
            "⏰ 请在 120 秒内完成扫码"
        )
        image_key = feishu.upload_image(qr_path)
        if image_key:
            feishu.send_image_message(CHAT_ID, image_key)
            print("   ✅ 二维码已发送到飞书群")

        # 🚨 关键：浏览器不关闭，同一 session 轮询
        print("\n4. 等待扫码 (单浏览器轮询)...")
        login_ok = handler.poll_for_login(poll_interval=2.0)

    if login_ok:
        # 保存登录态
        handler.save_storage_state()
        
        # 发送成功消息
        feishu.send_text_message(CHAT_ID, "✅ 拼多多扫码登陆成功，开始抓取商品信息...")
        
        # 5. 抓取主图
        print("\n5. 抓取商品主图...")
        page.wait_for_timeout(3000)
        
        main_images = page.evaluate("""
            () => {
                const imgs = [];
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src || img.getAttribute('data-src') || '';
                    if (src && (src.includes('img.pddpic.com') || src.includes('t00img') || src.includes('yangkeduo'))) {
                        const rect = img.getBoundingClientRect();
                        if (rect.width > 100 && rect.height > 100) {
                            imgs.push({src, w: Math.round(rect.width), h: Math.round(rect.height)});
                        }
                    }
                });
                return imgs;
            }
        """)
        print(f"   找到 {len(main_images)} 张主图候选")
        
        # 去重 + 按尺寸排序
        seen = set()
        unique = []
        for img in main_images:
            if img['src'] not in seen:
                seen.add(img['src'])
                unique.append(img)
        main_images = sorted(unique, key=lambda x: x['w'] * x['h'], reverse=True)[:5]
        print(f"   去重后 {len(main_images)} 张主图")

        # 6. 截取主图
        for i, img_info in enumerate(main_images):
            try:
                path = os.path.join(tempfile.gettempdir(), f"pdd_main_{i+1}.png")
                el = page.locator(f'img[src="{img_info["src"]}"]').first
                if el.count() > 0:
                    el.screenshot(path=path)
                    print(f"   ✅ 主图 {i+1}: {path}")
                    
                    # 发送到飞书
                    img_key = feishu.upload_image(path)
                    if img_key:
                        feishu.send_image_message(CHAT_ID, img_key)
                        print(f"      → 已发送到群")
            except Exception as e:
                print(f"   ⚠️ 主图 {i+1} 截图失败: {e}")

        # 7. 爬取评论图片
        print("\n7. 爬取评论区图片...")
        page.wait_for_timeout(2000)

        # 尝试滚动到评论区
        try:
            # 点击评论区入口
            comment_btns = [
                'text=用户评价',
                'text=评价',
                '[class*="comment"]',
                '[class*="review"]',
            ]
            clicked = False
            for btn in comment_btns:
                try:
                    el = page.locator(btn).first
                    if el.count() > 0 and el.is_visible(timeout=2000):
                        el.click()
                        page.wait_for_timeout(2000)
                        clicked = True
                        print(f"   ✅ 点击评论区: {btn}")
                        break
                except:
                    continue
            
            if not clicked:
                # 滚动到底部
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)
        except Exception as e:
            print(f"   ⚠️ 进入评论区失败: {e}")

        # 抓取评论图片
        comment_images = page.evaluate("""
            () => {
                const imgs = [];
                document.querySelectorAll('img').forEach(img => {
                    const src = img.src || img.getAttribute('data-src') || '';
                    // 排除主图域名，找评论图片
                    const isCommentImg = src.startsWith('http') && !src.includes('img.pddpic.com/go') && 
                        (src.includes('t00img') || src.includes('pddpic') || src.includes('yangkeduo'));
                    if (isCommentImg) {
                        const rect = img.getBoundingClientRect();
                        if (rect.width > 50 && rect.height > 50 && rect.y > 300) {
                            imgs.push({src, w: Math.round(rect.width), h: Math.round(rect.height)});
                        }
                    }
                });
                return imgs;
            }
        """)
        print(f"   找到 {len(comment_images)} 张评论图")

        seen2 = set()
        unique_comments = []
        for img in comment_images:
            if img['src'] not in seen2:
                seen2.add(img['src'])
                unique_comments.append(img)
        
        for i, img_info in enumerate(unique_comments[:10]):
            try:
                path = os.path.join(tempfile.gettempdir(), f"pdd_comment_{i+1}.png")
                el = page.locator(f'img[src="{img_info["src"]}"]').first
                if el.count() > 0:
                    el.screenshot(path=path)
                    print(f"   ✅ 评论图 {i+1}: {path}")
                    
                    img_key = feishu.upload_image(path)
                    if img_key:
                        feishu.send_image_message(CHAT_ID, img_key)
            except Exception as e:
                print(f"   ⚠️ 评论图 {i+1} 截图失败: {e}")

        feishu.send_text_message(CHAT_ID, 
            f"✅ PDD 商品处理完成\n"
            f"📊 主图: {len(main_images)} 张 | 评论图: {len(unique_comments[:10])} 张\n"
            f"🔗 {PDD_URL}"
        )
        print(f"\n✅ 全部完成！")
    else:
        print("\n❌ 登录失败或超时")

    browser.close()

if __name__ == '__main__':
    main()
