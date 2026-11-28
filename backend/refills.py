"""Durable, shared background refills driven by each explorer's unseen stock."""
import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import date

import httpx

from backend.ai import BatchPipeline
from backend.hybrid_ai import CloudUnavailable, HybridProvider
from backend.login_refills import LoginRefills
from backend.groq_ai import cloud_key_available
from backend.providers import create_provider, provider_configured, provider_name, setup_message
from quizquest.worlds import WORLD_BY_ID


class RefillService:
    def __init__(self, db, provider_factory=None):
        self.db = db
        self.provider_factory = provider_factory or create_provider
        self.configured = provider_factory is not None or provider_configured()
        self.provider = "custom" if provider_factory is not None else provider_name()
        self.stop_event = threading.Event()
        self.thread = None
        self.logins = LoginRefills(self)

    def stock(self, player_id, worlds, age, difficulty=1):
        with self.db.connect() as conn:
            placeholders = ",".join("?" for _ in worlds)
            rows = conn.execute(f"""SELECT q.payload FROM questions q WHERE q.status='approved'
                AND q.world IN ({placeholders})
                AND NOT EXISTS(SELECT 1 FROM client_seen s WHERE s.player_id=? AND s.question_id=q.id)
                AND NOT EXISTS(SELECT 1 FROM exposures e WHERE e.player_id=? AND e.concept_id=q.concept_id)""", [*worlds, player_id, player_id]).fetchall()
        questions = [json.loads(r[0]) for r in rows]
        questions = [q for q in questions if q["age_min"] <= age <= q["age_max"]]
        return sorted(questions, key=lambda q: (abs(q["difficulty"] - difficulty), q["id"]))

    def mark_seen(self, player_id, question_ids):
        with self.db.connect(write=True) as conn:
            for qid in question_ids:
                conn.execute("INSERT OR IGNORE INTO client_seen(player_id,question_id) SELECT ?,id FROM questions WHERE id=?", (player_id, qid))

    def queue(self, world, difficulty, age):
        if not self.configured:
            return {"state": "unconfigured", "error": setup_message()}
        now = time.time()
        with self.db.connect(write=True) as conn:
            # Heartbeats make crashed-worker recovery possible without losing approved content.
            conn.execute("UPDATE refill_jobs SET state='failed',error='The generation worker stopped. Please retry.',updated_at=? WHERE state='running' AND updated_at<?", (now, now - 600))
            active = conn.execute("SELECT * FROM refill_jobs WHERE world=? AND difficulty=? AND age=? AND state IN ('queued','running')", (world, difficulty, age)).fetchone()
            if active:
                return self.public_job(active)
            recent = conn.execute("SELECT * FROM refill_jobs WHERE world=? AND difficulty=? AND age=? ORDER BY created_at DESC LIMIT 1", (world, difficulty, age)).fetchone()
            if recent and recent["state"] == "failed" and now - recent["updated_at"] < 60:
                return self.public_job(recent)
            job_id = str(uuid.uuid4())
            conn.execute("INSERT INTO refill_jobs(id,world,difficulty,age,state,created_at,updated_at) VALUES(?,?,?,?,'queued',?,?)", (job_id, world, difficulty, age, now, now))
            return {"id": job_id, "state": "queued", "error": None}

    @staticmethod
    def public_job(row):
        return {"id": row["id"], "state": row["state"], "error": row["error"], "report": json.loads(row["report"]) if row["report"] else None}

    def job(self, job_id):
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM refill_jobs WHERE id=?", (job_id,)).fetchone()
            return self.public_job(row) if row else None

    def progress(self, player_id, job_id):
        """Read-only partial delivery; polling must not enqueue another generation job."""
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM refill_jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                return None
            age = conn.execute("SELECT age FROM players WHERE id=?", (player_id,)).fetchone()[0]
        questions = self.stock(player_id, [row["world"]], age, row["difficulty"])
        return {**self.public_job(row), "available": len(questions), "questions": questions[:40]}

    def stream(self, player_id, worlds, difficulty, desired=10, limit=40):
        with self.db.connect() as conn:
            age = conn.execute("SELECT age FROM players WHERE id=?", (player_id,)).fetchone()[0]
        questions = self.stock(player_id, worlds, age, difficulty)
        watermark = max(desired, int(os.getenv("QUIZQUEST_LOW_WATERMARK", "12")))
        job = None
        if len(questions) < watermark:
            counts = {world: sum(q["world"] == world for q in questions) for world in worlds}
            world = min(worlds, key=lambda w: counts[w])
            job = self.queue(world, difficulty, age)
        return {"questions": questions[:limit], "available": len(questions), "refill": job, "configured": self.configured}

    def heartbeat(self, job_id):
        with self.db.connect(write=True) as conn:
            if not conn.execute("UPDATE refill_jobs SET updated_at=? WHERE id=? AND state='running'", (time.time(), job_id)).rowcount:
                raise RuntimeError("Generation lease expired")

    def run_once(self):
        self.logins.advance()
        with self.db.connect(write=True) as conn:
            now = time.time()
            conn.execute("UPDATE refill_jobs SET state='failed',error='Worker lease expired.',updated_at=? WHERE state='running' AND updated_at<?", (now, now - 600))
            if conn.execute("SELECT 1 FROM refill_jobs WHERE state='running'").fetchone():
                return False
            row = conn.execute("SELECT * FROM refill_jobs WHERE state='queued' ORDER BY created_at LIMIT 1").fetchone()
            if not row:
                return False
            limit = int(os.getenv("QUIZQUEST_DAILY_BATCH_LIMIT", "0" if self.provider in ("ollama", "hybrid") else "100"))
            day = date.today().isoformat()
            conn.execute("INSERT OR IGNORE INTO generation_budget(day) VALUES(?)", (day,))
            used = conn.execute("SELECT batches FROM generation_budget WHERE day=?", (day,)).fetchone()[0]
            if limit > 0 and used >= limit:
                conn.execute("UPDATE refill_jobs SET state='failed',error='The backend daily AI budget is reached. Adjust the backend limit or try tomorrow.',updated_at=? WHERE id=?", (now, row["id"]))
                return True
            conn.execute("UPDATE refill_jobs SET state='running',updated_at=? WHERE id=?", (now, row["id"]))
            conn.execute("UPDATE generation_budget SET batches=batches+1 WHERE day=?", (day,))
            cloud_allowed = False
            if self.provider == "hybrid" and cloud_key_available():
                # Reserve atomically before network calls. The cap counts attempts,
                # including failures, and never stops free local generation.
                cloud_limit = max(0, int(os.getenv("QUIZQUEST_CLOUD_DAILY_BATCH_LIMIT", "10")))
                conn.execute("INSERT OR IGNORE INTO hybrid_cloud_budget(day) VALUES(?)", (day,))
                cloud_used = conn.execute("SELECT batches FROM hybrid_cloud_budget WHERE day=?", (day,)).fetchone()[0]
                cloud_allowed = cloud_used < cloud_limit
                if cloud_allowed:
                    conn.execute("UPDATE hybrid_cloud_budget SET batches=batches+1 WHERE day=?", (day,))
        provider = None
        try:
            provider = self.provider_factory()
            if isinstance(provider, HybridProvider):
                provider.cloud_enabled = provider.cloud_enabled and cloud_allowed
            pipeline = BatchPipeline(self.db, provider)
            pipeline.heartbeat = lambda: self.heartbeat(row["id"])
            provider.heartbeat = pipeline.heartbeat
            options = dict(world=row["world"], difficulty=row["difficulty"], age=row["age"], size=max(1, min(16, int(os.getenv("QUIZQUEST_BATCH_SIZE", "5" if self.provider in ("ollama", "hybrid") else "8")))), auto_approve=os.getenv("QUIZQUEST_HUMAN_REVIEW", "0") != "1")
            options["size"] = self.logins.batch_size(row["id"], options["size"])
            try:
                report = pipeline.refill(**options)
            except CloudUnavailable:
                if not isinstance(provider, HybridProvider):
                    raise
                partial = pipeline.report
                provider.cloud_enabled = False
                # Restart source discovery locally. Never republish a failed
                # cloud candidate by retrying its validation on a second model.
                report = pipeline.refill(**options)
                for key in ("approved", "pending", "rejected", "skipped"):
                    report[key] += partial[key]
                report["notes"] += partial["notes"]
            error = None
            if not report["approved"]:
                error = "No fresh questions passed all checks. Retry a new research round, or review pending questions if human review is enabled."
            with self.db.connect(write=True) as conn:
                conn.execute("UPDATE refill_jobs SET state=?,report=?,error=?,updated_at=? WHERE id=? AND state='running'", ("ready" if report["approved"] else "failed", json.dumps({k: report[k] for k in ("approved", "pending", "rejected")}), error, time.time(), row["id"]))
        except Exception as exc:
            error = setup_message() if self.provider in ("ollama", "hybrid") else "AI generation is temporarily unavailable. Check model access, API quota, and connection. Cached unseen questions remain playable."
            if self.provider in ("ollama", "hybrid") and isinstance(exc, ValueError):
                error = str(exc)[:400]
            if self.provider == "openai" and isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
                error = "The AI provider quota or rate limit was reached. Check backend billing or retry later."
            with self.db.connect(write=True) as conn:
                conn.execute("UPDATE refill_jobs SET state='failed',error=?,updated_at=? WHERE id=? AND state='running'", (error, time.time(), row["id"]))
        finally:
            if provider is not None:
                provider.close()
        return True

    def start(self):
        def loop():
            while not self.stop_event.is_set():
                try:
                    worked = self.run_once()
                except sqlite3.Error:
                    worked = False
                if not worked:
                    self.stop_event.wait(1)
        self.thread = threading.Thread(target=loop, name="QuizQuest-refills", daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=2)
