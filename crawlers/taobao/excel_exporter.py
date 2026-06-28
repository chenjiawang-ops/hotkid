from dataclasses import asdict
from typing import Iterable
from openpyxl import Workbook
from app.models.comment import Comment


def export_excel(comments: Iterable[Comment], output_file: str) -> None:
    rows = [asdict(c) for c in comments]
    wb = Workbook()
    ws = wb.active
    ws.title = "comments"
    if rows:
        headers = list(rows[0].keys())
        ws.append(headers)
        for row in rows:
            ws.append([str(row.get(h, "")) for h in headers])
    wb.save(output_file)
