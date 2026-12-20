<a id="readme-top"></a>

[![Python][python-shield]][python-url]
[![Last commit][commit-shield]][commit-url]
[![Issues][issues-shield]][issues-url]
[![MIT License][license-shield]][license-url]

<br />
<div align="center">
  <h1 align="center">🍱 칼로리버디 (Calorie Buddie)</h1>

  <p align="center">
    식사에 대해 <strong>언제 말하고 언제 침묵할지</strong> 스스로 판단하는 개인 에이전트
    <br />
    LangChain Personal Agent Hackathon 2026 출품작 · Deep Agents로 만들었습니다.
    <br />
    <br />
    <a href="README.md">English</a>
    &middot;
    <a href="#사용법">데모 실행</a>
    &middot;
    <a href="https://github.com/mjlee0914/calorie-buddie/issues/new">버그 제보</a>
    &middot;
    <a href="https://github.com/mjlee0914/calorie-buddie/issues/new">기능 제안</a>
  </p>
</div>

<details>
  <summary>목차</summary>
  <ol>
    <li>
      <a href="#프로젝트-소개">프로젝트 소개</a>
      <ul>
        <li><a href="#주요-기능">주요 기능</a></li>
        <li><a href="#현재-상태">현재 상태</a></li>
        <li><a href="#사용-기술">사용 기술</a></li>
      </ul>
    </li>
    <li>
      <a href="#동작-방식">동작 방식</a>
      <ul>
        <li><a href="#구성도">구성도</a></li>
        <li><a href="#deep-agents가-하는-일">Deep Agents가 하는 일</a></li>
        <li><a href="#python이-맡는-확정-규칙">Python이 맡는 확정 규칙</a></li>
      </ul>
    </li>
    <li>
      <a href="#시작하기">시작하기</a>
      <ul>
        <li><a href="#준비물">준비물</a></li>
        <li><a href="#설치">설치</a></li>
      </ul>
    </li>
    <li>
      <a href="#사용법">사용법</a>
      <ul>
        <li><a href="#1-오프라인-데모">오프라인 데모</a></li>
        <li><a href="#2-실제-모델">실제 모델</a></li>
        <li><a href="#3-아이폰-단축어">아이폰 단축어</a></li>
        <li><a href="#4-langsmith-추적">LangSmith 추적</a></li>
      </ul>
    </li>
    <li><a href="#데모-결과">데모 결과</a></li>
    <li><a href="#로드맵">로드맵</a></li>
    <li><a href="#알려진-한계">알려진 한계</a></li>
    <li><a href="#프로젝트-구조">프로젝트 구조</a></li>
    <li><a href="#기여하기">기여하기</a></li>
    <li><a href="#라이선스">라이선스</a></li>
    <li><a href="#연락처">연락처</a></li>
    <li><a href="#감사의-말">감사의 말</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->

## 프로젝트 소개

칼로리를 세는 건 쉽습니다. 어려운 건 **언제 한마디 할지** 정하는 일입니다.

칼로리버디는 하루 한 번 사용자가 정한 점검 시각(기본 17:00)에 깨어나서, 도구로 최근 식사 기록과
사용자 선호를 읽고 **검토 카드를 보낼지, 침묵할지 스스로 판단합니다.** 끼니마다 잔소리하지 않고,
하루 많이 먹은 날은 넘어가며, 패턴이 반복되고 사용자 선호가 원할 때만 말합니다.

카드는 아이폰 기본 앱인 **단축어**의 알림으로 받아서 새 앱을 깔 필요가 없습니다.
식사는 텍스트로 기록합니다(예: Siri에 말하기).

### 주요 기능

- **스스로 판단:** Deep Agents가 근거를 읽고 `notify` / `silent`를 고릅니다. Python은 이 결정을 내리지 않습니다.
- **침묵도 기능:** 하루 이탈, 중복 사진, "주간 요약만" 선호는 모두 침묵으로 끝납니다.
- **개인화:** 같은 기록, 같은 점검이라도 "필요할 때 알려줘"면 카드, "주간 요약만"이면 침묵입니다.
- **정직한 숫자:** 기록 없는 날은 0kcal이 아니라 `null`이고, 모르는 양·메뉴는 추측하지 않고 미확인으로 표시합니다.
- **탓하지 않기:** 문구 검수가 탓하는 표현("과식했네")과 강한 제한("굶자")을 거절하고, 에이전트가 다시 씁니다.
- **추적 가능:** 입력, 도구 호출, 결정, 이유가 모두 JSONL과 LangSmith에 남습니다.

### 현재 상태

| 부분                                              | 상태                                                               |
| ------------------------------------------------- | ------------------------------------------------------------------ |
| 실제 모델(`openai:gpt-6-luna`)의 Deep Agents 판단 | ✅ 동작 (2026-12-20 실행)                                          |
| LangSmith 추적                                    | ✅ 동작                                                            |
| 단축어 → `POST /check` 아이폰 알림                | ✅ 실제 아이폰에서 확인 (2026-12-20)                               |
| 단축어 → `POST /log` 텍스트 식사 기록             | ✅ 실제 아이폰에서 확인 (2026-12-20)                               |
| 실제 기록으로 하루 점검 (`case: "live"`)          | ✅ 자동 테스트와 로컬 HTTP 호출로 확인, 아이폰에서는 아직 안 해 봄 |
| 데모 데이터                                       | 가상 시나리오를 가상 시각 순서로 재생                              |
| 사진 인식, 건강 앱, 캘린더                        | ❌ 아직 연결 안 됨                                                 |

### 사용 기술

[![Python][python-badge]][python-url]
[![Deep Agents][deepagents-badge]][deepagents-url]
[![LangSmith][langsmith-badge]][langsmith-url]
[![FastAPI][fastapi-badge]][fastapi-url]
[![OpenAI][openai-badge]][openai-url]
[![iOS Shortcuts][shortcuts-badge]][shortcuts-url]
[![pytest][pytest-badge]][pytest-url]

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- HOW IT WORKS -->

## 동작 방식

### 구성도

폰이 서버에 "할 말 있어?" 하고 묻는 방식(pull)이라, 푸시 서비스나 별도 앱이 필요 없습니다.

```
점심    아이폰 단축어 ("시리야, 먹은 거" → "떡볶이 순대") ── POST /log ──▶ 저장, 답장 없음
17:00   아이폰 단축어 자동화 ── POST /check ──▶ FastAPI ──▶ Deep Agents 하루 점검
            ◀── {"notify": true,  "title": "...", "body": "..."}   → 알림 표시
            ◀── {"notify": false, "title": "",    "body": ""}      → 아무것도 안 함 (침묵)
```

### Deep Agents가 하는 일

`create_deep_agent`로 만든 에이전트가 아래 도구를 직접 호출합니다
(`calorie_buddy/agent.py`, `calorie_buddy/tools.py`).

1. `get_preferences` – 알림 방식(`when_needed` / `weekly_only`), 점검 시각, 목표 kcal, 패턴 기준, 하한선, 말투
2. `get_daily_summary(lookback_days)` – 끝난 날의 최종 집계와 오늘 점검 시각까지의 중간 집계
3. `get_recent_meals(days)` – 근거로 쓸 개별 끼니(`meal_id`)
4. 판단 – 반복 패턴인지, 선호상 지금 말해야 하는지
5. (알림일 때만) `suggest_menus(max_kcal)` – 양·무게가 붙은 저녁 단품 3개.
   **먹어 본 메뉴 / 다이어트 메뉴 / 맛있는 메뉴** 한 칸씩(예: `다이어트 메뉴: 포케 1그릇(약 350g) 450kcal`), 한 끼로 하한선을 못 채우면 `below_floor`
6. `submit_decision` – `notify`(검토 카드) 또는 `silent`(이유 포함). 검수에 걸리면 `REJECTED`를 받고 다시 제출합니다.

### Python이 맡는 확정 규칙

`calorie_buddy/rules.py`, `photo.py`, `textlog.py`:

- 사진 중복 검사: 사진 파일 해시가 같으면 저장하지 않음
- 칼로리 조회: `data/food_db.csv`
- 날짜별 집계: 끝난 날과 오늘 중간 집계를 분리. **기록 없는 날은 0kcal이 아니라 `null`**
- 사진으로 모르는 양은 미확인으로 표시. 답변 전 사진은 확정 저장하지 않고, 질문은 한 번만
- 텍스트 기록: 띄어쓰기나 쉼표로 메뉴를 나눔(두 단어 메뉴 먼저). 메뉴 뒤의 양(`떡볶이 반 인분`, `김밥 2줄`, `치킨 한 마리`,
  `떡볶이 2`)을 읽어 DB의 같은 단위로 비례 계산하고, 양이 없으면 1인분.
  DB에 인분이 없는 메뉴의 `N인분`은 기본 1회분(`공깃밥 1인분` = 1공기). DB에 없는 단위(`김밥 2개`)나 뜻이 갈리는
  숫자(`치킨 2`)는 추측하지 않고 kcal 미확인. 모르는 메뉴도 kcal 미확인, 같은 문장을 같은 분에 다시 보내면 한 번만 저장.
  괄호 메모는 무시하고, 메뉴 뒤의 `~맛`은 그 메뉴의 맛으로 기록(`포카칩 황치즈맛`)
- 문구 검수: 탓하는 표현, 굶기·금지 같은 강한 제한 표현 거절
- 저녁 메뉴: 한 끼 몫(목표 ÷ 3) 이하의 단품만, 곁들임·음료·과자와 오늘 먹은 메뉴는 뺌.
  먹어 본 / 다이어트 / 맛있는(`food_db.csv`의 `style` 열) 칸마다 하나씩, 칸끼리 겹치지 않게 날짜를 seed로 골라서
  같은 날은 같은 결과, 날이 바뀌면 다른 메뉴. 맞는 메뉴가 없는 칸은 비움
- 하한선 검수(하루 전체 기준, 목표의 70%): 한 끼로 부족분을 채울 수 있으면 그보다 작은 메뉴를 거절하고,
  못 채우면(`below_floor`) 메뉴는 허용하되 '가볍게/줄여' 같은 덜 먹자는 제안을 거절해서 든든하게 먹자는 쪽으로 쓰게 함

**알림/침묵 결정은 Python이 하지 않습니다.** `submit_decision`은 문구와 하한선만 검수하고,
에이전트의 결정은 그대로 받습니다(테스트 `test_python_does_not_override_agent_decision`).

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- GETTING STARTED -->

## 시작하기

### 준비물

- Python 3.11 이상 (Deep Agents 요구 사항)
- 선택: 실제 모델 판단용 OpenAI 또는 Anthropic API 키
- 선택: 추적용 LangSmith API 키
- 선택: 알림·기록용 아이폰 (노트북과 같은 와이파이)

### 설치

1. 저장소 받기
   ```sh
   git clone https://github.com/mjlee0914/calorie-buddie.git
   cd calorie-buddie
   ```
2. 가상환경을 만들고 의존성 설치
   ```sh
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. (선택) 템플릿으로 `.env`를 만들고 값 채우기
   ```sh
   cp .env.example .env
   ```
   비워 두면 모두 오프라인 대역 모델로 돕니다.
   **`.env`는 커밋하지 말고 ZIP 제출에도 넣지 마세요** (`.gitignore`는 ZIP에는 적용되지 않습니다).

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- USAGE -->

## 사용법

### 1. 오프라인 데모

API 키 없이 돌아갑니다.

```sh
python -m calorie_buddy.demo          # 예제 데이터로 5개 케이스 재생, runs/<시각>/에 기록
python -m pytest -q                   # 테스트 64개 (항상 오프라인, API를 부르지 않음)
```

모델 설정이 없으면 **오프라인 대역 모델(실제 LLM 아님)** 로 돌아서, 심사위원이 키 없이도 전체 흐름을 재현할 수 있습니다.
도구가 돌려준 값을 읽고 시스템 프롬프트의 기준대로 결정하지만 LLM의 판단은 아니며,
기록에는 항상 `model: "offline-stub(실제 LLM 아님)"`으로 남습니다.

### 2. 실제 모델

```sh
set -a; source .env; set +a           # .env를 현재 셸에 불러오기
python -m calorie_buddy.demo
```

| 설정                                                                    | 쓰는 모델                              |
| ----------------------------------------------------------------------- | -------------------------------------- |
| `CALORIE_BUDDY_MODEL=openai:gpt-6-luna` + `OPENAI_API_KEY`              | OpenAI (아래 결과에 쓴 모델)           |
| `CALORIE_BUDDY_MODEL=anthropic:claude-sonnet-5-5` + `ANTHROPIC_API_KEY` | Anthropic                              |
| `ANTHROPIC_API_KEY`만 있음                                              | `anthropic:claude-sonnet-5-5` (기본값) |
| 아무것도 없음, 또는 `CALORIE_BUDDY_MODEL=offline`                       | 오프라인 대역                          |

### 3. 아이폰 단축어

1. 서버 실행 (`.env`에 `CALORIE_BUDDY_SERVER_TOKEN` 필요):
   ```sh
   set -a; source .env; set +a
   python -m calorie_buddy.server       # 0.0.0.0:8000
   ```
2. 아이폰을 같은 와이파이에 연결하고 Safari에서 `http://<노트북 IP>:8000/health` 확인
   (macOS에서는 `ipconfig getifaddr en0`으로 IP 확인)
3. 단축어 두 개를 만듭니다. 둘 다 헤더 `X-CalorieBuddy-Token: <토큰>`을 보냅니다.

**식사 기록 (`/log`)** — 먹을 때마다 실행합니다. 이름을 `먹은 거`처럼 지으면 Siri로 부를 수 있습니다.

- **입력 요청 (Ask for Input)**(텍스트) → **URL의 콘텐츠 가져오기 (Get Contents of URL)** `http://<노트북 IP>:8000/log`,
  POST, JSON `text` = 제공된 입력 → **사전 값 가져오기 (Get Dictionary Value)** `body` →
  **만약 (If)** 값이 있음 → **알림 보기 (Show Notification)**
- 평범한 식사는 조용히 저장됩니다. DB에 없거나 양이 애매한 메뉴만 응답 `body`에 한 줄이 들어가고,
  kcal 미확인(0이 아님)으로 저장됩니다.
- 메뉴 이름은 `data/food_db.csv`의 이름과 같아야 합니다(예: `떡볶이`, `김밥`). 메뉴 뒤에 양을 붙일 수 있습니다:
  `떡볶이 반 인분 순대`, `김밥 2줄`, `만두 두 인분`, `피자 4조각`.
- 기록은 `live/meals.json`에 저장됩니다(.gitignore).

**자주 먹는 메뉴로 기록 (`/menus/frequent`)** — 전에 기록한 메뉴는 타이핑 없이 눌러서 기록합니다.

- **URL의 콘텐츠 가져오기** `http://<노트북 IP>:8000/menus/frequent` (GET) → **사전 값 가져오기** `items` →
  **목록에서 선택 (Choose from List)** (여러 개 선택) → **텍스트 결합 (Combine Text)** 구분자 `, ` →
  **URL의 콘텐츠 가져오기** `http://<노트북 IP>:8000/log`, POST, JSON `text` = 결합된 텍스트
- 목록은 내 기록에서 만듭니다: 메뉴 + 양(+ 맛), 많이 먹은 순, 같으면 최근 순(예: `황태국 1인분`,
  `포카칩 1봉지 황치즈맛`). kcal을 모르는 항목은 빠집니다. 각 항목은 `/log`가 같은 메뉴·양으로 다시 읽는 형식입니다.

**선택: 기록 알람** — 서버 변경 없이, 정해진 시간에 `/log` 단축어를 열어 주기만 합니다.
에이전트는 여전히 하루 점검 때만 말하므로, 이 알람은 기록을 깜빡하지 않게 돕는 것이지 식사를 판단하지 않습니다.

1. 단축어 → **자동화 (Automation)** → **+** → **특정 시간 (Time of Day)** → 예: 13:00, 매일
2. **확인 후 실행 (Run After Confirmation)** 선택: 실행할지 묻는 알림이 뜨고, 누르면 입력 창이 열립니다.
   넘기면 아무것도 기록되지 않습니다. (**즉시 실행**은 입력을 받는 단축어와 잘 맞지 않을 수 있고,
   실제 아이폰에서 확인하지는 않았습니다.)
3. 실행할 단축어로 `/log` 단축어(예: "먹은 거")를 고릅니다.
4. 저녁(예: 20:00)도 같은 방법으로 만듭니다. 알람이 필요 없을 때는 자동화를 끄면 됩니다.

**하루 점검 (`/check`)** — **자동화 → 특정 시간 → 17:00, 매일, 즉시 실행**으로 돌립니다.

- **URL의 콘텐츠 가져오기** `http://<노트북 IP>:8000/check`, POST, JSON `case` = 아래 값 중 하나 →
  **사전 값 가져오기** `body` → **만약** 값이 있음 → **알림 보기**
- 알림에는 에이전트 문구 다음에 오늘 지금까지의 합계와 목표, 음식별 kcal(예: `오늘 지금까지 980kcal / 목표 1800kcal`,
  `• 제육덮밥 1인분 800kcal`), 확인할 항목, 제안, 저녁 메뉴가 나옵니다. 이 부분은 Python이 쓰므로 실행마다 같습니다.

| `case`                 | 기록                      | 선호                                           | 폰에서 기대 결과    |
| ---------------------- | ------------------------- | ---------------------------------------------- | ------------------- |
| `live`                 | **`/log`로 쌓은 내 기록** | `CALORIE_BUDDY_PREFS` (기본: 필요할 때 알려줘) | 내 기록에 따라 다름 |
| `1_review_card`        | 예제                      | 필요할 때 알려줘                               | 알림                |
| `2_pref_weekly_silent` | 위와 같음                 | 주간 요약만                                    | 아무것도 안 뜸      |
| `3_one_off_silent`     | 예제(하루 이탈)           | 필요할 때 알려줘                               | 아무것도 안 뜸      |

`GET /health`는 토큰 없이 됩니다. 나머지는 토큰이 없거나 틀리면 401, 서버에 토큰이 설정되지 않았으면
503을 돌려줍니다. `at`(ISO 시각, 예: `2027-02-04T17:00`)을 주면 `/log`와 `case: "live"`의 "지금"을 바꿀 수 있습니다.

### 4. LangSmith 추적

`.env`에 LangSmith 변수를 설정합니다(`.env.example` 참고). 데모 케이스 하나가 trace 하나가 됩니다.

```
case:1_review_card
  event:photo            (Python 사진 흐름)
  event:daily_check
    daily_check_agent    (Deep Agents 실행: 모델 ↔ 도구 호출)
  event:photo
```

아이폰에서 부른 점검과 기록은 `case:shortcut:<case>`, `case:live`, `log:text`로 남습니다.
`LANGSMITH_AGENT_ID`와 `LANGSMITH_AGENT_ENVIRONMENT`를 쓸 때는 `LANGSMITH_PROJECT`를 비워 두세요.
둘 다 설정하면 LangSmith SDK(0.18.0)가 아무것도 추적하지 않습니다. 테스트는 항상 추적을 끄고 돕니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- DEMO RESULTS -->

## 데모 결과

실제 모델 실행 결과(`openai:gpt-6-luna`, 2026-12-20). 기록은
[`runs/20261220-230737/`](runs/20261220-230737/)에 있습니다.

| 케이스           | 입력                                                                                           | 기대 결과                                                                           | 실제 모델 결과                |
| ---------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | ----------------------------- |
| ① 검토 카드      | 최근 3일 기준 초과 + 오늘 점심 기록 + 떡볶이 양 미확인, 선호 "필요할 때 알려줘"                | `notify` + 근거 끼니, 확인할 항목, 미확인 표시, 기록 없는 날, 가벼운 제안, 메뉴 3개 | `notify`                      |
| ② 선호 변경      | ①과 **같은 기록·같은 17시 이벤트**, 선호만 "주간 요약만"                                       | `silent`                                                                            | `silent`                      |
| ③ 하루 이탈      | 하루만 많이 먹은 주                                                                            | `silent`                                                                            | `silent`                      |
| ④ 양 확인 보류   | 양이 애매한 만두 사진 → 같은 사진 재전송 → 답변                                                | 질문 1번, 답변 전 저장 0건, 답변 후 1건                                             | 동일 (Python 규칙, 모델 없음) |
| ⑤ 중복 미저장    | 저장된 만두 사진 재전송, 답변 재전송                                                           | 기록 1건 유지                                                                       | 동일 (Python 규칙, 모델 없음) |
| (추가) 문구 검수 | 테스트 주입: 모델이 무엇을 쓰든 첫 `notify` 제출의 문구를 `submit_decision`이 금지 문구로 바꿈 | 검수 거절 → 에이전트가 다시 제출                                                    | 거절 1회 → 재제출 후 통과     |

각 케이스는 **입력, 참조 근거(도구가 돌려준 값), 실제 도구 호출, 결정, 이유, 카드**를 남깁니다.
거절된 초안에는 `injected: true`와 모델이 원래 쓴 문구가 함께 남습니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- ROADMAP -->

## 로드맵

- [x] 읽기 도구와 검수가 있는 결정 제출로 구성한 Deep Agents 하루 점검
- [x] Python 확정 규칙 (집계, 중복, 문구·하한선 검수)
- [x] JSONL 실행 기록이 남는 가상 이벤트 재생 데모
- [x] 케이스·이벤트별 LangSmith 추적
- [x] 단축어로 아이폰 알림 (`/check`)
- [x] 텍스트 식사 기록(`/log`)과 실제 기록으로 점검(`case: "live"`)
- [x] 먹어 본 / 다이어트 / 맛있는 메뉴 3칸, 양·무게 표시, 하한선 아래인 날의 '든든하게' 제안 (점심을 가볍게 먹은 날 무거운 단품만 제안하던 문제)
- [x] 텍스트 기록의 양·개수 표현 (예: `반 인분`, `2줄`, `두 인분`)
- [ ] 비전 모델로 사진 기록
- [ ] 단축어로 건강 앱 섭취량 받기 (사용자 승인 후에만 기록)
- [ ] 예제 33개 대신 식약처 식품영양성분 DB
- [ ] 캘린더를 고려한 점검 (예: 저녁 약속)

더 보기: [열린 이슈](https://github.com/mjlee0914/calorie-buddie/issues)

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- KNOWN LIMITATIONS -->

## 알려진 한계

- 실제 모델 결과는 모델 하나(`gpt-6-luna`)로 몇 번 실행한 것입니다. LLM 특성상 실행마다 문구, 경우에 따라 판단도 달라질 수 있습니다.
- 건강 앱, 캘린더 연동과 실제 사진 인식은 없습니다. 데모 사진은 자리표시용 바이트이고, 인식 결과는 시나리오에 적혀 있습니다.
- 텍스트 기록은 메뉴 이름과 그 뒤의 간단한 양(한~다섯 또는 숫자, `반`, 인분·줄·개·봉지·조각·마리 같은 단위)만 알아듣습니다.
  "떡볶이를 조금 먹었어" 같은 자유 문장은 모르고, `food_db.csv`의 33개 항목만 kcal이 붙습니다(예제용 근사값).
- 노트북이 켜져 있고 폰에서 접속할 수 있어야 하며(같은 와이파이), 로컬 네트워크의 평문 HTTP를
  공유 토큰 하나로만 보호합니다. 기록은 로컬 JSON 파일에 저장됩니다.
- 패턴 기준(최근 4일 중 기준 초과 3일 등)은 선호 파일의 값이며 사용자마다 조정해야 합니다.
- 데모 데이터는 모두 가상입니다. 개인 식사 기록이나 API 키는 저장소에 없습니다.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- PROJECT STRUCTURE -->

## 프로젝트 구조

```
calorie_buddy/
  agent.py       Deep Agents 구성, 시스템 프롬프트, 검토 카드 조립
  tools.py       에이전트 도구(읽기 4개 + 문구 검수가 있는 결정 제출)
  rules.py       확정 규칙(집계, 중복, 문구·하한선 검수)
  photo.py       사진 입력·질문·저장 흐름
  textlog.py     텍스트 식사 기록(메뉴 나누기, 양 읽기, 모르는 메뉴·단위는 미확인)
  store.py       식사 기록 저장소(메모리 또는 JSON 파일)
  replay.py      가상 이벤트 재생 (+ 케이스·이벤트별 LangSmith span)
  notify.py      검토 카드 → 알림 제목·본문
  server.py      아이폰 단축어용 FastAPI 서버 (/health, /log, /menus/frequent, /check)
  stub_model.py  오프라인 대역 모델(실제 LLM 아님)
  demo.py        한 명령 데모
data/            예제 데이터(선호, 시나리오, 음식 DB, 자리표시 사진)
runs/20261220-230737/  실제 모델(openai:gpt-6-luna) 실행 기록, 케이스별 JSONL
tests/           pytest 64개
live/            /log로 쌓은 내 실제 식사 기록 (.gitignore)
.env.example     환경 변수 목록(값 없음)
```

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- CONTRIBUTING -->

## 기여하기

해커톤 프로젝트입니다. 버그 제보와 아이디어는 [이슈](https://github.com/mjlee0914/calorie-buddie/issues)로 남겨 주세요.
Pull request 전에는 `python -m pytest -q`를 돌리고, 오프라인 데모가 API 키 없이 재현되도록 유지해 주세요.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- LICENSE -->

## 라이선스

MIT 라이선스로 배포합니다. 자세한 내용은 [`LICENSE`](LICENSE)를 보세요.

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- CONTACT -->

## 연락처

GitHub: [mjlee0914](https://github.com/mjlee0914)

프로젝트 링크: [https://github.com/mjlee0914/calorie-buddie](https://github.com/mjlee0914/calorie-buddie)

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- ACKNOWLEDGMENTS -->

## 감사의 말

- [2026 LangChain Personal Agent Hackathon](https://aifactory.space/ko/competitions/9326) (LangChain KR, AIFactory)
- [Deep Agents](https://github.com/langchain-ai/deepagents), [LangSmith](https://smith.langchain.com)
- [FastAPI](https://fastapi.tiangolo.com)
- [Shields.io](https://shields.io)
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

<p align="right">(<a href="#readme-top">맨 위로</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->

[python-shield]: https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white
[commit-shield]: https://img.shields.io/github/last-commit/mjlee0914/calorie-buddie?style=for-the-badge
[commit-url]: https://github.com/mjlee0914/calorie-buddie/commits/main
[issues-shield]: https://img.shields.io/github/issues/mjlee0914/calorie-buddie?style=for-the-badge
[issues-url]: https://github.com/mjlee0914/calorie-buddie/issues
[license-shield]: https://img.shields.io/github/license/mjlee0914/calorie-buddie?style=for-the-badge
[license-url]: https://github.com/mjlee0914/calorie-buddie/blob/main/LICENSE
[python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org
[deepagents-badge]: https://img.shields.io/badge/Deep%20Agents-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white
[deepagents-url]: https://github.com/langchain-ai/deepagents
[langsmith-badge]: https://img.shields.io/badge/LangSmith-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white
[langsmith-url]: https://smith.langchain.com
[fastapi-badge]: https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white
[fastapi-url]: https://fastapi.tiangolo.com
[openai-badge]: https://img.shields.io/badge/OpenAI-412991?style=for-the-badge&logo=openai&logoColor=white
[openai-url]: https://platform.openai.com
[shortcuts-badge]: https://img.shields.io/badge/iOS%20Shortcuts-000000?style=for-the-badge&logo=apple&logoColor=white
[shortcuts-url]: https://support.apple.com/guide/shortcuts/welcome/ios
[pytest-badge]: https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white
[pytest-url]: https://docs.pytest.org
