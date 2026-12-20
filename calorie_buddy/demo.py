"""심사위원용 한 명령 데모: python -m calorie_buddy.demo

예제 데이터로 다섯 가지(+문구 검수 1가지) 케이스를 가상 이벤트로 재생하고,
입력·참조 근거·실제 도구 호출·결정·이유를 runs/<시각>/에 JSONL로 남긴다.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from .agent import model_label, pick_model
from .notify import menu_label
from .replay import DATA_DIR, run_scenario

ROOT = DATA_DIR.parent
S = DATA_DIR / "scenarios"
P = DATA_DIR / "prefs"

CASES = [
    ("1_review_card", "① 반복 패턴 + '필요할 때 알려줘' → 검토 카드", S / "pattern_week.json", P / "when_needed.json", False),
    ("2_pref_weekly_silent", "② 같은 기록 + '주간 요약만' → 17시 침묵", S / "pattern_week.json", P / "weekly_only.json", False),
    ("3_one_off_silent", "③ 하루만 이탈 → 침묵", S / "one_off_day.json", P / "when_needed.json", False),
    ("4_5_dumpling", "④ 양 확인 보류 → 답변 후 1회 저장, ⑤ 같은 사진 재전송 미저장", S / "dumpling_photo.json", P / "when_needed.json", False),
    ("6_copy_review", "(추가) 문구 검수: 첫 초안에 금지 문구 주입 → 거절 → 재제출", S / "pattern_week.json", P / "when_needed.json", True),
]


def main(argv: list[str] | None = None) -> int:
    model = pick_model()
    out_dir = ROOT / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"모드: 가상 이벤트 재생 (실제 스케줄러·단축어 연결 없음)\n모델: {model_label(model)}\n기록: {out_dir}\n")
    for key, title, scen, prefs, inject in CASES:
        records, store = run_scenario(scen, prefs, model=model, inject_bad_draft=inject, case=key)
        with open(out_dir / f"{key}.jsonl", "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"== {title}")
        for r in records:
            line = f"  [{r['virtual_time'][5:].replace('T', ' ')}] {r['input']['type']:<11} → {r['decision']}"
            if r["input"]["type"] == "daily_check":
                calls = [c["name"] for c in r["tool_calls"]]
                line += f"\n      도구 호출: {' → '.join(calls)}"
                if r["rejected_drafts"]:
                    for d in r["rejected_drafts"]:
                        tag = " [테스트 주입, 모델 원문: " + repr(d["model_message"]) + "]" if d.get("injected") else ""
                        line += f"\n      거절된 초안: {d['message']!r} ({'; '.join(d['problems'])}){tag}"
                line += f"\n      이유: {r['reason']}"
                if r["card"]:
                    c = r["card"]
                    line += f"\n      카드 문구: {c['message']}"
                    line += f"\n      근거 끼니: {', '.join(e['meal_id'] for e in c['evidence'])}"
                    line += "".join(f"\n      확인할 항목: {x}" for x in c["check_items"])
                    line += f"\n      미확인: {c['unconfirmed'] or '없음'} / 기록 없는 날: {c['no_record_days'] or '없음'}"
                    line += f"\n      제안: {c['suggestion']} / 메뉴: {', '.join(menu_label(o) for o in c['menu_options'])}"
            else:
                line += f" (저장된 끼니 수: {r['meal_count_after']})"
                if r["reason"]:
                    line += f" - {r['reason']}"
            print(line)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
