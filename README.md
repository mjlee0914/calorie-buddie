<a id="readme-top"></a>

[![Python][python-shield]][python-url]
[![Last commit][commit-shield]][commit-url]
[![Issues][issues-shield]][issues-url]
[![MIT License][license-shield]][license-url]

<br />
<div align="center">
  <h1 align="center">🍱 Calorie Buddie</h1>

  <p align="center">
    A personal agent that decides <strong>when to speak and when to stay silent</strong> about your meals.
    <br />
    Built with Deep Agents for the LangChain Personal Agent Hackathon 2026.
    <br />
    <br />
    <a href="README_KO.md">한국어</a>
    &middot;
    <a href="#usage">Run the demo</a>
    &middot;
    <a href="https://github.com/mjlee0914/calorie-buddie/issues/new">Report Bug</a>
    &middot;
    <a href="https://github.com/mjlee0914/calorie-buddie/issues/new">Request Feature</a>
  </p>
</div>

<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#key-features">Key Features</a></li>
        <li><a href="#current-status">Current Status</a></li>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#how-it-works">How It Works</a>
      <ul>
        <li><a href="#architecture">Architecture</a></li>
        <li><a href="#what-deep-agents-does">What Deep Agents Does</a></li>
        <li><a href="#fixed-rules-owned-by-python">Fixed Rules Owned by Python</a></li>
      </ul>
    </li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li>
      <a href="#usage">Usage</a>
      <ul>
        <li><a href="#1-offline-demo-no-api-key">Offline demo</a></li>
        <li><a href="#2-real-model">Real model</a></li>
        <li><a href="#3-iphone-shortcuts">iPhone Shortcuts</a></li>
        <li><a href="#4-langsmith-tracing">LangSmith tracing</a></li>
      </ul>
    </li>
    <li><a href="#demo-results">Demo Results</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#known-limitations">Known Limitations</a></li>
    <li><a href="#project-structure">Project Structure</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->
## About The Project

Counting calories is easy. Knowing **when to say something** is the hard part.

Calorie Buddie wakes up once a day at the user's check-in time (17:00 by default), reads recent
meal logs and the user's preferences with tools, and decides for itself whether to send a
**review card** or stay silent. It does not nag after every meal, it ignores a single heavy day,
and it speaks only when a pattern repeats and the user's preference calls for it.

The card arrives as a notification from **iPhone Shortcuts**, a built-in app, so the user does not
install anything new. Meals are logged by text, for example by dictating to Siri.

### Key Features

- **Decides on its own:** Deep Agents reads the evidence and chooses `notify` or `silent`.
  Python never makes that call.
- **Silence is a feature:** one heavy day, duplicate photos, and "weekly summary only"
  preferences all lead to silence.
- **Personalized:** the same logs and the same check produce a card for "notify me when needed"
  and silence for "weekly summary only".
- **Honest numbers:** a day with no logs is `null`, not 0 kcal; unknown portions and menus are
  marked unconfirmed instead of guessed.
- **No blaming:** the wording review rejects blaming language ("you overate") and strong
  restrictions ("starve yourself"), and the agent rewrites.
- **Traceable:** every input, tool call, decision, and reason is recorded in JSONL and LangSmith.

### Current Status

| Part | Status |
| --- | --- |
| Deep Agents decisions with a real model (`openai:gpt-6-luna`) | ✅ Working (run on 2026-12-20) |
| LangSmith tracing | ✅ Working |
| iPhone notification via Shortcuts → `POST /check` | ✅ Tested on a real iPhone (2026-12-20) |
| Text meal logging via Shortcuts → `POST /log` | ✅ Tested on a real iPhone (2026-12-20) |
| Daily check on real logs (`case: "live"`) | ✅ Automated tests and local HTTP calls; not yet run from the iPhone |
| Demo data | Fictional scenarios replayed in virtual time |
| Photo recognition, Health app, calendar | ❌ Not connected yet |

### Built With

[![Python][python-badge]][python-url]
[![Deep Agents][deepagents-badge]][deepagents-url]
[![LangSmith][langsmith-badge]][langsmith-url]
[![FastAPI][fastapi-badge]][fastapi-url]
[![OpenAI][openai-badge]][openai-url]
[![iOS Shortcuts][shortcuts-badge]][shortcuts-url]
[![pytest][pytest-badge]][pytest-url]

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- HOW IT WORKS -->
## How It Works

### Architecture

The phone asks the server whether there is anything to say (pull). No push service or extra app is needed.

```
Lunch   iPhone Shortcut ("Hey Siri, What I Ate" → "떡볶이 순대") ── POST /log ──▶ saved, no reply
17:00   iPhone Shortcut automation ── POST /check ──▶ FastAPI ──▶ Deep Agents daily check
            ◀── {"notify": true,  "title": "...", "body": "..."}   → shows a notification
            ◀── {"notify": false, "title": "",    "body": ""}      → does nothing (silence)
```

### What Deep Agents Does

The agent built with `create_deep_agent` calls these tools itself
(`calorie_buddy/agent.py`, `calorie_buddy/tools.py`):

1. `get_preferences` – notification mode (`when_needed` / `weekly_only`), check time, calorie
   goal, pattern threshold, minimum threshold, tone
2. `get_daily_summary(lookback_days)` – final totals for completed days and a partial total for
   today up to the check time
3. `get_recent_meals(days)` – individual meals (`meal_id`) used as evidence
4. Decision – is this a repeated pattern, and does the preference call for speaking now?
5. (only when notifying) `suggest_menus(max_kcal)` – 3 single-dish dinners with portion and weight,
   one per slot: **a dish the user has eaten, a diet dish, and a tasty dish** (for example,
   `다이어트 메뉴: 포케 1그릇(약 350g) 450kcal`), plus `below_floor` when one meal cannot reach the minimum threshold
6. `submit_decision` – `notify` (review card) or `silent` (with a reason). If the wording is
   rejected, it receives `REJECTED` and resubmits.

### Fixed Rules Owned by Python

`calorie_buddy/rules.py`, `photo.py`, `textlog.py`:

- Duplicate photos: a photo whose file hash is already stored is not saved again
- Calorie lookup: `data/food_db.csv`
- Daily totals: completed days and today's partial total are kept apart.
  **A day with no log is `null`, not 0 kcal**
- Unknown photo portions are marked as unconfirmed; the photo is not saved before the answer,
  and the question is asked only once
- Text logs: menus are split by spaces or commas (two-word menus first). An amount after a menu is read
  (`떡볶이 반 인분`, `김밥 2줄`, `치킨 한 마리`, `떡볶이 2`) and scaled from the same unit in the database;
  without one, a menu counts as one serving. `N인분` on a menu with no 인분 in the database means its
  default serving (`공깃밥 1인분` = 1공기). A unit the database does not have (`김밥 2개`) or an
  ambiguous bare number (`치킨 2`) is not guessed: kcal stays unknown. Unknown menus keep unknown kcal;
  the same text in the same minute is saved once. Notes in parentheses are ignored, and a word ending in
  `맛` after a menu is kept as its flavor (`포카칩 황치즈맛`)
- Wording review: rejects blaming language and strong restrictions such as fasting or forbidding food
- Dinner menus: single dishes up to one meal's share (goal ÷ 3), no sides, drinks, or snacks, nothing already eaten today.
  One per slot (eaten before / diet / tasty, from the `style` column of `food_db.csv`), no repeats across slots,
  picked with the date as the random seed (same day, same result; a new day, new dishes). A slot with no
  fitting dish is left empty
- Minimum-threshold review (the threshold is 70% of the goal, for the whole day): if one meal can fill the gap,
  menus below it are rejected; if not (`below_floor`), menus are allowed but "eat lighter" wording is rejected,
  and the agent suggests eating well instead

**Python does not decide between notifying and staying silent.** `submit_decision` only reviews
the wording and the minimum threshold and passes the agent's decision through unchanged
(see `test_python_does_not_override_agent_decision`).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- GETTING STARTED -->
## Getting Started

### Prerequisites

- Python 3.11 or later (Deep Agents requirement)
- Optional: an OpenAI or Anthropic API key for real-model decisions
- Optional: a LangSmith API key for tracing
- Optional: an iPhone on the same Wi-Fi as the laptop, for notifications and logging

### Installation

1. Clone the repo
   ```sh
   git clone https://github.com/mjlee0914/calorie-buddie.git
   cd calorie-buddie
   ```
2. Create a virtual environment and install dependencies
   ```sh
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. (Optional) Create `.env` from the template and fill in the values
   ```sh
   cp .env.example .env
   ```
   If you leave it empty, everything runs on the offline stub model.
   **Never commit `.env` or put it in a ZIP submission** (`.gitignore` does not apply to ZIP files).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- USAGE -->
## Usage

### 1. Offline demo (no API key)

```sh
python -m calorie_buddy.demo          # Replay 5 cases with example data; records go to runs/<time>/
python -m pytest -q                   # 64 tests (always offline, never calls an API)
```

Without a model setting, the app uses an **offline stub model (not a real LLM)**, so judges can
reproduce the full flow without a key. It reads tool results and follows the system prompt's rules,
but it is not an LLM judgment; records always mark it as `model: "offline-stub(실제 LLM 아님)"`.

### 2. Real model

```sh
set -a; source .env; set +a           # load .env into the current shell
python -m calorie_buddy.demo
```

| Setting | Model used |
| --- | --- |
| `CALORIE_BUDDY_MODEL=openai:gpt-6-luna` + `OPENAI_API_KEY` | OpenAI (used for the results below) |
| `CALORIE_BUDDY_MODEL=anthropic:claude-sonnet-5-5` + `ANTHROPIC_API_KEY` | Anthropic |
| `ANTHROPIC_API_KEY` only | `anthropic:claude-sonnet-5-5` (default) |
| nothing, or `CALORIE_BUDDY_MODEL=offline` | offline stub |

### 3. iPhone Shortcuts

1. Start the server (needs `CALORIE_BUDDY_SERVER_TOKEN` in `.env`):
   ```sh
   set -a; source .env; set +a
   python -m calorie_buddy.server       # listens on 0.0.0.0:8000
   ```
2. Put the iPhone on the same Wi-Fi and open `http://<laptop IP>:8000/health` in Safari
   (`ipconfig getifaddr en0` shows the IP on macOS).
3. Build two Shortcuts. Both send the header `X-CalorieBuddy-Token: <token>`.

**Log a meal (`/log`)** — run it whenever you eat; give it a name Siri can start.

- **Ask for Input** (Text) → **Get Contents of URL** `http://<laptop IP>:8000/log`, POST,
  JSON `text` = Provided Input → **Get Dictionary Value** `body` → **If** has any value →
  **Show Notification**
- Normal meals are saved silently. Only a menu that is not in the database (or whose amount is unclear)
  returns a one-line `body`; it is saved with unknown kcal (not 0).
- Menu names must match the Korean names in `data/food_db.csv` (for example, `떡볶이`, `김밥`). Amounts can
  follow a menu: `떡볶이 반 인분 순대`, `김밥 2줄`, `만두 두 인분`, `피자 4조각`.
- Logs are stored in `live/meals.json` (gitignored).

**Log from frequent menus (`/menus/frequent`)** — tap instead of typing for meals you have logged before.

- **Get Contents of URL** `http://<laptop IP>:8000/menus/frequent` (GET) → **Get Dictionary Value** `items` →
  **Choose from List** (Select Multiple) → **Combine Text** with `, ` → **Get Contents of URL**
  `http://<laptop IP>:8000/log`, POST, JSON `text` = Combined Text
- The list comes from my own logs: menu + amount (+ flavor), most often first, then most recent
  (for example, `황태국 1인분`, `포카칩 1봉지 황치즈맛`). Items with unknown kcal are left out. Each item is
  written so `/log` reads it back as the same menu and amount.

**Optional: meal-logging reminder** — no server change; it only opens the `/log` Shortcut at set times.
The agent still speaks only at the daily check, so this reminds you to log; it does not judge your meals.

1. Shortcuts → **Automation** → **+** → **Time of Day** → for example, 13:00, Daily
2. Choose **Run After Confirmation**: a notification asks whether to run it; tap it to open the input box,
   or ignore it and nothing is logged. (**Run Immediately** may not work well with a Shortcut that asks
   for input; this was not tested on a real iPhone.)
3. Pick the `/log` Shortcut (for example, "What I Ate")
4. Repeat for dinner (for example, 20:00). Turn the automation off whenever you do not want reminders.

**Daily check (`/check`)** — run it from **Automation → Time of Day → 17:00, Daily, Run Immediately**.

- **Get Contents of URL** `http://<laptop IP>:8000/check`, POST, JSON `case` = one of the values
  below → **Get Dictionary Value** `body` → **If** has any value → **Show Notification**
- The notification shows the agent's message, then today's total so far against the goal and each food
  with its kcal (for example, `오늘 지금까지 980kcal / 목표 1800kcal`, `• 제육덮밥 1인분 800kcal`), items to
  check, the suggestion, and the dinner menus. This part is written by Python, so it is the same every run.

| `case` | Logs | Preference | Expected on the phone |
| --- | --- | --- | --- |
| `live` | **my own logs from `/log`** | `CALORIE_BUDDY_PREFS` (default: notify me when needed) | depends on my logs |
| `1_review_card` | example | notify me when needed | notification |
| `2_pref_weekly_silent` | same as above | weekly summary only | nothing |
| `3_one_off_silent` | example (one-day deviation) | notify me when needed | nothing |

`GET /health` needs no token. Other endpoints return 401 for a missing or wrong token and 503 if
the server has no token configured. `at` (ISO time, for example `2027-02-04T17:00`) can override
"now" for `/log` and for `case: "live"`.

### 4. LangSmith tracing

Set the LangSmith variables in `.env` (see `.env.example`). Each demo case becomes one trace:

```
case:1_review_card
  event:photo            (Python photo flow)
  event:daily_check
    daily_check_agent    (Deep Agents run: model ↔ tool calls)
  event:photo
```

Calls from the iPhone show up as `case:shortcut:<case>`, `case:live`, and `log:text`.
When you use `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT`, leave `LANGSMITH_PROJECT`
unset: if both are set, the LangSmith SDK (0.18.0) traces nothing. Tests always run with tracing off.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- DEMO RESULTS -->
## Demo Results

Real-model run (`openai:gpt-6-luna`, 2026-12-20). The records are in
[`runs/20261220-230737/`](runs/20261220-230737/).

| Case | Input | Expected | Real-model result |
| --- | --- | --- | --- |
| 1. Review card | Over the threshold on 3 recent days + lunch logged + tteokbokki portion unknown; preference "notify me when needed" | `notify` with evidence meals, items to check, unknown portions, days with no logs, a gentle suggestion, 3 menus | `notify` |
| 2. Changed preference | **Same logs and same 17:00 event** as case 1; preference "weekly summary only" | `silent` | `silent` |
| 3. One-day deviation | Only one high-calorie day in the week | `silent` | `silent` |
| 4. Portion clarification | Dumpling photo with an unclear portion → same photo again → answer | 1 question; 0 meals before the answer; 1 after | same (Python rules, no model) |
| 5. Duplicate not saved | Saved dumpling photo sent again, answer sent again | Still 1 meal | same (Python rules, no model) |
| Extra: wording review | Test injection: `submit_decision` replaces the message of the first `notify` submission with a prohibited draft, whatever the model wrote | Review rejects it; the agent resubmits | 1 rejection → resubmitted and accepted |

Each case records the **input, evidence (values returned by tools), actual tool calls, decision,
reason, and card**. Rejected drafts keep `injected: true` and the model's original message.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ROADMAP -->
## Roadmap

- [x] Deep Agents daily check with read tools and a reviewed decision submission
- [x] Python fixed rules (totals, duplicates, wording and minimum-threshold review)
- [x] Virtual event replay demo with JSONL run records
- [x] LangSmith tracing per case and event
- [x] iPhone notifications through Shortcuts (`/check`)
- [x] Text meal logging (`/log`) and checks on real logs (`case: "live"`)
- [x] Dinner menus in three slots (eaten before / diet / tasty) with portion and weight, and an "eat well" suggestion when the day is below
      the minimum threshold (no more heavy single dishes after a light lunch)
- [x] Portion words and quantities in text logs (for example, `반 인분`, `2줄`, `두 인분`)
- [ ] Photo logging with a vision model
- [ ] Health app intake through Shortcuts (writes only after user approval)
- [ ] Korean MFDS food nutrition database instead of 33 example entries
- [ ] Calendar-aware checks (for example, a dinner appointment)

See the [open issues](https://github.com/mjlee0914/calorie-buddie/issues) for more.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- KNOWN LIMITATIONS -->
## Known Limitations

- Real-model results come from one model (`gpt-6-luna`) and a few runs. LLM wording, and possibly
  decisions, can differ between runs.
- No Health app or calendar integration, and no real photo recognition. Demo photos are placeholder
  bytes; their recognition results are written in the scenarios.
- Text logging understands menu names followed by simple amounts (numbers 1–5 in Korean words or digits,
  `반`, and units such as 인분/줄/개/봉지/조각/마리). Free sentences like "떡볶이를 조금 먹었어" are not
  understood, and only the 33 entries in `food_db.csv` get kcal (approximate example values).
- The laptop must be on and reachable from the phone (same Wi-Fi). The connection is plain HTTP on
  the local network, protected only by a shared token. Logs are stored in a local JSON file.
- Pattern thresholds (for example, over the threshold on 3 of the last 4 days) come from the
  preference files and should be tuned per user.
- All demo data is fictional. No personal meal records or API keys are in the repository.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- PROJECT STRUCTURE -->
## Project Structure

```
calorie_buddy/
  agent.py       Deep Agents setup, system prompt, review-card assembly
  tools.py       Agent tools (4 read tools + decision submission with wording review)
  rules.py       Fixed rules (totals, duplicates, wording/minimum-threshold review)
  photo.py       Photo input, clarification, and save flow
  textlog.py     Text meal logging (split menus, read amounts, unknown menus or units kept as unknown)
  store.py       Meal-record storage (memory or JSON file)
  replay.py      Virtual event replay (+ LangSmith spans per case/event)
  notify.py      Review card → notification title/body
  server.py      FastAPI server for iPhone Shortcuts (/health, /log, /menus/frequent, /check)
  stub_model.py  Offline stub model (not a real LLM)
  demo.py        One-command demo
data/            Example data (preferences, scenarios, food database, placeholder photos)
runs/20261220-230737/  Real-model run records (openai:gpt-6-luna), one JSONL per case
tests/           64 pytest tests
live/            My own meal logs from /log (gitignored)
.env.example     Environment variables (no values)
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- CONTRIBUTING -->
## Contributing

This is a hackathon project. Bug reports and ideas are welcome as
[issues](https://github.com/mjlee0914/calorie-buddie/issues). Before opening a pull request,
run `python -m pytest -q` and keep the offline demo reproducible without API keys.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- LICENSE -->
## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for more information.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- CONTACT -->
## Contact

GitHub: [mjlee0914](https://github.com/mjlee0914)

Project Link: [https://github.com/mjlee0914/calorie-buddie](https://github.com/mjlee0914/calorie-buddie)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ACKNOWLEDGMENTS -->
## Acknowledgments

- [2026 LangChain Personal Agent Hackathon](https://aifactory.space/ko/competitions/9326) (LangChain KR, AIFactory)
- [Deep Agents](https://github.com/langchain-ai/deepagents) and [LangSmith](https://smith.langchain.com)
- [FastAPI](https://fastapi.tiangolo.com)
- [Shields.io](https://shields.io)
- [Best-README-Template](https://github.com/othneildrew/Best-README-Template)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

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
