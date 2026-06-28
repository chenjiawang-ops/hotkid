import re
from urllib.parse import urljoin


class TaobaoProductPage:
    def __init__(self, page):
        self.page = page

    def open(self, url: str):
        self.page.goto(url, wait_until="domcontentloaded", timeout=60000)

    def is_on_login_page(self) -> bool:
        """检测当前是否在淘宝登陆页面"""
        url = (self.page.url or "").lower()
        return "login.taobao.com" in url or "login.m.taobao.com" in url

    def wait_for_login(self, timeout_sec: int = 120) -> bool:
        # 若跳到登录页，给用户时间手动登录
        for _ in range(int(timeout_sec / 2)):
            url = (self.page.url or "").lower()
            if "login.taobao.com" not in url and "login.m.taobao.com" not in url:
                return True
            self.page.wait_for_timeout(2000)
        return False

    def _pick_text(self, selectors: list[str]) -> str:
        for sel in selectors:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0:
                    txt = (loc.inner_text(timeout=1500) or "").strip()
                    if txt:
                        return txt
            except Exception:
                continue
        return ""

    def _pick_attr(self, selectors: list[str], attr: str) -> str:
        for sel in selectors:
            try:
                loc = self.page.locator(sel).first
                if loc.count() > 0:
                    val = (loc.get_attribute(attr, timeout=1500) or "").strip()
                    if val:
                        return val
            except Exception:
                continue
        return ""

    def parse_basic_info(self) -> dict:
        self.page.wait_for_timeout(2500)
        title = self._pick_text([
            "h1",
            "[data-title]",
            ".tb-main-title",
            ".ItemHeader--mainTitle--*",
            ".title--mainTitle--*",
            "[class*='title']",
        ])
        shop_name = self._pick_text([
            "a[href*='shop']",
            "[class*='shopName']",
            "[class*='Shop'] a",
            ".shopName",
        ])
        price = self._pick_text([
            "[class*='price']",
            ".Price--priceText--*",
            ".tb-property-cont .price",
            "[data-price]",
        ])
        if not price:
            html = self.page.content()
            m = re.search(r'"price"\s*[:=]\s*"?([0-9]+(?:\.[0-9]+)?)"?', html)
            if m:
                price = m.group(1)

        # 商品主图：优先取 #mainPicImageEl / #J_ImgBooth，不取页面上的随机小图标
        main_image = self._pick_attr([
            "#mainPicImageEl",
            "#J_ImgBooth",
            ".J_ImgBooth",
            "img#mainPicImageEl",
        ], "src")
        if not main_image:
            main_image = self._pick_attr([
                "img[src*='alicdn']",
                "img",
            ], "src")
        if main_image and main_image.startswith("//"):
            main_image = "https:" + main_image
        elif main_image and main_image.startswith("/"):
            main_image = urljoin(self.page.url, main_image)

        sku_summary = []
        for sel in ["[class*='sku']", "[class*='Sku']", "[class*='prop']"]:
            try:
                texts = self.page.locator(sel).all_inner_texts()
                for t in texts:
                    t = (t or "").strip()
                    if t and t not in sku_summary:
                        sku_summary.append(t)
                if sku_summary:
                    break
            except Exception:
                continue

        return {
            "title": title,
            "shop_name": shop_name,
            "price": price,
            "main_image": main_image,
            "sku_summary": sku_summary[:20],
        }
