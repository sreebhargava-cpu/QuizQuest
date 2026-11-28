import json
import os
import sqlite3
import uuid
from datetime import date
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
    QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from desktop.art import AdventureMap, WorldArt
from desktop.stream import AIRefiller, validate_backend_url
from quizquest.engine import GameEngine, PoolExhausted
from quizquest.worlds import ACHIEVEMENTS, DIFFICULTIES, WORLD_BY_ID


def label(text, name=None, wrap=False):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        item.setObjectName(name)
    item.setWordWrap(wrap)
    return item


def button(text, callback, kind=None):
    item = QPushButton(text)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    if kind:
        item.setObjectName(kind)
    item.clicked.connect(callback)
    return item


def card(soft=False, margin=22):
    frame = QFrame()
    frame.setObjectName("softCard" if soft else "card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(12)
    return frame, layout


def progress(value, maximum=100):
    item = QProgressBar()
    item.setRange(0, maximum)
    item.setValue(value)
    item.setTextVisible(False)
    return item


class AdventureDialog(QDialog):
    def __init__(self, world, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Plan your adventure")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self); layout.setContentsMargins(28, 26, 28, 26); layout.setSpacing(16)
        layout.addWidget(WorldArt(world.id))
        layout.addWidget(label(world.name, "section"))
        layout.addWidget(label(world.description, "subtitle", True))
        form = QFormLayout()
        self.difficulty = QComboBox(); self.difficulty.addItems(DIFFICULTIES.values())
        self.length = QComboBox(); self.length.addItems(["5 questions · a little discovery", "10 questions · a longer journey"])
        self.adaptive = QCheckBox("Adapt difficulty as I learn"); self.adaptive.setChecked(True)
        form.addRow("Starting difficulty", self.difficulty); form.addRow("Adventure length", self.length)
        layout.addLayout(form); layout.addWidget(self.adaptive)
        layout.addWidget(label("AI creates fresh questions in the background. Previously seen concepts stay out of your next adventure.", "muted", True))
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        launch = controls.addButton("Let's explore  →", QDialogButtonBox.ButtonRole.AcceptRole); launch.setObjectName("primary")
        controls.accepted.connect(self.accept); controls.rejected.connect(self.reject); layout.addWidget(controls)


class MainWindow(QMainWindow):
    def __init__(self, engine: GameEngine):
        super().__init__()
        self.engine = engine
        self.setWindowTitle("QuizQuest — Follow your curiosity")
        self.resize(1380, 930)
        self.setMinimumSize(1080, 740)
        self.session_data = None
        self.feedback = None
        self.jobs = []
        self.pending_launch = None
        self.pending_job = None
        self.login_message = "200 starter questions included. New questions prepare automatically each visit."
        self.ai_enabled = engine.setting("ai_enabled", not engine.db.demo)
        player = engine.setting("active_player")
        if not player:
            player = engine.create_player()["id"]
            engine.set_setting("active_player", player)
        self.player_id = player
        self.profile = engine.profile(player)
        shell = QWidget(); shell.setObjectName("shell"); self.setCentralWidget(shell)
        root = QHBoxLayout(shell); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        self.sidebar = QWidget(); self.sidebar.setObjectName("sidebar"); self.sidebar.setFixedWidth(218)
        side = QVBoxLayout(self.sidebar); side.setContentsMargins(20, 30, 20, 22); side.setSpacing(7)
        brand = label("✦  QuizQuest", "brand"); side.addWidget(brand)
        side.addWidget(label("A LITTLE MORE CURIOUS", "eyebrow")); side.addSpacing(38)
        self.nav = {}
        for key, text in [("home", "⌂    Adventure hub"), ("worlds", "◎    Explore worlds"), ("collection", "▤    My discoveries"), ("badges", "◇    Achievements"), ("profile", "◉    My progress")]:
            nav = button(text, lambda checked=False, k=key: self.navigate(k), "nav"); nav.setCheckable(True)
            side.addWidget(nav); self.nav[key] = nav
        side.addStretch()
        note, note_layout = card(True, 15)
        note_layout.addWidget(label("✧  Stay curious", "cardTitle"))
        note_layout.addWidget(label("Every question is the start of a new discovery.", "muted", True))
        side.addWidget(note); side.addSpacing(17)
        side.addWidget(button("⚙    Settings", lambda: self.navigate("settings"), "nav"))
        side.addWidget(label("QUIZQUEST  /  VOL. 01", "eyebrow")); root.addWidget(self.sidebar)
        right = QVBoxLayout(); right.setContentsMargins(0, 0, 0, 0); right.setSpacing(0); root.addLayout(right, 1)
        self.top = QWidget(); top_layout = QHBoxLayout(self.top); top_layout.setContentsMargins(32, 21, 36, 18)
        top_layout.addWidget(label("LET CURIOSITY LEAD THE WAY", "eyebrow")); top_layout.addStretch()
        self.streak_label = label(""); self.xp_label = label(""); self.avatar = button("", lambda: self.navigate("profile"))
        top_layout.addWidget(self.streak_label); top_layout.addSpacing(24); top_layout.addWidget(self.xp_label); top_layout.addSpacing(24); top_layout.addWidget(self.avatar)
        right.addWidget(self.top)
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True); self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right.addWidget(self.scroll, 1)
        self.shortcuts = []
        for i in range(4):
            shortcut = QShortcut(QKeySequence(str(i + 1)), self)
            shortcut.activated.connect(lambda k=i: self.submit(k) if self.current_page == "quiz" and not self.feedback else None)
            self.shortcuts.append(shortcut)
        enter = QShortcut(QKeySequence("Return"), self); enter.activated.connect(self.enter_key); self.shortcuts.append(enter)
        self.navigate("home")
        self.refill_timer = QTimer(self)
        self.refill_timer.timeout.connect(self.prefetch)
        self.refill_timer.start(30000)
        QTimer.singleShot(0, self.login_refresh)

    def enter_key(self):
        if self.current_page == "quiz" and self.feedback:
            self.next_question()

    def refresh(self):
        self.profile = self.engine.profile(self.player_id)
        p = self.profile
        self.streak_label.setText(f"ϟ  {p['day_streak']} day streak")
        self.xp_label.setText(f"✦  {p['xp']:,} XP")
        self.avatar.setText(f"{p['name'][:1].upper()}   Level {p['level']}")

    def new_page(self):
        page = QWidget(); page.setObjectName("page")
        layout = QVBoxLayout(page); layout.setContentsMargins(32, 10, 34, 32); layout.setSpacing(22)
        old = self.scroll.takeWidget()
        if old:
            old.deleteLater()
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(0)
        self.page_layout = layout
        return layout

    def navigate(self, page):
        if getattr(self, "current_page", None) == "preparing" and page != "preparing":
            self.cancel_waiting()
        self.current_page = page
        self.refresh()
        for key, item in self.nav.items():
            item.setChecked(key == page)
        layout = self.new_page()
        getattr(self, f"show_{page}")(layout)

    def heading(self, layout, title, subtitle):
        box = QVBoxLayout(); box.setSpacing(5)
        box.addWidget(label(title, "title", True)); box.addWidget(label(subtitle, "subtitle", True)); layout.addLayout(box)

    def show_home(self, layout):
        self.heading(layout, f"Your next discovery awaits, {self.profile['name']}.", "AI keeps your world growing. Fresh knowledge, without recycling yesterday's questions.")
        self.login_status = label(self.login_message, "muted", True)
        layout.addWidget(self.login_status)
        stats = QHBoxLayout(); stats.setSpacing(16)
        for title, value, detail in [("EXPLORER LEVEL", f"{self.profile['level']:02}", f"{150 - self.profile['level_xp']} XP to your next level"), ("KNOWLEDGE COLLECTED", f"{self.profile['discoveries']:02}", "Little facts. Big possibilities."), ("ADVENTURES FINISHED", f"{self.profile['quests']:02}", "Every journey counts.")]:
            frame, inside = card(margin=17); inside.setSpacing(4)
            inside.addWidget(label(title, "eyebrow")); row = QHBoxLayout(); row.addWidget(label(value, "number")); row.addStretch(); row.addWidget(label(detail, "muted", True)); inside.addLayout(row)
            if title == "EXPLORER LEVEL":
                inside.addWidget(progress(self.profile['level_xp'], 150))
            stats.addWidget(frame, 1)
        layout.addLayout(stats)
        hero = QHBoxLayout(); hero.setSpacing(19)
        map_widget = AdventureMap(True, not self.engine.setting("reduced_motion", False)); map_widget.activated.connect(self.plan)
        hero.addWidget(map_widget, 3)
        daily, inside = card(True, 23); daily.setMinimumWidth(245); daily.setMaximumWidth(300)
        inside.addWidget(label("☀    THE DAILY QUEST", "eyebrow"))
        inside.addWidget(label("Five questions.\nOne fresh start.", "section"))
        inside.addWidget(label("Take a little detour through the worlds of knowledge.", "subtitle", True))
        inside.addStretch(); inside.addWidget(label("5 QUESTIONS     +50 BONUS XP", "eyebrow"))
        daily_button = button("Completed today  ✓" if self.profile["daily_done"] else "Take the daily quest  →", lambda: self.launch(mode="daily"), "primary")
        daily_button.setEnabled(not self.profile["daily_done"]); inside.addWidget(daily_button)
        inside.addWidget(label("A new quest each day · saved automatically", "muted", True)); hero.addWidget(daily, 1)
        layout.addLayout(hero)
        row = QHBoxLayout(); row.addWidget(label("Where will curiosity take you?", "section")); row.addStretch(); row.addWidget(button("All worlds  →", lambda: self.navigate("worlds"), "link")); layout.addLayout(row)
        self.world_grid(layout, list(self.profile["worlds"])[:3])
        extras = QHBoxLayout()
        extras.addWidget(button("✧  Surprise me", lambda: self.launch(mode="surprise")))
        extras.addWidget(button("↻  Review && rediscover", lambda: self.launch(mode="review")))
        extras.addStretch()
        active = next((s for s in self.engine.recent(self.player_id) if not s["done"]), None)
        if active:
            extras.addWidget(button("Continue adventure  →", lambda: self.resume(active["id"]), "primary"))
        layout.addLayout(extras); layout.addStretch()

    def world_grid(self, layout, worlds):
        grid = QGridLayout(); grid.setSpacing(17)
        for i, world in enumerate(worlds):
            frame, inside = card(margin=13)
            inside.addWidget(WorldArt(world["id"]))
            inside.addWidget(label(world["subtitle"], "eyebrow"))
            inside.addWidget(label(world["name"], "cardTitle"))
            description = label(world["description"], "subtitle", True); description.setMinimumHeight(39); inside.addWidget(description)
            inside.addWidget(label((f"{world['remaining']} ready · AI keeps exploring" if self.ai_enabled else f"{world['remaining']} demo discoveries") if world["unlocked"] else f"Unlocks at level {world['level']}", "muted"))
            action = button("Explore world  →" if world["unlocked"] else "◇  Level 2 to unlock", lambda checked=False, w=world["id"]: self.plan(w))
            action.setAccessibleName(f"Explore {world['name']}"); action.setEnabled(world["unlocked"]); inside.addWidget(action)
            grid.addWidget(frame, i // 3, i % 3)
            grid.setColumnStretch(i % 3, 1)
        layout.addLayout(grid)

    def show_worlds(self, layout):
        self.heading(layout, "Six worlds. Endless curiosity.", "Choose your next destination. Every adventure explores concepts you haven't seen before.")
        self.world_grid(layout, self.profile["worlds"])
        banner, inside = card(True)
        row = QHBoxLayout(); row.addWidget(label("◇  The boss challenge", "section")); row.addStretch()
        action = button("Take the challenge  →" if self.profile["level"] >= 3 else "Unlocks at level 3", lambda: self.launch(mode="boss"), "primary"); action.setEnabled(self.profile["level"] >= 3); row.addWidget(action)
        inside.addLayout(row); inside.addWidget(label("Ten questions. Every unlocked world. A real test of your discoveries.", "subtitle", True)); layout.addWidget(banner); layout.addStretch()

    def plan(self, world_id):
        world = WORLD_BY_ID[world_id]
        dialog = AdventureDialog(world, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.launch(world=world_id, difficulty=dialog.difficulty.currentIndex() + 1, adaptive=dialog.adaptive.isChecked(), count=5 if dialog.length.currentIndex() == 0 else 10)

    def launch(self, **kwargs):
        mode = kwargs.get("mode", "adventure")
        if self.ai_enabled and mode != "review":
            if mode == "daily":
                with self.engine.db.connect() as conn:
                    existing = conn.execute("SELECT id FROM sessions WHERE player_id=? AND mode='daily' AND day=?", (self.player_id, date.today().isoformat())).fetchone()
                if existing:
                    self.resume(existing[0]); return
            worlds = [kwargs["world"]] if kwargs.get("world") else [w["id"] for w in self.profile["worlds"] if w["unlocked"]]
            desired = 10 if mode == "boss" else 5 if mode == "daily" else kwargs.get("count", 5)
            with self.engine.db.connect() as conn:
                available = sum(q["world"] in worlds for q in self.engine._eligible(conn, self.player_id))
            if available < desired:
                self.cancel_waiting()
                self.pending_launch = kwargs
                self.navigate("preparing")
                self.begin_refill(worlds, kwargs.get("difficulty", 1), desired, True)
                return
        self.start_cached(kwargs)
        self.prefetch()

    def start_cached(self, kwargs):
        try:
            self.session_data = self.engine.start(self.player_id, **kwargs)
            self.feedback = self.session_data["feedback"]
            self.navigate("results" if self.session_data["done"] else "quiz")
        except PoolExhausted as exc:
            QMessageBox.information(self, "A whole world of discoveries", str(exc))
        except (ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Could not start this adventure", str(exc))

    def show_preparing(self, layout):
        self.heading(layout, "A new adventure is taking shape.", "Fresh questions are researched and checked before they enter your world.")
        frame, inside = card(True, 35)
        inside.addWidget(label("✦   AI KNOWLEDGE EXPLORER", "eyebrow"))
        inside.addWidget(label("Finding something you haven't seen before…", "section", True))
        self.preparing_status = label("Connecting to your AI backend…", "subtitle", True)
        inside.addWidget(self.preparing_status)
        self.play_ready = button("Start with ready questions", self.start_ready, "primary")
        inside.addWidget(self.play_ready)
        self.update_ready_button()
        inside.addWidget(label("Your question history is remembered across adventures. We won't fill this journey with old questions.", "muted", True))
        self.retry_refill = button("Try again", self.retry_generation, "primary"); self.retry_refill.hide(); inside.addWidget(self.retry_refill)
        inside.addWidget(button("AI connection settings", lambda: self.navigate("settings"), "link"))
        inside.addWidget(button("Back to worlds", lambda: self.navigate("worlds")))
        layout.addWidget(frame); layout.addStretch()

    def cancel_waiting(self):
        self.pending_launch = None
        if self.pending_job and self.pending_job in self.jobs:
            self.pending_job.requestInterruption()
        self.pending_job = None

    def ready_count(self, worlds):
        with self.engine.db.connect() as conn:
            return sum(q["world"] in worlds for q in self.engine._eligible(conn, self.player_id))

    def update_ready_button(self):
        kwargs = self.pending_launch
        if kwargs is None or kwargs.get("mode", "adventure") not in ("adventure", "surprise"):
            self.play_ready.hide(); return
        worlds = [kwargs["world"]] if kwargs.get("world") else [w["id"] for w in self.profile["worlds"] if w["unlocked"]]
        count = min(kwargs.get("count", 5), self.ready_count(worlds))
        self.play_ready.setText(f"Start with {count} ready question{'s' if count != 1 else ''}  →")
        self.play_ready.setVisible(count > 0)

    def start_ready(self):
        if self.pending_launch is None:
            return
        kwargs = dict(self.pending_launch)
        if kwargs.get("mode", "adventure") not in ("adventure", "surprise"):
            return
        worlds = [kwargs["world"]] if kwargs.get("world") else [w["id"] for w in self.profile["worlds"] if w["unlocked"]]
        count = min(kwargs.get("count", 5), self.ready_count(worlds))
        if not count:
            return
        kwargs["count"] = count
        self.cancel_waiting()
        self.start_cached(kwargs)

    def retry_generation(self):
        kwargs = self.pending_launch
        if kwargs is not None:
            self.launch(**kwargs)

    def begin_refill(self, worlds, difficulty=1, desired=5, wait=False):
        url = self.engine.setting("backend_url", "http://127.0.0.1:8000")
        job = AIRefiller(self.engine, self.player_id, url, worlds, difficulty, desired, wait)
        self.jobs.append(job)
        if wait:
            self.pending_job = job
        job.status.connect(lambda message: self.refill_status(job, message))
        job.loaded.connect(lambda count: self.refill_loaded(job, count))
        job.failed.connect(lambda message: self.refill_failed(job, message))
        job.finished.connect(lambda: self.jobs.remove(job)); job.finished.connect(job.deleteLater)
        job.start()

    def login_refresh(self):
        if not self.ai_enabled or os.getenv("QUIZQUEST_LOGIN_REFILL", "1") != "1":
            return
        for old_job in self.jobs:
            if old_job.login_session:
                old_job.requestInterruption()
        self.login_message = "Preparing 12 fresh questions for this visit. Start playing your ready questions now."
        if self.current_page == "home":
            self.login_status.setText(self.login_message)
        job = AIRefiller(self.engine, self.player_id, self.engine.setting("backend_url", "http://127.0.0.1:8000"), [], 1, 12, False, login_session=str(uuid.uuid4()))
        self.jobs.append(job)
        job.status.connect(lambda message: self.login_update(job, message))
        job.loaded.connect(lambda count: self.login_update(job, f"{count} fresh questions added for this visit. Ready to explore!"))
        job.failed.connect(lambda message: self.login_update(job, "Fresh-question preparation paused. Your ready questions are still playable. " + message))
        job.finished.connect(lambda: self.jobs.remove(job)); job.finished.connect(job.deleteLater)
        job.start()

    def login_update(self, job, message):
        if job.player_id == self.player_id and not job.isInterruptionRequested():
            self.login_message = message
            if self.current_page == "home":
                self.login_status.setText(message)

    def refill_status(self, job, message):
        if job.player_id != self.player_id:
            return
        if job is self.pending_job and self.current_page == "preparing":
            self.preparing_status.setText(message)
            self.update_ready_button()
        elif job is self.pending_job and self.current_page == "settings":
            self.pack_status.setText(message)

    def refill_loaded(self, job, count):
        if job.player_id != self.player_id:
            return
        if job is self.pending_job and self.current_page == "preparing" and self.pending_launch is not None:
            kwargs = self.pending_launch
            self.pending_job = None; self.pending_launch = None
            self.start_cached(kwargs)
        elif self.current_page == "settings":
            ready = self.ready_count(job.worlds)
            self.pack_finished(f"AI connected. {ready} fresh questions ready. Explore a world to play; more questions prepare in the background.")

    def refill_failed(self, job, message):
        if job.player_id != self.player_id:
            return
        if job is self.pending_job and self.current_page == "preparing":
            self.preparing_status.setText(message); self.retry_refill.show()
            self.update_ready_button()
        elif self.current_page == "settings":
            self.pack_finished(message)

    def prefetch(self):
        if not self.ai_enabled or self.jobs or self.current_page != "quiz" or not self.session_data or self.session_data["mode"] == "review":
            return
        s = self.session_data
        worlds = [s["world"]] if s["world"] else [w["id"] for w in self.profile["worlds"] if w["unlocked"]]
        with self.engine.db.connect() as conn:
            remaining = sum(q["world"] in worlds for q in self.engine._eligible(conn, self.player_id))
        if remaining < 12:
            self.begin_refill(worlds, s["difficulty"], 5, False)

    def resume(self, sid):
        self.session_data = self.engine.session(self.player_id, sid)
        self.feedback = self.session_data["feedback"]
        self.navigate("results" if self.session_data["done"] else "quiz")

    def show_quiz(self, layout):
        s = self.session_data
        q = s["question"]
        top = QHBoxLayout(); top.addWidget(button("←  Adventure hub", lambda: self.navigate("home"), "link")); top.addStretch()
        top.addWidget(label("REVIEW MODE · deliberate practice" if s["mode"] == "review" else "PROGRESS SAVED AUTOMATICALLY", "eyebrow")); layout.addLayout(top)
        frame, inside = card(margin=32)
        row = QHBoxLayout(); row.addWidget(label(f"{WORLD_BY_ID[q['world']].icon}  {WORLD_BY_ID[q['world']].name}", "cardTitle")); row.addStretch()
        row.addWidget(label(f"QUESTION {min(s['answered'] + (0 if self.feedback else 1), s['target']):02} / {s['target']:02}", "eyebrow")); inside.addLayout(row)
        self.quiz_progress = progress(s["answered"], s["target"])
        inside.addWidget(self.quiz_progress)
        inside.addSpacing(14)
        inside.addWidget(label(f"{DIFFICULTIES[q['difficulty']].upper()}  ·  {q['topic'].upper()}", "eyebrow"))
        inside.addWidget(label(q["prompt"], "question", True)); inside.addSpacing(13)
        self.answer_buttons = []
        for i, text in enumerate(q["options"]):
            action = button(f"{chr(65 + i)}     {text}", lambda checked=False, k=i: self.submit(k), "answer")
            action.setAccessibleName(f"Answer {i + 1}: {text}")
            inside.addWidget(action); self.answer_buttons.append(action)
        inside.addWidget(label("Use keys 1–4 to answer · Enter to continue after feedback", "muted")); layout.addWidget(frame)
        self.feedback_frame, self.feedback_layout = card(True, 23)
        layout.addWidget(self.feedback_frame)
        self.feedback_frame.setVisible(bool(self.feedback))
        if self.feedback:
            self.render_feedback()
        layout.addStretch()

    def submit(self, choice):
        if self.current_page != "quiz" or self.feedback:
            return
        s = self.session_data
        try:
            self.feedback = self.engine.answer(self.player_id, s["id"], s["question"]["id"], choice)
            self.quiz_progress.setValue(s["answered"] + 1)
            if self.engine.setting("sound", False):
                QApplication.beep()
            self.refresh()
            self.render_feedback()
            self.prefetch()
        except (ValueError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Could not save this answer", str(exc))

    def render_feedback(self):
        f = self.feedback
        for i, action in enumerate(self.answer_buttons):
            action.setEnabled(False)
            action.setObjectName("correct" if i == f["answer"] else "incorrect" if i == f["choice"] else "choiceDim")
            action.style().unpolish(action); action.style().polish(action)
        while self.feedback_layout.count():
            item = self.feedback_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        row = QHBoxLayout(); row.addWidget(label("✦  Beautifully discovered!" if f["correct"] else "A new discovery to take with you.", "cardTitle")); row.addStretch(); row.addWidget(label(f"+{f['xp']} XP", "cardTitle")); self.feedback_layout.addLayout(row)
        self.feedback_layout.addWidget(label(f["explanation"], None, True))
        if f["fact"] != f["explanation"]:
            self.feedback_layout.addWidget(label("Did you know? " + f["fact"], "subtitle", True))
        source = button(f"↗  {f['source_title']} · checked {f['checked_on']}", lambda: QDesktopServices.openUrl(QUrl(f["source_url"])), "link")
        source.setStyleSheet("text-align: left; font-size: 12px;"); self.feedback_layout.addWidget(source)
        if f["new_badges"]:
            names = {b[0]: b[1] for b in ACHIEVEMENTS}
            self.feedback_layout.addWidget(label("NEW ACHIEVEMENT  ·  " + " · ".join(names[b] for b in f["new_badges"]), "eyebrow", True))
        last = self.session_data["answered"] + (0 if self.session_data.get("feedback") else 1) >= self.session_data["target"]
        self.feedback_layout.addWidget(button("See your discoveries  →" if last else "Next discovery  →", self.next_question, "primary"))
        self.feedback_frame.show()
        self.scroll.ensureWidgetVisible(self.feedback_frame)

    def next_question(self):
        if not self.feedback:
            return
        self.session_data = self.engine.next(self.player_id, self.session_data["id"])
        self.feedback = self.session_data["feedback"]
        self.navigate("results" if self.session_data["done"] else "quiz")

    def show_results(self, layout):
        s = self.session_data
        frame, inside = card(margin=40)
        inside.addWidget(label("✦    ADVENTURE COMPLETE", "eyebrow"))
        inside.addWidget(label("Look how far your curiosity took you.", "title", True))
        inside.addWidget(label("Every answer added something to your world.", "subtitle")); inside.addSpacing(20)
        row = QHBoxLayout()
        for value, title in [(f"{s['correct']} / {s['answered']}", "CORRECT ANSWERS"), (f"+{s['xp']}", "XP EARNED"), (str(self.profile["level"]), "EXPLORER LEVEL")]:
            stat, box = card(True); box.addWidget(label(value, "number")); box.addWidget(label(title, "eyebrow")); row.addWidget(stat)
        inside.addLayout(row); inside.addSpacing(12)
        inside.addWidget(label("Your next level is getting closer.", "cardTitle")); inside.addWidget(progress(self.profile["level_xp"], 150)); inside.addWidget(label(f"{self.profile['level_xp']} / 150 XP to level {self.profile['level'] + 1}", "muted"))
        if s["mode"] == "daily":
            inside.addWidget(label("☀  Your +50 XP daily quest bonus is included above.", "subtitle"))
        row = QHBoxLayout(); row.addWidget(button("Explore another world  →", lambda: self.navigate("worlds"), "primary")); row.addWidget(button("See my discoveries", lambda: self.navigate("collection"))); row.addStretch(); inside.addLayout(row)
        layout.addWidget(frame)
        candidates = sorted([w for w in self.profile["worlds"] if w["unlocked"] and w["remaining"]], key=lambda w: w["seen"])
        if candidates:
            next_world = candidates[0]
            layout.addWidget(label("A little nudge for your next adventure", "section"))
            suggestion, box = card(True); box.addWidget(label(f"{next_world['icon']}  {next_world['name']}", "cardTitle")); box.addWidget(label("A less explored corner of your knowledge map.", "subtitle")); box.addWidget(button("Follow this curiosity  →", lambda: self.plan(next_world["id"]), "link")); layout.addWidget(suggestion)
        layout.addStretch()

    def show_collection(self, layout):
        self.heading(layout, "Your cabinet of curiosities.", "Little things you've learned, kept here for your next spark of inspiration.")
        row = QHBoxLayout()
        search = QLineEdit(); search.setPlaceholderText("Search discoveries…"); row.addWidget(search, 1)
        world_filter = QComboBox(); world_filter.addItem("Every world", None)
        for world in WORLD_BY_ID.values():
            world_filter.addItem(world.name, world.id)
        row.addWidget(world_filter)
        row.addWidget(button("↻  Review missed questions", lambda: self.launch(mode="review"), "primary")); layout.addLayout(row)
        questions = self.engine.collection(self.player_id)
        if not questions:
            self.empty(layout, "Your first discovery is waiting.", "Explore a world and answer a question to start your collection.")
            return
        holder = QWidget(); content = QVBoxLayout(holder); content.setContentsMargins(0, 0, 0, 0); content.setSpacing(13)
        items = []
        for q in questions:
            frame, inside = card(margin=21)
            inside.addWidget(label(f"{WORLD_BY_ID[q['world']].name.upper()}  /  {q['topic'].upper()}", "eyebrow"))
            inside.addWidget(label(q["prompt"], "cardTitle", True)); inside.addWidget(label(q["explanation"], "subtitle", True))
            inside.addWidget(button("↗  " + q["source_title"], lambda checked=False, url=q["source_url"]: QDesktopServices.openUrl(QUrl(url)), "link"))
            content.addWidget(frame); items.append((frame, q))
        def filter_items():
            text = search.text().casefold()
            for frame, q in items:
                frame.setVisible((not world_filter.currentData() or q["world"] == world_filter.currentData()) and text in (q["prompt"] + q["explanation"]).casefold())
        search.textChanged.connect(filter_items); world_filter.currentIndexChanged.connect(filter_items)
        layout.addWidget(holder); layout.addStretch()

    def empty(self, layout, title, description):
        frame, inside = card(True, 35); inside.addWidget(label("✧", "number")); inside.addWidget(label(title, "section")); inside.addWidget(label(description, "subtitle", True)); inside.addWidget(button("Find an adventure  →", lambda: self.navigate("worlds"), "primary")); layout.addWidget(frame); layout.addStretch()

    def show_badges(self, layout):
        self.heading(layout, "Small milestones. Big feelings.", "A collection of moments that celebrate showing up and staying curious.")
        earned = {b["badge"] for b in self.profile["badges"]}
        grid = QGridLayout(); grid.setSpacing(17)
        for i, (key, title, description, icon) in enumerate(ACHIEVEMENTS):
            frame, inside = card(key in earned)
            inside.addWidget(label(icon, "number")); inside.addWidget(label(title, "cardTitle")); inside.addWidget(label(description, "subtitle", True)); inside.addWidget(label("EARNED  ✓" if key in earned else "YET TO DISCOVER", "eyebrow")); grid.addWidget(frame, i // 3, i % 3); grid.setColumnStretch(i % 3, 1)
        layout.addLayout(grid); layout.addStretch()

    def show_profile(self, layout):
        self.heading(layout, f"The story of {self.profile['name']}.", "A growing map of everything you've discovered.")
        row = QHBoxLayout()
        for title, value in [("TOTAL EXPERIENCE", str(self.profile["xp"])), ("ANSWER ACCURACY", f"{self.profile['accuracy']}%"), ("BEST ANSWER STREAK", str(self.profile["best_streak"]))]:
            frame, inside = card(); inside.addWidget(label(title, "eyebrow")); inside.addWidget(label(value, "number")); row.addWidget(frame)
        layout.addLayout(row)
        layout.addWidget(label("Your world passport", "section"))
        grid = QGridLayout(); grid.setSpacing(15)
        for i, world in enumerate(self.profile["worlds"]):
            frame, inside = card(); inside.addWidget(label(f"{world['icon']}  {world['name']}", "cardTitle")); inside.addWidget(label(f"{world['seen']} concepts explored · {world['remaining']} waiting", "subtitle")); inside.addWidget(progress(world["seen"], max(1, world["seen"] + world["remaining"]))); grid.addWidget(frame, i // 2, i % 2)
        layout.addLayout(grid)
        layout.addWidget(label("Your recent adventures", "section"))
        recent = self.engine.recent(self.player_id)
        for s in recent[:6]:
            frame, inside = card(margin=16); row = QHBoxLayout()
            name = WORLD_BY_ID[s["world"]].name if s["world"] else s["mode"].title() + " quest"
            row.addWidget(label(name, "cardTitle")); row.addStretch(); row.addWidget(label(f"{s['correct']}/{s['answered']} correct  ·  +{s['xp']} XP", "subtitle"))
            if not s["done"]:
                row.addWidget(button("Continue →", lambda checked=False, sid=s["id"]: self.resume(sid), "link"))
            else:
                row.addWidget(label("COMPLETE", "eyebrow"))
            inside.addLayout(row); layout.addWidget(frame)
        if not recent:
            layout.addWidget(label("Your first adventure will appear here.", "subtitle"))
        layout.addStretch()

    def show_settings(self, layout):
        self.heading(layout, "Make room for your kind of curious.", "Your preferences, your explorers, your pace.")
        frame, inside = card(); inside.addWidget(label("Explorer profile", "section"))
        form = QFormLayout()
        self.nickname = QLineEdit(self.profile["name"]); self.nickname.setMaxLength(24); form.addRow("Nickname", self.nickname)
        inside.addLayout(form); inside.addWidget(button("Save nickname", self.save_nickname, "primary"))
        inside.addWidget(label("Use a nickname. QuizQuest doesn't need your real name or email.", "muted", True))
        picker = QComboBox()
        with self.engine.db.connect() as conn:
            players = conn.execute("SELECT id,name FROM players ORDER BY created_at,rowid").fetchall()
        for player in players:
            picker.addItem(player["name"], player["id"])
        picker.setCurrentIndex(picker.findData(self.player_id))
        row = QHBoxLayout(); row.addWidget(picker); row.addWidget(button("Switch explorer", lambda: self.switch_player(picker.currentData()))); row.addWidget(button("+ New explorer", self.new_explorer)); inside.addLayout(row); layout.addWidget(frame)
        frame, inside = card(); inside.addWidget(label("A comfortable adventure", "section"))
        sound = QCheckBox("Play an answer sound"); sound.setChecked(self.engine.setting("sound", False)); sound.toggled.connect(lambda value: self.engine.set_setting("sound", value)); inside.addWidget(sound)
        motion = QCheckBox("Reduce motion"); motion.setChecked(self.engine.setting("reduced_motion", False)); motion.toggled.connect(lambda value: self.engine.set_setting("reduced_motion", value)); inside.addWidget(motion); layout.addWidget(frame)
        frame, inside = card(); inside.addWidget(label("Your question engine", "section")); inside.addWidget(label("200 starter questions are included. Each visit prepares 12 new questions in the background. Use free local Ollama, or configure hybrid mode on the backend for cloud generation with local fallback. Cloud API usage may have charges.", "subtitle", True))
        self.backend_url = QLineEdit(self.engine.setting("backend_url", "http://127.0.0.1:8000")); self.backend_url.setPlaceholderText("https://your-quizquest-backend.example"); inside.addWidget(self.backend_url)
        self.download_button = button("Connect AI && prepare questions", self.download_pack, "primary"); inside.addWidget(self.download_button)
        self.pack_status = label("Run scripts/start_free.ps1 to set up and launch free local AI. Only connect to a backend you trust.", "muted", True); inside.addWidget(self.pack_status); layout.addWidget(frame)
        frame, inside = card(); inside.addWidget(label("Your progress belongs to you", "section")); inside.addWidget(label("Scores and your nickname stay on this computer. The AI backend remembers an anonymous explorer token, learning age, and seen question IDs to keep refills fresh. No real name or email is needed.", "subtitle", True)); inside.addWidget(button("Export my progress…", self.export_progress)); layout.addWidget(frame); layout.addStretch()

    def save_nickname(self):
        try:
            self.engine.rename(self.player_id, self.nickname.text()); self.navigate("settings")
        except ValueError as exc:
            QMessageBox.information(self, "Choose a nickname", str(exc))

    def switch_player(self, player_id):
        if player_id == self.player_id:
            return
        self.player_id = player_id; self.engine.set_setting("active_player", player_id); self.session_data = self.feedback = None; self.navigate("home")
        self.login_refresh()

    def new_explorer(self):
        dialog = QDialog(self); dialog.setWindowTitle("A new explorer"); dialog.setMinimumWidth(400)
        box = QVBoxLayout(dialog); box.setContentsMargins(26, 26, 26, 26); box.setSpacing(15)
        box.addWidget(label("Who is joining the adventure?", "section")); form = QFormLayout()
        name = QLineEdit(); name.setMaxLength(24); name.setPlaceholderText("A nickname is perfect")
        age = QSpinBox(); age.setRange(6, 15); age.setValue(10)
        form.addRow("Nickname", name); form.addRow("Learning age", age); box.addLayout(form)
        box.addWidget(label("Learning age helps match questions. No birthday is needed.", "muted", True))
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel); controls.accepted.connect(dialog.accept); controls.rejected.connect(dialog.reject); box.addWidget(controls)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                player = self.engine.create_player(name.text(), age.value()); self.switch_player(player["id"])
            except ValueError as exc:
                QMessageBox.information(self, "Choose a nickname", str(exc))

    def download_pack(self):
        url = self.backend_url.text().strip().rstrip("/")
        try:
            validate_backend_url(url)
        except ValueError as exc:
            self.pack_status.setText(str(exc)); return
        self.engine.set_setting("backend_url", url)
        self.ai_enabled = True; self.engine.set_setting("ai_enabled", True)
        self.download_button.setEnabled(False); self.pack_status.setText("Connecting and preparing your first question. Local generation can take several minutes…")
        self.begin_refill(["space"], desired=1, wait=True)

    def pack_finished(self, message):
        if self.current_page == "settings":
            self.download_button.setEnabled(True); self.pack_status.setText(message)

    def export_progress(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export your discoveries", "QuizQuest-progress.json", "JSON files (*.json)")
        if path:
            try:
                with open(path, "w", encoding="utf-8") as output:
                    json.dump({"exported_on": date.today().isoformat(), "profile": self.engine.profile(self.player_id), "discoveries": self.engine.collection(self.player_id), "adventures": self.engine.recent(self.player_id)}, output, ensure_ascii=False, indent=2)
                QMessageBox.information(self, "Progress exported", "Your discoveries have been saved.")
            except OSError:
                QMessageBox.warning(self, "Could not save the export", "Choose a folder where you have permission to save files.")

    def closeEvent(self, event):
        if any(job.isRunning() for job in self.jobs):
            for job in self.jobs:
                job.requestInterruption()
            QMessageBox.information(self, "Closing your AI connection", "The connection is stopping. Please close QuizQuest again in a moment. Your progress is saved.")
            event.ignore()
        else:
            event.accept()
