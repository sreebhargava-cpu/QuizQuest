from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from backend.ai import BatchPipeline
from desktop.stream import QuestionStreamClient
from desktop.theme import STYLE
from desktop.window import MainWindow
from quizquest.database import Database
from quizquest.engine import GameEngine
from tests.conftest import correct_answer
from tests.test_continuous_ai import ResearchProvider


def test_desktop_navigation_quiz_and_results(game):
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = MainWindow(game)
    window.show()
    app.processEvents()
    for page in ("home", "worlds", "collection", "badges", "profile", "settings"):
        window.navigate(page)
        app.processEvents()
        assert window.current_page == page
    window.launch(world="space", count=2)
    app.processEvents()
    assert window.current_page == "quiz"
    for _ in range(2):
        answer = correct_answer(game, window.session_data)
        QTest.mouseClick(window.answer_buttons[answer], Qt.MouseButton.LeftButton)
        app.processEvents()
        assert window.feedback["correct"]
        assert all(not b.isEnabled() for b in window.answer_buttons)
        window.next_question()
        app.processEvents()
    assert window.current_page == "results"
    assert game.profile(window.player_id)["quests"] == 1
    window.close()
    app.processEvents()


def test_empty_ai_desktop_waits_for_generated_content_then_starts(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    game = GameEngine(Database(tmp_path / "empty.db", demo=False))
    window = MainWindow(game)
    window.show()
    calls = []
    def fake_refill(client, worlds, difficulty, desired, wait, progress, cancelled):
        calls.append(worlds)
        progress("Checking a fresh AI batch…")
        BatchPipeline(game.db, ResearchProvider()).refill(size=1)
        return 1
    monkeypatch.setattr(QuestionStreamClient, "refill", fake_refill)
    window.launch(world="space", count=1)
    assert window.current_page == "preparing"
    for _ in range(300):
        QTest.qWait(10)
        if window.current_page == "quiz" and not window.jobs:
            break
    assert window.current_page == "quiz"
    assert calls == [["space"]]
    assert not window.session_data["question"]["id"].startswith("seed-")
    assert window.session_data["target"] == 1
    window.close()
    app.processEvents()


def test_settings_connection_returns_after_first_ready_question(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    game = GameEngine(Database(tmp_path / "empty.db", demo=False))
    window = MainWindow(game)
    window.show(); window.navigate("settings")
    def fake_refill(client, worlds, difficulty, desired, wait, progress, cancelled):
        assert desired == 1
        progress("0 fresh questions ready. Checking discoveries…")
        BatchPipeline(game.db, ResearchProvider()).refill(size=1)
        return 1
    monkeypatch.setattr(QuestionStreamClient, "refill", fake_refill)
    window.download_pack()
    for _ in range(300):
        QTest.qWait(10)
        if not window.jobs:
            break
    assert not window.jobs and window.download_button.isEnabled()
    assert "1 fresh" in window.pack_status.text()
    assert game.profile(window.player_id)["total"] == 0
    window.close(); app.processEvents()


def test_preparation_can_start_partial_adventure_without_shortening_daily(game, monkeypatch):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(game)
    window.show()
    for _ in range(16):
        game.start(window.player_id, world="space", count=1)
    window.refresh()
    window.pending_launch = {"world": "space", "count": 5}
    window.navigate("preparing"); app.processEvents()
    assert window.play_ready.isVisible()
    assert "2 ready questions" in window.play_ready.text()
    QTest.mouseClick(window.play_ready, Qt.MouseButton.LeftButton)
    app.processEvents()
    assert window.current_page == "quiz" and window.session_data["target"] == 2
    window.pending_launch = {"mode": "daily"}
    window.navigate("preparing"); app.processEvents()
    assert window.play_ready.isHidden()
    window.close(); app.processEvents()
