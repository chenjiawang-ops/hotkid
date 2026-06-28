from crawlers.taobao.comment import Comment


def parse_comments(raw_comments: list[dict]) -> list[Comment]:
    comments: list[Comment] = []
    for item in raw_comments:
        comments.append(
            Comment(
                comment_id=str(item.get("comment_id", "")),
                user_name=item.get("user_name", ""),
                time=item.get("time", ""),
                sku=item.get("sku", ""),
                content=item.get("content", ""),
                append_content=item.get("append_content", ""),
                images=item.get("images", []) or [],
                video=item.get("video", ""),
                likes=int(item.get("likes", 0) or 0),
            )
        )
    return comments
