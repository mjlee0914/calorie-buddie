"""아이폰 단축어용 점검 서버 (FastAPI): python -m calorie_buddy.server

단축어 자동화가 점검 시각에 POST /check 를 부르면, 예제 시나리오를 가상 재생해 하루 점검을 돌리고
알림에 쓸 title/body를 돌려준다. 에이전트가 침묵을 고르면 body가 빈 문자열이라 단축어는 아무것도 띄우지 않는다.
앱을 새로 깔지 않고 아이폰 기본 단축어의 '알림 보기'로 카드를 받는다.

- 아직 건강 앱의 실제 섭취량은 읽지 않는다(가상 이벤트 재생).
- 같은 와이파이의 다른 기기에서도 접속할 수 있으므로 X-CalorieBuddy-Token 헤더가 맞아야 점검을 돌린다.
"""

from __future__ import annotations

import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from . import notify
from .replay import DATA_DIR, run_scenario

S = DATA_DIR / "scenarios"
P = DATA_DIR / "prefs"

# 하루 점검이 들어 있는 예제 케이스만 연다. 같은 기록에 선호만 바꾸면 알림/침묵이 갈린다.
CHECK_CASES = {
    "1_review_card": (S / "pattern_week.json", P / "when_needed.json"),
    "2_pref_weekly_silent": (S / "pattern_week.json", P / "weekly_only.json"),
    "3_one_off_silent": (S / "one_off_day.json", P / "when_needed.json"),
}
DEFAULT_CASE = "1_review_card"


class CheckRequest(BaseModel):
    case: str = DEFAULT_CASE


app = FastAPI(title="Calorie Buddie check server")


def _require_token(token: str | None) -> None:
    expected = os.environ.get("CALORIE_BUDDY_SERVER_TOKEN", "")
    if not expected:
        raise HTTPException(503, "서버 토큰(CALORIE_BUDDY_SERVER_TOKEN)이 설정되지 않아 점검을 돌리지 않음")
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(401, "X-CalorieBuddy-Token이 맞지 않음")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/check")
def check(req: CheckRequest | None = None, x_caloriebuddy_token: str | None = Header(default=None)) -> dict:
    _require_token(x_caloriebuddy_token)
    req = req or CheckRequest()
    if req.case not in CHECK_CASES:
        raise HTTPException(404, f"모르는 case: {req.case}. 가능: {list(CHECK_CASES)}")
    scenario, prefs = CHECK_CASES[req.case]
    records, _ = run_scenario(scenario, prefs, case=f"shortcut:{req.case}")
    result = next(r for r in records if r["input"]["type"] == "daily_check")
    notify_now = result["decision"] == "notify" and result["card"] is not None
    title, body = notify.format_card(result["card"]) if notify_now else ("", "")
    return {
        "case": req.case,
        "decision": result["decision"],
        "notify": notify_now,
        "title": title,
        "body": body,
        "reason": result["reason"],
        "model": result["model"],
    }


def main() -> None:
    import uvicorn

    host = os.environ.get("CALORIE_BUDDY_HOST", "0.0.0.0")  # 폰에서 접속하려면 같은 와이파이에 열어야 함
    port = int(os.environ.get("CALORIE_BUDDY_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
