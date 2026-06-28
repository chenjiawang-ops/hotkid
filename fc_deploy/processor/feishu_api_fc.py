#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FC 环境专用的飞书 API 客户端
基于原有 feishu_api.py 简化而来，适配 FC 环境
"""
import os
import time
import requests
from typing import Optional, Dict, Any


class FeishuClient:
    """飞书 API 客户端 (FC 适配版)"""
    
    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = "https://open.feishu.cn/open-apis"
        self._access_token = None
        self._token_expire_time = 0
        
    def get_access_token(self) -> Optional[str]:
        """获取 tenant_access_token"""
        # 如果 token 还存在且没过期，直接返回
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
                # 提前 10 分钟过期
                self._token_expire_time = time.time() + result["expire"] - 600
                logger = __import__('logging').getLogger(__name__)
                logger.info(f"✅ 获取 access_token 成功，过期时间: {result['expire']}秒")
                return self._access_token
            else:
                logger = __import__('logging').getLogger(__name__)
                logger.error(f"❌ 获取 token 失败: {result}")
                return None
        except Exception as e:
            logger = __import__('logging').getLogger(__name__)
            logger.error(f"❌ 获取 token 异常: {e}")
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
                logger = __import__('logging').getLogger(__name__)
                logger.info(f"✅ 消息发送成功: {text[:50]}...")
                return True
            else:
                logger = __import__('logging').getLogger(__name__)
                logger.error(f"❌ 消息发送失败: {result}")
                return False
        except Exception as e:
            logger = __import__('logging').getLogger(__name__)
            logger.error(f"❌ 发送消息异常: {e}")
            return False
    
    def upload_image(self, image_path: str) -> Optional[str]:
        """上传图片，返回 image_key"""
        token = self.get_access_token()
        if not token:
            return None
            
        url = f"{self.base_url}/im/v1/images"
        headers = {"Authorization": f"Bearer {token}"}
        
        try:
            with open(image_path, 'rb') as f:
                files = {
                    "image": (
                        os.path.basename(image_path),
                        f,
                        "image/jpeg"
                    )
                }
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
                    logger = __import__('logging').getLogger(__name__)
                    logger.info(f"✅ 图片上传成功: {image_key}")
                    return image_key
                else:
                    logger = __import__('logging').getLogger(__name__)
                    logger.error(f"❌ 图片上传失败: {result}")
                    return None
        except Exception as e:
            logger = __import__('logging').getLogger(__name__)
            logger.error(f"❌ 上传图片异常: {e}")
            return None
    
    def send_image_message(self, chat_id: str, image_key: str) -> bool:
        """发送图片消息"""
        headers = self._get_headers()
        if not headers:
            return False
            
        url = f"{self.base_url}/im/v1/messages"
        params = {"receive_id_type": "chat_id"}
        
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
                logger = __import__('logging').getLogger(__name__)
                logger.info(f"✅ 图片消息发送成功")
                return True
            else:
                logger = __import__('logging').getLogger(__name__)
                logger.error(f"❌ 图片消息发送失败: {result}")
                return False
        except Exception as e:
            logger = __import__('logging').getLogger(__name__)
            logger.error(f"❌ 发送图片消息异常: {e}")
            return False


if __name__ == "__main__":
    # 简单测试
    import logging
    logging.basicConfig(level=logging.INFO)
    
    app_id = os.getenv("FEISHU_APP_ID", "")
    app_secret = os.getenv("FEISHU_APP_SECRET", "")
    
    if not app_id or not app_secret:
        print("❌ 请配置 FEISHU_APP_ID 和 FEISHU_APP_SECRET 环境变量")
        exit(1)
    
    client = FeishuClient(app_id, app_secret)
    
    # 测试获取 token
    token = client.get_access_token()
    if token:
        print(f"✅ Token 获取成功: {token[:20]}...")
    else:
        print("❌ Token 获取失败")
        exit(1)
    
    print("✅ FeishuClient 测试通过！")
