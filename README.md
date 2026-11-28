# ✦ QuizQuest

**Follow your curiosity.** A Windows knowledge adventure for ages 6–15, built with Python and PySide6. Explore six illustrated worlds, collect discoveries, and keep your progress between sessions. An optional FastAPI backend generates grounded questions in batches and holds them for editorial approval.

![Adventure hub](docs/adventure-hub.png)

## Play

Use Python **3.11–3.14** (64-bit). Python 3.15 is not currently supported by this project.

```powershell
git clone https://github.com/sreebhargava-cpu/QuizQuest.git
cd QuizQuest
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m desktop.main
```

Or run `scripts/launch.ps1` after cloning; it creates the environment when needed. A portable Windows build can be produced with `scripts/build_windows.ps1`. Open `dist/QuizQuest/QuizQuest.exe`; keep the `_internal` directory next to it. Python is not required on the receiving computer. This development build is unsigned.

No API key, account, server, or network connection is needed to play the included **108-question** bank.

`requirements-lock.txt` records the exact Windows/Python 3.14 environment used for the tested build. For that environment, install it before installing this project with `pip install --no-deps -e .`. Other supported Python versions should use the normal project installation so compatible wheels are selected.

## The adventure

- Six worlds: Space Explorer, Animal Kingdom, Science Lab, World Explorer, Sports Arena, and Brain Zone. Sports and Brain unlock at level two.
- Five- or ten-question adventures with three starting difficulties. Adaptive mode changes its target after two consecutive correct or incorrect answers and falls back to the nearest available difficulty.
- Daily five-question quests with a one-time 50 XP completion bonus. Unfinished daily quests resume; they cannot be restarted to earn another bonus on the same day.
- Mixed-world surprise rounds and a ten-question boss challenge at level three.
- Immediate explanations, source links, XP, answer streaks, levels, eight achievements, and a searchable knowledge collection.
- Explicit review mode for missed questions. It intentionally revisits concepts and does not award XP or increase answer streaks.
- Local explorer profiles, saved sessions, reduced motion, optional answer sound, and JSON progress export.
- Keyboard controls: **1–4** to answer, **Enter** to continue after feedback. All adventure destinations also have normal keyboard-accessible buttons below the illustrative map.

Progress is in `%LOCALAPPDATA%/QuizQuest/quizquest.db` on Windows (`~/.local/share/QuizQuest` on other platforms). Set `QUIZQUEST_DB` to a different path for an isolated instance. Source check dates are editorial metadata; daily quests use the computer's local date. The backend uses its own host date. No real name, email, birthday, advertising, or telemetry is required. Learning age is a local integer used for eligibility.

## How fresh questions work

The application **does not call an LLM when a player presses Next**. Gameplay selects from the approved pool in SQLite. All question delivery, exposures, answers, and XP changes run in transactions.

1. Unicode-normalized question fingerprints reject exact duplicates globally.
2. Unique concept IDs prevent two variants of the same labelled fact entering the pool.
3. Player exposure history excludes previously delivered question IDs and concepts, including questions abandoned before answering.
4. Global exposure counts spread use across equally suitable questions.
5. The backend caches embeddings with model provenance and computes cosine similarity against approved and pending questions. The nearest semantic neighbour and score are shown to the editor; similarity alone never establishes that two facts are the same.
6. Only questions with `approved` status are available to games or downloadable packs. Generated questions remain `pending` until a human checks the source, correctness, alternative interpretations, age suitability, and semantic overlap.

Question pools are finite. When a world runs out of unseen concepts, adventures shorten or explain exhaustion instead of silently recycling questions. Review mode is the explicit exception. Semantic novelty depends on editorial review and consistent concept labels; zero semantic repetition is not guaranteed.

## Optional backend and AI worker

Create `.env` from `.env.example`. Keep it only on the backend. The desktop build contains no AI credential or admin token.

```powershell
Copy-Item .env.example .env
# Edit .env: set OPENAI_API_KEY and a long random QUIZQUEST_ADMIN_TOKEN.
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Interactive API documentation: <http://127.0.0.1:8000/docs>. Use a second terminal for a single batch:

```powershell
.\.venv\Scripts\python.exe -m backend.worker --once
# Or keep a worker running; it checks the pool at the configured interval:
.\.venv\Scripts\python.exe -m backend.worker
# Supply an expanded, operator-reviewed fact catalogue:
.\.venv\Scripts\python.exe -m backend.worker --once --facts path/to/facts.json
```

The worker reads an operator-maintained trusted fact catalogue, asks the Responses API for structured candidates, validates their shape and the grounded answer, runs a separate model evidence check, embeds the candidates, and queues the survivors. Source retrieval is editorial, **not an automatic web fact-checker**. The six bundled source facts demonstrate expansion; add reviewed facts to grow the pool. Pool targets count approved and pending questions per world so an unreviewed queue does not grow without limit. Calls use `store: false`; only educational content goes to the provider, never player names or history. Provider failures preserve the approved offline pool.

Review candidates using `GET /v1/admin/questions` with `Authorization: Bearer <QUIZQUEST_ADMIN_TOKEN>`. Approve or reject with:

```http
POST /v1/admin/questions/<id>/approve
Authorization: Bearer <your-admin-token>
Content-Type: application/json

{"note": "Compared the original source, answer, distractors, age suitability, and nearest semantic neighbour."}
```

Replace `approve` with `reject` to reject a candidate. A review note is required; only pending questions can transition. Administration fails closed if the token is unset. The API also offers bearer-authenticated explorer profiles, sessions, answers, history, and collections. A new explorer token is returned once at creation; store it privately. Tokens are hashed in the database. Session access is scoped to its explorer.

In desktop **Settings → Fresh question packs**, enter your backend address and download approved questions. This imports content into the local pool while keeping local progress on the computer. Use HTTPS for remote servers; HTTP is allowed only on loopback. Connect only to a backend you trust. The public `/v1/pool` deliberately includes answers for offline play and never includes player records.

## Architecture and scope

```text
desktop/             PySide6 interface, vector artwork, async question-pack import
quizquest/           Shared transactional game engine and SQLite repository
  data/              Editorial starter questions and grounded source facts
backend/             FastAPI, structured generation, validation, semantic review, worker
scripts/             Windows launcher, packaging, bank generation, preview capture
tests/               Engine, API, AI pipeline, concurrency, and Qt interaction tests
docs/                Architecture notes and screenshots
```

This is a working desktop MVP. SQLite keeps offline setup simple; embeddings are persisted and compared in Python for this small bank. The PostgreSQL/pgvector architecture in the product brief is a future scale-out path, **not an implemented storage adapter**. There is no cloud profile sync or deployed production service. A production service needs operator deployment, TLS, API rate limiting, backups, monitored workers, source licensing review, and an editorial process. The public pack endpoint serves the newest 500 approved questions; pagination is a future extension for larger catalogues.

The starter questions are editorial educational content with learning references, rather than claims of independent external certification. The source families are NASA, Smithsonian, OpenStax, National Geographic, and official sports references. Some starter links point to subject collections; verify precise citations and learning-age calibration before a broad classroom release. The worker pipeline adds source-specific provenance to new questions and requires human approval. See [architecture notes](docs/architecture.md).

## Verify and build

```powershell
.\.venv\Scripts\python.exe -m pytest -q
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
```

Tests cover no repeats after restart and abandonment, simultaneous selection, idempotent concurrent scoring, daily bonus replay, difficulty adaptation, unlocks, badges, explicit review behaviour, profile isolation, API authorization, generated-content quarantine, independent validation, provider failure, and a Qt quiz-to-results interaction. AI provider calls are faked in automated tests; a live batch requires your own backend API key.

Licensed under [MIT](LICENSE). Qt/PySide and other bundled dependencies retain their own licenses; Windows builds include third-party notices in `_internal` and the project license alongside the executable.
