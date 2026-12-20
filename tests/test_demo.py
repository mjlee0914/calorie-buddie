import json

from calorie_buddy import demo


def test_demo_writes_records_for_all_cases(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ROOT", tmp_path)
    assert demo.main() == 0
    run_dir = next((tmp_path / "runs").iterdir())
    files = sorted(p.name for p in run_dir.iterdir())
    assert files == ["1_review_card.jsonl", "2_pref_weekly_silent.jsonl", "3_one_off_silent.jsonl",
                     "4_5_dumpling.jsonl", "6_copy_review.jsonl"]
    for f in run_dir.iterdir():
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            assert {"case", "mode", "virtual_time", "input", "decision", "reason"} <= r.keys()
            if r["input"]["type"] == "daily_check":
                assert r["references"] and r["tool_calls"] and r["model"]
