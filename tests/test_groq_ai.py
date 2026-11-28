import json

import httpx
import pytest

from backend.ai import BatchPipeline, CHECK_SCHEMA
from backend.groq_ai import GroqProvider, cloud_key_available
from backend.hybrid_ai import HybridProvider
from backend.refills import RefillService
from quizquest.database import Database
from backend.main import create_app
from fastapi.testclient import TestClient
from tests.test_local_ai import local_provider


def groq_provider(monkeypatch, *, finish_reason="stop", malformed=False):
    local, local_requests = local_provider(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-secret")
    provider = GroqProvider()
    headers = dict(provider.client.headers)
    provider.local_client.close(); provider.sources.close(); provider.client.close()
    provider.local_client, provider.sources = local.client, local.sources
    cloud_requests = []
    def respond(request):
        cloud_requests.append(request)
        assert request.url.host == "api.groq.com"
        assert request.url.path == "/openai/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer test-groq-secret"
        body = json.loads(request.content)
        assert body["model"] == "openai/gpt-oss-20b"
        assert body["response_format"]["json_schema"]["strict"] is True
        schema = body["response_format"]["json_schema"]["schema"]
        result = local.client.post("/api/chat", json={"model": "qwen3:4b", "stream": False, "think": False, "messages": body["messages"], "format": schema}).json()["message"]["content"]
        if malformed:
            result = json.dumps({"valid": "yes", "reason": "wrong type"})
        return httpx.Response(200, json={"choices": [{"finish_reason": finish_reason, "message": {"content": result}}]})
    provider.client = httpx.Client(base_url="https://api.groq.com/openai/v1", headers=headers, transport=httpx.MockTransport(respond))
    return provider, cloud_requests, local_requests


def test_groq_grounded_generation_has_local_embeddings_and_private_credentials(tmp_path, monkeypatch):
    provider, cloud_requests, local_requests = groq_provider(monkeypatch)
    try:
        db = Database(tmp_path / "groq.db", demo=False)
        assert BatchPipeline(db, provider).refill(size=1)["approved"] == 1
        assert cloud_requests and any(r.url.path == "/api/embed" for r in local_requests)
        with db.connect() as conn:
            question = json.loads(conn.execute("SELECT payload FROM questions").fetchone()[0])
            assert question["options"][question["answer"]] == "Jupiter"
            assert question["source_url"] == "https://en.wikipedia.org/wiki/Europa_(moon)"
    finally:
        provider.close()


@pytest.mark.parametrize("finish,malformed", [("length", False), ("stop", True)])
def test_groq_incomplete_or_invalid_validation_fails_closed(monkeypatch, finish, malformed):
    provider, _, _ = groq_provider(monkeypatch, finish_reason=finish, malformed=malformed)
    try:
        with pytest.raises(ValueError):
            provider.structured("Review", {"evidence": {"source_excerpt": "Europa is one of the four Galilean moons of Jupiter."}}, CHECK_SCHEMA)
    finally:
        provider.close()


def test_free_cloud_selection_never_uses_an_openai_key(monkeypatch):
    monkeypatch.setenv("QUIZQUEST_CLOUD_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-be-used")
    assert not cloud_key_available()
    def paid_provider():
        raise AssertionError("Free setup must not activate OpenAI")
    monkeypatch.setattr("backend.hybrid_ai.OpenAIProvider", paid_provider)
    provider = HybridProvider()
    assert not provider.cloud_enabled
    provider.close()


def test_groq_quota_failure_falls_back_to_local_and_counts_attempt(tmp_path, monkeypatch):
    from tests.test_starter_login_hybrid import hybrid_fakes
    from tests.test_continuous_ai import ResearchProvider
    hybrid_fakes(monkeypatch)
    monkeypatch.setenv("QUIZQUEST_CLOUD_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-secret")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    class Quota(ResearchProvider):
        def discover(self, *args):
            raise httpx.HTTPStatusError("Free quota used", request=httpx.Request("POST", "https://api.groq.com"), response=httpx.Response(429))
    monkeypatch.setattr("backend.hybrid_ai.GroqProvider", Quota)
    db = Database(tmp_path / "fallback.db", demo=False)
    service = RefillService(db); job = service.queue("space", 1, 10)
    assert service.run_once() and service.job(job["id"])["state"] == "ready"
    with db.connect() as conn:
        assert conn.execute("SELECT batches FROM hybrid_cloud_budget").fetchone()[0] == 1


def test_dedicated_backend_pool_and_health_do_not_expose_credentials(tmp_path, monkeypatch):
    pool = tmp_path / "pool.db"
    desktop = tmp_path / "desktop.db"
    monkeypatch.setenv("QUIZQUEST_DB", str(desktop))
    monkeypatch.setenv("QUIZQUEST_BACKEND_DB", str(pool))
    monkeypatch.setenv("QUIZQUEST_AI_PROVIDER", "hybrid")
    monkeypatch.setenv("QUIZQUEST_CLOUD_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "private-test-key")
    with TestClient(create_app(auto_worker=False)) as api:
        health = api.get("/health")
        assert health.json()["cloud_provider"] == "groq" and health.json()["cloud_configured"]
        assert "private-test-key" not in health.text
        assert api.app.state.engine.db.path == str(pool)
    assert pool.exists() and not desktop.exists()
