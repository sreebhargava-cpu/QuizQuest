import json

import httpx
import pytest

from backend.ai import BatchPipeline, CHECK_SCHEMA
from backend.local_ai import OllamaProvider, validate_shape, relevant_article
from backend.providers import create_provider, provider_configured
from backend.refills import RefillService
from quizquest.database import Database


def local_provider(monkeypatch, *, evidence_valid=True, installed=True):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11435")
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_VALIDATOR_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_EMBEDDING_MODEL", raising=False)
    provider = OllamaProvider()
    provider.client.close(); provider.sources.close()
    requests = []
    evidence = "Europa is one of the four Galilean moons of Jupiter."
    def respond(request):
        requests.append(request)
        assert "authorization" not in request.headers
        assert request.url.host == "127.0.0.1"
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}, {"name": "nomic-embed-text:latest"}] if installed else []})
        body = json.loads(request.content)
        if request.url.path == "/api/embed":
            assert body["model"] == "nomic-embed-text"
            return httpx.Response(200, json={"embeddings": [[1.0, 0.0] for text in body["input"]]})
        assert request.url.path == "/api/chat"
        assert body["model"] == "qwen3:4b" and body["stream"] is False
        assert body["think"] is False
        props = body["format"]["properties"]
        if "query" in props:
            result = {"query": "Galilean moons"}
        elif "facts" in props:
            result = {"facts": [{"answer": "Jupiter", "concept_id": "europa:parent-planet", "topic": "Moons", "source_url": "https://en.wikipedia.org/wiki/Europa_(moon)", "evidence": evidence if evidence_valid else "This invented sentence is not present in the source article."}]}
        elif "questions" in props:
            facts = json.loads(body["messages"][1]["content"])
            assert facts[0]["source_excerpt"] == evidence
            assert facts[0]["correct_answer"] == "Jupiter"
            result = {"questions": [{"fact_index": 0, "distractors": ["Mars", "Venus", "Earth"]}]}
        elif "valid" in props:
            payload = json.loads(body["messages"][1]["content"])
            assert payload["evidence"]["source_excerpt"] == evidence
            result = {"valid": True, "reason": "Supported by the actual source evidence"}
        else:
            result = {"duplicate": False, "reason": "Different fact"}
        return httpx.Response(200, json={"done": True, "done_reason": "stop", "message": {"content": json.dumps(result)}})
    provider.client = httpx.Client(base_url="http://127.0.0.1:11435", transport=httpx.MockTransport(respond))
    def source(request):
        assert request.url.host == "en.wikipedia.org" and "authorization" not in request.headers
        if request.url.params.get("list") == "search":
            return httpx.Response(200, json={"query": {"search": [{"pageid": 123}]}})
        return httpx.Response(200, json={"query": {"pages": [{"title": "Europa (moon)", "fullurl": "https://en.wikipedia.org/wiki/Europa_(moon)", "extract": evidence, "categories": [{"title": "Category:Galilean moons"}]}]}})
    provider.sources = httpx.Client(transport=httpx.MockTransport(source))
    return provider, requests


def test_free_local_end_to_end_without_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider, requests = local_provider(monkeypatch)
    db = Database(tmp_path / "local.db", demo=False)
    report = BatchPipeline(db, provider).refill(size=1)
    assert report["approved"] == 1
    assert {r.url.path for r in requests} == {"/api/tags", "/api/chat", "/api/embed"}
    with db.connect() as conn:
        row = conn.execute("SELECT payload,embedding_model FROM questions").fetchone()
        assert json.loads(row["payload"])["source_title"] == "Wikipedia · Europa (moon)"
        q = json.loads(row["payload"])
        assert q["options"][q["answer"]] == "Jupiter"
        assert q["prompt"] == "Complete the discovery:\nEuropa is one of the four Galilean moons of _____."
        assert q["explanation"] == "Europa is one of the four Galilean moons of Jupiter."
        assert row["embedding_model"].startswith("ollama:")
    provider.close()


def test_local_discovery_discards_invented_source_quotations(monkeypatch):
    provider, _ = local_provider(monkeypatch, evidence_valid=False)
    assert provider.discover("space", 1, 10, [], 5, 1) == []
    provider.close()


def test_missing_local_models_returns_pull_instructions(monkeypatch):
    provider, _ = local_provider(monkeypatch, installed=False)
    with pytest.raises(ValueError, match="ollama pull"):
        provider.ensure_models()
    provider.close()


def test_free_is_default_even_when_a_paid_api_key_exists(monkeypatch):
    monkeypatch.delenv("QUIZQUEST_AI_PROVIDER", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "unused-test-key")
    provider = create_provider()
    assert isinstance(provider, OllamaProvider)
    assert provider_configured()
    provider.close()


def test_local_mode_rejects_cloud_models_and_nonlocal_endpoint(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "example:cloud")
    with pytest.raises(ValueError, match="cloud"):
        OllamaProvider()
    monkeypatch.delenv("OLLAMA_MODEL")
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://ollama.com")
    with pytest.raises(ValueError, match="loopback"):
        OllamaProvider()


def test_malformed_local_validation_cannot_approve_a_question():
    with pytest.raises(ValueError):
        validate_shape({"valid": "yes", "reason": "bad type"}, CHECK_SCHEMA)
    with pytest.raises(ValueError):
        validate_shape({"valid": True}, CHECK_SCHEMA)


def test_local_failure_does_not_fall_back_to_paid_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_AI_PROVIDER", "ollama")
    monkeypatch.setenv("OPENAI_API_KEY", "must-never-be-used")
    service = RefillService(Database(tmp_path / "queue.db", demo=False))
    def unavailable():
        raise httpx.ConnectError("Ollama is not running")
    service.provider_factory = unavailable
    job = service.queue("space", 1, 10)
    assert service.run_once()
    assert service.job(job["id"])["state"] == "failed"
    assert "Ollama" in service.job(job["id"])["error"]


def test_space_sources_reject_entertainment_and_require_subject_evidence():
    assert not relevant_article("space", {"title": "Us (British TV series)", "categories": [{"title": "Category:British television series"}]})
    assert not relevant_article("space", {"title": "King for a Day", "categories": [{"title": "Category:Rock albums"}]})
    assert not relevant_article("space", {"title": "Star Wars", "categories": [{"title": "Category:Science fiction films"}]})
    assert relevant_article("space", {"title": "Jupiter", "categories": [{"title": "Category:Gas giant planets"}]})
    assert relevant_article("space", {"title": "Stellar evolution", "categories": []})
