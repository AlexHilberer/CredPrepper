# exams

## Purpose

The Django application behind CertPrepper (its app label is `exams`). It holds every feature of the API, split into one package per area, plus the management commands, the backup tooling and the tests.

## Where it fits

The root URL file `config/urls.py` mounts this app's `urls.py` under `/api/`. Packages depend on each other in one direction only. A package may import only from a package above it in this list, never from one at its own level:

`core` → `store` → `ai`, `accounts` → `catalog` → `questions` → `practice`, `imports`, `exports`, `admin_api` → `assistants` → `media`

`management/`, `backup/` and `tests/` are tooling on top and may use anything. Imports are absolute (`exams.<area>.<module>`). `tests/architecture/test_layers.py` reads every import and fails on an upward or sideways one. The separate `../mcp_server/` package may use `core`, `store`, `ai`, `accounts`, `catalog`, `questions`, `practice` and `assistants`.

## Files

| File | What it does |
|------|--------------|
| `apps.py` | The Django app configuration (`exams`). |
| `models.py` | Re-exports the SQL models of `store/models.py` so Django finds them (used with `STORE_BACKEND=sql`). |
| `urls.py` | Includes the `urls.py` of every area; it is the only place the areas are assembled into one API. |

## Areas

| Area | Responsibility |
|---|---|
| [`core/`](core/README.md) | Small shared helpers: input parsing, error types, image rules, text cleaning, boilerplate sentences |
| [`store/`](store/README.md) | The data layer over Azure Table, Blob and Queue storage |
| [`ai/`](ai/README.md) | Model clients (chat, embeddings), duplicate-detection text, prompts |
| [`accounts/`](accounts/README.md) | Users, sign-in modes, roles and permissions |
| [`catalog/`](catalog/README.md) | Providers, exams, areas and exam descriptions |
| [`questions/`](questions/README.md) | Questions: submit, edit, review, verify, retire, flags, trash, the public format in [`schema/`](questions/schema/README.md) |
| [`practice/`](practice/README.md) | Practice progress, exam mode and attempt history |
| [`imports/`](imports/README.md) | Bulk import of PDF, JSON and ZIP files and the question banks |
| [`exports/`](exports/README.md) | Requests and state of the offline PDFs |
| [`admin_api/`](admin_api/README.md) | Statistics and the activity log for the Admin page |
| [`assistants/`](assistants/README.md) | The question assistant, the voice page and the data behind the MCP server |
| [`media/`](media/README.md) | Uploads and streaming of pictures and PDFs behind the login |
| [`backup/`](backup/README.md) | Backing up and restoring all data |
| [`management/`](management/README.md) | Management commands, also the entry points of the background jobs |
| [`tests/`](tests/README.md) | The test suite, mirroring the areas |

## How it works

A request reaches a view in one area, which reads or writes through `store/` (never through the Azure SDKs directly) and answers JSON. Slow work is not done in the request: the view puts a message on a queue (`import-requests`, `export-requests`) and a worker, either the compose service or a Container Apps job, does it. A Static Web App cuts a request at 45 seconds, so anything that can take longer is queued and polled.

## Tests

`docker compose exec backend python manage.py test --parallel 4`, or one area: `manage.py test exams.tests.questions`.
