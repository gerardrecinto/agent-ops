# agent-ops

**Live site:** https://gerardrecinto.github.io/agent-ops/

A small agent runtime in Python: a planner, a worker that calls tools with retries, and a reviewer. State is kept in SQLite, so a run that crashed resumes at the first unfinished step. It runs as a container with an HTTP API, Prometheus metrics, alert rules and a Kubernetes manifest.

## Run it

```bash
git clone https://github.com/gerardrecinto/agent-ops && cd agent-ops
python3 -m agentops "summarize errors in app.log and check disk"   # CLI, prints the full run as JSON
python3 -m agentops.server                                           # API on :8080
curl -X POST localhost:8080/runs -d '{"goal":"summarize errors in app.log"}'
curl localhost:8080/metrics
pip install -r requirements.txt && python -m pytest tests -q && python evals.py
```

No dependencies besides pytest. `examples/app.log` is synthetic.

## How it works

| Part | File | What it does |
|---|---|---|
| Planner | `agentops/agents.py` | Turns a goal into at most 8 tool steps. Steps naming unknown tools are dropped. |
| Worker | `agentops/agents.py` | Calls one tool, retries once on failure, records each attempt. |
| Reviewer | `agentops/llm.py` | Checks the step results against the goal. A failed review marks the run failed. |
| Tools | `agentops/tools.py` | `list_dir`, `read_file`, `log_summary`, `disk_usage`. Paths cannot leave the root directory. |
| Memory | `agentops/memory.py` | Runs, steps and per-run facts in SQLite. Resume skips steps already marked ok. |
| Service | `agentops/server.py` | `POST /runs`, `GET /runs/<id>`, `/healthz`, `/metrics`. |
| Deploy | `Dockerfile`, `deploy/k8s.yaml` | Non-root, read-only filesystem, probes, rolling update with no unavailable pods. |
| Alerts | `deploy/alerts.yml` | Failed-run ratio and per-tool error rate. |

## What is verified

- 7 tests: planning, tool use, path escape blocked, unknown tool dropped, retry then fail, resume after a simulated crash, HTTP API and metrics.
- 4 evals on tool selection, all passing.
- CI builds the image, runs it, posts a goal and reads `/metrics`. It also runs kubeconform on the manifest and promtool on the alert rules.

## What is not

- The default model is scripted and rule-based, so the planning quality shown here is not an LLM result. `AnthropicModel` is written against the Messages API but has not been run in CI or tests. It turns on only when both `ANTHROPIC_API_KEY` and `AGENTOPS_LIVE` are set.
- Multi-agent here means three roles in one process, not separate services.
- The manifest was validated, not applied to a cluster. There is no Terraform in this repo.
- Runs execute inside the request, so a long run blocks that connection. A queue would be the next step.
