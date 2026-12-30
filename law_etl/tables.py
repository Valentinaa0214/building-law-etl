"""條文內的框線字元表格（┌─┬─┐）解析。

法規把門檻放在純文字表格裡，一個儲存格會被折成好幾行。這裡把它還原成
「列 → 儲存格」，讓抽取與引文驗證都能處理表格。
"""

from __future__ import annotations

import re

# parse 階段用它代替表格內的換行，避免 segment 把表格切成新的款；segment 結束時還原
TABLE_NL = "\x1f"

_BOX = "┌┬┐├┼┤└┴┘─│"
_RE_BOX = re.compile(f"[{_BOX}]")


def _clean(cell: str) -> str:
    return re.sub(r"\s+", "", cell)


def parse_tables(text: str) -> list[list[str]]:
    """回傳所有表格列（含表頭）；沒有表格時回傳空 list。"""
    rows: list[list[str]] = []
    cells: list[str] = []
    carry = ""

    def flush() -> None:
        nonlocal cells
        if any(cells):
            rows.append([_clean(c) for c in cells])
        cells = []

    def add(parts: list[str]) -> None:
        nonlocal cells
        if not cells:
            cells = [""] * len(parts)
        for i, part in enumerate(parts[: len(cells)]):
            cells[i] += part

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] not in "┌├└│":
            continue
        if line[0] in "┌├└":
            flush()
            carry = ""
            continue
        body = line[1:]
        if "├" in body:
            # 左欄延續、右欄換列：左欄以「其他建築物：（一）…」形式合併兩個子列
            left = body.split("├", 1)[0]
            if cells:
                cells[0] += left
                head = _clean(cells[0])
                if "：" in head:
                    carry = head.split("：", 1)[0] + "："
            flush()
            continue
        parts = body.rstrip("│").split("│")
        if not cells and carry:
            parts[0] = carry + parts[0]
            carry = ""
        add(parts)
    flush()
    return rows


def strip_tables(text: str) -> str:
    """移除表格行，只留一般文字。"""
    return "\n".join(ln for ln in text.splitlines() if not _RE_BOX.search(ln))
