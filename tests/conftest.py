import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["PYTHON_DOTENV_DISABLED"] = "1"  # Never import private developer keys/config into tests.
os.environ["QUIZQUEST_STARTER"] = "0"  # Isolate empty-pool/legacy-bank fixtures.
os.environ["QUIZQUEST_LOGIN_REFILL"] = "0"  # GUI tests opt into network workers explicitly.

import pytest

from quizquest.database import Database
from quizquest.engine import GameEngine


@pytest.fixture
def game(tmp_path):
    engine = GameEngine(Database(tmp_path / "test.db", demo=True))
    engine.set_setting("ai_enabled", False)
    return engine


@pytest.fixture
def player(game):
    return game.create_player("Test explorer")["id"]


def correct_answer(game, session):
    with game.db.connect() as conn:
        return game.db.question(conn, session["question"]["id"]).answer


def complete(game, player, session, correct=True):
    while not session["done"]:
        q = session["question"]
        answer = correct_answer(game, session)
        game.answer(player, session["id"], q["id"], answer if correct else (answer + 1) % 4)
        session = game.next(player, session["id"])
    return session
