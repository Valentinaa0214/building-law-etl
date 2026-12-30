"""HTTP API smoke tests。"""

from fastapi.testclient import TestClient

from api_server import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_route():
    r = client.post("/v1/route", json={"query": "走道淨寬規定是什麼？"})
    assert r.status_code == 200
    assert r.json()["route"] == "rag"
