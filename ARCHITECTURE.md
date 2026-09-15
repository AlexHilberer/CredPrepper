# ExamPreparer Architecture

## Context
We have ~99 exam banks (5 providers, ~27k questions, ~5.4k images, 373 MB) as JSON in `exam_questions/<provider>/<exam>/`, plus a vanilla-JS reference renderer in `examples/` that shows how each question type should behave. Goal: a dockerized React + Django app that imports the JSON into a database and serves it to a React UI (provider → exam → questions). Open-source stack now; Azure managed services later, so keep the seams clean (DB via env URL, media via a storage path that can become Blob Storage).

The work is too big for one session, so it is split into **5 self-contained milestones**, each ending in something runnable and verified. Session 1 writes this architecture into the repo (`ARCHITECTURE.md` + fill in `CLAUDE.md`) so later sessions start from it.

## Data facts (from inspecting the files)
- Exam file `<provider>/<code>/<code>.json`: `exam_code, exam_title, provider, source_exam_url, questions[]`. Source URLs (`source_exam_url`, question `source_url`, image `source_url`) are not imported.
- Question fields (all present on every question): `number, status, topic, source_url, stemRaw, type, choices, answers, blanks, statements, columns, slots, items, template, templateMode, answerText, explanation, reuse, scenario_ref, case_study_ref`; optional `images, source_explanation_fallback, source_choice_repair, source_explanation_missing`.
- Types: multiple_choice 20 515, dropdown 3 443, drag_drop 1 902, statements 1 093, answer_reveal 69.
- `stemRaw`/`explanation`/`answerText`/choice text are **Markdown** with relative image links (`images/ms-102-q3.jpg`).
- `scenario_ref` / `case_study_ref` point to `scenarios/qN.json` / `case_studies/qN.json` = `{title, html, images[]}` (HTML, shared by several questions).
- `status` is always `"Verified"`. Retired exams are marked by a `" Retired"` suffix on `exam_title`; the importer strips it and sets `Exam.is_retired` (also editable in Django admin).
- Topic can be null (256 questions).

## Architecture

```
docker-compose.yml
├── db        postgres:16            volume pgdata
├── backend   python:3.12 Django+DRF  :8000   mounts ./exam_questions read-only at /data
└── frontend  node:20 Vite+React      :5173   proxies /api and /media → backend
```

### Backend (`backend/`, Django 5 + DRF + psycopg + dj-database-url + whitenoise-free)
- Apps: `exams`.
- Models (`exams/models.py`):
  - `Provider(slug, name)`
  - `Exam(provider FK, code, slug, title, is_retired, question_count)`
  - `ContextPanel(exam FK, kind[scenario|case_study], ref, title, html)` — unique (exam, ref); deduplicates shared case studies.
  - `Question(exam FK, number, type, status, topic, stem, explanation, answer_text, payload JSONField, panel FK null, flags JSONField)` — `payload` holds the type-specific structure (`choices, answers, blanks, statements, columns, slots, items, template, templateMode, reuse`). Keeps one table instead of one per type; the frontend already consumes that shape.
- Import: `python manage.py import_exams /data` — idempotent (`update_or_create`), one transaction per exam, rewrites relative `images/…` paths to `/media/<provider>/<exam>/images/…`. Prints counts so it can be checked against the numbers above.
- Media: Django serves `/media/` from `/data` in dev (`static()` helper). Later → Azure Blob; only `MEDIA_URL` changes.
- API (read-only, DRF):
  - `GET /api/providers/` → `[{slug, name, exam_count}]`
  - `GET /api/providers/<slug>/exams/` → `[{slug, code, title, question_count, is_retired}]`
  - `GET /api/exams/` → all exams with provider (landing search)
  - `GET /api/exams/<slug>/` → exam meta + `topics` and `contexts` with counts
  - `GET /api/exams/<slug>/questions/?page=&page_size=&topic=…&context=…` → paginated questions (page_size 1–50), panel embedded; repeated `topic`/`context` params filter (OR within, AND across)
- Config via env (`DATABASE_URL`, `DEBUG`, `ALLOWED_HOSTS`) → swaps to Azure Postgres Flexible Server later with no code change.

### Frontend (`frontend/`, Vite + React 18 + react-router + TS optional → plain JS to stay simple)
- Deps: `react-router-dom`, `marked`, `dompurify` (same as the example). Styling: plain CSS with Google-ish tokens (Roboto/Google Sans-like font, white cards, soft shadows, blue `#1a73e8` primary, green/red result highlights) — no UI framework.
- Routes:
  - `/` — provider cards
  - `/:provider` — exam grid with code, title, question count, Active/Retired chip
  - `/:provider/:exam` — question runner
- Question runner:
  - Toolbar: questions-per-page selector (1/5/10/25), pagination, "Show answers immediately" toggle (default off).
  - `QuestionCard` → header (number, topic, type chip, status badge), collapsible `ContextPanel` (`<details>` closed by default for both case study and scenario), Markdown stem with images, type renderer, Check / Reveal buttons, feedback + explanation.
  - Default behaviour: solution revealed **after the user answers & clicks Check** (correct options turn green, wrong picks red); "Reveal" always available.
  - One component per type, ported from `examples/app.js`: `MultipleChoice` (radio vs checkbox by `answers.length`), `Dropdown` (template with inline selects or label rows), `DragDrop` (pool + drop slots, `reuse` rule, select fallback), `Statements` (Yes/No table), `AnswerReveal`.
  - `Markdown` component = marked + DOMPurify, links open in new tab.

### Files layout
```
docker-compose.yml  .env.example  ARCHITECTURE.md
backend/  Dockerfile requirements.txt manage.py config/ exams/{models,serializers,views,urls,admin}.py exams/management/commands/import_exams.py exams/tests/
frontend/ Dockerfile package.json vite.config.js src/{api.js,App.jsx,pages/,components/,components/questions/,styles/}
```

## Milestones (one session each)

0. ~~Rename `calaude.md` → `CLAUDE.md`~~ (done).

**Status:** milestones 1–5 implemented. Additions inspired by examcademy.com: landing page with exam search and stats strip (internal tool, no marketing sections); one Filter menu with Areas and Question type checkboxes (default all); numbered pagination with a "Questions x–y of n" summary; default 25 per page; extra endpoint `GET /api/exams/` (all exams with provider) and `question_count` on providers.
1. **Skeleton + architecture doc** — write `ARCHITECTURE.md`, fill `CLAUDE.md` (stack, commands, architecture table); docker-compose with db/backend/frontend; Django project boots, Vite "hello" page proxies `/api/health/`.
   *Verify:* `docker compose up --build` → `curl localhost:8000/api/health/` 200, `localhost:5173` renders.
2. **Models + importer** — models, migrations, `import_exams`, admin, tests on a tiny fixture bank.
   *Verify:* `docker compose exec backend python manage.py import_exams /data` → 99 exams / 27 022 questions; rerun = no duplicates; `manage.py test`.
3. **REST API + media** — serializers, viewsets, pagination, image URL rewriting, API tests.
   *Verify:* curl each endpoint; open an image URL from a question payload.
4. **Frontend pages + question types** — routing, provider/exam pages, runner, all 5 renderers, check/reveal logic.
   *Verify:* walk az-900 (images, answer_reveal), mb-330 (dropdown, drag_drop + case study), az-120 (statements); Vitest for grading functions.
5. **Polish** — Google-like styling, per-page selector, collapse defaults, loading/error states, responsive layout, Active/Retired chips.
   *Verify:* manual pass in browser at desktop + phone width.

## Open choices (defaults chosen, easy to change)
- Django (not Flask): admin for retired flag + ORM/migrations for free.
- Plain JS React (not TS) to match "nothing fancy".
- No auth / progress tracking in iteration 1.
- `CLAUDE.md` forbids AI trailers in commits; that is followed. No git repo exists, so no commits until you `git init`.
