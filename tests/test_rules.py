from calorie_buddy import rules
from calorie_buddy.replay import DATA_DIR, load_json, seed_store
from calorie_buddy.store import MealStore

PREFS = load_json(DATA_DIR / "prefs" / "when_needed.json")


def _store(name):
    db = rules.load_food_db()
    store = MealStore()
    seed_store(store, db, load_json(DATA_DIR / "scenarios" / f"{name}.json")["seed_meals"])
    return store, db


def test_no_record_day_is_not_zero():
    store, _ = _store("pattern_week")
    s = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 4)
    jan4 = s["closed_days"][0]
    assert jan4["date"] == "2027-01-04"
    assert jan4["known_kcal"] is None
    assert jan4["over_target_pct"] is None
    assert jan4["above_threshold"] is False


def test_partial_today_vs_closed_day():
    store, _ = _store("pattern_week")
    store.add_meal({"meal_id": "t1", "date": "2027-01-08", "time": "12:00", "items": [{"name": "김밥", "portion": "1줄", "kcal": 450}]})
    store.add_meal({"meal_id": "t2", "date": "2027-01-08", "time": "19:30", "items": [{"name": "라면", "portion": "1봉지", "kcal": 500}]})
    at17 = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 4)
    assert at17["today_partial"]["known_kcal"] == 450  # 17시 중간 집계에는 19:30 저녁이 없다
    assert at17["today_partial"]["kind"] == "partial_today"
    next_day = rules.daily_summary(store, PREFS, "2027-01-09", "17:00", 1)
    assert next_day["closed_days"][0]["known_kcal"] == 950  # 끝난 날 집계에는 들어간다
    assert next_day["closed_days"][0]["kind"] == "closed_day"


def test_unconfirmed_amount_is_not_counted_as_kcal():
    store, _ = _store("pattern_week")
    store.add_meal({"meal_id": "u1", "date": "2027-01-08", "time": "12:00",
                    "items": [{"name": "만두", "portion": None, "kcal": None, "status": "unconfirmed"}]})
    s = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 1)
    assert s["today_partial"]["known_kcal"] == 0
    assert s["today_partial"]["unconfirmed_items"][0]["portion"] == "미확인"


def test_copy_review_rejects_blame_and_hard_limits():
    assert rules.review_copy("어제 과식했네")
    assert rules.review_copy("저녁은 굶자")
    assert rules.review_copy("저녁은 가볍게 가도 괜찮아 🙂") == []


def test_floor_blocks_menus_below_floor():
    store, _ = _store("pattern_week")
    s = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 4)  # 오늘 기록 0, 하한선 1260
    problems = rules.review_floor(s, "", [{"name": "샐러드", "kcal": 200}])
    assert problems and "하한선" in problems[0]


def test_low_intake_case_blocks_reduce_suggestion():
    store, _ = _store("low_intake")
    s = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 3)
    assert rules.review_floor(s, "저녁은 가볍게 가도 괜찮아", [])
    assert rules.review_floor(s, "저녁 챙겨 먹자", []) == []
