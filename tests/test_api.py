import json
from dataclasses import asdict, replace

from fastapi.testclient import TestClient

from backend.main import create_app
from quizquest.models import fingerprint


def test_api_gameplay_auth_and_pool(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_ADMIN_TOKEN", "operator-secret-for-tests")
    with TestClient(create_app(tmp_path / "api.db", demo=True, auto_worker=False)) as client:
        assert client.get("/health").json()["status"] == "ok"
        assert client.get("/v1/me").status_code == 401
        p = client.post("/v1/players", json={"name": "Luna"}).json()
        headers = {"Authorization": "Bearer " + p["token"]}
        assert client.get("/v1/me", headers=headers).json()["name"] == "Luna"
        assert "token_hash" not in client.get("/v1/me", headers=headers).json()
        s = client.post("/v1/sessions", headers=headers, json={"world": "science", "count": 1}).json()
        assert "answer" not in s["question"]
        assert client.post(f"/v1/sessions/{s['id']}/next", headers=headers).status_code == 422
        bank = client.get("/v1/pool").json()
        q = next(q for q in bank if q["id"] == s["question"]["id"])
        answer = client.post(f"/v1/sessions/{s['id']}/answers", headers=headers, json={"question_id": q["id"], "choice": q["answer"]})
        assert answer.status_code == 200 and answer.json()["correct"]
        assert client.post(f"/v1/sessions/{s['id']}/next", headers=headers).json()["done"]
        assert client.get("/v1/admin/questions", headers=headers).status_code == 403


def test_pending_questions_never_reach_game_or_pack(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZQUEST_ADMIN_TOKEN", "operator-test")
    with TestClient(create_app(tmp_path / "api.db", demo=True, auto_worker=False)) as client:
        db = client.app.state.engine.db
        with db.connect(write=True) as conn:
            original = db.question(conn, conn.execute("SELECT id FROM questions LIMIT 1").fetchone()[0])
            q = replace(original, id="pending-test", concept_id="test:new-concept", prompt="A new question for the review queue?")
            conn.execute("INSERT INTO questions(id,world,concept_id,fingerprint,difficulty,payload,status) VALUES(?,?,?,?,?,?,'pending')", (q.id, q.world, q.concept_id, fingerprint(q.prompt), q.difficulty, json.dumps(asdict(q))))
        assert q.id not in {q["id"] for q in client.get("/v1/pool").json()}
        admin = {"Authorization": "Bearer operator-test"}
        assert len(client.get("/v1/admin/questions", headers=admin).json()) == 1
        assert client.post("/v1/admin/questions/pending-test/approve", headers=admin, json={"note": "Checked the source, answer, and all distractors."}).status_code == 200
        assert q.id in {q["id"] for q in client.get("/v1/pool").json()}
        assert client.post("/v1/admin/questions/pending-test/approve", headers=admin, json={"note": "Checked the source again."}).status_code == 409


def test_no_admin_configuration_fails_closed(tmp_path, monkeypatch):
    monkeypatch.delenv("QUIZQUEST_ADMIN_TOKEN", raising=False)
    with TestClient(create_app(tmp_path / "api.db", demo=True, auto_worker=False)) as client:
        assert client.get("/v1/admin/questions").status_code == 503


def test_one_player_cannot_read_anothers_session(tmp_path):
    with TestClient(create_app(tmp_path / "api.db", demo=True, auto_worker=False)) as client:
        a = client.post("/v1/players", json={"name": "A"}).json()
        b = client.post("/v1/players", json={"name": "B"}).json()
        s = client.post("/v1/sessions", headers={"Authorization": "Bearer " + a["token"]}, json={"world": "space"}).json()
        assert client.get(f"/v1/sessions/{s['id']}", headers={"Authorization": "Bearer " + b["token"]}).status_code == 422
