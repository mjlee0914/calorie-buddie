"""텍스트 식사 기록 (확정 규칙, 모델 호출 없음).

'떡볶이 김치 만두'처럼 메뉴 이름을 띄어쓰기나 쉼표로 나열하면 메뉴별로 나눠 DB kcal을 붙인다.
아이폰 단축어(Siri '먹은 거' 등)가 POST /log 로 보내는 문장을 처리한다.

- 두 단어 메뉴('닭가슴살 샐러드')는 긴 이름부터 맞춘다.
- 양은 1인분 기준: DB에 '1인분'이 있으면 그것, 양이 하나뿐이면 그것, 아니면 미확인.
- DB에 없는 메뉴는 kcal 미확인(None)으로 저장한다. 0kcal로 계산하지 않고 확인할 항목으로 돌려준다.
- 같은 문장을 같은 분(minute)에 다시 보내면(Siri 중복 실행 등) 기록이 늘지 않는다.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from . import rules
from .store import MealStore

_SPLIT = re.compile(r"[,\s]+")
MAX_MENU_WORDS = 3


def default_portion(db: dict[tuple[str, str], int], name: str) -> str | None:
    portions = rules.portions_for(db, name)
    if "1인분" in portions:
        return "1인분"
    if len(portions) == 1:
        return portions[0]
    return None


def parse_items(db: dict[tuple[str, str], int], text: str) -> list[dict[str, Any]]:
    tokens = [t for t in _SPLIT.split(text.strip()) if t]
    names = {n for (n, _) in db}
    items: list[dict[str, Any]] = []
    i = 0
    while i < len(tokens):
        # 긴 메뉴 이름부터 맞춰 본다. 끝까지 안 맞으면 한 단어를 그대로 메뉴로 본다.
        for k in range(min(MAX_MENU_WORDS, len(tokens) - i), 0, -1):
            name = " ".join(tokens[i : i + k])
            if name in names or k == 1:
                break
        known = name in names
        portion = default_portion(db, name) if known else None
        kcal = rules.lookup_kcal(db, name, portion)
        if kcal is not None:
            status = "confirmed"
        else:
            status = "unconfirmed" if known else "unknown_menu"
        items.append({"name": name, "portion": portion, "kcal": kcal, "status": status})
        i += k
    return items


def log_text(store: MealStore, db: dict[tuple[str, str], int], text: str, date: str, time: str) -> dict[str, Any]:
    items = parse_items(db, text)
    if not items:
        return {"status": "empty", "saved": False, "items": [], "needs_check": []}
    digest = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:8]
    meal = {
        "meal_id": f"text-{date}-{time.replace(':', '')}-{digest}",
        "date": date,
        "time": time,
        "source": "text",
        "text": text.strip(),
        "items": items,
    }
    saved = store.add_meal(meal)
    return {
        "status": "saved" if saved else "duplicate",
        "saved": saved,
        "meal_id": meal["meal_id"],
        "date": date,
        "time": time,
        "items": items,
        "needs_check": [i["name"] for i in items if i["kcal"] is None],
    }
