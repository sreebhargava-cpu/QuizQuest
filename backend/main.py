"""Optional API. Start with: python -m uvicorn backend.main:app --host 127.0.0.1"""
import json
import os
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from quizquest.database import Database
from quizquest.engine import GameEngine, PoolExhausted
from quizquest.models import Question
from quizquest.worlds import WORLD_BY_ID
from backend.refills import RefillService
from backend.groq_ai import cloud_provider_name, cloud_key_available

load_dotenv()
bearer = HTTPBearer(auto_error=False)


class NewPlayer(BaseModel):
    name: str = Field(default="Explorer", min_length=1, max_length=24)
    age: int = Field(default=10, ge=6, le=15)


class StartAdventure(BaseModel):
    world: str | None = None
    difficulty: int = Field(default=1, ge=1, le=3)
    adaptive: bool = True
    mode: str = "adventure"
    count: int = Field(default=5, ge=1, le=20)


class Answer(BaseModel):
    question_id: str
    choice: int = Field(ge=0, le=3, strict=True)


class Review(BaseModel):
    note: str = Field(min_length=10, max_length=1500)


class Seen(BaseModel):
    question_ids: list[str] = Field(max_length=500)


class Stream(BaseModel):
    worlds: list[str] = Field(default_factory=lambda: list(WORLD_BY_ID), min_length=1, max_length=6)
    difficulty: int = Field(default=1, ge=1, le=3)
    desired: int = Field(default=10, ge=1, le=20)


class LoginRefill(BaseModel):
    session_key: str = Field(min_length=16, max_length=80, pattern=r"^[a-zA-Z0-9-]+$")
    target: int = Field(default=12, ge=10, le=15)


def create_app(db_path=None, *, demo=None, provider_factory=None, auto_worker=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = GameEngine(Database(db_path or os.getenv("QUIZQUEST_BACKEND_DB"), demo=demo))
        app.state.refills = RefillService(app.state.engine.db, provider_factory)
        run_worker = auto_worker if auto_worker is not None else os.getenv("QUIZQUEST_INLINE_WORKER", "1") == "1"
        if run_worker:
            app.state.refills.start()
        try:
            yield
        finally:
            app.state.refills.stop()

    app = FastAPI(title="QuizQuest", version="0.4.0", lifespan=lifespan)

    def engine(request: Request):
        return request.app.state.engine

    def player(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        pid = engine(request).authenticate(credentials.credentials) if credentials else None
        if not pid:
            raise HTTPException(401, "A valid explorer token is required", headers={"WWW-Authenticate": "Bearer"})
        return pid

    def admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        expected = os.getenv("QUIZQUEST_ADMIN_TOKEN", "")
        if not expected:
            raise HTTPException(503, "Administration is not configured")
        if not credentials or not secrets.compare_digest(credentials.credentials, expected):
            raise HTTPException(403, "Administrator access required")

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse(status_code=409 if isinstance(exc, PoolExhausted) else 422, content={"detail": str(exc)})

    @app.get("/health")
    def health(request: Request):
        provider = request.app.state.refills.provider
        return {"status": "ok", "version": "0.4.0", "ai_configured": request.app.state.refills.configured, "ai_provider": provider,
                "cloud_provider": cloud_provider_name() if provider == "hybrid" else None,
                "cloud_configured": cloud_key_available() if provider == "hybrid" else False}

    @app.post("/v1/players", status_code=201)
    def new_player(body: NewPlayer, request: Request):
        # This returns a bearer token once. Store it privately on the client.
        return engine(request).create_player(body.name, body.age)

    @app.get("/v1/me")
    def profile(request: Request, pid=Depends(player)):
        return engine(request).profile(pid)

    @app.get("/v1/me/collection")
    def collection(request: Request, review: bool = False, pid=Depends(player)):
        return engine(request).collection(pid, review)

    @app.get("/v1/me/sessions")
    def sessions(request: Request, pid=Depends(player)):
        return engine(request).recent(pid)

    @app.post("/v1/sessions", status_code=201)
    def start(body: StartAdventure, request: Request, pid=Depends(player)):
        if body.mode != "review":
            worlds = [body.world] if body.world in WORLD_BY_ID else list(WORLD_BY_ID)
            request.app.state.refills.stream(pid, worlds, body.difficulty, body.count)
        return engine(request).start(pid, **body.model_dump())

    @app.post("/v1/me/seen")
    def seen(body: Seen, request: Request, pid=Depends(player)):
        request.app.state.refills.mark_seen(pid, body.question_ids)
        return {"status": "saved"}

    @app.post("/v1/stream")
    def stream(body: Stream, request: Request, pid=Depends(player)):
        if len(set(body.worlds)) != len(body.worlds) or any(w not in WORLD_BY_ID for w in body.worlds):
            raise ValueError("Choose valid, distinct worlds")
        return request.app.state.refills.stream(pid, body.worlds, body.difficulty, body.desired)

    @app.get("/v1/refills/{job_id}")
    def refill_job(job_id: str, request: Request, pid=Depends(player)):
        job = request.app.state.refills.progress(pid, job_id)
        if not job:
            raise HTTPException(404, "Refill job not found")
        return job

    @app.post("/v1/me/login-refills")
    def login_refill(body: LoginRefill, request: Request, pid=Depends(player)):
        return request.app.state.refills.logins.start(pid, body.session_key, body.target)

    @app.get("/v1/me/login-refills/{refill_id}")
    def login_progress(refill_id: str, request: Request, pid=Depends(player)):
        service = request.app.state.refills.logins
        service.advance()
        result = service.progress(pid, refill_id)
        if not result:
            raise HTTPException(404, "Login refill not found")
        return result

    @app.get("/v1/sessions/{session_id}")
    def session(session_id: str, request: Request, pid=Depends(player)):
        return engine(request).session(pid, session_id)

    @app.post("/v1/sessions/{session_id}/answers")
    def answer(session_id: str, body: Answer, request: Request, pid=Depends(player)):
        return engine(request).answer(pid, session_id, body.question_id, body.choice)

    @app.post("/v1/sessions/{session_id}/next")
    def next_question(session_id: str, request: Request, pid=Depends(player)):
        return engine(request).next(pid, session_id)

    @app.get("/v1/pool")
    def pool(request: Request):
        # Public editorial packs include answers for offline play; never include player records.
        with engine(request).db.connect() as conn:
            return [json.loads(r[0]) for r in conn.execute("SELECT payload FROM questions WHERE status='approved' ORDER BY created_at DESC,id LIMIT 500")]

    @app.get("/v1/admin/questions", dependencies=[Depends(admin)])
    def pending(request: Request, status: str = "pending"):
        if status not in ("pending", "approved", "rejected"):
            raise ValueError("Unknown review status")
        with engine(request).db.connect() as conn:
            return [{"question": json.loads(r["payload"]), "review_note": r["review_note"], "created_at": r["created_at"]} for r in conn.execute("SELECT * FROM questions WHERE status=? ORDER BY created_at DESC LIMIT 200", (status,))]

    @app.post("/v1/admin/questions/{question_id}/approve", dependencies=[Depends(admin)])
    def approve(question_id: str, body: Review, request: Request):
        with engine(request).db.connect(write=True) as conn:
            q = engine(request).db.question(conn, question_id); q.validate()
            changed = conn.execute("UPDATE questions SET status='approved',review_note=? WHERE id=? AND status='pending'", ("Human approved: " + body.note, question_id)).rowcount
            if not changed:
                raise HTTPException(409, "Only pending questions can be approved")
        return {"status": "approved", "id": question_id}

    @app.post("/v1/admin/questions/{question_id}/reject", dependencies=[Depends(admin)])
    def reject(question_id: str, body: Review, request: Request):
        with engine(request).db.connect(write=True) as conn:
            changed = conn.execute("UPDATE questions SET status='rejected',review_note=? WHERE id=? AND status='pending'", ("Human rejected: " + body.note, question_id)).rowcount
            if not changed:
                raise HTTPException(409, "Only pending questions can be rejected")
        return {"status": "rejected", "id": question_id}

    return app


app = create_app()
