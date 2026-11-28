from concurrent.futures import ThreadPoolExecutor

import pytest

from quizquest.database import Database
from quizquest.engine import GameEngine, PoolExhausted
from quizquest.models import fingerprint
from tests.conftest import complete, correct_answer


def test_bank_and_normalization(game):
    with game.db.connect() as conn:
        rows = conn.execute("SELECT id FROM questions").fetchall()
        assert len(rows) == 108
        for row in rows:
            game.db.question(conn, row[0]).validate()
    assert fingerprint(" WHICH planet? ") == fingerprint("which PLANET")


def test_no_repeats_after_restart_or_abandonment(game, player):
    seen = set()
    for _ in range(18):
        session = game.start(player, world="space", count=1)
        q = session["question"]
        assert q["concept_id"] not in seen
        seen.add(q["concept_id"])
        # Simulate closing before answering; exposure remains durable.
        game = GameEngine(Database(game.db.path, demo=True))
        assert game.session(player, session["id"])["question"]["id"] == q["id"]
    with pytest.raises(PoolExhausted):
        game.start(player, world="space")


def test_answer_retry_and_concurrency_cannot_duplicate_xp(game, player):
    s = game.start(player, world="animals", count=1)
    answer = correct_answer(game, s)
    def submit(_):
        return game.answer(player, s["id"], s["question"]["id"], answer)
    with ThreadPoolExecutor(max_workers=4) as pool:
        feedback = list(pool.map(submit, range(8)))
    assert all(f == feedback[0] for f in feedback)
    assert game.profile(player)["xp"] == feedback[0]["xp"]
    assert game.profile(player)["total"] == 1


def test_concurrent_sessions_never_deliver_same_concept(game, player):
    with ThreadPoolExecutor(max_workers=4) as pool:
        sessions = list(pool.map(lambda _: game.start(player, world="science"), range(4)))
    assert len({s["question"]["concept_id"] for s in sessions}) == 4


def test_daily_resumes_and_awards_bonus_once(game, player):
    s = game.start(player, mode="daily")
    assert game.start(player, mode="daily")["id"] == s["id"]
    s = complete(game, player, s)
    xp = game.profile(player)["xp"]
    assert s["xp"] == xp
    assert xp >= 5 * 20 + 50
    assert game.start(player, mode="daily")["done"]
    game.next(player, s["id"])
    assert game.profile(player)["xp"] == xp
    assert game.profile(player)["daily_done"]
    assert "daily" in {b["badge"] for b in game.profile(player)["badges"]}


def test_adaptive_difficulty_moves_after_two_correct(game, player):
    s = game.start(player, world="space", difficulty=1)
    for _ in range(2):
        game.answer(player, s["id"], s["question"]["id"], correct_answer(game, s))
        s = game.next(player, s["id"])
    assert s["difficulty"] == 2
    assert s["question"]["difficulty"] == 2
    for _ in range(2):
        game.answer(player, s["id"], s["question"]["id"], (correct_answer(game, s) + 1) % 4)
        s = game.next(player, s["id"])
    assert s["difficulty"] == 1


def test_progress_unlocks_badges_and_persists(game, player):
    for _ in range(2):
        complete(game, player, game.start(player, world="world"))
    profile = GameEngine(Database(game.db.path, demo=True)).profile(player)
    assert profile["level"] >= 2
    assert profile["discoveries"] == 10
    assert {"first", "perfect", "streak"} <= {b["badge"] for b in profile["badges"]}
    assert all(w["unlocked"] for w in profile["worlds"])


def test_review_is_explicit_and_cannot_farm_rewards(game, player):
    complete(game, player, game.start(player, world="space", count=1), correct=False)
    xp = game.profile(player)["xp"]
    assert len(game.collection(player, review=True)) == 1
    complete(game, player, game.start(player, mode="review"))
    assert game.profile(player)["xp"] == xp
    assert not game.collection(player, review=True)
    with pytest.raises(PoolExhausted):
        game.start(player, mode="review")


def test_profile_isolation_and_no_answer_leak(game, player):
    other = game.create_player("Another explorer")["id"]
    s = game.start(player, world="space")
    assert "answer" not in s["question"] and "explanation" not in s["question"]
    with pytest.raises(ValueError):
        game.answer(other, s["id"], s["question"]["id"], 0)
    assert game.profile(other)["total"] == 0
    assert game.profile(other)["worlds"][0]["remaining"] == 18


def test_locked_world_and_invalid_flow(game, player):
    with pytest.raises(ValueError):
        game.start(player, world="sports")
    s = game.start(player, world="space")
    with pytest.raises(ValueError):
        game.next(player, s["id"])
    with pytest.raises(ValueError):
        game.answer(player, s["id"], "not-current", 0)
    with pytest.raises(ValueError):
        game.answer(player, s["id"], s["question"]["id"], True)


def test_small_pool_shortens_session_without_recycling(game, player):
    for _ in range(16):
        complete(game, player, game.start(player, world="animals", count=1))
    s = game.start(player, world="animals", count=10)
    assert s["target"] == 2
    assert complete(game, player, s)["answered"] == 2
    with pytest.raises(PoolExhausted):
        game.start(player, world="animals")
