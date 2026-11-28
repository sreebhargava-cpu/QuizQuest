import hashlib
import json
import random
import secrets
import uuid
from dataclasses import asdict
from datetime import date, timedelta

from quizquest.database import Database
from quizquest.worlds import ACHIEVEMENTS, WORLD_BY_ID


class PoolExhausted(ValueError):
    pass


class GameEngine:
    def __init__(self, db: Database):
        self.db = db

    def create_player(self, name="Explorer", age=10):
        name = name.strip()
        if not 1 <= len(name) <= 24 or not 6 <= age <= 15:
            raise ValueError("Choose a nickname of 1–24 characters and an age from 6–15")
        player_id, token = str(uuid.uuid4()), secrets.token_urlsafe(32)
        with self.db.connect(write=True) as conn:
            conn.execute("INSERT INTO players(id,name,age,token_hash) VALUES(?,?,?,?)", (player_id, name, age, self.token_hash(token)))
        return {"id": player_id, "token": token}

    @staticmethod
    def token_hash(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def authenticate(self, token):
        with self.db.connect() as conn:
            row = conn.execute("SELECT id FROM players WHERE token_hash=?", (self.token_hash(token),)).fetchone()
            return row[0] if row else None

    def rename(self, player_id, name):
        name = name.strip()
        if not 1 <= len(name) <= 24:
            raise ValueError("Nickname must contain 1–24 characters")
        with self.db.connect(write=True) as conn:
            conn.execute("UPDATE players SET name=? WHERE id=?", (name, player_id))

    def _player(self, conn, player_id):
        row = conn.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
        if not row:
            raise ValueError("Explorer not found")
        return row

    def profile(self, player_id):
        with self.db.connect() as conn:
            p = dict(self._player(conn, player_id))
            p.pop("token_hash")
            p["level"] = 1 + p["xp"] // 150
            p["level_xp"] = p["xp"] % 150
            p["next_level_xp"] = 150
            counts = conn.execute("SELECT COUNT(*) total, COALESCE(SUM(correct),0) correct FROM attempts WHERE player_id=?", (player_id,)).fetchone()
            p.update(dict(counts))
            p["accuracy"] = round(p["correct"] / p["total"] * 100) if p["total"] else 0
            p["discoveries"] = conn.execute("SELECT COUNT(DISTINCT question_id) FROM attempts WHERE player_id=?", (player_id,)).fetchone()[0]
            p["quests"] = conn.execute("SELECT COUNT(*) FROM sessions WHERE player_id=? AND done=1", (player_id,)).fetchone()[0]
            p["badges"] = [dict(r) for r in conn.execute("SELECT badge,earned_at FROM achievements WHERE player_id=? ORDER BY earned_at", (player_id,))]
            p["daily_done"] = bool(conn.execute("SELECT 1 FROM sessions WHERE player_id=? AND mode='daily' AND day=? AND done=1", (player_id, date.today().isoformat())).fetchone())
            days = {r[0] for r in conn.execute("SELECT DISTINCT day FROM sessions WHERE player_id=? AND done=1", (player_id,)) if r[0]}
            # Normal sessions use local creation date for a local desktop day streak.
            days.update(r[0] for r in conn.execute("SELECT DISTINCT date(created_at,'localtime') FROM sessions WHERE player_id=? AND done=1", (player_id,)))
            cursor = date.today() if date.today().isoformat() in days else date.today() - timedelta(days=1)
            p["day_streak"] = 0
            while cursor.isoformat() in days:
                p["day_streak"] += 1
                cursor -= timedelta(days=1)
            p["worlds"] = []
            for world in WORLD_BY_ID.values():
                played = conn.execute("SELECT COUNT(*) FROM exposures e JOIN questions q ON q.id=e.question_id WHERE e.player_id=? AND q.world=?", (player_id, world.id)).fetchone()[0]
                available = self._eligible(conn, player_id, world.id, False)
                p["worlds"].append({**asdict(world), "seen": played, "remaining": len(available), "unlocked": p["level"] >= world.level})
            return p

    def _eligible(self, conn, player_id, world=None, review=False):
        p = self._player(conn, player_id)
        params = [player_id]
        if review:
            sql = """SELECT q.* FROM questions q WHERE q.status='approved'
                AND EXISTS(SELECT 1 FROM attempts a WHERE a.question_id=q.id AND a.player_id=? AND a.correct=0)
                AND NOT EXISTS(SELECT 1 FROM attempts a JOIN sessions s ON s.id=a.session_id
                  WHERE a.question_id=q.id AND a.player_id=? AND a.correct=1 AND s.mode='review')"""
            params.append(player_id)
        else:
            sql = """SELECT q.* FROM questions q WHERE q.status='approved'
                AND NOT EXISTS(SELECT 1 FROM exposures e WHERE e.player_id=?
                  AND (e.question_id=q.id OR e.concept_id=q.concept_id))"""
        if world:
            sql += " AND q.world=?"
            params.append(world)
        rows = []
        for row in conn.execute(sql, params):
            q = json.loads(row["payload"])
            if q["age_min"] <= p["age"] <= q["age_max"] and (world or 1 + p["xp"] // 150 >= WORLD_BY_ID[row["world"]].level):
                rows.append(row)
        return rows

    def start(self, player_id, world=None, difficulty=1, adaptive=True, mode="adventure", count=5):
        if mode not in ("adventure", "daily", "surprise", "boss", "review") or difficulty not in (1, 2, 3) or not 1 <= count <= 20:
            raise ValueError("Invalid adventure settings")
        if world is not None and world not in WORLD_BY_ID:
            raise ValueError("Unknown world")
        if mode == "daily":
            world, count, adaptive = None, 5, True
        if mode == "boss":
            world, count = None, 10
        with self.db.connect(write=True) as conn:
            p = self._player(conn, player_id)
            if world and 1 + p["xp"] // 150 < WORLD_BY_ID[world].level:
                raise ValueError("Reach level two to unlock this world")
            if mode == "boss" and p["xp"] < 300:
                raise ValueError("Reach level three to take on the boss challenge")
            if mode == "daily":
                previous = conn.execute("SELECT id,done FROM sessions WHERE player_id=? AND mode='daily' AND day=?", (player_id, date.today().isoformat())).fetchone()
                if previous:
                    return self._session(conn, previous[0], player_id)
            available = self._eligible(conn, player_id, world, mode == "review")
            if not available:
                raise PoolExhausted("You have explored every available concept here. Try another world, revisit your review collection, or download a new approved question pack in Settings.")
            sid = str(uuid.uuid4())
            conn.execute("INSERT INTO sessions(id,player_id,world,mode,difficulty,adaptive,target,day) VALUES(?,?,?,?,?,?,?,?)", (sid, player_id, world, mode, difficulty, int(adaptive), min(count, len(available)), date.today().isoformat() if mode == "daily" else None))
            self._deliver(conn, sid)
            return self._session(conn, sid, player_id)

    def _deliver(self, conn, session_id):
        session = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        available = self._eligible(conn, session["player_id"], session["world"], session["mode"] == "review")
        attempted = {r[0] for r in conn.execute("SELECT question_id FROM attempts WHERE session_id=?", (session_id,))}
        available = [r for r in available if r["id"] not in attempted]
        if not available:
            self._finish(conn, session_id)
            return
        # Least-used global questions break ties, so one tiny subset does not dominate.
        random.SystemRandom().shuffle(available)
        def priority(row):
            exposure_count = conn.execute("SELECT COUNT(*) FROM exposures WHERE question_id=?", (row["id"],)).fetchone()[0]
            return abs(row["difficulty"] - session["difficulty"]), exposure_count
        q = min(available, key=priority)
        conn.execute("UPDATE sessions SET current_question=? WHERE id=?", (q["id"], session_id))
        if session["mode"] != "review":
            conn.execute("INSERT INTO exposures(player_id,question_id,concept_id,session_id) VALUES(?,?,?,?)", (session["player_id"], q["id"], q["concept_id"], session_id))

    def _session(self, conn, session_id, player_id):
        row = conn.execute("SELECT * FROM sessions WHERE id=? AND player_id=?", (session_id, player_id)).fetchone()
        if not row:
            raise ValueError("Adventure not found")
        result = dict(row)
        result["question"] = None
        result["feedback"] = None
        if row["current_question"]:
            result["question"] = self.db.question(conn, row["current_question"]).public()
            previous = conn.execute("SELECT feedback FROM attempts WHERE session_id=? AND question_id=?", (session_id, row["current_question"])).fetchone()
            result["feedback"] = json.loads(previous[0]) if previous else None
        return result

    def session(self, player_id, session_id):
        with self.db.connect() as conn:
            return self._session(conn, session_id, player_id)

    def answer(self, player_id, session_id, question_id, choice):
        if type(choice) is not int or choice not in range(4):
            raise ValueError("Choose one of the four answers")
        with self.db.connect(write=True) as conn:
            s = self._session(conn, session_id, player_id)
            # Retried submissions return the stored result, never duplicate XP.
            previous = conn.execute("SELECT feedback FROM attempts WHERE session_id=? AND question_id=?", (session_id, question_id)).fetchone()
            if previous:
                return json.loads(previous[0])
            if s["done"] or s["current_question"] != question_id:
                raise ValueError("This is not the current question")
            q = self.db.question(conn, question_id)
            correct = choice == q.answer
            p = self._player(conn, player_id)
            streak = p["streak"] + 1 if correct else 0
            # Review helps learning, but cannot be farmed for XP or streak achievements.
            review = s["mode"] == "review"
            xp = (15 + 5 * q.difficulty + min(streak, 5) * 2) if correct else 5
            if review:
                xp, streak = 0, p["streak"]
            feedback = {"correct": correct, "choice": choice, "answer": q.answer, "explanation": q.explanation, "fact": q.fact, "source_url": q.source_url, "source_title": q.source_title, "checked_on": q.checked_on, "xp": xp, "streak": streak, "new_badges": []}
            conn.execute("UPDATE players SET xp=xp+?,streak=?,best_streak=MAX(best_streak,?) WHERE id=?", (xp, streak, streak, player_id))
            run = (s["run"] + 1 if s["run"] >= 0 else 1) if correct else (s["run"] - 1 if s["run"] <= 0 else -1)
            difficulty = s["difficulty"]
            if s["adaptive"] and abs(run) >= 2:
                difficulty = max(1, min(3, difficulty + (1 if run > 0 else -1)))
                run = 0
            conn.execute("UPDATE sessions SET answered=answered+1,correct=correct+?,xp=xp+?,difficulty=?,run=? WHERE id=?", (int(correct), xp, difficulty, run, session_id))
            conn.execute("INSERT INTO attempts(session_id,question_id,player_id,choice,correct,xp,feedback) VALUES(?,?,?,?,?,?,?)", (session_id, question_id, player_id, choice, int(correct), xp, json.dumps(feedback)))
            if s["answered"] + 1 >= s["target"]:
                self._finish(conn, session_id)
            feedback["new_badges"] = self._award(conn, player_id, review and correct)
            conn.execute("UPDATE attempts SET feedback=? WHERE session_id=? AND question_id=?", (json.dumps(feedback), session_id, question_id))
            return feedback

    def next(self, player_id, session_id):
        with self.db.connect(write=True) as conn:
            s = self._session(conn, session_id, player_id)
            if not s["done"]:
                if not s["feedback"]:
                    raise ValueError("Answer the current question first")
                self._deliver(conn, session_id)
            return self._session(conn, session_id, player_id)

    def _finish(self, conn, session_id):
        s = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
        if s["done"]:
            return
        bonus = 50 if s["mode"] == "daily" else 25 if s["mode"] == "boss" else 0
        conn.execute("UPDATE sessions SET done=1,current_question=NULL,target=answered,xp=xp+? WHERE id=?", (bonus, session_id))
        conn.execute("UPDATE players SET xp=xp+? WHERE id=?", (bonus, s["player_id"]))

    def _award(self, conn, player_id, reviewed=False):
        p = self._player(conn, player_id)
        sessions = conn.execute("SELECT * FROM sessions WHERE player_id=? AND done=1", (player_id,)).fetchall()
        discoveries = conn.execute("SELECT COUNT(DISTINCT question_id) FROM attempts WHERE player_id=?", (player_id,)).fetchone()[0]
        worlds = conn.execute("SELECT COUNT(DISTINCT q.world) FROM attempts a JOIN questions q ON q.id=a.question_id WHERE player_id=?", (player_id,)).fetchone()[0]
        conditions = {"first": bool(sessions), "streak": p["best_streak"] >= 5, "perfect": any(s["correct"] == s["target"] and s["target"] >= 5 and s["mode"] != "review" for s in sessions), "daily": any(s["mode"] == "daily" for s in sessions), "worlds": worlds == 6, "knowledge": discoveries >= 25, "level5": p["xp"] >= 600, "review": reviewed}
        new = []
        for badge, earned in conditions.items():
            if earned and conn.execute("INSERT OR IGNORE INTO achievements(player_id,badge) VALUES(?,?)", (player_id, badge)).rowcount:
                new.append(badge)
        return new

    def collection(self, player_id, review=False):
        with self.db.connect() as conn:
            sql = "SELECT q.payload, MAX(a.answered_at) discovered_at FROM attempts a JOIN questions q ON q.id=a.question_id WHERE a.player_id=?"
            if review:
                ids = [r["id"] for r in self._eligible(conn, player_id, review=True)]
                if not ids:
                    return []
                sql += " AND q.id IN (" + ",".join("?" for _ in ids) + ")"
                params = [player_id, *ids]
            else:
                params = [player_id]
            sql += " GROUP BY q.id ORDER BY discovered_at DESC"
            return [{**json.loads(r[0]), "discovered_at": r[1]} for r in conn.execute(sql, params)]

    def recent(self, player_id):
        with self.db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT id,world,mode,answered,target,correct,xp,done,created_at FROM sessions WHERE player_id=? ORDER BY created_at DESC,rowid DESC LIMIT 12", (player_id,))]

    def setting(self, key, default=None):
        with self.db.connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db.connect(write=True) as conn:
            conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
