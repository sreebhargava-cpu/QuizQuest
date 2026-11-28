# ✦ QuizQuest — free local AI adventures

QuizQuest is a Windows knowledge adventure for ages 6–15. **Ollama runs generation, validation, and embeddings locally, with no paid API key or per-question API bill.** New source-backed questions are generated in batches and refilled automatically as you play. The app does not load a fixed question bank during normal play.

## Start free

Install Python **3.14, 64-bit**, extract this repository, and run this command in its QuizQuest folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_free.ps1
```

The launcher creates the Python environment if needed, downloads the official portable Ollama runtime, downloads `qwen3:4b` and `nomic-embed-text`, starts a local-only AI server and the QuizQuest backend, and opens the game. First-time setup downloads several GB; later launches reuse the installed runtime and models. No payment method or API key is required. Generation uses your CPU/RAM and can take minutes on an integrated-graphics laptop; cached unseen questions start immediately.

The runtime and models stay under `%LOCALAPPDATA%/QuizQuest/ollama` and `%LOCALAPPDATA%/QuizQuest/models`. The launcher runs Ollama on **127.0.0.1:11435** with cloud features disabled, isolated from any separate Ollama installation. QuizQuest's backend runs on **127.0.0.1:8000**. It refuses to reuse that backend port when another provider is already using it. To install the runtime and models without opening the game:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_free.ps1 -SetupOnly
```

In Settings, **Connect AI & prepare questions** completes when the first unseen question is ready. While preparing an adventure, the app shows the ready count and offers **Start with ready questions** for a shorter round. Generation continues in the background. Daily and boss challenges keep their full question counts.

The standalone Windows game in `QuizQuest-Windows.zip` can connect to that same local backend. Keep `_internal` next to `QuizQuest.exe`. The executable does not contain the multi-GB models; the setup script installs them separately.

## Already have Ollama?

You can use your own local Ollama server on its default port instead:

```powershell
ollama pull qwen3:4b
ollama pull nomic-embed-text
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In another terminal, run `.\.venv\Scripts\python.exe -m desktop.main`. The `.env.example` uses `OLLAMA_BASE_URL=http://127.0.0.1:11434` for an independently installed Ollama server. The all-in-one launcher sets port 11435 in its child processes automatically. Local mode permits only loopback Ollama addresses and rejects cloud-model tags; it never falls back to a paid provider.

## Where fresh knowledge comes from

Local AI proposes a new educational search direction using the world's topic and previously covered concepts. QuizQuest searches English Wikipedia's public API with a subject anchor, checks article titles/categories for world relevance, and rejects entertainment, fiction, and prediction pages before extracting facts. A subject-specific fallback query handles poor search results. Each extracted fact must include a supporting evidence sentence actually present in a retrieved article and its exact source URL. Invented quotations and source URLs are discarded. No paid search API is used.

Internet access is still used for new source articles and the initial downloads. Once generated, unseen questions are cached locally for disconnected play. If that cache runs out, the game requests new content rather than recycling old questions. Wikipedia is community-edited; local models can make mistakes, so explanations include source links and automated checks do not claim human certification.

The optional OpenAI provider uses its own cited web-research path. It is selected only with `QUIZQUEST_AI_PROVIDER=openai`; an existing API key alone never activates it.

## Refill and no-repeat flow

1. Count unseen, age-eligible questions for this explorer, rather than the global database size.
2. When stock gets low, create a durable refill job. Concurrent requests share work, and only one generation batch runs at a time.
3. Discover new source facts automatically. There is no finite source-fact file or all-time question-count ceiling in normal play.
4. In free local mode, turn a short source sentence into a four-choice **Complete the discovery** question. AI selects a missing fact and supplies three wrong options; code preserves the source wording, inserts the exact correct answer, and shuffles the options. The explanation reveals the original attributed sentence. Validate structure, distinct options, age range, and answer agreement. This avoids small-model wording and answer-copying errors.
5. Run a separate local-model check for evidence support, answer uniqueness, ambiguity, and suitability. Malformed model output fails closed.
6. Check normalized question fingerprints, stable concept labels, exact supporting knowledge, and semantic embeddings against the historical corpus. Nearby questions undergo a meaning comparison to reject rewordings of the same tested fact. Related but different facts are allowed.
7. Publish passing questions automatically and refill again as players consume them. `QUIZQUEST_HUMAN_REVIEW=1` can hold candidates for optional editorial approval.

Exposures persist as soon as questions are shown, including abandoned questions. Returning to the app does not reset history. Exact exclusions are enforced; embedding/model checks cannot prove perfect semantic uniqueness or mathematically infinite knowledge. Explicit **Review** mode intentionally revisits missed questions and does not award XP or extend answer streaks.

## Configuration

| Setting | Default | Purpose |
| --- | --- | --- |
| `QUIZQUEST_AI_PROVIDER` | `ollama` | Free local AI; `openai` is an explicit optional paid mode |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Local model server; launcher uses port 11435 |
| `OLLAMA_MODEL` | `qwen3:4b` | Local question generation |
| `OLLAMA_VALIDATOR_MODEL` | generation model | Local validation |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Free local semantic vectors |
| `QUIZQUEST_BATCH_SIZE` | `5` local / `8` optional cloud | New candidates per round |
| `QUIZQUEST_LOW_WATERMARK` | `12` | Per-explorer unseen stock trigger |
| `QUIZQUEST_DAILY_BATCH_LIMIT` | `0` local / `100` optional cloud | Zero disables the batch cap |
| `QUIZQUEST_SIMILARITY_THRESHOLD` | `0.78` | Threshold for nearest-neighbour meaning checks |
| `QUIZQUEST_INLINE_WORKER` | `1` | Start the refill worker with FastAPI |
| `QUIZQUEST_HUMAN_REVIEW` | `0` | Optional editorial approval gate |
| `QUIZQUEST_DEMO` | `0` | Explicit sample/test bank, disabled normally |

Ollama supports JSON-schema output and local embeddings. Model references: [qwen3:4b, about 2.5 GB](https://ollama.com/library/qwen3:4b), [nomic-embed-text, about 274 MB](https://ollama.com/library/nomic-embed-text), [Ollama Windows setup](https://docs.ollama.com/windows). Models have their own licenses. The installer script downloads the official GitHub release, checks its published digest when present and its archive integrity, and excludes unnecessary Nvidia/AMD files from this CPU installation.

## Gameplay, storage, and privacy

Explore six illustrated worlds with adaptive difficulty, daily/surprise/boss challenges, XP, levels, streaks, achievements, and a searchable discovery collection. Sports and Brain Zone unlock at level two; the boss challenge unlocks at level three. Use **1–4** to answer and **Enter** to continue after feedback.

Scores and nicknames stay local. The desktop/backend connection remembers an anonymous explorer token, learning age, and incremental seen-question IDs. In free mode, model inference and embeddings stay on this machine; only educational article searches go to Wikipedia. No real name, email address, or birthday is needed. Local progress is in `%LOCALAPPDATA%/QuizQuest/quizquest.db`; `QUIZQUEST_DB` selects another database. JSON export is available in Settings.

The version-two schema preserves earlier answers and exposures, retires legacy sample questions from normal play, and keeps them in novelty comparisons. SQLite stores questions, vectors, game state, durable refill jobs, and history. Vector retrieval is currently in-process; an indexed vector store is a future scaling step.

## API and optional deployment

Health and documentation: <http://127.0.0.1:8000/health> and <http://127.0.0.1:8000/docs>. Health identifies the selected provider; successful generation also requires its local models/server to be ready. `POST /v1/players` issues an anonymous bearer token once, `/v1/me/seen` syncs exposures, `/v1/stream` supplies unseen content and queues refills, and `/v1/refills/{id}` polls durable work and delivers approved questions before the batch finishes. Polling does not enqueue more work. Session, answer, profile, and collection routes remain available. Tokens are hashed server-side. Public question packs include answers for offline learning, so this is not a secure examination system.

The API runs a worker by default. To use a dedicated worker, set `QUIZQUEST_INLINE_WORKER=0` and run `python -m backend.worker`. A direct batch can be requested with `python -m backend.worker --once --world space --age 10`. Failed jobs have cooldowns and leases recover stale work. A remote deployment needs HTTPS, rate limiting, backups, protected configuration, and an appropriate content policy. No production hosting service is deployed by these scripts.

OpenAI is optional: explicitly select `QUIZQUEST_AI_PROVIDER=openai` and configure `OPENAI_API_KEY`, generation/research/validator model names, and embedding model in the backend `.env`. That mode has provider charges and should use an appropriate batch budget. Free local mode does not need or use that key.

## Verify and package

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
```

Tests cover continuous generation beyond the old bank size, exact/semantic duplicates, local schema validation, real source-evidence matching, no paid fallback, local-only endpoints, missing-model instructions, concurrent refills, history persistence, budgets, failures, streamed imports, and Qt gameplay. Provider protocol tests use mocks; the setup script enables real local inference without a paid API key. The portable executable is smoke-tested with an isolated database containing zero fixed questions.

The project is [MIT licensed](LICENSE); Qt/PySide, Ollama, models, and source material retain their respective licenses. Short source evidence is used for validation; discovered facts retain Wikipedia article attribution. See [architecture](docs/architecture.md) and bundled dependency notices.
