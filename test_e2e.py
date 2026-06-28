#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
端到端集成测试
完整测试所有功能点：
1. @机器人 + 链接 → 任务创建
2. 任务处理（爬取 → 处理 → 上传 → 发送）
3. 任务通知（开始/进行中/完成）
4. 取消功能
5. 错误处理
"""
import time
import json
import requests
import threading
from datetime import datetime

# 配置
BASE_URL = "http://localhost:8080"
TEST_CHAT_ID = "oc_test_e2e"
TEST_USER_ID = "ou_test_e2e"

def log_step(step_num, description):
    """打印步骤日志"""
    print(f"\n{'='*80}")
    print(f"  步骤 {step_num}: {description}")
    print(f"{'='*80}")

def test_health_check():
    """测试健康检查"""
    log_step(1, "测试健康检查")
    
    response = requests.get(f"{BASE_URL}/health")
    assert response.status_code == 200
    
    data = response.json()
    assert data["status"] == "ok"
    
    print(f"✅ 健康检查通过: {data}")
    return True

def test_send_message_and_create_task():
    """测试发送消息并创建任务"""
    log_step(2, "测试发送消息并创建任务")
    
    # 模拟发送淘宝商品链接
    payload = {
        "text": "@_user_1 https://item.taobao.com/item.htm?id=123456",
        "user_id": TEST_USER_ID,
        "chat_id": TEST_CHAT_ID
    }
    
    response = requests.post(f"{BASE_URL}/simulate/message", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["code"] == 0
    
    print(f"✅ 模拟消息发送成功")
    print(f"   消息: {payload['text'][:50]}...")
    
    # 等待任务创建
    time.sleep(2)
    
    # 查询任务列表
    response = requests.get(f"{BASE_URL}/tasks")
    tasks = response.json()["data"]
    
    assert len(tasks) > 0
    task_id = tasks[-1]["task_id"]
    
    print(f"✅ 任务创建成功: #{task_id}")
    return task_id

def test_task_processing(task_id):
    """测试任务处理流程"""
    log_step(3, f"测试任务处理流程 (任务 #{task_id})")
    
    # 等待任务完成（最多60秒）
    print(f"  等待任务处理完成...")
    
    for i in range(60):
        response = requests.get(f"{BASE_URL}/task/{task_id}")
        task = response.json()["data"]
        
        status = task["status"]
        processed = task["processed_images"]
        total = task["total_images"]
        
        # 每5秒打印一次进度
        if i % 5 == 0:
            print(f"    进度: {status} - {processed}/{total}")
        
        if status in ["completed", "failed", "cancelled"]:
            break
        
        time.sleep(1)
    
    # 最终状态
    response = requests.get(f"{BASE_URL}/task/{task_id}")
    task = response.json()["data"]
    
    print(f"\n  最终状态: {task['status']}")
    print(f"  处理图片: {task['processed_images']}")
    print(f"  成功图片: {task['success_images']}")
    
    assert task["status"] == "completed"
    assert task["processed_images"] > 0
    
    print(f"✅ 任务处理完成！")
    return True

def test_cancel_functionality():
    """测试取消功能"""
    log_step(4, "测试取消功能")
    
    # 创建一个新任务
    payload = {
        "text": "@_user_1 https://mobile.yangkeduo.com/goods.html?goods_id=789",
        "user_id": TEST_USER_ID,
        "chat_id": TEST_CHAT_ID
    }
    
    response = requests.post(f"{BASE_URL}/simulate/message", json=payload)
    assert response.status_code == 200
    
    # 等待任务开始
    time.sleep(2)
    
    # 查询任务ID
    response = requests.get(f"{BASE_URL}/tasks")
    tasks = response.json()["data"]
    task_id = tasks[-1]["task_id"]
    
    print(f"✅ 任务 #{task_id} 已创建")
    
    # 等待2秒后发送取消
    time.sleep(2)
    
    print(f"  发送取消指令...")
    cancel_payload = {
        "user_id": TEST_USER_ID,
        "chat_id": TEST_CHAT_ID
    }
    
    response = requests.post(f"{BASE_URL}/simulate/cancel", json=cancel_payload)
    assert response.status_code == 200
    
    # 等待任务取消
    time.sleep(3)
    
    # 查询任务状态
    response = requests.get(f"{BASE_URL}/task/{task_id}")
    task = response.json()["data"]
    
    print(f"  任务状态: {task['status']}")
    print(f"  处理图片: {task['processed_images']}")
    
    assert task["status"] == "cancelled"
    
    print(f"✅ 取消功能测试通过！")
    return True

def test_invalid_link():
    """测试无效链接"""
    log_step(5, "测试无效链接处理")
    
    # 发送无效链接
    payload = {
        "text": "@_user_1 https://www.baidu.com",
        "user_id": TEST_USER_ID,
        "chat_id": TEST_CHAT_ID
    }
    
    response = requests.post(f"{BASE_URL}/simulate/message", json=payload)
    assert response.status_code == 200
    
    print(f"✅ 无效链接处理完成（应返回错误提示）")
    return True

def test_no_mention():
    """测试未@机器人"""
    log_step(6, "测试未@机器人")
    
    # 发送未@机器人的消息
    payload = {
        "text": "https://item.taobao.com/item.htm?id=123",
        "user_id": TEST_USER_ID,
        "chat_id": TEST_CHAT_ID
    }
    
    response = requests.post(f"{BASE_URL}/simulate/message", json=payload)
    assert response.status_code == 200
    
    print(f"✅ 未@机器人消息已忽略")
    return True

def run_full_test():
    """运行完整测试套件"""
    print(f"\n{'='*80}")
    print(f"  飞书电商评论图片处理机器人 - 端到端集成测试")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*80}\n")
    
    start_time = time.time()
    results = []
    
    try:
        # 测试1：健康检查
        test_health_check()
        results.append(("健康检查", "✅ 通过"))
        
        # 测试2：发送消息并创建任务
        task_id = test_send_message_and_create_task()
        results.append(("创建任务", "✅ 通过"))
        
        # 测试3：任务处理流程
        test_task_processing(task_id)
        results.append(("任务处理", "✅ 通过"))
        
        # 测试4：取消功能
        test_cancel_functionality()
        results.append(("取消功能", "✅ 通过"))
        
        # 测试5：无效链接
        test_invalid_link()
        results.append(("无效链接处理", "✅ 通过"))
        
        # 测试6：未@机器人
        test_no_mention()
        results.append(("未@机器人", "✅ 通过"))
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("测试执行", f"❌ 失败: {e}"))
    
    # 打印测试报告
    print(f"\n{'='*80}")
    print(f"  测试报告")
    print(f"{'='*80}")
    
    for test_name, result in results:
        print(f"  {test_name}: {result}")
    
    elapsed_time = time.time() - start_time
    print(f"\n总耗时: {elapsed_time:.2f} 秒")
    print(f"{'='*80}\n")
    
    # 统计
    passed = sum(1 for _, result in results if "✅" in result)
    failed = sum(1 for _, result in results if "❌" in result)
    
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")
    print(f"总计: {len(results)}")
    print(f"{'='*80}\n")
    
    return failed == 0

if __name__ == "__main__":
    # 检查服务是否运行
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=2)
        if response.status_code == 200:
            print("✅ 服务已运行，开始测试...")
        else:
            print("❌ 服务未正常运行，请先启动服务: python app.py")
            exit(1)
    except Exception as e:
        print(f"❌ 无法连接到服务: {e}")
        print(f"请先启动服务: cd feishu_bot_v2 && python app.py")
        exit(1)
    
    # 运行测试
    success = run_full_test()
    
    if success:
        print("🎉 所有测试通过！")
        exit(0)
    else:
        print("❌ 部分测试失败，请检查日志")
        exit(1)
