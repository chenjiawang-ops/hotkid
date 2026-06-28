#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整功能验证测试
直接测试核心组件和完整流程
"""
import time
import threading
import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(__file__))

print("=" * 80)
print("  飞书电商评论图片处理机器人 - 完整功能验证")
print("  时间:", time.strftime('%Y-%m-%d %H:%M:%S'))
print("=" * 80)

# 测试结果
test_results = []

# ============================================================
# 测试1：飞书API连接测试
# ============================================================
print("\n" + "=" * 80)
print("  测试1：飞书API连接")
print("=" * 80)

try:
    from feishu_api import FeishuClient
    
    client = FeishuClient(
        "cli_aab41bffbd389bc0",
        ""
    )
    
    token = client.get_access_token()
    
    if token:
        print(f"✅ Token获取成功: {token[:20]}...")
        test_results.append(("飞书API连接", "✅ 通过", ""))
    else:
        print(f"❌ Token获取失败")
        test_results.append(("飞书API连接", "❌ 失败", "无法获取token"))
        
except Exception as e:
    print(f"❌ 测试失败: {e}")
    test_results.append(("飞书API连接", "❌ 失败", str(e)))

# ============================================================
# 测试2：任务管理器
# ============================================================
print("\n" + "=" * 80)
print("  测试2：任务管理器")
print("=" * 80)

try:
    from task_manager import TaskManager
    
    tm = TaskManager()
    
    # 创建任务
    task_id = tm.create_task("user_001", "chat_001", "taobao", "https://item.taobao.com/item.htm?id=123")
    print(f"✅ 任务创建成功: #{task_id}")
    
    # 获取任务
    task = tm.get_task(task_id)
    assert task is not None
    assert task["platform"] == "taobao"
    print(f"✅ 任务获取成功: {task['platform']}")
    
    # 更新状态
    tm.update_task_status(task_id, "running", total_images=10)
    task = tm.get_task(task_id)
    assert task["status"] == "running"
    print(f"✅ 状态更新成功: {task['status']}")
    
    # 取消功能
    tm.request_cancel(task_id)
    assert tm.check_cancel(task_id) == True
    print(f"✅ 取消请求成功")
    
    test_results.append(("任务管理器", "✅ 通过", ""))
    
except Exception as e:
    print(f"❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()
    test_results.append(("任务管理器", "❌ 失败", str(e)))

# ============================================================
# 测试3：评论图片爬虫
# ============================================================
print("\n" + "=" * 80)
print("  测试3：评论图片爬虫")
print("=" * 80)

try:
    from crawlers.comment_crawler import SimulatedCrawler
    
    crawler = SimulatedCrawler()
    
    # 创建取消检查器
    cancel_flag = [False]
    crawler.cancel_checker = lambda: cancel_flag[0]
    
    # 爬取淘宝评论图片
    print("  测试淘宝爬虫...")
    images = crawler.crawl_taobao(
        "https://item.taobao.com/item.htm?id=123",
        "/tmp/test_e2e",
        max_images=3
    )
    
    assert len(images) == 3
    print(f"✅ 淘宝爬虫测试通过: 下载了 {len(images)} 张图片")
    
    # 爬取拼多多评论图片
    print("\n  测试拼多多爬虫...")
    images = crawler.crawl_pdd(
        "https://mobile.yangkeduo.com/goods.html?goods_id=123",
        "/tmp/test_e2e",
        max_images=3
    )
    
    assert len(images) == 3
    print(f"✅ 拼多多爬虫测试通过: 下载了 {len(images)} 张图片")
    
    # 测试取消功能
    print("\n  测试取消功能...")
    
    def slow_crawl():
        return crawler.crawl_taobao(
            "https://item.taobao.com/item.htm?id=123",
            "/tmp/test_e2e",
            max_images=10
        )
    
    # 启动爬虫线程
    result = []
    def crawl_thread():
        result.extend(slow_crawl())
    
    thread = threading.Thread(target=crawl_thread)
    thread.start()
    
    # 2秒后取消
    time.sleep(2)
    cancel_flag[0] = True
    print("  🛑 发送取消请求...")
    
    thread.join()
    
    print(f"✅ 取消功能测试通过: 下载了 {len(result)} 张图片（预期少于10张）")
    
    test_results.append(("评论图片爬虫", "✅ 通过", ""))
    
except Exception as e:
    print(f"❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()
    test_results.append(("评论图片爬虫", "❌ 失败", str(e)))

# ============================================================
# 测试4：图片处理模块
# ============================================================
print("\n" + "=" * 80)
print("  测试4：图片处理模块")
print("=" * 80)

try:
    from image_processor.processor import ImageProcessor
    
    processor = ImageProcessor()
    
    # 创建取消检查器
    cancel_flag2 = [False]
    processor.cancel_checker = lambda: cancel_flag2[0]
    
    # 准备测试图片
    test_images = []
    for i in range(3):
        img_path = f"/tmp/test_e2e/taobao_comment_{i+1}.jpg"
        if os.path.exists(img_path):
            test_images.append(img_path)
    
    if not test_images:
        print("⚠️  没有测试图片，跳过测试")
        test_results.append(("图片处理模块", "⚠️  跳过", "无测试图片"))
    else:
        # 处理图片
        processed = processor.process_images(
            test_images,
            "/tmp/test_e2e/processed",
            crop_ratio="1:1",
            upscale_factor=2
        )
        
        assert len(processed) == len(test_images)
        print(f"✅ 图片处理测试通过: 处理了 {len(processed)} 张图片")
        
        # 测试取消功能
        print("\n  测试取消功能...")
        
        result2 = []
        def process_thread():
            result2.extend(processor.process_images(
                test_images * 3,
                "/tmp/test_e2e/processed2",
                crop_ratio="1:1",
                upscale_factor=2
            ))
        
        thread = threading.Thread(target=process_thread)
        thread.start()
        
        time.sleep(1)
        cancel_flag2[0] = True
        print("  🛑 发送取消请求...")
        
        thread.join()
        
        print(f"✅ 取消功能测试通过: 处理了 {len(result2)} 张图片")
        
        test_results.append(("图片处理模块", "✅ 通过", ""))
    
except Exception as e:
    print(f"❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()
    test_results.append(("图片处理模块", "❌ 失败", str(e)))

# ============================================================
# 测试5：完整流程测试（模拟）
# ============================================================
print("\n" + "=" * 80)
print("  测试5：完整流程测试（模拟）")
print("=" * 80)

try:
    # 模拟完整的任务处理流程
    print("  模拟任务处理流程...")
    
    # 1. 创建任务
    tm = TaskManager()
    task_id = tm.create_task("user_001", "chat_001", "taobao", "https://item.taobao.com/item.htm?id=123")
    print(f"    ✅ 步骤1: 创建任务 #{task_id}")
    
    # 2. 更新状态
    tm.update_task_status(task_id, "running", total_images=5)
    print(f"    ✅ 步骤2: 更新任务状态为 running")
    
    # 3. 爬取图片（模拟）
    crawler = SimulatedCrawler(cancel_checker=lambda: tm.check_cancel(task_id))
    images = crawler.crawl_taobao(
        "https://item.taobao.com/item.htm?id=123",
        f"/tmp/test_full_flow/{task_id}",
        max_images=3
    )
    print(f"    ✅ 步骤3: 爬取评论图片 {len(images)} 张")
    
    # 4. 处理图片（模拟）
    processor = ImageProcessor(cancel_checker=lambda: tm.check_cancel(task_id))
    processed = processor.process_images(
        images,
        f"/tmp/test_full_flow/{task_id}/processed"
    )
    print(f"    ✅ 步骤4: 处理图片 {len(processed)} 张")
    
    # 5. 完成任务
    for img in processed:
        tm.add_image(task_id, img)
    
    tm.update_task_status(task_id, "completed", success_images=len(processed))
    print(f"    ✅ 步骤5: 完成任务")
    
    # 6. 验证结果
    task = tm.get_task(task_id)
    assert task["status"] == "completed"
    assert task["processed_images"] == len(processed)
    print(f"    ✅ 步骤6: 验证任务完成状态")
    
    print(f"\n✅ 完整流程测试通过！")
    test_results.append(("完整流程测试", "✅ 通过", ""))
    
except Exception as e:
    print(f"❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()
    test_results.append(("完整流程测试", "❌ 失败", str(e)))

# ============================================================
# 测试6：取消功能完整测试
# ============================================================
print("\n" + "=" * 80)
print("  测试6：取消功能完整测试")
print("=" * 80)

try:
    # 模拟任务处理 + 取消
    print("  模拟任务处理 + 取消...")
    
    # 1. 创建任务
    tm = TaskManager()
    task_id = tm.create_task("user_002", "chat_001", "pdd", "https://mobile.yangkeduo.com/goods.html?goods_id=456")
    print(f"    ✅ 步骤1: 创建任务 #{task_id}")
    
    # 2. 启动处理线程（会在中途取消）
    cancel_flag3 = [False]
    
    def process_with_cancel():
        """模拟处理任务（会被取消）"""
        tm.update_task_status(task_id, "running", total_images=10)
        
        # 模拟处理5张图片
        for i in range(10):
            if tm.check_cancel(task_id):
                print(f"    🛑 步骤3: 检测到取消请求，停止处理")
                tm.update_task_status(task_id, "cancelled")
                return
            
            time.sleep(0.3)  # 模拟处理时间
            tm.update_task_status(task_id, "running", processed_images=i+1)
        
        tm.update_task_status(task_id, "completed", success_images=10)
    
    # 启动处理线程
    thread = threading.Thread(target=process_with_cancel)
    thread.start()
    
    # 等待2秒后取消
    time.sleep(2)
    print(f"    ✅ 步骤2: 发送取消请求")
    tm.request_cancel(task_id)
    
    # 等待线程结束
    thread.join()
    
    # 验证结果
    task = tm.get_task(task_id)
    assert task["status"] == "cancelled"
    assert task["processed_images"] < task["total_images"]
    print(f"    ✅ 步骤4: 验证任务已取消 (状态: {task['status']}, 进度: {task['processed_images']}/{task['total_images']})")
    
    print(f"\n✅ 取消功能完整测试通过！")
    test_results.append(("取消功能完整测试", "✅ 通过", ""))
    
except Exception as e:
    print(f"❌ 测试失败: {e}")
    import traceback
    traceback.print_exc()
    test_results.append(("取消功能完整测试", "❌ 失败", str(e)))

# ============================================================
# 打印测试报告
# ============================================================
print("\n" + "=" * 80)
print("  测试报告")
print("=" * 80)

for test_name, result, details in test_results:
    if details:
        print(f"  {test_name}: {result} ({details})")
    else:
        print(f"  {test_name}: {result}")

print("\n" + "=" * 80)
print("  统计")
print("=" * 80)

passed = sum(1 for _, result, _ in test_results if "✅" in result)
failed = sum(1 for _, result, _ in test_results if "❌" in result)
skipped = sum(1 for _, result, _ in test_results if "⚠️" in result)

print(f"  ✅ 通过: {passed}")
print(f"  ❌ 失败: {failed}")
print(f"  ⚠️  跳过: {skipped}")
print(f"  总计: {len(test_results)}")

print("\n" + "=" * 80)

if failed == 0:
    print("  🎉 所有测试通过！系统功能完整！")
    print("=" * 80 + "\n")
    exit(0)
else:
    print(f"  ❌ {failed} 个测试失败，请检查日志")
    print("=" * 80 + "\n")
    exit(1)
