from dataclasses import dataclass, field
from typing import List, Optional
from crawlers.taobao.product import Product
from crawlers.taobao.comment import Comment


@dataclass
class TaskResult:
    ok: bool = False
    message: str = ""
    product: Optional[Product] = None
    comments: List[Comment] = field(default_factory=list)
    output_dir: str = ""
