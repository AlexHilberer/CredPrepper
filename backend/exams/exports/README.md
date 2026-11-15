# Exports

## Purpose

The API side of PDF export. Learners download pre-built PDFs of an exam (questions only, with solutions, with solutions and explanations); this package decides which PDFs an exam offers, tracks their state, and queues builds for the PDF worker. It does not render anything itself.

## Where it fits

Layer `exports`, beside `practice`, `imports` and `admin_api`, above `questions` and `catalog`. It imports from `core`, `store`, `accounts` and `catalog`. It is imported by `urls.py` and by `media/blobs.py` (the PDF download names the file from the record's options with `variants.file_label`). The worker that builds the PDF is a separate program in `/exporter`; the two only meet through the `export-requests` queue, the `exports` table and the `exports` blob container.

## Files

| File | What it does |
|------|--------------|
| `urls.py` | Routes of the per-exam PDF list and refresh and of the admin overview and refresh. |
| `variants.py` | Option defaults and validation (`normalize`), the cache key (`key_of`), the state of a PDF (`state_of`), queueing a build (`request_export`), the variants an exam offers (`variants_for`), `normalized` / `variant_key` of a variant, `file_fields` (key, state, file time and link), `queue_exports` (force-build every variant of an exam, or only the stale ones), file labels and `variant_status`. |
| `views.py` | The four endpoints over `variants.py`. |

## How it works

```mermaid
flowchart LR
  A[POST exports] --> B[request_export]
  B --> C[(exports table: queued)]
  B --> D[[export-requests queue]]
  D --> E[PDF worker]
  E --> F[(exports container: PDF)]
  E --> G[(exports table: ready or failed)]
  H[GET exports] --> G
```

**Identity.** A PDF is identified by `key_of(options)`: the first 16 hex characters of the SHA-1 of the sorted, normalized options. `normalize` fills defaults (`solutions` false, `explanations` true, `unverified` false, `order` area, `case_studies` appendix, `scenarios` inline, empty `area`, `context` and `type` filters) and validates them; `explanations` is forced off when `solutions` is off. Two requests that mean the same thing therefore share one file at `<provider>/<exam>/<key>.pdf`.

**Variants.** `variants_for(exam)` crosses the three content variants with the placements of the panel kinds the exam actually has (`exam.counts` has `case_study` and `scenario`): appendix or inline for case studies, inline or appendix for scenarios. An exam without panels has 3 PDFs, one with both kinds has 12. `variants_for(exam, True)` gives the same list with `unverified: true`; those are never pre-built and not in the weekly rebuild.

**States** (`state_of`): `missing` (no record, or a queued or building request older than 2 hours), `building` (queued or building), `failed` (the worker stored an error of up to 2,000 characters), `ready` (the stored `source_version` equals `exam.version`) and `outdated` (a file exists but the exam changed since; it is still downloadable). `Exam.version` changes on every content write (`lifecycle.recount`), which is what outdates PDFs.

**Who may build.** Any signed-in user may request an unverified variant (queued once, rebuilt when outdated). Only admins may build the ready-made variants, refresh all of an exam, or run the admin refresh; others get a 403 for a ready-made key and a 400 for an unknown key.

**Hand-over.** `request_export` writes an `ExportRecord` (status `queued`, keeping the previous file's version, time and size so an old PDF stays downloadable) and sends `{exam, provider, key, options, requested_at}` to the queue. If sending fails the record becomes `failed` with "Could not queue the build". Unless forced, a `ready` or `building` PDF is not queued again. The worker takes the message, reads the exam through the API, builds the PDF, stores it and updates the record.

## Interfaces

All under `/api/`, signed in. A build request by a non-admin counts against the daily `export_builds` quota (429 when used up):

- `GET exams/<slug>/exports/` (`?unverified=1`): `{variants: [{key, content, label, case_studies, scenarios, state, options, error, generated_at, size, url}]}`
- `POST exams/<slug>/exports/` `{key}`: queues one build, 202
- `POST exams/<slug>/exports/refresh/` (admin): rebuilds every ready-made variant of the exam
- `GET admin/exports/` (admin): every exam with its variants
- `POST admin/exports/refresh/` (admin) `{mode: outdated|all, exam?}`: `outdated` queues missing, outdated and failed ones, `all` everything; returns `{queued}`. The weekly job uses it.
- Download: `/api/exports/<provider>/<exam>/<key>.pdf` (served by `media`).

Table `exports` (partition = exam slug, row = key); queue `export-requests`; blob container `exports`.

## Tests

`backend/exams/tests/exports/`. Run `docker compose exec backend python manage.py test exams.tests.exports --parallel 4`.

## Gotchas

- A rebuild of all PDFs is expensive (about 675 PDFs at 60 to 120 seconds each on the worker), so prefer `mode: outdated`.
- A stuck request does not block forever: after 2 hours it counts as `missing` and can be queued again.
- Two admins asking for the same ready-made PDF force two builds; only non-admin requests are deduplicated.
