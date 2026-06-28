#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书API客户端 - 完整可运行版本
"""
import os
import time
import requests
from typing import Optional, Dict, Any

class FeishuClient:
    """飞书API客户端"""
    
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = "https://open.feishu.cn/open-apis"
        self._access_token = None
        self._token_expire_time = 0
        
    def get_access_token(self) -> Optional[str]:
        """获取tenant_access_token"""
        # 如果token还存在且没过期，直接返回
        if self._access_token and time.time() < self._token_expire_time:
            return self._access_token
            
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get("code") == 0:
                self._access_token = result["tenant_access_token"]
                # 提前10分钟过期
                self._token_expire_time = time.time() + result["expire"] - 600
                print(f"✅ 获取access_token成功，过期时间: {result['expire']}秒")
                return self._access_token
            else:
                print(f"❌ 获取token失败: {result}")
                return None
        except Exception as e:
            print(f"❌ 获取token异常: {e}")
            return None
    
    def _get_headers(self) -> Optional[Dict]:
        """获取请求头"""
        token = self.get_access_token()
        if not token:
            return None
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    
    def send_text_message(self, chat_id: str, text: str) -> bool:
        """发送文本消息"""
        headers = self._get_headers()
        if not headers:
            return False
            
        url = f"{self.base_url}/im/v1/messages"
        params = {"receive_id_type": "chat_id"}
        
        # content必须是JSON字符串，不是dict！
        import json as _json
        payload = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": _json.dumps({"text": text})
        }
        
        try:
            response = requests.post(url, params=params, headers=headers, json=payload, timeout=10)
            result = response.json()
            
            if result.get("code") == 0:
                print(f"✅ 消息发送成功: {text[:50]}...")
                return True
            else:
                print(f"❌ 消息发送失败: {result}")
                return False
        except Exception as e:
            print(f"❌ 发送消息异常: {e}")
            return False
    
    def upload_image(self, image_path: str) -> Optional[str]:
        """上传图片，返回image_key"""
        token = self.get_access_token()
        if not token:
            return None
            
        url = f"{self.base_url}/im/v1/images"
        # 重要：不要设置Content-Type！让requests库根据files参数自动设置为multipart/form-data
        headers = {"Authorization": f"Bearer {token}"}
        
        try:
            with open(image_path, 'rb') as f:
                # 根据飞书文档，字段名应该是 "image"，类型为文件
                files = {
                    "image": (
                        os.path.basename(image_path),
                        f,
                        "image/jpeg"
                    )
                }
                # 关键：image_type 必须放在 data 中！
                data = {"image_type": "message"}
                
                response = requests.post(
                    url,
                    headers=headers,
                    files=files,
                    data=data,
                    timeout=30
                )
                result = response.json()
                
                if result.get("code") == 0:
                    image_key = result["data"]["image_key"]
                    print(f"✅ 图片上传成功: {image_key}")
                    return image_key
                else:
                    print(f"❌ 图片上传失败: {result}")
                    return None
        except Exception as e:
            print(f"❌ 上传图片异常: {e}")
            return None
    
    def send_image_message(self, chat_id: str, image_key: str) -> bool:
        """发送图片消息"""
        headers = self._get_headers()
        if not headers:
            return False
            
        url = f"{self.base_url}/im/v1/messages"
        params = {"receive_id_type": "chat_id"}
        
        # content必须是JSON字符串，不是dict！
        import json as _json
        payload = {
            "receive_id": chat_id,
            "msg_type": "image",
            "content": _json.dumps({"image_key": image_key})
        }
        
        try:
            response = requests.post(url, params=params, headers=headers, json=payload, timeout=10)
            result = response.json()
            
            if result.get("code") == 0:
                print(f"✅ 图片消息发送成功")
                return True
            else:
                print(f"❌ 图片消息发送失败: {result}")
                return False
        except Exception as e:
            print(f"❌ 发送图片消息异常: {e}")
            return False


def test_feishu_api():
    """测试飞书API"""
    print("=" * 80)
    print("  测试飞书API连通性")
    print("=" * 80)
    
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")
    
    if not app_id or not app_secret:
        print("❌ 缺少飞书配置！请设置环境变量 FEISHU_APP_ID 和 FEISHU_APP_SECRET")
        print("   方法1: 创建 .env 文件（参考 .env.example）")
        print("   方法2: export FEISHU_APP_ID=xxx && export FEISHU_APP_SECRET=xxx")
        return False
    
    client = FeishuClient(app_id, app_secret)
    
    # 测试获取token
    print("\n1. 测试获取access_token...")
    token = client.get_access_token()
    if token:
        print(f"✅ Token获取成功: {token[:20]}...")
    else:
        print("❌ Token获取失败")
        return False
    
    print("\n" + "=" * 80)
    print("✅ 飞书API客户端创建成功！")
    print("=" * 80)
    return True


if __name__ == "__main__":
    test_feishu_api()
