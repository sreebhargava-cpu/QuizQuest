# Continuous AI question architecture

## Normal path

The desktop is a local PySide6 game with an automatically growing question cache. It starts without the old demo bank. On adventure start, it counts locally unseen questions. If enough are ready, the adventure starts immediately. If not, an asynchronous worker shows a preparation screen while the backend researches and validates a new batch. While playing, low local stock triggers background refills. The UI never blocks on a model call.

The desktop creates an anonymous backend explorer once per local explorer/backend URL, stores its bearer token locally, and incrementally synchronizes question exposure IDs using a persistent row cursor. Nicknames and local scores are not transmitted. Incoming question batches are bounded, validated, and inserted transactionally. HTTPS is required except on loopback; redirects are disabled. Local IDs, concepts, and question fingerprints prevent imports from replacing prior questions or erasing history.

## Research and automatic publication

There is no finite source-fact input file in the default worker path. Free local mode uses Ollama to propose a new topic, fetches real Wikipedia article excerpts through its public API, and extracts supported facts. Search queries include a world/subject anchor; title/category metadata must also match the selected world. Entertainment, fiction, and prediction pages are rejected, with a subject-specific fallback search when needed. Each fact must cite an actually retrieved article and include a supporting sentence found in that article text. Invented quotations or URLs are discarded. Topics rotate with persisted research rounds and covered concept labels guide novel discovery. Wikipedia is community-edited, so this is grounded generation rather than independent factual certification.

The optional OpenAI provider instead researches facts with the Responses web-search tool, restricted to a per-world source allowlist. It is used only when explicitly selected. Local mode never falls back to it, even if an OpenAI key is present. Local generation and local embeddings require no paid API calls; internet access still supplies fresh source articles.

For local generation, the model selects a short source sentence with a literal answer appearing once, then returns three distractors and a bounded integer fact index. Code blanks the exact answer in the intact source sentence, inserts/shuffles the answer choice, maps the index to its real fact ID, and reveals the original attributed sentence as the explanation. Free questions use a four-choice Complete the discovery format. This avoids small-model wording, answer rewriting, and opaque-ID copying errors. Candidates must contain exactly four distinct options, fit question length and age bounds, and include source provenance. A separate model call checks source support, world relevance, ambiguity, answer uniqueness, and suitability. Failed or uncertain candidates do not enter the usable pool.

The default pipeline automatically publishes passing candidates. `QUIZQUEST_HUMAN_REVIEW=1` changes publication to a pending editorial queue. Local model JSON is independently type/shape checked before it can pass any gate. Automated evidence checks are probabilistic, not a factual guarantee. The recorded check date means the source was used for that research round, not that a person independently certified every statement.

## Novelty enforcement

The historical corpus keeps stable question IDs, normalized prompt fingerprints, unique canonical concept IDs, and supporting knowledge. Identical supporting knowledge is rejected even if wording differs. Embeddings combine the question and fact and are persisted with an embedding-model/prompt-version tag. Changing that tag refreshes cached vectors before comparison.

Nearby questions are compared by meaning against the candidate, including other candidates inserted in the same batch. The semantic judge rejects questions testing the same particular relationship; sharing a topic alone is allowed. Retired legacy demo questions remain in novelty comparisons, so upgrading cannot simply reintroduce their facts with fresh wording. Only approved questions can be delivered.

Normal gameplay excludes per-player exposures by question ID and concept ID as soon as a question is shown, including abandoned questions. Explicit review mode intentionally repeats missed concepts and cannot farm XP. No system can prove zero semantic repeats from unrestricted generated language; this design enforces exact constraints and adds model-based semantic rejection rather than claiming mathematical infinity.

## Durable refill scheduling

`refill_jobs` persists queued/running/ready/failed work. A partial unique index coalesces simultaneous requests for the same world, difficulty, and learning age. Another index permits only one globally running generation batch across workers. Generation heartbeats maintain the lease; stale jobs fail and become retryable after a worker crash. The API starts a worker by default, or a separate CLI worker can drain the same queue.

The refill trigger is an explorer's unseen, age-eligible stock. It is not the global number of questions. A player who has seen the entire current world still requests a new batch even when thousands of other questions exist. Successfully generated content is never discarded simply to satisfy a fixed total bank size.

The shared daily batch counter is an optional operator resource guard; zero disables the cap and is the free local default. Failed jobs have a cooldown. Foreground clients poll a durable job instead of queuing another batch on each poll. Missing local models, connection problems, invalid evidence, and provider failures preserve approved content and show a clear setup or preparation state. They do not trigger repetition, a fixed-bank fallback, or paid provider fallback. The local client permits a longer initial wait for CPU inference.

## Free local runtime

The setup script installs the official portable Ollama CLI and the selected models beneath local QuizQuest application data. It checks release metadata/checksums when available and archive integrity, validates extraction paths, and skips unneeded Nvidia/AMD files for this CPU setup. The launcher binds its isolated Ollama process to 127.0.0.1:11435 with cloud features disabled. No global PATH change, administrator installation, API key, or payment account is required. The provider itself allows only loopback endpoints and rejects cloud-model tags.

## Storage and migration

SQLite schema version two adds `client_seen`, `refill_jobs`, and `generation_budget` while preserving version-one game data. The fixed seed bank is opt-in via `QUIZQUEST_DEMO=1`; normal initialization retires legacy seed questions from play without deleting records referenced by old attempts. New AI questions persist across sessions and restarts.

Short-lived connections use foreign keys and WAL. `BEGIN IMMEDIATE` serializes exposure selection, answer scoring, job claims, and budget updates. Network calls happen outside these write transactions. Concurrent answer retries return previously stored feedback rather than awarding XP twice.

SQLite and exhaustive vector comparison suit the current deployment size. An indexed vector database is a future scaling step, not a pretend production adapter. Preserve question/concept IDs and all player exposures when migrating. A production API also requires rate limiting, HTTPS, protected model credentials, backups, and appropriate editorial oversight.

## Windows build

PyInstaller dependency discovery runs with a temporarily restricted PATH to avoid collecting unrelated ICU libraries. The build restores PATH, includes third-party notices, and starts the actual executable with an isolated database and offscreen Qt. Its startup assertion requires an empty question table in AI mode, rather than the previous 108-question bank. The separate test suite covers generated-content arrival and gameplay through Qt interactions.
