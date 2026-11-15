# agents/import_agent

The import pipeline as a Foundry hosted agent (Agent Framework workflow behind the Responses protocol).

## Purpose

Runs import jobs as a Foundry hosted agent.

## Where it fits

The `process_imports` worker loop (the local stack still runs it as its import worker) running as a hosted agent. A queue message of `import-jobs`, `import-commit` or `import-embed` is sent as the `input` text of a background response (`store=true`, `background=true`); the workflow runs `exams.management.commands.process_imports.handle_content`, so behaviour equals the local import worker. The image is built from `deploy/agent.Dockerfile` (poppler, the backend, the pinned hosting packages).

## Files

| File | Purpose |
|---|---|
| `main.py` | `ImportRequest` (the message) and `run_import`, which `common.host.serve` hosts behind the Responses protocol (see [`agents/common`](../common/README.md)) |
| `requirements.txt` | Pinned prerelease hosting packages |

## Gotchas

- Traces need the project's Application Insights connection (`agent.tf`) and a new agent version after it exists; the hosting package exports them itself, `main.py` only adds one span per request (`certprepper.<action>`). Prompt and answer capture stays off.
- Foundry rejects `FOUNDRY_*` and `AGENT_*` environment variables on a hosted agent, so the model settings reach the backend as `MODEL_*` (see `backend/config/README.md`).
- The queue message is deleted once the agent accepts the request, so a response that fails later is not retried by the queue; only resilient recovery covers a crash.
- The workflow name (`import-v1`) and executor id must stay stable, or in-flight checkpoints are orphaned.
- Resilient recovery repeats work after the last checkpoint, so pipeline stages must stay idempotent (they upsert).
- The packages are prerelease; pin exact versions and re-read the hosting docs before upgrading.
