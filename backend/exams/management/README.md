# Management commands

## Purpose

The `manage.py` commands of the backend: starting up a local stack (storage, users, first import), re-importing and patching question data, the import worker, AI backfills, reports and backups. They are run by the backend container at start, by Docker Compose services, by Container Apps jobs (through `deploy/deploy.sh`) or by hand.

## Where it fits

Tooling on top of every layer (like `backup/` and `tests/`): commands may import from any area, and nothing imports them (the layer test skips this folder). Run them as `docker compose exec backend python manage.py <command>`.

## Files

| File | What it does |
|------|--------------|
| `reports.py` | `report_counts`: the shared "N changed, N already up to date, N skipped" line of the apply commands. |
| `commands/` | One file per command, described below. |

## Commands

| Command | Arguments | What it does and when it runs |
|---|---|---|
| `ensure_storage` | none | Waits up to 60 seconds for the storage service, then creates the tables, containers and queues. Runs first at every backend start. |
| `ensure_users` | none | Creates or updates the admin (`DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD`, role admin) and the test user (`TEST_USER_USERNAME`, `TEST_USER_PASSWORD`, role from `TEST_USER_ROLE`, default user) from the environment; skips a pair that is not set. Runs at every backend start. |
| `upload_packages` | `folder`, `--provider`, `--exam`, `--admin`, `--auto-approve`, `--replace`, `--no-match`, `--inline` | Loads upload packages (`<provider>/<exam>/exam.json` plus `images/`, with an optional `providers.json`) through the import pipeline as an admin: one zip job per package, queued (or processed here with `--inline`). Existing exams are skipped unless `--replace`. |
| `make_packages` | `source`, `target`, `--edits`, `--info` | One-time conversion of the legacy bank layout into upload packages, verified question by question; to be deleted after the switch. |
| `import_exams` | `data_dir`, `--if-empty`, `--skip-images`, `--skip-info` | Imports `<data_dir>/<provider>/<exam>/<exam>.json` into the tables and the images into the `media` container; idempotent, keeps retired flags, statuses and user questions. `--if-empty` does nothing when any exam exists (deleted ones count); the backend start uses it on `/data`. After the import it applies the question edits and, unless `--skip-info`, the exam info. In Azure it is the importer job (`deploy.sh data`). |
| `apply_question_edits` | `--file` (default the checked-in `questions/data/question_edits.json`) | Applies the checked-in fixes to imported questions; safe to repeat. |
| `apply_exam_info` | `--file`, `--overwrite` | Fills levels, descriptions and official pages from `catalog/data/exam_info.json`; fields that already have a value are kept unless `--overwrite`. |
| `apply_data_files` | none | Runs `apply_question_edits` then `apply_exam_info` without re-importing, so changes made in the app stay. `deploy.sh edits`. |
| `process_imports` | `--once`, `--forever` | The import worker: takes messages from the `import-requests` queue (process a file, commit, bulk decision, delete, embed one question). `--forever` loops locally (compose service `import-worker`); `--once` handles one message, or up to `[imports] embed_messages_per_run` embed messages in a row, and exits (the queue-triggered extractor job). A message is deleted after the work, a message handed out twice is dropped, a crash is stored on the job. With neither flag it stops when the queue is empty. |
| `embed_questions` | `--exam`, `--batch`, `--check` | Embeds every question without a current vector (needs `FOUNDRY_ENDPOINT`, or `fake`). `--check` only reports coverage and exits with an error when a question is missing or stale. `deploy.sh embed`. |
| `similar_report` | `--exam` (required), `--top` (default 20) | Prints the nearest question pairs of an exam from the stored vectors, to calibrate the duplicate threshold; read-only. `deploy.sh similar`. |
| `convert_images` | `--exam`, `--limit`, `--dry-run`, `--revert` | Replaces pictures that are only a table, code or text by Markdown using the model, keeping the Verified status; `--dry-run` only reports, `--revert` restores the saved originals. Needs a configured model. `deploy.sh images`. |
| `archive_pdfs` | none | Copies the PDFs of existing imports and what was read from them into the import archive; safe to repeat. `deploy.sh archive`. |
| `report_exports` | `--limit` (default 15) | Prints how many PDF exports are in each state and the most common failure reasons with an example; read-only. `deploy.sh report`. |
| `backup_data` | `--target-account`, `--container`, `--keep`, `--include-exports` | Writes a backup; see [../backup/README.md](../backup/README.md). The weekly backup job and `deploy.sh backup`. |
| `restore_data` | `--source-account`, `--container`, `--backup`, `--overwrite` | Restores a backup into this system; see [../backup/README.md](../backup/README.md). `deploy.sh restore`, `redeploy`. |

## How it works

- Local start: the backend image runs `ensure_storage`, `ensure_users`, `import_exams /data --if-empty` and then the dev server, so a fresh stack has its tables, users and question bank after about a minute.
- In Azure the commands run as Container Apps jobs from the importer image. `deploy.sh run_manage_command <name> [args]` starts the importer job with the image and environment passed explicitly and the arguments in `MANAGE_ARGS`, which `backend/run_manage.sh` expands.
- The apply commands are safe to repeat and never overwrite what a person changed in the app (verified or retired questions are skipped by the question edits).

## Interfaces

Environment variables read by the commands: `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD`, `TEST_USER_USERNAME`, `TEST_USER_PASSWORD`, `TEST_USER_ROLE`, `FOUNDRY_ENDPOINT`, `FOUNDRY_API_KEY`, `BACKUP_STORAGE_ACCOUNT_NAME`, `BACKUP_STORAGE_CONNECTION_STRING`, plus the storage settings (`STORAGE_CONNECTION_STRING` or `STORAGE_ACCOUNT_NAME`).

## Tests

`backend/exams/tests/tooling/` and the area tests of each command's logic. Run `docker compose exec backend python manage.py test exams.tests.tooling --parallel 4`.

## Gotchas

- `az containerapp job start --args` rejects arguments that start with a dash, so flags such as `--check` travel in `MANAGE_ARGS`; a start with `--command` is ignored without `--image`, and an override replaces the job's whole environment.
- Job logs vanish when the replica ends and are not in Log Analytics; read them with `az containerapp job logs show` while the job runs.
- Never queue one embed message per question in a bulk operation: they share the `import-requests` queue with imports, and an upload once waited hours behind about 2,000 of them. Use `embeddings.refresh_exam` batches, as `convert_images` does.
- To clear such a backlog by hand: receive the messages, delete the `embed` ones, send the others again (never leave a real import message received once), then run `deploy.sh embed`.
- `import_exams` never deletes a deleted exam's data and skips deleted exams; a source number already used by a user submission makes it fail.
