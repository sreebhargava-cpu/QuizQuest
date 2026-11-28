"""Durable login top-ups count new approvals, never the bundled starter stock."""
import json
import time
import uuid

from quizquest.worlds import WORLD_BY_ID


class LoginRefills:
    def __init__(self, service):
        self.service, self.db = service, service.db

    def start(self, player_id, session_key, target=12):
        with self.db.connect(write=True) as conn:
            player = conn.execute("SELECT xp FROM players WHERE id=?", (player_id,)).fetchone()
            worlds = [w.id for w in WORLD_BY_ID.values() if 1 + player[0] // 150 >= w.level]
            baseline = conn.execute("SELECT COALESCE(MAX(rowid),0) FROM questions").fetchone()[0]
            conn.execute("INSERT OR IGNORE INTO login_refills(id,player_id,session_key,target,worlds,baseline,created_at) VALUES(?,?,?,?,?,?,?)",
                         (str(uuid.uuid4()), player_id, session_key, target, json.dumps(worlds), baseline, time.time()))
            row = conn.execute("SELECT id FROM login_refills WHERE player_id=? AND session_key=?", (player_id, session_key)).fetchone()
        self.advance()
        return self.progress(player_id, row[0])

    def progress(self, player_id, refill_id):
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM login_refills WHERE id=? AND player_id=?", (refill_id, player_id)).fetchone()
            if not row:
                return None
            age = conn.execute("SELECT age FROM players WHERE id=?", (player_id,)).fetchone()[0]
            fresh = [json.loads(r[0]) for r in conn.execute("SELECT payload FROM questions WHERE rowid>? AND status='approved' AND id NOT LIKE 'seed-%'", (row["baseline"],))]
        new_ids = {q["id"] for q in fresh}
        questions = self.service.stock(player_id, json.loads(row["worlds"]), age)
        # Count approvals even after the player has consumed them during this login.
        worlds = json.loads(row["worlds"])
        count = sum(q["world"] in worlds and q["age_min"] <= age <= q["age_max"] for q in fresh)
        return {"id": row["id"], "state": row["state"], "target": row["target"], "generated": count,
                "questions": [q for q in questions if q["id"] in new_ids][:40], "error": row["error"]}

    def advance(self):
        with self.db.connect() as conn:
            campaigns = [dict(r) for r in conn.execute("SELECT * FROM login_refills WHERE state IN ('queued','running') ORDER BY created_at")]
        for row in campaigns:
            state = self.progress(row["player_id"], row["id"])
            if state["generated"] >= row["target"]:
                with self.db.connect(write=True) as conn:
                    conn.execute("UPDATE login_refills SET state='ready',error=NULL WHERE id=?", (row["id"],))
                continue
            job = self.service.job(row["job_id"]) if row["job_id"] else None
            if job and job["state"] in ("queued", "running"):
                continue
            if (job and job["state"] == "failed") or row["rounds"] >= 10:
                with self.db.connect(write=True) as conn:
                    conn.execute("UPDATE login_refills SET state='failed',error=? WHERE id=?", ((job or {}).get("error") or "Some fresh questions are ready, but the login top-up could not finish. Retry on your next visit.", row["id"]))
                continue
            with self.db.connect() as conn:
                age = conn.execute("SELECT age FROM players WHERE id=?", (row["player_id"],)).fetchone()[0]
            worlds = json.loads(row["worlds"])
            job = self.service.queue(worlds[row["rounds"] % len(worlds)], 1, age)
            with self.db.connect(write=True) as conn:
                # Conditional assignment makes concurrent polls/retries idempotent.
                conn.execute("UPDATE login_refills SET job_id=?,rounds=rounds+1,state=?,error=? WHERE id=? AND job_id IS ? AND rounds=?",
                             (job.get("id"), "queued" if job.get("id") else "failed", job.get("error"), row["id"], row["job_id"], row["rounds"]))

    def batch_size(self, job_id, default):
        with self.db.connect() as conn:
            rows = conn.execute("SELECT id,player_id FROM login_refills WHERE job_id=? AND state IN ('queued','running')", (job_id,)).fetchall()
        remaining = [self.progress(r["player_id"], r["id"]) for r in rows]
        return min(default, max((max(1, r["target"] - r["generated"]) for r in remaining), default=default))
