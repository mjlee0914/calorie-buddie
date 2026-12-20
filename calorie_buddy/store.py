"""식사 기록 저장소.

확정된 끼니(meals)와 답변을 기다리는 사진(pending)을 분리해서 보관한다.
답변 전의 사진은 meals에 들어가지 않으므로 확정 저장되지 않는다.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class MealStore:
    meals: list[dict[str, Any]] = field(default_factory=list)
    pending: dict[str, dict[str, Any]] = field(default_factory=dict)
    path: Path | None = None

    @classmethod
    def load(cls, path: Path) -> "MealStore":
        """파일에 저장된 기록을 불러온다. 파일이 없으면 빈 저장소(이후 저장은 이 파일로)."""
        path = Path(path)
        if not path.exists():
            return cls(path=path)
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(meals=data.get("meals", []), pending=data.get("pending", {}), path=path)

    # ---- 확정 기록 ----
    def has_meal_id(self, meal_id: str) -> bool:
        return any(m["meal_id"] == meal_id for m in self.meals)

    def has_photo(self, photo_hash: str) -> bool:
        return any(m.get("photo_hash") == photo_hash for m in self.meals)

    def add_meal(self, meal: dict[str, Any]) -> bool:
        """같은 meal_id나 같은 사진이 이미 있으면 저장하지 않고 False를 돌려준다."""
        if self.has_meal_id(meal["meal_id"]):
            return False
        if meal.get("photo_hash") and self.has_photo(meal["photo_hash"]):
            return False
        self.meals.append(meal)
        self._persist()
        return True

    def meals_on(self, date: str, until_time: str | None = None) -> list[dict[str, Any]]:
        out = [m for m in self.meals if m["date"] == date]
        if until_time is not None:
            out = [m for m in out if m["time"] <= until_time]
        return sorted(out, key=lambda m: m["time"])

    def get(self, meal_id: str) -> dict[str, Any] | None:
        return next((m for m in self.meals if m["meal_id"] == meal_id), None)

    # ---- 답변 대기 ----
    def add_pending(self, photo_hash: str, entry: dict[str, Any]) -> None:
        self.pending[photo_hash] = entry
        self._persist()

    def pop_pending(self, photo_hash: str) -> dict[str, Any] | None:
        entry = self.pending.pop(photo_hash, None)
        self._persist()
        return entry

    def pending_on(self, date: str, until_time: str | None = None) -> list[dict[str, Any]]:
        out = [p for p in self.pending.values() if p["date"] == date]
        if until_time is not None:
            out = [p for p in out if p["time"] <= until_time]
        return out

    def _persist(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps({"meals": self.meals, "pending": self.pending}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
