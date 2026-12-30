"""HTML 解析與抓取日期。"""

import json
import ssl

from law_etl.fetch import build_ssl_context, fetch_raw
from law_etl.parse import parse_amend_date, parse_raw

CFG = {"law_code": "D0070115", "official_url": "https://example.invalid"}


def test_amend_date_is_read_from_page():
    with open("data/snapshots/D0070115.html", encoding="utf-8") as f:
        assert parse_amend_date(f.read()) == "2026-02-23"
    assert parse_amend_date("純文字") is None


def test_plain_text_passthrough():
    assert parse_raw("第 1 條\n內文") == "第 1 條\n內文"


def test_fetch_date_is_when_the_content_was_fetched():
    doc = fetch_raw(CFG)
    assert doc.origin in {"snapshot", "cache"}
    with open("data/snapshots/D0070115.meta.json", encoding="utf-8") as f:
        assert json.load(f)["fetch_date"] == "2026-07-19"


def test_cache_wins_over_snapshot_and_keeps_its_date(tmp_path):
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    (raw / "D0070115.html").write_text("<html>x</html>", encoding="utf-8")
    (raw / "D0070115.meta.json").write_text('{"fetch_date": "2026-01-02"}')
    doc = fetch_raw(CFG, base_dir=str(tmp_path))
    assert (doc.origin, doc.fetch_date) == ("cache", "2026-01-02")


def test_tls_verification_stays_on():
    ctx = build_ssl_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname
