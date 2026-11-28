import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox

from desktop.theme import STYLE
from desktop.window import MainWindow
from quizquest.database import Database, data_directory
from quizquest.engine import GameEngine


def app_icon():
    pixmap = QPixmap(128, 128); pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap); painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#7560d3")); painter.setPen(Qt.PenStyle.NoPen); painter.drawRoundedRect(0, 0, 128, 128, 32, 32)
    painter.setFont(QFont("Segoe UI", 65)); painter.setPen(QColor("#ffffff")); painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "✦"); painter.end()
    return QIcon(pixmap)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("QuizQuest"); app.setOrganizationName("QuizQuest")
    app.setStyle("Fusion"); app.setStyleSheet(STYLE); app.setWindowIcon(app_icon())
    logging.basicConfig(filename=data_directory() / "quizquest.log", level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    try:
        window = MainWindow(GameEngine(Database()))
    except Exception:
        logging.exception("Startup failed")
        QMessageBox.critical(None, "QuizQuest could not start", "The local data could not be opened. Check the QuizQuest log in your local application data folder.")
        return 1
    def error_handler(kind, error, traceback):
        logging.error("Unexpected application error", exc_info=(kind, error, traceback))
        QMessageBox.warning(window, "Something interrupted this discovery", "Your saved progress is safe. Return to the Adventure hub and try again.")
    sys.excepthook = error_handler
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
