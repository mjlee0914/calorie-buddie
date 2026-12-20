"""사진 입력·저장 흐름 (확정 규칙, 모델 호출 없음).

- 사진 인식 결과(vision)는 재생 모드에서는 시나리오 파일에 적힌 값을 쓴다.
  실제 비전 모델 연결은 아직 없다(README의 '알려진 한계' 참고).
- 양을 모르는 항목이 있으면 한 번만 질문하고, 답변 전에는 확정 저장하지 않는다.
- 같은 사진(같은 해시)은 다시 와도 기록이 늘지 않는다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import rules
from .store import MealStore


def _items_with_kcal(db, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for i in items:
        kcal = rules.lookup_kcal(db, i["name"], i.get("portion"))
        out.append(
            {
                "name": i["name"],
                "portion": i.get("portion"),
                "kcal": kcal,
                "status": "confirmed" if kcal is not None else "unconfirmed",
            }
        )
    return out


def handle_photo(store: MealStore, db, event: dict[str, Any], photo_dir: Path) -> dict[str, Any]:
    h = rules.photo_hash(photo_dir / event["photo"])
    if store.has_photo(h):
        return {"status": "duplicate", "saved": False, "photo_hash": h, "reason": "이미 저장된 사진이라 기록을 늘리지 않음"}
    if h in store.pending:
        return {"status": "already_asked", "saved": False, "photo_hash": h, "reason": "이미 질문한 사진이라 다시 묻지 않고 답변을 기다림"}

    recognized = event["vision"]
    unclear = [i for i in recognized if i.get("portion") is None]
    if unclear:
        item = unclear[0]
        options = rules.portions_for(db, item["name"])
        question = f"{item['name']} 양이 어느 정도였어? " + " / ".join(options)
        store.add_pending(
            h,
            {
                "photo_hash": h,
                "date": event["date"],
                "time": event["time"],
                "items": recognized,
                "question_item": item["name"],
                "options": options,
                "question": question,
            },
        )
        return {"status": "question", "saved": False, "photo_hash": h, "question": question, "options": options}

    meal = {
        "meal_id": f"photo-{h}",
        "date": event["date"],
        "time": event["time"],
        "source": "photo",
        "photo_hash": h,
        "items": _items_with_kcal(db, recognized),
    }
    saved = store.add_meal(meal)
    return {"status": "saved" if saved else "duplicate", "saved": saved, "photo_hash": h, "meal_id": meal["meal_id"]}


def handle_answer(store: MealStore, db, event: dict[str, Any], photo_dir: Path) -> dict[str, Any]:
    h = rules.photo_hash(photo_dir / event["photo"])
    entry = store.pending.get(h)
    if entry is None:
        return {"status": "no_pending", "saved": False, "photo_hash": h, "reason": "답변을 기다리는 질문이 없음"}
    if event["portion"] not in entry["options"]:
        return {"status": "invalid_answer", "saved": False, "photo_hash": h, "options": entry["options"]}
    store.pop_pending(h)
    items = [
        {**i, "portion": event["portion"]} if i["name"] == entry["question_item"] and i.get("portion") is None else i
        for i in entry["items"]
    ]
    meal = {
        "meal_id": f"photo-{h}",
        "date": entry["date"],
        "time": entry["time"],
        "source": "photo",
        "photo_hash": h,
        "items": _items_with_kcal(db, items),
    }
    saved = store.add_meal(meal)
    return {"status": "saved" if saved else "duplicate", "saved": saved, "photo_hash": h, "meal_id": meal["meal_id"]}
