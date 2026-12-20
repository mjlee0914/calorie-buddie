"""17시 점검 에이전트 (Deep Agents).

에이전트가 읽기 도구로 선호와 기록을 조회하고, 알림(검토 카드)과 침묵 중 하나를 고른다.
Python은 결정을 미리 정하지 않는다. 결정 제출 후 검토 카드의 사실 부분(근거 끼니, 미확인 항목,
기록 없는 날)만 저장소에서 채운다.
"""

from __future__ import annotations

import os
from typing import Any

from deepagents import create_deep_agent

from . import rules
from .tools import CheckContext, make_tools

SYSTEM_PROMPT = """너는 칼로리버디의 하루 점검 에이전트야. 사용자가 정한 점검 시각에 한 번 깨어나서,
오늘 알림(검토 카드)을 보낼지 침묵할지 스스로 판단해.

반드시 이 순서로 도구를 써:
1. get_preferences로 사용자 선호를 읽어.
2. get_daily_summary(lookback_days=선호의 lookback_days)로 날짜별 집계를 읽어.
   closed_days는 끝난 날의 최종 집계, today_partial은 점검 시각까지의 중간 집계야. 둘을 섞지 마.
   known_kcal이 null인 날은 기록이 없는 날이야. 0kcal로 계산하지 말고, 패턴 판단에서도 빼.
3. get_recent_meals로 근거가 될 개별 끼니를 확인해.
4. 결정을 내려:
   - notify_mode가 weekly_only면 하루 점검에서는 침묵해(주간 요약 때만 말해).
   - when_needed면, 기록이 있는 종료된 날 중 threshold_kcal을 넘은 날이 pattern_min_days 이상
     반복될 때만 알림을 보내. 하루만 달라진 건 침묵해.
   - 알림을 보낼 때만 suggest_menus(max_kcal=오늘 남은 kcal)로 저녁 메뉴를 받아.
     메뉴는 먹어 본 메뉴 / 다이어트 메뉴 / 맛있는 메뉴(slot) 한 칸씩이야. 받은 options는 고치지 말고
     그대로 menu_options에 넣어. 메뉴를 말할 때는 slot과 양(portion, amount)도 같이 적어.
5. submit_decision으로 결정을 제출해.
   - notify: evidence_meal_ids에 근거 끼니 id, check_items에 사용자가 확인할 항목(미확인 양,
     기록 없는 날 등)을 넣어. check_items는 사실 나열이 아니라 사용자가 할 행동으로 적어
     (예: '어제 저녁 라면 양을 알려줘', '지난 화요일에 빠진 끼니가 있으면 추가해줘').
     message는 두 줄 이내 반말, 이모지 1개까지.
     '확인할래?'로 끝내지 말고 무엇을 확인하면 되는지 구체적으로 적어.
   - suggestion은 '저녁은 가볍게 가도 괜찮아' 정도의 가벼운 조정까지만. 탓하거나 굶기거나 금지하지 마.
     단, suggest_menus가 below_floor=true를 주면 '가볍게/줄여'는 쓰지 말고 든든하게 챙겨 먹자는 쪽으로 써.
   - silent: reason에 왜 침묵하는지 근거와 함께 적어.
   - REJECTED가 돌아오면 사유를 읽고 문구를 고쳐서 다시 제출해.
"""

DEFAULT_MODEL = "anthropic:claude-sonnet-5-5"


def model_label(model: Any) -> str:
    if isinstance(model, str):
        return model
    return getattr(model, "label", type(model).__name__)


def pick_model():
    """CALORIE_BUDDY_MODEL=offline 이거나 API 키가 없으면 오프라인 대역 모델을 쓴다."""
    choice = os.environ.get("CALORIE_BUDDY_MODEL", "")
    if choice == "offline" or (not choice and not os.environ.get("ANTHROPIC_API_KEY")):
        from .stub_model import OfflineStubModel

        return OfflineStubModel()
    return choice or DEFAULT_MODEL


def today_items(ctx: CheckContext) -> list[dict[str, Any]]:
    """점검 시각까지 오늘 먹은 음식별 양과 kcal. 양 확인을 기다리는 사진 속 음식은 kcal 없이 넣는다."""
    out = []
    for m in ctx.store.meals_on(ctx.today, ctx.now_time):
        out += [{"name": i["name"], "portion": i.get("portion"), "kcal": i.get("kcal")} for i in m["items"]]
    for p in ctx.store.pending_on(ctx.today, ctx.now_time):
        out += [{"name": i["name"], "portion": i.get("portion"), "kcal": None} for i in p["items"]
                if i.get("portion") is None]
    return out


def build_card(ctx: CheckContext) -> dict[str, Any]:
    d = ctx.decision
    summary = rules.daily_summary(ctx.store, ctx.prefs, ctx.today, ctx.now_time, ctx.prefs["lookback_days"])
    evidence = []
    for mid in d["evidence_meal_ids"]:
        m = ctx.store.get(mid)
        total = sum(i["kcal"] for i in m["items"] if i.get("kcal") is not None)
        evidence.append(
            {
                "meal_id": mid,
                "when": f"{m['date']} {m['time']}",
                "items": [f"{i['name']} {i.get('portion') or '양 미확인'}" for i in m["items"]],
                "known_kcal": total,
                "has_unconfirmed": any(i.get("kcal") is None for i in m["items"]),
            }
        )
    return {
        "type": "review_card",
        "date": ctx.today,
        "as_of": ctx.now_time,
        "message": d["message"],
        "evidence": evidence,
        "today_so_far": {
            "known_kcal": summary["today_partial"]["known_kcal"],
            "target_kcal": summary["target_kcal"],
            "items": today_items(ctx),
            "note": "점검 시각까지의 중간 집계",
        },
        "unconfirmed": [f"{u['name']}: {u['portion']}" for u in summary["today_partial"]["unconfirmed_items"]],
        "no_record_days": [c["date"] for c in summary["closed_days"] if not c["has_records"]],
        "check_items": d["check_items"],
        "suggestion": d["suggestion"],
        "menu_options": d["menu_options"],
    }


def run_daily_check(ctx: CheckContext, model=None) -> dict[str, Any]:
    model = model if model is not None else pick_model()
    agent = create_deep_agent(model=model, tools=make_tools(ctx), system_prompt=SYSTEM_PROMPT)
    prompt = f"[가상 이벤트] {ctx.today} {ctx.now_time} 하루 점검 시각이 됐어. 오늘 알림을 보낼지 판단해."
    result = agent.invoke(
        {"messages": [{"role": "user", "content": prompt}]},
        {"recursion_limit": 40, "run_name": "daily_check_agent",
         "metadata": {"virtual_date": ctx.today, "check_time": ctx.now_time, "model": model_label(model)}},
    )
    tool_calls = [
        {"name": tc["name"], "args": tc["args"]}
        for m in result["messages"]
        if m.type == "ai"
        for tc in (m.tool_calls or [])
    ]
    if ctx.decision is None:
        outcome = {"decision": "error", "reason": "에이전트가 승인된 결정을 제출하지 않음", "card": None}
    elif ctx.decision["decision"] == "notify":
        outcome = {"decision": "notify", "reason": ctx.decision["reason"], "card": build_card(ctx)}
    else:
        outcome = {"decision": "silent", "reason": ctx.decision["reason"], "card": None}
    return {
        **outcome,
        "model": model_label(model),
        "tool_calls": tool_calls,
        "tool_log": ctx.log,
        "rejected_drafts": ctx.rejected_drafts,
    }
