# Admin API

## Purpose

Read-only reports for the Admin page of the app: overall statistics and an activity log of what people did. Everything else an admin does (users, catalog, deleted items, PDFs, imports) is served by the area that owns the data and only requires the admin role there.

## Where it fits

Layer `admin_api`, beside `practice`, `imports` and `exports`. It imports from `core`-level settings (`config.system_config`), `store` and `accounts` (`IsAppAdmin`) only, and is imported by `urls.py` alone.

## Files

| File | What it does |
|------|--------------|
| `urls.py` | The two routes `admin/stats/` and `admin/activity/`. |
| `stats.py` | `GET /api/admin/stats/`: user counts by role, question totals, weekly activity, top contributors and reviewers, the review queue and the providers. |
| `activity_log.py` | `GET /api/admin/activity/`: a feed of added and verified questions, imports, flags and PDF builds, newest first, each entry with a link to where it can be handled. |

## How it works

**Statistics.** Question totals come from the denormalized `Exam.counts` of the live exams. "Imported" is the total minus the questions people submitted. Submitted and verified questions come from two table scans over the whole `questions` table (`created_by ne ''` and `verified_at ne ''`), skipping questions of deleted exams. `activity` has one row per ISO week (Monday start, UTC) for the last `weeks_of_activity` weeks with the submitted and verified counts. Leaders are the top `leader_count` people by submitted or verified questions, ties broken by username. `review_queue` lists exams with unverified questions, most first.

**Activity log.** Kinds: `added` (questions people submitted, grouped per person, exam and 15-minute gap), `verified` (one entry per verified question), `import` (uploads that are not still uploading or being deleted), `flagged` (one entry per flag) and `pdfs` (builds, grouped per exam and gap). `?kind=` takes a comma list; the default is every kind except `pdfs`, because the weekly rebuild produces many. `?limit=` defaults to 60 and is capped at `[activity] max_limit` (300). Each entry has `id, kind, when, user, user_name, exam, exam_code, text, link`; the response also returns `count`, `kinds` and `default_kinds`.

## Interfaces

Both endpoints need a signed-in admin (`IsAuthenticated` and `IsAppAdmin`):

- `GET /api/admin/stats/`
- `GET /api/admin/activity/?kind=added,verified&limit=60`

Settings in `backend/config/system.toml`: `[activity] group_gap_minutes, max_limit` and `[stats] weeks_of_activity, leader_count`.

## Tests

`backend/exams/tests/admin_api/`. Run `docker compose exec backend python manage.py test exams.tests.admin_api --parallel 4`.

## Gotchas

- Both endpoints scan whole tables (questions, flags, imports, exports); they are fine for the admin page but not meant for frequent polling.
- Questions of exams that no longer exist are left out, so the numbers can differ from a raw table count.
