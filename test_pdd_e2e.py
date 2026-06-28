#!/usr/bin/env python3
"""
PDD E2E 完整自测：扫码登录 → 主图采集 → 评论图采集 → 飞书发送 → 回归验证
单浏览器不关闭，保持会话一致性
"""
import os, sys, time, tempfile, json, glob
from datetime import datetime

for key in ['http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)
sys.path.insert(0, os.path.dirname(__file__))

from feishu_api import FeishuClient
from crawlers.taobao.browser_manager import BrowserManager
from crawlers.pdd.pdd_login_handler import PDDLoginHandler

CHAT_ID = "oc_dca9df926dc6d8548845b7f382ff95a2"
PDD_URL = "https://mobile.yangkeduo.com/goods1.html?ps=S1mwgxPmGT"
USER_DATA_DIR = os.path.join(os.path.dirname(__file__), ".pdd_browser_data")

RESULTS = {"success": False, "pdd": {"main": 0, "comment": 0}, "taobao": {"main": 0, "comment": 0}, "errors": []}


def log(level, msg):
    """统一日志"""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {level} {msg}")


def upload_and_send(feishu, path):
    """上传图片并发送到飞书群"""
    img_key = feishu.upload_image(path)
    if img_key:
        feishu.send_image_message(CHAT_ID, img_key)
        return True
    return False


# ============================================================
# Phase 1: PDD 扫码登录
# ============================================================
def phase1_login():
    log("INFO", "=" * 50)
    log("INFO", "Phase 1: PDD 扫码登录")
    log("INFO", "=" * 50)

    feishu = FeishuClient(
        os.getenv('FEISHU_APP_ID', 'cli_aab41bffbd389bc0'),
        os.getenv('FEISHU_APP_SECRET', '')
    )
    if not feishu.get_access_token():
        log("ERROR", "飞书连接失败")
        return None, None, None
    log("OK", "飞书连接成功")

    log("INFO", "启动浏览器...")
    browser = BrowserManager(headless=True, user_data_dir=USER_DATA_DIR)
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})
    page.set_extra_http_headers({
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
    })
    log("OK", "浏览器已启动")

    log("INFO", f"访问 PDD: {PDD_URL}")
    try:
        page.goto(PDD_URL, wait_until="domcontentloaded", timeout=30000)
    except Exception as e:
        log("WARN", f"页面加载超时(继续): {e}")
    page.wait_for_timeout(3000)

    handler = PDDLoginHandler(page, USER_DATA_DIR, chat_id=CHAT_ID, feishu_client=feishu)

    if not handler.is_on_login_page():
        log("OK", "已有有效登录态！跳过扫码")
        return feishu, browser, page

    log("INFO", "需要扫码登录，生成二维码...")
    handler._switch_to_qr_login()
    handler._dismiss_security_popup()
    page.wait_for_timeout(2000)

    # 截取二维码
    qr_path = os.path.join(tempfile.gettempdir(), "pdd_qr_e2e.png")
    found = False
    for sel in PDDLoginHandler.QR_CODE_SELECTORS:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=2000):
                el.screenshot(path=qr_path)
                log("OK", f"二维码截图: {os.path.getsize(qr_path)} bytes ({sel})")
                found = True
                break
        except Exception:
            continue
    if not found:
        page.screenshot(path=qr_path)
        log("WARN", "未找到独立二维码元素，使用整页截图")

    feishu.send_text_message(CHAT_ID,
        "⚠️ 拼多多登陆已失效，请用拼多多 APP 扫描下方二维码重新登陆\n"
        "⏰ 请在 120 秒内完成扫码"
    )
    upload_and_send(feishu, qr_path)
    log("OK", "二维码已发送到飞书群")

    log("INFO", "等待扫码 (120s) — 浏览器保持运行...")
    ok = handler.poll_for_login(poll_interval=2.0)
    if not ok:
        log("ERROR", "登录超时")
        RESULTS["errors"].append("PDD 登录超时")
        feishu.send_text_message(CHAT_ID, "❌ PDD 登录超时，请重新尝试")
        browser.close()
        return None, None, None

    handler.save_storage_state()
    log("OK", "登录成功！")
    feishu.send_text_message(CHAT_ID, "✅ 拼多多扫码登陆成功，开始采集商品信息...")
    return feishu, browser, page


# ============================================================
# Phase 2: PDD 图片采集
# ============================================================
def phase2_scrape(feishu, page):
    log("INFO", "=" * 50)
    log("INFO", "Phase 2: PDD 商品图片采集")
    log("INFO", "=" * 50)

    page.wait_for_timeout(3000)

    # --- 主图采集 ---
    log("INFO", "采集商品主图...")
    main_imgs = page.evaluate("""() => {
        const imgs = [];
        const seen = new Set();
        document.querySelectorAll('img').forEach(img => {
            const src = img.src || img.getAttribute('data-src') || '';
            if (!src || !src.startsWith('http')) return;
            if (seen.has(src)) return;
            const rect = img.getBoundingClientRect();
            if (rect.width < 80 || rect.height < 80) return;
            // PDD 主图特征：域名 + 尺寸
            const isPddImg = src.includes('pddpic.com') || src.includes('t00img') || src.includes('yangkeduo');
            if (isPddImg) {
                seen.add(src);
                imgs.push({src, w: Math.round(rect.width), h: Math.round(rect.height)});
            }
        });
        // 按面积降序
        imgs.sort((a, b) => (b.w * b.h) - (a.w * a.h));
        // 取前 5 张
        return imgs.slice(0, 5);
    }""")
    log("OK", f"找到 {len(main_imgs)} 张主图")

    for i, img in enumerate(main_imgs):
        try:
            path = os.path.join(tempfile.gettempdir(), f"pdd_main_{i + 1}.png")
            el = page.locator(f'img[src="{img["src"]}"]').first
            if el.count() > 0 and el.is_visible(timeout=2000):
                el.screenshot(path=path)
                upload_and_send(feishu, path)
                RESULTS["pdd"]["main"] += 1
                log("OK", f"主图 {i+1}/{len(main_imgs)} ({img['w']}x{img['h']})")
        except Exception as e:
            log("WARN", f"主图 {i+1} 失败: {e}")

    # --- 评论图采集 ---
    log("INFO", "进入评论区...")

    # 尝试点击评价标签
    clicked = False
    comment_selectors = [
        'span:has-text("用户评价")',
        'span:has-text("评价")',
        'text=评价(',
        'text=用户评价(',
        '[class*="comment-tab"]',
        '[class*="review-tab"]',
        'div:has-text("评价")',
    ]
    for sel in comment_selectors:
        try:
            el = page.locator(sel).first
            if el.count() > 0 and el.is_visible(timeout=2000):
                el.click()
                page.wait_for_timeout(3000)
                log("OK", f"点击评论区: {sel}")
                clicked = True
                break
        except Exception:
            continue

    if not clicked:
        log("WARN", "未找到评价标签，尝试滚动到评论区")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight * 0.5)")
        page.wait_for_timeout(2000)
        # 再次尝试
        for sel in comment_selectors:
            try:
                el = page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1000):
                    el.click()
                    page.wait_for_timeout(3000)
                    log("OK", f"二次尝试点击评论区: {sel}")
                    clicked = True
                    break
            except Exception:
                continue

    if clicked:
        # 滚动加载评论图
        for _ in range(3):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(2000)

    log("INFO", "采集评论图片...")
    comment_imgs = page.evaluate("""() => {
        const imgs = [];
        const seen = new Set();
        document.querySelectorAll('img').forEach(img => {
            const src = img.src || img.getAttribute('data-src') || '';
            if (!src || !src.startsWith('http')) return;
            if (seen.has(src)) return;
            const rect = img.getBoundingClientRect();
            if (rect.width < 50 || rect.height < 50) return;
            const isPddImg = src.includes('pddpic.com') || src.includes('t00img') || src.includes('yangkeduo');
            if (isPddImg) {
                seen.add(src);
                imgs.push({src, w: Math.round(rect.width), h: Math.round(rect.height)});
            }
        });
        return imgs.slice(0, 10);
    }""")
    log("OK", f"找到 {len(comment_imgs)} 张评论图")

    for i, img in enumerate(comment_imgs):
        try:
            path = os.path.join(tempfile.gettempdir(), f"pdd_comment_{i + 1}.png")
            el = page.locator(f'img[src="{img["src"]}"]').first
            if el.count() > 0 and el.is_visible(timeout=2000):
                el.screenshot(path=path)
                upload_and_send(feishu, path)
                RESULTS["pdd"]["comment"] += 1
                log("OK", f"评论图 {i+1}/{len(comment_imgs)} ({img['w']}x{img['h']})")
        except Exception as e:
            log("WARN", f"评论图 {i+1} 失败: {e}")

    feishu.send_text_message(CHAT_ID,
        f"📊 PDD 商品采集完成\n"
        f"🔗 {PDD_URL}\n"
        f"🖼 主图: {RESULTS['pdd']['main']} 张 | 评论图: {RESULTS['pdd']['comment']} 张"
    )
    log("OK", f"PDD Phase 2 完成: 主图{RESULTS['pdd']['main']}, 评论图{RESULTS['pdd']['comment']}")


# ============================================================
# Phase 3: 回归测试 - 淘宝
# ============================================================
def phase3_taobao_regression(feishu):
    log("INFO", "=" * 50)
    log("INFO", "Phase 3: 回归测试 - 淘宝")
    log("INFO", "=" * 50)

    TAOBAO_URL = "https://item.taobao.com/item.htm?id=123456789"
    browser = BrowserManager(headless=True, user_data_dir=os.path.join(tempfile.gettempdir(), "feishu_bot_taobao_regression"))
    page = browser.start()
    page.set_viewport_size({"width": 414, "height": 896})

    try:
        log("INFO", "访问淘宝链接...")
        page.goto(TAOBAO_URL, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)

        # 检查是否需要登录
        title = page.title()
        log("INFO", f"页面标题: {title[:60]}")

        # 先尝试截图
        page.screenshot(path=os.path.join(tempfile.gettempdir(), "taobao_regression.png"))
        log("OK", "淘宝页面加载成功")

        # 采集所有可见图片
        imgs = page.evaluate("""() => {
            const imgs = [];
            const seen = new Set();
            document.querySelectorAll('img').forEach(img => {
                const src = img.src || img.getAttribute('data-src') || '';
                if (!src || !src.startsWith('http')) return;
                if (seen.has(src)) return;
                const rect = img.getBoundingClientRect();
                if (rect.width < 50 || rect.height < 50) return;
                seen.add(src);
                imgs.push({src, w: Math.round(rect.width), h: Math.round(rect.height)});
            });
            return imgs.slice(0, 5);
        }""")
        log("OK", f"淘宝找到 {len(imgs)} 张可见图片")

        for i, img in enumerate(imgs):
            try:
                path = os.path.join(tempfile.gettempdir(), f"taobao_reg_{i + 1}.png")
                el = page.locator(f'img[src="{img["src"]}"]').first
                if el.count() > 0 and el.is_visible(timeout=2000):
                    el.screenshot(path=path)
                    RESULTS["taobao"]["main"] += 1
            except Exception:
                pass

        RESULTS["taobao"]["comment"] = 0  # 淘宝无登录不采集评论
        log("OK", f"淘宝回归: {RESULTS['taobao']['main']} 张图")

        # 回归判断
        if RESULTS["taobao"]["main"] >= 1:
            log("PASS", "淘宝回归测试通过 ✅")
        else:
            log("FAIL", "淘宝回归测试未通过 ❌")

    except Exception as e:
        log("ERROR", f"淘宝回归失败: {e}")
        RESULTS["errors"].append(f"淘宝回归: {e}")
    finally:
        browser.close()


# ============================================================
# Phase 4: 报告
# ============================================================
def phase4_report():
    log("INFO", "=" * 50)
    log("INFO", "Phase 4: 测试报告")
    log("INFO", "=" * 50)
    log("INFO", f"PDD 主图: {RESULTS['pdd']['main']} 张")
    log("INFO", f"PDD 评论图: {RESULTS['pdd']['comment']} 张")
    log("INFO", f"淘宝回归: {RESULTS['taobao']['main']} 张")
    log("INFO", f"错误数: {len(RESULTS['errors'])}")
    for e in RESULTS['errors']:
        log("ERROR", f"  - {e}")

    pdd_ok = RESULTS['pdd']['main'] >= 1 and RESULTS['pdd']['comment'] >= 1
    taobao_ok = RESULTS['taobao']['main'] >= 1
    RESULTS["success"] = pdd_ok and taobao_ok

    if RESULTS["success"]:
        log("PASS", "🎉 全部测试通过！")
    else:
        log("FAIL", "⚠️ 部分测试未通过，见上方详情")

    return RESULTS["success"]


# ============================================================
# Main
# ============================================================
def main():
    log("INFO", "PDD E2E 自测开始")
    log("INFO", f"目标URL: {PDD_URL}")

    # Phase 1: 登录
    feishu, browser, page = phase1_login()
    if not feishu or not page:
        log("ERROR", "Phase 1 失败，终止")
        phase4_report()
        return

    try:
        # Phase 2: PDD 采集
        phase2_scrape(feishu, page)
    finally:
        browser.close()

    # Phase 3: 回归
    phase3_taobao_regression(feishu)

    # Phase 4: 报告
    ok = phase4_report()

    # 保存结果
    result_path = os.path.join(tempfile.gettempdir(), "pdd_e2e_results.json")
    with open(result_path, "w") as f:
        json.dump(RESULTS, f, indent=2, ensure_ascii=False)
    log("INFO", f"结果已保存: {result_path}")

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
