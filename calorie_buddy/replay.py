"""가상 이벤트 재생.

실제 스케줄러나 아이폰 단축어 연결 없이, 시나리오 파일의 이벤트를 가상 시각 순서로 넣는다.
사용자 선호의 check_time(기본 17:00)이 되면 하루 점검 이벤트를 자동으로 끼워 넣는다.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import langsmith as ls

from . import photo, rules
from .agent import run_daily_check
from .store import MealStore
from .tools import CheckContext

DATA_DIR = rules.DATA_DIR
PHOTO_DIR = DATA_DIR / "photos"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def seed_store(store: MealStore, db, seed_meals: list[dict[str, Any]]) -> None:
    for m in seed_meals:
        items = []
        for i in m["items"]:
            kcal = rules.lookup_kcal(db, i["name"], i.get("portion"))
            items.append({**i, "kcal": kcal, "status": "confirmed" if kcal is not None else "unconfirmed"})
        store.add_meal({**m, "source": m.get("source", "text"), "items": items})


def _timeline(scenario: dict[str, Any], prefs: dict[str, Any]) -> list[dict[str, Any]]:
    events = [dict(e) for e in scenario["events"]]
    start = datetime.fromisoformat(events[0]["at"]).date() if events else date.fromisoformat(scenario["end"][:10])
    end = datetime.fromisoformat(scenario["end"])
    d = start
    while d <= end.date():
        at = f"{d.isoformat()}T{prefs['check_time']}"
        if datetime.fromisoformat(at) <= end:
            events.append({"at": at, "type": "daily_check"})
        d += timedelta(days=1)
    return sorted(events, key=lambda e: (e["at"], e["type"] == "daily_check"))


def run_scenario(
    scenario_path: Path,
    prefs_path: Path,
    model=None,
    inject_bad_draft: bool = False,
    case: str = "",
) -> tuple[list[dict[str, Any]], MealStore]:
    scenario = load_json(scenario_path)
    prefs = load_json(prefs_path)
    db = rules.load_food_db()
    store = MealStore()
    seed_store(store, db, scenario.get("seed_meals", []))
    records = []
    case_name = case or scenario["name"]
    # LangSmith: 케이스 하나 = trace 하나. 사진·답변(Python 규칙)도 이벤트 span으로 남기고,
    # 하루 점검의 Deep Agents 실행은 그 아래에 자동으로 붙는다. 추적이 꺼져 있으면 아무것도 보내지 않는다.
    with ls.trace(
        f"case:{case_name}",
        "chain",
        inputs={"case": case_name, "scenario": scenario["name"], "prefs": prefs["label"]},
        tags=["calorie-buddy", "virtual-replay"],
        metadata={"case": case_name, "prefs": prefs["label"], "mode": "가상 이벤트 재생",
                  "inject_bad_draft": inject_bad_draft},
    ) as case_run:
        for ev in _timeline(scenario, prefs):
            d, t = ev["at"][:10], ev["at"][11:16]
            base = {
                "case": case_name,
                "mode": "가상 이벤트 재생",
                "virtual_time": ev["at"],
                "prefs": prefs["label"],
                "input": {k: v for k, v in ev.items() if k != "at"},
            }
            run_type = "chain" if ev["type"] == "daily_check" else "tool"
            with ls.trace(f"event:{ev['type']}", run_type, inputs={"virtual_time": ev["at"], **base["input"]}) as ev_run:
                if ev["type"] == "photo":
                    r = photo.handle_photo(store, db, {**ev, "date": d, "time": t}, PHOTO_DIR)
                    rec = {**base, "decision": r["status"], "reason": r.get("reason") or r.get("question") or "", "result": r,
                           "meal_count_after": len(store.meals)}
                elif ev["type"] == "answer":
                    r = photo.handle_answer(store, db, ev, PHOTO_DIR)
                    rec = {**base, "decision": r["status"], "reason": r.get("reason", ""), "result": r,
                           "meal_count_after": len(store.meals)}
                elif ev["type"] == "daily_check":
                    ctx = CheckContext(store=store, prefs=prefs, food_db=db, today=d, now_time=t,
                                       inject_bad_draft=inject_bad_draft)
                    out = run_daily_check(ctx, model=model)
                    rec = {
                        **base,
                        "model": out["model"],
                        "references": [{"tool": x["tool"], "output": x["output"]} for x in out["tool_log"] if x["tool"] != "submit_decision"],
                        "tool_calls": out["tool_calls"],
                        "rejected_drafts": out["rejected_drafts"],
                        "decision": out["decision"],
                        "reason": out["reason"],
                        "card": out["card"],
                    }
                else:
                    continue
                ev_run.end(outputs={k: rec[k] for k in ("decision", "reason", "card", "rejected_drafts", "meal_count_after") if k in rec})
            records.append(rec)
        case_run.end(outputs={"decisions": [{"virtual_time": r["virtual_time"], "type": r["input"]["type"],
                                             "decision": r["decision"]} for r in records]})
    return records, store
