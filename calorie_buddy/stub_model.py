"""오프라인 대역 모델 (실제 LLM 아님).

API 키 없이 Deep Agents 그래프를 끝까지 돌리기 위한 대역이다. 실제 도구를 호출하고,
도구가 돌려준 값(선호, 집계)만 읽고 시스템 프롬프트의 판단 기준을 그대로 따라 결정한다.
결론을 미리 정해 두지 않는다. 실제 Claude 대신 쓰는 것이므로 기록에는 항상
model="offline-stub(실제 LLM 아님)"으로 남는다.
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

class OfflineStubModel(BaseChatModel):
    label: str = "offline-stub(실제 LLM 아님)"

    @property
    def _llm_type(self) -> str:
        return "offline-stub"

    def bind_tools(self, tools, **kwargs):
        return self

    # --- helpers ---
    @staticmethod
    def _tool_outputs(messages) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for m in messages:
            if m.type == "tool":
                out.setdefault(m.name, []).append(m.content)
        return out

    @staticmethod
    def _call(name: str, args: dict[str, Any], n: int) -> AIMessage:
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"stub-{n}-{name}"}])

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        outs = self._tool_outputs(messages)
        n = sum(len(v) for v in outs.values())
        msg = self._next(outs, n)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _next(self, outs: dict[str, list[str]], n: int) -> AIMessage:
        if "get_preferences" not in outs:
            return self._call("get_preferences", {}, n)
        prefs = json.loads(outs["get_preferences"][-1])
        if "get_daily_summary" not in outs:
            return self._call("get_daily_summary", {"lookback_days": prefs["lookback_days"]}, n)
        summary = json.loads(outs["get_daily_summary"][-1])
        if "get_recent_meals" not in outs:
            return self._call("get_recent_meals", {"days": prefs["lookback_days"]}, n)

        submits = outs.get("submit_decision", [])
        if submits and submits[-1] == "ACCEPTED":
            return AIMessage(content="점검 완료. 결정을 제출했어.")

        recorded = [d for d in summary["closed_days"] if d["known_kcal"] is not None]
        over = [d for d in recorded if d["known_kcal"] > summary["threshold_kcal"]]

        if prefs["notify_mode"] == "weekly_only":
            return self._call(
                "submit_decision",
                {
                    "decision": "silent",
                    "reason": f"선호가 '주간 요약만'이라 하루 점검에서는 말하지 않음(기준 초과 {len(over)}일은 주간 요약에서 다룸)",
                    "evidence_meal_ids": [],
                    "check_items": [],
                },
                n,
            )
        if len(over) < prefs["pattern_min_days"]:
            return self._call(
                "submit_decision",
                {
                    "decision": "silent",
                    "reason": f"기록이 있는 {len(recorded)}일 중 기준({summary['threshold_kcal']}kcal) 초과는 {len(over)}일뿐이라 반복 패턴 아님",
                    "evidence_meal_ids": [],
                    "check_items": [],
                },
                n,
            )

        today = summary["today_partial"]
        remaining = today["remaining_to_target"] if today["remaining_to_target"] is not None else summary["target_kcal"]
        if "suggest_menus" not in outs:
            return self._call("suggest_menus", {"max_kcal": max(remaining, 0)}, n)
        menu_out = json.loads(outs["suggest_menus"][-1])
        menus = menu_out["options"]

        evidence = [mid for d in over for mid in d["meal_ids"]] + today["meal_ids"]
        check_items = [f"오늘 {u['name']} 양이 아직 미확인이야. 양을 알려 주면 합계가 정확해져" for u in today["unconfirmed_items"]]
        check_items += [f"{d['date']}는 기록이 없어서 계산에서 뺐어. 빠진 끼니가 있으면 추가해 줘" for d in summary["closed_days"] if d["known_kcal"] is None]
        check_items.append(f"최근 {len(over)}일이 기준({summary['threshold_kcal']}kcal)을 넘었어. 기록이 맞는지 봐 줘")

        days = ", ".join(d["date"][5:] for d in over)
        so_far = "오늘은 아직 기록이 없어" if today["known_kcal"] is None else f"오늘은 지금까지 {today['known_kcal']}kcal"
        message = f"{days} 기준보다 많았어. {so_far} 🙂"
        return self._call(
            "submit_decision",
            {
                "decision": "notify",
                "reason": f"선호가 '필요할 때 알려줘'이고 기록이 있는 종료일 중 {len(over)}일이 기준을 넘어 반복 패턴",
                "evidence_meal_ids": evidence,
                "check_items": check_items,
                "message": message,
                "suggestion": (
                    ("오늘 기록이 아직 없네. 먹은 게 있으면 추가해 주고, 저녁은 든든하게 챙겨 먹자. 고르는 건 너야."
                     if today["known_kcal"] is None
                     else "오늘은 아직 적게 먹은 편이라 저녁은 든든하게 챙겨 먹자. 고르는 건 너야.")
                    if menu_out.get("below_floor")
                    else "저녁은 가볍게 가도 괜찮아. 고르는 건 너야."
                ),
                "menu_options": menus,
            },
            n,
        )
