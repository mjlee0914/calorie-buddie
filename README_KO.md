# 칼로리버디 (calorie-buddie)

English version: [README.md](README.md)

하루 한 번 사용자가 정한 점검 시각(기본 17:00)에 깨어나서, 최근 식사 기록과 사용자 선호를 읽고
**알림(검토 카드)을 보낼지, 침묵할지 스스로 판단하는** 개인 에이전트입니다.
카드는 아이폰 기본 앱인 **단축어**의 알림으로 받아서, 새 앱을 깔 필요가 없습니다.
LangChain Personal Agent Hackathon 2026 출품용입니다.

> **현재 상태**
>
> - **동작하는 것:** 실제 모델(`openai:gpt-6-luna`)의 Deep Agents 판단, LangSmith 추적,
>   아이폰 단축어가 부르는 FastAPI `/check` 엔드포인트와 알림 표시(2026-12-20 실제 아이폰에서 확인).
> - **텍스트 기록(새로 추가):** `POST /log`가 텍스트로 보낸 식사(예: Siri에 말한 내용)를 로컬 파일에 저장하고,
>   `/check`에 `case: "live"`를 주면 그 실제 기록으로 점검합니다. 자동 테스트와 로컬 HTTP 호출로 확인했고, 아이폰에서는 아직 해 보지 않았습니다.
> - **가상 이벤트 재생:** 데모의 식사 기록, 사진, 점검 시각은 가상 시나리오 파일을 가상 시각 순서로 재생합니다.
>   건강 앱, 캘린더, 실제 사진 인식은 아직 연결하지 않았습니다.

## 빠른 실행 (오프라인, API 키 없이)

Python 3.11 이상이 필요합니다(Deep Agents 요구 사항).

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m calorie_buddy.demo          # 예제 데이터로 5개 케이스 재생, runs/<시각>/에 기록
python -m pytest -q                   # 테스트 42개 (항상 오프라인, API를 부르지 않음)
```

모델 설정이 없으면 **오프라인 대역 모델(실제 LLM 아님)** 로 돌아서, 심사위원이 키 없이도 전체 흐름을 재현할 수 있습니다.

## 실제 모델로 실행

```sh
cp .env.example .env                  # 값을 채우세요. .env는 .gitignore에 있습니다
set -a; source .env; set +a           # .env를 현재 셸에 불러오기
python -m calorie_buddy.demo
```

| 설정 | 쓰는 모델 |
| --- | --- |
| `CALORIE_BUDDY_MODEL=openai:gpt-6-luna` + `OPENAI_API_KEY` | OpenAI (아래 결과에 쓴 모델) |
| `CALORIE_BUDDY_MODEL=anthropic:claude-sonnet-5-5` + `ANTHROPIC_API_KEY` | Anthropic |
| `ANTHROPIC_API_KEY`만 있음 | `anthropic:claude-sonnet-5-5` (기본값) |
| 아무것도 없음, 또는 `CALORIE_BUDDY_MODEL=offline` | 오프라인 대역 |

`.env`는 커밋하지 말고, ZIP으로 제출할 때도 빼세요. `.gitignore`는 ZIP에는 적용되지 않습니다.

## 데모가 보여 주는 것

실제 모델 실행 결과(`openai:gpt-6-luna`, 2026-12-20):

| 케이스 | 입력 | 기대 결과 | 실제 모델 결과 |
| --- | --- | --- | --- |
| ① 검토 카드 | 최근 3일 기준 초과 + 오늘 점심 기록 + 떡볶이 양 미확인, 선호 "필요할 때 알려줘" | `notify` + 근거 끼니, 확인할 항목, 미확인 표시, 기록 없는 날, 가벼운 제안, 메뉴 3개 | `notify` |
| ② 선호 변경 | ①과 **같은 기록·같은 17시 이벤트**, 선호만 "주간 요약만" | `silent` | `silent` |
| ③ 하루 이탈 | 하루만 많이 먹은 주 | `silent` | `silent` |
| ④ 양 확인 보류 | 양이 애매한 만두 사진 → 같은 사진 재전송 → 답변 | 질문 1번, 답변 전 저장 0건, 답변 후 1건 | 동일 (Python 규칙, 모델 없음) |
| ⑤ 중복 미저장 | 저장된 만두 사진 재전송, 답변 재전송 | 기록 1건 유지 | 동일 (Python 규칙, 모델 없음) |
| (추가) 문구 검수 | 테스트 주입: 모델이 무엇을 쓰든 첫 `notify` 제출의 문구를 `submit_decision`이 "과식했네 / 굶자"로 바꿈 | 검수 거절 → 에이전트가 다시 제출 | 거절 1회 → 재제출 후 통과 |

각 케이스는 `runs/<시각>/<케이스>.jsonl`에 **입력, 참조 근거(도구가 돌려준 값), 실제 도구 호출, 결정, 이유, 카드**를 남깁니다.
거절된 초안에는 `injected: true`와 모델이 원래 쓴 문구가 함께 남습니다.

## Deep Agents가 실제로 하는 일 (점검 1회)

`create_deep_agent`로 만든 에이전트가 아래 도구를 직접 호출합니다(`calorie_buddy/agent.py`, `tools.py`).

1. `get_preferences` – 알림 방식(when_needed / weekly_only), 점검 시각, 목표 kcal, 패턴 기준, 하한선, 말투
2. `get_daily_summary(lookback_days)` – 끝난 날의 최종 집계와 오늘 점검 시각까지의 중간 집계
3. `get_recent_meals(days)` – 근거로 쓸 개별 끼니(meal_id)
4. 판단: 반복 패턴인지, 선호상 지금 말해야 하는지
5. (알림일 때만) `suggest_menus(max_kcal)` – 사용자가 실제로 먹었던 메뉴 중 남은 예산 안, 하한선 위
6. `submit_decision` – notify(검토 카드) 또는 silent(이유 포함). 검수에 걸리면 REJECTED를 받고 다시 제출합니다.

## Python이 맡는 확정 규칙 (`calorie_buddy/rules.py`, `photo.py`)

- 사진 중복 검사: 사진 파일 해시가 같으면 저장하지 않음
- 칼로리 조회: `data/food_db.csv`
- 날짜별 집계: 끝난 날과 오늘 중간 집계를 분리. **기록 없는 날은 0kcal이 아니라 `null`**
- 사진으로 모르는 양은 미확인으로 표시. 답변 전 사진은 확정 저장하지 않고, 질문은 한 번만
- 문구 검수: 탓하는 표현, 굶기·금지 같은 강한 제한 표현 거절
- 하한선 검수: 목표의 70% 아래로 내려가게 하는 메뉴·제안 거절

**알림/침묵 결정은 Python이 하지 않습니다.** `submit_decision`은 문구와 하한선만 검수하고,
결정 자체는 그대로 받습니다(테스트 `test_python_does_not_override_agent_decision`).

## 아이폰 (단축어 → `/log`, `/check`)

폰이 서버에 "할 말 있어?" 하고 묻는 방식(pull)이라, 푸시 서비스나 별도 앱이 필요 없습니다.

```
아이폰 단축어 (매일 점검 시각) ── POST /check ──▶ 노트북의 FastAPI ──▶ Deep Agents 점검
        ◀── {"notify": true,  "title": "...", "body": "..."}   → 단축어가 알림 표시
        ◀── {"notify": false, "title": "",    "body": ""}      → 단축어는 아무것도 안 함 (침묵)
```

1. 서버 실행 (`.env`에 `CALORIE_BUDDY_SERVER_TOKEN` 필요):
   ```sh
   set -a; source .env; set +a
   python -m calorie_buddy.server       # 0.0.0.0:8000
   ```
2. 아이폰을 같은 와이파이에 연결하고 Safari에서 `http://<노트북 IP>:8000/health` 확인
   (macOS에서는 `ipconfig getifaddr en0`으로 IP 확인)
3. 단축어 만들기:
   - **URL의 콘텐츠 가져오기 (Get Contents of URL)**: `http://<노트북 IP>:8000/check`, 방법 `POST`,
     헤더 `X-CalorieBuddy-Token: <토큰>`, 요청 본문 JSON `case` = `1_review_card`
   - **사전 값 가져오기 (Get Dictionary Value)**: URL의 콘텐츠에서 키 `body`
   - **만약 (If)** 사전 값 **값이 있음 (has any value)** → **알림 보기 (Show Notification)**: 사전 값
4. 선택: **자동화 → 특정 시간 → 17:00, 매일, 즉시 실행**

| `case` | 기록 | 선호 | 폰에서 기대 결과 |
| --- | --- | --- | --- |
| `1_review_card` | ①과 같음 | 필요할 때 알려줘 | 알림 |
| `2_pref_weekly_silent` | ①과 같음 | 주간 요약만 | 아무것도 안 뜸 |
| `3_one_off_silent` | 하루 이탈 | 필요할 때 알려줘 | 아무것도 안 뜸 |
| `live` | **`/log`로 쌓은 내 기록** | `CALORIE_BUDDY_PREFS` (기본: 필요할 때 알려줘) | 내 기록에 따라 다름 |

### 텍스트로 식사 기록하기 (`/log`)

```
"시리야, 먹은 거" → "떡볶이 김치 만두" → POST /log → live/meals.json에 저장 (답장 없음)
```

- 요청: `POST /log`, 같은 토큰 헤더, JSON `{"text": "떡볶이 김치 만두"}` (선택: `"at": "2027-02-04T12:30"`, 없으면 지금).
- 띄어쓰기나 쉼표로 메뉴를 나눕니다. `닭가슴살 샐러드`처럼 두 단어 메뉴를 먼저 맞춥니다.
  양은 1인분 기준입니다(`1인분`, 또는 DB에 양이 하나뿐이면 그 양).
- DB에 없거나 1인분 기준을 정할 수 없는 메뉴는 **kcal 미확인(0이 아님)** 으로 저장하고, 그때만 응답 `body`에 한 줄이 들어갑니다.
- 같은 문장을 같은 분에 다시 보내면(Siri 중복 실행 등) 기록이 늘지 않습니다.
- 단축어: **입력 요청 (Ask for Input)**(텍스트) → **URL의 콘텐츠 가져오기**(`/log`, POST, 토큰 헤더,
  JSON `text` = 제공된 입력) → **사전 값 가져오기** `body` → **만약** 값이 있음 → **알림 보기**.
  이름을 `먹은 거`로 지으면 Siri로 실행할 수 있습니다.
- 실제 기록으로 하루 점검을 하려면 `/check`의 JSON `case`를 `live`로 바꿉니다.

`GET /health`는 토큰 없이 됩니다. `POST /check`는 토큰이 없거나 틀리면 401,
서버에 토큰이 설정되지 않았으면 503을 돌려줍니다.

## LangSmith 추적

`.env`에 LangSmith 변수를 설정합니다(`.env.example` 참고). 케이스 하나가 trace 하나가 됩니다.

```
case:1_review_card
  event:photo            (Python 사진 흐름)
  event:daily_check
    daily_check_agent    (Deep Agents 실행: 모델 ↔ 도구 호출)
  event:photo
```

아이폰에서 부른 점검과 기록은 `case:shortcut:<case>`, `case:live`, `log:text`로 남습니다. `LANGSMITH_AGENT_ID`와
`LANGSMITH_AGENT_ENVIRONMENT`를 쓸 때는 `LANGSMITH_PROJECT`를 비워 두세요.
둘 다 설정하면 LangSmith SDK(0.18.0)가 아무것도 추적하지 않습니다. 테스트는 항상 추적을 끄고 돕니다.

## 재생과 실제 사용의 차이

| | 지금 | 다음 단계 |
| --- | --- | --- |
| 점검 시각 | 시나리오의 가상 시각, 선호의 `check_time`에 점검 자동 삽입 | 아이폰 단축어 자동화 (지금도 되지만 `/check`는 고정 시나리오를 재생) |
| 식사 기록 | 가상 시나리오 파일(데모), 또는 `/log`로 쌓은 내 텍스트 기록(`case: live`) | 단축어가 보내는 사진과 건강 앱 섭취량 |
| 사진 인식 | 시나리오에 적힌 인식 결과(`vision`), 사진 파일은 자리표시용 바이트 | 비전 모델 |
| 판단 모델 | `CALORIE_BUDDY_MODEL`의 실제 모델, 없으면 오프라인 대역 | – |
| 칼로리 DB | 예제 근사값 24개 | 식약처 식품영양성분 DB |

**오프라인 대역 모델에 대해:** 키 없이도 Deep Agents 그래프와 실제 도구 호출이 끝까지 돌도록 만든 대역입니다.
도구가 돌려준 값을 읽고 시스템 프롬프트의 기준대로 결정하지만, **LLM의 판단이 아닙니다.**
기록에는 항상 `model: "offline-stub(실제 LLM 아님)"`으로 남습니다.

## 알려진 한계

- 실제 모델 결과는 모델 하나(`gpt-6-luna`)로 몇 번 실행한 것입니다. LLM 특성상 실행마다 문구, 경우에 따라 판단도 달라질 수 있습니다.
- 건강 앱, Siri, 캘린더 연동과 실제 사진 인식은 없습니다.
- 텍스트 기록은 메뉴 이름만 알아듣습니다. "반 인분" 같은 양 표현이나 개수는 처리하지 않고, `food_db.csv`의
  메뉴 24개만 kcal이 붙습니다. 사진과 건강 앱 섭취량은 아직 서버가 받지 않습니다.
- 노트북이 켜져 있고 폰에서 접속할 수 있어야 하며(같은 와이파이), 로컬 네트워크의 평문 HTTP를
  공유 토큰 하나로만 보호합니다. 기록은 로컬 JSON 파일에 저장됩니다.
- `food_db.csv`의 kcal은 예제용 근사값입니다.
- 패턴 기준(최근 4일 중 기준 초과 3일 등)은 선호 파일의 값이며 사용자마다 조정해야 합니다.
- 데이터는 모두 가상입니다. 개인 기록이나 API 키는 저장소에 없습니다.

## 구조

```
calorie_buddy/
  agent.py       Deep Agents 구성, 시스템 프롬프트, 검토 카드 조립
  tools.py       에이전트 도구(읽기 4개 + 문구 검수가 있는 결정 제출)
  rules.py       확정 규칙(집계, 중복, 문구·하한선 검수)
  photo.py       사진 입력·질문·저장 흐름
  store.py       식사 기록 저장소
  replay.py      가상 이벤트 재생 (+ 케이스·이벤트별 LangSmith span)
  notify.py      검토 카드 → 알림 제목·본문
  textlog.py     텍스트 식사 기록(메뉴 나누기, 1인분 kcal, 모르는 메뉴는 미확인)
  server.py      아이폰 단축어용 FastAPI 서버 (/health, /log, /check)
  stub_model.py  오프라인 대역 모델(실제 LLM 아님)
  demo.py        한 명령 데모
data/            예제 데이터(선호, 시나리오, 음식 DB, 자리표시 사진)
runs/20261220-193313/  실제 모델(openai:gpt-6-luna) 실행 기록, 케이스별 JSONL
tests/           pytest 42개
live/            /log로 쌓은 내 실제 식사 기록 (.gitignore)
.env.example     환경 변수 목록(값 없음)
```
