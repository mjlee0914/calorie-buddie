from calorie_buddy import notify

CARD = {
    "date": "2027-01-08",
    "as_of": "17:00",
    "message": "최근 3일이 기준보다 높았어 🙂",
    "check_items": ["오늘 떡볶이 양을 알려줘", "1월 4일에 빠진 끼니가 있으면 추가해줘"],
    "suggestion": "저녁은 가볍게 가도 괜찮아.",
    "menu_options": [{"name": "순대", "kcal": 320}, {"name": "김밥", "kcal": 450}],
}


def test_format_puts_message_first_and_lists_check_items():
    title, body = notify.format_card(CARD)
    assert "01-08 17:00" in title and "가상 이벤트 재생" in title
    lines = body.split("\n")
    assert lines[0] == CARD["message"]
    assert "• 오늘 떡볶이 양을 알려줘" in lines
    assert "순대 320kcal" in body


def test_menu_line_is_skipped_when_suggestion_already_names_menus():
    card = {**CARD, "suggestion": "저녁은 가볍게. 순대나 김밥도 있어."}
    assert "저녁 메뉴" not in notify.format_card(card)[1]


def test_menu_line_shows_portion_and_grams():
    card = {**CARD, "menu_options": [
        {"slot": "다이어트 메뉴", "name": "포케", "portion": "1그릇", "amount": "약 350g", "kcal": 450}]}
    assert "• 다이어트 메뉴: 포케 1그릇(약 350g) 450kcal" in notify.format_card(card)[1].split("\n")
