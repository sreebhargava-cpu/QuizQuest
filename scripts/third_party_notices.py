"""Copy installed dependency notices into the portable distribution."""
from importlib.metadata import distribution
from pathlib import Path
import shutil

target = Path(__file__).resolve().parents[1] / "dist/QuizQuest/_internal/third-party-licenses"
target.mkdir(parents=True, exist_ok=True)
names = ["PySide6", "PySide6_Essentials", "shiboken6", "httpx", "httpcore", "anyio", "certifi", "idna", "h11"]
for name in names:
    dist = distribution(name)
    for file in dist.files or []:
        if any(part.lower() in ("licenses", "license", "license.txt", "license.md", "copying") for part in file.parts):
            source = Path(dist.locate_file(file))
            if source.is_file():
                dest = target / name / Path(*file.parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)
(target / "NOTICE.txt").write_text("QuizQuest bundles PySide6/Qt (LGPLv3/GPLv3/commercial), shiboken6, and HTTP client dependencies. Their available distribution notices are included here. See https://www.qt.io/licensing/ and https://doc.qt.io/qt-6/licenses-used-in-qt.html for Qt licensing and source information.\n", encoding="utf-8")
print("Collected third-party license files")
