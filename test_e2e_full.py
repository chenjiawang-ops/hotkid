#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端到端测试脚本 - 完整流程
================================
1. 淘宝爬取 (RealTaobaoCrawler + Playwright)
2. AI 智能裁剪 + 高清放大 (AIImageProcessor)
3. 飞书消息发送 (FeishuClient)

用法: python test_e2e_full.py
"""

import os
import sys
import time
import json
import tempfile
import shutil
from datetime import datetime

# 确保在项目目录
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ========== 配置 ==========
FEISHU_APP_ID = os.getenv('FEISHU_APP_ID')
FEISHU_APP_SECRET = os.getenv('FEISHU_APP_SECRET')
if not FEISHU_APP_ID or not FEISHU_APP_SECRET:
    print("❌ 缺少飞书配置！请设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
    sys.exit(1)

# 真实飞书群 chat_id
REAL_CHAT_ID = os.getenv('CHAT_ID', 'oc_dca9df926dc6d8548845b7f382ff95a2')

# 淘宝商品链接（短链）
TAOBAO_SHORT_URL = ('https://e.tb.cn/h.RIv9ekWXRkPcmmz'
                    '?tk=clh9gREYXui')

# 输出目录
OUTPUT_ROOT = os.path.join(tempfile.gettempdir(), 'feishu_bot_e2e_test')
CRAWL_DIR = os.path.join(OUTPUT_ROOT, 'crawled')
PROCESSED_DIR = os.path.join(OUTPUT_ROOT, 'processed')
REPORT_FILE = os.path.join(OUTPUT_ROOT, 'e2e_report.json')

# 爬取参数
MAX_IMAGES = 10           # 最多爬取图片数
UPSCALE_FACTOR = 2        # 放大倍数


def log(msg: str, level: str = "INFO"):
    """统一日志"""
    ts = datetime.now().strftime('%H:%M:%S')
    prefix = {'INFO': '📋', 'OK': '✅', 'ERR': '❌', 'WARN': '⚠️', 'STEP': '🚀'}.get(level, '')
    print(f"[{ts}] {prefix} {msg}")


def step_header(title: str):
    """打印步骤标题"""
    w = 70
    print(f"\n{'='*w}")
    print(f"  {title}")
    print(f"{'='*w}")


def setup_dirs():
    """创建输出目录"""
    for d in [OUTPUT_ROOT, CRAWL_DIR, PROCESSED_DIR]:
        os.makedirs(d, exist_ok=True)
    log(f"输出目录: {OUTPUT_ROOT}")


def import_components():
    """导入所有组件，验证可用性"""
    log("导入组件模块...", "STEP")

    components = {}

    # 1. 飞书客户端
    try:
        from feishu_api import FeishuClient
        client = FeishuClient(FEISHU_APP_ID, FEISHU_APP_SECRET)
        token = client.get_access_token()
        if token:
            log(f"飞书API token 获取成功: {token[:15]}...", "OK")
            components['feishu'] = client
        else:
            log("飞书API token 获取失败！", "ERR")
            return None
    except Exception as e:
        log(f"飞书客户端导入失败: {e}", "ERR")
        return None

    # 2. 淘宝爬虫
    try:
        from crawlers.comment_crawler import RealTaobaoCrawler
        log("RealTaobaoCrawler 导入成功", "OK")
        components['crawler'] = RealTaobaoCrawler
    except Exception as e:
        log(f"淘宝爬虫导入失败: {e}", "ERR")
        return None

    # 3. AI 图片处理器
    try:
        from image_processor.processor import AIImageProcessor
        processor = AIImageProcessor()
        components['processor'] = processor
        if processor.face_cascade:
            log("人脸检测器加载成功", "OK")
        else:
            log("人脸检测器未加载（非致命）", "WARN")
        log("AIImageProcessor 初始化成功", "OK")
    except Exception as e:
        log(f"AI处理器导入失败: {e}", "ERR")
        return None

    # 4. 验证 Playwright
    try:
        import playwright
        log(f"Playwright 可用: {playwright.__version__ if hasattr(playwright, '__version__') else 'OK'}", "OK")
    except ImportError:
        log("Playwright 未安装！", "ERR")
        return None

    return components


def crawl_taobao(feishu_client, chat_id: str):
    """步骤1: 爬取淘宝评论图"""
    step_header("步骤 1: 爬取淘宝评论图片")

    from crawlers.comment_crawler import RealTaobaoCrawler

    crawler = RealTaobaoCrawler()
    log(f"开始爬取: {TAOBAO_SHORT_URL}")

    start = time.time()
    try:
        images = crawler.crawl_taobao(
            product_url=TAOBAO_SHORT_URL,
            output_dir=CRAWL_DIR,
            max_images=MAX_IMAGES,
            chat_id=chat_id,
            feishu_client=feishu_client,
        )
        elapsed = time.time() - start

        if images:
            log(f"爬取完成! 获得 {len(images)} 张图片 (耗时 {elapsed:.1f}s)", "OK")
            for img in images:
                size = os.path.getsize(img)
                log(f"  - {os.path.basename(img)} ({size:,} bytes)")
        else:
            log(f"爬取结果为空 (耗时 {elapsed:.1f}s)", "WARN")

        return images
    except Exception as e:
        elapsed = time.time() - start
        log(f"爬取异常 (耗时 {elapsed:.1f}s): {e}", "ERR")
        import traceback
        traceback.print_exc()
        return []


def process_images(image_paths: list):
    """步骤2: AI 智能处理图片"""
    step_header("步骤 2: AI 智能图片处理")

    if not image_paths:
        log("无图片需要处理", "WARN")
        return []

    from image_processor.processor import AIImageProcessor

    processor = AIImageProcessor()
    start = time.time()

    try:
        processed = processor.process_images(
            image_paths=image_paths,
            output_dir=PROCESSED_DIR,
            crop_ratio="4:3",
            upscale_factor=UPSCALE_FACTOR,
        )
        elapsed = time.time() - start

        if processed:
            log(f"AI处理完成! {len(processed)}/{len(image_paths)} 张 (耗时 {elapsed:.1f}s)", "OK")
            for img in processed:
                size = os.path.getsize(img)
                log(f"  - {os.path.basename(img)} ({size:,} bytes)")
        else:
            log(f"AI处理结果为空", "WARN")

        return processed
    except Exception as e:
        elapsed = time.time() - start
        log(f"AI处理异常: {e}", "ERR")
        import traceback
        traceback.print_exc()
        return []


def send_to_feishu(feishu_client, chat_id: str, processed_images: list, task_id: int):
    """步骤3: 上传并发送图片到飞书群"""
    step_header("步骤 3: 发送图片到飞书群")

    if not processed_images:
        log("无图片需要发送", "WARN")
        feishu_client.send_text_message(chat_id, f"❌ E2E 测试 #{task_id}: 未获取到图片")
        return 0

    # 发送开始通知
    feishu_client.send_text_message(
        chat_id,
        f"🤖 E2E 端到端测试 #{task_id}\n"
        f"共 {len(processed_images)} 张图片处理完成，正在发送..."
    )

    success = 0
    fail = 0

    for i, img_path in enumerate(processed_images):
        filename = os.path.basename(img_path)
        size_kb = os.path.getsize(img_path) / 1024

        log(f"发送 {i+1}/{len(processed_images)}: {filename} ({size_kb:.0f}KB)")

        # 上传图片到飞书
        image_key = feishu_client.upload_image(img_path)
        if not image_key:
            log(f"  上传失败!", "ERR")
            fail += 1
            continue

        # 发送图片消息
        result = feishu_client.send_image_message(chat_id, image_key)
        if result:
            log(f"  发送成功!", "OK")
            success += 1
        else:
            log(f"  发送失败!", "ERR")
            fail += 1

        time.sleep(0.5)  # 避免频率限制

    # 发送完成通知
    if success > 0:
        feishu_client.send_text_message(
            chat_id,
            f"🎉 E2E 测试 #{task_id} 完成!\n"
            f"成功发送: {success}/{len(processed_images)} 张图片\n"
            f"处理器: OpenCV SIFT + Lanczos 2x 放大"
        )
    else:
        feishu_client.send_text_message(
            chat_id,
            f"❌ E2E 测试 #{task_id} 失败\n所有图片发送失败"
        )

    log(f"发送结果: 成功 {success}, 失败 {fail}", "OK" if success > 0 else "ERR")
    return success


def generate_report(images_crawled: list, images_processed: list, sent_count: int, timings: dict):
    """生成测试报告"""
    step_header("测试报告")

    report = {
        'timestamp': datetime.now().isoformat(),
        'test_url': TAOBAO_SHORT_URL,
        'chat_id': REAL_CHAT_ID,
        'results': {
            'crawl': {
                'success': len(images_crawled) > 0,
                'count': len(images_crawled),
                'duration_sec': round(timings.get('crawl', 0), 1),
            },
            'ai_process': {
                'success': len(images_processed) > 0,
                'count': len(images_processed),
                'total_of_crawled': len(images_crawled),
                'duration_sec': round(timings.get('process', 0), 1),
            },
            'feishu_send': {
                'success': sent_count > 0,
                'sent': sent_count,
                'total': len(images_processed),
                'duration_sec': round(timings.get('send', 0), 1),
            },
        },
        'overall_success': sent_count > 0,
        'total_duration_sec': round(sum(timings.values()), 1),
    }

    with open(REPORT_FILE, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 打印报告
    print(f"\n{'='*70}")
    print(f"  📊 端到端测试报告")
    print(f"{'='*70}")
    print(f"  时间: {report['timestamp']}")
    print(f"  链接: {TAOBAO_SHORT_URL}")
    print(f"  群ID: {REAL_CHAT_ID}")
    print()
    print(f"  📷 爬取: {'✅' if report['results']['crawl']['success'] else '❌'} "
          f"{report['results']['crawl']['count']}张 "
          f"({report['results']['crawl']['duration_sec']}s)")
    print(f"  🤖 AI处理: {'✅' if report['results']['ai_process']['success'] else '❌'} "
          f"{report['results']['ai_process']['count']}/{report['results']['ai_process']['total_of_crawled']}张 "
          f"({report['results']['ai_process']['duration_sec']}s)")
    print(f"  ✉️  发送: {'✅' if report['results']['feishu_send']['success'] else '❌'} "
          f"{report['results']['feishu_send']['sent']}/{report['results']['feishu_send']['total']}张 "
          f"({report['results']['feishu_send']['duration_sec']}s)")
    print(f"  {'─'*50}")
    print(f"  ⏱️  总耗时: {report['total_duration_sec']}s")
    print(f"  🎯 整体结果: {'✅ 成功' if report['overall_success'] else '❌ 失败'}")
    print(f"{'='*70}")

    return report


def main():
    """主流程"""
    task_id = int(time.time()) % 100000

    print(f"\n{'#'*70}")
    print(f"#  飞书机器人端到端测试 #{task_id}")
    print(f"#  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'#'*70}")

    timings = {}

    # 0. 准备环境
    step_header("步骤 0: 准备环境")
    setup_dirs()

    # 导入组件
    comps = import_components()
    if not comps:
        log("组件导入失败，测试终止", "ERR")
        return 1

    feishu = comps['feishu']

    # 发送测试开始通知
    feishu.send_text_message(
        REAL_CHAT_ID,
        f"🚀 E2E 端到端测试 #{task_id} 开始\n"
        f"目标: 淘宝评论图自动爬取+AI处理+发送\n"
        f"链接: {TAOBAO_SHORT_URL[:50]}..."
    )

    # 1. 爬取
    t0 = time.time()
    images_crawled = crawl_taobao(feishu, REAL_CHAT_ID)
    timings['crawl'] = time.time() - t0

    if not images_crawled:
        log("爬取失败，测试终止", "ERR")
        feishu.send_text_message(REAL_CHAT_ID, f"❌ E2E 测试 #{task_id}: 爬取失败")
        return 1

    # 2. AI 处理
    t0 = time.time()
    images_processed = process_images(images_crawled)
    timings['process'] = time.time() - t0

    if not images_processed:
        log("AI处理失败，测试终止", "ERR")
        feishu.send_text_message(REAL_CHAT_ID, f"❌ E2E 测试 #{task_id}: AI处理失败")
        return 1

    # 3. 发送到飞书
    t0 = time.time()
    sent_count = send_to_feishu(feishu, REAL_CHAT_ID, images_processed, task_id)
    timings['send'] = time.time() - t0

    # 4. 生成报告
    report = generate_report(images_crawled, images_processed, sent_count, timings)

    return 0 if report['overall_success'] else 1


if __name__ == '__main__':
    rc = main()
    print(f"\n退出码: {rc}")
    sys.exit(rc)
