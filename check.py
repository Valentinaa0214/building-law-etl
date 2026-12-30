#!/usr/bin/env python3
"""建築合規檢查 CLI（不需網路、不需 API key）。

用法：
    python check.py examples/mall_violations.json
    python check.py examples/mall_violations.json --json

結束碼：0 全部符合｜1 有違規｜2 沒有違規但需要補資料｜3 輸入錯誤
"""

from __future__ import annotations

import argparse
import json
import sys

from law_etl.rule_engine import InputError, check

_LABEL = {"fail": "違規", "needs_review": "需人工確認", "pass": "符合"}
_EXIT = {"pass": 0, "not_applicable": 0, "fail": 1, "needs_review": 2}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="以 active 規則檢查建築 JSON")
    p.add_argument("building", help="建築 JSON 路徑（格式見 schemas/building_v1.json）")
    p.add_argument("--json", action="store_true", help="輸出完整 JSON")
    args = p.parse_args(argv)

    try:
        with open(args.building, encoding="utf-8") as f:
            result = check(json.load(f))
    except (OSError, json.JSONDecodeError, InputError) as exc:
        print(f"輸入錯誤：{exc}", file=sys.stderr)
        return 3

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return _EXIT[result["overall"]]

    s = result["summary"]
    print(f"違規 {s['violations']}｜需人工確認 {s['needs_review']}｜符合 {s['passes']}"
          f"（法規版本 {result['law_version']}）")
    for row in result["violations"] + result["needs_review"] + result["passes"]:
        c = row["citation"]
        print(f"\n[{_LABEL[row['status']]}] {row['context']}｜{row['title']}")
        print(f"  {row['message']}")
        if row["status"] != "pass":
            print(f"  {c['article_ref']}：「{c['source_quote']}」")
            for a in c["adjustments"]:
                print(f"  {a['article_ref']}：「{a['source_quote']}」")
    return _EXIT[result["overall"]]


if __name__ == "__main__":
    sys.exit(main())
