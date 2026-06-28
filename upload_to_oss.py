#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
上传源码到 OSS，支持 CloudShell 远端构建和 ACR 自动构建
"""
import os
import sys
import tarfile
import io
import json
import time
import hashlib
from pathlib import Path

try:
    import oss2
except ImportError:
    print("❌ 需要安装 oss2: pip install oss2")
    sys.exit(1)

# OSS 配置
OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "http://oss-cn-hangzhou.aliyuncs.com")
OSS_BUCKET = os.getenv("OSS_BUCKET", "feishu-bot-tasks")
OSS_ACCESS_KEY = os.getenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
OSS_SECRET_KEY = os.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")

# 要打包的文件和目录
INCLUDE_FILES = [
    "Dockerfile",
    ".dockerignore",
    "fc_app_container.py",
    "feishu_api.py",
    "task_manager.py",
    "requirements-docker.txt",
    "crawlers/",
    "image_processor/",
    "fc_deploy/",
    "cloudshell_build.sh",
]

IGNORE_PATTERNS = [
    "__pycache__",
    "*.pyc",
    ".DS_Store",
    ".env",
    "test_*.py",
    "debug_*.py",
    "check_*.py",
    "diag_*.py",
    "manual_*.py",
    "quick_*.py",
    "send_*.py",
    "start_bot.sh",
    "run.sh",
    "TODO_PLAN.md",
    "start_*.sh",
]


def should_include(filepath: str) -> bool:
    """检查文件是否应包含"""
    for pattern in IGNORE_PATTERNS:
        if pattern.startswith("*."):
            if filepath.endswith(pattern[1:]):
                return False
        elif pattern in filepath:
            return False
    return True


def create_source_archive(output_path: str, project_dir: str = ".") -> tuple:
    """创建源码归档，返回 (路径, 大小, hash)"""
    files_list = []
    total_size = 0

    with tarfile.open(output_path, "w:gz") as tar:
        for item in INCLUDE_FILES:
            full_path = os.path.join(project_dir, item)
            if not os.path.exists(full_path):
                print(f"  ⚠️  跳过不存在的文件: {item}")
                continue

            if os.path.isfile(full_path):
                if should_include(os.path.basename(item)):
                    tar.add(full_path, arcname=item)
                    size = os.path.getsize(full_path)
                    total_size += size
                    files_list.append(f"{item} ({size:,} bytes)")

            elif os.path.isdir(full_path):
                for root, dirs, files in os.walk(full_path):
                    dirs[:] = [d for d in dirs if d != "__pycache__"]
                    for f in files:
                        fpath = os.path.join(root, f)
                        relpath = os.path.relpath(fpath, project_dir)
                        if should_include(relpath):
                            tar.add(fpath, arcname=relpath)
                            size = os.path.getsize(fpath)
                            total_size += size
                            files_list.append(f"{relpath} ({size:,} bytes)")

    # 计算 MD5
    with open(output_path, "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()

    return output_path, total_size, md5, files_list


def upload_to_oss(local_path: str, remote_key: str) -> str:
    """上传到 OSS，返回签名 URL（7天有效，CloudShell可用）"""
    auth = oss2.Auth(OSS_ACCESS_KEY, OSS_SECRET_KEY)
    bucket = oss2.Bucket(auth, OSS_ENDPOINT, OSS_BUCKET)

    print(f"\n📤 上传到 OSS...")
    print(f"   本地: {local_path} ({os.path.getsize(local_path):,} bytes)")
    print(f"   远端: oss://{OSS_BUCKET}/{remote_key}")

    result = bucket.put_object_from_file(remote_key, local_path)
    if result.status == 200:
        # 生成签名 URL（7天有效，在 CloudShell 中可直接 wget）
        signed_url = bucket.sign_url('GET', remote_key, 7 * 24 * 3600)
        print(f"   ✅ 上传成功!")
        print(f"   签名URL: {signed_url}")
        return signed_url
    else:
        raise Exception(f"上传失败: status={result.status}")


def main():
    print("=" * 60)
    print("  飞书机器人 - 云端源码打包上传工具")
    print("=" * 60)

    project_dir = os.path.dirname(os.path.abspath(__file__))

    # Step 1: 创建归档
    timestamp = time.strftime("%Y%m%d-%H%M%S")
    archive_path = os.path.join("/tmp", f"feishu-bot-{timestamp}.tar.gz")

    print("\n📦 打包源码...")
    path, size, md5, files = create_source_archive(archive_path, project_dir)

    print(f"\n✅ 打包完成:")
    print(f"   文件: {os.path.basename(path)}")
    print(f"   大小: {size:,} bytes ({size/1024/1024:.1f} MB)")
    print(f"   MD5:  {md5}")
    print(f"   包含: {len(files)} 个文件")

    # Step 2: 上传到 OSS
    try:
        remote_key = f"source/feishu-bot-{timestamp}.tar.gz"
        url = upload_to_oss(archive_path, remote_key)

        print("\n" + "=" * 60)
        print("  随后你可以在 CloudShell 中运行以下命令：")
        print("=" * 60)
        print()
        print("  # 1. 下载源码")
        print(f"  wget -O source.tar.gz '{url}'")
        print()
        print("  # 2. 解压")
        print("  tar -xzf source.tar.gz")
        print()
        print("  # 3. 构建镜像")
        print("  bash cloudshell_build.sh")
        print()

    except Exception as e:
        print(f"\n❌ OSS 上传失败: {e}")
        print(f"\n💡 你可以手动上传 {archive_path} 到 OSS:")
        print(f"   oss://{OSS_BUCKET}/source/")


if __name__ == "__main__":
    main()
