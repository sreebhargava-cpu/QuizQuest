from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.theme import STYLE
from desktop.window import MainWindow
from tests.conftest import correct_answer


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
