"""
淘宝评论区抓取 — 通过 rate.taobao.com/feedRateList.htm API 获取真实评论数据
"""
import hashlib
import json
import re
import time
from crawlers.taobao.image_parser import normalize_image_url


class TaobaoCommentPage:
    """通过淘宝 Rate API 获取评论和图片"""

    def __init__(self, page):
        self.page = page
        self._item_id = None
        self._tk = None
        self._ts_base = None

    def _compute_token(self) -> str:
        """计算 _m_h5_tk 签名 token"""
        cookies = self.page.context.cookies()
        for c in cookies:
            if c['name'] == '_m_h5_tk_enc':
                token_val = c['value']
                token_str = token_val.split('_')[0]
                ts = str(int(time.time() * 1000))
                sign = hashlib.md5(
                    (token_str + '&' + ts + '&' + '12574478').encode()
                ).hexdigest()
                return sign, ts
        return None, None

    def _call_rate_api(self, item_id: str, page_num: int = 1, page_size: int = 20) -> dict:
        """调用淘宝评论 API 获取评论数据"""
        sign, ts = self._compute_token()
        if not sign:
            return {}

        # feedRateList.htm 是最可靠的评论 API
        url = (
            f'https://rate.taobao.com/feedRateList.htm'
            f'?auctionNumId={item_id}'
            f'&currentPageNum={page_num}'
            f'&pageSize={page_size}'
            f'&orderType=sort_weight'
            f'&_ksTS={ts}_123'
            f'&callback=jsonp_tbc_rate_reviews_list'
        )

        try:
            resp = self.page.request.get(url, headers={
                'Referer': f'https://item.taobao.com/item.htm?id={item_id}',
                'User-Agent': (
                    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                ),
            })
        except Exception as e:
            print(f'  ⚠️ Rate API 请求失败: {e}')
            return {}

        if resp.status != 200:
            print(f'  ⚠️ Rate API HTTP {resp.status}')
            return {}

        text = resp.text()
        if not text or len(text) < 100:
            return {}

        # 去掉 JSONP 回调包装: jsonp_tbc_rate_reviews_list({...})
        body = re.sub(r'^[^(]*\(', '', text.strip())
        body = re.sub(r'\)\s*$', '', body)
        try:
            return json.loads(body) or {}
        except json.JSONDecodeError:
            return {}

    def _extract_images_from_comment(self, comment: dict) -> list[str]:
        """从单条评论中提取图片 URL"""
        urls = []

        # photos 字段：通常是 dict 列表 {"thumbnail": "...", "url": "..."}
        photos = comment.get('photos', [])
        if isinstance(photos, list):
            for p in photos:
                if isinstance(p, dict):
                    # 优先取原图 URL
                    url = p.get('url') or p.get('original') or p.get('thumbnail') or ''
                elif isinstance(p, str):
                    url = p
                else:
                    continue
                if url:
                    urls.append(url)

        # pics 字段（老格式）
        pics = comment.get('pics', [])
        if isinstance(pics, list):
            for p in pics:
                if isinstance(p, dict):
                    url = p.get('url') or p.get('original') or ''
                elif isinstance(p, str):
                    url = p
                if url:
                    urls.append(url)

        # appendList 追评可能有图
        append_list = comment.get('appendList', [])
        if isinstance(append_list, list):
            for a in append_list:
                a_photos = a.get('photos', [])
                if isinstance(a_photos, list):
                    for p in a_photos:
                        if isinstance(p, dict):
                            url = p.get('url') or p.get('original') or ''
                        elif isinstance(p, str):
                            url = p
                        if url:
                            urls.append(url)

        # 去重 + 规范化
        seen = set()
        result = []
        for u in urls:
            norm = normalize_image_url(u)
            if norm and norm not in seen:
                seen.add(norm)
                result.append(norm)

        return result

    def collect_comments(self, limit: int = 100, only_with_images: bool = True) -> list[dict]:
        """收集评论数据

        Args:
            limit: 最多收集的评论条数
            only_with_images: 是否只保留带图的评论

        Returns:
            评论列表，每条包含 content, user_name, time, images 等字段
        """
        item_id = self._item_id
        if not item_id:
            print('  ⚠️ 未设置 item_id，请先调用 set_item_id()')
            return []

        all_comments = []
        page_num = 1
        max_pages = (limit // 20) + 2  # 最多翻这么多页

        while len(all_comments) < limit and page_num <= max_pages:
            data = self._call_rate_api(item_id, page_num=page_num, page_size=20)

            comments = data.get('comments', [])
            if not comments:
                break

            for c in comments:
                images = self._extract_images_from_comment(c)

                if only_with_images and not images:
                    continue

                all_comments.append({
                    'comment_id': str(c.get('rateId', '')),
                    'user_name': c.get('userName', c.get('displayUserNick', '')),
                    'time': str(c.get('date', '')),
                    'content': c.get('content', c.get('rateContent', '')),
                    'images': images,
                    'video': '',
                    'likes': c.get('useful', c.get('usefulVoteCount', 0)),
                    'sku': c.get('auction', {}).get('skuText', '') if isinstance(c.get('auction'), dict) else '',
                })

                if len(all_comments) >= limit:
                    break

            page_num += 1

            # 如果当前页不足 20 条，已经到最后一页
            if len(comments) < 20:
                break

        return all_comments[:limit]

    def set_item_id(self, item_id: str):
        """设置商品 ID（在 open_comments 之前调用）"""
        self._item_id = item_id

    def open_comments(self) -> bool:
        """API 模式不需要打开评论区 —— 始终返回 True"""
        return bool(self._item_id)
