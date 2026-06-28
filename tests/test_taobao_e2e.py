#!/usr/bin/env python3
"""
端到端测试：淘宝爬取 + AI裁剪
需要首次手动登录淘宝（仅一次，cookie持久化）
"""
import os, sys, time, json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def main():
    from crawlers.taobao.share_link import resolve_taobao_share_url
    from crawlers.taobao.browser_manager import BrowserManager
    from crawlers.taobao.taobao_product_page import TaobaoProductPage
    from crawlers.taobao.taobao_comment_page import TaobaoCommentPage
    from crawlers.taobao.image_downloader import _HEADERS
    import requests
    
    URL = "https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"
    OUTPUT = os.path.join(os.path.dirname(__file__), "..", "output", "taobao_e2e")
    os.makedirs(OUTPUT, exist_ok=True)
    
    print("=" * 70)
    print("  🧪 淘宝爬虫 E2E 测试")
    print("=" * 70)
    
    # Phase 1: 解析链接
    print("\n[Phase 1] 解析短链...")
    resolved_url, item_id = resolve_taobao_share_url(URL)
    print(f"  ✅ Item ID: {item_id}")
    print(f"  ✅ 详情页: {resolved_url}")
    
    # Phase 2: 浏览器抓取
    print("\n[Phase 2] 启动浏览器抓取...")
    print("  ⚠️  如首次运行，请在弹出的浏览器中登录淘宝")
    print("  ⚠️  登录后请勿关闭浏览器，程序会自动继续")
    
    user_data = os.path.join(OUTPUT, "playwright-data")
    browser = BrowserManager(headless=False, user_data_dir=user_data)
    
    all_images = []
    product_info = {}
    
    try:
        page = browser.start()
        product_page = TaobaoProductPage(page)
        comment_page = TaobaoCommentPage(page)
        
        print("  📄 加载商品页...")
        product_page.open(resolved_url)
        
        print("  🔐 等待登录（如已登录会自动跳过）...")
        if not product_page.wait_for_login(timeout_sec=300):
            print("  ❌ 登录超时，请重试")
            return
        
        print("  ✅ 登录验证通过！")
        
        # 解析商品信息 + 下载主图
        raw_product = product_page.parse_basic_info()
        print(f"     标题: {raw_product.get('title', 'N/A')[:60]}")
        print(f"     价格: {raw_product.get('price', 'N/A')}")
        print(f"     店铺: {raw_product.get('shop_name', 'N/A')}")
        print(f"     主图: {raw_product.get('main_image', 'N/A')[:80]}")
        product_info = raw_product

        # 下载主图（规范化URL，去除_.webp等缩略图后缀）
        if raw_product.get("main_image"):
            from crawlers.taobao.image_parser import normalize_image_url
            main_url = normalize_image_url(raw_product["main_image"])
            print(f"     主图(规范化): {main_url[:80]}...")
            try:
                resp = requests.get(main_url, headers=_HEADERS, timeout=15)
                if resp.status_code == 200:
                    main_path = os.path.join(OUTPUT, "main_product.jpg")
                    with open(main_path, "wb") as f:
                        f.write(resp.content)
                    all_images.append(main_path)
                    print(f"  ✅ 主图已下载 ({os.path.getsize(main_path)//1024}KB)")
                else:
                    print(f"  ⚠️ 主图HTTP {resp.status_code}")
            except Exception as e:
                print(f"  ⚠️ 主图下载失败: {e}")
        
        # 评论区抓取
        print("\n  💬 通过 API 抓取评论...")
        comment_page.set_item_id(item_id)
        print(f"     Item ID: {item_id}")
        
        print("  📊 收集评论（只取带图）...")
        raw_comments = comment_page.collect_comments(limit=50, only_with_images=True)
        print(f"  ✅ 找到 {len(raw_comments)} 条带图评论")
        
        # 收集所有图片URL
        total_img_urls = 0
        for rc in raw_comments:
            total_img_urls += len(rc.get("images", []))
        print(f"  📷 共 {total_img_urls} 张评论图URL")
        
        # 下载评论图
        downloaded = 0
        for rc in raw_comments:
            images = rc.get("images", [])
            if not images:
                continue
            for idx, img_url in enumerate(images[:3]):  # 每条评论最多3张
                if len(all_images) >= 11:  # 最多10张评论图+1张主图
                    break
                try:
                    resp = requests.get(img_url, headers=_HEADERS, timeout=15)
                    if resp.status_code == 200:
                        cid = rc.get("comment_id", f"c{downloaded}")
                        fname = f"comment_{str(cid)[:20]}_{idx+1}.jpg"
                        fpath = os.path.join(OUTPUT, fname)
                        with open(fpath, "wb") as f:
                            f.write(resp.content)
                        all_images.append(fpath)
                        downloaded += 1
                        print(f"  ✅ 评论图 {downloaded}: {fname} ({os.path.getsize(fpath)//1024}KB)")
                except Exception as e:
                    print(f"  ⚠️ 评论图下载失败: {e}")
        
    finally:
        browser.close()
        print("\n  🧹 浏览器已关闭")
    
    print(f"\n  📊 共下载 {len(all_images)} 张图片")
    
    # Phase 3: AI裁剪
    if all_images:
        print("\n[Phase 3] AI智能裁剪...")
        from image_processor.processor import AIImageProcessor
        
        processor = AIImageProcessor()
        processed_dir = os.path.join(OUTPUT, "processed")
        os.makedirs(processed_dir, exist_ok=True)
        
        results = []
        for i, img_path in enumerate(all_images):
            if not os.path.exists(img_path):
                continue
            out_path = os.path.join(processed_dir, f"cropped_{i+1:03d}.jpg")
            result = processor.ai_smart_crop(img_path, out_path, target_size=1200)
            if result:
                import cv2
                out = cv2.imread(out_path)
                h, w = out.shape[:2]
                ratio = w / h
                is_3_4 = abs(ratio - 0.75) < 0.03
                status = "✅" if is_3_4 else "⚠️"
                results.append({"file": os.path.basename(img_path), "size": f"{w}x{h}", "ratio": round(ratio, 4), "is_3_4": is_3_4})
                print(f"  {status} {os.path.basename(out_path)}: {w}x{h} ratio={ratio:.4f}")
        
        # 保存报告
        report = {
            "url": URL,
            "item_id": item_id,
            "product": {k: str(v)[:200] for k, v in product_info.items()},
            "total_images": len(all_images),
            "cropped": results,
            "pass_rate": f"{sum(1 for r in results if r['is_3_4'])}/{len(results)}"
        }
        with open(os.path.join(OUTPUT, "report.json"), "w") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
    # 总结
    print("\n" + "=" * 70)
    print("  测试总结")
    print("=" * 70)
    print(f"  爬取图片: {len(all_images)} 张")
    if all_images:
        success = sum(1 for r in results if r["is_3_4"])
        print(f"  裁剪通过: {success}/{len(results)} (3:4比例)")
        if success == len(results):
            print("\n  🎉 E2E测试全部通过！")
        else:
            print(f"\n  ⚠️ {len(results)-success} 张比例不符")
    print(f"  输出目录: {OUTPUT}")


if __name__ == "__main__":
    main()
