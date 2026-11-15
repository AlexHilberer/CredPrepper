# config

## Purpose

The Django project configuration: settings read from environment variables, the root URL file, the WSGI entry point, and `system.toml`, the one documented file that holds every tunable limit and threshold of the system (similarity, duplicates, PDF reading, imports, exam mode, pagination and so on).

## Where it fits

Not part of the `backend/exams/` layers. `exams` modules read it (`from config.system_config import setting`; `core`, `store` and everything above may do so). It imports nothing from `exams` except by dotted name in settings (the middleware, the DRF handler and authentication classes) and in `urls.py` (which includes `exams.urls`). The Azure Functions entry `backend/function_app.py` wraps `config.wsgi.application`.

## Files

| File | What it does |
|------|--------------|
| `settings.py` | Django settings; reads the environment and refuses to start on missing required values. |
| `system.toml` | The tunables, grouped in sections, each with a comment saying what it limits. |
| `system_config.py` | `setting(section, key)`: reads `system.toml` once and applies environment overrides. |
| `urls.py` | Root URLs: everything is under `/api/` and delegated to `exams.urls`. |
| `wsgi.py` | The WSGI application (`DJANGO_SETTINGS_MODULE=config.settings`). |

## How it works

- **Settings.** There is no relational database (`DATABASES = {}`); data lives in Azure Table and Blob Storage, users in a table, sessions in signed cookies. The only installed apps are `rest_framework` and `exams`. The middleware is Django's security, session, common and CSRF middleware, then `exams.accounts.identity.UserMiddleware`, then clickjacking protection. DRF is set to JSON only, `UserAuthentication`, `Anonymous` for unauthenticated users, `IsAuthenticated` by default, and the error handler of `exams.core.exceptions`. With `DEBUG` off the session and CSRF cookies are secure-only and the proxy header `X-Forwarded-Proto` is trusted. `DATA_UPLOAD_MAX_MEMORY_SIZE` is 9 MB because upload pieces arrive as raw bodies of up to 8 MB.
- **Tunables.** `setting("pdf", "max_pages")` returns `[pdf] max_pages` of `system.toml`. The environment variable `CERTPREPPER_<SECTION>_<KEY>` (upper case, for example `CERTPREPPER_PDF_WINDOW_PAGES=10`) overrides it and is converted to the type of the value in the file; a bad value raises a `ValueError` naming the variable, an unknown section or key a `KeyError`. Modules call `setting` once at import time and keep the result in a constant of their own, so a change needs a restart.
- **Sections of `system.toml`:** `similarity`, `duplicates`, `boilerplate`, `pdf`, `imports`, `helper`, `activity`, `exam_mode`, `pagination`, `stats`, `llm`, `backup`, `quotas`, `assistant`, `progress`, `voice`. Read the file for each key and its comment.
- **Three older variables** override a value directly, before the generic rule: `SIMILARITY_THRESHOLD`, `SIMILARITY_STRONG` and `FOUNDRY_CHAT_TOKENS_PER_MINUTE` (their defaults still come from `system.toml`).

## Interfaces

Environment variables read in `settings.py`:

| Variable | Meaning |
|----------|---------|
| `DJANGO_SECRET_KEY` | Required. |
| `DEBUG` | `1` turns debug on; default off. |
| `ALLOWED_HOSTS` | Comma separated; default `localhost,127.0.0.1,backend`. |
| `STORAGE_CONNECTION_STRING` or `STORAGE_ACCOUNT_NAME` | One is required: a connection string (Azurite or an account) or an account name reached with a managed identity. |
| `MODEL_ENDPOINT`, `MODEL_AUTH`, `MODEL_EMBEDDINGS_DEPLOYMENT`, `MODEL_PDF_DEPLOYMENT`, `MODEL_ASSISTANT_DEPLOYMENT` | Win over the `FOUNDRY_*` variables of the same name; the import hosted agent uses them because Foundry reserves every `FOUNDRY_*` and `AGENT_*` name. |
| `STORAGE_PREFIX` | Prefix for table, container and queue names (tests use it). |
| `BACKUP_STORAGE_ACCOUNT_NAME`, `BACKUP_STORAGE_CONNECTION_STRING` | Another account for backups. |
| `AUTH_MODE` | `local` (default), `entra`, `both` or `swa`; anything else fails at start. |
| `PUBLIC_URL` | Public address of the site (default `http://localhost:5173`); also the trusted CSRF origin and the Entra callback base. |
| `EXPORT_SERVICE_TOKEN` | Bearer token of the PDF workers. |
| `MCP_PUBLIC_URL` | Public address of the MCP server. |
| `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID`, `ENTRA_BACKEND_CLIENT_SECRET`, `ENTRA_ADMIN_OIDS`, `ENTRA_ADMIN_EMAILS` | Microsoft sign-in; the first three are required for `entra` and `both`. |
| `FOUNDRY_ENDPOINT`, `FOUNDRY_API_KEY`, `FOUNDRY_EMBEDDINGS_DEPLOYMENT`, `FOUNDRY_PDF_DEPLOYMENT` (default `pdf`), `FOUNDRY_ASSISTANT_DEPLOYMENT` (default `assistant`), `FOUNDRY_CHAT_TOKENS_PER_MINUTE` | The hosted models; see the `ai` README. |
| `SIMILARITY_THRESHOLD`, `SIMILARITY_STRONG` | Duplicate thresholds. |
| `CERTPREPPER_<SECTION>_<KEY>` | Any key of `system.toml`. |

Other fixed settings: `MEDIA_URL=/api/media/`, `UPLOAD_URL=/api/uploads/`.

## Tests

`backend/exams/tests/tooling/test_system_config.py` checks that every key in `system.toml` is read somewhere and every key the code reads exists, that overrides are typed, and that the prompt files are used. Run it with:

```
docker compose exec backend python manage.py test exams.tests.tooling
```

## Gotchas

- Adding a key means adding it to `system.toml` and reading it with `setting(...)` in the same change; the test fails on an unused or missing key.
- Because values are read at import time, an environment override is not picked up by a running process.
- Missing `DJANGO_SECRET_KEY` or storage settings stop the process at import with `ImproperlyConfigured`, which looks like a crash of `manage.py` rather than a request error.
- The header comment of `system.toml` still names old locations for the prompts and the boilerplate text; the real ones are `exams/ai/prompts/` and `exams/core/data/`.
