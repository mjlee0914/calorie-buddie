"""텍스트 식사 기록 (확정 규칙, 모델 호출 없음).

'떡볶이 김치 만두'처럼 메뉴 이름을 띄어쓰기나 쉼표로 나열하면 메뉴별로 나눠 DB kcal을 붙인다.
아이폰 단축어(Siri '먹은 거' 등)가 POST /log 로 보내는 문장을 처리한다.

- 두 단어 메뉴('닭가슴살 샐러드')는 긴 이름부터 맞춘다. 괄호 메모는 무시하고, 메뉴 뒤의 '~맛'은 그 메뉴의 맛으로 붙인다.
- 메뉴 뒤의 양 표현을 읽는다: DB의 양 그대로('반 인분'), 숫자+단위('김밥 2줄', '치킨 한 마리' → 같은 단위로 비례),
  숫자만('떡볶이 2', '떡볶이 반' → 기본 양의 배수). DB에 인분이 없는 메뉴의 'N인분'은 기본 1회분('공깃밥 1인분' → 1공기).
  DB에 없는 단위('김밥 2개')는 추측하지 않고 kcal 미확인.
- 양 표현이 없으면 1인분 기준: DB에 '1인분'이 있으면 그것, 양이 하나뿐이면 그것, 아니면 미확인.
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


# 숫자: 아라비아 숫자와 한·두·세·네·다섯, 반(0.5)
_NUM_WORDS = {"한": 1, "하나": 1, "두": 2, "둘": 2, "세": 3, "셋": 3, "네": 4, "넷": 4, "다섯": 5, "반": 0.5}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"
_AMOUNT = re.compile(rf"^{_NUM}(\D.*)?$")
MAX_AMOUNT_WORDS = 2
# 양 단위. 이 단위일 때만 양 표현으로 본다('반찬', '두부', '세트'를 '반/두/세 + 단위'로 읽지 않게).
UNITS = {"인분", "줄", "개", "봉지", "그릇", "접시", "조각", "공기", "잔", "마리", "캔", "병", "컵", "장", "판", "팩", "알"}
_NOTE = re.compile(r"\([^)]*\)")  # 괄호 메모('(점심/저녁 나눠서)')는 메뉴·양을 읽을 때 무시한다(원문은 그대로 저장)


def _num(s: str) -> float:
    return _NUM_WORDS[s] if s in _NUM_WORDS else float(s)


def _split_amount(phrase: str) -> tuple[float, str] | None:
    """'2줄' -> (2, '줄'), '반인분' -> (0.5, '인분'), '두' -> (2, ''). 숫자로 시작하지 않으면 None."""
    m = _AMOUNT.match(phrase)
    if not m:
        return None
    unit = m.group(2) or ""
    if unit and unit not in UNITS:
        return None
    return _num(m.group(1)), unit


def _fmt(n: float) -> str:
    return "반" if n == 0.5 else (str(int(n)) if n == int(n) else str(n))


def _unit_of(portion: str) -> tuple[float, str]:
    """DB 양의 기준 수량과 단위: '2조각' -> (2, '조각'), '반 마리' -> (0.5, '마리'), '한 봉지(냉동)' -> (1, '봉지')."""
    s = re.sub(r"\(.*?\)", "", portion).replace(" ", "")
    m = _AMOUNT.match(s)
    return (_num(m.group(1)), m.group(2) or "") if m else (1, s)


def parse_amount(db: dict[tuple[str, str], int], name: str, words: list[str]) -> dict[str, Any] | None:
    """메뉴 뒤의 단어들이 양 표현이면 {portion, kcal, base_portion, quantity}를, 아니면 None."""
    phrase = "".join(words)
    portions = rules.portions_for(db, name)
    for p in portions:  # 1) DB의 양 그대로 ('반 인분', '한 봉지(냉동)')
        if p.replace(" ", "") == phrase:
            return {"portion": p, "kcal": db[(name, p)], "base_portion": p, "quantity": 1}
    said = _split_amount(phrase)
    if said is None:
        return None
    n, unit = said
    if n <= 0:
        return None
    if unit == "":  # 3) 숫자만: 기본 양의 단위로 읽는다 ('떡볶이 2' -> 2인분, '떡볶이 반' -> 반 인분)
        base = default_portion(db, name)
        # 기본 양이 '1단위'가 아니면('치킨 반 마리', '피자 2조각') 숫자만으로는 뜻이 갈려서 추측하지 않는다
        if base is None or _unit_of(base)[0] != 1:
            return {"portion": " ".join(words), "kcal": None, "base_portion": None, "quantity": n}
        unit = _unit_of(base)[1]
    # 2) 숫자+단위: 같은 단위의 DB 양을 찾아 비례로 계산 (기준 수량 1인 양을 먼저)
    bases = []
    for p in portions:
        b, u = _unit_of(p)
        if u == unit:
            bases.append((b != 1, p, b))
    if not bases and unit == "인분":  # '공깃밥 1인분': DB에 인분이 없으면 기본 1회분(1공기, 1줄)으로 읽는다
        base = default_portion(db, name)
        if base is not None and _unit_of(base)[0] == 1:
            unit = _unit_of(base)[1]
            bases = [(False, base, 1)]
    if not bases:  # 이 메뉴에 없는 단위: 말한 양은 남기고 kcal은 미확인
        return {"portion": " ".join(words), "kcal": None, "base_portion": None, "quantity": n}
    _, p, b = min(bases)
    label = f"반 {unit}" if n == 0.5 else f"{_fmt(n)}{unit}"
    return {"portion": label, "kcal": round(db[(name, p)] * n / b), "base_portion": p, "quantity": n / b}


def parse_items(db: dict[tuple[str, str], int], text: str) -> list[dict[str, Any]]:
    names = {n for (n, _) in db}
    tokens = [t for t in _SPLIT.split(_NOTE.sub(" ", text).strip()) if t]
    items: list[dict[str, Any]] = []
    i = 0
    while i < len(tokens):
        # 긴 메뉴 이름부터 맞춰 본다. 끝까지 안 맞으면 한 단어를 그대로 메뉴로 본다.
        for k in range(min(MAX_MENU_WORDS, len(tokens) - i), 0, -1):
            name = " ".join(tokens[i : i + k])
            if name in names or k == 1:
                break
        known = name in names
        i += k
        # 메뉴 뒤의 양 표현(최대 두 단어, 긴 것부터)
        amount = None
        for k in range(min(MAX_AMOUNT_WORDS, len(tokens) - i), 0, -1):
            amount = parse_amount(db, name, tokens[i : i + k]) if known else None
            if amount is None and not known and _split_amount("".join(tokens[i : i + k])):
                amount = {"portion": " ".join(tokens[i : i + k]), "kcal": None, "base_portion": None, "quantity": None}
            if amount is not None:
                i += k
                break
        flavor = None
        if i < len(tokens) and len(tokens[i]) > 1 and tokens[i].endswith("맛"):  # '포카칩 황치즈맛': 앞 메뉴의 맛
            flavor = tokens[i]
            i += 1
        if amount is not None:
            item = {"name": name, "portion": amount["portion"], "kcal": amount["kcal"]}
            if amount["base_portion"] and amount["quantity"] != 1:
                item.update(base_portion=amount["base_portion"], quantity=amount["quantity"])
        else:
            portion = default_portion(db, name) if known else None
            item = {"name": name, "portion": portion, "kcal": rules.lookup_kcal(db, name, portion)}
        if flavor:
            item["flavor"] = flavor
        if item["kcal"] is not None:
            item["status"] = "confirmed"
        else:
            item["status"] = "unconfirmed" if known else "unknown_menu"
        items.append(item)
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


def frequent_items(store: MealStore, limit: int = 15) -> list[str]:
    """자주 먹은 '메뉴 양 [맛]'을 많이 먹은 순(같으면 최근 순)으로. 단축어 '목록에서 선택'에 띄우고,
    고른 항목을 그대로 /log 에 보내면 parse_items가 같은 메뉴·양으로 다시 읽는다. kcal을 모르는 항목은 뺀다."""
    stats: dict[str, list] = {}  # label -> [횟수, 마지막으로 먹은 시각]
    for m in store.meals:
        when = f"{m['date']} {m['time']}"
        for i in m["items"]:
            if i.get("kcal") is None or not i.get("portion") or "×" in i["portion"]:
                continue
            label = " ".join(x for x in (i["name"], i["portion"], i.get("flavor")) if x)
            s = stats.setdefault(label, [0, ""])
            s[0] += 1
            s[1] = max(s[1], when)
    # 정렬은 안정적(stable)이라 뒤 기준부터 정렬하면 앞 기준이 우선한다: 횟수 > 최근 > 이름
    ranked = sorted(stats.items(), key=lambda kv: kv[0])
    ranked.sort(key=lambda kv: kv[1][1], reverse=True)
    ranked.sort(key=lambda kv: kv[1][0], reverse=True)
    return [label for label, _ in ranked[:limit]]

