from dataclasses import dataclass, field
from typing import List


@dataclass
class Product:
    url: str = ""
    title: str = ""
    shop_name: str = ""
    price: str = ""
    main_image: str = ""
    sku_summary: List[str] = field(default_factory=list)
