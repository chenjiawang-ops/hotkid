"""
图片URL规范化 — 处理淘宝alicdn缩略图到原图的转换
"""
import re


def normalize_image_url(url: str) -> str:
    """规范化图片URL，将缩略图URL转为原图URL

    处理规则：
    1. `//` 开头补全为 `https://`
    2. 移除 `_.webp` 后缀
    3. 移除缩略图尺寸后缀如 `_400x400.jpg`、`_200x200.jpg` 等
    """
    if not url:
        return ""

    # 补全协议
    if url.startswith("//"):
        url = "https:" + url

    # 移除 _.webp 后缀（淘宝低质量webp转换）
    # 例: .png_.webp → .png, .jpg_.webp → .jpg
    url = re.sub(r'\.(png|jpg|jpeg)_\.webp$', r'.\1', url)

    # 移除alicdn缩略图尺寸后缀
    # 例: .jpg_400x400.jpg → .jpg, .png_200x200.jpg → .png
    # 这些尺寸后缀是加在原始扩展名之后的CDN转换参数
    if 'alicdn' in url:
        url = re.sub(r'_\d{2,4}x\d{2,4}\.(jpg|jpeg|png|webp)$', '', url)

    # 移除淘宝图片质量参数 ?q=xx
    url = re.sub(r'\?q=\d+', '', url)

    return url


def normalize_image_urls(urls: list[str]) -> list[str]:
    """批量规范化图片URL，去重"""
    normalized = []
    seen = set()
    for url in urls:
        norm = normalize_image_url(url)
        if norm and norm not in seen:
            seen.add(norm)
            normalized.append(norm)
    return normalized
