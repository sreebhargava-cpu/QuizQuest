import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path

from quizquest.models import Question, fingerprint


def data_directory() -> Path:
    root = Path(os.getenv("LOCALAPPDATA", Path.home() / ".local" / "share")) / "QuizQuest"
    root.mkdir(parents=True, exist_ok=True)
    return root


class Database:
    """Connections are short-lived; write transactions serialize selection and scoring."""

    def __init__(self, path: str | Path | None = None, demo: bool | None = None):
        self.path = str(path or os.getenv("QUIZQUEST_DB") or data_directory() / "quizquest.db")
        self.demo = demo if demo is not None else os.getenv("QUIZQUEST_DEMO", "0") == "1"
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > 2:
                raise RuntimeError("This database needs a newer QuizQuest version")
            conn.executescript(SCHEMA)
            conn.execute("PRAGMA user_version = 2")
        self.starter = not self.demo and os.getenv("QUIZQUEST_STARTER", "1") == "1"
        if self.demo:
            self.seed()
        elif self.starter:
            self.seed(starter=True)
        else:
            # Keep historical references intact while removing the old finite bank from play.
            with self.connect(write=True) as conn:
                conn.execute("UPDATE questions SET status='rejected',review_note='Legacy demo question; AI mode uses generated content.' WHERE id LIKE 'seed-%' AND status='approved'")

    @contextmanager
    def connect(self, write=False):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def seed(self, starter=False):
        bank = json.loads(files("quizquest").joinpath("data/starter_questions.json" if starter else "data/questions.json").read_text(encoding="utf-8"))
        with self.connect(write=True) as conn:
            for item in bank:
                q = Question(**item)
                q.validate()
                conn.execute(
                    "INSERT OR IGNORE INTO questions(id,world,concept_id,fingerprint,difficulty,payload,status) VALUES(?,?,?,?,?,?, 'approved')",
                    (q.id, q.world, q.concept_id, fingerprint(q.prompt), q.difficulty, json.dumps(asdict(q))),
                )
                if starter:
                    # Restore only automatically retired legacy entries, preserving
                    # player exposures and any deliberate editorial rejection.
                    conn.execute("UPDATE questions SET status='approved',review_note='Bundled starter question.' WHERE id=? AND review_note='Legacy demo question; AI mode uses generated content.'", (q.id,))

    def question(self, conn, question_id) -> Question:
        row = conn.execute("SELECT payload FROM questions WHERE id=?", (question_id,)).fetchone()
        if not row:
            raise ValueError("Question not found")
        return Question(**json.loads(row[0]))


SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
 id TEXT PRIMARY KEY, world TEXT NOT NULL, concept_id TEXT NOT NULL UNIQUE,
 fingerprint TEXT NOT NULL UNIQUE, difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 3),
 payload TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('approved','pending','rejected')),
 embedding TEXT, embedding_model TEXT, review_note TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS question_pool ON questions(status,world,difficulty);
CREATE TABLE IF NOT EXISTS players (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
 age INTEGER NOT NULL DEFAULT 10 CHECK(age BETWEEN 6 AND 15), xp INTEGER NOT NULL DEFAULT 0,
 streak INTEGER NOT NULL DEFAULT 0, best_streak INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, player_id TEXT NOT NULL REFERENCES players(id), world TEXT,
 mode TEXT NOT NULL, difficulty INTEGER NOT NULL, adaptive INTEGER NOT NULL,
 target INTEGER NOT NULL, current_question TEXT REFERENCES questions(id), answered INTEGER NOT NULL DEFAULT 0,
 correct INTEGER NOT NULL DEFAULT 0, xp INTEGER NOT NULL DEFAULT 0,
 run INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0,
 day TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(player_id,mode,day)
);
CREATE TABLE IF NOT EXISTS exposures (
 player_id TEXT NOT NULL REFERENCES players(id), question_id TEXT NOT NULL REFERENCES questions(id),
 concept_id TEXT NOT NULL, session_id TEXT NOT NULL REFERENCES sessions(id),
 seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(player_id,question_id),
 UNIQUE(player_id,concept_id)
);
CREATE TABLE IF NOT EXISTS attempts (
 session_id TEXT NOT NULL REFERENCES sessions(id), question_id TEXT NOT NULL REFERENCES questions(id),
 player_id TEXT NOT NULL REFERENCES players(id), choice INTEGER NOT NULL,
 correct INTEGER NOT NULL, xp INTEGER NOT NULL, feedback TEXT NOT NULL,
 answered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(session_id,question_id)
);
CREATE INDEX IF NOT EXISTS player_attempts ON attempts(player_id,answered_at);
CREATE TABLE IF NOT EXISTS achievements (
 player_id TEXT NOT NULL REFERENCES players(id), badge TEXT NOT NULL,
 earned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(player_id,badge)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS generation_runs (
 id TEXT PRIMARY KEY, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 finished_at TEXT, status TEXT NOT NULL, summary TEXT
);
CREATE TABLE IF NOT EXISTS client_seen (
 player_id TEXT NOT NULL REFERENCES players(id), question_id TEXT NOT NULL REFERENCES questions(id),
 PRIMARY KEY(player_id,question_id)
);
CREATE TABLE IF NOT EXISTS refill_jobs (
 id TEXT PRIMARY KEY, world TEXT NOT NULL, difficulty INTEGER NOT NULL,
 age INTEGER NOT NULL, state TEXT NOT NULL, report TEXT, error TEXT,
 created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_refill ON refill_jobs(world,difficulty,age)
 WHERE state IN ('queued','running');
CREATE UNIQUE INDEX IF NOT EXISTS one_running_refill ON refill_jobs((1)) WHERE state='running';
CREATE TABLE IF NOT EXISTS generation_budget (day TEXT PRIMARY KEY, batches INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS hybrid_cloud_budget (day TEXT PRIMARY KEY, batches INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS login_refills (
 id TEXT PRIMARY KEY, player_id TEXT NOT NULL REFERENCES players(id), session_key TEXT NOT NULL,
 target INTEGER NOT NULL, worlds TEXT NOT NULL, baseline INTEGER NOT NULL,
 job_id TEXT REFERENCES refill_jobs(id), rounds INTEGER NOT NULL DEFAULT 0,
 state TEXT NOT NULL DEFAULT 'queued', error TEXT, created_at REAL NOT NULL,
 UNIQUE(player_id,session_key)
);
"""
