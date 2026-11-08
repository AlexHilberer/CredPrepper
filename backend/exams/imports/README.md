# imports

## Purpose

Everything that brings questions into the system in bulk. It has two jobs. `bank.py` loads the checked-in exam banks from `exam_questions/<provider>/<exam>/` (JSON, images, case studies, scenarios) into the tables and the `media` container. The rest of the package is the bulk import that users run in the app: someone uploads a PDF dump, a JSON file or a ZIP, a worker turns it into reviewable candidates, the uploader decides per candidate (add, discard, edit), and an accepted candidate becomes an Unverified question of an exam. Users, maintainers and admins use it through `/api/imports/`; the worker (`manage.py process_imports`) does the heavy work.

## Where it fits

Layer `imports` of the backend. Order of the layers: `core` -> `store` -> `ai`, `accounts` -> `catalog` -> `questions` -> `practice`, `imports`, `exports`, `admin_api` -> `assistants` -> `media` -> `urls.py`. This package may import `core`, `store`, `ai`, `accounts`, `catalog` and `questions` (for example `questions.question_validation`, `questions.submissions`, `questions.source_pages`, `accounts.permissions`, `catalog.admin_serializers`). Nothing in `practice`, `exports`, `admin_api`, `assistants` or `media` imports it. It is imported by `exams/urls.py` (through `imports/urls.py`) and by the management commands `import_exams`, `process_imports` and `archive_pdfs`. `tests/architecture/test_layers.py` fails on an upward import.

Sub-packages: [jobs](jobs/README.md) (the job state machine, views, worker steps), [formats](formats/README.md) (JSON and ZIP readers), [matching](matching/README.md) (duplicate and panel matching), [pdf](pdf/README.md) (the PDF pipeline).

## Files

| File | What it does |
|------|--------------|
| `bank.py` | Loads an exam bank folder into tables and blobs: provider, exam, areas, panels, questions, images; skips an unchanged source by hash. |
| `urls.py` | The routes under `/api/imports/` (list, create, pieces, complete, start, exam, retry, commit, items, decision, bulk). |

## How it works

### The bank import (`bank.py`)

`import_exam(exam_file)` is called by `manage.py import_exams <dir>` (which also applies the question edits and the exam info afterwards) and, in Azure, by the importer job.

- A file counts when it is `<provider>/<exam>/<exam>.json`. The provider and exam rows are created or updated; a title ending in " Retired" sets `is_retired` (never cleared, so a hand-made change survives). A deleted exam or provider is left alone.
- A question number used by a user submission (`created_by` set) makes the import fail with `ImportConflict`.
- Questions are upserted, so readers never see a gap. Only numbers that vanished from the source and are not protected get deleted. A question a person verified or retired is never touched; for the others the status, area, accepted flag and deleted marker of the earlier import are kept.
- Image links `images/...` in questions and panels are rewritten to `/api/media/<provider>/<exam>/images/`; the files go to the `media` container (16 threads, a file with the same size is skipped). Case studies and scenarios become panels whose id is a hash of their `ref`, updated in place.
- `Exam.source_hash` (sha256 of the exam's JSON files) is stored only when images were uploaded; an unchanged source is skipped without bumping `Exam.version`, so the PDFs are not rebuilt. After a change the counts are recounted and the embeddings refreshed in one batch.

### The bulk import

```mermaid
flowchart TD
    A["POST /api/imports/ {filename, size}<br/>status uploading"] --> B["PUT .../pieces/n/ (4 MB blocks)"]
    B --> C["POST .../complete/ {pieces}<br/>commit blocks, detect kind<br/>status uploaded"]
    C --> D["POST .../start/ {exam or new_exam}<br/>status processing, stage Waiting for a worker"]
    D -->|"queue import-requests<br/>{job, action: process}"| E["worker: processing.process_document"]
    E -->|"json or zip"| F["read, validate, stage images,<br/>read pictures, match"]
    E -->|"pdf"| G["pdf.job.process_pdf"]
    G --> H["stage_candidates"]
    F --> H
    H --> I["status review: one importitems row per candidate"]
    I -->|"decisions, edits"| I
    I -->|"POST .../bulk/ -> {action: bulk, operation}"| J["worker: bulk.run_bulk<br/>status stays review, stage set"]
    J --> I
    I -->|"POST .../commit/ -> {action: commit}"| K["status committing"]
    K -->|"worker: commit.run_commit"| L{"pending left?"}
    L -->|no| M["status done"]
    L -->|yes| I
    E -->|"error"| X["status failed"]
    X -->|"POST .../retry/"| D
    I -->|"DELETE -> {action: delete}"| Z["status deleting (hidden), worker purges"]
```

1. **Upload.** Every file (PDF, JSON, ZIP) is sent through the API in pieces of at most 8 MB (the page sends 4 MB), because a Static Web App request lasts 45 s at most. The job starts as `uploading`; `complete` commits the blocks to `imports/<job>/source`, detects the kind by magic bytes and moves it to `uploaded`. An old multipart `POST` still accepts small JSON or ZIP files (25 MB).
2. **Start.** `start` stores the target: an existing `exam` slug, or a `new_exam` (provider from the list or a proposed `provider_name`, code, title, optional areas). A PDF for a new exam must list its areas. The job becomes `processing` with stage "Waiting for a worker" and a queue message is sent.
3. **Process.** The worker claims the job (the stage must still be "Waiting for a worker", so two workers cannot both take it). JSON and ZIP are read deterministically; a PDF goes through the model pipeline. Both end in `processing.stage_candidates`: validate with the editor's rules, find the closest existing questions and repeats inside the file, save one `importitems` row per candidate, set the job to `review`.
4. **Review.** Each candidate has a category (`attention` when invalid, `duplicate` when its best match scores at least the similarity threshold, else `clean`) and a decision (`pending`, `accepted`, `discarded`, `added`). Candidates can be edited, decided one by one, or decided in bulk.
5. **Commit.** `commit` queues the work (202). The worker re-validates every accepted candidate, copies its staged pictures to `uploads`, creates the panels and questions as Unverified, then recounts and refreshes embeddings once. The job is `done` when nothing is pending, else back in `review`.

Statuses: `uploading`, `uploaded`, `processing`, `review`, `committing`, `done`, `failed`, `deleting` (never shown). Queue messages are JSON in the queue `import-requests`: `{job, action}` with action `process` (default), `commit`, `delete`, `bulk` (plus `operation`), and `{action: embed, exam, number}` for duplicate-search vectors.

### Who may do what

| Action | Who |
|--------|-----|
| Upload, review, edit, commit into an existing exam | the owner of the job, or any admin (anyone else gets 404) |
| More than 3 imports in flight (`uploading`, `uploaded`, `processing`, `committing`) | admins only; others are refused |
| Commit that creates a new exam (and a new provider) | admins only |
| Change the exam of a reviewed job (`PATCH .../exam/`) | admins only |
| Mark a candidate retired by commit | only maintainers of that exam (the flag from the file is ignored otherwise) |

### Design decisions

- **Everything through the API in pieces, no SAS links.** The first design uploaded PDFs straight to blob storage with a SAS URL; the final one sends every file in blocks through the API with retries, so one path serves PDF, JSON and ZIP and the storage account stays closed to browsers.
- **Deterministic orchestration, bounded model roles.** A fixed pipeline calls the model for one narrow task each (read a window, look up an answer, convert a question, sort into areas); a plain function pipeline replaced the planned graph framework. Each model result is stored, so a repeated run skips finished work.
- **Nothing the model produces goes live.** Candidates sit in staging until a person adds them, and added questions are Unverified.
- **Slow work runs in a worker.** Commit, bulk decisions and delete only queue a message and return at once; progress is shown through `stage`, `done` and `total` on the job.
- **PDF text is untrusted.** The model has no tools and only fills strict schemas; poppler runs with a bare environment, timeouts, page-count and page-size limits.

## Interfaces

- **Endpoints** (all under `/api/`, login required): `GET/POST imports/`, `GET/DELETE imports/<id>/`, `PUT imports/<id>/pieces/<n>/`, `POST imports/<id>/complete/`, `POST imports/<id>/start/`, `PATCH imports/<id>/exam/`, `POST imports/<id>/retry/`, `POST imports/<id>/commit/`, `GET imports/<id>/items/` (`filter` = all, attention, duplicate, clean, reveal, accepted, discarded, added; `type`, `q`, paging), `PATCH imports/<id>/items/<i>/`, `POST imports/<id>/items/<i>/decision/`, `POST imports/<id>/bulk/`. Staged pictures and page renders are served by the `media` package at `imports/<id>/images/<name>` and `imports/<id>/pages/<n>/`.
- **Tables:** `imports` (partition `job`, one row per job) and `importitems` (partition = job id, row = zero-padded index); records in `store/imports.py`.
- **Container `imports`:** `<job>/source`, `<job>/images/`, `<job>/pages/`, `<job>/windows/`, `<job>/answers/`, `<job>/wide/`, `archive/<job>/`.
- **Queue:** `import-requests`.
- **Settings:** `[imports]`, `[duplicates]`, `[pdf]` in `backend/config/system.toml` (upload sizes 900 MB, plain JSON 200 MB, multipart 25 MB, `max_active_jobs` 3, `abandoned_after_minutes` 30, `stale_hours` 2, `max_given_areas` 60, `embed_messages_per_run` 50). Environment: `FOUNDRY_ENDPOINT` (`fake` for development), `FOUNDRY_PDF_DEPLOYMENT`, `FOUNDRY_ASSISTANT_DEPLOYMENT`, `FOUNDRY_EMBEDDINGS_DEPLOYMENT`.
- **Commands:** `import_exams`, `process_imports --once|--forever`, `archive_pdfs`.

## Tests

`backend/exams/tests/imports/` (API, pieces, JSON and v2, processing, commit, duplicates, panel matching, PDF stages, worker). Run with `docker compose exec backend python manage.py test exams.tests.imports --parallel 4`; Azurite must be running.

## Gotchas

- Embed messages share the queue with imports and are handled first come first served. Queueing one per question once put about 2,000 messages in front of a PDF upload for hours. Bulk operations must refresh embeddings in batches (`embeddings.refresh_exam`), and one worker run now works through up to `embed_messages_per_run` embed messages in a row.
- A Static Web App request is cut at 45 s whatever the Function allows. That is why uploads are pieces and commit, bulk, delete and process only queue a message.
- A message handed out twice is dropped, never retried (processing is not safe to repeat blindly). The worker deletes a message only after the work, so a running job still counts for the autoscaler.
- A job in `processing` or `committing` that nobody touched for `stale_hours` is shown as `failed` (its worker is gone). Only a stalled `processing` job can be retried; a stalled `committing` job can only be deleted.
- An upload that received no piece for 30 minutes (another person's: 24 hours) is sent for deletion the next time imports are listed.
- A failed deletion shows the job again as failed so it can be deleted again.
- Commit and bulk are mutually exclusive: a job whose stage is set refuses the other until the stage clears.
