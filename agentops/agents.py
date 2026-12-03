"""Orchestrator with three roles: planner, worker (tool use with retry) and reviewer."""
import time

from .metrics import METRICS
from .tools import ToolError


class Orchestrator:
    def __init__(self, store, tools, model, max_steps=8, max_attempts=2):
        self.store, self.tools, self.model = store, tools, model
        self.max_steps, self.max_attempts = max_steps, max_attempts

    def plan(self, run_id, goal):
        files = self.tools.list_dir(".")
        steps = self.model.plan(goal, files)[: self.max_steps]
        known = [s for s in steps if s.get("tool") in self.tools.registry]
        self.store.set_plan(run_id, known)
        return known

    def work(self, run_id, idx, step):
        for attempt in range(1, self.max_attempts + 1):
            t0 = time.time()
            try:
                out = self.tools.call(step["tool"], step.get("args", {}))
                METRICS.observe_tool(step["tool"], "ok", time.time() - t0)
                self.store.step_done(run_id, idx, "ok", out, attempt)
                self.store.remember(run_id, f"step{idx}.{step['tool']}", out)
                return "ok"
            except (ToolError, TypeError, OSError) as e:
                METRICS.observe_tool(step["tool"], "error", time.time() - t0)
                self.store.step_done(run_id, idx, "error", str(e), attempt)
        return "error"

    def run(self, goal, run_id=None):
        """Start a run, or resume one: steps already marked ok are skipped."""
        if run_id is None:
            run_id = self.store.new_run(goal)
            self.plan(run_id, goal)
        done = {s["idx"] for s in self.store.run(run_id)["steps"] if s["status"] == "ok"}
        for i, s in enumerate(self.store.run(run_id)["plan"]):
            if i not in done:
                self.work(run_id, i, s)
        r = self.store.run(run_id)
        verdict = self.model.review(goal, r["steps"])
        status = "done" if verdict["ok"] else "failed"
        self.store.remember(run_id, "review", verdict)
        self.store.finish(run_id, status)
        METRICS.observe_run(status)
        return self.store.run(run_id)
