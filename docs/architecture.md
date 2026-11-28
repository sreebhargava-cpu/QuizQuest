# Continuous AI question architecture

## Normal path

The desktop is a local PySide6 game with 200 authored starter questions and an automatically growing question cache. On launch or profile activation it asynchronously requests twelve new approved questions, independently of cached stock. On adventure start, it counts locally unseen questions. If enough are ready, the adventure starts immediately. If not, an asynchronous worker shows a preparation screen with partial-play controls while the backend researches and validates a new batch. While playing, low local stock also triggers background refills. The UI never blocks on a model call.

The desktop creates an anonymous backend explorer once per local explorer/backend URL, stores its bearer token locally, and incrementally synchronizes question exposure IDs using a persistent row cursor. Nicknames and local scores are not transmitted. Incoming question batches are bounded, validated, and inserted transactionally. HTTPS is required except on loopback; redirects are disabled. Local IDs, concepts, and question fingerprints prevent imports from replacing prior questions or erasing history.

## Research and automatic publication

There is no finite source-fact input file in the default worker path. Free local mode uses Ollama to propose a new topic, fetches real Wikipedia article excerpts through its public API, and extracts supported facts. Search queries include a world/subject anchor; title/category metadata must also match the selected world. Entertainment, fiction, and prediction pages are rejected, with a subject-specific fallback search when needed. Each fact must cite an actually retrieved article and include a supporting sentence found in that article text. Invented quotations or URLs are discarded. Topics rotate with persisted research rounds and covered concept labels guide novel discovery. Wikipedia is community-edited, so this is grounded generation rather than independent factual certification.

The optional OpenAI provider instead researches facts with the Responses web-search tool, restricted to a per-world source allowlist. It is used only when explicitly selected. Local mode never falls back to it, even if an OpenAI key is present. Local generation and local embeddings require no paid API calls; internet access still supplies fresh source articles.

Explicit hybrid mode uses cloud text generation/checks and local embeddings throughout. API/transport errors restart research locally without retrying a rejected cloud candidate's validation. Already approved content survives. A transactionally reserved daily cloud-attempt counter defaults to ten; exceeding it continues locally. A key alone never enables paid usage in free mode. No key is required for hybrid's local path.

`QUIZQUEST_CLOUD_PROVIDER=groq` uses Groq's structured chat API with public Wikipedia source extraction. The example configuration selects it for accounts on Groq Free. Groq's key is sent only to its fixed HTTPS API host, never to source retrieval or local embeddings. Token/request quotas are provider-enforced; the application cannot infer or enforce the account's billing tier from a key. The selected cloud key is required even if another provider's key exists, so Groq can never silently fall back to paid OpenAI. OpenAI remains an explicitly selectable cloud provider for existing configurations.

For local generation, the model selects a short source sentence with a literal answer appearing once, then returns three distractors and a bounded integer fact index. Code blanks the exact answer in the intact source sentence, inserts/shuffles the answer choice, maps the index to its real fact ID, and reveals the original attributed sentence as the explanation. Free questions use a four-choice Complete the discovery format. This avoids small-model wording, answer rewriting, and opaque-ID copying errors. Candidates must contain exactly four distinct options, fit question length and age bounds, and include source provenance. A separate model call checks source support, world relevance, ambiguity, answer uniqueness, and suitability. Failed or uncertain candidates do not enter the usable pool.

The default pipeline automatically publishes passing candidates. `QUIZQUEST_HUMAN_REVIEW=1` changes publication to a pending editorial queue. Local model JSON is independently type/shape checked before it can pass any gate. Automated evidence checks are probabilistic, not a factual guarantee. The recorded check date means the source was used for that research round, not that a person independently certified every statement.

## Novelty enforcement

The historical corpus keeps stable question IDs, normalized prompt fingerprints, unique canonical concept IDs, and supporting knowledge. Identical supporting knowledge is rejected even if wording differs. Embeddings combine the question and fact and are persisted with an embedding-model/prompt-version tag. Changing that tag refreshes cached vectors before comparison.

Nearby questions are compared by meaning against the candidate, including other candidates inserted in the same batch. The semantic judge rejects questions testing the same particular relationship; sharing a topic alone is allowed. Retired legacy demo questions remain in novelty comparisons, so upgrading cannot simply reintroduce their facts with fresh wording. Only approved questions can be delivered.

Normal gameplay excludes per-player exposures by question ID and concept ID as soon as a question is shown, including abandoned questions. Explicit review mode intentionally repeats missed concepts and cannot farm XP. No system can prove zero semantic repeats from unrestricted generated language; this design enforces exact constraints and adds model-based semantic rejection rather than claiming mathematical infinity.

## Durable refill scheduling

`refill_jobs` persists queued/running/ready/failed work. A partial unique index coalesces simultaneous requests for the same world, difficulty, and learning age. Another index permits only one globally running generation batch across workers. Generation heartbeats maintain the lease; stale jobs fail and become retryable after a worker crash. The API starts a worker by default, or a separate CLI worker can drain the same queue.

The refill trigger is an explorer's unseen, age-eligible stock. It is not the global number of questions. A player who has seen the entire current world still requests a new batch even when thousands of other questions exist. Successfully generated content is never discarded simply to satisfy a fixed total bank size.

The shared daily batch counter is an optional operator resource guard; zero disables the cap and is the local/hybrid default. Hybrid's separate cloud-attempt counter never caps local batches. Failed jobs have a cooldown. Foreground clients poll a durable job instead of queuing another batch on each poll. Missing local models, connection problems, invalid evidence, and provider failures preserve approved content and show a clear setup or preparation state. They do not trigger repetition or paid fallback in free mode.

`login_refills` persists an explorer-scoped, idempotent visit key and the question row baseline at login. Starter IDs and earlier approved content never count toward its target. The scheduler rotates through unlocked worlds, shares durable jobs, and caps final candidate batches to the remaining target. New approvals still count if consumed before the top-up finishes. The server continues after the desktop closes. Failed jobs or ten unsuccessful/insufficient rounds pause the top-up without affecting play; the next visit can request another. Separate visits may benefit from the same newly approved content.

## Free local runtime

The setup script installs the official portable Ollama CLI and the selected models beneath local QuizQuest application data. It checks release metadata/checksums when available and archive integrity, validates extraction paths, and skips unneeded Nvidia/AMD files for this CPU setup. The launcher binds its isolated Ollama process to 127.0.0.1:11435 with cloud features disabled. No global PATH change, administrator installation, API key, or payment account is required. The provider itself allows only loopback endpoints and rejects cloud-model tags.

## Storage and migration

SQLite schema version two uses additive tables for `client_seen`, `refill_jobs`, `generation_budget`, `hybrid_cloud_budget`, and `login_refills`, while preserving earlier game data. Normal initialization idempotently loads the 200 starters with retained legacy IDs. Previously auto-retired starters are restored without changing exposures or attempts. Editorially rejected entries remain rejected. `QUIZQUEST_STARTER=0` disables the base for isolated pipeline tests; `QUIZQUEST_DEMO=1` retains the original 108-question test fixture. New AI questions persist across sessions and restarts.

Short-lived connections use foreign keys and WAL. `BEGIN IMMEDIATE` serializes exposure selection, answer scoring, job claims, and budget updates. Network calls happen outside these write transactions. Concurrent answer retries return previously stored feedback rather than awarding XP twice.

SQLite and exhaustive vector comparison suit the current deployment size. An indexed vector database is a future scaling step, not a pretend production adapter. Preserve question/concept IDs and all player exposures when migrating. A production API also requires rate limiting, HTTPS, protected model credentials, backups, and appropriate editorial oversight.

## Windows build

PyInstaller dependency discovery runs with a temporarily restricted PATH to avoid collecting unrelated ICU libraries. The build restores PATH, includes third-party notices, and starts the actual executable with an isolated database and offscreen Qt. Its startup assertion requires 200 approved starter questions. Network login generation is disabled only for this isolated smoke test. The separate suite covers login generation and gameplay through Qt interactions.
