"""Check a portable executable in an isolated, invisible Qt session."""
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path


def main():
    exe = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "smoke.db"
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QUIZQUEST_DB": str(path), "QUIZQUEST_DEMO": "0", "QUIZQUEST_STARTER": "1", "QUIZQUEST_LOGIN_REFILL": "0", "LOCALAPPDATA": folder}
        process = subprocess.Popen([str(exe)], env=env, cwd=folder, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            ready = False
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError(f"Packaged application exited early ({process.returncode})")
                if path.exists():
                    try:
                        with closing(sqlite3.connect(path)) as conn:
                            ready = conn.execute("SELECT COUNT(*) FROM questions WHERE status='approved'").fetchone()[0] == 200 and conn.execute("SELECT COUNT(*) FROM settings WHERE key='active_player'").fetchone()[0] == 1
                        if ready:
                            break
                    except sqlite3.Error:
                        pass
                time.sleep(.25)
            if not ready:
                raise RuntimeError("Packaged application did not initialize its data")
            time.sleep(2)
            if process.poll() is not None:
                raise RuntimeError("Packaged application failed after initialization")
            log = Path(folder) / "QuizQuest" / "quizquest.log"
            if log.exists() and log.read_text(encoding="utf-8").strip():
                raise RuntimeError("Packaged application logged a startup error")
            print("PASS: portable executable loaded 200 playable starter questions and an isolated profile; no startup errors.")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    main()
