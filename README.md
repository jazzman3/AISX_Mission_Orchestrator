# AISX Mission Orchestrator

Independent, production-oriented reference implementation inspired by publicly described Helix capabilities. Not Two Six Technologies software, not a recreation of proprietary code, not authorized for classified data. Designed for benign synthetic service records and policies.

## Run (Linux, macOS, or Windows WSL2)

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/setup_demo.py
set -a; source .env; set +a
python -m pytest -q
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Open http://127.0.0.1:8000 and paste Alice's token. Submit `Compare service availability and maintenance policy`. Refresh jobs to view evidence, citations, trace and audit. For approval, select Require independent review, then switch to Bob's token and review Alice's job. Tokens are randomly generated, not included in the repository; save them securely. `.env` stores only hashes. Do not commit `.env`.

## Docker

With Docker Compose v2, generate `.env` once using `python scripts/setup_demo.py`; then `docker compose up --build -d`, `docker compose ps`, `docker compose logs -f app`. The service listens only on localhost. `docker compose down` stops it without deleting the state volume. Never use `down -v` unless you intend to destroy data.

## Optional model and orchestration

Default mode is offline extractive evidence selection (no LLM dependency). For approved synthetic-data experimentation, configure `MODEL_MODE=remote`, `MODEL_URL=https://<approved-host>/v1/chat/completions`, `MODEL_NAME=<approved-model>` and `MODEL_KEY=<secret>` via a protected environment. Model selects approved sources and evidence IDs only; results are exact source excerpts. Model endpoint must implement OpenAI-compatible chat completion JSON. No real endpoint was tested. Remote processing requires an explicit information-handling approval.

Optional `pip install -r requirements-langgraph.txt` and `WORKFLOW_ENGINE=langgraph` use the same nodes through LangGraph. This integration was not run in the build environment. Native execution is the tested default. To validate optional mode, run `python -m pytest -q` after installation. The stock Docker image uses native mode; build a separate reviewed image with optional requirements to enable LangGraph. MCP is a deliberately limited legacy 2025-03-26 stdio implementation, not a full current-spec SDK server. See manual for upgrade path.

## Architecture and limits

- FastAPI + browser UI; bearer-token hashes, analyst/reviewer roles.
- Durable SQLite job queue, one worker/process, restart requeues running jobs; no node-level checkpointing or exactly-once guarantee.
- Two source-side JSON repositories, read-only queries, role filters, lexical ranking and parallel MCP subprocess calls. No central index or source migration; selected excerpts are stored in job results.
- Model can select only allowlisted sources and evidence IDs; it cannot grant access, execute arbitrary tools or write source data.
- Extractive grounded answers, hashes, source references, abstention, review status, protected-by-API audit endpoints and metrics. Approval changes job status only; no external publication.
- Reviewers are trusted to read all job results; analysts see their own jobs at their current role. Source role changes require service restart and data-retention review.
- SQLite audit is not tamper-proof. No TLS termination, SSO, immutable logs, multi-tenant isolation, HA, load testing, real-source integration, remote MCP, or authorization to operate supplied. Run behind approved identity/TLS gateway for any shared environment. Do not expose the service directly.

## Tests and deployment

`python -m pytest -q` (15 passed, 1 optional LangGraph test skipped at packaging). Docker and Kubernetes manifests are provided but not executed here. Kubernetes uses a single replica and persistent volume, a placeholder image, and deny-egress policy; do not increase replicas. See the PDF for configuration, validation, backup, rollback, threat model and release checklist.

## Source references

- https://twosixtech.com/products/helix/ (public product inspiration)
- https://modelcontextprotocol.io/ (MCP specification; legacy subset explicitly pinned)
- https://blog.modelcontextprotocol.io/posts/2026-07-28/ (newer lifecycle)
- https://docs.langchain.com/oss/python/langgraph/overview
- https://fastapi.tiangolo.com/
