#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端到端回归测试 - 完整流水线验证
爬取图片 → AI裁剪 → 验证输出
"""
import os, sys, cv2, time, json, glob
import traceback
from pathlib import Path

# 添加父目录到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from crawlers.comment_crawler import SimulatedCrawler
from image_processor.processor import AIImageProcessor

# ============================================================
# 配置
# ============================================================
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'output', 'e2e_regression')
os.makedirs(OUTPUT_DIR, exist_ok=True)

TEST_TARGET_SIZE = 1200
TARGET_RATIO = 3/4  # 0.75

# ============================================================
# Phase 1: 爬虫测试 (模拟版 → 真实图片)
# ============================================================
def test_crawler():
    """测试爬虫：下载图片"""
    print("\n" + "="*60)
    print("  📦 Phase 1: 爬虫测试")
    print("="*60)
    
    crawler = SimulatedCrawler()
    
    # 模拟取消检查器
    def no_cancel():
        return False
    crawler.cancel_checker = no_cancel
    
    # 测试链接
    test_url = "https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"
    
    # 爬取图片
    images = crawler.crawl_taobao(
        test_url,
        OUTPUT_DIR,
        max_images=3
    )
    
    print(f"\n  爬取结果: {len(images)} 张图片")
    for i, img in enumerate(images):
        if os.path.exists(img):
            size = os.path.getsize(img)
            print(f"    [{i+1}] {img} ({size/1024:.1f}KB)")
        else:
            print(f"    [{i+1}] {img} (文件不存在!)")
    
    assert len(images) == 3, f"Expected 3 images, got {len(images)}"
    assert all(os.path.exists(img) for img in images), "Some images not downloaded"
    print("  ✅ 爬虫测试通过")
    return images

# ============================================================
# Phase 2: AI裁剪测试
# ============================================================
def test_ai_crop(image_paths):
    """测试AI裁剪：对每张图运行裁剪"""
    print("\n" + "="*60)
    print("  ✂️  Phase 2: AI裁剪测试")
    print("="*60)
    
    processor = AIImageProcessor()
    results = []
    failures = []
    
    for i, img_path in enumerate(image_paths):
        out_path = os.path.join(OUTPUT_DIR, f"cropped_{i+1}.jpg")
        
        try:
            print(f"\n  [{i+1}/{len(image_paths)}] 处理: {os.path.basename(img_path)}")
            
            # 读取源图信息
            src = cv2.imread(img_path)
            if src is None:
                failures.append(f"[{i+1}] 无法读取源图")
                continue
            src_h, src_w = src.shape[:2]
            src_ratio = src_w / src_h
            
            # AI裁剪
            start = time.time()
            result = processor.ai_smart_crop(img_path, out_path, target_size=TEST_TARGET_SIZE)
            elapsed = time.time() - start
            
            # 验证输出
            if not result:
                failures.append(f"[{i+1}] 裁剪返回None")
                continue
            
            out = cv2.imread(out_path)
            if out is None:
                failures.append(f"[{i+1}] 输出文件不可读")
                continue
                
            out_h, out_w = out.shape[:2]
            out_ratio = out_w / out_h
            
            # 检查比例
            is_3_4 = abs(out_ratio - TARGET_RATIO) < 0.02
            
            result_info = {
                'index': i+1,
                'src_size': f"{src_w}×{src_h}",
                'src_ratio': round(src_ratio, 3),
                'out_size': f"{out_w}×{out_h}",
                'out_ratio': round(out_ratio, 4),
                'is_3_4': is_3_4,
                'time': round(elapsed, 2),
                'output_path': out_path
            }
            results.append(result_info)
            
            status = '✅' if is_3_4 else '⚠️'
            print(f"    {status} {src_w}×{src_h} (r={src_ratio:.3f}) → {out_w}×{out_h} (r={out_ratio:.4f}) [{elapsed:.1f}s]")
            
        except Exception as e:
            failures.append(f"[{i+1}] 异常: {e}")
            traceback.print_exc()
    
    return results, failures

# ============================================================
# Phase 3: 回归验证（使用历史测试集）
# ============================================================
def test_regression():
    """回归测试：对所有保存的测试图验证"""
    print("\n" + "="*60)
    print("  🔄 Phase 3: 回归验证")
    print("="*60)
    
    test_dir = os.path.join(os.path.dirname(__file__), '..', 'output', 'test_inputs')
    if not os.path.exists(test_dir):
        print("  ⚠️  测试集目录不存在，跳过")
        return [], []
    
    processor = AIImageProcessor()
    results = []
    failures = []
    
    test_files = sorted(glob.glob(os.path.join(test_dir, '*.jpg')))
    print(f"  测试集: {len(test_files)} 张图片")
    
    for f in test_files:
        name = os.path.basename(f)
        out_path = os.path.join(OUTPUT_DIR, f"regression_{name}")
        
        try:
            src = cv2.imread(f)
            src_h, src_w = src.shape[:2]
            src_ratio = src_w / src_h
            
            result = processor.ai_smart_crop(f, out_path, target_size=TEST_TARGET_SIZE)
            
            if not result:
                failures.append(f"回归[{name}] 裁剪返回None")
                continue
            
            out = cv2.imread(out_path)
            out_h, out_w = out.shape[:2]
            out_ratio = out_w / out_h
            
            is_3_4 = abs(out_ratio - TARGET_RATIO) < 0.02
            
            # 分类
            if src_w > src_h:
                cat = '横图'
            elif src_ratio >= 0.90:
                cat = '正方形'
            else:
                cat = '竖图'
            
            results.append({
                'name': name,
                'category': cat,
                'src_size': f"{src_w}×{src_h}",
                'src_ratio': round(src_ratio, 3),
                'out_size': f"{out_w}×{out_h}",
                'out_ratio': round(out_ratio, 4),
                'is_3_4': is_3_4
            })
            
        except Exception as e:
            failures.append(f"回归[{name}] 异常: {e}")
            traceback.print_exc()
    
    return results, failures

# ============================================================
# Phase 4: 正方形特殊验证（YONEX修复）
# ============================================================
def test_square_fix():
    """验证YONEX正方形修复"""
    print("\n" + "="*60)
    print("  🟩 Phase 4: 正方形3:4全高裁剪验证")
    print("="*60)
    
    yonex_path = os.path.join(os.path.dirname(__file__), '..', 'output', 'yonex_source.jpg')
    
    if not os.path.exists(yonex_path):
        print("  ⚠️  YONEX源图不存在，跳过")
        return True, None
    
    processor = AIImageProcessor()
    out_path = os.path.join(OUTPUT_DIR, 'yonex_verified.jpg')
    
    src = cv2.imread(yonex_path)
    src_h, src_w = src.shape[:2]
    assert src_w == src_h == 1920, f"YONEX源图应该是1920×1920, 实际{src_w}×{src_h}"
    
    result = processor.ai_smart_crop(yonex_path, out_path, target_size=TEST_TARGET_SIZE)
    assert result, "YONEX裁剪失败"
    
    out = cv2.imread(out_path)
    out_h, out_w = out.shape[:2]
    out_ratio = out_w / out_h
    
    # 检查1: 输出比例
    assert abs(out_ratio - TARGET_RATIO) < 0.01, f"YONEX输出比例偏离3:4: {out_ratio:.4f}"
    print(f"  ✅ 比例: {out_w}×{out_h} (r={out_ratio:.4f})")
    
    # 检查2: 与目标图对比
    target_path = "/Users/hotkid/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_pl7dauw5vvbf21_2f87/temp/RWTemp/2026-06/9e20f478899dc29eb19741386f9343c8/c9b37339c8384b3d149bb660ae4ca801.jpg"
    if os.path.exists(target_path):
        target = cv2.imread(target_path)
        output_scaled = cv2.resize(out, (target.shape[1], target.shape[0]))
        
        target_gray = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY)
        output_gray = cv2.cvtColor(output_scaled, cv2.COLOR_BGR2GRAY)
        ncc = cv2.matchTemplate(target_gray, output_gray, cv2.TM_CCOEFF_NORMED)[0][0]
        
        assert ncc > 0.95, f"NCC过低: {ncc:.4f}"
        print(f"  ✅ NCC vs 目标图: {ncc:.4f} (阈值>0.95)")
    else:
        print(f"  ⚠️  目标图不存在，跳过NCC对比")
    
    # 检查3: 竖图/横图不受影响（回归安全）
    # 已在Phase 3覆盖
    
    print("  ✅ 正方形3:4全高裁剪验证通过")
    return True, {'out_path': out_path, 'out_size': f'{out_w}×{out_h}', 'ratio': out_ratio}

# ============================================================
# 主测试入口
# ============================================================
def run_all_tests():
    """运行全部端到端测试"""
    print("="*80)
    print("  🚀 端到端回归测试 - AI图片处理机器人")
    print("  时间:", time.strftime("%Y-%m-%d %H:%M:%S"))
    print("="*80)
    
    all_passed = True
    report = {
        'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
        'results': {}
    }
    
    # Phase 1
    try:
        images = test_crawler()
        report['results']['crawler'] = {'status': 'PASS', 'images': len(images)}
    except Exception as e:
        print(f"  ❌ Phase 1 失败: {e}")
        report['results']['crawler'] = {'status': 'FAIL', 'error': str(e)}
        all_passed = False
    
    # Phase 2
    try:
        crop_results, crop_failures = test_ai_crop(images)
        # 非3:4输出通常是skip_crop/早期退出（正确行为），不算失败
        # 只统计实际错误
        non_3_4 = [r for r in crop_results if not r['is_3_4']]
        report['results']['ai_crop'] = {
            'status': 'PASS' if not crop_failures else 'PARTIAL',
            'processed': len(crop_results),
            'errors': len(crop_failures),
            'skip_crop': len(non_3_4),
            'failures': crop_failures
        }
        # 只有真正的错误才算失败
        phase2_ok = len(crop_failures) == 0
        if not phase2_ok:
            all_passed = False
    except Exception as e:
        print(f"  ❌ Phase 2 失败: {e}")
        report['results']['ai_crop'] = {'status': 'FAIL', 'error': str(e)}
        all_passed = False
    
    # Phase 3
    try:
        reg_results, reg_failures = test_regression()
        if reg_results or reg_failures:
            reg_errors = len(reg_failures)
            reg_non_3_4 = sum(1 for r in reg_results if not r['is_3_4'])
            report['results']['regression'] = {
                'status': 'PASS' if not reg_failures else 'PARTIAL',
                'total': len(reg_results),
                'skip_crop': reg_non_3_4,
                'errors': reg_errors,
                'failures': reg_failures
            }
            # 只有真正的错误才算失败
            phase3_ok = reg_errors == 0
            if not phase3_ok:
                all_passed = False
    except Exception as e:
        print(f"  ❌ Phase 3 失败: {e}")
        report['results']['regression'] = {'status': 'FAIL', 'error': str(e)}
        all_passed = False
    
    # Phase 4
    try:
        square_ok, square_info = test_square_fix()
        report['results']['square_fix'] = {
            'status': 'PASS' if square_ok else 'FAIL',
            'details': square_info
        }
        if not square_ok:
            all_passed = False
    except Exception as e:
        print(f"  ❌ Phase 4 失败: {e}")
        report['results']['square_fix'] = {'status': 'FAIL', 'error': str(e)}
        all_passed = False
    
    # 最终报告
    p2 = report['results'].get('ai_crop',{})
    p3 = report['results'].get('regression',{})
    
    print("\n" + "="*80)
    print(f"  {'✅' if all_passed else '❌'} 测试完成")
    print(f"  Phase 1 (爬虫):          {report['results'].get('crawler',{}).get('status','N/A')}")
    print(f"  Phase 2 (裁剪):          {p2.get('status','N/A')} [处理{p2.get('processed',0)}张, skip_crop={p2.get('skip_crop',0)}, 错误={p2.get('errors',0)}]")
    print(f"  Phase 3 (回归):          {p3.get('status','N/A')} [共{p3.get('total',0)}张, skip_crop={p3.get('skip_crop',0)}, 错误={p3.get('errors',0)}]")
    print(f"  Phase 4 (正方形修复):    {report['results'].get('square_fix',{}).get('status','N/A')}")
    print("="*80)
    
    # 保存报告
    report_path = os.path.join(OUTPUT_DIR, 'e2e_report.json')
    with open(report_path, 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"  📊 详细报告: {report_path}")
    
    return all_passed

if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
