#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于 OSS 的任务管理器
替代原内存版 TaskManager，支持 FC 多实例状态共享
"""
import json
import time
import logging
from typing import Optional, Dict, List, Any

# 配置日志
logger = logging.getLogger(__name__)

class OSSTaskManager:
    """
    OSS 任务管理器
    
    每个任务存储为一个 JSON 文件：oss://bucket/tasks/{task_id}.json
    
    注意：
    - 无锁机制，可能存在并发冲突
    - 使用重试机制处理冲突
    - MVP 方案，后续可升级到 Table Store
    """
    
    def __init__(self, bucket):
        """
        初始化 TaskManager
        
        Args:
            bucket: oss2.Bucket 对象
        """
        self.bucket = bucket
        self.task_counter_key = "tasks/counter.json"
    
    def _get_next_task_id(self) -> int:
        """
        获取下一个任务 ID
        
        使用时间戳 (毫秒) 作为任务 ID，避免并发冲突
        """
        return int(time.time() * 1000)
    
    def create_task(self, user_id: str, chat_id: str, platform: str, product_url: str) -> int:
        """
        创建任务
        
        Args:
            user_id: 用户 ID
            chat_id: 飞书群 ID
            platform: 平台 (taobao/pdd)
            product_url: 商品链接
        
        Returns:
            任务 ID
        """
        task_id = self._get_next_task_id()
        
        task = {
            "task_id": task_id,
            "user_id": user_id,
            "chat_id": chat_id,
            "platform": platform,
            "product_url": product_url,
            "status": "pending",  # pending, running, completed, cancelled, failed
            "cancel_requested": False,
            "total_images": 0,
            "processed_images": 0,
            "success_images": 0,
            "failed_images": 0,
            "start_time": time.time(),
            "end_time": None,
            "error_message": None,
            "images": []  # 处理后的图片路径列表
        }
        
        # 保存到 OSS
        key = f"tasks/{task_id}.json"
        task_json = json.dumps(task, ensure_ascii=False, indent=2)
        
        try:
            self.bucket.put_object(key, task_json)
            logger.info(f"✅ 创建任务 #{task_id}: {platform} - {product_url[:50]}...")
            return task_id
        except Exception as e:
            logger.error(f"❌ 创建任务失败: {e}", exc_info=True)
            raise
    
    def get_task(self, task_id: int) -> Optional[Dict]:
        """
        获取任务信息
        
        Args:
            task_id: 任务 ID
        
        Returns:
            任务信息字典，不存在则返回 None
        """
        key = f"tasks/{task_id}.json"
        
        try:
            result = self.bucket.get_object(key)
            task_json = result.read().decode('utf-8')
            return json.loads(task_json)
        except oss2.exceptions.NoSuchKey:
            logger.warning(f"任务 #{task_id} 不存在")
            return None
        except Exception as e:
            logger.error(f"❌ 获取任务失败: {e}", exc_info=True)
            return None
    
    def update_task_status(self, task_id: int, status: str, **kwargs) -> bool:
        """
        更新任务状态（带重试机制）
        
        Args:
            task_id: 任务 ID
            status: 新状态
            **kwargs: 其他要更新的字段
        
        Returns:
            是否更新成功
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                # 1. 读取当前任务
                task = self.get_task(task_id)
                if not task:
                    logger.warning(f"任务 #{task_id} 不存在")
                    return False
                
                # 2. 更新字段
                task["status"] = status
                for key, value in kwargs.items():
                    if key in task:
                        task[key] = value
                    else:
                        logger.warning(f"⚠️  未知字段: {key}")
                
                # 3. 如果任务结束，记录结束时间
                if status in ["completed", "cancelled", "failed"]:
                    task["end_time"] = time.time()
                
                # 4. 写回 OSS
                key = f"tasks/{task_id}.json"
                task_json = json.dumps(task, ensure_ascii=False, indent=2)
                self.bucket.put_object(key, task_json)
                
                logger.info(f"任务 #{task_id} 状态更新: {status}")
                return True
            
            except oss2.exceptions.RequestError as e:
                logger.warning(f"⚠️  更新任务状态失败 (尝试 {attempt+1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    logger.error(f"❌ 更新任务状态失败，已达最大重试次数")
                    return False
                time.sleep(0.1)  # 等待 100ms 后重试
            
            except Exception as e:
                logger.error(f"❌ 更新任务状态异常: {e}", exc_info=True)
                return False
        
        return False
    
    def request_cancel(self, task_id: int) -> bool:
        """
        请求取消任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否成功发送取消请求
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                task = self.get_task(task_id)
                if not task:
                    return False
                
                # 只有 pending 或 running 状态的任务才能取消
                if task["status"] not in ["pending", "running"]:
                    logger.warning(f"任务 #{task_id} 状态为 {task['status']}，无法取消")
                    return False
                
                # 设置取消标志
                task["cancel_requested"] = True
                
                # 写回 OSS
                key = f"tasks/{task_id}.json"
                task_json = json.dumps(task, ensure_ascii=False, indent=2)
                self.bucket.put_object(key, task_json)
                
                logger.info(f"🛑 任务 #{task_id} 取消请求已发送")
                return True
            
            except Exception as e:
                logger.warning(f"⚠️  取消任务失败 (尝试 {attempt+1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    return False
                time.sleep(0.1)
        
        return False
    
    def check_cancel(self, task_id: int) -> bool:
        """
        检查任务是否应该取消
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否请求取消
        """
        try:
            task = self.get_task(task_id)
            if not task:
                # 任务不存在，视为已取消
                return True
            return task.get("cancel_requested", False)
        except Exception as e:
            logger.error(f"❌ 检查取消状态失败: {e}", exc_info=True)
            return True  # 保守策略：出错时取消
    
    def add_image(self, task_id: int, image_path: str) -> bool:
        """
        添加处理后的图片
        
        Args:
            task_id: 任务 ID
            image_path: 图片路径
        
        Returns:
            是否添加成功
        """
        max_retries = 3
        
        for attempt in range(max_retries):
            try:
                task = self.get_task(task_id)
                if not task:
                    return False
                
                # 添加图片
                task["images"].append(image_path)
                task["processed_images"] += 1
                
                # 写回 OSS
                key = f"tasks/{task_id}.json"
                task_json = json.dumps(task, ensure_ascii=False, indent=2)
                self.bucket.put_object(key, task_json)
                
                logger.info(f"任务 #{task_id} 添加图片: {image_path}")
                return True
            
            except Exception as e:
                logger.warning(f"⚠️  添加图片失败 (尝试 {attempt+1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    return False
                time.sleep(0.1)
        
        return False
    
    def get_user_current_task(self, user_id: str, chat_id: str = None) -> Optional[int]:
        """
        获取用户当前任务（同一 chat 优先）
        
        Args:
            user_id: 用户 ID
            chat_id: 飞书群 ID (可选)
        
        Returns:
            任务 ID，不存在则返回 None
        """
        try:
            # 列出所有任务文件
            task_files = list(self.bucket.list_objects(prefix="tasks/", delimiter="/").object_list)
            
            best_task_id = None
            best_start_time = 0
            
            for obj in task_files:
                # 解析任务 ID
                filename = obj.key.split("/")[-1]  # 例如 "1700000000000.json"
                if not filename.endswith(".json"):
                    continue
                
                try:
                    task_id = int(filename.replace(".json", ""))
                except:
                    continue
                
                # 获取任务信息
                task = self.get_task(task_id)
                if not task:
                    continue
                
                # 检查是否是该用户的任务，且状态为 pending 或 running
                if (task["user_id"] == user_id and 
                    task["status"] in ["pending", "running"]):
                    
                    # 如果指定了 chat_id，优先返回同一 chat 的任务
                    if chat_id and task["chat_id"] == chat_id:
                        return task_id
                    
                    # 否则返回最新的任务
                    if best_task_id is None or task["start_time"] > best_start_time:
                        best_task_id = task_id
                        best_start_time = task["start_time"]
            
            return best_task_id
        
        except Exception as e:
            logger.error(f"❌ 获取用户当前任务失败: {e}", exc_info=True)
            return None
    
    def list_tasks(self, chat_id: Optional[str] = None) -> List[Dict]:
        """
        列出任务
        
        Args:
            chat_id: 飞书群 ID (可选，用于筛选)
        
        Returns:
            任务列表
        """
        try:
            tasks = []
            
            # 列出所有任务文件
            for obj in self.bucket.list_objects(prefix="tasks/", delimiter="/").object_list:
                filename = obj.key.split("/")[-1]
                if not filename.endswith(".json"):
                    continue
                
                try:
                    task_id = int(filename.replace(".json", ""))
                except:
                    continue
                
                task = self.get_task(task_id)
                if not task:
                    continue
                
                # 如果指定了 chat_id，只返回该 chat 的任务
                if chat_id and task["chat_id"] != chat_id:
                    continue
                
                tasks.append(task)
            
            return tasks
        
        except Exception as e:
            logger.error(f"❌ 列出任务失败: {e}", exc_info=True)
            return []
    
    def cleanup_old_tasks(self, max_age_seconds: int = 86400) -> int:
        """
        清理旧任务（超过指定时间）
        
        Args:
            max_age_seconds: 最大年龄 (秒)，默认 24 小时
        
        Returns:
            清理的任务数量
        """
        try:
            current_time = time.time()
            deleted_count = 0
            
            # 列出所有任务文件
            for obj in self.bucket.list_objects(prefix="tasks/", delimiter="/").object_list:
                filename = obj.key.split("/")[-1]
                if not filename.endswith(".json"):
                    continue
                
                try:
                    task_id = int(filename.replace(".json", ""))
                except:
                    continue
                
                task = self.get_task(task_id)
                if not task:
                    continue
                
                # 检查是否过期
                end_time = task.get("end_time")
                if end_time and current_time - end_time > max_age_seconds:
                    # 删除任务文件
                    self.bucket.delete_object(f"tasks/{task_id}.json")
                    deleted_count += 1
                    logger.info(f"🧹 清理旧任务 #{task_id}")
            
            if deleted_count > 0:
                logger.info(f"🧹 共清理 {deleted_count} 个旧任务")
            
            return deleted_count
        
        except Exception as e:
            logger.error(f"❌ 清理旧任务失败: {e}", exc_info=True)
            return 0


def test_oss_task_manager():
    """测试 OSS TaskManager"""
    import oss2
    
    # 需要配置 OSS 访问凭证
    endpoint = os.getenv('OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
    bucket_name = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
    access_key_id = os.getenv('OSS_ACCESS_KEY_ID', '')
    access_key_secret = os.getenv('OSS_ACCESS_KEY_SECRET', '')
    
    if not access_key_id or not access_key_secret:
        print("❌ 请配置 OSS_ACCESS_KEY_ID 和 OSS_ACCESS_KEY_SECRET 环境变量")
        return False
    
    print("=" * 80)
    print("  测试 OSS TaskManager")
    print("=" * 80)
    
    # 初始化 OSS Bucket
    auth = oss2.Auth(access_key_id, access_key_secret)
    bucket = oss2.Bucket(auth, endpoint, bucket_name)
    
    # 创建 TaskManager
    tm = OSSTaskManager(bucket)
    
    # 测试创建任务
    print("\n1. 测试创建任务...")
    task_id = tm.create_task("user_001", "chat_001", "taobao", "https://item.taobao.com/item.htm?id=123")
    print(f"✅ 任务创建成功: #{task_id}")
    
    # 测试获取任务
    print("\n2. 测试获取任务...")
    task = tm.get_task(task_id)
    assert task is not None
    assert task["platform"] == "taobao"
    print(f"✅ 任务获取成功: {task['platform']}")
    
    # 测试更新状态
    print("\n3. 测试更新任务状态...")
    result = tm.update_task_status(task_id, "running", total_images=10)
    assert result is True
    task = tm.get_task(task_id)
    assert task["status"] == "running"
    assert task["total_images"] == 10
    print(f"✅ 状态更新成功: {task['status']}, 总图片数: {task['total_images']}")
    
    # 测试取消请求
    print("\n4. 测试取消任务...")
    result = tm.request_cancel(task_id)
    assert result is True
    assert tm.check_cancel(task_id) is True
    print(f"✅ 取消请求成功")
    
    # 测试添加图片
    print("\n5. 测试添加图片...")
    tm.add_image(task_id, "/tmp/img1.jpg")
    tm.add_image(task_id, "/tmp/img2.jpg")
    task = tm.get_task(task_id)
    assert task["processed_images"] == 2
    assert len(task["images"]) == 2
    print(f"✅ 图片添加成功: {task['processed_images']} 张")
    
    # 测试完成任务
    print("\n6. 测试完成任务...")
    tm.update_task_status(task_id, "completed", success_images=2)
    task = tm.get_task(task_id)
    assert task["status"] == "completed"
    assert task["end_time"] is not None
    print(f"✅ 任务完成: {task['status']}")
    
    print("\n" + "=" * 80)
    print("✅ OSS TaskManager 测试通过！")
    print("=" * 80)
    return True


if __name__ == "__main__":
    import os
    test_oss_task_manager()
