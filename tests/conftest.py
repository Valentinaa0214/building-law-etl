import json

import pytest

from law_etl.pipeline import run


@pytest.fixture(scope="session")
def law(tmp_path_factory):
    """從已版控的官方快照跑完整 ETL（離線）。"""
    import shutil

    base = tmp_path_factory.mktemp("etl")
    shutil.copytree("data/snapshots", base / "data" / "snapshots")
    result = run("D0070115", base_dir=str(base))
    assert result["errors"] == []
    return result["law"]


@pytest.fixture(scope="session")
def articles(law):
    return {a["flno"]: a for a in law["articles"]}


@pytest.fixture(scope="session")
def bundle():
    with open("data/rules/evac_rules_v1.json", encoding="utf-8") as f:
        return json.load(f)
