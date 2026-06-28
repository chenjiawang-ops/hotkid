"""
拼多多商品页解析 — 主图 + 评论区图片 DOM 提取

策略：
    1. 优先拦截页面发出的商品详情 API（JSON 数据最干净）
    2. 回退到 DOM 提取
"""
import time
import json
import asyncio
from typing import Optional, List, Dict


class PDDProductPage:
    """拼多多商品页解析器

    通过 DOM 提取商品主图和评论区图片。
    拼多多移动端页面结构高度动态化，选择器需要多路回退。
    """

    # 商品主图选择器（PDD 移动端轮播区）
    MAIN_IMAGE_SELECTORS = [
        # 优先：大图 src 属性
        '.swiper-slide-active img[src]',
        '.swiper-wrapper img[src]',
        '.goods-gallery img[src]',
        '.carousel img[src]',
        '.banner-img img[src]',
        # 轮播内的大图
        '[class*="swiper"] img[src]',
        '[class*="gallery"] img[src]',
        '[class*="carousel"] img[src]',
        # 直接的数据属性
        'img[data-src][class*="main"]',
        'img[src*="omsphoto"]',     # PDD 图片 CDN
        'img[src*="pddpic.com"]',   # 另一个CDN
        'img[src*="t00img"]',
    ]

    # 评论区块选择器
    COMMENT_SECTION_SELECTORS = [
        '[class*="comment"]',
        '[class*="review"]',
        '[class*="eval"]',
        '[class*="rating"]',
        '#comment-section',
        '#reviews',
    ]

    # 评论卡片内图片选择器
    COMMENT_IMAGE_SELECTORS = [
        'img[src*="pddpic"]',
        'img[src*="omsphoto"]',
        'img[src*="t00img"]',
        'img[src*="review"]',
        'img[src*="comment"]',
        'img[src*="eval"]',
    ]

    # 商品主图尺寸阈值（小于这个的忽略，避免小图标干扰）
    MIN_MAIN_IMAGE_WIDTH = 200
    MIN_MAIN_IMAGE_HEIGHT = 200

    # 评论图尺寸阈值
    MIN_COMMENT_IMAGE_WIDTH = 80
    MIN_COMMENT_IMAGE_HEIGHT = 80

    def __init__(self, page, user_data_dir: str = None):
        """
        Args:
            page: Playwright page 对象
            user_data_dir: 浏览器数据目录（用于判定登录状态）
        """
        self.page = page
        self.user_data_dir = user_data_dir

        # 拦截的 API 响应缓存
        self._api_responses = []
        self._product_detail = None

    # ========== API 拦截 ==========

    def setup_api_interception(self):
        """拦截页面发出的商品详情和评论 API 请求"""
        self._api_responses = []

        def handle_response(response):
            url = response.url
            if "api/v5/goods" in url or "goods_detail" in url or "goods_info" in url:
                try:
                    body = response.json()
                    self._api_responses.append(("goods_detail", body))
                    self._product_detail = body
                    print(f"     📡 拦截到商品详情 API: {url[:80]}")
                except Exception:
                    pass
            elif "reviews" in url or "comment" in url:
                try:
                    body = response.json()
                    self._api_responses.append(("reviews", body))
                    print(f"     📡 拦截到评论 API: {url[:80]}")
                except Exception:
                    pass

        self.page.on("response", handle_response)

    # ========== 主图提取 ==========

    def extract_main_image_from_api(self) -> Optional[str]:
        """从拦截的 API 数据中提取商品主图"""
        if not self._product_detail:
            return None

        detail = self._product_detail

        # 尝试多种 JSON 路径
        candidates = []

        # goods_detail.item.goods_gallery_urls
        try:
            item = detail.get("goods_detail", {}).get("item", {}) or detail.get("item", {}) or detail
            gallery = item.get("goods_gallery_urls") or item.get("gallery") or []
            if gallery:
                candidates.extend(gallery)
        except Exception:
            pass

        # 顶层 gallery
        try:
            gallery = detail.get("gallery") or detail.get("goods_gallery_urls") or []
            if gallery:
                candidates.extend(gallery)
        except Exception:
            pass

        # 单个 image_url
        try:
            url = detail.get("image_url") or detail.get("main_image") or detail.get("goods_image_url")
            if url:
                candidates.append(url)
        except Exception:
            pass

        for url in candidates:
            if url and isinstance(url, str) and url.startswith("http"):
                return url

        return None

    def extract_main_image_from_dom(self) -> Optional[str]:
        """从 DOM 中提取商品主图 URL"""
        # 等待页面渲染
        self.page.wait_for_timeout(3000)

        # 收集所有候选图片
        candidates = []

        # 方案1：用选择器找
        for sel in self.MAIN_IMAGE_SELECTORS:
            try:
                elements = self.page.locator(sel).all()
                for el in elements:
                    try:
                        src = el.get_attribute("src")
                        # 也检查 data-src（懒加载）
                        if not src:
                            src = el.get_attribute("data-src")
                        if src and src.startswith("http"):
                            candidates.append(src)
                    except Exception:
                        continue
            except Exception:
                continue

        # 方案2：全局搜索所有 img 标签，按尺寸过滤
        if not candidates:
            print(f"     🔍 选择器未命中，回退到全局 img 扫描")
            try:
                all_imgs = self.page.evaluate("""
                    () => {
                        const imgs = [];
                        document.querySelectorAll('img').forEach(img => {
                            const src = img.src || img.dataset.src || '';
                            if (src && src.startsWith('http') &&
                                img.naturalWidth >= MIN_W || img.naturalHeight >= MIN_H) {
                                imgs.push({
                                    src: src,
                                    w: img.naturalWidth,
                                    h: img.naturalHeight,
                                    area: img.naturalWidth * img.naturalHeight
                                });
                            }
                        });
                        return imgs.sort((a, b) => b.area - a.area);
                    }
                """.replace("MIN_W", str(self.MIN_MAIN_IMAGE_WIDTH))
                  .replace("MIN_H", str(self.MIN_MAIN_IMAGE_HEIGHT)))
                for img_info in (all_imgs or []):
                    candidates.append(img_info["src"])
            except Exception as e:
                print(f"     ⚠️ 全局 img 扫描失败: {e}")

        # 过滤并返回最佳候选
        for url in candidates:
            url = self._normalize_url(url)
            if url:
                return url

        return None

    def extract_main_image(self) -> Optional[str]:
        """提取商品主图（API 优先，DOM 回退）"""
        # 先尝试 API
        url = self.extract_main_image_from_api()
        if url:
            print(f"     ✅ 主图 (API): {url[:80]}...")
            return url

        # DOM 回退
        url = self.extract_main_image_from_dom()
        if url:
            print(f"     ✅ 主图 (DOM): {url[:80]}...")
            return url

        print(f"     ❌ 未找到商品主图")
        return None

    # ========== 评论区滚动加载 ==========

    def scroll_to_comments(self, max_scrolls: int = 10) -> bool:
        """滚动页面加载评论区

        拼多多的评论是懒加载的，需要滚动到评论区触发。
        """
        print(f"     📜 滚动页面加载评论区...")

        for i in range(max_scrolls):
            # 先尝试找评论区元素
            found = False
            for sel in self.COMMENT_SECTION_SELECTORS:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0:
                        el.scroll_into_view_if_needed()
                        found = True
                        break
                except Exception:
                    continue

            if found:
                # 等懒加载渲染
                self.page.wait_for_timeout(2000)
                # 检查是否有评论图片
                if self._has_comment_images():
                    return True

            # 继续向下滚动
            self.page.evaluate("window.scrollBy(0, window.innerHeight * 0.8)")
            self.page.wait_for_timeout(1500)

        return self._has_comment_images()

    def _has_comment_images(self) -> bool:
        """检查当前页面是否已有评论图片"""
        try:
            count = self.page.evaluate("""
                () => {
                    let count = 0;
                    document.querySelectorAll('img').forEach(img => {
                        const src = img.src || '';
                        if ((src.includes('pddpic') || src.includes('omsphoto') || src.includes('t00img')) &&
                            img.naturalWidth > 60 && img.naturalHeight > 60) {
                            count++;
                        }
                    });
                    return count;
                }
            """)
            return (count or 0) > 0
        except Exception:
            return False

    # ========== 评论图提取 ==========

    def extract_comment_images_from_api(self) -> List[str]:
        """从拦截的评论 API 数据中提取评论图片"""
        urls = []
        for tag, body in self._api_responses:
            if tag != "reviews":
                continue
            try:
                # reviews.list.review_info_list[].pictures
                review_list = (
                    body.get("reviews", {}).get("list", [])
                    or body.get("review_info_list", [])
                    or body.get("list", [])
                    or []
                )
                for review in review_list:
                    pictures = review.get("pictures") or review.get("photos") or []
                    for pic in pictures:
                        url = pic if isinstance(pic, str) else pic.get("url", "")
                        url = self._normalize_url(url)
                        if url:
                            urls.append(url)
            except Exception:
                continue
        return urls

    def extract_comment_images_from_dom(self, max_images: int = 10) -> List[str]:
        """从 DOM 中提取评论图片 URL"""
        urls = []
        seen = set()

        # 先滚动加载评论
        self.scroll_to_comments()

        # 在评论区内找图片
        for section_sel in self.COMMENT_SECTION_SELECTORS:
            if len(urls) >= max_images:
                break
            try:
                sections = self.page.locator(section_sel).all()
                for section in sections:
                    if len(urls) >= max_images:
                        break
                    for img_sel in self.COMMENT_IMAGE_SELECTORS:
                        try:
                            imgs = section.locator(img_sel).all()
                            for img in imgs:
                                if len(urls) >= max_images:
                                    break
                                try:
                                    src = img.get_attribute("src")
                                    if not src:
                                        src = img.get_attribute("data-src")
                                    src = self._normalize_url(src)
                                    if src and src not in seen:
                                        seen.add(src)
                                        urls.append(src)
                                except Exception:
                                    continue
                        except Exception:
                            continue
            except Exception:
                continue

        # 全局回退：如果评论区没找到图，搜索整个页面
        if not urls:
            print(f"     🔍 评论区未命中，回退到全局搜索评论图")
            urls = self._extract_comment_images_global(max_images)

        return urls[:max_images]

    def _extract_comment_images_global(self, max_images: int = 10) -> List[str]:
        """全局搜索页面中疑似评论图片的 img 元素"""
        try:
            results = self.page.evaluate(f"""
                () => {{
                    const urls = [];
                    const seen = new Set();
                    document.querySelectorAll('img').forEach(img => {{
                        const src = img.src || img.dataset.src || '';
                        if (src && src.startsWith('http') &&
                            img.naturalWidth > {self.MIN_COMMENT_IMAGE_WIDTH} &&
                            img.naturalHeight > {self.MIN_COMMENT_IMAGE_HEIGHT} &&
                            (src.includes('pddpic') || src.includes('omsphoto') || src.includes('t00img'))) {{
                            if (!seen.has(src)) {{
                                seen.add(src);
                                urls.push(src);
                            }}
                        }}
                    }});
                    return urls.slice(0, {max_images});
                }}
            """)
            return results or []
        except Exception as e:
            print(f"     ⚠️ 全局评论图搜索失败: {e}")
            return []

    def extract_comment_images(self, max_images: int = 10) -> List[str]:
        """提取评论图片（API 优先 + DOM 合并去重）"""
        # API 来源
        api_urls = self.extract_comment_images_from_api()

        if api_urls:
            print(f"     ✅ 评论图 (API): {len(api_urls)} 张")
            return api_urls[:max_images]

        # DOM 来源
        dom_urls = self.extract_comment_images_from_dom(max_images)
        if dom_urls:
            print(f"     ✅ 评论图 (DOM): {len(dom_urls)} 张")
        else:
            print(f"     ⚠️ 未找到评论图片（该商品可能无晒图）")

        return dom_urls

    # ========== 辅助方法 ==========

    @staticmethod
    def _normalize_url(url: Optional[str]) -> Optional[str]:
        """标准化图片 URL"""
        if not url or not isinstance(url, str):
            return None
        url = url.strip()
        if not url.startswith("http"):
            return None
        # 去掉尺寸后缀（?imageView2/... 之类）
        # PDD 的图通常不需要特殊处理
        return url

    # ========== 主流程 ==========

    def fetch(self, goods_url: str, max_comment_images: int = 10) -> Dict:
        """完整的商品页数据抓取

        Args:
            goods_url: PDD 商品详情页 URL
            max_comment_images: 最多抓取多少张评论图

        Returns:
            {
                "main_image": str or None,
                "comment_images": [str, ...],
                "product_title": str,
            }
        """
        print(f"  🛒 打开 PDD 商品页: {goods_url}")

        # 访问页面
        self.page.goto(goods_url, wait_until="domcontentloaded", timeout=30000)
        self.page.wait_for_timeout(3000)

        # 获取主图
        main_image = self.extract_main_image()

        # 获取评论图
        comment_images = self.extract_comment_images(max_comment_images)

        # 获取商品标题（用于日志）
        title = ""
        try:
            title = self.page.title() or ""
        except Exception:
            pass

        return {
            "main_image": main_image,
            "comment_images": comment_images,
            "product_title": title,
        }
