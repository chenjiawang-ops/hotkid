from dataclasses import dataclass


@dataclass
class TaskConfig:
    product_url: str
    max_comments: int = 100
    only_with_images: bool = True
    output_dir: str = "output"
    user_data_dir: str = "playwright-data"
