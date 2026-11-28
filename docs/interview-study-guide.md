# QuizQuest: Complete Project Briefing and Interview Study Guide

**Purpose:** understand, demonstrate, debug, and defend this project without memorising a script.

**Reviewed:** 28 November 2026. Application version: **0.4.0**. Implementation reference: [commit 54bbbe7](https://github.com/sreebhargava-cpu/QuizQuest/tree/54bbbe7b5cf3f932c59e8ebeb8784d15fa8afc55). The suite contains **62 test cases**, including parameterised cases; the last full local run passed all 62. Test collection was rechecked while preparing this guide.

This document describes the implemented desktop prototype. Proposed story missions, reasoning coaching, interactive challenges, curiosity trails, and mastery maps are future ideas. They are not implemented features.

## Contents

1. [Your project pitch](#1-your-project-pitch)
2. [What the application actually does](#2-what-the-application-actually-does)
3. [Prerequisites and study order](#3-prerequisites-and-study-order)
4. [Repository map](#4-repository-map)
5. [Architecture and responsibility boundaries](#5-architecture-and-responsibility-boundaries)
6. [Workflow A: launch and login generation](#6-workflow-a-launch-and-login-generation)
7. [Workflow B: playing and scoring](#7-workflow-b-playing-and-scoring)
8. [Workflow C: researching and validating a question](#8-workflow-c-researching-and-validating-a-question)
9. [How repetition is controlled](#9-how-repetition-is-controlled)
10. [Groq, Ollama, and fallback](#10-groq-ollama-and-fallback)
11. [Database design and transactions](#11-database-design-and-transactions)
12. [HTTP API, identity, and client imports](#12-http-api-identity-and-client-imports)
13. [Threads, jobs, retries, and recovery](#13-threads-jobs-retries-and-recovery)
14. [Security and privacy boundaries](#14-security-and-privacy-boundaries)
15. [Testing, packaging, and CI](#15-testing-packaging-and-ci)
16. [Running and troubleshooting](#16-running-and-troubleshooting)
17. [Development workflow and practice exercises](#17-development-workflow-and-practice-exercises)
18. [Interview demonstration](#18-interview-demonstration)
19. [Questions an interviewer may ask](#19-questions-an-interviewer-may-ask)
20. [Limitations you should acknowledge](#20-limitations-you-should-acknowledge)
21. [Study sessions and readiness assessment](#21-study-sessions-and-readiness-assessment)
22. [One-page revision sheet](#22-one-page-revision-sheet)
23. [Glossary](#23-glossary)
24. [Project handoff checklist](#24-project-handoff-checklist)

## 1. Your project pitch

### A short introduction

> QuizQuest is a Python desktop learning game with 200 bundled questions and a backend that prepares new source-backed questions. Players can start immediately, while Groq or local Ollama generates and validates more content in the background. SQLite preserves progress and question exposure history, and the game adds adaptive difficulty, levels, and review mode.

### A longer explanation

> I built an AI-assisted desktop quiz application using PySide6, FastAPI, and SQLite. The main design problem was making live question generation useful despite network delays, free API quotas, model errors, and duplicate content. I separated local gameplay from backend generation, added a starter pack, and made generation asynchronous and durable. The pipeline extracts evidence from retrieved sources, checks candidate questions, and combines exact constraints with semantic duplicate checks. Hybrid mode prefers Groq and falls back to local Ollama on API failures. The project has tests for gameplay, concurrency, persistence, question validation, provider protocols, and the desktop interface.

Use this explanation only after you can demonstrate each claim in the code. Be candid about AI assistance. Identify the requirements and decisions you understand, the bugs you investigated, and the changes you can make independently.

### A defensible résumé description

> Developed an AI-assisted Python learning game using PySide6, FastAPI, and SQLite, with 200 starter questions, durable background question generation, Groq/Ollama fallback, persistent exposure tracking, and 62 automated test cases.

Do not claim measured learning improvement, production-scale usage, perfect AI accuracy, or mathematically infinite unique questions. Those results have not been established.

## 2. What the application actually does

| Capability | Implemented behaviour |
|---|---|
| Immediate play | Loads 200 authored starter questions across six worlds |
| Fresh content | Desktop requests a target of 12 new approvals on launch or explorer switch |
| Login meaning | Local explorer activation; there is no email/password sign-in system |
| Continued generation | Low eligible stock can trigger additional small batches during play |
| Hybrid mode | Selected cloud provider first, local Ollama fallback on cloud HTTP/transport failure |
| Evidence | Groq/local research uses retrieved Wikipedia excerpts and evidence checks |
| History | Normal selection excludes previously exposed question IDs and concept IDs |
| Progress | XP, streaks, levels, achievements, discoveries, and sessions persist locally |
| Adaptation | Two consecutive correct/incorrect answers adjust requested difficulty |
| Review | Explicitly revisits missed questions without awarding answer XP or extending streaks |
| Offline use | Starter questions and cached unseen content remain playable |
| Packaging | Windows desktop executable; models and backend are installed/run separately |

The six worlds are Space Explorer, Animal Kingdom, Science Lab, World Explorer, Sports Arena, and Brain Zone. Sports and Brain Zone unlock at level 2. The boss challenge unlocks at level 3.

The 200 starters are bundled educational content. They are validated for application structure when loaded; they were not created by the live evidence-retrieval pipeline. Their general learning references should not be described as an independent citation audit of every starter fact.

**Check yourself:** explain why an application can have 200 questions in its database and still need fresh generation for a particular player.

## 3. Prerequisites and study order

Learn each concept, then find its use in QuizQuest.

| Topic | What you need to understand | Project example |
|---|---|---|
| Python functions/classes | Arguments, return values, instance state, composition | `GameEngine`, `RefillService` |
| Dataclasses | A structured Python value object | `Question`, `World` |
| Inheritance | Reusing behaviour and overriding selected operations | `GroqProvider` extends `OllamaProvider` |
| Exceptions | Expected failures versus programming defects; cleanup | Provider calls and database context manager |
| Context managers | Resources close and transactions roll back on failure | `Database.connect()` |
| JSON | Serialising Python data for HTTP and storage | Question payloads and feedback |
| SQL | `SELECT`, joins, `NOT EXISTS`, constraints, indexes | Eligibility and exposure tracking |
| Transactions | Related writes succeed or fail together | Answer scoring and job claims |
| HTTP | Methods, JSON bodies, headers, response codes | FastAPI routes and HTTPX clients |
| Authentication | A token identifies its holder | Anonymous explorer bearer tokens |
| GUI event loop | Blocking the main thread freezes interaction | Qt widgets versus `AIRefiller` |
| Concurrency | Overlapping requests can race over shared state | Duplicate answer submissions |
| Tests/mocks | Verify your code without depending on external services | `httpx.MockTransport`, `TestClient` |
| AI foundations | Inference, structured output, embeddings, similarity | Question pipeline |
| Git | Commits, diffs, branches, secrets exclusion | Repository and `.gitignore` |

Recommended reading order: `models.py` → `database.py` → `engine.py` → desktop launch/play methods → stream client → API routes → refill scheduler → AI pipeline → provider adapters → tests.

Do not begin by trying to memorise the entire GUI file. First learn the data and business rules it calls.

## 4. Repository map

Paths in this table are relative to the repository root. They are code-navigation references, not commands to execute.

| File | Responsibility and reading goal |
|---|---|
| `desktop/main.py` | Creates Qt application, theme, icon, logging, and main window |
| `desktop/window.py` | Screens, navigation, local gameplay, login requests, background-worker callbacks |
| `desktop/stream.py` | Anonymous backend identity, incremental seen sync, HTTP requests, imports, polling, QThread |
| `desktop/art.py` | Painted world illustrations and adventure map |
| `desktop/theme.py` | Qt styling |
| `quizquest/models.py` | Question structure, validation, normalisation, fingerprints, cosine similarity |
| `quizquest/database.py` | Schema, transactions, starter loading, preservation of older data |
| `quizquest/engine.py` | Eligibility, delivery, scoring, adaptation, review, achievements, exportable data |
| `quizquest/worlds.py` | World definitions, unlock levels, difficulty labels, achievement definitions |
| `quizquest/data/starter_questions.json` | Normal 200-question starter pack |
| `quizquest/data/questions.json` | Original 108-question fixture retained for demo/testing |
| `scripts/build_starter.py` | Rebuilds the 200-question pack while retaining legacy IDs |
| `backend/main.py` | FastAPI models, authentication dependencies, routes, application lifecycle |
| `backend/refills.py` | Durable jobs, stock calculation, single-worker claim, budgets, batch execution |
| `backend/login_refills.py` | Per-visit targets, fresh-content baseline, batch chaining |
| `backend/ai.py` | Provider-independent pipeline and optional OpenAI implementation |
| `backend/local_ai.py` | Ollama calls, public source retrieval, evidence extraction, controlled question construction |
| `backend/groq_ai.py` | Groq structured chat calls with local embeddings and public source retrieval |
| `backend/hybrid_ai.py` | Cloud/local delegation and cloud-failure signal |
| `backend/providers.py` | Explicit provider selection and setup messages |
| `backend/worker.py` | Command-line worker entry point |
| `scripts/start_free.ps1` | Runtime/model setup, backend launch, desktop configuration and launch |
| `scripts/build_windows.ps1` | Tests, PyInstaller packaging, notices, packaged startup check |
| `scripts/smoke_packaged.py` | Starts actual executable in an isolated profile and checks 200 starters |
| `tests/` | Behavioural examples and regression tests |
| `.github/workflows/test.yml` | Windows test matrix and tag-triggered build job |

Public code reference: [repository at the reviewed commit](https://github.com/sreebhargava-cpu/QuizQuest/tree/54bbbe7b5cf3f932c59e8ebeb8784d15fa8afc55).

## 5. Architecture and responsibility boundaries

```mermaid
flowchart LR
    Player[Player] --> UI[PySide6 desktop]
    UI --> Engine[Local GameEngine]
    Engine --> LocalDB[(Desktop SQLite database)]
    UI --> Client[AIRefiller and HTTP client]
    Client --> API[FastAPI backend]
    API --> Pool[(AI pool SQLite database)]
    Worker[Refill worker] --> Pool
    Worker --> Pipeline[BatchPipeline]
    Pipeline --> Hybrid[Hybrid provider]
    Hybrid --> Groq[Groq text inference]
    Hybrid --> Ollama[Local Ollama]
    Groq --> Wiki[Wikipedia research via application]
    Ollama --> Wiki
```

The final two arrows describe application-level research paths: Wikipedia retrieval is performed by Python HTTP requests, not by granting the Groq model unrestricted browser access.

### Five responsibilities

1. **Presentation:** render pages, accept button/keyboard input, show feedback.
2. **Gameplay domain:** decide which questions can be played and how scores change.
3. **Transport:** communicate with the backend, authenticate, poll, and import content.
4. **Scheduling:** decide what generation work is needed and ensure it survives requests.
5. **Generation:** retrieve evidence, construct questions, validate, and reject duplicates.

The key boundary: **normal desktop gameplay is local**. `MainWindow.submit()` calls `GameEngine.answer()`. It does not call the remote answer endpoint for every click. The API also exposes session/answer routes, but those are a second interface to the engine, not the desktop's normal scoring transport.

### Two databases in the current hybrid installation

| Store | Current role |
|---|---|
| `%LOCALAPPDATA%\QuizQuest\quizquest.db` | Desktop profiles, scores, exposures, cached questions, settings |
| `%LOCALAPPDATA%\QuizQuest\ai-pool.db` | Dedicated hybrid backend corpus, anonymous identities, generation jobs, budgets |

The dedicated AI pool was initialised from the existing corpus to retain known questions for duplicate comparisons. Subsequent questions move from the pool to the desktop through validated API imports. The files are not automatically mirrored databases.

A simpler installation can share one database. Separate pools are supported through `QUIZQUEST_BACKEND_DB`. A worker's single-running-job guarantee applies **within its database**, not across every database on the computer.

## 6. Workflow A: launch and login generation

### Step 1: launch services and desktop

The current desktop shortcut selects hybrid mode and backend port **8001**. The launcher:

1. Finds or creates the Python virtual environment.
2. Ensures the portable Ollama runtime is installed.
3. Uses local Ollama at `127.0.0.1:11435`, with its cloud features disabled.
4. Ensures the configured generation and embedding models are available.
5. Reuses a healthy backend with the selected mode or starts one.
6. Saves the backend URL and enables AI in desktop settings.
7. Opens the PySide6 application.

The free-only launcher normally uses backend port 8000. A mismatched service on the requested port is not silently replaced. The generic independent Ollama default, 11434, differs from this launcher's isolated 11435.

### Step 2: initialise local data

`Database()` creates missing schema objects and checks `PRAGMA user_version`. Normal startup inserts the 200 starters idempotently. Existing IDs, exposures, attempts, and progress remain intact. Starters automatically retired by the earlier AI-only version can be restored; deliberate editorial rejections are preserved.

`MainWindow` restores the active local explorer or creates one. The normal home screen is usable before generation finishes.

### Step 3: start a background visit request

Qt schedules `login_refresh()` after initial window setup. It creates a UUID visit key and starts an `AIRefiller` thread. Creating a new explorer or switching to a different explorer also requests a visit refill. Ordinary navigation and switching to the already active explorer do not.

The client looks up an anonymous backend identity for this **local explorer plus backend URL**. On first use it sends the learning age and generic name `Explorer`, then stores the returned identity/token privately in local settings.

### Step 4: synchronise seen IDs

Local exposure rows have SQLite row IDs. The client remembers a cursor and sends only newer exposure question IDs, in chunks of at most 500. The cursor advances after successful synchronisation. An authentication failure can cause one identity renewal and resynchronisation.

This avoids uploading the entire exposure list on every request. It assumes exposure history is preserved rather than deleted and recreated arbitrarily.

### Step 5: create a durable login campaign

The authenticated client calls `POST /v1/me/login-refills` with a visit key and target 12. The API accepts targets from 10 through 15.

The backend records:

- The anonymous explorer ID and visit key.
- The target and currently unlocked world list calculated on the backend.
- A baseline equal to the current maximum question row ID.
- The current generation job and number of rounds scheduled.

`UNIQUE(player_id, session_key)` makes a repeated request for the same visit idempotent. A different visit key requests a new target.

### Step 6: count fresh approvals, then chain batches

A question counts toward the visit if it is approved, is newer than the baseline, is not a starter ID, and matches the campaign's worlds and learning age. Existing starters and older AI questions do not satisfy the target. A newly generated question can still count after the explorer plays it.

The scheduler attaches/coalesces a job and rotates worlds across rounds. A typical hybrid candidate batch is five; candidates can fail validation. Three batches of five candidates do not guarantee fifteen approved questions.

At each scheduling pass:

```text
If new approved count has reached target:
    mark campaign ready
Else if its current job is queued/running:
    continue waiting
Else if that job failed, or ten rounds have been scheduled:
    mark campaign failed with an explanatory message
Else:
    queue/coalesce the next world's batch
```

The final requested candidate batch is limited to the remaining target. Independent/concurrent work can also contribute fresh content, so the target is not a universal hard cap on all questions created during a visit.

### Step 7: import and report progress

The client polls approximately every two seconds and imports newly available approved content. It displays progress such as `3 / 12`. A full batch does not need to finish before approved questions become available.

```mermaid
sequenceDiagram
    participant UI as Desktop UI
    participant Client as Background client
    participant API as FastAPI
    participant DB as AI pool
    participant Worker as Worker and pipeline
    UI->>Client: Start visit with UUID
    Client->>API: Authenticate and sync seen IDs
    Client->>API: POST login-refills, target 12
    API->>DB: Persist baseline and visit key
    API->>DB: Queue or reuse a job
    API-->>Client: Campaign status
    Worker->>DB: Claim queued job
    Worker->>Worker: Research, generate, check
    Worker->>DB: Commit each approved question
    loop Until ready, failed, or desktop cancellation
        Client->>API: GET login-refills/id
        API->>DB: Read progress and advance campaign
        API-->>Client: Count and new approved questions
        Client->>UI: Status signal
    end
```

**Important:** twelve is a target, not a promise that every visit completes it. Source failures, unavailable models, rejected content, budgets, and quotas can prevent completion. Closing the desktop stops that client's polling; persisted backend work can continue while its server remains running. A new app launch creates a new visit rather than automatically reusing the previous visit key.

The campaign often remains labelled `queued` while its attached batch job is `running`. Read both records when debugging.

## 7. Workflow B: playing and scoring

### Starting an adventure

`MainWindow.launch()` determines the world/mode and desired count. If AI is enabled and local stock is insufficient, the UI enters a preparation page. Normal and surprise adventures can offer a shorter round from questions already ready. The desktop does not offer this shortcut for daily or boss modes.

When enough content is available, `GameEngine.start()` checks settings and unlock rules, creates a session, and delivers the first question in a write transaction.

### Eligibility

For normal play, a question must:

- Have `status='approved'`.
- Match the explorer's learning age.
- Match the selected world, or be in an unlocked world for a mixed adventure.
- Have neither its question ID nor concept ID recorded as exposed for that explorer.

Selection prefers the difficulty closest to the session's requested difficulty, then questions with fewer global exposures. A shuffle breaks otherwise equal choices. This is heuristic adaptation and balancing, not a trained recommendation model.

### Exposure happens before the answer

`_deliver()` records exposure when presenting a normal question. If the player closes or abandons the session, that question remains seen for future normal adventures. Resuming the same in-progress session can still show its current question; that is session continuity.

Record this distinction precisely:

- **Exposure:** the question was delivered.
- **Attempt:** an answer was submitted.

### Answer transaction

`GameEngine.answer()`:

1. Validates that the choice is an integer from 0 through 3.
2. Verifies session ownership.
3. Returns stored feedback if this session/question was already answered.
4. Verifies the question is current and the session is active.
5. Loads the correct answer from local storage.
6. Computes correctness, XP, streak, adaptation, and feedback.
7. Updates the player and session and inserts the attempt.
8. Finishes the session if its target is reached, awards achievements, and saves final feedback.

All these writes are inside one transaction. A repeated request returns the earlier result instead of adding XP again, even if the repeated choice differs.

### Exact scoring rules

For a correct ordinary answer:

```text
new_streak = previous_streak + 1
answer_xp = 15 + 5 × question_difficulty + 2 × min(new_streak, 5)
```

An incorrect ordinary answer awards 5 XP and resets the answer streak. A first correct difficulty-1 answer awards `15 + 5 + 2 = 22 XP`.

Level is `1 + total_xp // 150`. Level progress is `total_xp % 150`. Finishing a daily session adds 50 XP; finishing a boss session adds 25 XP. Answer feedback's `xp` field describes the answer reward, while session totals can include the completion bonus.

Two consecutive correct answers raise requested difficulty by one. Two consecutive incorrect answers lower it by one. Difficulty stays between 1 and 3; after adjustment, the local run counter resets. Question stock may force selection of the nearest available difficulty.

### Daily, boss, and review distinctions

Daily mode requests five questions and is unique per explorer/local day. Reopening the same daily request resumes/returns its existing session. Boss mode requests ten questions and requires 300 XP. Review chooses previously missed questions that have not subsequently been corrected in review; answer XP is zero and the player's answer streak does not grow.

The engine generally shortens a new session to available stock, even for special modes if called directly. Desktop preparation guards the normal daily/boss path, but do not claim the API universally enforces full-length special challenges. This is a game-balance limitation to improve before competitive use.

**Check yourself:** why can disabling a Submit button improve UX but still be insufficient to prevent duplicate rewards?

## 8. Workflow C: researching and validating a question

Primary files: [pipeline](https://github.com/sreebhargava-cpu/QuizQuest/blob/54bbbe7/backend/ai.py), [local research](https://github.com/sreebhargava-cpu/QuizQuest/blob/54bbbe7/backend/local_ai.py), [Groq adapter](https://github.com/sreebhargava-cpu/QuizQuest/blob/54bbbe7/backend/groq_ai.py).

### The provider contract

The pipeline expects operations with these responsibilities:

```python
discover(world, difficulty, age, excluded, size, round_number)  # evidence-backed facts
generate(facts)                                               # candidate questions
check(candidate, fact)                                        # valid flag and reason
embed(texts)                                                  # numeric vectors
same_concept(candidate, neighbours)                           # duplicate flag and reason
close()                                                      # release clients
```

There is no mandatory abstract base class enforcing this contract. It is an informal interface exercised through tests. An explicit protocol would be a reasonable future refactor.

### Stage 1: choose a research direction

The pipeline reads existing concept IDs and records a generation run. Topic directions rotate using the persisted run count. The model proposes a Wikipedia search query; existing concepts influence its prompt.

This is repeated research against changing source material, not repeatedly expanding a finite list in `facts.json`. The starter catalog and old fixture files have separate roles.

### Stage 2: retrieve relevant articles

The Groq/local path calls Wikipedia's public API from Python. It adds a subject anchor, fetches article introductions and metadata, and checks title/category text for relevance to the selected world. Fiction, entertainment, and prediction categories are rejected. A subject-specific fallback search is available.

The filtering is a heuristic. Keywords can miss useful articles or admit a misleading match. A science-fiction page containing “planet” is one reason negative filters are also needed.

### Stage 3: extract constrained evidence

The model selects a short supporting sentence, an answer occurring once in it, a topic, a concept label, and a source URL from the retrieved articles.

Code then checks that:

- The URL belongs to the articles actually retrieved.
- Evidence length is 20–300 characters.
- Normalised evidence is contained in the normalised source excerpt.
- The literal answer occurs exactly once with word boundaries.
- A usable canonical concept label can be formed.

Although the prompt requests verbatim copying, the implementation's containment test normalises text. That accepts some formatting/punctuation differences; it is not a byte-for-byte quotation proof or a guarantee of factual correctness.

### Stage 4: construct a controlled question

In the Groq/local path, the model returns a fact index and three plausible wrong answers. Python maps the fact index to the actual fact, blanks the answer in its evidence sentence, inserts the correct choice, and shuffles options.

Illustration only:

```text
Evidence: Europa is one of the four Galilean moons of Jupiter.
Answer: Jupiter
Question: Complete the discovery:
          Europa is one of the four Galilean moons of _____.
Options: Jupiter, Mars, Venus, Earth
```

The example illustrates construction; do not assume this exact fact is newly eligible in a particular database.

Python controls fact mapping and the correct answer because small models previously copied IDs or rewrote answers incorrectly. The model still supplies distractors, so ambiguity and plausibility require another check.

### Stage 5: validate structure and answer agreement

`Question.validate()` checks world/difficulty, four distinct normalised options, answer index, required content, reading limits, a usable HTTPS source URL, source date, and supported ages.

The pipeline separately verifies that the selected correct answer matches the extracted fact's answer after normalisation. Structured JSON alone would not establish that relationship.

### Stage 6: model review and novelty checks

A separate model call reviews evidence support, subject relevance, correctness, ambiguity, answer uniqueness, and suitability. Another meaning comparison may review nearby historical questions. These are separate invocations; they may use the same underlying model and therefore have correlated errors.

### Stage 7: publish passing content

By default, each passing question is inserted as approved with source metadata, embedding provenance, and a review note. Optional human-review mode inserts pending questions instead. Pending questions do not enter the playable pool.

Each approved candidate commits independently. A later failure does not roll back earlier approved candidates. A failed run can therefore have contributed usable content. Not every rejected candidate is retained as a full question row; run notes record rejection reasons.

### What this AI system is

It is inference-time, retrieval-backed question generation and checking. There is no model training or fine-tuning. Database growth does not update model weights. Avoid saying “the model learns every user's knowledge” or “we trained our own AI.”

The optional paid OpenAI path differs: it uses the Responses API's cited web research and then structured extraction. Its broad structure is similar, but it does not use the identical Wikipedia sentence-construction implementation. Your current configured cloud provider is Groq.

## 9. How repetition is controlled

There are two separate problems: **not showing stored content again to a player**, and **not generating a differently worded version of old knowledge**.

### Exact and semantic layers

| Layer | Mechanism | Limitation |
|---|---|---|
| Stable question ID | Primary key and per-player exposure | A new ID alone says nothing about meaning |
| Concept label | Unique concept IDs and concept exposure exclusion | Models can label the same relationship differently |
| Prompt fingerprint | SHA-256 of normalised wording, unique in storage | Rephrasing changes the fingerprint |
| Supporting fact fingerprint | Rejects previously stored normalised fact text | Equivalent facts can use different words |
| Embedding comparison | Searches nearby historical question/fact vectors | Similarity is imperfect and threshold-dependent |
| Meaning judge | Asks whether neighbours test the same specific relationship | Another probabilistic model decision |
| Database constraints | Enforce exact uniqueness during insertion | Cannot enforce semantic uniqueness in SQL |

### What normalisation means

`normalize()` applies Unicode NFKC normalisation, case folding, word extraction, and whitespace joining. `fingerprint()` hashes the result.

“MARS!” and “mars” normalise alike. This is useful for cosmetic changes, but punctuation stripping can also conflate mathematically meaningful text, such as negative signs. The normaliser is deliberately simple and should be improved/tested for richer mathematical content.

A hash detects equality of the chosen normalised representation. It does not establish truth, semantic equivalence, or encryption.

### Embeddings and cosine similarity

An embedding is a numeric representation of text. QuizQuest embeds:

```text
question prompt + "\nKnowledge: " + supporting fact
```

For vectors `a` and `b`:

```text
cosine(a,b) = dot(a,b) / (length(a) × length(b))
```

For `[1,0]` and `[0.8,0.6]`, cosine similarity is `0.8`. The default threshold is `0.78`. The pipeline selects the five nearest historical questions, and neighbours above the threshold are passed to the meaning judge. A high similarity score by itself does not automatically reject the candidate.

Questions about Mars's colour and Mars's moons share a topic but test different relationships. “Which planet is the Red Planet?” and a reworded question asking the same fact are duplicates in intent.

### Vector provenance

The stored vector tag includes the embedding model and `:question-fact-v2`. Old/missing vectors are refreshed when the tag changes. Hybrid mode always uses local embeddings so switching cloud/local text generation does not mix unrelated vector spaces.

The historical comparison includes existing question rows across statuses, including retired starter/demo content. It does not include every candidate that was discarded without insertion.

**Defensible claim:** persistent exact exposure exclusions plus layered semantic duplicate prevention. **Unproven claim:** zero semantic repetitions forever.

## 10. Groq, Ollama, and fallback

### Roles in your setup

| Component | Role |
|---|---|
| Groq | Hosts the selected text model and handles cloud structured generation/review |
| `openai/gpt-oss-20b` | Configured Groq model identifier; the name does not mean requests go to OpenAI |
| Ollama | Local model runtime/server |
| `qwen3:4b` | Local text generation/review model |
| `nomic-embed-text` | Local embeddings in either hybrid text path |
| Wikipedia API | Retrieved source excerpts for Groq/local research |

### Decision logic

```text
Free-only mode:
    use Ollama; an existing cloud key does not activate cloud usage

Hybrid mode:
    read the explicitly selected cloud provider
    if its key is missing or the daily cloud-attempt cap is reached:
        use local text generation
    otherwise:
        attempt the batch through that cloud provider
        if a cloud HTTP/transport error occurs:
            preserve earlier approvals
            restart research locally for this batch
```

The service handles `CloudUnavailable` and re-runs the pipeline with cloud delegation disabled. It does not simply ask a second validator to approve the same rejected candidate.

An invalid answer, malformed completed content, unsupported evidence, or semantic rejection is not automatically a reason to switch models until something accepts it. HTTP quota/authentication/network errors and content rejection are different failure classes.

The current exception wrapper covers the delegated provider operation, which can also retrieve sources or check local model availability. An HTTP exception from those nested operations can therefore trigger the same fallback signal. More precise endpoint/stage error classification is an observability improvement; do not claim every fallback proves Groq itself was unavailable.

Fallback choice lasts for the current batch. A later batch can attempt cloud again if its budget permits. There is no persistent account-wide circuit breaker or sophisticated quota backoff in this version.

### Two different budget settings

| Setting | Meaning of zero | Scope |
|---|---|---|
| `QUIZQUEST_DAILY_BATCH_LIMIT` | Disable the overall batch cap | Generation attempts in this pool/day |
| `QUIZQUEST_CLOUD_DAILY_BATCH_LIMIT` | Disable cloud attempts; stay local | Hybrid cloud attempts in this pool/day |

The hybrid cloud default is ten attempted batches per server-local calendar day. Failed attempts count. The reservation is made in a write transaction before network work. This is not ten individual questions and not a currency spending cap.

Account tier, provider quotas, and model availability remain external constraints. The application cannot inspect a key and guarantee that its account is on a free plan. Check current provider terms before a public demo or deployment.

**Check yourself:** why does Groq still need a running local embedding model in this design?

## 11. Database design and transactions

### Tables you must be able to explain

| Table | Purpose | Important integrity rule |
|---|---|---|
| `questions` | Metadata, JSON payload, status, vectors, review note | Unique ID, concept ID, and prompt fingerprint |
| `players` | Nickname, age, token hash, XP, streaks | Unique token hash; age constraint |
| `sessions` | Current question, mode, target, counters, completion | One daily session per player/day |
| `exposures` | Delivered normal questions | Unique player/question and player/concept |
| `attempts` | Answers, correctness, rewards, stored feedback | Unique session/question |
| `achievements` | Earned badges | Unique player/badge |
| `settings` | Local configuration and backend identities | Unique setting key |
| `client_seen` | Backend record of IDs seen by remote explorers | Unique player/question |
| `generation_runs` | Pipeline execution summaries | Stable run ID |
| `refill_jobs` | Durable queued/running/ready/failed work | Partial unique active/running indexes |
| `generation_budget` | Overall daily attempt counts | One row per day |
| `hybrid_cloud_budget` | Daily hybrid cloud attempt counts | One row per day |
| `login_refills` | Visit targets, baselines, current job, rounds | Unique player/visit key |

The schema uses relational columns for filtering and integrity, and JSON payloads for the complete question object and feedback. SQLite is not being used as a dedicated indexed vector database.

### Relationships

One player has many sessions, exposures, attempts, achievements, and login campaigns. One session has many attempts. Each exposure/attempt references a question. A campaign references its current refill job. Jobs are shared by matching world/difficulty/age rather than owned exclusively by one player.

### Why SQLite?

It fits a local desktop prototype: no separate database server, easy persistence, transactions, and constraints. The tradeoffs are write contention, a single-host storage model, limited migration tooling here, and increasingly expensive full-corpus vector work as the pool grows.

### How transactions work

`Database.connect(write=True)` opens a short-lived connection, enables foreign keys and WAL, then runs `BEGIN IMMEDIATE`. Success commits; an exception rolls back; the connection closes in either case. Connection timeout is 15 seconds.

`BEGIN IMMEDIATE` acquires the write transaction early. Two overlapping answer submissions cannot both observe “no previous attempt” and independently award XP without serialisation. Database uniqueness remains a final defence.

WAL allows readers to coexist with a writer more effectively. It does not create unlimited concurrent writers, remove locking, or make a laptop database a distributed system.

Network/model work happens outside the scheduler's long write transaction. Holding a database write lock while waiting minutes for a model would block unrelated progress updates.

### Partial unique indexes

```sql
CREATE UNIQUE INDEX one_active_refill
ON refill_jobs(world, difficulty, age)
WHERE state IN ('queued', 'running');

CREATE UNIQUE INDEX one_running_refill
ON refill_jobs((1))
WHERE state = 'running';
```

The first coalesces matching work. The second permits at most one running row in the pool. The constant expression is the same for every running job, so uniqueness prevents a second one.

### A read-only SQL inspection exercise

Save the following as a temporary Python file and run it with the project's interpreter. It reads the desktop database without initialising or seeding it:

```python
import os
import sqlite3
from pathlib import Path

path = Path(os.environ["LOCALAPPDATA"]) / "QuizQuest" / "quizquest.db"
with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as conn:
    rows = conn.execute("""
        SELECT world, COUNT(*)
        FROM questions
        WHERE status = 'approved'
        GROUP BY world
        ORDER BY world
    """).fetchall()
    print(rows)
```

Do not dump the `settings` table into screenshots: backend bearer tokens are stored there. For a live SQLite backup with WAL, use SQLite's backup operation rather than assuming copying the main `.db` file alone captures every committed write.

## 12. HTTP API, identity, and client imports

### Essential routes

| Method and route | Purpose | Access |
|---|---|---|
| `GET /health` | Configuration status, provider, selected cloud, key presence | Public |
| `POST /v1/players` | Create anonymous explorer and return token once | Public |
| `GET /v1/me` | Explorer profile | Bearer token |
| `POST /v1/me/seen` | Sync seen question IDs | Bearer token |
| `POST /v1/stream` | Get unseen stock and request a refill if low | Bearer token |
| `GET /v1/refills/{id}` | Read job status and partial approved content | Bearer token |
| `POST /v1/me/login-refills` | Start/resume a visit campaign | Bearer token |
| `GET /v1/me/login-refills/{id}` | Read visit progress and advance scheduling | Owner's bearer token |
| `POST /v1/sessions` | API-based session creation | Bearer token |
| `POST /v1/sessions/{id}/answers` | API-based scoring | Owner's bearer token |
| `POST /v1/sessions/{id}/next` | Advance an answered session | Owner's bearer token |
| `GET /v1/pool` | Latest up-to-500 approved editorial/offline payloads | Public |
| `/v1/admin/questions/...` | List/approve/reject pending content | Administrator token |

Other profile/collection/session read routes are available in the backend's `/docs` page. Ordinary job polling is read-only; campaign polling can queue its next batch. Shared job status is not an explorer-private campaign record.

### Status codes and validation

Pydantic validates request shapes and bounds. Missing/invalid explorer credentials produce 401. Cross-player session access fails ownership lookup. Invalid input normally produces 422; an exhausted pool can produce 409. Missing administrator configuration produces 503; invalid administrator credentials produce 403. Pending-only editorial transitions enforce their current state.

Authentication answers “who holds this token?” Authorisation answers “may this explorer read or change this record?” You need both.

### Three different identifiers

| Value | Purpose | Secret? |
|---|---|---|
| Groq API key | Backend authenticates to Groq | Yes |
| Explorer bearer token | Desktop authenticates as an anonymous backend explorer | Yes |
| Visit UUID | Deduplicates a particular login refill request | No authentication authority |

The backend stores SHA-256 token hashes rather than explorer tokens. The desktop must retain its actual token to authenticate. Hashing is suitable here because the generated token is high-entropy random data; do not present this as a password-storage design using a slow password hash.

### Import boundaries

The desktop permits HTTPS backends, with HTTP allowed for loopback development. It rejects credentials/query/fragment in backend URLs, disables redirects, caps a response at 3 MB, accepts at most 40 question payloads per import, validates each question, then inserts with `INSERT OR IGNORE`.

Imports cannot replace an existing question with the same ID or bypass local exact concept/prompt constraints. They do not rerun the entire model/evidence pipeline locally. Selecting a trusted backend is still a trust decision.

`/v1/stream` is a JSON stock/refill endpoint. The UI polls for approved questions. This is not WebSocket communication, server-sent events, or live token-by-token LLM streaming. HTTPX's response streaming is used to read/cap the body.

### Safe offline API exercise

Run this from the source checkout after installing development dependencies. It uses a temporary database and no generation worker, so it does not consume a live model quota:

```python
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["QUIZQUEST_AI_PROVIDER"] = "ollama"
os.environ["QUIZQUEST_STARTER"] = "1"

from fastapi.testclient import TestClient
from backend.main import create_app

with TemporaryDirectory() as folder:
    app = create_app(Path(folder) / "practice.db", auto_worker=False)
    with TestClient(app) as api:
        player = api.post("/v1/players", json={"age": 10}).json()
        headers = {"Authorization": "Bearer " + player["token"]}
        result = api.post(
            "/v1/me/login-refills",
            headers=headers,
            json={"session_key": "practice-session-0001", "target": 12},
        )
        assert result.status_code == 200
        print(result.json()["state"], result.json()["target"])
        # Expected: queued 12. No worker performs network generation.
```

## 13. Threads, jobs, retries, and recovery

### Know the three execution contexts

| Context | Work |
|---|---|
| Qt main thread | UI events, widget rendering, local game actions |
| Desktop `AIRefiller` QThread | HTTP requests, polling, imports, status signals |
| Backend worker thread | Durable queue consumption and generation pipeline |

The backend itself and Ollama also run as separate operating-system processes. Inference is performed by external services/runtime processes, not by a giant language model running inside the Qt event handler.

Qt signals carry status/results back to main-window callbacks. Worker lifetime is tracked in `self.jobs`; cancellation is cooperative through interruption checks. A network call already in progress can take until its timeout to finish. Closing while jobs are active can require dismissing a stopping notice and closing again after the thread stops.

### Durable state versus an in-memory task

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker claims in a transaction
    running --> ready: at least one approval
    running --> failed: failure or no approvals
    running --> failed: stale lease
```

A job marked ready means that batch produced approvals. It does not mean the login campaign reached twelve. A campaign can queue further batches.

Heartbeats update the running lease. Work older than 600 seconds without an update is treated as stale. A recent failed matching job is returned during a 60-second cooldown, rather than immediately launching another attempt. Stale recovery fails work and permits later requests to try again; it does not resume midway through an interrupted LLM response.

The main backend loop consumes jobs repeatedly. It can also run as a dedicated CLI worker with inline work disabled. These are the same SQLite queue semantics, not Celery, Redis, or a distributed message broker.

### Idempotency examples

- Same answer submission: stored feedback, no second XP award.
- Same daily request: same player/day session.
- Same visit key: same campaign.
- Same question import: existing exact rows are ignored.
- Concurrent matching refill requests: share an active job.

Idempotency does not mean the application has exactly-once delivery across every network failure. It means specific repeated operations have defined repeat-safe effects.

## 14. Security and privacy boundaries

What exists:

- Provider credentials stay in backend configuration, outside desktop question payloads.
- `.env` is ignored by Git; health responses do not return key values.
- Separate HTTP clients keep Groq credentials away from Wikipedia and local embeddings.
- Local Ollama endpoints are restricted to loopback, and cloud-tagged local models are rejected.
- The desktop normally sends generic explorer identity, age, and seen IDs, not nickname/score history.
- Tokens and ownership checks protect explorer-specific API operations.
- Input schemas, bounds, SQL parameters, and database constraints validate critical boundaries.

What this does not establish:

- `.env` exclusion is not encryption or a secret vault. Local settings also contain usable bearer tokens.
- The UI hides answers before submission, but full cached question payloads and the public pool include answers. This is unsuitable for a secure examination or adversarial leaderboard.
- Health saying “configured” means configuration/key presence, not a successful inference or quota check.
- Model prompting does not prove resistance to prompt injection. Retrieved articles remain untrusted data even when instructions tell a model to ignore embedded commands.
- Loopback HTTP is a local development choice. An internet deployment needs HTTPS and more operational controls.
- There is no full account lifecycle with password recovery, token expiry/rotation, verified guardians, or production privacy/compliance certification.

In hybrid mode, educational prompts, selected prior concept information, candidates, and source evidence are sent to the selected cloud provider. Embeddings remain local. Do not describe hybrid as fully offline or claim no content leaves the computer.

## 15. Testing, packaging, and CI

### What to run

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The reviewed suite has 62 cases. Some functions are parameterised and run several cases. A count of test functions is therefore different from collected test cases.

### Tests by responsibility

| File | What it helps establish |
|---|---|
| `test_game.py` | No repeats after abandonment/restart, concurrent answer idempotency, session isolation, rewards, adaptation, review |
| `test_api.py` | Authenticated gameplay, ownership, pending-content exclusion, admin configuration |
| `test_pipeline.py` | Answer agreement, rejection, human-review holding, uniqueness, provider failure behaviour |
| `test_continuous_ai.py` | Growth beyond old fixture size, semantic checks, durable/coalesced jobs, stream imports, partial delivery |
| `test_local_ai.py` | Local protocol, real-excerpt matching in fixtures, malformed JSON rejection, missing models, no paid fallback |
| `test_starter_login_hybrid.py` | 200 starters, upgrade preservation, 12 new approvals with full stock, visit idempotency, hybrid vectors/caps, GUI activation |
| `test_groq_ai.py` | Groq structured protocol, secret separation, quota fallback, selected-key isolation, dedicated pool and health |
| `test_desktop.py` | Qt navigation, playing/results, empty-pool waiting, first-ready setup, partial adventure launch |

Read these specific tests first:

```text
test_answer_retry_and_concurrency_cannot_duplicate_xp
test_concurrent_requests_share_job_and_only_one_worker_generates
test_login_generates_twelve_new_questions_despite_full_starter_stock
test_groq_quota_failure_falls_back_to_local_and_counts_attempt
test_client_receives_approved_questions_before_refill_job_finishes
```

For each test, identify arrange, act, assert, and the bug that would cause it to fail.

### Mocks versus real evidence

HTTP provider tests use mocks to make protocol/failure cases repeatable without quota or model downloads. `ResearchProvider` is a deterministic test double, not an extra production model. Qt tests can run offscreen. Tests disable private dotenv loading and opt into starter/login behaviour as needed.

The passing suite demonstrates behaviour under those test conditions. It does not measure model accuracy across a large educational dataset, prove perfect uniqueness, benchmark cloud speed, or establish production capacity.

During setup, a real Groq key/structured-output request succeeded and the live hybrid application showed newly approved questions. That is a live smoke result, not a comprehensive AI evaluation. No private key belongs in a test fixture or this guide.

### Windows packaging

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build_windows.ps1
```

The script runs tests, restricts dependency-discovery PATH, builds a PyInstaller windowed directory distribution, copies documentation/licenses, gathers notices, and runs an isolated executable startup check.

The PATH restriction addresses a real packaging failure: an unrelated ICU DLL from another installed tool could be collected and conflict with Qt. The build restores PATH afterwards.

The smoke test starts the actual executable with an isolated database/offscreen Qt, checks 200 approved starters and a profile, checks that startup does not fail, and stops only that test process. AI login generation is disabled for the isolated smoke check.

The executable does not bundle the backend or multi-GB model weights. Keep `_internal` next to it. These distinctions explain why “the EXE opens” and “live AI works” are separate checks.

### CI claims

The repository defines Windows tests for Python 3.11 and 3.14. A build job is configured for version-tag pushes and uploads a Windows artifact. The launcher recommends Python 3.14. Do not claim a particular remote Actions run is green without inspecting it; the verified result recorded here is the local run.

## 16. Running and troubleshooting

### On the configured computer

Double-click the **QuizQuest** shortcut on the Windows desktop. It selects Groq/Ollama hybrid mode and backend port 8001. The launcher helper is hidden; the game window is visible. A link to a `.cmd` file inside Codex may preview its text rather than execute it, which is why the desktop shortcut was added.

An explicit source command is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_free.ps1 -Hybrid -BackendPort 8001
```

For local-only mode, use the free launcher without `-Hybrid`. Its default backend port is 8000. Do not assume a different already-running provider can be reused on the same port.

### Fresh source checkout

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_free.ps1
```

For hybrid mode, configure a selected cloud provider/key privately in `.env` first, then use `-Hybrid`. Keep real credentials out of screenshots, Git commits, example snippets, exported databases, and interview materials. The sample environment defaults to Groq for cloud selection; legacy code without that setting defaults to OpenAI. Explicit selection avoids ambiguity.

Backend `.env` loading and desktop configuration are different mechanisms. The desktop does not load dotenv itself; some desktop flags must be environment variables in its launching process, and its backend URL is stored in local settings.

### Read-only health check

```powershell
Invoke-RestMethod http://127.0.0.1:8001/health
```

A configured hybrid installation reports provider `hybrid`, cloud provider `groq`, and cloud configuration true. Proving actual access still requires a model call.

### Troubleshooting table

| Symptom | Likely layer | First useful check |
|---|---|---|
| Script opens as text | File handling | Use the Windows desktop shortcut or run the source command |
| Game opens, AI unavailable | Backend/configuration | Check the exact backend URL and `/health` |
| Groq configured but no new questions | Provider/source/validation | Check batch and campaign states separately; configuration is not inference proof |
| Progress remains at 3/12 | Campaign or worker | Check whether the attached batch is running, failed, or waiting; partial approvals remain usable |
| Cloud suddenly becomes slow | Fallback/quota | Cloud failure may have selected CPU inference for the batch |
| Missing embedding model | Ollama | Check installed models; hybrid still needs local embeddings |
| Many candidates rejected | Source/content gates | Examine generation-run notes and validation assumptions |
| Another backend owns the port | Launcher/service routing | Select another port with a separate pool, or intentionally stop the service you own |
| “Database is locked” | Write contention | Check long transactions and duplicate services using one pool |
| Ready total seems out of date | UI refresh | Page counts refresh on navigation; generation status and cards are not all refreshed continuously |
| Repeated click gives one XP award | Intended behaviour | Inspect stored attempt/feedback and transaction test |
| Packaged app fails at startup | Packaging/dependencies | Run isolated smoke check; inspect local application log |

Logs are under `%LOCALAPPDATA%\QuizQuest`. Backend log names include their port in the current launcher. Avoid posting raw logs without checking for credentials or personal data. Do not fix problems by deleting the player's database.

## 17. Development workflow and practice exercises

### The workflow to learn

1. Define one observable requirement and acceptance condition.
2. Trace the existing function and data boundary responsible for it.
3. Make a small change on a practice branch using temporary data.
4. Add or adjust a meaningful behavioural test when logic changes.
5. Run focused tests; run the full suite when the change crosses boundaries.
6. Inspect `git diff` for unintended changes and credentials.
7. Update documentation and commit a coherent change.
8. Run the packaged smoke check if startup, resources, dependencies, or packaging changed.

Use the command line as a tool you understand, not as text copied blindly. Know the working directory, interpreter, database path, and service port before running commands.

### Exercises, from easiest to hardest

**Exercise 1 — explain selection without editing.** Follow a Space adventure from `MainWindow.plan()` to `GameEngine._deliver()`. Write down the order of filters and tie-breakers. Predict what happens if the closest difficulty has no remaining questions.

**Exercise 2 — reproduce repeat-safe scoring.** Read the concurrency test, run it, and explain why two calls award one answer's XP. Modify a scratch test to retry with a different choice; the original stored feedback should still be returned.

**Exercise 3 — make one small UI change.** On a practice branch, change one existing descriptive label. Run the app against a temporary desktop database and verify it. Explain why a large new test for a wording-only change would add little value.

**Exercise 4 — adjust a game rule.** Change an XP rule in a practice branch and update the relevant expected behaviour. Explain the effect on existing saved XP and unlock thresholds. Do not silently rewrite existing players' stored scores.

**Exercise 5 — add a failure case.** Write a mock provider response that is valid JSON but has two identical options. Prove that it cannot enter the playable pool.

**Exercise 6 — investigate semantic similarity.** Create small vectors and compute cosine similarity by hand and with `cosine()`. Then make a mock meaning judge distinguish “Mars's colour” from “Mars's moons.” Explain why lowering the threshold adds model comparisons and possible false matches.

**Exercise 7 — follow a login refill.** In a temporary database, start a visit, create some approved questions through the deterministic research test double, restart the service object, and complete the same visit. Explain why the starter count does not satisfy it.

**Exercise 8 — improve a real limitation.** Pick one issue from section 20. State the failure scenario, propose a design, write a regression test, implement only that change, and describe what remains unproven.

### Use isolated desktop data for practice

In a fresh PowerShell session:

```powershell
$quizPracticeFolder = Join-Path $env:TEMP ('QuizQuest-practice-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $quizPracticeFolder | Out-Null
$env:QUIZQUEST_DB = Join-Path $quizPracticeFolder 'practice.db'
$env:QUIZQUEST_LOGIN_REFILL = '0'
.\.venv\Scripts\python.exe -m desktop.main
```

This gives the practice desktop a separate database and disables its automatic login generation. It does not change the saved production profile. Close this PowerShell session afterwards to discard its process environment settings. Do not run a backend from it unless you deliberately configure a separate backend database/port too.

## 18. Interview demonstration

### A three-minute sequence

| Time | What to show | What to explain |
|---|---|---|
| 0:00–0:30 | Home and worlds | Immediate starter content; local saved progress; current prototype scope |
| 0:30–1:15 | A short adventure and feedback | Local selection, exposure at delivery, deterministic scoring and sources |
| 1:15–1:45 | Collection/progress and explicit Review | Persistence, discovered facts, intentional review behaviour |
| 1:45–2:15 | Generation progress/health | Backend generation is separate; partial approvals; provider fallback |
| 2:15–3:00 | Architecture and one focused test | Explain a real engineering decision and a known limitation |

Have cached questions ready beforehand. Live generation timing is variable. You can demonstrate it starting without waiting for twelve approvals during the interview.

Use a dedicated demo explorer so your personal practice does not accidentally exhaust the content you intended to show. Do not reset the real database to make a demo look fresh. Keep API keys, backend tokens, and private configuration off screen.

### A useful failure demonstration

Show the quota-fallback test and explain the mocked 429 response. That reliably demonstrates your control flow without deliberately exhausting a real account's quota. State explicitly that it is a test simulation. A separately recorded real generation smoke check can complement it.

### Three engineering stories worth practising

**Partial results:** the original setup waited for enough questions for a full round and obscured already approved content. Partial delivery, ready counts, and shorter ordinary adventures made that waiting state usable. Explain why the server job continues after the foreground wait ends.

**Small-model reliability:** free-form generation copied identifiers or changed correct answers. Constraining the model to evidence selection/distractors and constructing the blank in code reduced those failure opportunities. Explain what the independent review still needs to check.

**Packaged startup:** dependency discovery collected an incompatible ICU DLL. Restricting build PATH and testing the actual executable addressed a failure that passing source-level tests alone would not reveal.

Present these as problems, evidence, choices, and verification. Be clear about which parts you personally investigated and which were AI-assisted.

## 19. Questions an interviewer may ask

### 1. Why did you build it?

To explore an immediately playable learning game whose content can grow, while managing realistic AI problems: latency, unreliable output, repetition, quotas, and saved progress. Describe your actual motivation in your own words.

### 2. Why Python and PySide6?

Python lets the UI, domain logic, API, provider integration, and tests share one language. PySide6 provides a native desktop event-driven interface. The tradeoffs include packaging size, platform testing, and having to respect GUI thread boundaries.

### 3. Why have a backend for a desktop game?

To separate long-running generation and provider credentials from gameplay, expose a stable API, and persist generation work independently of a window. The desktop can use cached content while the backend is unavailable.

### 4. Does every answer go to FastAPI?

No. Normal desktop scoring uses the local `GameEngine`. API gameplay endpoints exist separately. The desktop primarily uses the backend for identities, seen sync, new-question requests, and imports.

### 5. What is your strongest technical contribution?

Choose something you understand deeply: transaction-safe scoring, durable generation, exact/semantic deduplication, or the hybrid provider boundary. Walk through real code and a relevant test instead of listing every feature.

### 6. How do you prevent repeated questions?

Persist question/concept exposures at delivery, filter them on selection, and add generation-side concept, fingerprint, fact, embedding, and semantic checks. Exact constraints are strong; semantic novelty remains probabilistic.

### 7. Why not just generate a UUID for every question?

A UUID makes identifiers distinct. It cannot tell whether the new text tests the same knowledge as an older question.

### 8. Why record exposure before an answer?

Otherwise repeatedly abandoning a question would leave it eligible and cause it to reappear as supposedly new content. Attempts remain separate for scoring and analytics.

### 9. How do you stop double scoring?

Use session ownership checks, a unique attempt key, a write transaction, and return stored feedback when an attempt already exists. UI button disabling is an additional usability measure.

### 10. What happens if an answer request times out after committing?

If the caller retries the same session/question, the stored result is returned without awarding XP again. This is why idempotent effects matter even when delivery success is uncertain.

### 11. Why is 200 starter content useful?

It provides a predictable first experience and disconnected play. The login refill measures new approvals after its baseline, so having a full starter catalog does not suppress the requested visit generation.

### 12. How do you know twelve questions are genuinely new?

The campaign records a baseline row ID and counts newer approved non-starter content matching its worlds/age. Generation's duplicate controls address similarity to the older corpus. A campaign count alone would not establish semantic novelty.

### 13. Is it twelve questions per person exclusively?

No. The corpus and generation jobs are shared, and overlapping visits can benefit from the same new questions. Exposure exclusions personalise delivery. It is not a private twelve-question document generated exclusively for each person.

### 14. Is this RAG?

It has retrieval-backed generation: source excerpts are retrieved and supplied to model calls. It is not a general conversational RAG product backed by an indexed document/vector retrieval service. Describe the concrete pipeline before using the label.

### 15. How are hallucinations handled?

Require a retrieved source URL and supported evidence, preserve the source sentence/correct answer in code, validate structure/answer agreement, and use a separate review call. These reduce opportunities for errors but do not prove factual accuracy.

### 16. Why does valid JSON not mean a valid question?

A response can have the right keys/types and still contain the wrong answer, an ambiguous distractor, invented evidence, or a duplicate. Structural checks and content checks solve different problems.

### 17. Is the validator independent?

It is a separate call with a review task. It can use the same model, so it is not an independent human authority and can share the generator's mistakes.

### 18. Why keep embeddings local?

Hybrid text providers can change while duplicate comparisons stay in one vector space. The tradeoff is that cloud generation still depends on the local embedding runtime.

### 19. Why cosine similarity and a second model judgement?

Cosine identifies semantically nearby questions efficiently enough for this small corpus. The second judgement distinguishes related topics from the same tested relationship. The 0.78 threshold is a heuristic, not an experimentally proven optimum.

### 20. What causes fallback?

In hybrid mode, a missing selected key or exhausted cloud-attempt budget selects local text generation. A cloud HTTP/transport exception during a batch causes local research restart. A content rejection does not automatically trigger alternate validation.

### 21. Why not call both models in parallel?

The implementation chooses a primary path and fallback to control unnecessary work and keep validation/corpus handling predictable. It does not use parallel racing or a voting ensemble. Parallelism would need explicit cost, cancellation, and duplicate-commit handling.

### 22. What happens after a worker crashes?

Queued work remains in SQLite. A stale running lease becomes failed after its heartbeat timeout, and later requests can retry subject to cooldown. Earlier committed questions remain available. There is no checkpoint inside the model's generation process.

### 23. What is the difference between a job and a campaign?

A job produces one batch for a world/difficulty/age. A campaign targets fresh approvals for a visit and may attach several jobs until ready or paused.

### 24. Why is SQLite adequate now, and what would break first at scale?

It supports local persistence and transaction integrity with little operational burden. Write contention, full-corpus vector scans, repeated selection queries, HTTP polling, and long single-worker generation would become pressure points. Measure before choosing replacements.

### 25. How would you scale it?

Separate generation workers, use a server database and explicit migrations, add a queue/lease design suitable for multiple hosts, index/vector-search large corpora, add rate controls and observability, and evaluate model quality. Preserve IDs and exposures throughout migration.

### 26. Is the app secure against cheating?

It protects normal flow and repeat-safe rewards but stores answer-bearing content locally and exposes offline packs. It is a learning game, not an adversarial exam platform. Strong competition would require a different server-authoritative design.

### 27. What do your tests prove?

They exercise stated behaviours and failure cases under controlled conditions, including races and mocked providers. They do not establish educational efficacy, perfect model correctness, unlimited free service, or production performance.

### 28. How did you use AI while building it?

Give an honest account. For example: “I used an AI coding assistant for implementation and iteration, then studied the architecture and verified behaviour through tests and manual runs. I can explain these decisions and modify this part independently.” Replace that with your real level of understanding; do not claim independent authorship of code you cannot defend.

### 29. What would you improve first?

Choose a concrete limitation: generation observability, remote profile/unlock consistency, calibrated quality evaluation, a normalisation bug, or migration discipline. Explain its user impact and how you would test the fix.

### 30. Why is the project ready to present if limitations remain?

Its scope is a local prototype with functioning workflows and explicit tradeoffs. Readiness means a reliable demonstration, accurate claims, documented limitations, and the ability to reason about improvements. It does not mean every production concern has been solved.

## 20. Limitations you should acknowledge

These are implementation observations and design limits to study. This guide does not silently implement fixes for them.

1. **Remote profile/unlock consistency:** the desktop's anonymous backend identity is separate from its local scoring profile. Learning age/seen IDs are sent, but local XP is not synchronised. Login campaign worlds are derived from backend XP, so automatic login generation can lag local world unlocks. Explicit world refill requests have a different path. A future design should establish how the backend learns the intended eligible world set without trusting a client to invent competitive rewards.

2. **A visit target can remain incomplete:** a failed attached job pauses the campaign, including a batch with zero approvals. The ten-round bound is not a promise of ten automatic retries after every failure. UI status can need clearer provider/quota/retry information.

3. **Mathematical normalisation:** word-only normalisation strips symbols/signs, which can collapse distinct mathematical meanings. Expand normalisation tests before supporting richer maths.

4. **Heuristic semantic checks:** model-based labels, embeddings, the 0.78 threshold, and meaning review lack a labelled precision/recall evaluation. Similarity is not a correctness score.

5. **Source and starter quality:** Wikipedia and model extraction can be wrong; topic filters are keyword-based. Starters have general references rather than a full per-item source audit. A curated evaluation set and editorial workflow would improve confidence.

6. **Scalability:** vector comparison scans historical rows and sorts similarities for each candidate. Question delivery also makes an exposure-count query for each eligible candidate, an N+1-query pattern. Precomputed counts/aggregate joins and vector indexing are sensible later options after measurement.

7. **Observability and error recovery:** some errors are deliberately generalised to avoid leaking provider details, but durable reason categories, per-stage timing, provider/fallback status, bounded retries, and queue metrics would make diagnosis easier. No account-wide circuit breaker coordinates quota failures across batches.

8. **Prototype UI state:** page counts and generation messages are not a fully reactive shared state model. The window class handles many responsibilities. A controller/view-model split could reduce coupling, but a rewrite is not necessary just to describe this prototype accurately.

9. **Durable does not mean exactly once:** model requests can be repeated after crashes or uncertain failures. Database constraints and saved approvals limit duplicate effects; external provider work may still be repeated.

10. **Special-mode rules:** desktop guards do not establish server-wide full-length daily/boss enforcement. Review intentionally repeats content and can affect some aggregate learning statistics even though it awards no answer XP.

11. **Security/deployment:** public creation/pack routes, no comprehensive rate limiting, local answer visibility, plaintext local secrets, and limited token lifecycle are insufficient for a public competitive service. No production deployment or compliance certification is claimed.

12. **Schema evolution:** version checks and additive `CREATE TABLE IF NOT EXISTS` changes preserve the current data, but this is not a complete migration framework for arbitrary column transformations, rollbacks, or multiple deployed versions.

13. **Cost/availability:** free cloud service depends on the provider account tier and quotas. Local inference costs compute time and power. A per-pool batch counter is not a global account spending guarantee.

For an interview, explain one limitation deeply and propose an appropriate test. That demonstrates stronger engineering judgement than claiming there are no limitations.

## 21. Study sessions and readiness assessment

Use seven study sessions; take more time if a prerequisite is new.

| Session | Read and practise | Deliverable you produce yourself |
|---|---|---|
| 1 | Models, features, folder structure | A 60-second project explanation and file map from memory |
| 2 | Database and engine | A question-to-score trace with SQL constraints and XP example |
| 3 | API and desktop stream client | Explain tokens, seen cursor, imports, polling, and ownership |
| 4 | Refills and login campaigns | Draw states and explain retry/concurrency scenarios |
| 5 | Local/Groq/hybrid pipeline | Explain evidence, controlled construction, embeddings, and fallback |
| 6 | Tests and packaging | Run focused cases; make one small change independently |
| 7 | Limitations and demonstration | Rehearse a three-minute demo and a mock technical discussion |

### Closed-book questions

Answer before reading the key:

1. Why is “no repeats” more than generating unique UUIDs?
2. Where does a normal desktop answer get scored?
3. Why do two retries not award twice the XP?
4. How can 200 starters coexist with a target of twelve new approvals?
5. What is the difference between a running batch and a ready visit?
6. Does a Groq quota error behave like a validator rejecting an answer?
7. Why cannot arbitrary cloud/local embeddings be compared directly?
8. What can health configuration flags prove?
9. Why might Sports be unlocked locally but absent from login generation?
10. What happens if a candidate fails after earlier questions were approved?
11. Why are 62 passing tests insufficient to claim 100% educational accuracy?
12. What is one scaling bottleneck visible in the actual code?

### Answer key

1. IDs do not identify equivalent meaning; exposure/concept/fingerprint/semantic layers address different problems.
2. In the desktop's local `GameEngine` and SQLite database.
3. Stored attempts, unique constraints, and transaction serialisation make the effect idempotent.
4. The visit baseline counts only newer approved non-starter content.
5. A batch is one generation job; a visit can need several batches to reach its target.
6. No: HTTP/transport errors can trigger local fallback; content rejection fails its gate.
7. Different models/spaces can make similarity meaningless; the pipeline preserves a consistent embedding provenance.
8. Configuration/key presence, not actual inference success or remaining quota.
9. Backend anonymous XP is not synchronised with desktop XP; the campaign uses backend unlocks.
10. Earlier per-question commits remain; a later run/job failure can coexist with partial usable content.
11. Providers are largely mocked and no broad factual/educational benchmark is established.
12. Full-corpus cosine scans/sorts, N+1 exposure counts, single running batch, or polling pressure; explain your chosen one.

You are ready when you can answer these in your own words, find the relevant functions, reproduce one test, and make a small change without depending on a generated explanation.

## 22. One-page revision sheet

- **Product:** local desktop learning game; 200 starters plus a growing source-backed pool.
- **Stack:** Python, PySide6, FastAPI/Uvicorn, HTTPX, SQLite, pytest, PyInstaller.
- **UI/domain:** `window.py` presents; `engine.py` selects and scores.
- **Desktop data:** local profiles, sessions, attempts, exposures, cached questions, settings.
- **Backend data:** corpus, anonymous identities, refill jobs, campaigns, budgets.
- **Generation triggers:** app/profile activation targets 12; low stock can request more.
- **Visit identity:** UUID deduplicates a visit; it is not an authentication token.
- **Provider:** current hybrid Groq text; Ollama fallback; local embeddings throughout.
- **Models:** Groq `openai/gpt-oss-20b`; local `qwen3:4b`; embeddings `nomic-embed-text`.
- **Sources:** Groq/local path retrieves Wikipedia excerpts through application HTTP calls.
- **Validation:** structure → answer agreement → model review → exact/semantic novelty → approve/pending.
- **No-repeat:** persistent exposures plus exact constraints and probabilistic semantic checks.
- **Reward safety:** unique attempt and one write transaction; repeated answers return saved feedback.
- **Adaptation:** two-answer runs adjust difficulty 1–3; selection uses nearest available.
- **Levels:** `1 + XP // 150`; correct XP `15 + 5*difficulty + 2*min(streak,5)`.
- **Jobs:** queued → running → ready/failed; one running job per pool.
- **Recovery:** 600-second stale heartbeat; 60-second failed-job cooldown.
- **Cloud budget:** ten attempts/day/pool by default; cloud cap zero selects local.
- **General budget:** zero disables the overall attempt cap.
- **Transport:** JSON requests and polling, not LLM token streaming.
- **Security:** private backend key; hashed random explorer tokens; no secure-exam claim.
- **Evidence:** 62 local tests passed; packaged startup checked; real Groq smoke succeeded.
- **Main caveats:** model/source errors, semantic uncertainty, quota latency, remote unlock consistency, scaling, production hardening.
- **Your interview goal:** explain a decision, show the code/test, acknowledge the tradeoff.

## 23. Glossary

| Term | Meaning in this project |
|---|---|
| API | The HTTP interface between desktop and backend, or backend and model service |
| Backend | Service responsible for generation, API requests, and durable work |
| Event loop | Qt's processing of input, timers, and rendering events |
| Signal | Qt notification used to deliver worker status/results to callbacks |
| Thread | Concurrent execution inside a process; not the same as a separate server process |
| Worker | Code that claims queued generation work and performs it |
| Queue | Persisted work awaiting execution |
| Lease | Time-bound indication that a worker still owns active work |
| Heartbeat | Update showing active work is still progressing |
| Campaign | A visit's target, baseline, and sequence of attached jobs |
| Idempotency | Repeating a particular operation has a defined repeat-safe effect |
| Race condition | Outcome depends on overlapping operations without adequate coordination |
| Transaction | A group of database operations committed or rolled back together |
| Constraint | Rule enforced by the database, such as uniqueness or a valid age range |
| Index | Database structure supporting lookup or, for unique indexes, integrity |
| WAL | SQLite write-ahead logging mode |
| Exposure | A question was delivered, even without an answer |
| Attempt | An answer and its stored result |
| Cache | Saved content available without repeating retrieval/generation |
| Inference | Running an existing model to produce an output |
| Embedding | Numeric representation used for semantic comparison |
| Cosine similarity | Comparison of vector directions |
| Fingerprint | Hash of a normalised text representation |
| Grounding | Constraining generation with retrieved supporting evidence |
| Structured output | Model output shaped to a declared JSON schema |
| Validation | Checking data or content against specified rules |
| Fallback | Alternate execution path after a defined failure/condition |
| Mock | Controlled substitute for a dependency during a test |
| Smoke test | Basic check that a real application/component starts and works at a minimal level |
| Regression test | Test protecting against the return of a known failure |
| Authentication | Establishing which identity a caller holds |
| Authorisation | Deciding what that identity may access |
| Bearer token | Credential usable by whoever possesses it |
| Environment variable | Configuration supplied to a process |
| Virtual environment | Project-specific Python interpreter/dependency environment |
| Packaging | Turning source/dependencies/resources into a distributable application |

## 24. Project handoff checklist

### Before presenting

- [ ] I can explain the project without reading the README aloud.
- [ ] I can draw the UI, engine, client, API, worker, provider, and two stores.
- [ ] I can trace an actual question from evidence to imported content to score.
- [ ] I know which features are implemented and which were only proposed.
- [ ] I can explain the exact and probabilistic parts of duplicate prevention.
- [ ] I can distinguish an API credential, explorer token, and visit key.
- [ ] I have practised one concurrency test and one AI failure test.
- [ ] I can state a real limitation and propose a regression test for it.
- [ ] I have a small demo explorer and enough cached content for the demo.
- [ ] My key, private `.env`, player databases, and raw logs are absent from public materials.
- [ ] I describe AI assistance and my own understanding honestly.

### Preserve the finished project

Keep the Git repository, README, this guide, source archive, working Windows package, dependency notices, and private local configuration. Back up saved game data privately if you care about retaining it. The runtime/models live outside the repository and can require separate setup on another computer.

The implementation reference and tests are evidence for the current prototype. They are a starting point for your explanation; your ability to reason through the workflow is what makes the project defensible.
