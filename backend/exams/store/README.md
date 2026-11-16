# store

## Purpose

The data layer. Every read and write of Azure Table Storage, Blob Storage and Storage Queues goes through this package: the record dataclasses, one module per table, the blob helpers, and the rules that make writes safe (chunked JSON documents, light columns for cheap scans, ETag concurrency, soft delete and purge cascades). There is no relational database; Azurite stands in for the storage account locally.

## Where it fits

Second layer of `backend/exams/`: it may import `core` (the error types, input parsing) and `config.system_config`, nothing above. `ai`, `accounts`, `catalog`, `questions`, `practice`, `imports`, `exports`, `admin_api`, `assistants`, `media`, the management commands, `backup/` and the separate `mcp_server/` package all import it. Views never talk to the Azure SDKs directly.

## Files

| File | What it does |
|------|--------------|
| `attempts.py` | Attempts store: the Table implementation. |
| `catalog.py` | Catalog store (providers, exams: list, get, save, remove; soft-deleted ones hidden unless asked for); the Table implementation. |
| `clients.py` | One cached table, blob and queue client per process (connection string or managed identity), the lists of tables, containers and queues, `create_storage` (one `cached_client(kind, service_class)` builds the three service clients). |
| `concurrency.py` | `modify` and `modify_record`: read, change, write only if the ETag is unchanged, retry up to 5 times, then `UpdateConflict`. |
| `documents.py` | `encode` and `decode`: a JSON document spread over string properties `d00`, `d01`, ... of one table entity. |
| `embeddings.py` | Packed float32 vectors per question (full text and stem) with text hash and model, for duplicate detection. |
| `exports.py` | Export-records store; the Table implementation. |
| `backups.py` | Backup-request records (table `backuprequests`, partition `req`): get, save, newest, `is_open` (queued or running and not stale), `claim_lock` (atomic row `lock/open`, takeover only of a finished or stale holder), `create_request` (claim, record, queue message; `BackupBusy` when taken). |
| `checks.py` | Verifier-check store (`qchecks`: one document per question with the verdict, sources and the question hash it was made for). |
| `files.py` | Blob helpers: put, get, ranges, streaming, staged blocks for big uploads, discarding unfinished uploads, delete by prefix. |
| `flags.py` | Flags store; the Table implementation. |
| `images.py` | `store_image` (random name into `uploads`), `is_crop_record(name)` and the small JSON record that remembers what a cropped picture was cut from. |
| `import_files.py` | Blob names of a PDF import in the `imports` container: page renders, model windows, wide-crop records. |
| `imports.py` | Import jobs and their candidate items, summaries for the review, the import queue messages (`queue_of(action)` picks the queue), progress. |
| `lifecycle.py` | Soft delete and restore of exams and providers, purge cascades, `recount` (refresh counts and bump `Exam.version`; the counts are computed inside the optimistic retry). |
| `quotas.py` | `increment(owner, period, kind, limit)`: ETag-safe counter rows in table `quotas` (partition = owner, row = `<period>:<kind>`) behind the daily quotas and the MCP registration limit; `prune(owner, before_period)` deletes older rows. |
| `mcp_vault.py` | Expiring records of the MCP server's OAuth flow (apps, pending sign-ins, codes, hashed tokens). |
| `panels.py` | Panels store (case studies and scenarios of an exam); the Table implementation. |
| `progress.py` | One row per user and exam: results and remembered answers, merged safely under concurrent saves. |
| `questions.py` | Questions store (create, save with version check, batch save, scan, fetch, delete, numbering); the Table implementation. |
| `question_text.py` | `clean`, `similarity_parts` and `search_text`: the cleaned text of a question, shared by the embeddings and the `search` column. |
| `records.py` | The dataclasses (`Provider`, `Exam`, `Panel`, `Question`, `Flag`, `ExportRecord`, `Progress`, `Attempt`, `User`) and `now_iso`. |
| `tables.py` | Shared helpers over one partition: `get_record`, `list_records`, `save_record`, `delete_row`, `delete_rows`, `delete_partition`, `upsert_batched` (100 rows / 3 MB per transaction), `query_by_rows` (OR-queries of `FETCH_SIZE` 40 keys) and `number_key` (the zero-padded row key `000042`). Also the shared `BATCH_SIZE`, `BATCH_BYTES`, `FETCH_SIZE`. |
| `users.py` | Users store (list, find by username, concurrency-safe update); the Table implementation. |

## How it works

```mermaid
flowchart LR
    subgraph Tables
        providers["providers (p, slug)"]
        exams["exams (e, slug)"]
        panels["panels (exam, panel id)"]
        questions["questions (exam, number)"]
        embeddings["embeddings (exam, number)"]
        users["users (u, id)"]
        progress["progress (user, exam)"]
        attempts["attempts (exam, user|id)"]
        flags["flags (exam, number|id)"]
        exports["exports (exam, key)"]
        imports["imports (job, id)"]
        importitems["importitems (job id, index)"]
        mcp["mcpclients mcpstates mcpcodes mcptokens"]
    end
    subgraph Containers
        media["media: exam source images"]
        uploads["uploads: user images, logos, sources"]
        exportpdf["exports: built PDFs"]
        importblobs["imports: uploads, pages, windows, archive"]
        backups["backups"]
    end
    subgraph Queues
        eq["export-requests"]
        iq["import-jobs / import-commit / import-embed"]
    end
    exports -. state .-> eq
    imports -. work .-> iq
```

- **Documents.** A record is stored as compact JSON in properties `d00`, `d01`, ... of 30,000 characters each (a string property holds at most 32K characters). The whole document may not exceed 480,000 characters, else `DocumentTooLarge` (the API answers 413). `decode` joins the chunks in name order.
- **Light columns.** Next to the document an entity can carry a few plain columns so that lists, counts and filters scan without downloading documents. Questions carry `search` (lowercase cleaned stem and answers, at most 4000 characters, written by `entity_of` on every save; `search_texts` reads it, `index_search` backfills it) and `number, status, type, area_id, panel_id, panel_kind, accepted, retired, deleted_at, deleted_by, created_by, created_at, verified_by, verified_at`; panels `kind, title, ref`; flags `user, status, kind, number, created_at`; import jobs `user, status, exam, created_at`; import items `category, decision, top_score, type`. `questions.scan(exam, retired="hide"|"show"|"only")` returns only those columns, ordered by number, and hides deleted rows unless `include_deleted=True`; the keywords `status`, `created_by_set`, `verified_at_set`, `deleted_only` and `area_unset_or_type` narrow it, so callers never write a filter string; `columns=questions.LEAN_COLUMNS` selects only the seven columns the browse presets read (about half the scan time on 30,000 rows, the others come back as None). `questions.fetch_exam(exam, numbers)` reads documents with one partition query, which beats point lookups once a good part of the exam is wanted.
- **Keys.** Question rows are `<number:06d>` inside the exam's partition, so one exam is one partition (about 600 light rows at most). Attempts use rows `<user>|<id>` and are listed with a key range (`}` sorts right after `|`). Flags use `<number:06d>|<id>`. Single-partition tables use a constant partition (`p`, `e`, `u`, `job`).
- **Concurrency.** `concurrency.modify` reads the entity, applies the change and writes with `If-Not-Modified` on the ETag, retrying up to 5 times; a missing row is started by `create()`. Users, flags, progress and import jobs go through `modify_record`. Questions are different: `get_question` and `fetch` put the row's ETag on `question.version`, and `save_question` writes only if it still matches, otherwise `QuestionChanged` (a 409). A question without a version is upserted, which the importer relies on.
- **Batching.** Transactions hold at most 100 operations and 4 MB, so `tables.upsert_batched` (behind `save_questions` and `save_items`) and `delete_rows` cut batches by count (`BATCH_SIZE`) and by about 3 MB (`backup/restore.py` keeps its own copy of `BATCH_BYTES`). Batched reads (`tables.query_by_rows`, `questions.fetch`) group `FETCH_SIZE` (40) keys per query because the filter length is limited, and query parameters must be separated from parentheses by spaces.
- **Delete.** Deleting is soft: `deleted_at` on questions, exams and providers. A provider's exams get the provider's timestamp, so a restore brings back exactly those. `lifecycle.delete_exam` and `delete_provider` purge for good: questions, panels, exports (rows and PDFs), progress, attempts, flags, embeddings, media and uploaded images, and the exam from every maintainer's list. `lifecycle.recount` refreshes `Exam.counts` and sets `Exam.version`; a stored PDF is outdated when its `source_version` no longer matches that version.
- **Clients.** `cached_client` keeps one client per service and account for the process; creating one per call opened a connection each time and exhausted local ports in parallel test runs. With `STORAGE_CONNECTION_STRING` it uses that, otherwise `DefaultAzureCredential` against `STORAGE_ACCOUNT_NAME`. Table names get `STORAGE_PREFIX` in front (tests give each case its own prefix); container and queue names are lower-cased with `_` turned into `-`.
- **Big blobs.** `stage_block` and `commit_blocks` build a blob from numbered pieces; `discard_upload` also removes staged but uncommitted pieces of an interrupted upload.

## Interfaces

- Tables: `providers`, `exams`, `panels`, `questions`, `users`, `exports`, `progress`, `attempts`, `flags`, `embeddings`, `qchecks`, `imports`, `importitems`, `mcpclients`, `mcpstates`, `mcpcodes`, `mcptokens`.
- Blob containers: `media`, `uploads`, `exports`, `imports`, `backups`. Queues: `verify-requests` (the verifier agent), `backup-requests` (`{id}` of a `backuprequests` record, see `backups.py`), `export-requests` and one per kind of import work: `import-jobs` (`process`, `delete`, `bulk`), `import-commit` (`commit`) and `import-embed` (`embed`); import messages look like `{job, action, ...}`.
- Settings: `STORAGE_CONNECTION_STRING`, `STORAGE_ACCOUNT_NAME`, `STORAGE_PREFIX` (read in `config/settings.py`), `[progress] max_responses_chars` in `system.toml`.
- `clients.create_storage()` creates every table, container and queue if missing; the backend does it on start.

## Tests

`backend/exams/tests/store/` (concurrency, scans, import store). They need Azurite (`docker compose up -d azurite`); `support.StorageTestCase` gives each test its own prefixed tables and containers.

```
docker compose exec backend python manage.py test --parallel 4 exams.tests.store
```

## Gotchas

- Table Storage has no joins, counts or offsets: lists scan one partition and page in Python, and the admin statistics scan across partitions with the `created_by_set` and `verified_at_set` filters. Do not add a feature that needs a count per row without a light column for it.
- Change an exam row with `catalog.update_exam` (ETag retry, like `modify_record`), never read, edit and `save_exam`: that overwrites a concurrent recount. `save_exam` is for creating exams. `progress.forget_question` uses the same retry.
- A write path that changes a question must call `lifecycle.recount`, otherwise Home and the review badge show stale counts and PDFs are not rebuilt.
- A deleted question's number is never reused, because `next_number` counts deleted rows too.
- Panel rows written before the light columns existed lack `title`; `list_panel_summaries` falls back to a full read for them.
- With shared-key access off in Azure, connection strings do not work there; a dev machine needs `az login` and a data role.
