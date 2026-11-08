# catalog

## Purpose

Providers, exams and their areas: the lists and detail pages the home screen and exam landing page show, the admin endpoints that create and edit providers and exams, the area editor, and the checked-in descriptions, official pages and levels of the exams.

## Where it fits

Fifth layer of `backend/exams/`. It may import `core`, `store` and `accounts` (permissions), and `exams.store.records` for the dataclasses. `questions`, `practice`, `imports`, `exports`, `assistants` and the management commands import it (mostly `lookups.load_exam` and the serializers). Its routes are in `urls.py`, included by `exams/urls.py`.

## Files

| File | What it does |
|------|--------------|
| `admin_serializers.py` | Validation and creation of providers (name, website, logo), exams (provider, code, title, description, official page, areas), exam edits and a provider's ordered levels. |
| `area_views.py` | `GET` and `PUT` of an exam's areas and `POST` to give one question an area. |
| `exam_info.py` | Reads `data/exam_info.json` and fills provider levels and exam level, official page and description. |
| `lookups.py` | `load_exam(slug)`: the exam or a 404. |
| `serializers.py` | The API shapes of providers, exams and the exam detail (areas, contexts, type and status counts, panels). |
| `urls.py` | The routes of this area, including the public health check. |
| `views.py` | Health, provider and exam lists, provider levels, exam detail, edit and delete. |
| `data/` | `exam_info.json`: per provider the ordered `levels`, per exam (132 entries) `level`, an https `official_url` and a Markdown `description` with a **Skills measured** list where the official outline is published. |

## How it works

- **Lists and detail.** `GET /api/providers/` returns every provider with exam and question counts, `GET /api/exams/` every exam with its provider name, `GET /api/exams/<slug>/` the detail. The detail scans the exam's light question rows once and derives area counts (an extra entry with id `"none"` for questions without an area), context counts (`case_study`, `scenario`, `none`), type counts and status counts; `verified_only=1` scopes the counts to verified questions. Counts of an exam are denormalized in `Exam.counts`, kept fresh by `store.lifecycle.recount`.
- **Who may do what.** Anyone signed in reads. Creating a provider or exam, editing a provider's levels, retiring an exam (`is_retired`) and deleting are admin-only. Other edits of an exam (description, official page, level) need an admin or a maintainer of that exam. Deletes are soft (`lifecycle.soft_delete_exam` and `soft_delete_provider`); restoring and purging live in the admin area.
- **Slugs.** A provider's slug is the slugified name, an exam's the slugified code. A code is refused when it exists, also when a deleted exam still holds it (an admin must restore or purge it first).
- **Areas.** An exam keeps `areas` as `[{id, name, position}]`; ids are numbers per exam taken from a counter (`take_area_id`), never reused. `PUT /api/exams/<slug>/areas/` takes the whole ordered list: known ids are kept (a rename), entries without an id are new, names must be distinct. Maintainers of the exam and admins may rename, add and reorder; only admins may remove an area, and the questions of a removed area (deleted ones too) get area 0 ("none"). `POST /api/exams/<slug>/questions/area/` `{number, area_id}` sets one question's area without changing its review status.
- **Levels.** A provider has an ordered list of `levels` in its own words (at most 8, each up to 40 characters, distinct). `PATCH /api/providers/<slug>/` `{levels: [{name, was?}]}` renames a level (`was` names the old one so its exams follow); a removed level moves its exams to "no level". An exam's `level` must be one of its provider's levels.
- **Exam info.** `apply_info` (run by `import_exams`, `apply_data_files` and `manage.py apply_exam_info`) sets provider levels only when the provider has none, and each exam's `description`, `official_url` and `level` only when empty, so edits made in the app win; `--overwrite` replaces. It checks the https address and that the level exists. Entries for unknown exams are skipped with a message.

## Interfaces

- Endpoints under `/api/`: `GET health/` (public, returns `{status, build}`), `GET` and `POST providers/`, `PATCH` and `DELETE providers/<slug>/`, `GET providers/<slug>/exams/`, `GET` and `POST exams/`, `GET`, `PATCH` and `DELETE exams/<slug>/`, `GET` and `PUT exams/<slug>/areas/`, `POST exams/<slug>/questions/area/`.
- Tables (through `store`): `providers`, `exams`. Provider logos go to the `uploads` container under `providers/`.
- The health `build` value comes from `exams/build_info.py`, written by `deploy.sh api`; locally it is `dev`.

## Tests

`backend/exams/tests/catalog/` (API, admin endpoints, areas, exam detail, exam info, consistency of the data file).

```
docker compose exec backend python manage.py test --parallel 4 exams.tests.catalog
```

## Gotchas

- Retired exams are marked in the source data only by a " Retired" suffix on the exam title (9 Microsoft exams); the importer strips it and sets `is_retired` but never clears it, so a toggle made in the admin page survives re-imports.
- Several question banks follow older outlines than the official pages, so area names can differ from the weighting in the description. Snowflake and ISTQB publish no weighting that could be copied, so those descriptions lack a Skills measured list.
- Provider levels and exam info only fill empty fields; to change a checked-in value that someone already edited in the app, use `--overwrite` deliberately.
