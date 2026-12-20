import json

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



# ---------- 실제 기록: /log 와 /check live ----------
@pytest.fixture
def live(client, monkeypatch, tmp_path):
    path = tmp_path / "meals.json"
    monkeypatch.setenv("CALORIE_BUDDY_STORE", str(path))
    return client, path


def _log(client, text, at):
    return client.post("/log", headers=H, json={"text": text, "at": at})


def test_log_requires_token(live):
    client, _ = live
    assert client.post("/log", json={"text": "김밥"}).status_code == 401


def test_log_saves_silently_to_file(live):
    client, path = live
    d = _log(client, "떡볶이 순대", "2027-02-01T12:30").json()
    assert d["status"] == "saved" and d["body"] == ""  # 답장 없이 조용히 기록
    assert path.exists() and len(json.loads(path.read_text(encoding="utf-8"))["meals"]) == 1


def test_log_unknown_menu_returns_one_line_to_show(live):
    client, _ = live
    d = _log(client, "떡볶이 김치", "2027-02-01T12:30").json()
    assert d["needs_check"] == ["김치"] and "김치" in d["body"]


def test_log_rejects_empty_text_and_bad_time(live):
    client, _ = live
    assert client.post("/log", headers=H, json={"text": " , "}).status_code == 422
    assert _log(client, "김밥", "어제 점심").status_code == 422


def test_live_check_notifies_after_three_heavy_days(live):
    client, _ = live
    for day in ("2027-02-01", "2027-02-02", "2027-02-03"):
        _log(client, "치킨 피자 돈까스", f"{day}T19:00")  # 2,460kcal > 기준 2,070kcal
    _log(client, "김밥", "2027-02-04T12:00")
    d = client.post("/check", headers=H, json={"case": "live", "at": "2027-02-04T17:00"}).json()
    assert d["case"] == "live" and d["decision"] == "notify" and d["body"]


def test_live_check_is_silent_after_one_heavy_day(live):
    client, _ = live
    _log(client, "치킨 피자 돈까스", "2027-02-03T19:00")
    d = client.post("/check", headers=H, json={"case": "live", "at": "2027-02-04T17:00"}).json()
    assert d["decision"] == "silent" and d["body"] == ""


def test_live_check_rejects_bad_time(live):
    client, _ = live
    assert client.post("/check", headers=H, json={"case": "live", "at": "nope"}).status_code == 422


def test_frequent_menus_need_token_and_come_from_my_log(client, monkeypatch, tmp_path):
    monkeypatch.setenv("CALORIE_BUDDY_STORE", str(tmp_path / "meals.json"))
    assert client.get("/menus/frequent").status_code == 401
    assert client.get("/menus/frequent", headers=H).json() == {"items": [], "count": 0}
    client.post("/log", json={"text": "김밥 2줄", "at": "2027-02-01T12:30"}, headers=H)
    assert client.get("/menus/frequent", headers=H).json()["items"] == ["김밥 2줄"]
