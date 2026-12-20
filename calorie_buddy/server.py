"""아이폰 단축어용 서버 (FastAPI): python -m calorie_buddy.server

- POST /log   : 단축어(Siri '먹은 거' 등)가 보낸 문장을 메뉴로 나눠 내 기록 파일에 조용히 저장한다.
                DB에 없거나 양을 모르는 메뉴가 있을 때만 body에 한 줄을 넣는다(단축어가 알림으로 띄움).
- GET /menus/frequent : 내 기록에서 자주 먹은 '메뉴 양' 목록. 단축어가 목록에서 고른 항목을 /log 로 보낸다.
- POST /check : 점검 시각에 단축어 자동화가 부른다. 에이전트가 알림을 고르면 title/body를, 침묵이면 빈 body를
                돌려준다. case="live"는 내 기록 파일로, 나머지 case는 예제 시나리오를 가상 재생해서 점검한다.

같은 와이파이의 다른 기기에서도 접속할 수 있으므로 X-CalorieBuddy-Token 헤더가 맞아야 동작한다.
아직 건강 앱 섭취량과 사진은 받지 않는다(텍스트 기록만).
"""

from __future__ import annotations

import os
import secrets
import threading
from datetime import datetime
from pathlib import Path

import langsmith as ls
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from . import notify, rules, textlog
from .agent import run_daily_check
from .replay import DATA_DIR, load_json, run_scenario
from .store import MealStore
from .tools import CheckContext

S = DATA_DIR / "scenarios"
P = DATA_DIR / "prefs"
ROOT = DATA_DIR.parent

# 하루 점검이 들어 있는 예제 케이스. 같은 기록에 선호만 바꾸면 알림/침묵이 갈린다.
CHECK_CASES = {
    "1_review_card": (S / "pattern_week.json", P / "when_needed.json"),
    "2_pref_weekly_silent": (S / "pattern_week.json", P / "weekly_only.json"),
    "3_one_off_silent": (S / "one_off_day.json", P / "when_needed.json"),
}
LIVE_CASE = "live"
DEFAULT_CASE = "1_review_card"

# 파일 기록을 읽고-고치고-쓰는 동안 다른 요청이 끼어들지 않게 한다.
_store_lock = threading.Lock()


class CheckRequest(BaseModel):
    case: str = DEFAULT_CASE
    at: str | None = None  # live에서만: 점검 시각(ISO). 없으면 지금


class LogRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    at: str | None = None  # 먹은 시각(ISO). 없으면 지금


app = FastAPI(title="Calorie Buddie server")


def _require_token(token: str | None) -> None:
    expected = os.environ.get("CALORIE_BUDDY_SERVER_TOKEN", "")
    if not expected:
        raise HTTPException(503, "서버 토큰(CALORIE_BUDDY_SERVER_TOKEN)이 설정되지 않아 동작하지 않음")
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(401, "X-CalorieBuddy-Token이 맞지 않음")


def _store_path() -> Path:
    return Path(os.environ.get("CALORIE_BUDDY_STORE") or ROOT / "live" / "meals.json")


def _prefs_path() -> Path:
    return Path(os.environ.get("CALORIE_BUDDY_PREFS") or P / "when_needed.json")


def _date_time(at: str | None) -> tuple[str, str]:
    try:
        t = datetime.fromisoformat(at) if at else datetime.now()
    except ValueError:
        raise HTTPException(422, f"at은 ISO 시각이어야 함(예: 2027-02-04T17:00), 받은 값: {at!r}")
    return t.date().isoformat(), t.strftime("%H:%M")


def _respond(case: str, decision: str, card: dict | None, reason: str, model: str, label: str) -> dict:
    notify_now = decision == "notify" and card is not None
    title, body = notify.format_card(card, label) if notify_now else ("", "")
    return {"case": case, "decision": decision, "notify": notify_now, "title": title, "body": body,
            "reason": reason, "model": model}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/log")
def log(req: LogRequest, x_caloriebuddy_token: str | None = Header(default=None)) -> dict:
    _require_token(x_caloriebuddy_token)
    d, t = _date_time(req.at)
    with ls.trace("log:text", "tool", inputs={"text": req.text, "date": d, "time": t}, tags=["calorie-buddy", "live"]) as run:
        with _store_lock:
            store = MealStore.load(_store_path())
            r = textlog.log_text(store, rules.load_food_db(), req.text, d, t)
        run.end(outputs=r)
    if r["status"] == "empty":
        raise HTTPException(422, "기록할 메뉴를 찾지 못함")
    body = ""
    if r["needs_check"]:
        body = f"{', '.join(r['needs_check'])}: kcal을 몰라서 미확인으로 기록했어. 메뉴 이름이나 양을 확인해줘"
    return {**r, "body": body}


@app.get("/menus/frequent")
def menus_frequent(limit: int = 15, x_caloriebuddy_token: str | None = Header(default=None)) -> dict:
    _require_token(x_caloriebuddy_token)
    with _store_lock:
        store = MealStore.load(_store_path())
    items = textlog.frequent_items(store, max(1, min(limit, 50)))
    return {"items": items, "count": len(items)}


@app.post("/check")
def check(req: CheckRequest | None = None, x_caloriebuddy_token: str | None = Header(default=None)) -> dict:
    _require_token(x_caloriebuddy_token)
    req = req or CheckRequest()
    if req.case == LIVE_CASE:
        return _check_live(req.at)
    if req.case not in CHECK_CASES:
        raise HTTPException(404, f"모르는 case: {req.case}. 가능: {[LIVE_CASE, *CHECK_CASES]}")
    scenario, prefs = CHECK_CASES[req.case]
    records, _ = run_scenario(scenario, prefs, case=f"shortcut:{req.case}")
    r = next(x for x in records if x["input"]["type"] == "daily_check")
    return _respond(req.case, r["decision"], r["card"], r["reason"], r["model"], label="가상 이벤트 재생")


def _check_live(at: str | None) -> dict:
    """내 기록 파일과 지금(또는 at) 시각으로 하루 점검을 돌린다."""
    d, t = _date_time(at)
    with _store_lock:
        store = MealStore.load(_store_path())
    prefs = load_json(_prefs_path())
    ctx = CheckContext(store=store, prefs=prefs, food_db=rules.load_food_db(), today=d, now_time=t)
    with ls.trace("case:live", "chain", inputs={"date": d, "time": t, "prefs": prefs["label"]},
                  tags=["calorie-buddy", "live"], metadata={"case": LIVE_CASE, "prefs": prefs["label"]}) as run:
        out = run_daily_check(ctx)
        run.end(outputs={"decision": out["decision"], "reason": out["reason"], "card": out["card"]})
    return _respond(LIVE_CASE, out["decision"], out["card"], out["reason"], out["model"], label="")


def main() -> None:
    import uvicorn

    host = os.environ.get("CALORIE_BUDDY_HOST", "0.0.0.0")  # 폰에서 접속하려면 같은 와이파이에 열어야 함
    port = int(os.environ.get("CALORIE_BUDDY_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
