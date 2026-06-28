#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书机器人 - 源码上传 OSS（长期有效，用于 CloudShell 构建）

用法:
    python3 upload_to_oss.py

环境变量:
    ALIBABA_CLOUD_ACCESS_KEY_ID
    ALIBABA_CLOUD_ACCESS_KEY_SECRET
    OSS_BUCKET (默认: feishu-bot-tasks)
"""
import os
import sys
import json
import time
import zipfile
import io
import hashlib
from pathlib import Path

# ============================================================
# 配置
# ============================================================
BUCKET = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
REGION = os.getenv('OSS_REGION', 'cn-hangzhou')
ENDPOINT = f'http://oss-{REGION}.aliyuncs.com'

AK_ID = os.getenv('ALIBABA_CLOUD_ACCESS_KEY_ID', '')
AK_SECRET = os.getenv('ALIBABA_CLOUD_ACCESS_KEY_SECRET', '')

PROJECT_DIR = Path(__file__).parent.absolute()

# ============================================================
# 创建源码 ZIP
# ============================================================
def create_source_zip():
    """创建源码 ZIP 包（排除 .git, __pycache__, .env 等）"""
    import zipfile
    
    buf = io.BytesIO()
    exclude = {'.git', '__pycache__', '.pytest_cache', '.env', '*.pyc', '.DS_Store'}
    
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for file in PROJECT_DIR.rglob('*'):
            if file.is_dir():
                continue
            
            rel = file.relative_to(PROJECT_DIR)
            parts = rel.parts
            
            # 跳过排除目录
            skip = False
            for part in parts:
                if part in exclude or part.endswith('.pyc') or part.endswith('.bak'):
                    skip = True
                    break
            if skip:
                continue
            
            # 跳过 .env 文件
            if rel.name == '.env':
                continue
            
            zf.write(file, rel)
    
    return buf.getvalue()


def upload_to_oss(data: bytes, object_path: str, content_type: str = 'application/zip'):
    """上传文件到 OSS（使用签名 URL）"""
    import oss2
    
    auth = oss2.Auth(AK_ID, AK_SECRET)
    bucket = oss2.Bucket(auth, ENDPOINT, BUCKET)
    
    bucket.put_object(object_path, data, headers={
        'Content-Type': content_type,
        'x-oss-storage-class': 'Standard',
    })
    
    # 生成长期有效的下载 URL（1年）
    url = bucket.sign_url('GET', object_path, 365 * 24 * 3600)
    
    return url


def main():
    if not AK_ID or not AK_SECRET:
        print("❌ 请设置环境变量:")
        print("   export ALIBABA_CLOUD_ACCESS_KEY_ID=...")
        print("   export ALIBABA_CLOUD_ACCESS_KEY_SECRET=...")
        sys.exit(1)
    
    print("📦 打包源码...")
    zip_data = create_source_zip()
    zip_size = len(zip_data)
    
    # 计算 MD5
    md5 = hashlib.md5(zip_data).hexdigest()
    timestamp = time.strftime('%Y%m%d-%H%M%S')
    object_path = f'source/feishu-bot-{timestamp}-{md5[:8]}.zip'
    
    print(f"   大小: {zip_size / 1024:.1f} KB")
    print(f"   MD5:  {md5}")
    
    print(f"\n📤 上传到 OSS ({BUCKET})...")
    
    try:
        url = upload_to_oss(zip_data, object_path)
        print(f"\n✅ 上传成功！")
        print(f"\n  OSS 路径: oss://{BUCKET}/{object_path}")
        print(f"  下载 URL (1年有效): {url}")
        print(f"\n  CloudShell 构建命令:")
        print(f"  curl -o source.zip '{url}'")
        print(f"  unzip source.zip -d feishu-bot/")
        print(f"  cd feishu-bot/")
        print(f"  bash cloudshell_build.sh")
        
    except Exception as e:
        print(f"\n❌ 上传失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
