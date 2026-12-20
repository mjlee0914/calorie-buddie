"""Python이 맡는 확정 규칙.

여기서는 사실만 계산한다: 사진 해시(중복 검사), 칼로리 조회, 날짜별 집계,
문구·하한선 검수. "알림을 보낼지"는 정하지 않는다. 그 판단은 Deep Agents가 한다.
"""

from __future__ import annotations

import csv
import hashlib
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .store import MealStore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


# ---------- 사진 중복 검사 ----------
def photo_hash(photo_path: Path) -> str:
    return hashlib.sha256(Path(photo_path).read_bytes()).hexdigest()[:16]


# ---------- 칼로리 조회 ----------
def load_food_db(path: Path | None = None) -> dict[tuple[str, str], int]:
    path = path or DATA_DIR / "food_db.csv"
    with open(path, encoding="utf-8") as f:
        return {(r["name"], r["portion"]): int(r["kcal"]) for r in csv.DictReader(f)}


def lookup_kcal(db: dict[tuple[str, str], int], name: str, portion: str | None) -> int | None:
    if portion is None:
        return None
    return db.get((name, portion))


def portions_for(db: dict[tuple[str, str], int], name: str) -> list[str]:
    return [p for (n, p) in db if n == name]


# ---------- 날짜별 집계 ----------
def _item_view(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": item["name"],
        "portion": item.get("portion") or "미확인",
        "kcal": item.get("kcal"),
        "status": item.get("status", "confirmed"),
    }


def _day_facts(store: MealStore, d: str, until_time: str | None) -> dict[str, Any]:
    meals = store.meals_on(d, until_time)
    pend = store.pending_on(d, until_time)
    known = [i["kcal"] for m in meals for i in m["items"] if i.get("kcal") is not None]
    unknown = [
        {"meal_id": m["meal_id"], **_item_view(i)}
        for m in meals
        for i in m["items"]
        if i.get("kcal") is None
    ] + [
        {"meal_id": None, "name": i["name"], "portion": "미확인(답변 대기)", "kcal": None, "status": "pending"}
        for p in pend
        for i in p["items"]
    ]
    return {
        "date": d,
        "meal_ids": [m["meal_id"] for m in meals],
        "has_records": bool(meals),
        # 기록이 없는 날은 0kcal이 아니라 None(기록 없음)이다.
        "known_kcal": sum(known) if meals else None,
        "unconfirmed_items": unknown,
    }


def daily_summary(store: MealStore, prefs: dict[str, Any], today: str, now_time: str, lookback_days: int) -> dict[str, Any]:
    """오늘은 now_time까지의 중간 집계, 지난 날은 종료된 날짜의 집계를 따로 돌려준다."""
    target = prefs["target_kcal"]
    threshold = target * (1 + prefs["over_threshold_pct"] / 100)
    t = date.fromisoformat(today)
    closed = []
    for k in range(lookback_days, 0, -1):
        d = (t - timedelta(days=k)).isoformat()
        f = _day_facts(store, d, None)
        f["kind"] = "closed_day"
        f["status"] = "recorded" if f["has_records"] else "no_records(0으로 계산 안 함)"
        f["over_target_pct"] = (
            round((f["known_kcal"] - target) / target * 100) if f["known_kcal"] is not None else None
        )
        f["above_threshold"] = f["known_kcal"] is not None and f["known_kcal"] > threshold
        closed.append(f)
    today_f = _day_facts(store, today, now_time)
    today_f["kind"] = "partial_today"
    today_f["as_of"] = now_time
    today_f["remaining_to_target"] = (
        target - today_f["known_kcal"] if today_f["known_kcal"] is not None else None
    )
    return {
        "target_kcal": target,
        "threshold_kcal": round(threshold),
        "floor_kcal": round(target * prefs["floor_pct"] / 100),
        "closed_days": closed,
        "today_partial": today_f,
        "note": "closed_days는 끝난 날의 최종 집계, today_partial은 점검 시각까지의 중간 집계. known_kcal=null은 기록 없음.",
    }


# ---------- 문구·하한선 검수 ----------
BLAME_WORDS = ["과식", "많이 먹었", "너무 먹", "살찐", "살 쪄", "반성"]
HARD_LIMIT_WORDS = ["먹지 마", "굶", "참아", "금지", "안 돼", "먹으면 안"]
REDUCE_WORDS = ["가볍게", "덜 먹", "줄여"]


def review_copy(text: str) -> list[str]:
    """알림 문구 검수. 문제 목록을 돌려준다(빈 목록이면 통과)."""
    problems = []
    for w in BLAME_WORDS:
        if w in text:
            problems.append(f"탓하는 표현 '{w}' 사용 금지(사용자 선호: 혼내지 마)")
    for w in HARD_LIMIT_WORDS:
        if w in text:
            problems.append(f"강한 제한 표현 '{w}' 사용 금지(가볍게 조정 제안까지만 허용)")
    return problems


def review_floor(summary: dict[str, Any], suggestion: str, menu_options: list[dict[str, Any]]) -> list[str]:
    """하한선 검수: 목표의 floor_pct 아래로 내려가게 하는 제안은 막는다."""
    problems = []
    floor = summary["floor_kcal"]
    today_known = summary["today_partial"]["known_kcal"] or 0
    for o in menu_options:
        if o.get("kcal") is None:
            problems.append(f"메뉴 '{o.get('name')}'의 kcal 근거가 없음")
        elif today_known + o["kcal"] < floor:
            problems.append(
                f"메뉴 '{o['name']}'({o['kcal']}kcal)를 먹어도 오늘 {today_known + o['kcal']}kcal로 하한선 {floor}kcal 아래"
            )
    recorded = [d["known_kcal"] for d in summary["closed_days"] if d["known_kcal"] is not None]
    if recorded and any(w in suggestion for w in REDUCE_WORDS):
        avg = sum(recorded) / len(recorded)
        if avg < floor:
            problems.append(f"최근 기록 평균 {round(avg)}kcal이 하한선 {floor}kcal 아래라 줄이자는 제안 금지")
    return problems
