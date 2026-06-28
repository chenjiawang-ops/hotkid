import json
from dataclasses import asdict
from typing import Iterable
from app.models.product import Product
from app.models.comment import Comment


def export_json(product: Product, comments: Iterable[Comment], output_file: str) -> None:
    data = {
        "product": asdict(product),
        "comments": [asdict(c) for c in comments],
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
