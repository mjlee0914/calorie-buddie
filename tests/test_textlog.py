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
