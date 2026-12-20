import pytest
from fastapi.testclient import TestClient

from calorie_buddy import server

TOKEN = "test-token"
H = {"X-CalorieBuddy-Token": TOKEN}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("CALORIE_BUDDY_SERVER_TOKEN", TOKEN)
    return TestClient(server.app)


def test_health_needs_no_token(client):
    assert client.get("/health").json() == {"ok": True}


def test_check_rejects_missing_or_wrong_token(client):
    assert client.post("/check").status_code == 401
    assert client.post("/check", headers={"X-CalorieBuddy-Token": "wrong"}).status_code == 401


def test_check_refuses_when_server_token_not_configured(monkeypatch):
    monkeypatch.delenv("CALORIE_BUDDY_SERVER_TOKEN", raising=False)
    assert TestClient(server.app).post("/check", headers=H).status_code == 503


def test_check_notify_returns_title_and_body(client):
    r = client.post("/check", headers=H, json={"case": "1_review_card"})
    assert r.status_code == 200
    d = r.json()
    assert d["decision"] == "notify" and d["notify"] is True
    assert "17:00" in d["title"]
    first_line, *rest = d["body"].split("\n")
    assert first_line.strip() and "•" not in first_line  # 첫 줄은 카드 문구
    assert any(line.startswith("• ") for line in rest)  # 확인할 항목이 알림 본문에 들어감


def test_check_defaults_to_review_card_case_without_body(client):
    d = client.post("/check", headers=H).json()
    assert d["case"] == "1_review_card" and d["notify"] is True


def test_check_silent_returns_empty_body_so_shortcut_shows_nothing(client):
    d = client.post("/check", headers=H, json={"case": "2_pref_weekly_silent"}).json()
    assert d["decision"] == "silent" and d["notify"] is False
    assert d["title"] == "" and d["body"] == ""
    assert "주간 요약" in d["reason"]


def test_check_unknown_case_is_404(client):
    assert client.post("/check", headers=H, json={"case": "nope"}).status_code == 404

