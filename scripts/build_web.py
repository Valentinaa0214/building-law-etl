#!/usr/bin/env python3
"""把規則包轉成 web/rules.js，讓 Demo 與 Python 引擎使用同一份規則。"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "rules" / "evac_rules_v1.json"
DST = ROOT / "web" / "rules.js"


def render() -> str:
    bundle = json.loads(SRC.read_text(encoding="utf-8"))
    body = json.dumps(bundle, ensure_ascii=False, indent=1)
    return f"// 由 scripts/build_web.py 產生，請勿手動修改\nconst RULE_BUNDLE = {body};\n"


if __name__ == "__main__":
    DST.write_text(render(), encoding="utf-8")
    print(f"wrote {DST.relative_to(ROOT)}")
