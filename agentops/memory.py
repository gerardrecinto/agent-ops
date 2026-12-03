"""SQLite state: runs, steps and a small key/value fact memory. A run can be resumed after a crash."""
import json
import sqlite3
import time


class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(
            """
            create table if not exists runs(id integer primary key, goal text, status text, plan text, started real, ended real);
            create table if not exists steps(run_id int, idx int, tool text, args text, status text, result text, attempts int,
                                             primary key(run_id, idx));
            create table if not exists facts(run_id int, k text, v text, primary key(run_id, k));
            """
        )

    def new_run(self, goal):
        c = self.db.execute("insert into runs(goal,status,started) values(?,?,?)", (goal, "planning", time.time()))
        self.db.commit()
        return c.lastrowid

    def set_plan(self, run_id, steps):
        self.db.execute("update runs set plan=?, status='running' where id=?", (json.dumps(steps), run_id))
        for i, s in enumerate(steps):
            self.db.execute(
                "insert or ignore into steps values(?,?,?,?,?,?,?)",
                (run_id, i, s["tool"], json.dumps(s.get("args", {})), "pending", None, 0),
            )
        self.db.commit()

    def step_done(self, run_id, idx, status, result, attempts):
        self.db.execute(
            "update steps set status=?, result=?, attempts=? where run_id=? and idx=?",
            (status, json.dumps(result), attempts, run_id, idx),
        )
        self.db.commit()

    def finish(self, run_id, status):
        self.db.execute("update runs set status=?, ended=? where id=?", (status, time.time(), run_id))
        self.db.commit()

    def remember(self, run_id, k, v):
        self.db.execute("insert or replace into facts values(?,?,?)", (run_id, k, json.dumps(v)))
        self.db.commit()

    def facts(self, run_id):
        return {k: json.loads(v) for k, v in self.db.execute("select k,v from facts where run_id=?", (run_id,))}

    def run(self, run_id):
        r = self.db.execute("select id,goal,status,plan from runs where id=?", (run_id,)).fetchone()
        if not r:
            return None
        steps = [
            {"idx": i, "tool": t, "args": json.loads(a), "status": s, "result": json.loads(res) if res else None, "attempts": n}
            for i, t, a, s, res, n in self.db.execute(
                "select idx,tool,args,status,result,attempts from steps where run_id=? order by idx", (run_id,)
            )
        ]
        return {"id": r[0], "goal": r[1], "status": r[2], "plan": json.loads(r[3]) if r[3] else [], "steps": steps,
                "facts": self.facts(run_id)}
