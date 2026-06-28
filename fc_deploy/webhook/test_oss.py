# -*- coding: utf-8 -*-
"""
测试 OSS 写入 - 返回详细错误信息
"""
import json
import os
import traceback

def handler(event, context):
    """测试 OSS 连接和写入"""
    result = {
        'step': 'start',
        'errors': [],
        'success': False,
    }
    
    try:
        # 1. 检查环境变量
        result['step'] = 'check_env'
        oss_key_id = os.getenv('OSS_ACCESS_KEY_ID', '')
        oss_key_secret = os.getenv('OSS_ACCESS_KEY_SECRET', '')
        oss_endpoint = os.getenv('OSS_ENDPOINT', 'oss-cn-hangzhou.aliyuncs.com')
        oss_bucket = os.getenv('OSS_BUCKET', 'feishu-bot-tasks')
        
        result['env'] = {
            'OSS_ENDPOINT': oss_endpoint,
            'OSS_BUCKET': oss_bucket,
            'OSS_ACCESS_KEY_ID_len': len(oss_key_id),
            'OSS_ACCESS_KEY_SECRET_len': len(oss_key_secret),
        }
        
        if not oss_key_id or not oss_key_secret:
            result['errors'].append('OSS 凭证未配置')
            return json.dumps(result)
        
        # 2. 尝试导入 oss2
        result['step'] = 'import_oss2'
        try:
            import oss2
            result['oss2_imported'] = True
        except ImportError as e:
            result['errors'].append(f'导入 oss2 失败: {e}')
            return json.dumps(result)
        
        # 3. 尝试连接 OSS
        result['step'] = 'connect_oss'
        try:
            auth = oss2.Auth(oss_key_id, oss_key_secret)
            bucket = oss2.Bucket(auth, f'https://{oss_endpoint}', oss_bucket)
            result['oss_connected'] = True
        except Exception as e:
            result['errors'].append(f'OSS 连接失败: {type(e).__name__}: {e}')
            result['oss_connected'] = False
            return json.dumps(result)
        
        # 4. 尝试写入测试文件
        result['step'] = 'write_test'
        try:
            test_key = 'test/oss_write_test.json'
            test_data = {'test': True, 'time': str(__import__('time').time())}
            bucket.put_object(test_key, json.dumps(test_data))
            result['write_success'] = True
        except Exception as e:
            result['errors'].append(f'OSS 写入失败: {type(e).__name__}: {e}')
            result['write_success'] = False
            result['traceback'] = traceback.format_exc()
            return json.dumps(result)
        
        # 5. 验证写入
        result['step'] = 'verify_write'
        try:
            head = bucket.head_object(test_key)
            result['verify_success'] = True
            result['success'] = True
        except Exception as e:
            result['errors'].append(f'OSS 验证失败: {type(e).__name__}: {e}')
            result['verify_success'] = False
        
    except Exception as e:
        result['errors'].append(f'未知错误: {type(e).__name__}: {e}')
        result['traceback'] = traceback.format_exc()
    
    return json.dumps(result, indent=2, ensure_ascii=False)
