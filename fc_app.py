#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FC Python3.9 运行时 HTTP 触发器 handler
将 Flask WSGI app 适配为 FC3 event/context 格式
"""

import json
import urllib.parse
import sys
import os
import base64

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Response

from fc_app_container import app as flask_app


def handler(event, context):
    """FC3 HTTP 触发器 handler
    
    FC3 HTTP event 格式:
    - POST JSON: event 是 dict (包含 headers, body, queryParameters 等)
    - GET/无body: event 可能是 bytes (空body) 或空字符串
    """
    try:
        # 处理不同格式的 event
        if isinstance(event, bytes):
            event = event.decode('utf-8', errors='replace') if event else ''
        if isinstance(event, str):
            if event:
                try:
                    event = json.loads(event)
                except json.JSONDecodeError:
                    event = {'body': event}
            else:
                event = {}

        # 提取 HTTP 方法
        req_ctx = event.get('requestContext', {}) or {}
        http_ctx = req_ctx.get('http', {}) or {}
        method = http_ctx.get('method') or event.get('httpMethod') or 'GET'

        # 路径
        raw_path = event.get('rawPath') or event.get('path') or '/'

        # Headers
        raw_headers = event.get('headers', {}) or {}

        # Query
        query_params = event.get('queryParameters', {}) or {}
        if isinstance(query_params, bytes):
            query_params = {}

        # 从 context 获取额外信息
        if hasattr(context, 'request'):
            ctx_req = context.request
            if hasattr(ctx_req, 'method'):
                method = ctx_req.method
            if hasattr(ctx_req, 'path'):
                raw_path = ctx_req.path
            if hasattr(ctx_req, 'headers'):
                raw_headers = dict(ctx_req.headers)
            if hasattr(ctx_req, 'query_params'):
                query_params = dict(ctx_req.query_params)

        # 构建 query string
        query_string = urllib.parse.urlencode(
            {str(k): str(v) for k, v in query_params.items()}
        )

        # Body
        body = event.get('body', '') or ''
        is_base64 = event.get('isBase64Encoded', False)
        if isinstance(body, bytes):
            if is_base64:
                body = base64.b64decode(body).decode('utf-8', errors='replace')
            else:
                body = body.decode('utf-8', errors='replace')

        builder = EnvironBuilder(
            method=str(method),
            path=str(raw_path),
            headers={str(k): str(v) for k, v in raw_headers.items()} if raw_headers else {},
            query_string=str(query_string) if query_string else '',
            data=str(body) if body else '',
        )
        wsgi_environ = builder.get_environ()

        response = Response.from_app(flask_app, wsgi_environ)

        resp_headers = {}
        for key, value in response.headers:
            resp_headers[key] = value

        return {
            'statusCode': response.status_code,
            'headers': resp_headers,
            'body': response.get_data(as_text=True),
            'isBase64Encoded': False,
        }
    except Exception as e:
        import traceback
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'text/plain; charset=utf-8'},
            'body': f'Error: {e}\n{traceback.format_exc()}',
            'isBase64Encoded': False,
        }
