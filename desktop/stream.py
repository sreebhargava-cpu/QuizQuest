"""Automatic AI refills. This client never holds a model API key."""
import hashlib
import json
import sqlite3
import time
from dataclasses import asdict
from urllib.parse import urlparse

import httpx
from PySide6.QtCore import QThread, Signal

from quizquest.models import Question, fingerprint


def validate_backend_url(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1")):
        raise ValueError("Use HTTPS, or HTTP on localhost for development.")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Enter a backend address without credentials, query parameters, or fragments.")
    return url.rstrip("/")


class QuestionStreamClient:
    def __init__(self, engine, player_id, url, client=None):
        self.engine, self.player_id = engine, player_id
        self.url = validate_backend_url(url)
        self.client = client or httpx.Client(timeout=20, follow_redirects=False)
        self.owns_client = client is None
        self.identity_key = "ai_identity:" + hashlib.sha256((self.url + player_id).encode()).hexdigest()

    def close(self):
        if self.owns_client:
            self.client.close()

    def request(self, method, path, body=None, token=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        with self.client.stream(method, self.url + path, json=body, headers=headers) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > 3_000_000:
                    raise ValueError("The backend response exceeded the content limit")
        return json.loads(data)

    def identity(self):
        identity = self.engine.setting(self.identity_key)
        if not identity:
            age = self.engine.profile(self.player_id)["age"]
            identity = self.request("POST", "/v1/players", {"name": "Explorer", "age": age})
            identity["seen_cursor"] = 0
            self.engine.set_setting(self.identity_key, identity)
        return identity

    def sync_seen(self, identity):
        with self.engine.db.connect() as conn:
            rows = conn.execute("SELECT rowid,question_id FROM exposures WHERE player_id=? AND rowid>? ORDER BY rowid", (self.player_id, identity.get("seen_cursor", 0))).fetchall()
        for start in range(0, len(rows), 500):
            chunk = rows[start:start + 500]
            self.request("POST", "/v1/me/seen", {"question_ids": [r["question_id"] for r in chunk]}, identity["token"])
            identity["seen_cursor"] = chunk[-1]["rowid"]
            self.engine.set_setting(self.identity_key, identity)

    def import_questions(self, raw):
        if not isinstance(raw, list) or len(raw) > 40:
            raise ValueError("Invalid question batch from the backend")
        questions = [Question(**row) for row in raw]
        for question in questions:
            question.validate()
        added = 0
        with self.engine.db.connect(write=True) as conn:
            for q in questions:
                added += conn.execute("INSERT OR IGNORE INTO questions(id,world,concept_id,fingerprint,difficulty,payload,status) VALUES(?,?,?,?,?,?,'approved')", (q.id, q.world, q.concept_id, fingerprint(q.prompt), q.difficulty, json.dumps(asdict(q)))).rowcount
        return added

    def available(self, worlds):
        with self.engine.db.connect() as conn:
            return sum(row["world"] in worlds for row in self.engine._eligible(conn, self.player_id))

    def login_refill(self, session_key, progress=lambda message: None, cancelled=lambda: False):
        identity = self.identity()
        try:
            self.sync_seen(identity)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 401:
                raise
            self.engine.set_setting(self.identity_key, None)
            identity = self.identity()
            self.sync_seen(identity)
        state = self.request("POST", "/v1/me/login-refills", {"session_key": session_key, "target": 12}, identity["token"])
        while not cancelled():
            self.import_questions(state["questions"])
            progress(f"{state['generated']} / {state['target']} new questions prepared for this visit. Your starter questions are ready to play.")
            if state["state"] == "ready":
                return state["generated"]
            if state["state"] == "failed":
                raise ValueError(state.get("error") or "New questions could not finish. Your starter questions remain playable.")
            for _ in range(8):
                if cancelled():
                    return state["generated"]
                time.sleep(.25)
            state = self.request("GET", "/v1/me/login-refills/" + state["id"], token=identity["token"])
        return 0

    def refill(self, worlds, difficulty=1, desired=5, wait=True, progress=lambda message: None, cancelled=lambda: False, timeout=900):
        identity = self.identity()
        try:
            self.sync_seen(identity)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 401:
                raise
            # Reconnect once if the backend database/token changed; local history stays intact.
            self.engine.set_setting(self.identity_key, None)
            identity = self.identity()
            self.sync_seen(identity)
        added, deadline = 0, time.monotonic() + timeout
        while not cancelled():
            batch = self.request("POST", "/v1/stream", {"worlds": worlds, "difficulty": difficulty, "desired": desired}, identity["token"])
            added += self.import_questions(batch["questions"])
            available = self.available(worlds)
            progress(f"{available} fresh questions ready. More discoveries are being checked on your computer…")
            if wait and not batch.get("configured", False):
                raise ValueError((batch.get("refill") or {}).get("error") or "Start the free local AI backend with Ollama, then retry. Cached unseen questions remain playable.")
            if available >= desired:
                return added
            job = batch.get("refill") or {}
            if job.get("state") in ("failed", "unconfigured"):
                raise ValueError(job.get("error") or "The AI backend needs attention.")
            if not wait:
                return added
            if time.monotonic() >= deadline:
                raise ValueError("Fresh questions are still being prepared. Try again shortly; the backend keeps the generation job and your history.")
            # Poll a durable job without repeatedly asking for another paid generation batch.
            if job.get("id"):
                while not cancelled() and time.monotonic() < deadline:
                    state = self.request("GET", "/v1/refills/" + job["id"], token=identity["token"])
                    added += self.import_questions(state.get("questions", []))
                    available = self.available(worlds)
                    phase = "Waiting for the current AI job" if state["state"] == "queued" else "Checking more discoveries"
                    progress(f"{available} fresh questions ready. {phase}; local generation can take several minutes.")
                    if available >= desired:
                        return added
                    if state["state"] == "failed":
                        raise ValueError(state.get("error") or "No new questions passed the checks. Please retry.")
                    if state["state"] == "ready":
                        break
                    for _ in range(8):
                        if cancelled():
                            return added
                        time.sleep(.25)
            else:
                raise ValueError("The backend did not return a generation job. Check its AI configuration.")
        return added


class AIRefiller(QThread):
    loaded = Signal(int)
    failed = Signal(str)
    status = Signal(str)

    def __init__(self, engine, player_id, url, worlds, difficulty, desired, wait, login_session=None):
        super().__init__()
        self.engine, self.player_id, self.url = engine, player_id, url
        self.worlds, self.difficulty, self.desired, self.wait_for_questions = worlds, difficulty, desired, wait
        self.login_session = login_session

    def run(self):
        client = None
        try:
            client = QuestionStreamClient(self.engine, self.player_id, self.url)
            if self.login_session:
                count = client.login_refill(self.login_session, self.status.emit, self.isInterruptionRequested)
            else:
                count = client.refill(self.worlds, self.difficulty, self.desired, self.wait_for_questions, self.status.emit, self.isInterruptionRequested)
            if not self.isInterruptionRequested():
                self.loaded.emit(count)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
            if not self.isInterruptionRequested():
                message = str(exc) if isinstance(exc, ValueError) else "Could not reach the AI backend. Start scripts/start_free.ps1 for free local AI, then check the backend address in Settings. Existing unseen AI questions remain playable."
                self.failed.emit(message)
        finally:
            if client:
                client.close()
