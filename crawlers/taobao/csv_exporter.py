import csv
from dataclasses import asdict
from typing import Iterable
from app.models.comment import Comment


def export_csv(comments: Iterable[Comment], output_file: str) -> None:
    rows = [asdict(c) for c in comments]
    if not rows:
        with open(output_file, "w", encoding="utf-8-sig") as f:
            f.write("")
        return
    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
