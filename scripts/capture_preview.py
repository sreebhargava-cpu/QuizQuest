"""Render deterministic application previews without controlling the user's desktop."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase
from desktop.theme import STYLE
from desktop.window import MainWindow
from quizquest.database import Database
from quizquest.engine import GameEngine


def main():
    app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(STYLE)
    # Windows' offscreen platform does not enumerate system fonts automatically.
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf", "seguisym.ttf"):
        if (fonts / name).exists():
            QFontDatabase.addApplicationFont(str(fonts / name))
    destination = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs")
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        game = GameEngine(Database(Path(folder) / "preview.db", demo=False))
        game.set_setting("reduced_motion", True)
        window = MainWindow(game); window.resize(1380, 1120); window.show(); app.processEvents()
        window.grab().save(str(destination / "adventure-hub.png"))
        window.navigate("preparing"); app.processEvents(); window.grab().save(str(destination / "ai-preparation.png"))
        window.close(); app.processEvents()
    print(f"Captured previews in {destination}")


if __name__ == "__main__":
    main()
