"""條文切分：用官方全文快照驗證。"""

from law_etl.chinese_num import cn_to_int
from law_etl.grounding import article_text
from law_etl.segment import segment
from law_etl.tables import parse_tables


def test_full_law_is_segmented(law):
    assert len(law["articles"]) == 389


def test_hierarchy(articles):
    a92 = articles["92"]
    assert a92["part"] == "建築設計施工編"
    assert a92["chapter"].startswith("第四章")
    assert a92["section"].startswith("第一節")
    assert [s["label"] for s in a92["paragraphs"][0]["subparagraphs"]] == ["一", "二", "三", "四"]


def test_items_under_subparagraph(articles):
    sub2 = articles["93"]["paragraphs"][0]["subparagraphs"][1]
    assert [it["label"] for it in sub2["items"]] == ["（一）", "（二）", "（三）", "（四）", "（五）"]


def test_section_resets_when_chapter_changes(articles):
    arts = segment("第 一 章 甲\n第 一 節 子\n第 1 條\n內文\n第 二 章 乙\n第 2 條\n內文")
    assert arts[1]["section"] == ""
    assert articles["167"]["section"] == ""  # 第十章沒有節


def test_amended_article_number():
    assert segment("第 46-1 條\n測試條文。")[0]["flno"] == "46-1"


def test_table_with_wrapped_and_merged_cells(articles):
    rows = parse_tables(article_text(articles["92"]))
    assert rows[1] == [
        "一建築物使用類組為Ｄ－３、Ｄ－４、Ｄ－５組供教室使用部分", "二‧四○公尺以上", "一‧八○公尺以上",
    ]
    assert rows[4][0].startswith("三其他建築物：（二）")
    assert rows[4][1:] == ["一‧二○公尺以上"]


def test_cn_to_int():
    assert [cn_to_int(x) for x in ("四", "十五", "二十")] == [4, 15, 20]
