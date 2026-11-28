# Architecture decisions

## One game engine, two entry points

The desktop and HTTP API share `GameEngine`; there is no independent scoring implementation to drift. The desktop uses its local repository directly. It imports approved question packs asynchronously through a bounded HTTP download and never needs an AI key. The hosted API can support other clients with bearer-authenticated profiles. It does not synchronize the desktop profile automatically.

## Data and consistency

The repository initializes schema version one and a source-controlled starter bank idempotently. Existing rows and progress are preserved on restart. Connections enable foreign keys and WAL; writes use `BEGIN IMMEDIATE` so simultaneous sessions cannot select the same unseen concept for one player. Exposure is recorded on delivery, rather than waiting for a submitted answer. Scoring, profile XP, per-session XP, adaptation, completion, and achievement updates share a transaction. Repeated submissions return stored feedback without awarding points again.

Tables: `questions`, `players`, `sessions`, `exposures`, `attempts`, `achievements`, `settings`, and `generation_runs`. Unique indexes constrain fingerprints, concept IDs, per-player exposures, session answers, and daily sessions. No destructive reset is performed at startup. A newer schema version fails closed instead of silently opening an incompatible database.

The source question bank is immutable by convention. New versions should use new question/concept IDs rather than changing already played answers. A future schema migration must preserve exposure and answer keys.

## Selection and progression

Normal selection first excludes seen concepts and questions, then applies world unlocks and learning-age bounds. It chooses the nearest available difficulty and the lowest global exposure count, with random tie breaks. Two consecutive successes raise the target difficulty; two misses lower it. These are small understandable heuristics, not a psychometric ability estimate. Difficulty preferences can be fixed per adventure. Session length is limited to available concepts and never padded with repeats.

Correct answers earn `15 + 5*difficulty + 2*min(streak,5)` XP; an incorrect answer earns 5 XP for learning. Every 150 XP earns a level. Daily completion adds 50 XP once; boss completion adds 25 XP. Review attempts earn no XP and leave the ordinary answer streak unchanged. Daily quests and day streaks use the host's local date and are not tamper-resistant competitive rewards.

## Grounded generation and semantic review

The worker uses a finite trusted fact catalogue maintained by an operator. Each fact includes a stable concept ID, answer, evidence statement, HTTPS source, source title, check date, world, difficulty, and optional age bounds. No personal profile data is sent to the model.

The structured candidate schema requires four options. Validation checks distinct options, answer bounds, length, provenance, age range, and exact normalized agreement with the grounded answer. A second model call checks answer uniqueness, support, ambiguity, and suitability. This is a useful filter, not proof of correctness. Only a human reviewer can promote a pending candidate to approved.

Persisted embeddings are tagged with their model ID. Cached vectors are refreshed when the embedding model changes. All approved and pending questions, including candidates from the current batch, participate in nearest-neighbour cosine comparison. Review notes identify the closest question and score. High similarity flags a question for closer inspection; it does not automatically prove duplication. Editors must reject rewordings of existing facts and use consistent concept IDs. Rejected rows keep their concept IDs, preventing automatic regeneration of the same rejected fact. Invalid candidates rejected before insertion remain eligible for a later worker attempt.

The current in-process comparison is suitable for a small question pool. A larger service should replace it with a tested PostgreSQL repository and pgvector index, including migrations and vector model versioning. No unused PostgreSQL code or assumed production deployment is included.

## Operational boundaries

The desktop is offline-first and has no telemetry. JSON exports contain only the selected explorer's display profile, discoveries, and twelve most recent adventure summaries, never tokens. Settings are device-wide. Windows process logs stay in local application data. Protect the computer's user account and backup the SQLite file using SQLite's backup mechanism while the app is open.

The API is intended for localhost development until deployed behind HTTPS and rate limiting. Public packs expose question answers by design, so this is a learning app rather than a secure examination system. Admin endpoints use a separate environment-supplied bearer secret. The desktop imports content only from an explicitly configured trusted backend, enforces a 3 MB/500 question limit, and disables redirects. A backend operator remains responsible for content accuracy, rights, appropriate retention, and approval policy.

## Windows packaging

The build script temporarily restricts PATH to the virtual environment, its base Python installation, and Windows system directories during PyInstaller dependency discovery. This prevents unrelated native tools from supplying an incompatible unversioned ICU DLL ahead of Windows' own ICU implementation. It restores PATH before returning and then smoke-tests the actual executable with an isolated temporary database and an offscreen Qt platform. No persistent system settings change.
