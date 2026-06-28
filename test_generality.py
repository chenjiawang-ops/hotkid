#!/usr/bin/env python3
"""
通用性测试：验证自适应裁剪算法在多种输入场景下的表现
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))

import cv2
import numpy as np
from PIL import Image
from image_processor.processor import AIImageProcessor

# ── 原始测试图片 ──
BASE = '/Users/hotkid/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_pl7dauw5vvbf21_2f87/temp/RWTemp/2026-06'

IMAGE_POOL = {
    # 三个原始案例（有些在子文件夹中）
    'case1_luckin':     f'{BASE}/e04e0b7f9150609513a51edfc0299c27.jpg',  # 1080×1440 竖图
    'case2_sitting':    f'{BASE}/9e20f478899dc29eb19741386f9343c8/7cf8ad189e86e6104da7e4624da1c51c.jpg',   # 1300×975 横图
    'case3_lying':       f'{BASE}/11e6dc8586109fbcc7df8cc9cb5cea33.jpg',   # 1300×731 极横图
    # 额外图片
    'doll_tall':       f'{BASE}/9e20f478899dc29eb19741386f9343c8/e67ba2bdc7625c55fb58d2f5fa86c19e.jpg',   # 1300×1734 竖图
    'doll_wide_tall':  f'{BASE}/da596dfc0d4bc528cb6f218a82581e17.jpg',    # 865×1872 极竖图
    'doll_portrait':   f'{BASE}/0dc0a520a70ce49f6cf1149356de2b58.jpg',   # 1300×1733 竖图
}

OUTPUT_DIR = '/tmp/test_generality_v2'
os.makedirs(OUTPUT_DIR, exist_ok=True)

def create_variation(img_path, name, action, out_dir):
    """创建测试变体（裁切/旋转/偏移）"""
    img = cv2.imread(img_path)
    if img is None:
        return None
    h, w = img.shape[:2]
    path = os.path.join(out_dir, f'{name}.jpg')

    if action == 'crop_center_square':
        # 从中间裁出一个正方形 → 模拟正方图输入
        s = min(w, h)
        x = (w - s) // 2
        y = (h - s) // 2
        result = img[y:y+s, x:x+s]
    elif action == 'crop_left':
        # 从左边裁切 → 模拟主体偏左
        crop_w = min(w, int(h * 0.75))
        result = img[:, :crop_w]
    elif action == 'crop_right':
        # 从右边裁切 → 模拟主体偏右
        crop_w = min(w, int(h * 0.75))
        result = img[:, w-crop_w:]
    elif action == 'crop_top_heavy':
        # 裁掉底部 → 模拟主体偏高
        crop_h = int(h * 0.7)
        result = img[:crop_h, :]
    elif action == 'crop_bottom_heavy':
        # 裁掉顶部 → 模拟主体偏低
        crop_h = int(h * 0.7)
        result = img[h-crop_h:, :]
    elif action == 'narrow_vertical':
        # 裁成窄竖图
        crop_w = int(h * 0.55)
        x_mid = (w - crop_w) // 2
        result = img[:, x_mid:x_mid+crop_w]
    elif action == 'wide_landscape':
        # 裁成宽横图
        crop_h = int(w * 0.5)
        y_mid = (h - crop_h) // 2
        result = img[y_mid:y_mid+crop_h, :]
    elif action == 'horizontal_flip':
        result = cv2.flip(img, 1)
    else:
        return None

    cv2.imwrite(path, result, [cv2.IMWRITE_JPEG_QUALITY, 95])
    return path


def run_test(name, img_path, processor):
    """运行单次测试并返回结果摘要"""
    output_path = os.path.join(OUTPUT_DIR, f'{name}.jpg')
    result = processor.ai_smart_crop(img_path, output_path, target_size=1600)

    if not result:
        return {'name': name, 'status': 'FAIL', 'error': 'crop returned None',
                'output_size': 'N/A', 'ratio': 'N/A', 'ratio_ok': False}

    out_img = cv2.imread(output_path)
    if out_img is None:
        return {'name': name, 'status': 'FAIL', 'error': 'cannot read output',
                'output_size': 'N/A', 'ratio': 'N/A', 'ratio_ok': False}

    h, w = out_img.shape[:2]
    ratio = w / h if h > 0 else 0
    ratio_ok = abs(ratio - 0.75) < 0.001

    return {
        'name': name,
        'status': 'OK' if ratio_ok else 'RATIO_ERR',
        'output_size': f'{w}×{h}',
        'ratio': f'{ratio:.6f}',
        'ratio_ok': ratio_ok
    }


def main():
    processor = AIImageProcessor()
    results = []

    print("=" * 70)
    print("  通用性测试 — 自适应裁剪算法")
    print("=" * 70)

    # ── Part 1: 三案例回归测试 ──
    print("\n── Part 1: 三案例回归 ──")
    regression_cases = [
        ('r1_case1_luckin', IMAGE_POOL['case1_luckin']),
        ('r2_case2_sitting', IMAGE_POOL['case2_sitting']),
        ('r3_case3_lying', IMAGE_POOL['case3_lying']),
    ]
    for name, path in regression_cases:
        r = run_test(name, path, processor)
        results.append(r)
        icon = '✅' if r['ratio_ok'] else '❌'
        print(f"  {icon} {name}: {r['output_size']} ratio={r['ratio']}")

    # ── Part 2: 额外真实图片 ──
    print("\n── Part 2: 额外真实图片 ──")
    extra_cases = [
        ('e1_doll_tall', IMAGE_POOL['doll_tall']),
        ('e2_doll_portrait', IMAGE_POOL['doll_portrait']),
        ('e3_doll_wide_tall', IMAGE_POOL['doll_wide_tall']),
    ]
    for name, path in extra_cases:
        if os.path.exists(path):
            r = run_test(name, path, processor)
            results.append(r)
            icon = '✅' if r['ratio_ok'] else '❌'
            print(f"  {icon} {name}: {r['output_size']} ratio={r['ratio']}")
        else:
            print(f"  ⚠️  {name}: 图片不存在")

    # ── Part 3: 合成变体测试（模拟不同场景）──
    print("\n── Part 3: 合成变体（不同裁切/偏移场景）──")
    variations = [
        # 竖图变体
        ('v1_square_crop', IMAGE_POOL['case1_luckin'], 'crop_center_square'),
        ('v2_left_crop', IMAGE_POOL['case1_luckin'], 'crop_left'),
        ('v3_right_crop', IMAGE_POOL['case1_luckin'], 'crop_right'),
        ('v4_top_heavy', IMAGE_POOL['case1_luckin'], 'crop_top_heavy'),
        ('v5_bottom_heavy', IMAGE_POOL['case1_luckin'], 'crop_bottom_heavy'),
        ('v6_narrow_v', IMAGE_POOL['case1_luckin'], 'narrow_vertical'),
        ('v7_hflip_luckin', IMAGE_POOL['case1_luckin'], 'horizontal_flip'),
        # 横图变体
        ('v8_wide_l', IMAGE_POOL['case2_sitting'], 'wide_landscape'),
        ('v9_hflip_sitting', IMAGE_POOL['case2_sitting'], 'horizontal_flip'),
        # 极横图变体
        ('v10_wide_lying', IMAGE_POOL['case3_lying'], 'wide_landscape'),
        # 额外图变体
        ('v11_tall_square', IMAGE_POOL['doll_tall'], 'crop_center_square'),
        ('v12_tall_left', IMAGE_POOL['doll_tall'], 'crop_left'),
        ('v13_tall_right', IMAGE_POOL['doll_tall'], 'crop_right'),
    ]

    for name, src_path, action in variations:
        var_path = create_variation(src_path, name, action, OUTPUT_DIR)
        if var_path:
            r = run_test(name, var_path, processor)
            results.append(r)
            icon = '✅' if r['ratio_ok'] else '❌'
            print(f"  {icon} {name}: {r['output_size']} ratio={r['ratio']}")
        else:
            print(f"  ⚠️  {name}: 变体创建失败")

    # ── 总结 ──
    print("\n" + "=" * 70)
    total = len(results)
    ok = sum(1 for r in results if r['status'] == 'OK')
    fail = total - ok
    print(f"  结果: {ok}/{total} 通过, {fail} 失败")
    for r in results:
        if r['status'] != 'OK':
            print(f"    ❌ {r['name']}: {r.get('error', r['status'])}")

    # 全部输出为3:4比例 ✓
    all_correct_ratio = all(r['ratio_ok'] for r in results)
    print(f"  全部3:4比例: {'✅' if all_correct_ratio else '❌'}")

    print(f"\n  输出目录: {OUTPUT_DIR}")
    print("=" * 70)

    return results


if __name__ == '__main__':
    main()
