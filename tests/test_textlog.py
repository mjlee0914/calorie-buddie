from calorie_buddy import rules, textlog
from calorie_buddy.store import MealStore

DB = rules.load_food_db()


def _names(items):
    return [(i["name"], i["portion"], i["kcal"], i["status"]) for i in items]


def test_splits_menus_with_one_serving_default():
    assert _names(textlog.parse_items(DB, "떡볶이 순대")) == [
        ("떡볶이", "1인분", 480, "confirmed"),
        ("순대", "1인분", 320, "confirmed"),
    ]


def test_commas_and_single_portion_menus():
    items = textlog.parse_items(DB, "김밥, 라면,아메리카노")
    assert _names(items) == [("김밥", "1줄", 450, "confirmed"), ("라면", "1봉지", 500, "confirmed"),
                             ("아메리카노", "1잔", 10, "confirmed")]


def test_two_word_menu_is_matched_before_splitting():
    assert _names(textlog.parse_items(DB, "닭가슴살 샐러드 계란")) == [
        ("닭가슴살 샐러드", "1인분", 320, "confirmed"),
        ("계란", "1개", 80, "confirmed"),
    ]


def test_unknown_menu_is_kept_with_no_kcal_not_zero():
    items = textlog.parse_items(DB, "떡볶이 김치")
    assert _names(items)[1] == ("김치", None, None, "unknown_menu")


def test_menu_without_one_serving_and_many_portions_is_unconfirmed():
    # 불닭볶음면은 '1봉지'/'반 봉지'만 있어 1인분 기준을 정할 수 없다
    assert _names(textlog.parse_items(DB, "불닭볶음면")) == [("불닭볶음면", None, None, "unconfirmed")]


def test_log_saves_once_per_minute_and_reports_items_to_check(tmp_path):
    store = MealStore(path=tmp_path / "meals.json")
    r1 = textlog.log_text(store, DB, "떡볶이 김치 만두", "2027-02-01", "12:30")
    assert r1["status"] == "saved" and r1["needs_check"] == ["김치"]
    r2 = textlog.log_text(store, DB, "떡볶이 김치 만두", "2027-02-01", "12:30")
    assert r2["status"] == "duplicate" and len(store.meals) == 1
    r3 = textlog.log_text(store, DB, "떡볶이 김치 만두", "2027-02-01", "19:00")
    assert r3["status"] == "saved" and len(store.meals) == 2


def test_empty_text_is_not_saved(tmp_path):
    store = MealStore(path=tmp_path / "meals.json")
    assert textlog.log_text(store, DB, " , ", "2027-02-01", "12:30")["status"] == "empty"
    assert store.meals == []


def test_store_reloads_from_file(tmp_path):
    path = tmp_path / "meals.json"
    textlog.log_text(MealStore(path=path), DB, "김밥", "2027-02-01", "12:30")
    again = MealStore.load(path)
    assert len(again.meals) == 1 and again.path == path
    assert MealStore.load(tmp_path / "missing.json").meals == []


# ---------- 양·개수 표현 ----------
def _one(text):
    return [(i["name"], i["portion"], i["kcal"], i["status"]) for i in textlog.parse_items(DB, text)]


def test_db_portion_words_are_used_as_is():
    assert _one("떡볶이 반 인분 순대") == [("떡볶이", "반 인분", 240, "confirmed"), ("순대", "1인분", 320, "confirmed")]
    assert _one("불닭볶음면 반 봉지") == [("불닭볶음면", "반 봉지", 265, "confirmed")]
    assert _one("만두 한 봉지(냉동)") == [("만두", "1봉지", 1100, "confirmed")]  # 괄호 메모는 무시하고 같은 kcal


def test_number_and_unit_scale_from_same_unit_in_db():
    assert _one("김밥 2줄") == [("김밥", "2줄", 900, "confirmed")]
    assert _one("만두 두 인분") == [("만두", "2인분", 700, "confirmed")]
    assert _one("피자 4조각") == [("피자", "4조각", 1120, "confirmed")]      # DB: 2조각 560
    assert _one("치킨 한 마리") == [("치킨", "1마리", 2000, "confirmed")]    # DB: 반 마리 1000
    assert _one("만두 한 봉지") == [("만두", "1봉지", 1100, "confirmed")]    # 괄호 '(냉동)'은 단위 비교에서 무시
    assert _one("라면 1.5봉지") == [("라면", "1.5봉지", 750, "confirmed")]
    assert _one("공깃밥 두 공기 계란 3개") == [("공깃밥", "2공기", 600, "confirmed"), ("계란", "3개", 240, "confirmed")]


def test_bare_number_uses_default_unit_only_when_unambiguous():
    assert _one("떡볶이 2") == [("떡볶이", "2인분", 960, "confirmed")]
    assert _one("떡볶이 반") == [("떡볶이", "반 인분", 240, "confirmed")]
    assert _one("김밥 2") == [("김밥", "2줄", 900, "confirmed")]
    # 기본 양이 '반 마리'/'2조각'이면 '2'가 무엇인지 갈려서 추측하지 않는다
    assert _one("치킨 2") == [("치킨", "2", None, "unconfirmed")]
    assert _one("피자 2") == [("피자", "2", None, "unconfirmed")]


def test_unit_not_in_db_keeps_what_was_said_without_guessing():
    assert _one("김밥 2개") == [("김밥", "2개", None, "unconfirmed")]
    assert _one("김치 2개 라면") == [("김치", "2개", None, "unknown_menu"), ("라면", "1봉지", 500, "confirmed")]


def test_words_starting_with_number_syllables_are_menus_not_amounts():
    # '반찬'·'두부'·'세트'를 '반/두/세 + 단위'로 읽지 않는다
    assert _one("떡볶이 반찬") == [("떡볶이", "1인분", 480, "confirmed"), ("반찬", None, None, "unknown_menu")]
    assert _one("만두 두부") == [("만두", "1인분", 350, "confirmed"), ("두부", None, None, "unknown_menu")]


def test_scaled_amount_is_counted_in_daily_total(tmp_path):
    store = MealStore(path=tmp_path / "meals.json")
    textlog.log_text(store, DB, "김밥 2줄 떡볶이 반 인분", "2027-02-01", "12:30")
    prefs = {"target_kcal": 1800, "over_threshold_pct": 15, "floor_pct": 70}
    s = rules.daily_summary(store, prefs, "2027-02-01", "17:00", 1)
    assert s["today_partial"]["known_kcal"] == 900 + 240


def test_servings_word_means_default_portion_when_db_has_no_servings_unit():
    assert _one("공깃밥 1인분") == [("공깃밥", "1공기", 300, "confirmed")]
    assert _one("공깃밥 2인분") == [("공깃밥", "2공기", 600, "confirmed")]
    assert _one("김밥 1인분") == [("김밥", "1줄", 450, "confirmed")]
    assert _one("치킨 1인분") == [("치킨", "1인분", None, "unconfirmed")]  # 기본 양이 반 마리라 1인분이 갈림


def test_snacks_are_logged_but_never_suggested_for_dinner():
    assert _one("포카칩 반 봉지 리츠 3개") == [("포카칩", "반 봉지", 180, "confirmed"), ("리츠", "3개", 48, "confirmed")]
    assert _one("리츠") == [("리츠", None, None, "unconfirmed")]  # 1개/1팩 중 무엇인지 모름
    info = rules.load_food_info()
    out = rules.pick_menus(DB, info, set(), set(), 0, 600, 600, seed=1)
    assert not {o["name"] for o in out["options"]} & {"리츠", "포카칩", "병아리콩", "황태국"}



def test_notes_in_parentheses_flavors_and_small_units():
    s = "리츠 3조각 공깃밥 1인분 황태국 2인분(점심/저녁 나눠서) 피자 1조각 병아리콩 10알 포카칩 황치즈맛"
    items = textlog.parse_items(DB, s)
    assert [(i["name"], i["portion"], i["kcal"]) for i in items] == [
        ("리츠", "3조각", 48), ("공깃밥", "1공기", 300), ("황태국", "2인분", 600),
        ("피자", "1조각", 280), ("병아리콩", "10알", 20), ("포카칩", "1봉지", 360),
    ]
    assert items[-1]["flavor"] == "황치즈맛"


def test_frequent_items_rank_by_count_then_recency_and_round_trip_to_log(tmp_path):
    store = MealStore(path=tmp_path / "meals.json")
    textlog.log_text(store, DB, "황태국 1인분 공깃밥 1인분", "2026-12-20", "12:30")
    textlog.log_text(store, DB, "포카칩 황치즈맛 김치", "2026-12-20", "15:30")  # 김치는 kcal을 몰라 목록에서 빠짐
    textlog.log_text(store, DB, "황태국 1인분 피자 1조각", "2026-12-20", "19:00")
    items = textlog.frequent_items(store)
    assert items == ["황태국 1인분", "피자 1조각", "포카칩 1봉지 황치즈맛", "공깃밥 1공기"]
    # 단축어가 고른 항목을 쉼표로 이어 /log 에 보내면 같은 메뉴·양·맛으로 다시 읽힌다
    again = textlog.parse_items(DB, ", ".join(items))
    assert [(i["name"], i["portion"], i.get("flavor")) for i in again] == [
        ("황태국", "1인분", None), ("피자", "1조각", None), ("포카칩", "1봉지", "황치즈맛"), ("공깃밥", "1공기", None)]
