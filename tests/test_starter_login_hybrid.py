import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from backend.hybrid_ai import HybridProvider
from backend.main import create_app
from backend.providers import create_provider
from backend.refills import RefillService
from desktop.stream import QuestionStreamClient
from desktop.window import MainWindow
from quizquest.database import Database
from quizquest.engine import GameEngine
from quizquest.models import Question, fingerprint
from tests.test_continuous_ai import ResearchProvider


def test_starter_200_preserves_exposures_and_does_not_reseed_seen(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_STARTER", "1")
    db = Database(tmp_path / "game.db", demo=False)
    game = GameEngine(db)
    player = game.create_player()["id"]
    with db.connect() as conn:
        questions = [Question(**json.loads(r[0])) for r in conn.execute("SELECT payload FROM questions")]
    assert len(questions) == 200
    assert len({q.concept_id for q in questions}) == 200
    assert len({fingerprint(q.prompt) for q in questions}) == 200
    assert len({q.world for q in questions}) == 6
    for q in questions:
        q.validate()
    first = game.start(player, world="space", count=1)
    reopened = GameEngine(Database(db.path, demo=False))
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 200
        assert first["question"]["id"] not in {r["id"] for r in reopened._eligible(conn, player)}


def test_upgrade_restores_retired_starter_without_resetting_history(tmp_path, monkeypatch):
    db = Database(tmp_path / "old.db", demo=True)
    game = GameEngine(db); player = game.create_player()["id"]
    session = game.start(player, world="space", count=1)
    Database(db.path, demo=False)  # Legacy AI-only mode retires demo entries.
    monkeypatch.setenv("QUIZQUEST_STARTER", "1")
    restored = Database(db.path, demo=False)
    with restored.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 200
        assert conn.execute("SELECT COUNT(*) FROM exposures WHERE player_id=?", (player,)).fetchone()[0] == 1
    assert GameEngine(restored).session(player, session["id"])["question"]["id"] == session["question"]["id"]


def test_login_generates_twelve_new_questions_despite_full_starter_stock(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_STARTER", "1")
    app = create_app(tmp_path / "api.db", demo=False, provider_factory=ResearchProvider, auto_worker=False)
    with TestClient(app) as api:
        player = api.post("/v1/players", json={}).json()
        headers = {"Authorization": "Bearer " + player["token"]}
        body = {"session_key": str(uuid.uuid4()), "target": 12}
        path = "/v1/me/login-refills"
        assert api.post(path, json=body).status_code == 401
        campaign = api.post(path, json=body, headers=headers).json()
        assert campaign["generated"] == 0
        assert api.post(path, json=body, headers=headers).json()["id"] == campaign["id"]
        for _ in range(8):
            app.state.refills.run_once()
            result = api.get(path + "/" + campaign["id"], headers=headers).json()
            if result["state"] == "ready":
                break
        assert result["state"] == "ready" and result["generated"] == 12
        assert len(result["questions"]) == 12
        assert all(not q["id"].startswith("seed-") for q in result["questions"])
        with app.state.engine.db.connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 212
        # A different visit requests NEW approvals even though 212 are cached.
        next_visit = api.post(path, json={"session_key": str(uuid.uuid4())}, headers=headers).json()
        assert next_visit["generated"] == 0 and next_visit["id"] != campaign["id"]
        other = api.post("/v1/players", json={}).json()
        assert api.get(path + "/" + campaign["id"], headers={"Authorization": "Bearer " + other["token"]}).status_code == 404


def test_login_job_survives_worker_restart_and_failure_keeps_starter_playable(tmp_path):
    db = Database(tmp_path / "durable.db", demo=False)
    player = GameEngine(db).create_player()["id"]
    service = RefillService(db, ResearchProvider)
    campaign = service.logins.start(player, str(uuid.uuid4()))
    restored = RefillService(Database(db.path, demo=False), ResearchProvider)
    assert restored.run_once()
    assert restored.logins.progress(player, campaign["id"])["generated"] > 0
    class Offline(ResearchProvider):
        def discover(self, *args):
            raise httpx.ConnectError("offline")
    restored.provider_factory = Offline
    assert restored.run_once()
    restored.logins.advance()
    status = restored.logins.progress(player, campaign["id"])
    assert status["state"] == "failed" and status["generated"] > 0
    assert GameEngine(db).start(player, world="space", count=1)["question"]


def hybrid_fakes(monkeypatch, *, failure=None):
    monkeypatch.setenv("QUIZQUEST_CLOUD_PROVIDER", "openai")
    monkeypatch.setenv("QUIZQUEST_AI_PROVIDER", "hybrid")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("QUIZQUEST_CLOUD_DAILY_BATCH_LIMIT", "1")
    class Local(ResearchProvider):
        embedding_model = "ollama:test-fixed-space"
    class Cloud(ResearchProvider):
        calls = 0
        def discover(self, *args):
            type(self).calls += 1
            if failure == "discover":
                raise httpx.ConnectError("unavailable")
            return super().discover(*args)
        def check(self, candidate, fact):
            if failure == "check":
                raise httpx.HTTPStatusError("quota", request=httpx.Request("POST", "https://example.test"), response=httpx.Response(429))
            if failure == "reject":
                return False, "Unsupported content"
            return super().check(candidate, fact)
        def embed(self, texts):
            raise AssertionError("Hybrid must never mix cloud embedding vectors")
    monkeypatch.setattr("backend.hybrid_ai.OllamaProvider", Local)
    monkeypatch.setattr("backend.hybrid_ai.OpenAIProvider", Cloud)
    return Cloud


@pytest.mark.parametrize("failure", [None, "discover", "check"])
def test_hybrid_cloud_and_fallback_share_local_vectors_and_enforce_cloud_cap(tmp_path, monkeypatch, failure):
    cloud = hybrid_fakes(monkeypatch, failure=failure)
    db = Database(tmp_path / "hybrid.db", demo=False)
    service = RefillService(db)
    job = service.queue("space", 1, 10)
    assert service.run_once() and service.job(job["id"])["state"] == "ready"
    assert cloud.calls == 1
    with db.connect() as conn:
        assert {r[0] for r in conn.execute("SELECT embedding_model FROM questions")} == {"ollama:test-fixed-space:question-fact-v2"}
        assert conn.execute("SELECT batches FROM hybrid_cloud_budget").fetchone()[0] == 1
    # The cap selects local generation; it never blocks new free questions.
    job = service.queue("animals", 1, 10)
    assert service.run_once() and service.job(job["id"])["state"] == "ready"
    assert cloud.calls == 1


def test_cloud_rejection_does_not_retry_validation_until_it_passes(tmp_path, monkeypatch):
    cloud = hybrid_fakes(monkeypatch, failure="reject")
    db = Database(tmp_path / "reject.db", demo=False)
    service = RefillService(db); job = service.queue("space", 1, 10)
    service.run_once()
    assert service.job(job["id"])["state"] == "failed" and cloud.calls == 1
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 0


def test_hybrid_without_key_uses_local_only(tmp_path, monkeypatch):
    hybrid_fakes(monkeypatch)
    monkeypatch.delenv("OPENAI_API_KEY")
    provider = create_provider()
    assert isinstance(provider, HybridProvider) and not provider.cloud_enabled
    provider.close()
    db = Database(tmp_path / "no-key.db", demo=False)
    service = RefillService(db); job = service.queue("space", 1, 10)
    assert service.run_once() and service.job(job["id"])["state"] == "ready"
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM hybrid_cloud_budget").fetchone()[0] == 0


def test_desktop_requests_login_topup_once_per_activation_without_blocking_play(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_STARTER", "1")
    monkeypatch.setenv("QUIZQUEST_LOGIN_REFILL", "1")
    calls = []
    def login(client, session_key, progress, cancelled):
        calls.append((client.player_id, session_key))
        progress("12 / 12 fresh questions ready")
        return 12
    monkeypatch.setattr(QuestionStreamClient, "login_refill", login)
    app = QApplication.instance() or QApplication([])
    game = GameEngine(Database(tmp_path / "ui.db", demo=False))
    window = MainWindow(game); window.show()
    for _ in range(100):
        QTest.qWait(10)
        if calls and not window.jobs:
            break
    assert len(calls) == 1 and window.current_page == "home"
    for page in ("worlds", "settings", "home"):
        window.navigate(page); app.processEvents()
    assert len(calls) == 1
    window.switch_player(game.create_player("Second")["id"])
    for _ in range(100):
        QTest.qWait(10)
        if len(calls) == 2 and not window.jobs:
            break
    assert len(calls) == 2 and calls[0][1] != calls[1][1]
    window.launch(world="space", count=1)
    assert window.current_page == "quiz"
    window.close(); app.processEvents()
