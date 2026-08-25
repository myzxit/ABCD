"""표 데이터 내보내기 (엑셀 / CSV)."""
from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from ..paths import export_dir


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or "export"


def default_path(prefix: str, ext: str = "xlsx") -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return export_dir() / f"{_safe(prefix)}_{stamp}.{ext}"


def to_csv(path: str | Path, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)
    return p


def to_excel(
    path: str | Path,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    sheet_name: str = "결과",
) -> Path:
    """openpyxl 이 없으면 CSV 로 대체 저장한다."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        return to_csv(Path(path).with_suffix(".csv"), headers, rows)

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]
    ws.append(list(headers))

    head_fill = PatternFill("solid", fgColor="2D6CDF")
    head_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = head_fill
        cell.font = head_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in rows:
        ws.append([_cell(v) for v in row])

    for idx, header in enumerate(headers, start=1):
        width = len(str(header)) + 4
        for row in rows[:200]:
            if idx - 1 < len(row):
                width = max(width, len(str(row[idx - 1])) + 2)
        ws.column_dimensions[get_column_letter(idx)].width = min(60, max(10, width))

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(p)
    return p


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (int, float, str)):
        return value
    return str(value)
