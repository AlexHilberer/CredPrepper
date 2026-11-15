# agents/common

The code both hosted agents share: the Django start-up and the Responses hosting scaffold.

## Purpose

`host.py` holds what `import_agent` and `verify_agent` would otherwise repeat, so an agent's `main.py` has only its request model and its work function.

## Where it fits

Imported by `agents/import_agent/main.py` and `agents/verify_agent/main.py` as `common.host`. `deploy/agent.Dockerfile` copies this folder next to `main.py` (`/app/common/`); the `deploy.sh agents` build context already contains the whole `agents/` folder.

## Files

| File | What it does |
|------|--------------|
| `host.py` | `django_boot()` puts the backend on `sys.path` (`BACKEND_PATH`, default `/app/backend`), sets `DJANGO_SETTINGS_MODULE` and calls `django.setup()`; `serve(name, request_model, executor_id, work)` hosts a one-step workflow with `ResponsesHostServer` (resilient background mode, port 8088), where `work(request)` is an async function that returns the response text. |

## Tests

`agents/tests/test_host.py` runs `serve` and `django_boot` against fake hosting modules and checks the constructor arguments (workflow name, executor id, checkpoint type string `<module>:<qualname>` of the request model, resilient options). It needs neither Django nor the Agent Framework: `python3 -m unittest discover -s agents/tests` from the repository root.

## Gotchas

- The checkpoint type string is built from the request model's `__module__`, which is `__main__` because each agent runs as a script; do not move the request models to another module, or stored checkpoints no longer load.
- The executor method is named `run` and its request annotation is the request model itself; the framework reads that annotation to route messages.
