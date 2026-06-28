from dataclasses import dataclass, field
from typing import List


@dataclass
class Comment:
    comment_id: str = ""
    user_name: str = ""
    time: str = ""
    sku: str = ""
    content: str = ""
    append_content: str = ""
    images: List[str] = field(default_factory=list)
    video: str = ""
    likes: int = 0
