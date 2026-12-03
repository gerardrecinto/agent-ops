import json
import os
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from agentops.agents import Orchestrator
from agentops.llm import ScriptedModel
from agentops.memory import Store
from agentops.server import make_handler
from agentops.tools import Tools, ToolError

ROOT = os.path.join(os.path.dirname(__file__), "..", "examples")


def orch(db=":memory:"):
    s = Store(db)
    return Orchestrator(s, Tools(ROOT), ScriptedModel()), s


def test_plan_and_tool_use():
    o, _ = orch()
    r = o.run("summarize errors in app.log")
    assert r["status"] == "done"
    assert r["steps"][0]["tool"] == "log_summary"
    assert r["steps"][0]["result"]["levels"]["ERROR"] > 0


def test_memory_holds_step_results_and_review():
    o, s = orch()
    r = o.run("check disk")
    assert "step0.disk_usage" in r["facts"] and r["facts"]["review"]["ok"] is True


def test_path_escape_blocked():
    with pytest.raises(ToolError):
        Tools(ROOT).read_file("../README.md")


def test_unknown_tools_dropped_from_plan():
    class Bad(ScriptedModel):
        def plan(self, goal, files):
            return [{"tool": "rm_rf", "args": {}}, {"tool": "list_dir", "args": {}}]
    s = Store()
    r = Orchestrator(s, Tools(ROOT), Bad()).run("x")
    assert [x["tool"] for x in r["steps"]] == ["list_dir"]


def test_retry_then_fail_marks_run_failed():
    class Missing(ScriptedModel):
        def plan(self, goal, files):
            return [{"tool": "read_file", "args": {"path": "nope.txt"}}]
    r = Orchestrator(Store(), Tools(ROOT), Missing()).run("x")
    assert r["status"] == "failed" and r["steps"][0]["attempts"] == 2


def test_resume_skips_completed_steps(tmp_path):
    db = str(tmp_path / "s.db")
    o, s = orch(db)
    rid = s.new_run("check disk and summarize errors in app.log")
    o.plan(rid, "check disk and summarize errors in app.log")
    o.work(rid, 0, s.run(rid)["plan"][0])  # simulate a crash after step 0
    calls = []
    real = o.tools.call
    o.tools.call = lambda n, a: (calls.append(n), real(n, a))[1]
    r = o.run("check disk and summarize errors in app.log", run_id=rid)
    assert calls == ["log_summary"] and r["status"] == "done"


def test_http_api_and_metrics():
    o, s = orch()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(o, s))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    req = urllib.request.Request(base + "/runs", json.dumps({"goal": "summarize errors in app.log"}).encode())
    run = json.load(urllib.request.urlopen(req))
    assert json.load(urllib.request.urlopen(f"{base}/runs/{run['id']}"))["status"] == "done"
    assert b"agentops_runs_total" in urllib.request.urlopen(base + "/metrics").read()
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(urllib.request.Request(base + "/runs", b"{}"))
    assert e.value.code == 400
    srv.shutdown()
