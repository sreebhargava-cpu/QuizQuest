# Continuous AI question architecture

## Normal path

The desktop is a local PySide6 game with an automatically growing question cache. It starts without the old demo bank. On adventure start, it counts locally unseen questions. If enough are ready, the adventure starts immediately. If not, an asynchronous worker shows a preparation screen while the backend researches and validates a new batch. While playing, low local stock triggers background refills. The UI never blocks on a model call.

The desktop creates an anonymous backend explorer once per local explorer/backend URL, stores its bearer token locally, and incrementally synchronizes question exposure IDs using a persistent row cursor. Nicknames and local scores are not transmitted. Incoming question batches are bounded, validated, and inserted transactionally. HTTPS is required except on loopback; redirects are disabled. Local IDs, concepts, and question fingerprints prevent imports from replacing prior questions or erasing history.

## Research and automatic publication

There is no finite source-fact input file in the default worker path. Each refill researches new stable educational relationships from a per-world domain allowlist with the Responses web-search tool. Research topics rotate with persisted generation rounds. Covered concept labels are supplied as exclusions. Structured extraction accepts only source URLs that actually appear in the response's authoritative citation annotations.

Generated candidates must agree with their supplied answer, contain exactly four distinct options, fit question length and age bounds, and include source provenance. A separate model call checks source support, ambiguity, answer uniqueness, and suitability. Failed or uncertain candidates do not enter the usable pool.

The default pipeline automatically publishes passing candidates. `QUIZQUEST_HUMAN_REVIEW=1` changes publication to a pending editorial queue. Automated evidence checks are probabilistic, not a factual guarantee. The recorded check date means the source was used for that research round, not that a person independently certified every statement.

## Novelty enforcement

The historical corpus keeps stable question IDs, normalized prompt fingerprints, unique canonical concept IDs, and supporting knowledge. Identical supporting knowledge is rejected even if wording differs. Embeddings combine the question and fact and are persisted with an embedding-model/prompt-version tag. Changing that tag refreshes cached vectors before comparison.

Nearby questions are compared by meaning against the candidate, including other candidates inserted in the same batch. The semantic judge rejects questions testing the same particular relationship; sharing a topic alone is allowed. Retired legacy demo questions remain in novelty comparisons, so upgrading cannot simply reintroduce their facts with fresh wording. Only approved questions can be delivered.

Normal gameplay excludes per-player exposures by question ID and concept ID as soon as a question is shown, including abandoned questions. Explicit review mode intentionally repeats missed concepts and cannot farm XP. No system can prove zero semantic repeats from unrestricted generated language; this design enforces exact constraints and adds model-based semantic rejection rather than claiming mathematical infinity.

## Durable refill scheduling

`refill_jobs` persists queued/running/ready/failed work. A partial unique index coalesces simultaneous requests for the same world, difficulty, and learning age. Another index permits only one globally running paid batch across workers. Generation heartbeats maintain the lease; stale jobs fail and become retryable after a worker crash. The API starts a worker by default, or a separate CLI worker can drain the same queue.

The refill trigger is an explorer's unseen, age-eligible stock. It is not the global number of questions. A player who has seen the entire current world still requests a new batch even when thousands of other questions exist. Successfully generated content is never discarded simply to satisfy a fixed total bank size.

The shared daily batch counter is an optional operator cost guard; zero disables the cap. Failed jobs have a cooldown to prevent repeated paid retries. Foreground clients poll a durable job instead of queuing a paid batch on each poll. Missing credentials, quota problems, invalid evidence, and provider failures preserve existing approved content and expose a clear connection or preparation state. They do not trigger repetition or a silent fixed-bank fallback.

## Storage and migration

SQLite schema version two adds `client_seen`, `refill_jobs`, and `generation_budget` while preserving version-one game data. The fixed seed bank is opt-in via `QUIZQUEST_DEMO=1`; normal initialization retires legacy seed questions from play without deleting records referenced by old attempts. New AI questions persist across sessions and restarts.

Short-lived connections use foreign keys and WAL. `BEGIN IMMEDIATE` serializes exposure selection, answer scoring, job claims, and budget updates. Network calls happen outside these write transactions. Concurrent answer retries return previously stored feedback rather than awarding XP twice.

SQLite and exhaustive vector comparison suit the current deployment size. An indexed vector database is a future scaling step, not a pretend production adapter. Preserve question/concept IDs and all player exposures when migrating. A production API also requires rate limiting, HTTPS, protected model credentials, backups, and appropriate editorial oversight.

## Windows build

PyInstaller dependency discovery runs with a temporarily restricted PATH to avoid collecting unrelated ICU libraries. The build restores PATH, includes third-party notices, and starts the actual executable with an isolated database and offscreen Qt. Its startup assertion requires an empty question table in AI mode, rather than the previous 108-question bank. The separate test suite covers generated-content arrival and gameplay through Qt interactions.
