# PDF exporter worker

## Purpose

A queue-driven worker that turns an exam into a PDF booklet (questions, optional solutions and explanations, case studies and scenarios) with pandoc and LuaLaTeX. It has no HTTP server. Users download PDFs that this worker built beforehand; the site only queues requests and serves the finished files.

## Where it fits

A separate Python program next to the Django backend. It reads exam data only through the backend's public API with a read-only service bearer token (`EXPORT_SERVICE_TOKEN`) and talks directly to Azure Storage for the queue, the export records and the PDF blobs. It imports nothing from `backend/`. Locally it is the compose service `exporter` (`app.worker --forever`); in Azure it is a Container Apps job started by a queue message (`app.worker --once`) plus a weekly job (`app.weekly`). See the deploy README for how the jobs are defined.

```mermaid
flowchart LR
  queue[(export-requests queue)] --> worker[worker.py]
  worker --> fetch[fetch: exam, questions, images via API]
  fetch --> convert[convert: pandoc, Markdown or HTML to LaTeX]
  convert --> model[model: one dict per question and panel]
  model --> render[render: Jinja templates]
  render --> compile[compile: LuaLaTeX twice]
  compile --> store[(exports blob + record)]
```

## Files

| File | What it does |
|------|--------------|
| `Dockerfile` | Local and test image: Python 3.12, TeX Live LuaLaTeX, pandoc, poppler, Inter and JetBrains Mono fonts, runtime and dev requirements; starts the worker with `--forever`. |
| `requirements.txt` | Runtime packages: httpx, jinja2, pillow, azure-data-tables, azure-storage-blob, azure-storage-queue, azure-identity. |
| `requirements-dev.txt` | Test dependency (pytest). |
| `app/` | The worker code (modules below); `app/templates/` has its own README. |
| `tests/` | pytest tests, see Tests. |

## How it works

### Modules in `app/`

| Module | Role |
|--------|------|
| `worker.py` | Takes one queue message, marks the record `building`, builds the PDF, uploads it, writes `ready` or `failed`. |
| `weekly.py` | Asks the site to queue a rebuild of the missing, outdated and failed PDFs, one exam per request. |
| `builder.py` | `build_pdf`: merges options with defaults, drives fetch, model, render and compile; derives the random-order seed from the options. |
| `fetch.py` | API client: exam, every page of questions (50 per page), image download (up to 3,000, 10 MB each), retries on 5xx. |
| `convert.py` | Markdown or HTML to LaTeX through one pandoc run per kind; image links point to downloaded files; `tidy` adapts pandoc output. |
| `fragments.lua` | pandoc filter: wraps each fragment in markers, adds break points in long words and code, handles `<u>`. |
| `latex.py` | `latex_escape`, `breakable_escape`, `code_block` and `tilde_indent` for plain text that goes into TeX. |
| `model.py` | Turns questions and panels into plain dicts for the templates (fragments, numbered blanks, drag items with letters, placeholders). |
| `render.py` | Jinja environment, ordering by area or random seed, numbering, case study placement, filter summary, document render. |
| `compile.py` | Runs `lualatex` twice in a temp directory with a minimal environment; summarises the first LaTeX error. |
| `storage.py` | Queue, export table and blob access (connection string locally, managed identity in Azure). |

### Request flow

- A queue message is `{exam, provider, key, options}`; `key` is the `sha1` of the normalized options (the site computes it). Options: `solutions`, `explanations`, `unverified`, `area`, `context`, `type`, `order` (`area` or `random`), `case_studies` and `scenarios` (`appendix` or `inline`).
- The record is the site's JSON document in the `exports` table (partition exam, row key), spread over `d00`, `d01`, ... properties; `update_record` reads it, merges changes and writes with the ETag, retrying five times.
- `process` handles errors: `BackendError`, `CompileError`, `ConvertError` and `NoQuestions` become `failed` with the message (cut to 2,000 characters); anything else becomes a generic "Unexpected error" (the detail goes to the log).
- A malformed message is dropped. A message is deleted only after the record and PDF are stored. A message delivered more than 3 times (`dequeue_count`) is marked failed and dropped. The visibility timeout is 70 minutes, longer than the worst build (pandoc 300 s plus two LuaLaTeX runs of up to 900 s).
- The PDF goes to `<provider>/<exam>/<key>.pdf` in the `exports` container; the record keeps `source_version` (the exam version it was built from), size and time.
- Only verified questions are fetched unless `unverified` is set. Every payload key is filled in (`payload_of`), because older stored questions may lack some.
- `weekly.py` posts `{mode: "outdated", exam: slug}` to `/api/admin/exports/refresh/` for every exam (one retry each) and exits 1 when any exam failed.

## Interfaces

Environment: `BACKEND_URL`, `EXPORT_SERVICE_TOKEN` (required), `STORAGE_CONNECTION_STRING` (Azurite) or `STORAGE_ACCOUNT_NAME` (managed identity), `STORAGE_PREFIX` (test isolation). Storage: queue `export-requests`, table `exports`, blob container `exports`, all with the optional prefix. Commands: `python -m app.worker --once|--forever`, `python -m app.weekly`.

## Tests

`tests/` holds pytest tests for conversion, rendering, fetching, errors, incomplete payloads, the weekly job and the worker (the worker tests use Azurite for queue, table and blobs; the export tests really run pandoc and LuaLaTeX and check page layout). Run `docker compose exec exporter pytest -q` with Azurite up (`docker compose up -d azurite`).

## Gotchas

- Pandoc runs with `--sandbox`; any image whose file we did not download is replaced by a placeholder. Raw TeX is disabled in pandoc and `$` math is off, so content can never inject LaTeX; every plain string is escaped. The TeX and pandoc subprocesses get only a minimal environment, so the service token and Azure identity never reach them. Writes stay in the working directory (`openout_any=p`, no shell escape); reads cannot be restricted because luaotfload reads its font cache by absolute path.
- No verbatim anywhere: question bodies are captured and typeset twice, so code becomes the `codetext` box.
- A first run with `-draftmode` collects page references and writes no PDF; only the second run writes it.
- The templates have their own pitfalls (delimiters, conditionals after a label, placement units): see the README in `app/templates/`.
- The weekly job rebuilds only what is missing, outdated or failed, so a quiet week costs almost nothing. A full rebuild (about 675 PDFs at 60 to 120 seconds each, which can pass the Container Apps free grant) is the admin's "Rebuild everything" button.
