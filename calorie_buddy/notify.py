"""검토 카드를 아이폰 알림 문구(제목, 본문)로 바꾼다.

아이폰 단축어 서버(/check)가 이 문구를 돌려주고, 단축어의 '알림 보기'가 그대로 띄운다.
알림을 보낼지 말지는 에이전트가 정한다. 여기서는 notify로 결정된 카드의 문구만 만든다.
"""

from __future__ import annotations

from typing import Any


def menu_label(o: dict[str, Any]) -> str:
    """'다이어트 메뉴: 포케 1그릇(약 350g) 450kcal'처럼 칸 이름, 양, 무게를 함께 적는다."""
    amount = f"({o['amount']})" if o.get("amount") else ""
    portion = f" {o['portion']}{amount}" if o.get("portion") else amount
    slot = f"{o['slot']}: " if o.get("slot") else ""
    return f"{slot}{o['name']}{portion} {o['kcal']}kcal"


def format_card(card: dict[str, Any], label: str = "가상 이벤트 재생") -> tuple[str, str]:
    """본문 첫 줄은 카드 문구, 그 아래 확인할 항목과 제안. 제안에 메뉴가 이미 있으면 메뉴 줄은 생략."""
    lines = [card["message"]]
    if card.get("check_items"):
        lines.append("")
        lines += [f"• {x}" for x in card["check_items"]]
    suggestion = card.get("suggestion") or ""
    menus = card.get("menu_options") or []
    if suggestion:
        lines += ["", suggestion]
    if menus and not any(o["name"] in suggestion for o in menus):
        lines += ["", "저녁 메뉴"] + [f"• {menu_label(o)}" for o in menus]
    title = f"칼로리버디 · {card['date'][5:]} {card['as_of']} 점검"
    if label:
        title += f" ({label})"
    return title, "\n".join(lines)
