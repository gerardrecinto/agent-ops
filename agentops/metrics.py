"""Prometheus text exposition, no client library."""
import threading


class Metrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.runs, self.tools, self.dur = {}, {}, {}

    def observe_run(self, status):
        with self.lock:
            self.runs[status] = self.runs.get(status, 0) + 1

    def observe_tool(self, tool, status, seconds):
        with self.lock:
            self.tools[(tool, status)] = self.tools.get((tool, status), 0) + 1
            self.dur[tool] = self.dur.get(tool, 0.0) + seconds

    def render(self):
        with self.lock:
            out = ["# TYPE agentops_runs_total counter"]
            out += [f'agentops_runs_total{{status="{s}"}} {n}' for s, n in sorted(self.runs.items())]
            out.append("# TYPE agentops_tool_calls_total counter")
            out += [f'agentops_tool_calls_total{{tool="{t}",status="{s}"}} {n}' for (t, s), n in sorted(self.tools.items())]
            out.append("# TYPE agentops_tool_seconds_total counter")
            out += [f'agentops_tool_seconds_total{{tool="{t}"}} {v:.6f}' for t, v in sorted(self.dur.items())]
            return "\n".join(out) + "\n"


METRICS = Metrics()
