# Admin API

## Purpose

Reports for the Admin page of the app (overall statistics, an activity log of what people did) and the backup list with a button that queues a backup. Everything else an admin does (users, catalog, deleted items, PDFs, imports) is served by the area that owns the data and only requires the admin role there.

## Where it fits

Layer `admin_api`, beside `practice`, `imports` and `exports`. It imports from `core`-level settings (`config.system_config`), `store` and `accounts` (`IsAppAdmin`) only, and is imported by `urls.py` alone.

## Files

| File | What it does |
|------|--------------|
| `urls.py` | The routes `admin/stats/`, `admin/activity/` and `admin/backups/`. |
| `backups.py` | `GET /api/admin/backups/` lists the newest 50 archives from the blob listing (metadata only, nothing downloaded: `{stamp, created_at, size, rows, tables, images, bytes, includes_exports, tier}`), the newest request record (with `archive_missing` true when its stamp no longer exists), `schedule` (`BACKUP_SCHEDULE_TEXT`, default "Saturdays at 03:00 UTC") and `target` (`BACKUP_STORAGE_ACCOUNT_NAME` or "this storage account"); a missing container lists as empty (reads never create it); an unreadable one gives `backups: []` and an `error` text, never a 500. `DELETE /api/admin/backups/<stamp>/` removes an archive (204; 404 for a bad stamp or one that does not exist; 403 `This identity may not delete backups in that storage account.` when the identity lacks write access). `GET /api/admin/backups/<stamp>/download/` streams the zip (attachment, `application/zip`; 404 when missing; 409 `{"detail": "This backup is in the Archive tier and has to be rehydrated first."}` for the Archive tier). `POST` (body `{"include_exports": false}`) answers 409 while a request is queued or running and younger than `[backup] request_stale_seconds` (2 h); the check is an atomic claim of the table row `lock/open` (insert, or etag-guarded takeover of a finished or stale holder), so two simultaneous POSTs queue one message. Otherwise it stores a `queued` record and a message `{"id"}` in `backup-requests` and answers 202 `{request}`; `run_backup_request` does the work. |
| `stats.py` | `GET /api/admin/stats/`: user counts by role, question totals, weekly activity, top contributors and reviewers, the review queue and the providers. |
| `activity_log.py` | `GET /api/admin/activity/`: a feed of added and verified questions, imports, flags and PDF builds, newest first, each entry with a link to where it can be handled. |

## How it works

**Statistics.** Question totals come from the denormalized `Exam.counts` of the live exams. "Imported" is the total minus the questions people submitted. Submitted and verified questions come from two table scans over the whole `questions` table (`created_by ne ''` and `verified_at ne ''`), skipping questions of deleted exams. `activity` has one row per ISO week (Monday start, UTC) for the last `weeks_of_activity` weeks with the submitted and verified counts. Leaders are the top `leader_count` people by submitted or verified questions, ties broken by username. `review_queue` lists exams with unverified questions, most first.

**Activity log.** Kinds: `added` (questions people submitted, grouped per person, exam and 15-minute gap), `verified` (one entry per verified question), `import` (uploads that are not still uploading or being deleted), `flagged` (one entry per flag) and `pdfs` (builds, grouped per exam and gap). `?kind=` takes a comma list; the default is every kind except `pdfs`, because the weekly rebuild produces many. `?limit=` defaults to 60 and is capped at `[activity] max_limit` (300). Each entry has `id, kind, when, user, user_name, exam, exam_code, text, link`; the response also returns `count`, `kinds` and `default_kinds`.

## Interfaces

Both endpoints need a signed-in admin (`IsAuthenticated` and `IsAppAdmin`):

- `GET /api/admin/stats/`
- `GET /api/admin/activity/?kind=added,verified&limit=60`
- `GET`, `POST /api/admin/backups/`, `DELETE /api/admin/backups/<stamp>/`, `GET /api/admin/backups/<stamp>/download/`

Settings in `backend/config/system.toml`: `[activity] group_gap_minutes, max_limit` and `[stats] weeks_of_activity, leader_count`.

## Tests

`backend/exams/tests/admin_api/`. Run `docker compose exec backend python manage.py test exams.tests.admin_api --parallel 4`.

## Gotchas

- Both endpoints scan whole tables (questions, flags, imports, exports); they are fine for the admin page but not meant for frequent polling.
- Questions of exams that no longer exist are left out, so the numbers can differ from a raw table count.
