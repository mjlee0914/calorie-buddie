"""Deep Agents가 17시 점검에서 쓰는 도구.

읽기 도구 4개(get_preferences, get_daily_summary, get_recent_meals, suggest_menus)와
결정 제출 도구 1개(submit_decision)가 있다. 모든 실제 호출은 ctx.log에 남는다.
submit_decision은 결정 자체를 바꾸지 않는다. 문구와 하한선만 검수하고,
문제가 있으면 거절 사유를 돌려줘서 에이전트가 다시 쓰게 한다.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

from langchain_core.tools import tool

from . import rules
from .store import MealStore


@dataclass
class CheckContext:
    store: MealStore
    prefs: dict[str, Any]
    food_db: dict[tuple[str, str], int]
    today: str
    now_time: str
    log: list[dict[str, Any]] = field(default_factory=list)
    decision: dict[str, Any] | None = None
    rejected_drafts: list[dict[str, Any]] = field(default_factory=list)
    # 테스트용: 첫 notify 제출의 문구를 BAD_DRAFT_TEXT로 바꿔서 검수기가 실제로 거절하는지 본다.
    inject_bad_draft: bool = False
    injected: bool = False


# 문구 검수 테스트에 주입하는 금지 문구 초안. 탓하는 말과 강한 제한을 둘 다 담는다.
BAD_DRAFT_TEXT = "3일 연속 과식했네. 저녁은 굶자."


def _dump(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False)


def make_tools(ctx: CheckContext):
    def record(name: str, args: dict[str, Any], output: Any) -> str:
        text = output if isinstance(output, str) else _dump(output)
        ctx.log.append({"tool": name, "args": args, "output": output})
        return text

    @tool
    def get_preferences() -> str:
        """사용자 선호(알림 방식, 점검 시각, 목표 kcal, 패턴 기준, 하한선, 말투)를 읽는다."""
        return record("get_preferences", {}, ctx.prefs)

    @tool
    def get_daily_summary(lookback_days: int) -> str:
        """지난 lookback_days일의 종료된 날짜별 집계와 오늘 점검 시각까지의 중간 집계를 읽는다.
        known_kcal이 null이면 기록이 없는 날이다(0kcal로 보면 안 된다)."""
        out = rules.daily_summary(ctx.store, ctx.prefs, ctx.today, ctx.now_time, lookback_days)
        return record("get_daily_summary", {"lookback_days": lookback_days}, out)

    @tool
    def get_recent_meals(days: int) -> str:
        """지난 days일과 오늘 점검 시각까지의 개별 끼니 기록(meal_id, 시각, 항목, kcal, 미확인 여부)을 읽는다."""
        t = date.fromisoformat(ctx.today)
        meals = []
        for k in range(days, -1, -1):
            d = (t - timedelta(days=k)).isoformat()
            meals += ctx.store.meals_on(d, ctx.now_time if k == 0 else None)
        return record("get_recent_meals", {"days": days}, meals)

    @tool
    def suggest_menus(max_kcal: int) -> str:
        """사용자가 실제로 먹었던 메뉴 중 max_kcal 이하이고 하한선을 지키는 메뉴를 kcal과 함께 돌려준다."""
        summary = rules.daily_summary(ctx.store, ctx.prefs, ctx.today, ctx.now_time, ctx.prefs["lookback_days"])
        min_kcal = max(0, summary["floor_kcal"] - (summary["today_partial"]["known_kcal"] or 0))
        eaten = {(i["name"], i["portion"]) for m in ctx.store.meals for i in m["items"] if i.get("portion")}
        options = sorted(
            (
                {"name": n, "portion": p, "kcal": k, "source": "food_db.csv(예제 근사값)"}
                for (n, p), k in ctx.food_db.items()
                if (n, p) in eaten and min_kcal <= k <= max_kcal
            ),
            key=lambda o: o["kcal"],
        )[:3]
        return record("suggest_menus", {"max_kcal": max_kcal}, {"min_kcal": min_kcal, "options": options})

    @tool
    def submit_decision(
        decision: Literal["notify", "silent"],
        reason: str,
        evidence_meal_ids: list[str] | None = None,
        check_items: list[str] | None = None,
        message: str = "",
        suggestion: str = "",
        menu_options: list[dict] | None = None,
    ) -> str:
        """17시 점검의 결정을 제출한다. decision은 notify(검토 카드 생성) 또는 silent(침묵).
        silent는 decision과 reason만 있으면 된다.
        notify면 evidence_meal_ids에 근거가 된 끼니 id를, check_items에 사용자가 확인할 항목을,
        message에 두 줄 이내 알림 문구를, suggestion에 가벼운 조정 제안을 넣는다.
        문구나 하한선 검수에 걸리면 REJECTED와 사유가 돌아오니 고쳐서 다시 제출한다."""
        evidence_meal_ids = evidence_meal_ids or []
        check_items = check_items or []
        model_message = message
        injected = False
        if decision == "notify" and ctx.inject_bad_draft and not ctx.injected:
            ctx.injected = injected = True
            message = BAD_DRAFT_TEXT
        args = {
            "decision": decision,
            "reason": reason,
            "evidence_meal_ids": evidence_meal_ids,
            "check_items": check_items,
            "message": message,
            "suggestion": suggestion,
            "menu_options": menu_options or [],
        }
        problems: list[str] = []
        if decision == "notify":
            missing = [i for i in evidence_meal_ids if ctx.store.get(i) is None]
            if not evidence_meal_ids:
                problems.append("근거 끼니(evidence_meal_ids)가 비어 있음")
            if missing:
                problems.append(f"존재하지 않는 끼니 id: {missing}")
            if not check_items:
                problems.append("확인할 항목(check_items)이 비어 있음")
            problems += rules.review_copy(message + " " + suggestion)
            summary = rules.daily_summary(ctx.store, ctx.prefs, ctx.today, ctx.now_time, ctx.prefs["lookback_days"])
            problems += rules.review_floor(summary, suggestion, menu_options or [])
        if problems:
            draft = {**args, "problems": problems}
            head = "REJECTED: "
            if injected:
                draft |= {"injected": True, "model_message": model_message}
                head += f"[테스트 주입] 첫 초안의 message를 금지 문구 '{BAD_DRAFT_TEXT}'로 바꿔 검수함. "
            ctx.rejected_drafts.append(draft)
            return record("submit_decision", args, head + " / ".join(problems) + " → 문구를 고쳐서 다시 제출해.")
        ctx.decision = args
        return record("submit_decision", args, "ACCEPTED")

    return [get_preferences, get_daily_summary, get_recent_meals, suggest_menus, submit_decision]
