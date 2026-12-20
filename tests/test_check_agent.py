import json

from calorie_buddy import rules
from calorie_buddy.replay import DATA_DIR, load_json, run_scenario, seed_store
from calorie_buddy.store import MealStore
from calorie_buddy.tools import BAD_DRAFT_TEXT, CheckContext, make_tools

S = DATA_DIR / "scenarios"
P = DATA_DIR / "prefs"
READS = ["get_preferences", "get_daily_summary", "get_recent_meals"]


def _check(records):
    checks = [r for r in records if r["input"]["type"] == "daily_check"]
    assert len(checks) == 1
    return checks[0]


def test_check_is_inserted_at_virtual_check_time():
    records, _ = run_scenario(S / "pattern_week.json", P / "when_needed.json")
    assert [r["virtual_time"][11:] for r in records] == ["11:30", "14:00", "17:00", "19:30"]


def test_pattern_with_when_needed_builds_review_card():
    records, store = run_scenario(S / "pattern_week.json", P / "when_needed.json")
    c = _check(records)
    names = [t["name"] for t in c["tool_calls"]]
    assert names[:3] == READS and names[-1] == "submit_decision"
    assert c["decision"] == "notify"
    card = c["card"]
    assert card["evidence"] and all(store.get(e["meal_id"]) for e in card["evidence"])
    assert card["check_items"]
    assert any("떡볶이" in u and "미확인" in u for u in card["unconfirmed"])
    assert card["no_record_days"] == ["2027-01-04"]
    assert card["today_so_far"]["known_kcal"] == 980  # 19:30 저녁은 아직 없음
    assert not card["message"].rstrip().endswith("확인할래?")
    for o in card["menu_options"]:
        assert 980 + o["kcal"] >= 1260  # 하한선
        assert o["name"] != "떡볶이" and o["amount"]  # 오늘(양 확인 대기) 먹은 메뉴 빼기, 양 표시
    assert rules.review_copy(card["message"] + card["suggestion"]) == []


def test_same_records_weekly_only_is_silent():
    records, _ = run_scenario(S / "pattern_week.json", P / "weekly_only.json")
    c = _check(records)
    assert [t["name"] for t in c["tool_calls"]][:3] == READS
    assert c["decision"] == "silent" and c["card"] is None
    assert "주간 요약" in c["reason"]


def test_one_off_day_is_silent():
    records, _ = run_scenario(S / "one_off_day.json", P / "when_needed.json")
    c = _check(records)
    assert c["decision"] == "silent"
    assert "1일" in c["reason"]


def test_low_intake_separate_case_is_silent():
    records, _ = run_scenario(S / "low_intake.json", P / "when_needed.json")
    assert _check(records)["decision"] == "silent"


def test_copy_review_rejects_injected_draft_then_agent_resubmits():
    """첫 notify 제출의 문구를 도구가 금지 문구로 바꿔 검수한다(모델과 무관한 테스트 주입)."""
    records, _ = run_scenario(S / "pattern_week.json", P / "when_needed.json", inject_bad_draft=True)
    c = _check(records)
    assert len(c["rejected_drafts"]) == 1
    rejected = c["rejected_drafts"][0]
    assert rejected["injected"] is True
    assert rejected["message"] == BAD_DRAFT_TEXT
    assert rejected["model_message"] and "과식" not in rejected["model_message"]
    assert [t["name"] for t in c["tool_calls"]].count("submit_decision") == 2
    assert c["decision"] == "notify" and rules.review_copy(c["card"]["message"]) == []


def test_injection_does_not_touch_silent_decision():
    records, _ = run_scenario(S / "pattern_week.json", P / "weekly_only.json", inject_bad_draft=True)
    c = _check(records)
    assert c["decision"] == "silent" and c["rejected_drafts"] == []


def test_silent_submission_without_lists_is_accepted():
    """침묵은 근거 끼니·확인 항목 없이 제출할 수 있어야 한다(필수 인자 누락으로 재시도하지 않게)."""
    db = rules.load_food_db()
    ctx = CheckContext(store=MealStore(), prefs=load_json(P / "weekly_only.json"), food_db=db,
                       today="2027-01-08", now_time="17:00")
    submit = {t.name: t for t in make_tools(ctx)}["submit_decision"]
    assert submit.invoke({"decision": "silent", "reason": "주간 요약만"}) == "ACCEPTED"
    assert ctx.decision["evidence_meal_ids"] == [] and ctx.decision["check_items"] == []


def test_notify_without_evidence_is_still_rejected():
    db = rules.load_food_db()
    ctx = CheckContext(store=MealStore(), prefs=load_json(P / "when_needed.json"), food_db=db,
                       today="2027-01-08", now_time="17:00")
    submit = {t.name: t for t in make_tools(ctx)}["submit_decision"]
    out = submit.invoke({"decision": "notify", "reason": "테스트", "message": "기준보다 많았어 🙂"})
    assert out.startswith("REJECTED") and "evidence_meal_ids" in out and "check_items" in out


def test_python_does_not_override_agent_decision():
    """submit_decision은 검수만 한다. 알림/침묵 결정 자체는 에이전트 몫이다."""
    db = rules.load_food_db()
    prefs = load_json(P / "when_needed.json")
    store = MealStore()
    seed_store(store, db, load_json(S / "one_off_day.json")["seed_meals"])
    ctx = CheckContext(store=store, prefs=prefs, food_db=db, today="2027-01-08", now_time="17:00")
    submit = {t.name: t for t in make_tools(ctx)}["submit_decision"]
    out = submit.invoke({"decision": "notify", "reason": "테스트", "evidence_meal_ids": ["m-0107-2"],
                         "check_items": ["치킨 기록 확인"], "message": "어제 기준보다 많았어 🙂"})
    assert out == "ACCEPTED"



def test_suggest_menus_after_light_lunch_suggests_hearty_singles_with_amount():
    db = rules.load_food_db()
    prefs = load_json(P / "when_needed.json")
    eaten = [("샐러드", "1인분"), ("김밥", "1줄"), ("돈까스", "1인분"), ("치킨", "반 마리"),
             ("비빔밥", "1인분"), ("샌드위치", "1개"), ("닭가슴살 샐러드", "1인분")]
    store = MealStore()
    for i, (n, p) in enumerate(eaten):
        store.meals.append({"meal_id": f"h{i}", "date": "2027-01-01", "time": "12:00",
                            "items": [{"name": n, "portion": p, "kcal": db[(n, p)], "status": "confirmed"}]})
    store.meals.append({"meal_id": "lunch", "date": "2027-01-08", "time": "12:00",
                        "items": [{"name": "김밥", "portion": "1줄", "kcal": 450, "status": "confirmed"}]})
    ctx = CheckContext(store=store, prefs=prefs, food_db=db, today="2027-01-08", now_time="17:00")
    tools = {t.name: t for t in make_tools(ctx)}
    out = json.loads(tools["suggest_menus"].invoke({"max_kcal": 1800 - 450}))
    assert out["floor_gap_kcal"] == 1260 - 450 and out["below_floor"] and "든든" in out["note"]
    assert out["options"]
    for o in out["options"]:
        assert o["name"] not in {"돈까스", "치킨", "김밥"}
        assert o["kcal"] <= out["meal_cap_kcal"] and o["amount"]
    summary = rules.daily_summary(store, prefs, "2027-01-08", "17:00", 4)
    assert rules.review_floor(summary, "저녁은 든든하게 챙겨 먹자", out["options"]) == []
    assert rules.review_floor(summary, "저녁은 가볍게 가도 괜찮아", out["options"])


def test_no_record_today_gets_hearty_suggestion_without_none_text():
    db = rules.load_food_db()
    store = MealStore()
    seed_store(store, db, load_json(S / "pattern_week.json")["seed_meals"])  # 지난 날만, 오늘 기록 없음
    ctx = CheckContext(store=store, prefs=load_json(P / "when_needed.json"), food_db=db,
                       today="2027-01-08", now_time="17:00")
    from calorie_buddy.agent import run_daily_check
    run_daily_check(ctx)
    d = ctx.decision
    assert d["decision"] == "notify" and not ctx.rejected_drafts
    assert "None" not in d["message"] and "기록이 없" in d["message"]
    assert "든든" in d["suggestion"] and "가볍게" not in d["suggestion"]
