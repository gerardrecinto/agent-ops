"""Model interface. ScriptedModel is deterministic and needs no network. AnthropicModel calls the Messages API."""
import json
import os
import re
import urllib.request


class ScriptedModel:
    """Rule-based stand-in so the orchestration is testable offline."""

    def plan(self, goal, files):
        steps = []
        logs = [f for f in files if f.endswith(".log")]
        m = re.search(r"[\w./-]+\.log", goal)
        target = m.group(0) if m else (logs[0] if logs else None)
        if "disk" in goal.lower():
            steps.append({"tool": "disk_usage", "args": {"path": "."}})
        if target and any(w in goal.lower() for w in ("error", "log", "fail", "summar")):
            steps.append({"tool": "log_summary", "args": {"path": target}})
        if not steps:
            steps.append({"tool": "list_dir", "args": {"path": "."}})
        return steps

    def review(self, goal, results):
        bad = [r for r in results if r["status"] != "ok"]
        return {"ok": not bad, "notes": f"{len(results) - len(bad)}/{len(results)} steps ok"}


class AnthropicModel:
    """Not exercised in CI or tests: needs ANTHROPIC_API_KEY and network."""

    def __init__(self, model=None):
        self.key = os.environ["ANTHROPIC_API_KEY"]
        self.model = model or os.environ.get("AGENTOPS_MODEL", "claude-sonnet-5-5")

    def _ask(self, system, user):
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps({"model": self.model, "max_tokens": 600, "system": system,
                             "messages": [{"role": "user", "content": user}]}).encode(),
            headers={"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["content"][0]["text"]

    def plan(self, goal, files):
        out = self._ask(
            "Plan steps for an ops agent. Tools: list_dir(path), read_file(path), log_summary(path), disk_usage(path). "
            'Reply with only a JSON list like [{"tool":"list_dir","args":{"path":"."}}].',
            f"Goal: {goal}\nFiles: {files}",
        )
        return json.loads(out[out.index("["): out.rindex("]") + 1])

    def review(self, goal, results):
        out = self._ask('Judge whether the results meet the goal. Reply only {"ok":bool,"notes":str}.',
                        f"Goal: {goal}\nResults: {json.dumps(results)[:3000]}")
        return json.loads(out[out.index("{"): out.rindex("}") + 1])
