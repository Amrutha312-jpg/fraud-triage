import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    return TestClient(app)

def pay(c, amount=500, city="Mangaluru", ts="2026-12-20T14:00"):
    return c.post("/api/transactions", json={"customer": "c101", "amount": amount, "city": city, "timestamp": ts})

def test_normal_then_suspicious(client):
    assert pay(client).json()["decision"] == "APPROVE"
    bad = pay(client, 25000, "Delhi", "2026-12-21T02:00").json()
    assert bad["decision"] == "BLOCK" and len(bad["reasons"]) >= 3

def test_validation_and_missing(client):
    assert pay(client, -5).status_code == 422
    assert client.patch("/api/transactions/99", json={"verdict": "fraud"}).status_code == 404

def test_review_and_filter(client):
    i = pay(client).json()["id"]
    assert client.patch(f"/api/transactions/{i}", json={"verdict": "legit"}).status_code == 200
    assert client.get("/api/transactions?decision=APPROVE").json()[0]["verdict"] == "legit"
    assert client.get("/").status_code == 200
