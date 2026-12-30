"""Demo 的 Excel／CSV 解析。"""

import base64
import io
import json
import shutil
import subprocess

import openpyxl
import pytest

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="需要 Node.js")

SCRIPT = """
  const t = require('./web/table.js');
  const data = Buffer.from(require('fs').readFileSync(0, 'utf8'), 'base64');
  t.readFile(new Blob([data])).then(
    r => process.stdout.write(JSON.stringify(r)),
    e => process.stdout.write(JSON.stringify({ error: e.message })));
"""


def read(data: bytes) -> dict:
    proc = subprocess.run(["node", "-e", SCRIPT], input=base64.b64encode(data).decode(),
                          capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def rows(text: str, encoding: str = "utf-8") -> dict:
    return read(text.encode(encoding))


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "big5"])
def test_csv_encodings(encoding):
    r = rows("樓層,用途類組,走廊寬度(mm)\r\n3F,B-2,1800\r\n", encoding)
    assert r["problems"] == []
    assert r["floors"] == [{"floor": "3", "use": "B-2", "corridor": "1800", "line": 2}]


def test_xlsx_with_title_row_numbers_and_booleans():
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in (["某大樓 <A&B>"], ["樓層", "用途", "防火構造", "步行距離", "備註"],
                [16, "B-2", True, 28.5, "x"], ["B1", "Ｇ－２", "否", None, None]):
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    r = read(buf.getvalue())
    assert r["floors"] == [
        {"floor": "16", "use": "B-2", "fire": "yes", "walk": "28.5", "line": 3},
        {"floor": "-1", "use": "G-2", "fire": "no", "line": 4},
    ]
    assert r["problems"] == ["沒有用到的欄位：備註"]


def test_units_and_thousand_separators():
    r = rows('樓層,用途類組,走廊寬度,出入口寬度,樓地板面積\n2樓,B-2,1.8公尺,"1,200 mm",150 ㎡\n')
    floor = r["floors"][0]
    assert (floor["corridor"], floor["exit"], floor["area"]) == ("1800", "1200", "150")


def test_unreadable_cells_become_unknown_and_are_reported():
    r = rows("樓層,用途類組,防火構造,步行距離\n頂樓,B-2,大概是,很遠\n5F,,是,10\n")
    assert r["floors"] == [{"use": "B-2", "line": 2}]
    assert "樓層「頂樓」" in r["problems"][0] and "步行距離「很遠」" in r["problems"][0]
    assert "第 3 列沒有用途類組" in r["problems"][1]


@pytest.mark.parametrize("data, message", [
    (b"a,b\n1,2\n", "找不到標題列"),
    ("樓層,用途類組\n".encode(), "沒有可以檢查的資料"),
    (b"%PDF-1.7", "不能讀 PDF"),
    (b"\xd0\xcf\x11\xe0", "另存成 .xlsx"),
    (b"PK\x03\x04broken", "不是有效的 Excel"),
])
def test_bad_files_explain_what_to_do(data, message):
    assert message in read(data)["error"]
