#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务管理器 - 内存存储（简化版）
FC 部署说明：
  - 当前为内存版，适用于单机/FC 短生命周期场景
  - FC 多实例部署时，需用外部存储（Redis/OTS）替代内存 dict
  - 详见 fc_deploy/README.md
"""
import time
import threading
from typing import Optional, Dict, List, Any


class TaskManager:
    """任务管理器（内存版）"""

    def __init__(self):
        self.tasks = {}  # task_id -> task_info
        self.task_counter = 1000
        self.lock = threading.Lock()

    def create_task(self, user_id: str, chat_id: str, platform: str, product_url: str) -> int:
        """创建任务，返回 task_id"""
        with self.lock:
            self.task_counter += 1
            task_id = self.task_counter

            self.tasks[task_id] = {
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

            print(f"✅ 创建任务 #{task_id}: {platform} - {product_url[:50]}...")
            return task_id

    def get_task(self, task_id: int) -> Optional[Dict]:
        """获取任务信息"""
        return self.tasks.get(task_id)

    def update_task_status(self, task_id: int, status: str, **kwargs):
        """更新任务状态"""
        if task_id not in self.tasks:
            return False

        with self.lock:
            self.tasks[task_id]["status"] = status
            for key, value in kwargs.items():
                if key in self.tasks[task_id]:
                    self.tasks[task_id][key] = value

            if status in ["completed", "cancelled", "failed"]:
                self.tasks[task_id]["end_time"] = time.time()

            print(f"  任务 #{task_id} 状态更新: {status}")
            return True

    def request_cancel(self, task_id: int) -> bool:
        """请求取消任务"""
        if task_id not in self.tasks:
            return False

        with self.lock:
            if self.tasks[task_id]["status"] not in ["pending", "running"]:
                return False

            self.tasks[task_id]["cancel_requested"] = True
            print(f"  🚫 任务 #{task_id} 取消请求已发送")
            return True

    def check_cancel(self, task_id: int) -> bool:
        """检查任务是否应该取消"""
        if task_id not in self.tasks:
            return True
        return self.tasks[task_id].get("cancel_requested", False)

    def add_image(self, task_id: int, image_path: str):
        """添加处理后的图片"""
        if task_id not in self.tasks:
            return

        with self.lock:
            self.tasks[task_id]["images"].append(image_path)
            self.tasks[task_id]["processed_images"] += 1

    def get_user_current_task(self, user_id: str, chat_id: str = None) -> Optional[int]:
        """获取用户当前任务（同一 chat 优先）"""
        best_task = None
        for tid, tinfo in self.tasks.items():
            if tinfo["user_id"] == user_id and tinfo["status"] in ["pending", "running"]:
                if chat_id and tinfo["chat_id"] == chat_id:
                    return tid
                if best_task is None or tinfo["start_time"] > self.tasks[best_task]["start_time"]:
                    best_task = tid
        return best_task

    def list_tasks(self, chat_id: Optional[str] = None) -> List[Dict]:
        """列出任务"""
        if chat_id:
            return [t for t in self.tasks.values() if t["chat_id"] == chat_id]
        return list(self.tasks.values())

    def cleanup_old_tasks(self, max_age_seconds: int = 86400):
        """清理旧任务（超过24小时）"""
        current_time = time.time()
        with self.lock:
            to_delete = []
            for task_id, task_info in self.tasks.items():
                if task_info["end_time"] and current_time - task_info["end_time"] > max_age_seconds:
                    to_delete.append(task_id)

            for task_id in to_delete:
                del self.tasks[task_id]

            if to_delete:
                print(f"🧹 清理了 {len(to_delete)} 个旧任务")


def test_task_manager():
    """测试任务管理器"""
    print("=" * 80)
    print("  测试任务管理器")
    print("=" * 80)

    tm = TaskManager()

    # 测试创建任务
    print("\n1. 测试创建任务...")
    task_id = tm.create_task("user_001", "chat_001", "taobao", "https://item.taobao.com/item.htm?id=123")
    assert task_id == 1001
    print(f"✅ 任务创建成功: #{task_id}")

    # 测试获取任务
    print("\n2. 测试获取任务...")
    task = tm.get_task(task_id)
    assert task is not None
    assert task["platform"] == "taobao"
    print(f"✅ 任务获取成功: {task['platform']}")

    # 测试更新状态
    print("\n3. 测试更新任务状态...")
    tm.update_task_status(task_id, "running", total_images=10)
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
    print("✅ 任务管理器测试通过！")
    print("=" * 80)
    return True


if __name__ == "__main__":
    test_task_manager()
