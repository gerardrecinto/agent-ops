"""Tiny eval set: each goal must plan the expected tools. Exits non-zero below 100%."""
import sys

from agentops.llm import ScriptedModel

CASES = [
    ("summarize errors in app.log", ["log_summary"]),
    ("how full is the disk", ["disk_usage"]),
    ("check disk and show errors in app.log", ["disk_usage", "log_summary"]),
    ("what is in here", ["list_dir"]),
]
ok = 0
for goal, want in CASES:
    got = [s["tool"] for s in ScriptedModel().plan(goal, ["app.log", "notes.txt"])]
    ok += got == want
    print("PASS" if got == want else "FAIL", goal, got)
print(f"{ok}/{len(CASES)}")
sys.exit(ok != len(CASES))
