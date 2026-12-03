import json
import os
import sys

from .server import build

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit('usage: python -m agentops "<goal>"   (AGENTOPS_ROOT picks the directory, default examples)')
    orch, _ = build(os.environ.get("AGENTOPS_ROOT", "examples"), ":memory:")
    print(json.dumps(orch.run(" ".join(sys.argv[1:])), indent=2))
