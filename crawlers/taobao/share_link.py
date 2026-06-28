"""
淘宝分享短链解析。
优先级：
1. 直接从URL参数提取 item_id
2. 对 e.tb.cn / m.tb.cn 短链发HTTP请求跟随重定向
"""
import re
import ssl
import urllib.request
from urllib.parse import urlparse, parse_qs

# 绕过 macOS 证书问题
_SSL_CONTEXT = ssl.create_default_context()
_SSL_CONTEXT.check_hostname = False
_SSL_CONTEXT.verify_mode = ssl.CERT_NONE


def extract_item_id_from_text(text: str) -> str:
    """从任意文本中提取商品ID"""
    # id=数字 是最精确的模式
    m = re.search(r'[?&]id=(\d{8,20})', text)
    if m:
        return m.group(1)
    # 备选：itemId, item_id 等
    for pat in [r'itemId["\s:=]+["\']?(\d{8,20})', r'item_id["\s:=]+["\']?(\d{8,20})']:
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return ""


def resolve_taobao_share_url(url: str, timeout: int = 30) -> tuple[str, str]:
    """
    返回: (resolved_url, item_id)

    流程：
    1. 如果 URL 已含 id=xxx 参数，直接规范化返回
    2. 对分享短链 (e.tb.cn / m.tb.cn) 发请求解析
    3. 兜底返回原始 URL
    """
    # Step 1: 直接从 URL 提取
    item_id = extract_item_id_from_text(url)
    if item_id:
        return f"https://item.taobao.com/item.htm?id={item_id}", item_id

    # Step 2: 短链解析
    host = (urlparse(url).hostname or "").lower()
    short_domains = ["e.tb.cn", "m.tb.cn", "t.cn"]
    if any(h in host for h in short_domains):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
            )
            with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as r:
                final_url = r.geturl()
                html = r.read().decode("utf-8", "replace")

            # 先检查重定向后的 URL
            item_id = extract_item_id_from_text(final_url)
            if not item_id:
                # 再从页面HTML提取
                item_id = extract_item_id_from_text(html)
            if not item_id:
                # 尝试 var url = '...' 模式
                m = re.search(r"var\s+url\s*=\s*['\"]([^'\"]+)['\"]", html)
                if m:
                    item_id = extract_item_id_from_text(m.group(1))
            if item_id:
                return f"https://item.taobao.com/item.htm?id={item_id}", item_id
        except Exception as e:
            print(f"  ⚠️ 短链解析异常: {e}")
    
    # 兜底
    return url, ""
