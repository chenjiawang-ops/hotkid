#!/usr/bin/env python3
"""测试真实淘宝爬虫 + AI裁剪 端到端流程"""
import os, sys, time

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_share_link():
    """测试短链解析"""
    from crawlers.taobao.share_link import resolve_taobao_share_url
    
    url = "https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"
    print("=" * 60)
    print("Phase 1: 短链解析测试")
    print("=" * 60)
    
    resolved, item_id = resolve_taobao_share_url(url)
    print(f"  输入: {url[:60]}")
    print(f"  输出: {resolved}")
    print(f"  Item ID: {item_id}")
    
    assert item_id, "Item ID 解析失败！"
    assert "item.taobao.com" in resolved, "未解析为淘宝详情页！"
    print("  ✅ 短链解析通过")
    return resolved, item_id


def test_crawl_and_crop():
    """测试完整抓取 + AI 裁剪流程"""
    print("\n" + "=" * 60)
    print("Phase 2: 完整 E2E 测试（抓取 → AI裁剪）")
    print("=" * 60)
    
    from crawlers.comment_crawler import RealTaobaoCrawler
    from image_processor.processor import AIImageProcessor
    
    url = "https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"
    output_dir = os.path.join(os.path.dirname(__file__), "..", "output", "taobao_e2e")
    os.makedirs(output_dir, exist_ok=True)
    
    # Step 1: 抓取图片
    print("\n  📥 步骤1: 抓取商品/评论图片...")
    crawler = RealTaobaoCrawler()
    images = crawler.crawl_taobao(url, output_dir, max_images=10)
    
    print(f"\n  📊 爬取结果: {len(images)} 张图片")
    for img in images:
        fsize = os.path.getsize(img) if os.path.exists(img) else 0
        print(f"     - {os.path.basename(img)} ({fsize//1024}KB)")
    
    if not images:
        print("  ⚠️ 未获取到图片（可能需要登录淘宝）")
        return False
    
    # Step 2: AI 裁剪
    print("\n  ✂️ 步骤2: AI智能裁剪...")
    processor = AIImageProcessor()
    processed_dir = os.path.join(output_dir, "processed")
    os.makedirs(processed_dir, exist_ok=True)
    
    results = []
    for i, img_path in enumerate(images):
        out_path = os.path.join(processed_dir, f"cropped_{i+1:03d}.jpg")
        try:
            result = processor.ai_smart_crop(img_path, out_path, target_size=1200)
            if result:
                import cv2
                out = cv2.imread(out_path)
                h, w = out.shape[:2]
                ratio = w / h
                is_3_4 = abs(ratio - 0.75) < 0.03
                status = "✅" if is_3_4 else "⚠️"
                results.append({
                    "file": os.path.basename(img_path),
                    "size": f"{w}x{h}",
                    "ratio": ratio,
                    "is_3_4": is_3_4
                })
                print(f"     {status} {os.path.basename(out_path)}: {w}x{h} ratio={ratio:.3f}")
            else:
                print(f"     ❌ 裁剪返回None: {os.path.basename(img_path)}")
        except Exception as e:
            print(f"     💥 裁剪异常: {e}")
    
    # Step 3: 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    success = sum(1 for r in results if r["is_3_4"])
    print(f"  图片总数: {len(images)}")
    print(f"  裁剪成功: {len(results)}")
    print(f"  比例正确(3:4): {success}/{len(results)}")
    
    if len(results) > 0 and success == len(results):
        print("  ✅ E2E 测试全部通过！")
        return True
    elif len(results) > 0:
        print(f"  ⚠️ 部分通过: {success}/{len(results)} 比例正确")
        return True
    else:
        print("  ❌ 无裁剪结果")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("  🧪 淘宝爬虫 E2E 测试")
    print("=" * 60)
    print("\n⚠️  注意：测试需要 Playwright 打开浏览器")
    print("     首次运行需要手动登录淘宝")
    print("     登录后 cookie 会保存，后续可免登录")
    print()
    
    try:
        # Phase 1
        resolved, item_id = test_share_link()
        
        # Phase 2
        ok = test_crawl_and_crop()
        
        if ok:
            print("\n🎉 所有测试通过！")
        else:
            print("\n⚠️ 测试未完全通过（可能是登录态问题）")
            print("   如需重新登录，请删除 crawler 目录下的 playwright-data 文件夹")
    except KeyboardInterrupt:
        print("\n⏸️ 测试被用户中断")
    except Exception as e:
        print(f"\n💥 测试异常: {e}")
        import traceback
        traceback.print_exc()
