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


def _summary(today_known):
    return {"target_kcal": 1800, "floor_kcal": 1260, "closed_days": [],
            "today_partial": {"known_kcal": today_known}}


def test_floor_blocks_menus_below_floor_when_one_meal_can_fill_it():
    # 오늘 980kcal: 부족분 280kcal은 한 끼로 채울 수 있으니 200kcal 샐러드는 막는다.
    problems = rules.review_floor(_summary(980), "", [{"name": "샐러드", "kcal": 200}])
    assert problems and "하한선" in problems[0]
    assert rules.review_floor(_summary(980), "", [{"name": "김밥", "kcal": 450}]) == []


def test_floor_blocks_reduce_wording_when_one_meal_cannot_fill_it():
    # 오늘 450kcal: 부족분 810kcal은 한 끼 몫(600)으로 못 채운다. 메뉴는 허용, '가볍게'는 금지.
    menus = [{"name": "비빔밥", "kcal": 600}]
    assert rules.review_floor(_summary(450), "저녁은 든든하게 챙겨 먹자", menus) == []
    problems = rules.review_floor(_summary(450), "저녁은 가볍게 가도 괜찮아", menus)
    assert problems and "든든" in problems[0]


def test_low_intake_case_blocks_reduce_suggestion():
    store, _ = _store("low_intake")
    s = rules.daily_summary(store, PREFS, "2027-01-08", "17:00", 3)
    assert rules.review_floor(s, "저녁은 가볍게 가도 괜찮아", [])
    assert rules.review_floor(s, "저녁 챙겨 먹자", []) == []



# ---------- 저녁 메뉴 제안 ----------
DB = rules.load_food_db()
INFO = rules.load_food_info()


def test_pick_menus_one_familiar_one_diet_one_tasty_with_amount():
    eaten = {"김밥", "샌드위치", "피자", "떡볶이", "돈까스", "치킨"}
    out = rules.pick_menus(DB, INFO, eaten, {"떡볶이"}, 280, 820, 600)
    assert not out["below_floor"]
    opts = out["options"]
    assert [o["slot"] for o in opts] == ["먹어 본 메뉴", "다이어트 메뉴", "맛있는 메뉴"]
    familiar, diet, tasty = opts
    assert familiar["eaten_before"] and diet["style"] == "diet" and tasty["style"] == "tasty"
    for o in opts:
        assert 280 <= o["kcal"] <= 600 and "약 " in o["amount"]
        assert INFO[(o["name"], o["portion"])]["kind"] == "meal"
        assert o["name"] != "떡볶이"  # 오늘 먹은 메뉴는 빼기
    assert len({o["name"] for o in opts}) == 3  # 칸끼리 겹치지 않음


def test_pick_menus_leaves_slot_empty_instead_of_forcing():
    # 먹어 본 메뉴가 범위 안에 없으면 그 칸은 비운다.
    out = rules.pick_menus(DB, INFO, {"치킨"}, set(), 280, 820, 600)
    assert "먹어 본 메뉴" not in [o["slot"] for o in out["options"]]


def test_pick_menus_below_floor_suggests_hearty_singles_not_heavy_dishes():
    out = rules.pick_menus(DB, INFO, {"김밥", "돈까스", "치킨"}, {"김밥"}, 810, 1350, 600)
    assert out["below_floor"]
    kcals = [o["kcal"] for o in out["options"]]
    assert out["options"] and all(300 <= k <= 600 for k in kcals)
    assert [o["slot"] for o in out["options"]] == ["다이어트 메뉴", "맛있는 메뉴"]  # 먹어 본 메뉴는 범위 밖
    assert not {"돈까스", "치킨", "김밥"} & {o["name"] for o in out["options"]}


def test_pick_menus_skips_sides_and_drinks():
    eaten = {"공깃밥", "계란", "김치찌개", "카페라떼", "아메리카노"}
    for seed in range(30):
        names = {o["name"] for o in rules.pick_menus(DB, INFO, eaten, set(), 0, 600, 600, seed=seed)["options"]}
        assert not names & eaten


def test_pick_menus_same_day_is_reproducible_and_days_vary():
    eaten = {"김밥", "순대", "샌드위치", "피자", "떡볶이", "불닭볶음면"}
    pick = lambda seed: [o["name"] for o in rules.pick_menus(DB, INFO, eaten, set(), 280, 600, 600, seed=seed)["options"]]
    assert pick(7) == pick(7)
    assert len({tuple(sorted(pick(s))) for s in range(10)}) > 1
