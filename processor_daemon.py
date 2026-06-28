#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地 Processor Daemon — OSS 任务轮询处理器

架构：
  FC Webhook → OSS (任务JSON) → 本地 Daemon → 爬取+AI处理 → 飞书发送

用法：
  python processor_daemon.py

依赖：
  - 飞书 API 密钥 (FEISHU_APP_ID, FEISHU_APP_SECRET)
  - 阿里云 OSS 凭证 (OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
  - Playwright + Chromium (爬虫)
  - OpenCV + Pillow (AI处理)

前置条件：
  - 已完成 setup.sh 安装
  - .env 文件中已配置密钥
"""

import os
import sys
import time
import json
import logging
import tempfile
import signal
import shutil
from datetime import datetime
from typing import Optional

# ── 环境配置 ──
def load_env():
    env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    # Only set if not already set (env var takes priority)
                    if key.strip() not in os.environ:
                        os.environ[key.strip()] = value.strip()

load_env()

# ── 日志 ──
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
log = logging.getLogger(__name__)

# ── 导入核心模块 ──
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from feishu_api import FeishuClient
    from crawlers.comment_crawler import RealTaobaoCrawler
    from image_processor.processor import AIImageProcessor
except ImportError as e:
    log.error(f"缺少核心模块: {e}")
    log.error("请先运行: bash setup.sh")
    sys.exit(1)

# ── OSS 导入 ──
try:
    import oss2
except ImportError:
    log.error("缺少 oss2 模块，请运行: pip install oss2")
    sys.exit(1)

# ── 配置 ──
POLL_INTERVAL = int(os.getenv('POLL_INTERVAL', '10'))  # 轮询间隔（秒）
MAX_IMAGES = int(os.getenv('MAX_IMAGES', '10'))
UPSCALE_FACTOR = int(os.getenv('IMAGE_UPSCALE_FACTOR', '2'))
CROP_RATIO = os.getenv('IMAGE_CROP_RATIO', '4:3')

# OSS 配置
OSS_ENDPOINT = os.getenv('OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
OSS_BUCKET_NAME = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
OSS_ACCESS_KEY_ID = os.getenv('OSS_ACCESS_KEY_ID') or os.getenv('ALIBABA_ACCESS_KEY_ID')
OSS_ACCESS_KEY_SECRET = os.getenv('OSS_ACCESS_KEY_SECRET') or os.getenv('ALIBABA_ACCESS_KEY_SECRET')

# ── 全局状态 ──
_running = True
_feishu_client: Optional[FeishuClient] = None
_ai_processor: Optional[AIImageProcessor] = None
_bucket: Optional[oss2.Bucket] = None


def signal_handler(sig, frame):
    global _running
    log.info("收到退出信号，正在安全关闭...")
    _running = False


def init_components() -> bool:
    """初始化所有组件"""
    global _feishu_client, _ai_processor, _bucket

    # 飞书客户端
    app_id = os.getenv('FEISHU_APP_ID')
    app_secret = os.getenv('FEISHU_APP_SECRET')
    if not app_id or not app_secret:
        log.error("缺少飞书配置！请在 .env 中设置 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
        return False
    _feishu_client = FeishuClient(app_id, app_secret)

    # AI 处理器
    _ai_processor = AIImageProcessor()

    # OSS 连接
    if OSS_ACCESS_KEY_ID and OSS_ACCESS_KEY_SECRET:
        auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
        _bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET_NAME)
        log.info(f"✅ OSS 已连接: {OSS_BUCKET_NAME}")
    else:
        log.warning("⚠️ OSS 未配置，将使用本地文件轮询模式（仅用于测试）")

    return True


def list_pending_tasks() -> list:
    """列出 OSS 中所有 pending 状态的任务"""
    tasks = []
    if not _bucket:
        return tasks

    try:
        for obj in _bucket.list_objects(prefix="tasks/", delimiter="/").object_list:
            filename = obj.key.split("/")[-1]
            if not filename.endswith(".json") or filename == "counter.json":
                continue
            try:
                result = _bucket.get_object(obj.key)
                task = json.loads(result.read().decode('utf-8'))
                if task.get("status") == "pending":
                    tasks.append(task)
            except Exception:
                continue
    except Exception as e:
        log.error(f"列出任务失败: {e}")

    return tasks


def claim_task(task_id: int) -> bool:
    """声明任务（标记为 running）"""
    if not _bucket:
        return False
    key = f"tasks/{task_id}.json"
    try:
        result = _bucket.get_object(key)
        task = json.loads(result.read().decode('utf-8'))
        if task.get("status") != "pending":
            return False
        task["status"] = "running"
        _bucket.put_object(key, json.dumps(task, ensure_ascii=False, indent=2))
        return True
    except Exception as e:
        log.error(f"声明任务 #{task_id} 失败: {e}")
        return False


def update_task(task_id: int, **kwargs):
    """更新任务状态"""
    if not _bucket:
        return
    key = f"tasks/{task_id}.json"
    try:
        result = _bucket.get_object(key)
        task = json.loads(result.read().decode('utf-8'))
        task.update(kwargs)
        if kwargs.get("status") in ("completed", "cancelled", "failed"):
            task["end_time"] = time.time()
        _bucket.put_object(key, json.dumps(task, ensure_ascii=False, indent=2))
    except Exception as e:
        log.error(f"更新任务 #{task_id} 失败: {e}")


def check_cancel(task_id: int) -> bool:
    """检查任务是否被取消"""
    if not _bucket:
        return False
    key = f"tasks/{task_id}.json"
    try:
        result = _bucket.get_object(key)
        task = json.loads(result.read().decode('utf-8'))
        return task.get("cancel_requested", False)
    except Exception:
        return False


def process_task(task: dict):
    """处理一个任务"""
    task_id = task["task_id"]
    chat_id = task["chat_id"]
    platform = task.get("platform", "taobao")
    product_url = task["product_url"]

    log.info(f"开始处理任务 #{task_id}: {platform} - {product_url[:60]}")

    # 发送开始通知
    _feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在爬取评论图片...")

    # ── 创建临时目录 ──
    work_dir = os.path.join(tempfile.gettempdir(), f"feishu_bot/{task_id}")
    images_dir = os.path.join(work_dir, "images")
    processed_dir = os.path.join(work_dir, "processed")
    os.makedirs(images_dir, exist_ok=True)
    os.makedirs(processed_dir, exist_ok=True)

    try:
        # ── Step 1: 爬取 ──
        cancel_fn = lambda: check_cancel(task_id)
        if platform == "taobao":
            crawler = RealTaobaoCrawler(cancel_checker=cancel_fn)
            image_paths = crawler.crawl_taobao(
                product_url, images_dir, max_images=MAX_IMAGES,
                chat_id=chat_id, feishu_client=_feishu_client
            )
        else:
            _feishu_client.send_text_message(chat_id, f"❌ 任务 #{task_id}: 不支持的平台 {platform}")
            update_task(task_id, status="failed", error_message=f"不支持的平台: {platform}")
            return

        if not image_paths:
            _feishu_client.send_text_message(chat_id, f"❌ 任务 #{task_id}: 未获取到评论图片")
            update_task(task_id, status="failed", error_message="未获取到图片")
            return

        if cancel_fn():
            _feishu_client.send_text_message(chat_id, f"🛑 任务 #{task_id} 已取消")
            update_task(task_id, status="cancelled")
            return

        update_task(task_id, total_images=len(image_paths))
        log.info(f"任务 #{task_id}: 爬取完成，{len(image_paths)}张")

        # ── Step 2: AI处理 ──
        _feishu_client.send_text_message(chat_id, f"⏳ 任务 #{task_id} 正在AI处理图片...")
        processed = _ai_processor.process_images(
            image_paths, processed_dir,
            crop_ratio=CROP_RATIO, upscale_factor=UPSCALE_FACTOR
        )

        success_count = 0
        for img_path in processed:
            if cancel_fn():
                break
            # Upload to Feishu
            image_key = _feishu_client.upload_image(img_path)
            if image_key:
                _feishu_client.send_image_message(chat_id, image_key)
                success_count += 1
                time.sleep(0.5)  # 避免飞书限流

        # ── 完成 ──
        elapsed = time.time() - task.get("start_time", time.time())
        msg = (
            f"✅ 任务 #{task_id} 完成！\n"
            f"📷 成功: {success_count}/{len(processed)} 张\n"
            f"⏱️ 耗时: {elapsed:.0f}秒"
        )
        _feishu_client.send_text_message(chat_id, msg)
        update_task(
            task_id, status="completed",
            success_images=success_count,
            total_images=len(image_paths),
            processed_images=len(processed)
        )
        log.info(f"任务 #{task_id}: 完成！{success_count}/{len(processed)}张, {elapsed:.0f}s")

    except Exception as e:
        log.error(f"任务 #{task_id} 失败: {e}", exc_info=True)
        _feishu_client.send_text_message(chat_id, f"❌ 任务 #{task_id} 处理失败: {str(e)[:200]}")
        update_task(task_id, status="failed", error_message=str(e)[:500])

    finally:
        # 清理临时文件
        try:
            shutil.rmtree(work_dir)
        except Exception:
            pass


def run_loop():
    """主循环：轮询 OSS 任务"""
    log.info("🚀 Processor Daemon 启动")
    log.info(f"   OSS: {OSS_BUCKET_NAME}@{OSS_ENDPOINT}")
    log.info(f"   轮询间隔: {POLL_INTERVAL}s")
    log.info(f"   按 Ctrl+C 停止")

    stats = {"processed": 0, "errors": 0}

    while _running:
        try:
            tasks = list_pending_tasks()
            if tasks:
                log.info(f"发现 {len(tasks)} 个待处理任务")
                for task in tasks:
                    if not _running:
                        break
                    task_id = task["task_id"]
                    if claim_task(task_id):
                        process_task(task)
                        stats["processed"] += 1
                    time.sleep(2)  # 任务间隔

            # 打印状态（每30轮）
            stats["processed"] = stats.get("processed", 0)
            if stats["processed"] > 0 and stats["processed"] % 5 == 0:
                log.info(f"📊 统计: 已处理 {stats['processed']} 个任务")

        except Exception as e:
            log.error(f"轮询异常: {e}")
            stats["errors"] += 1

        # 等待下一次轮询
        for _ in range(POLL_INTERVAL):
            if not _running:
                break
            time.sleep(1)

    log.info(f"👋 Processor Daemon 已停止 (处理了 {stats.get('processed', 0)} 个任务)")


def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    print("=" * 60)
    print("  飞书电商评论图片处理机器人 — Processor Daemon")
    print("=" * 60)
    print(f"  Python: {sys.version.split()[0]}")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    if not init_components():
        sys.exit(1)

    print()
    run_loop()


if __name__ == "__main__":
    main()
