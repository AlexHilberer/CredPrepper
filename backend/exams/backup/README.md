# Backup

## Purpose

Backing up all of the app's data and restoring it into a fresh system: the Table Storage tables as compressed JSON lines, the picture containers as copies, and a manifest that lets a restore verify what it read. It is driven by two management commands, `backup_data` and `restore_data` (see [../management/README.md](../management/README.md)); in Azure a weekly Container Apps job runs the first, and `deploy/deploy.sh backup`, `restore` and `redeploy` run them by hand.

## Where it fits

Tooling on top of the layers (like `management/` and `tests/`). It imports only `store` (`clients`: the cached table, container and queue clients) and `config.system_config`. Nothing in the app imports it; only the two commands do.

## Files

| File | What it does |
|------|--------------|
| `layout.py` | What a backup holds (which tables and containers), the stamp format, and how one table row becomes a line of text and back (bytes, int64 and datetimes are tagged); `scratch_file` (a temporary path) and `sync_blobs` (uploads what the other side lacks, shared by backup and restore). |
| `target.py` | `backup_container`: the container a backup is written to or read from, in this account or another one named by account (managed identity) or connection string; `add_location_arguments` (the account and `--container` options of the two commands). |
| `export.py` | `backup`: writes every table, copies new images, writes the manifest and `latest.json`, prunes old backups. |
| `restore.py` | `restore`: reads a backup into this system, refusing a non-empty one without `overwrite` and checking row counts. |

## How it works

**Layout.** A backup is a stamped folder (`20261103T020000Z`, UTC) in the `backups` container:

- `<stamp>/tables/<name>.jsonl.gz`: one entity per line. Tagged values: `{"$b": base64}` for bytes, `{"$d": iso}` for datetimes, `{"$i64": n}` for 64-bit integers.
- `<stamp>/manifest.json`: `{format: "certprepper-backup/v1", stamp, includes_exports, tables: {name: {rows, bytes}}, images: {container: [{name, size}]}}`.
- `latest.json`: `{"backup": <stamp>}`, written after the manifest.
- `blobs/<container>/<name>`: the images, stored once for all backups. Only files that are new or changed in size are copied.

**What is in it.** Every table except `imports`, `importitems`, `exports` and the four `mcp*` OAuth tables (working data and tokens that can be rebuilt or reissued), and the images of the `media` and `uploads` containers. `--include-exports` also saves the `exports` table and the PDFs (they can be rebuilt, so they are off by default). Queues are not saved.

**Backup.** `export.backup(target, keep, include_exports)` writes each table through a temporary file, copies the new images, writes the manifest, then `latest.json`, then removes the oldest stamps beyond `keep` (default 8 from `[backup] keep` in `system.toml`); the shared images are never removed. The target is this account's `backups` container, or another account (`BACKUP_STORAGE_ACCOUNT_NAME` with the managed identity, or `BACKUP_STORAGE_CONNECTION_STRING`); a failing create of the container is ignored because the identity may lack the right to create it.

**Restore.** `restore.restore(source, backup, overwrite)` picks `latest` or a named stamp, checks the manifest format, creates missing tables and containers, then refuses unless the system is empty (no row in the `exams` table) or `overwrite` is set. Each table is upserted in transactions per partition (at most 100 rows or about 3 MB), and its row count must equal the manifest's, else the restore stops with "the backup is damaged". Then missing images are copied. A restore does not delete anything that is not in the backup.

## Interfaces

- `python manage.py backup_data [--target-account A] [--container C] [--keep N] [--include-exports]`
- `python manage.py restore_data [--source-account A] [--container C] [--backup STAMP] [--overwrite]`
- Settings: `BACKUP_STORAGE_ACCOUNT_NAME`, `BACKUP_STORAGE_CONNECTION_STRING`, `[backup] keep`.
- Azure: the job `job-certprepper-backup` (schedule `backup_schedule` in `deploy/terraform`, role on another account through `backup_storage_account_id`); `deploy.sh backup`, `restore`, `redeploy` (= `up` followed by a restore).

## Tests

`backend/exams/tests/tooling/` (needs Azurite). Run `docker compose exec backend python manage.py test exams.tests.tooling --parallel 4`.

## Gotchas

- The scheduled job exits 0, but its content was never read back in Azure because the developer login has no read role on the `backups` container.
- `restore` into a system that already has data needs `--overwrite`; a restore into a fresh system is the intended use.
- Timing on the full question bank, locally: a first backup about 90 seconds, an incremental one about 10.
