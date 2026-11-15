# backend

## Purpose

The CertPrepper API: a Django 5.2 and Django REST Framework 3.16 project that serves JSON only (there is no Django admin site and no relational database). It runs as a development server in Docker Compose, as an Azure Functions app in Azure, and its management commands run as the background jobs.

## Where it fits

It sits between the browser (the React app in [`../frontend/`](../frontend/README.md), which reaches it through `/api`) and the storage. The PDF worker in [`../exporter/`](../exporter/README.md) reads questions through this API and writes finished PDFs to storage. [`../deploy/`](../deploy/README.md) packages this folder into the Function and into the job images.

## Files

| File | What it does |
|------|--------------|
| `Dockerfile` | The development and job image: Python 3.12, poppler (to render PDF pages), the requirements; on start it creates the storage, the users and imports the question banks once, then runs the dev server. |
| `function_app.py` | The Azure Functions entry point: wraps Django's WSGI application so the Function serves the API, and queue triggers (`import-jobs`, `import-commit`, `import-embed`, and `verify-requests` for the verifier) that hand each message to the import or verifier agent (each switched off through `AzureWebJobs.dispatch_import_<name>.Disabled` unless the agent runs the imports). |
| `host.json` | Azure Functions host settings: version 2, an empty route prefix (the API answers at `/api/...`), the queue batch size (4 messages at a time) and the extension bundle, which a queue trigger needs (without it the host reports `queueTrigger` as not registered and the HTTP function alone keeps working). |
| `manage.py` | Django's command line; every management command is described in [`exams/management/`](exams/management/README.md). |
| `requirements.txt` | Runtime packages: Django, Django REST Framework, the Azure storage and identity libraries, msal, azure-functions, numpy, pillow. |
| `requirements-backup.txt` | `pyarrow` for the backup archive's Parquet files; the dev and importer images install it, the Function does not. |
| `requirements-mcp.txt` | Extra packages for the MCP server (`mcp`, `uvicorn`); the dev image installs them, the Function and job images do not. |
| `run_manage.sh` | Runs `manage.py` with the arguments in `MANAGE_ARGS`, because Container Apps jobs cannot pass arguments that start with a dash. |

## How it works

- `config/` ([README](config/README.md)) holds the Django settings, the root URL file and the tunable limits in `system.toml`.
- `exams/` ([README](exams/README.md)) is the single Django app, split into area packages with a fixed direction of dependencies.
- `mcp_server/` ([README](mcp_server/README.md)) is a separate ASGI application for assistants; it reuses the data layer of `exams/`.

Environment variables decide where it stores data (`STORAGE_CONNECTION_STRING` for the Azurite emulator, `STORAGE_ACCOUNT_NAME` with a managed identity in Azure) and how people sign in (`AUTH_MODE`); see the config README.

## Tests

```bash
docker compose up -d azurite
docker compose exec backend python manage.py test --parallel 4
```

The tests need Azurite and give each test its own tables and containers, so they can run in parallel. See [`exams/tests/`](exams/tests/README.md).

## Gotchas

- The dev image installs the MCP requirements; the Function does not, so code the Function imports must never import `mcp`.
- A Function deployment can take minutes to appear; the deploy script waits until `/api/health/` reports the new build id.
