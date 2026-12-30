"""規則式門檻抽取（離線 baseline）。

只抽「要求」，不抽「條件」：「寬度不得小於一‧二公尺」是要求，
「樓地板面積超過五百平方公尺者」是適用條件，兩者都有數字但不能混為一談。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .chinese_num import cn_to_int, normalize_digits
from .tables import parse_tables, strip_tables

_NUM = r"[一二兩三四五六七八九十百零○〇\d]+(?:[‧．.・·點][一二三四五六七八九零○〇\d]+)?"
_UNIT = r"平方公尺|公尺|公分|座|處"
_OP = {
    "不得小於": ">=", "不得少於": ">=", "不得低於": ">=", "至少": ">=", "以上": ">=",
    "不得超過": "<=", "不得大於": "<=", "以下": "<=", "以內": "<=",
}
# 不得小於 1.2 公尺 / 減為三十公尺以下
_RE_PRE = re.compile(rf"(不得小於|不得少於|不得低於|不得超過|不得大於|至少應?有?)({_NUM})({_UNIT})")
_RE_REDUCED = re.compile(rf"減為({_NUM})({_UNIT})(以下|以上)?")
# 應為九十公分以上 / 寬一‧五公尺以上之通路
_RE_POST = re.compile(rf"({_NUM})({_UNIT})(以上|以下|以內)")

# 緊接在後面代表這是條件，不是要求（…以上者、…以上之樓層）
_RE_CONDITION_TAIL = re.compile(r"^(?:者|，?且|時|之(?:建築物|樓層|居室|基地|房間|場所))")
_OBLIGATION = ("應", "須", "寬", "高", "設置", "減為", "增為", "下垂")
# 依面積換算的公式：每一○○平方公尺寬三十六公分
_RE_FORMULA = re.compile(rf"每{_NUM}平方公尺[^，。；]{{0,12}}$")

_CN = {**{c: i for i, c in enumerate("零一二三四五六七八九")}, "○": 0, "〇": 0, "兩": 2}


@dataclass(frozen=True)
class Requirement:
    target: str
    operator: str
    threshold: float
    unit: str
    quote: str
    from_table: bool = False


def parse_number(raw: str) -> float | None:
    """一‧二 → 1.2；五○○ → 500；十五 → 15；一點四零 → 1.4。"""
    s = normalize_digits(raw)
    whole, *frac = re.split(r"[‧．.・·點]", s)
    if re.search("[十百]", whole):
        n = cn_to_int(whole)
        if n is None:
            return None
        text = str(n)
    else:
        text = "".join(str(_CN.get(c, c)) for c in whole)
    if frac:
        text += "." + "".join(str(_CN.get(c, c)) for c in frac[0])
    return float(text) if re.fullmatch(r"\d+(\.\d+)?", text) else None


# (最靠近門檻的關鍵字, 對應的量)
_DIMENSIONS = [
    ("步行距離", "walk"), ("水平距離", "distance"), ("距離", "distance"), ("相距", "distance"),
    ("面積", "area"), ("斷面積", "area"), ("邊長", "edge"), ("下垂", "drop"),
    ("寬度", "width"), ("寬", "width"), ("深度", "depth"), ("深", "depth"),
    ("淨高", "height"), ("高度", "height"), ("高", "height"), ("級高", "height"), ("厚度", "thickness"),
]
_SUBJECTS = [
    ("防火門", "door"), ("走廊", "corridor"), ("通路", "passage"), ("排煙口", "smoke_vent"),
    ("出入口", "exit"), ("樓梯", "stair"), ("窗戶", "window"), ("平臺", "platform"),
    ("進風", "air_inlet"), ("管道", "duct"), ("欄桿", "railing"), ("扶手", "handrail"),
    ("天花板", "ceiling"), ("防煙壁", "smoke_curtain"),
]


def _nearest(text: str, table: list[tuple[str, str]]) -> str | None:
    best, pos = None, -1
    for word, name in table:
        end = text.rfind(word) + len(word)
        if text.rfind(word) >= 0 and end > pos:
            best, pos = name, end
    return best


def _target(before: str, after: str, unit: str) -> str:
    if unit in ("座", "處"):
        if unit == "座" or "樓梯" in after[:12]:
            is_safety = "安全梯" in after[:8] or "安全梯" in before[-10:]
            return "safety_stair.count" if is_safety else "stair.count"
        return "exit.count" if "出入口" in after[:14] else "count"
    dim = _nearest(before, _DIMENSIONS)
    if dim == "walk":
        return "evac.walking_distance_m"
    if unit == "平方公尺":
        dim = "area"
    subject = _nearest(before, _SUBJECTS)
    if subject is None and "通路" in after[:12]:
        subject = "passage"
    suffix = {"area": "area_sqm", "distance": "distance_m"}.get(dim or "", f"{dim or 'length'}_mm")
    return f"{subject or 'geometry'}.{suffix}"


def _convert(value: float, unit: str, target: str) -> tuple[float, str]:
    if unit == "平方公尺":
        return value, "sqm"
    if unit in ("座", "處"):
        return value, "count"
    metres = value if unit == "公尺" else value / 100
    if target.endswith("_m"):
        return round(metres, 6), "m"
    return round(metres * 1000, 3), "mm"


def _clause_start(text: str, pos: int) -> int:
    return max(text.rfind(ch, 0, pos) for ch in "。；\n") + 1


def _is_formula(text: str, start: int, end: int) -> bool:
    tail = re.split(r"[，。；]", text[end : end + 40])[0]
    return bool(_RE_FORMULA.search(text[max(0, start - 40):start])) or "計算值" in tail


def extract_requirements(text: str) -> list[Requirement]:
    """從一條條文的全文抽出所有固定數值要求，依出現順序、去除重複。"""
    body = strip_tables(text)
    found: list[tuple[int, Requirement]] = []
    used: list[tuple[int, int]] = []

    def add(m: re.Match, op: str, raw_num: str, unit: str) -> None:
        if any(m.start() < e and s < m.end() for s, e in used):
            return
        value = parse_number(raw_num)
        if value is None or _is_formula(body, m.start(), m.end()):
            return
        before = body[_clause_start(body, m.start()):m.start()]
        after = body[m.end():m.end() + 20]
        if unit in ("公尺", "公分") and not _nearest(before, _DIMENSIONS):
            # 目以下常省略主詞，往前找上一層的「步行距離」「寬度」
            before = body[max(0, m.start() - 200):m.start()]
        target = _target(before, after, unit)
        number, norm_unit = _convert(value, unit, target)
        used.append((m.start(), m.end()))
        found.append((m.start(), Requirement(target, op, number, norm_unit, m.group(0))))

    for m in _RE_PRE.finditer(body):
        add(m, _OP.get(m.group(1), ">="), m.group(2), m.group(3))
    for m in _RE_REDUCED.finditer(body):
        ctx = body[max(0, m.start() - 200):m.start()]
        # 「甲者減為乙」是在調整上限；只處理前文談步行距離的情形
        if m.group(2) == "公尺" and "步行距離" in ctx:
            add(m, "<=", m.group(1), m.group(2))
    for m in _RE_POST.finditer(body):
        after = body[m.end():m.end() + 12]
        clause = body[_clause_start(body, m.start()):m.start()]
        last = re.split(r"[，：]", clause)[-1]
        in_scope_clause = after.startswith(("，", "。")) and "在" in last[-12:] and "應" not in last
        if _RE_CONDITION_TAIL.match(after) or in_scope_clause:
            continue
        if not any(w in last for w in _OBLIGATION):
            continue
        add(m, _OP[m.group(3)], m.group(1), m.group(2))

    rows = parse_tables(text)
    if rows:
        header = rows[0]
        topic = body[:60]
        for row in rows[1:]:
            for i, cell in enumerate(row[1:], start=1):
                m = re.fullmatch(rf"({_NUM})({_UNIT})(以上|以下)", cell)
                value = parse_number(m.group(1)) if m else None
                if value is None:
                    continue
                label = header[i] if i < len(header) else ""
                target = _target(topic + label, "", m.group(2))
                number, unit = _convert(value, m.group(2), target)
                found.append((
                    len(body) + len(found),
                    Requirement(target, _OP[m.group(3)], number, unit, f"{row[0]}｜{cell}", True),
                ))

    out: list[Requirement] = []
    seen: set[tuple] = set()
    for _, r in sorted(found, key=lambda x: x[0]):
        key = (r.target, r.operator, r.threshold, r.unit)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out
