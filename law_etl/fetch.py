"""fetch 階段：取得法規原始內容。

來源優先序：
1. data/raw/{law_code}.html        線上抓取後的快取
2. data/snapshots/{law_code}.html  已版控的官方全文快照（clone 後離線可跑）
3. 線上抓取 law.moj.gov.tw          --refresh，或前兩者皆無時

`fetch_date` 一律是「內容實際抓取的日期」，讀快取時不會變成今天。
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import ssl
from dataclasses import dataclass

logger = logging.getLogger("law_etl")

_UA = "building-law-etl/1.0 (+https://github.com/Valentinaa0214/building-law-etl)"


@dataclass(frozen=True)
class RawDocument:
    text: str
    fetch_date: str
    origin: str  # cache | snapshot | online


def fetch_raw(
    cfg: dict,
    base_dir: str = ".",
    refresh: bool = False,
    insecure: bool = False,
) -> RawDocument:
    law_code = cfg["law_code"]
    cache = os.path.join(base_dir, "data", "raw", f"{law_code}.html")
    snapshot = os.path.join(base_dir, "data", "snapshots", f"{law_code}.html")

    if not refresh:
        for path, origin in ((cache, "cache"), (snapshot, "snapshot")):
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    return RawDocument(f.read(), _recorded_date(path), origin)

    html = _http_get(cfg["official_url"], insecure=insecure)
    today = datetime.date.today().isoformat()
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        f.write(html)
    with open(_meta_path(cache), "w", encoding="utf-8") as f:
        json.dump({"fetch_date": today, "source_url": cfg["official_url"]}, f, indent=2)
    return RawDocument(html, today, "online")


def _meta_path(html_path: str) -> str:
    return html_path[: -len(".html")] + ".meta.json"


def _recorded_date(html_path: str) -> str:
    """優先讀旁邊的 meta；舊快取沒有 meta 時退回檔案修改日期。"""
    meta = _meta_path(html_path)
    if os.path.exists(meta):
        with open(meta, encoding="utf-8") as f:
            return json.load(f)["fetch_date"]
    return datetime.date.fromtimestamp(os.path.getmtime(html_path)).isoformat()


def build_ssl_context() -> ssl.SSLContext:
    """維持憑證鏈與主機名稱驗證，只關閉 Python 3.13 起預設開啟的 RFC 5280 嚴格檢查。

    部分政府憑證缺少嚴格模式要求的擴充欄位，會因此驗證失敗。
    """
    import certifi

    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return ctx


def _http_get(url: str, insecure: bool = False) -> str:
    import requests
    from requests.adapters import HTTPAdapter

    class _Adapter(HTTPAdapter):
        def init_poolmanager(self, *args, **kwargs):
            kwargs["ssl_context"] = build_ssl_context()
            return super().init_poolmanager(*args, **kwargs)

    session = requests.Session()
    if insecure:
        logger.warning("--insecure：已關閉 TLS 憑證驗證，無法保證內容未被竄改")
    else:
        session.mount("https://", _Adapter())

    resp = session.get(url, headers={"User-Agent": _UA}, timeout=60, verify=not insecure)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text
