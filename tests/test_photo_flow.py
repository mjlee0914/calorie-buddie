from calorie_buddy.replay import DATA_DIR, run_scenario

S = DATA_DIR / "scenarios"
P = DATA_DIR / "prefs"


def test_dumpling_asks_once_saves_once_and_ignores_duplicates():
    records, store = run_scenario(S / "dumpling_photo.json", P / "when_needed.json")
    statuses = [r["decision"] for r in records]
    assert statuses == ["question", "already_asked", "saved", "duplicate", "no_pending"]
    counts = [r["meal_count_after"] for r in records]
    assert counts == [0, 0, 1, 1, 1]  # 답변 전 0건, 답변 후 1건, 재전송해도 1건
    assert sum(1 for r in records if r["decision"] == "question") == 1
    assert store.pending == {}
    meal = store.meals[0]
    assert meal["items"][0]["portion"] == "1인분"
    assert meal["items"][0]["kcal"] == 350
