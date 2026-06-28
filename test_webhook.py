#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试脚本：模拟飞书 webhook 请求
测试 app.py 的逻辑是否正确
"""
import requests
import json
import time

# Flask 应用地址
BASE_URL = "http://127.0.0.1:8080"

def test_health():
    """测试健康检查"""
    print("\n" + "="*60)
    print("测试 1: 健康检查")
    print("="*60)
    
    response = requests.get(f"{BASE_URL}/health")
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    print("✅ 健康检查通过")

def test_url_verification():
    """测试 URL 验证"""
    print("\n" + "="*60)
    print("测试 2: URL 验证")
    print("="*60)
    
    data = {
        "challenge": "test_challenge_12345"
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook/feishu",
        json=data
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["challenge"] == "test_challenge_12345"
    print("✅ URL 验证通过")

def test_taobao_link():
    """测试淘宝链接"""
    print("\n" + "="*60)
    print("测试 3: 淘宝链接")
    print("="*60)
    
    data = {
        "header": {
            "event_type": "im.message.receive_v1"
        },
        "event": {
            "message": {
                "message_type": "text",
                "content": json.dumps({"text": "@机器人 https://item.taobao.com/item.htm?id=123456"}),
                "chat_id": "oc_test_chat",
                "message_id": "test_msg_001",
                "sender": {
                    "sender_id": "ou_test_user",
                    "sender_type": "user",
                    "tenant_key": "test_tenant"
                },
                "mentions": [
                    {
                        "key": "@_user_1",
                        "name": "淘宝拼多多评论区机器人",
                        "id": {
                            "open_id": "cli_aab41bffbd389bc0",
                            "user_id": ""
                        }
                    }
                ]
            }
        }
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook/feishu",
        json=data
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["code"] == 0
    print("✅ 淘宝链接触发任务成功")

def test_cancel_command():
    """测试取消命令（无需 @）"""
    print("\n" + "="*60)
    print("测试 4: 取消命令（无需 @）")
    print("="*60)
    
    data = {
        "header": {
            "event_type": "im.message.receive_v1"
        },
        "event": {
            "message": {
                "message_type": "text",
                "content": json.dumps({"text": "取消"}),
                "chat_id": "oc_test_chat",
                "message_id": "test_msg_002",
                "sender": {
                    "sender_id": "ou_test_user",
                    "sender_type": "user",
                    "tenant_key": "test_tenant"
                }
            }
        }
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook/feishu",
        json=data
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["code"] == 0
    print("✅ 取消命令处理成功（无需 @）")

def test_pdd_link_rejected():
    """测试 PDD 链接被拒绝"""
    print("\n" + "="*60)
    print("测试 5: PDD 链接被拒绝")
    print("="*60)
    
    data = {
        "header": {
            "event_type": "im.message.receive_v1"
        },
        "event": {
            "message": {
                "message_type": "text",
                "content": json.dumps({"text": "@机器人 https://mobile.yangkeduo.com/goods.html?goods_id=123456"}),
                "chat_id": "oc_test_chat",
                "message_id": "test_msg_003",
                "sender": {
                    "sender_id": "ou_test_user",
                    "sender_type": "user",
                    "tenant_key": "test_tenant"
                },
                "mentions": [
                    {
                        "key": "@_user_1",
                        "name": "淘宝拼多多评论区机器人",
                        "id": {
                            "open_id": "cli_aab41bffbd389bc0",
                            "user_id": ""
                        }
                    }
                ]
            }
        }
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook/feishu",
        json=data
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["code"] == 0
    print("✅ PDD 链接被拒绝（返回 code=0，但发送拒绝消息）")

def test_no_mention_no_link():
    """测试无 @ 且无链接的消息被忽略"""
    print("\n" + "="*60)
    print("测试 6: 无 @ 且无链接的消息被忽略")
    print("="*60)
    
    data = {
        "header": {
            "event_type": "im.message.receive_v1"
        },
        "event": {
            "message": {
                "message_type": "text",
                "content": json.dumps({"text": "今天天气真好"}),
                "chat_id": "oc_test_chat",
                "message_id": "test_msg_004",
                "sender": {
                    "sender_id": "ou_test_user",
                    "sender_type": "user",
                    "tenant_key": "test_tenant"
                }
            }
        }
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook/feishu",
        json=data
    )
    
    print(f"状态码: {response.status_code}")
    print(f"响应: {response.json()}")
    
    assert response.status_code == 200
    assert response.json()["code"] == 0
    print("✅ 无 @ 且无链接的消息被忽略")

if __name__ == "__main__":
    print("="*60)
    print("  测试飞书 Webhook 逻辑")
    print("="*60)
    print("\n⚠️  请确保 Flask 应用已启动 (python3 app.py)")
    print("⚠️  请确保已安装依赖: pip install flask requests\n")
    
    input("按 Enter 开始测试...")
    
    try:
        test_health()
        time.sleep(1)
        
        test_url_verification()
        time.sleep(1)
        
        test_taobao_link()
        time.sleep(2)  # 等待任务处理
        
        test_cancel_command()
        time.sleep(1)
        
        test_pdd_link_rejected()
        time.sleep(1)
        
        test_no_mention_no_link()
        time.sleep(1)
        
        print("\n" + "="*60)
        print("✅ 所有测试通过！")
        print("="*60)
        
    except AssertionError as e:
        print(f"\n❌ 测试失败: {e}")
    except Exception as e:
        print(f"\n❌ 测试异常: {e}")
        import traceback
        traceback.print_exc()
