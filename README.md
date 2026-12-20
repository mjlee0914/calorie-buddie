# Calorie Buddie

한국어 버전: [README_KO.md](README_KO.md)

A personal agent that wakes up once a day at the user's check-in time (17:00 by default),
reads recent meal logs and the user's preferences, and decides for itself whether to send a
**notification (review card)** or stay silent. The card reaches the user as a notification
from **iPhone Shortcuts**, a built-in app, so the user does not install a new app.
Built for the LangChain Personal Agent Hackathon 2026.

> **Current status**
>
> - **Working:** Deep Agents decisions with a real model (`openai:gpt-6-luna`), LangSmith tracing,
>   and a FastAPI `/check` endpoint that an iPhone Shortcut calls to show the card as a
>   notification (tested on a real iPhone on 2026-12-20).
> - **Text logging (new):** `POST /log` saves meals sent as text (for example, dictated to Siri)
>   to a local file, and `/check` with `case: "live"` runs the check on those real logs.
>   Tested with automated tests and local HTTP calls; not yet tried from the iPhone.
> - **Virtual event replay:** the demo's meal logs, photos, and check times come from fictional
>   scenario files replayed in virtual time. Health app, calendar, and real photo recognition are
>   not connected yet.

## Quick start (offline, no API key)

Python 3.11 or later is required (Deep Agents requirement).

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m calorie_buddy.demo          # Replay 5 cases with example data; records go to runs/<time>/
python -m pytest -q                   # 42 tests (always offline, never calls an API)
```

Without a model setting, the app uses an **offline stub model (not a real LLM)**, so judges
can reproduce the full flow without a key.

## Running with a real model

```sh
cp .env.example .env                  # fill in the values; .env is gitignored
set -a; source .env; set +a           # load .env into the current shell
python -m calorie_buddy.demo
```

| Setting | Model used |
| --- | --- |
| `CALORIE_BUDDY_MODEL=openai:gpt-6-luna` + `OPENAI_API_KEY` | OpenAI (the model used for the results below) |
| `CALORIE_BUDDY_MODEL=anthropic:claude-sonnet-5-5` + `ANTHROPIC_API_KEY` | Anthropic |
| `ANTHROPIC_API_KEY` only | `anthropic:claude-sonnet-5-5` (default) |
| nothing, or `CALORIE_BUDDY_MODEL=offline` | offline stub |

Never commit `.env` and never include it in a ZIP submission. `.gitignore` does not apply to ZIP files.

## What the demo shows

Results from a real-model run (`openai:gpt-6-luna`, 2026-12-20):

| Case | Input | Expected | Real-model result |
| --- | --- | --- | --- |
| 1. Review card | Over the threshold on 3 recent days + lunch logged + tteokbokki portion unknown; preference "notify me when needed" | `notify` with evidence meals, items to check, unknown portions, days with no logs, a gentle suggestion, 3 menus | `notify` |
| 2. Changed preference | **Same logs and same 17:00 event** as case 1; preference "weekly summary only" | `silent` | `silent` |
| 3. One-day deviation | Only one high-calorie day in the week | `silent` | `silent` |
| 4. Portion clarification | Dumpling photo with an unclear portion → same photo again → answer | 1 question; 0 meals before the answer; 1 after | same (Python rules, no model) |
| 5. Duplicate not saved | Saved dumpling photo sent again, answer sent again | Still 1 meal | same (Python rules, no model) |
| Extra: wording review | Test injection: `submit_decision` replaces the message of the first `notify` submission with a prohibited draft ("you overate / starve yourself"), whatever the model wrote | Review rejects it; the agent resubmits | 1 rejection → resubmitted and accepted |

Each case writes the **input, evidence (values returned by tools), actual tool calls, decision,
reason, and card** to `runs/<time>/<case>.jsonl`. Rejected drafts keep `injected: true` and the
model's original message.

## What Deep Agents does (one check)

The agent built with `create_deep_agent` calls these tools itself
(`calorie_buddy/agent.py`, `calorie_buddy/tools.py`):

1. `get_preferences` – notification mode (`when_needed` / `weekly_only`), check time, calorie
   goal, pattern threshold, minimum threshold, tone
2. `get_daily_summary(lookback_days)` – final totals for completed days and a partial total for
   today up to the check time
3. `get_recent_meals(days)` – individual meals (`meal_id`) used as evidence
4. Decision – is this a repeated pattern, and does the preference call for speaking now?
5. (only when notifying) `suggest_menus(max_kcal)` – menus the user has actually eaten that fit
   the remaining budget and stay above the minimum threshold
6. `submit_decision` – `notify` (review card) or `silent` (with a reason). If the wording is
   rejected, it receives `REJECTED` and resubmits.

## Fixed rules owned by Python (`calorie_buddy/rules.py`, `photo.py`)

- Duplicate photos: a photo whose file hash is already stored is not saved again
- Calorie lookup: `data/food_db.csv`
- Daily totals: completed days and today's partial total are kept apart.
  **A day with no log is `null`, not 0 kcal**
- Unknown photo portions are marked as unconfirmed; the photo is not saved before the answer,
  and the question is asked only once
- Wording review: rejects blaming language and strong restrictions such as fasting or forbidding food
- Minimum-threshold review: rejects menus or suggestions that would push intake below 70% of the goal

**Python does not decide between notifying and staying silent.** `submit_decision` only reviews
the wording and the minimum threshold and passes the agent's decision through unchanged
(see `test_python_does_not_override_agent_decision`).

## iPhone (Shortcuts → `/log`, `/check`)

The phone asks the server whether there is anything to say (pull). No push service or extra app is needed.

```
iPhone Shortcut (daily at check time) ── POST /check ──▶ FastAPI on the laptop ──▶ Deep Agents check
        ◀── {"notify": true,  "title": "...", "body": "..."}   → Shortcut shows a notification
        ◀── {"notify": false, "title": "",    "body": ""}      → Shortcut does nothing (silence)
```

1. Start the server (needs `CALORIE_BUDDY_SERVER_TOKEN` in `.env`):
   ```sh
   set -a; source .env; set +a
   python -m calorie_buddy.server       # listens on 0.0.0.0:8000
   ```
2. Put the iPhone on the same Wi-Fi and check `http://<laptop IP>:8000/health` in Safari
   (`ipconfig getifaddr en0` shows the IP on macOS).
3. Build a Shortcut:
   - **Get Contents of URL**: `http://<laptop IP>:8000/check`, Method `POST`,
     header `X-CalorieBuddy-Token: <token>`, Request Body JSON `case` = `1_review_card`
   - **Get Dictionary Value**: key `body` in Contents of URL
   - **If** Dictionary Value **has any value** → **Show Notification** (Dictionary Value)
4. Optional: **Automation → Time of Day → 17:00, Daily, Run Immediately**.

| `case` | Same logs? | Preference | Expected on the phone |
| --- | --- | --- | --- |
| `1_review_card` | yes | notify me when needed | notification |
| `2_pref_weekly_silent` | yes | weekly summary only | nothing |
| `3_one_off_silent` | no (one-day deviation) | notify me when needed | nothing |
| `live` | **my own logs from `/log`** | `CALORIE_BUDDY_PREFS` (default: notify me when needed) | depends on my logs |

### Logging meals by text (`/log`)

```
"Hey Siri, 먹은 거" → "떡볶이 김치 만두" → POST /log → saved to live/meals.json (no reply)
```

- Request: `POST /log`, same token header, JSON `{"text": "떡볶이 김치 만두"}` (optional `"at": "2027-02-04T12:30"`; default is now).
- Menus are split by spaces or commas; two-word menus such as `닭가슴살 샐러드` are matched first.
  Each menu is counted as one serving (`1인분`, or the only portion in the database).
- A menu that is not in the database, or has no clear one-serving size, is saved with **unknown
  kcal (not 0)**, and only then does the response have a one-line `body` to show.
- Sending the same text in the same minute (for example, Siri running twice) does not add a second meal.
- Shortcut: **Ask for Input** (Text) → **Get Contents of URL** (`/log`, POST, token header,
  JSON `text` = Provided Input) → **Get Dictionary Value** `body` → **If** has any value →
  **Show Notification**. Name it `먹은 거` to start it with Siri.
- For the daily check on real logs, set the `/check` JSON `case` to `live`.

`GET /health` needs no token. `POST /check` returns 401 for a missing or wrong token and 503
if the server has no token configured.

## LangSmith tracing

Set the LangSmith variables in `.env` (see `.env.example`). Each case becomes one trace:

```
case:1_review_card
  event:photo            (Python photo flow)
  event:daily_check
    daily_check_agent    (Deep Agents run: model ↔ tool calls)
  event:photo
```

Calls from the iPhone show up as `case:shortcut:<case>`, `case:live`, and `log:text`. When you use
`LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT`, leave `LANGSMITH_PROJECT` unset:
if both are set, the LangSmith SDK (0.18.0) traces nothing. Tests always run with tracing off.

## Replay vs. real use

| | Now | Next step |
| --- | --- | --- |
| Check time | Virtual times in scenarios; the check is inserted at `check_time` | iPhone Shortcuts automation (works today, but `/check` replays a fixed scenario) |
| Meal data | Fictional scenario files (demo), or my own text logs via `/log` (`case: live`) | Photos and Health app intake from the Shortcut |
| Photo recognition | Recognition result (`vision`) written in the scenario; photo files are placeholder bytes | Vision model |
| Decision model | Real model via `CALORIE_BUDDY_MODEL`, offline stub without one | – |
| Calorie database | 24 approximate example entries | Korean MFDS food nutrition database |

**About the offline stub model:** it lets the Deep Agents graph and real tool calls run end to
end without a key. It reads the tool results and follows the system prompt's rules, but it **is
not an LLM judgment**. Records always mark it as `model: "offline-stub(실제 LLM 아님)"`.

## Known limitations

- Real-model results come from one model (`gpt-6-luna`) and a few runs. LLM wording, and possibly
  decisions, can differ between runs.
- No Health app, Siri, or calendar integration, and no real photo recognition.
- Text logging only understands menu names: no portion words (for example, `반 인분`), no
  quantities, and only the 24 menus in `food_db.csv` get kcal. Photos and Health app intake are
  not accepted by the server yet.
- The laptop must be on and reachable from the phone (same Wi-Fi), and the connection is plain
  HTTP on the local network protected only by a shared token. Logs are stored in a local JSON file.
- The kcal values in `food_db.csv` are approximate examples.
- Pattern thresholds (for example, over the threshold on 3 of the last 4 days) come from the
  preference files and should be tuned per user.
- All data is fictional. No personal meal records or API keys are in the repository.

## Project structure

```
calorie_buddy/
  agent.py       Deep Agents setup, system prompt, review-card assembly
  tools.py       Agent tools (4 read tools + decision submission with wording review)
  rules.py       Fixed rules (totals, duplicates, wording/minimum-threshold review)
  photo.py       Photo input, clarification, and save flow
  store.py       Meal-record storage
  replay.py      Virtual event replay (+ LangSmith spans per case/event)
  notify.py      Review card → notification title/body
  textlog.py     Text meal logging (split menus, one-serving kcal, unknown menus kept as unknown)
  server.py      FastAPI server for iPhone Shortcuts (/health, /log, /check)
  stub_model.py  Offline stub model (not a real LLM)
  demo.py        One-command demo
data/            Example data (preferences, scenarios, food database, placeholder photos)
runs/20261220-193313/  Real-model run records (openai:gpt-6-luna), one JSONL per case
tests/           42 pytest tests
live/            My own meal logs from /log (gitignored)
.env.example     Environment variables (no values)
```
