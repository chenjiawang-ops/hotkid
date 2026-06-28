from crawlers.taobao.product import Product


def parse_product(url: str, raw: dict) -> Product:
    return Product(
        url=url,
        title=raw.get("title", ""),
        shop_name=raw.get("shop_name", ""),
        price=raw.get("price", ""),
        main_image=raw.get("main_image", ""),
        sku_summary=raw.get("sku_summary", []),
    )
