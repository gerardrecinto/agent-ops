"""HTTP API: POST /runs {"goal": ...}, GET /runs/<id>, GET /healthz, GET /metrics."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .agents import Orchestrator
from .llm import AnthropicModel, ScriptedModel
from .memory import Store
from .metrics import METRICS
from .tools import Tools


def make_handler(orch, store):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(code)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/healthz":
                return self._send(200, {"ok": True})
            if self.path == "/metrics":
                return self._send(200, METRICS.render(), "text/plain; version=0.0.4")
            if self.path.startswith("/runs/") and self.path[6:].isdigit():
                r = store.run(int(self.path[6:]))
                return self._send(200 if r else 404, r or {"error": "not found"})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/runs":
                return self._send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("content-length", 0))
                goal = json.loads(self.rfile.read(n))["goal"]
                assert isinstance(goal, str) and goal.strip()
            except Exception:
                return self._send(400, {"error": 'send {"goal": "..."}'})
            self._send(200, orch.run(goal))

        def log_message(self, *a):
            pass

    return H


def build(root, db):
    model = AnthropicModel() if os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("AGENTOPS_LIVE") else ScriptedModel()
    store = Store(db)
    return Orchestrator(store, Tools(root), model), store


def main():
    root = os.environ.get("AGENTOPS_ROOT", "examples")
    orch, store = build(root, os.environ.get("AGENTOPS_DB", "agentops.db"))
    port = int(os.environ.get("PORT", "8080"))
    print(f"listening on :{port}, root={root}", file=sys.stderr)
    ThreadingHTTPServer(("0.0.0.0", port), make_handler(orch, store)).serve_forever()


if __name__ == "__main__":
    main()
