import copy
import json
from importlib.resources import files

import pytest

from backend.ai import BatchPipeline


class FakeProvider:
    embedding_model = "fake-embedding-v1"

    def generate(self, facts):
        return [{"fact_id": f["id"], "prompt": f"Which planet has the strongest winds?", "options": [f["answer"], "Mars", "Venus", "Jupiter"], "answer": 0, "explanation": f["statement"], "fact": f["statement"]} for f in facts]

    def embed(self, texts):
        return [[1.0, 0.0, 0.0] for text in texts]

    def check(self, candidate, fact):
        return True, "Supported by supplied evidence"

    def same_concept(self, candidate, neighbours):
        return False, "Different tested relationship"


def facts():
    return json.loads(files("quizquest").joinpath("data/facts.json").read_text(encoding="utf-8"))[:1]


def test_grounded_generation_is_pending_and_semantics_are_reviewed(game):
    pipeline = BatchPipeline(game.db, FakeProvider())
    report = pipeline.refill(facts(), auto_approve=False)
    assert report["pending"] == 1
    with game.db.connect() as conn:
        row = conn.execute("SELECT * FROM questions WHERE status='pending'").fetchone()
        assert "1.000" in row["review_note"]
        assert "HUMAN REVIEW" in row["review_note"]
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 108
    assert pipeline.refill(facts())["pending"] == 0


def test_answer_must_match_grounded_fact(game):
    class WrongAnswer(FakeProvider):
        def generate(self, facts):
            candidates = super().generate(facts)
            candidates[0]["answer"] = 1
            return candidates
    assert BatchPipeline(game.db, WrongAnswer()).refill(facts())["rejected"] == 1


def test_reworded_concept_and_exact_duplicate_are_not_inserted(game):
    pipeline = BatchPipeline(game.db, FakeProvider())
    assert pipeline.refill(facts())["approved"] == 1
    # An already labelled concept is never sent for another generation batch.
    assert pipeline.refill(facts())["pending"] == 0
    other = copy.deepcopy(facts())
    other[0]["id"] = "different-source"
    other[0]["concept_id"] = "space:incorrectly-labelled-duplicate"
    # Even with a different label, the normalized fingerprint rejects the duplicate.
    report = pipeline.refill(other)
    assert report["rejected"] == 1 and report["pending"] == 0


def test_independent_review_rejects_unsupported_candidate(game):
    class Reject(FakeProvider):
        def check(self, candidate, fact):
            return False, "Explanation is not supported"
    assert BatchPipeline(game.db, Reject()).refill(facts())["pending"] == 0


def test_provider_failure_does_not_damage_pool(game):
    class Failed(FakeProvider):
        def generate(self, facts):
            raise RuntimeError("Provider offline")
    with pytest.raises(RuntimeError):
        BatchPipeline(game.db, Failed()).refill(facts())
    with game.db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 108
        assert conn.execute("SELECT status FROM generation_runs").fetchone()[0] == "failed"
