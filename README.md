# ✦ QuizQuest — continuously growing AI adventures

QuizQuest is a Windows knowledge adventure for ages 6–15. **Normal gameplay uses an expanding AI question pool, not a fixed set of 108 questions.** The backend researches new facts, generates questions in batches, validates them, rejects repeats, and refills each explorer's supply of unseen questions automatically.

The desktop starts in AI mode with an empty pool. An internet-connected backend and your own OpenAI API key are needed to create questions. Already generated, unseen questions can be played from the local cache when disconnected. If that cache runs out, QuizQuest waits for fresh content rather than recycling questions.

## Start the AI backend

Use Python **3.11–3.14**, 64-bit. From this repository:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY`. Keep this file on the backend; never distribute it with the desktop application. Set `QUIZQUEST_ADMIN_TOKEN` if you want editorial administration. Then start:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The API starts its durable refill worker automatically. It makes paid AI calls when an explorer requests content and unseen stock is low. API health and documentation are at <http://127.0.0.1:8000/health> and <http://127.0.0.1:8000/docs>.

In another terminal:

```powershell
.\.venv\Scripts\python.exe -m desktop.main
```

Choose a world. The app connects to `http://127.0.0.1:8000` by default, researches the first batch, and starts your adventure when enough new questions are ready. Subsequent refills run in the background as you play. For a remote backend, set its HTTPS address under **Settings → Your AI question engine → Connect AI & prepare questions**.

The portable Windows application follows the same flow. Extract the entire Windows ZIP and open `QuizQuest/QuizQuest.exe`, keeping `_internal` beside it. The desktop executable itself needs no Python installation; the backend still needs its own runtime or deployment and API key.

## How the question supply keeps growing

1. Count **unseen, age-eligible questions for this explorer**, not the total number in the database.
2. When the supply drops below the low watermark, create a durable refill job. Concurrent requests share the same job.
3. Research new facts using the Responses API's web search, restricted to educational source domains for the selected world. Rotate topic directions and include previously covered concept labels.
4. Extract new facts only from URLs actually cited by that research response. Store the source title, URL, and research date. Invented or uncited URLs are discarded.
5. Generate four-option questions grounded in those facts. Check answer agreement, option uniqueness, age bounds, and content shape.
6. Run a separate AI validation call for evidence support, answer uniqueness, ambiguity, and age suitability. Uncertain candidates fail closed.
7. Compare fingerprints, canonical concepts, supporting knowledge, and persisted semantic embeddings against the historical question corpus. For nearby questions, a meaning comparison rejects questions testing the same fact even when wording or concept labels differ. High similarity alone does not reject a different fact.
8. Publish passing candidates automatically and cache them for gameplay. Continue researching additional batches as players consume unseen content. There is **no all-time question-count ceiling or finite fact catalogue in the normal generation path**.

An optional `QUIZQUEST_HUMAN_REVIEW=1` holds passing questions for editorial approval instead. Automatic validation is the default; it is not a guarantee of factual correctness or independent human certification. Source citation and model checks reduce errors but cannot eliminate them.

“Infinite” means the service can keep generating new content while sources, model access, quota, and storage are available. It does not mean mathematically infinite knowledge or a proof that semantic repetition is impossible. Exact question IDs, normalized question text, stable concept labels, and seen history are enforced persistently. Semantic novelty also depends on embeddings and model judgement. The explicit **Review** mode intentionally revisits missed questions.

## Refill configuration

| Setting | Default | Meaning |
| --- | --- | --- |
| `OPENAI_MODEL` | `gpt-4.1-mini` | Structured question generation |
| `OPENAI_RESEARCH_MODEL` | generation model | Model supporting Responses web search |
| `OPENAI_VALIDATOR_MODEL` | generation model | Separate evidence and suitability checks |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Persisted novelty embeddings |
| `QUIZQUEST_BATCH_SIZE` | `8` | Candidates per research round, capped at 16 |
| `QUIZQUEST_LOW_WATERMARK` | `12` | Trigger based on each explorer's unseen stock |
| `QUIZQUEST_DAILY_BATCH_LIMIT` | `100` | Backend cost guard; `0` disables the daily limit |
| `QUIZQUEST_SIMILARITY_THRESHOLD` | `0.78` | Minimum score for nearest-neighbour meaning checks |
| `QUIZQUEST_INLINE_WORKER` | `1` | Run the refill worker with FastAPI |
| `QUIZQUEST_HUMAN_REVIEW` | `0` | Require optional editorial approval |
| `QUIZQUEST_DEMO` | `0` | Explicitly opt into the old finite demo bank |

The batch limit is a configurable cost guard, not a fixed content bank. Failed batches have a retry cooldown, and paid work is serialized across worker processes. Provider outages, exhausted quotas, missing keys, and failed validation are shown without returning old questions as replacements.

To run a dedicated worker, set `QUIZQUEST_INLINE_WORKER=0` on the API and run:

```powershell
.\.venv\Scripts\python.exe -m backend.worker
# Research a fresh batch directly:
.\.venv\Scripts\python.exe -m backend.worker --once --world space --age 10 --difficulty 1
```

## Gameplay and history

Explore six illustrated worlds, choose a starting difficulty, and complete daily, surprise, or boss challenges. Adaptive mode adjusts after consecutive successes or misses. Earn XP, levels, streaks, and eight achievements; keep a searchable discovery collection. Sports and Brain Zone unlock at level two, and the boss challenge unlocks at level three. Use keys **1–4** to answer and **Enter** to continue after feedback.

Question exposure is saved when shown, including abandoned questions. Transactional scoring makes answer retries idempotent. Local history survives restarts. The backend remembers an anonymous explorer token, learning age, and incrementally synchronized seen question IDs so remote refills remain personalized. Real names, email addresses, and birthdays are unnecessary; your chosen nickname and scores remain local in desktop play. Educational facts and candidate questions go to the model provider, not your nickname or score history.

Windows data is stored in `%LOCALAPPDATA%/QuizQuest/quizquest.db`; use `QUIZQUEST_DB` for an isolated database. The desktop and backend can use separate databases. JSON progress export is available in Settings. Existing version-one data migrates without deleting answers or exposures. Legacy `seed-*` questions are retired from normal play but remain in historical records and novelty comparisons.

For an explicitly offline demo, launch a separate database with `QUIZQUEST_DEMO=1`. The demo bank is test/sample content and is not loaded by default. Demo mode does not provide continuous AI generation.

## API and deployment

`POST /v1/players` returns an explorer bearer token once. Protect it on the client; only its hash is stored server-side. `POST /v1/me/seen` uploads up to 500 newly seen IDs per request. `POST /v1/stream` returns unseen questions and a refill-job status; `/v1/refills/{id}` lets clients poll existing work without requesting repeated paid batches. The desktop uses these endpoints automatically, without the former newest-500 public-pack limitation. Game session, answer, profile, and collection endpoints remain available. `/v1/pool` is retained as a bounded editorial export, not the normal desktop content path.

Use a separate `QUIZQUEST_ADMIN_TOKEN` for `/v1/admin/questions` and approve/reject endpoints. Administration fails closed when unset. A remote production deployment needs HTTPS, rate limiting, protected secrets, backups, and an operator content policy. The included default binds to loopback for development. Questions include answers for offline learning, so this is not an examination security system.

SQLite persists the game, source-backed questions, vectors, seen history, durable refill jobs, and shared generation budget. Vector comparison is in-process for the current scale. PostgreSQL/pgvector and cloud score sync are not implemented adapters. As the corpus grows, move vector retrieval to an indexed store while preserving question and exposure IDs.

Provider references: [Responses web search](https://developers.openai.com/api/docs/guides/tools-web-search), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).

## Test and package

```powershell
.\.venv\Scripts\python.exe -m pytest -q
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
```

Tests cover empty AI startup, research beyond the old bank size, automatic publication, semantic paraphrase rejection, high-similarity distinct facts, per-player refills after global growth, concurrent job coalescing, durable history, quotas, failure cooldowns, real citation filtering, authenticated streaming, automatic desktop import, and quiz-to-results interaction. Automated provider calls are mocked; live generation requires your configured API key and provider credits.

The Windows build isolates native library discovery from unrelated PATH tools, bundles dependency notices, and smoke-tests the executable in AI mode with **zero fixed questions**. `requirements-lock.txt` records the Windows/Python 3.14 environment used for verification. Other supported Python versions should use the normal project installation for compatible wheels.

MIT project license; Qt/PySide and other dependencies retain their own licenses. See [LICENSE](LICENSE), bundled third-party notices, and [architecture notes](docs/architecture.md).
