import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.ai import BatchPipeline, OpenAIProvider, approved_source
from backend.main import create_app
from backend.refills import RefillService
from desktop.stream import QuestionStreamClient
from quizquest.database import Database
from quizquest.engine import GameEngine, PoolExhausted
from quizquest.models import Question
from quizquest.models import fingerprint


class ResearchProvider:
    embedding_model = "test-research-v1"
    discoveries = 0
    checks = 0

    def discover(self, world, difficulty, age, excluded, size, round_number):
        type(self).discoveries += 1
        return [{"id": f"fact-{round_number}-{n}", "world": world, "topic": "New research", "concept_id": f"{world}:new-relationship-{round_number}-{n}", "difficulty": difficulty,
            "statement": f"Sourced relationship {round_number}-{n} has answer A{round_number}-{n}.", "answer": f"A{round_number}-{n}",
            "source_url": "https://science.nasa.gov/test-research", "source_title": "Test evidence", "checked_on": date.today().isoformat(), "age_min": max(6, age - 2), "age_max": min(15, age + 2)} for n in range(size)]

    def generate(self, facts):
        return [{"fact_id": f["id"], "prompt": "What is the answer for " + f["concept_id"] + "?", "options": [f["answer"], "B", "C", "D"], "answer": 0, "explanation": f["statement"], "fact": f["statement"]} for f in facts]

    def check(self, candidate, fact):
        return True, "All automated checks pass in this test"

    def same_concept(self, candidate, neighbours):
        type(self).checks += 1
        return False, "Different specific facts, even though vectors are similar"

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]

    def close(self):
        pass


def new_game(tmp_path):
    return GameEngine(Database(tmp_path / "ai.db", demo=False))


def test_default_app_has_no_fixed_bank_and_legacy_history_is_preserved(tmp_path):
    game = new_game(tmp_path)
    with game.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 0
    legacy = GameEngine(Database(tmp_path / "legacy.db", demo=True))
    player = legacy.create_player()["id"]
    session = legacy.start(player, world="space", count=1)
    upgraded = GameEngine(Database(legacy.db.path, demo=False))
    assert upgraded.session(player, session["id"])["question"]["id"] == session["question"]["id"]
    with upgraded.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM exposures").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 0


def test_dynamic_research_grows_past_old_bank_without_fact_catalogue(tmp_path):
    game = new_game(tmp_path)
    provider = ResearchProvider()
    for _ in range(15):
        report = BatchPipeline(game.db, provider).refill(size=8)
        assert report["approved"] == 8
    with game.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 120
    assert provider.checks > 0  # High similarity is compared by meaning, not blindly rejected.


def test_semantic_paraphrase_with_different_label_is_rejected(tmp_path):
    game = new_game(tmp_path)
    assert BatchPipeline(game.db, ResearchProvider()).refill(size=1)["approved"] == 1
    class Paraphrase(ResearchProvider):
        def same_concept(self, candidate, neighbours):
            return True, "Same tested relationship, different words and concept label"
    report = BatchPipeline(game.db, Paraphrase()).refill(size=1)
    assert report["rejected"] == 1 and report["approved"] == 0
    with game.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 1


def test_refill_uses_per_player_unseen_stock_not_global_pool_size(tmp_path):
    game = new_game(tmp_path)
    service = RefillService(game.db, ResearchProvider)
    player, other = game.create_player()["id"], game.create_player()["id"]
    BatchPipeline(game.db, ResearchProvider()).refill(size=20)
    questions = service.stock(player, ["space"], 10)
    service.mark_seen(player, [q["id"] for q in questions])
    assert service.stream(other, ["space"], 1)["refill"] is None
    refill = service.stream(player, ["space"], 1)["refill"]
    assert refill["state"] == "queued"
    assert service.run_once()
    batch = service.stream(player, ["space"], 1)
    assert batch["available"] > 0
    assert not {q["id"] for q in batch["questions"]} & {q["id"] for q in questions}
    restored = RefillService(Database(game.db.path, demo=False), ResearchProvider)
    assert len(restored.stock(player, ["space"], 10)) == batch["available"]


def test_concurrent_requests_share_job_and_only_one_worker_generates(tmp_path):
    game = new_game(tmp_path)
    service = RefillService(game.db, ResearchProvider)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = list(pool.map(lambda _: service.queue("space", 1, 10), range(8)))
    assert len({j["id"] for j in jobs}) == 1
    entered, release = threading.Event(), threading.Event()
    class Slow(ResearchProvider):
        def discover(self, *args):
            entered.set(); assert release.wait(5)
            return super().discover(*args)
    first = RefillService(game.db, Slow)
    second = RefillService(game.db, ResearchProvider)
    second.queue("science", 1, 10)
    with ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(first.run_once)
        assert entered.wait(3)
        assert not second.run_once()
        release.set(); assert running.result()
    assert first.job(jobs[0]["id"])["state"] == "ready"
    assert second.run_once()


def test_provider_failure_cooldown_and_budget_are_durable(tmp_path, monkeypatch):
    game = new_game(tmp_path)
    class Down(ResearchProvider):
        def discover(self, *args):
            raise RuntimeError("Provider unavailable")
    service = RefillService(game.db, Down)
    job = service.queue("space", 1, 10)
    assert service.run_once()
    assert service.job(job["id"])["state"] == "failed"
    assert service.queue("space", 1, 10)["id"] == job["id"]
    monkeypatch.setenv("QUIZQUEST_DAILY_BATCH_LIMIT", "1")
    another = service.queue("science", 1, 10)
    assert service.run_once()
    assert "budget" in service.job(another["id"])["error"]
    with game.db.connect() as conn:
        assert conn.execute("SELECT batches FROM generation_budget").fetchone()[0] == 1


def test_stream_api_auth_background_refill_and_persisted_seen_history(tmp_path):
    with TestClient(create_app(tmp_path / "api.db", demo=False, provider_factory=ResearchProvider, auto_worker=False)) as api:
        assert api.get("/v1/pool").json() == []
        assert api.post("/v1/stream", json={"worlds": ["space"]}).status_code == 401
        player = api.post("/v1/players", json={"name": "Explorer"}).json()
        headers = {"Authorization": "Bearer " + player["token"]}
        response = api.post("/v1/stream", json={"worlds": ["space"]}, headers=headers).json()
        assert response["questions"] == [] and response["refill"]["state"] == "queued"
        assert api.app.state.refills.run_once()
        batch = api.post("/v1/stream", json={"worlds": ["space"]}, headers=headers).json()
        assert len(batch["questions"]) == 8
        qid = batch["questions"][0]["id"]
        assert api.post("/v1/me/seen", json={"question_ids": [qid]}, headers=headers).status_code == 200
        assert qid not in {q["id"] for q in api.post("/v1/stream", json={"worlds": ["space"]}, headers=headers).json()["questions"]}
        assert api.post("/v1/stream", json={"worlds": ["invalid"]}, headers=headers).status_code == 422


def test_client_imports_on_demand_and_syncs_only_new_exposures(tmp_path):
    local = GameEngine(Database(tmp_path / "local.db", demo=False))
    player = local.create_player()["id"]
    app = create_app(tmp_path / "server.db", demo=False, provider_factory=ResearchProvider, auto_worker=False)
    with TestClient(app, base_url="http://localhost") as api:
        app.state.refills.queue("space", 1, 10); app.state.refills.run_once()
        client = QuestionStreamClient(local, player, "http://localhost", api)
        assert client.refill(["space"], desired=5, wait=False) == 8
        s = local.start(player, world="space", count=1)
        seen = s["question"]["id"]
        assert client.refill(["space"], desired=5, wait=False) == 0
        identity = client.identity()
        with app.state.engine.db.connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM client_seen WHERE player_id=? AND question_id=?", (identity["id"], seen)).fetchone()[0] == 1
        assert identity["seen_cursor"] > 0
        # Reopening uses the same token and history cursor, not a new anonymous profile.
        reopened = QuestionStreamClient(local, player, "http://localhost", api)
        assert reopened.identity()["id"] == identity["id"]


def test_missing_key_never_falls_back_to_fixed_questions(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("QUIZQUEST_AI_PROVIDER", "openai")
    with TestClient(create_app(tmp_path / "api.db", demo=False, auto_worker=False)) as api:
        p = api.post("/v1/players", json={}).json()
        batch = api.post("/v1/stream", json={"worlds": ["space"]}, headers={"Authorization": "Bearer " + p["token"]}).json()
        assert batch["questions"] == []
        assert batch["refill"]["state"] == "unconfigured"
        assert "OPENAI_API_KEY" in batch["refill"]["error"]


def test_discovery_accepts_only_actual_authoritative_citations(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    provider = OpenAIProvider()
    provider.client.close()
    def respond(request):
        payload = json.loads(request.content)
        if "tools" in payload:
            assert payload["tool_choice"] == "required"
            assert "nasa.gov" in payload["tools"][0]["filters"]["allowed_domains"]
            return httpx.Response(200, json={"status": "completed", "output": [{"content": [{"type": "output_text", "text": "Source-backed research.", "annotations": [{"type": "url_citation", "url": "https://science.nasa.gov/neptune/", "title": "Neptune"}]}]}]})
        facts = [{"statement": "Neptune has powerful winds.", "answer": "Neptune", "concept_id": "neptune:strong-winds", "topic": "Weather", "source_url": "https://science.nasa.gov/neptune/"}, {"statement": "An invented fact", "answer": "Invented", "concept_id": "fake", "topic": "Fake", "source_url": "https://science.nasa.gov/not-actually-cited/"}]
        return httpx.Response(200, json={"status": "completed", "output": [{"content": [{"type": "output_text", "text": json.dumps({"facts": facts})}]}]})
    provider.client = httpx.Client(transport=httpx.MockTransport(respond), base_url="https://api.openai.com/v1")
    facts = provider.discover("space", 1, 10, [], 8, 1)
    assert len(facts) == 1 and facts[0]["source_url"] == "https://science.nasa.gov/neptune/"
    assert not approved_source("https://science.nasa.gov.attacker.example/fake", ["nasa.gov"])
    assert not approved_source("https://user:password@science.nasa.gov/fake", ["nasa.gov"])
    provider.close()


def test_inline_worker_generates_without_manual_operator_action(tmp_path):
    with TestClient(create_app(tmp_path / "inline.db", demo=False, provider_factory=ResearchProvider, auto_worker=True)) as api:
        p = api.post("/v1/players", json={}).json()
        headers = {"Authorization": "Bearer " + p["token"]}
        response = api.post("/v1/stream", json={"worlds": ["science"]}, headers=headers).json()
        job_id = response["refill"]["id"]
        for _ in range(40):
            job = api.get("/v1/refills/" + job_id, headers=headers).json()
            if job["state"] in ("ready", "failed"):
                break
            time.sleep(.1)
        assert job["state"] == "ready"
        assert job["report"]["approved"] == 8


def test_stream_can_deliver_unseen_questions_older_than_newest_500(tmp_path):
    game = new_game(tmp_path)
    player = game.create_player()["id"]
    rows = []
    for n in range(551):
        q = Question(id=f"generated-{n:04}", world="space", topic="Test history", concept_id=f"space:fact-{n}", difficulty=1, prompt=f"Test question {n}?", options=["A", "B", "C", "D"], answer=0, explanation=f"Supported fact {n}.", fact=f"Supported fact {n}.", source_url="https://science.nasa.gov/", source_title="Test evidence", checked_on=date.today().isoformat())
        rows.append((q.id, q.world, q.concept_id, fingerprint(q.prompt), 1, json.dumps(asdict(q))))
    with game.db.connect(write=True) as conn:
        conn.executemany("INSERT INTO questions(id,world,concept_id,fingerprint,difficulty,payload,status) VALUES(?,?,?,?,?,?,'approved')", rows)
    service = RefillService(game.db, ResearchProvider)
    service.mark_seen(player, [r[0] for r in rows[45:]])
    batch = service.stream(player, ["space"], 1)
    assert batch["available"] == 45
    assert len(batch["questions"]) == 40
    assert all(int(q["id"].rsplit("-", 1)[1]) < 45 for q in batch["questions"])


def test_no_citation_research_fails_closed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    provider = OpenAIProvider()
    provider.client.close()
    provider.client = httpx.Client(base_url="https://api.openai.com/v1", transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"status": "completed", "output": [{"content": [{"type": "output_text", "text": "Uncited facts", "annotations": []}]}]})))
    with pytest.raises(ValueError, match="citations"):
        provider.discover("space", 1, 10, [], 8, 1)
    provider.close()


def test_client_receives_approved_questions_before_refill_job_finishes(tmp_path):
    local = GameEngine(Database(tmp_path / "local.db", demo=False))
    player = local.create_player()["id"]
    app = create_app(tmp_path / "server.db", demo=False, provider_factory=ResearchProvider, auto_worker=False)
    with TestClient(app, base_url="http://localhost") as api:
        class PartialClient(QuestionStreamClient):
            inserted = False
            def request(self, method, path, body=None, token=None):
                if path.startswith("/v1/refills/") and not self.inserted:
                    self.inserted = True
                    with app.state.engine.db.connect(write=True) as conn:
                        conn.execute("UPDATE refill_jobs SET state='running' WHERE id=?", (path.rsplit("/", 1)[1],))
                    BatchPipeline(app.state.engine.db, ResearchProvider()).refill(size=1)
                return super().request(method, path, body, token)
        client = PartialClient(local, player, "http://localhost", api)
        messages = []
        assert client.refill(["space"], desired=1, wait=True, progress=messages.append) == 1
        assert client.available(["space"]) == 1
        assert any("1 fresh" in message for message in messages)
        with app.state.engine.db.connect() as conn:
            jobs = conn.execute("SELECT state FROM refill_jobs").fetchall()
            assert len(jobs) == 1 and jobs[0][0] == "running"
