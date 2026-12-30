"""讀取 .env（只補上還沒設定的環境變數）。"""

from __future__ import annotations

import os


def load_dotenv(base_dir: str = ".") -> None:
    path = os.path.join(base_dir, ".env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
