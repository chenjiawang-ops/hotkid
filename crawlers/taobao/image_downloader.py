from pathlib import Path
import requests

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://item.taobao.com/",
}


def download_images(comment_id: str, image_urls: list[str], output_dir: str, timeout: int = 30) -> int:
    """下载评论图片，返回成功下载数量"""
    folder = Path(output_dir) / str(comment_id)
    folder.mkdir(parents=True, exist_ok=True)
    success = 0
    for idx, url in enumerate(image_urls, start=1):
        try:
            resp = requests.get(url, timeout=timeout, headers=_HEADERS)
            resp.raise_for_status()
            suffix = ".jpg"
            ctype = resp.headers.get("content-type", "")
            if "png" in ctype:
                suffix = ".png"
            elif "webp" in ctype:
                suffix = ".webp"
            elif "gif" in ctype:
                suffix = ".gif"
            out_path = folder / f"{idx}{suffix}"
            out_path.write_bytes(resp.content)
            success += 1
        except Exception:
            continue
    return success


def download_images_flat(comment_id: str, image_urls: list[str], output_dir: str, timeout: int = 30) -> list[str]:
    """下载评论图片到平铺目录，返回本地文件路径列表"""
    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for idx, url in enumerate(image_urls, start=1):
        try:
            resp = requests.get(url, timeout=timeout, headers=_HEADERS)
            resp.raise_for_status()
            suffix = ".jpg"
            ctype = resp.headers.get("content-type", "")
            if "png" in ctype:
                suffix = ".png"
            elif "webp" in ctype:
                suffix = ".webp"
            elif "gif" in ctype:
                suffix = ".gif"
            safe_cid = str(comment_id).replace("/", "_")[:30]
            out_path = folder / f"{safe_cid}_{idx}{suffix}"
            out_path.write_bytes(resp.content)
            saved.append(str(out_path))
        except Exception:
            continue
    return saved


def download_all_comments(comments, output_dir: str, timeout: int = 30) -> int:
    count = 0
    for c in comments:
        images = getattr(c, "images", []) or []
        if not images:
            continue
        cid = getattr(c, "comment_id", "") or f"comment_{count+1:04d}"
        download_images(cid, images, output_dir, timeout=timeout)
        count += 1
    return count
