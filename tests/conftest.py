import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# 테스트는 항상 오프라인 대역 모델로 돈다(API 키를 쓰지 않음).
os.environ["CALORIE_BUDDY_MODEL"] = "offline"
# 터미널에 LangSmith 변수가 남아 있어도 테스트는 trace를 보내지 않는다.
os.environ["LANGSMITH_TRACING"] = "false"
