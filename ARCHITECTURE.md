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

---

## Iteration 2: Login, exam landing pages, user-submitted questions

**Progress:** all five phases done and verified end to end (Playwright: one question of each type submitted, unverified-hidden by default, verified in admin).

### Context
Iteration 1 (commit `4affc61`) serves 27k imported questions read-only. Now users should contribute questions through the frontend. Every submission starts as **Unverified**, is hidden by default (users see verified only unless they opt in), and an admin verifies it in Django admin. The question view gets a new front door: a per-exam landing page with admin-editable info and a link to the official exam page. Admins can also create providers and exams. The whole app is only usable when logged in; for now there is one test user (real sign-up comes later).

Decisions from the user:
- Only logged-in users can use the app at all. One test user for now, credentials in `.env` (same pattern as the admin user).
- Submitters can link an existing case study/scenario or write a new one.

### Architecture changes

#### 1. Authentication (session based)
- DRF default permission `IsAuthenticated`, `SessionAuthentication`. Only `/api/health/` and the auth endpoints are public.
- New endpoints in `backend/exams/auth_views.py`: `GET /api/auth/csrf/` (sets cookie), `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET /api/auth/me/` → `{username, is_staff}`.
- `/media/` and the new `/uploads/` are wrapped in `login_required`, so images are protected too.
- `CSRF_TRUSTED_ORIGINS=http://localhost:5173`. The frontend sends `X-CSRFToken` from the cookie on writes.
- Generalize `ensure_superuser` → `ensure_users`: admin (superuser) plus test user from `TEST_USER_USERNAME` / `TEST_USER_PASSWORD` in `.env` (and `.env.example`).
- Frontend: `AuthProvider` context (`src/auth.jsx`). With no session, every route shows `pages/Login.jsx`. The app bar shows the username and `logout`.

#### 2. Data model (`backend/exams/models.py`, migrations 0004+)
- **`Area(exam FK, name, position)`**: the exam's sections. `Question.topic` (string) is replaced by `Question.area` (FK, nullable for the 256 imported questions without a topic). A data migration creates areas from the distinct topics.
- `Exam`: add `description` (markdown, admin-edited) and `official_url` (link to the provider's exam page). The stored `question_count` is dropped and computed with `annotate()`, so counts stay right as questions are added.
- `Provider`: add `website_url` and an optional `logo` (FileField, stored in uploads). `ProviderLogo` prefers the uploaded logo, then the bundled SVG, then the initial.
- `Question`: add `created_by` (FK user, null for imported questions) and `created_at`.
- `ContextPanel`: add `markdown` (for user-written panels; imported ones keep `html`), plus `created_by`.
- Uploads: `STORAGES.default` = FileSystemStorage at `UPLOAD_ROOT=/uploads` (named Docker volume `uploads`), served at `/uploads/`. Exam data URLs (`/media/...`) stay unchanged.

#### 3. Importer (`backend/exams/importer.py`)
- Only replace imported questions (`created_by IS NULL`); user submissions survive a re-import. Keep the existing status carry-over.
- Create or get `Area` rows by name and keep areas added in the admin.
- If an imported question number collides with a user submission, fail with a clear error.

#### 4. API
- `GET /api/exams/<slug>/` adds `description`, `official_url`, `provider{website_url, logo_url}`, `areas[{id,name,count}]`, `contexts`, `type_counts`, `status_counts`, `panels[{id,kind,title}]` (for the picker). Counts respect `?verified_only=1`.
- `GET .../questions/`: `?area=<id>` (repeatable, replaces `topic`), `?context=` unchanged, `?verified_only=1` (the frontend sends it by default).
- `POST /api/exams/<slug>/questions/`: create. The server forces `status=Unverified` and `created_by=request.user`, and assigns `number = max+1` inside a transaction with `select_for_update` on the exam. Body: `type, area_id, stem, explanation, answer_text, payload, panel_id | new_panel{kind,title,markdown}`.
- `POST /api/uploads/`: image upload, checked by magic bytes (PNG, JPEG, GIF, WebP), max 5 MB, stored under a UUID name. Returns `{url}` to insert into markdown.
- **Validation** in a new `backend/exams/question_validation.py` (one function per type, errors keyed by field path):
  - multiple_choice: ≥2 non-empty choices (labels A, B, … assigned by the server); ≥1 answer, and every answer is a choice label.
  - dropdown: ≥1 blank with a unique slug id; ≥2 unique options per blank; the answer is one of the options. With a template, `{{id}}` placeholders and blanks match one-to-one. `templateMode` ∈ code|prose.
  - drag_drop: ≥2 unique items, ≥1 slot, each slot answer is one of the items, distinct answers unless `reuse`. Template placeholders match slot ids.
  - statements: ≥1 statement, columns default `["Yes","No"]`, each answer is one of the columns.
  - answer_reveal: `answer_text` required.
  - Common: stem required, area belongs to this exam, panel belongs to this exam, text length caps.

#### 5. Django admin (`backend/exams/admin.py`)
- `ProviderAdmin`: add/edit providers (name, slug prepopulated, website_url, logo).
- `ExamAdmin`: add/edit exams with `AreaInline`, slug prepopulated, description, official_url, retired. Computed question count column.
- `QuestionAdmin`: a review queue: filter `status=Unverified`, columns `created_by` and `created_at`, list-editable status. `ContextPanelAdmin`: edit markdown/html.

#### 6. Frontend routes and pages
| Route | Page |
|---|---|
| `/:provider/:exam` | **new `ExamLanding.jsx`**: code, title, Active/Retired, provider logo + link to the provider page, "official exam page ↗" (`official_url`, new tab), admin description (markdown), stats (verified/unverified, per-area counts linking into the runner pre-filtered, type breakdown), buttons **Start practicing** and **Add a question** |
| `/:provider/:exam/questions` | existing `ExamRunner.jsx` (moved). Toolbar gets `[x] verified only` (default on, URL `?unverified=1` turns it off). The filter "Areas" group uses area ids |
| `/:provider/:exam/new` | **new `QuestionEditor.jsx`** |
| any route without a session | `Login.jsx` |

Breadcrumbs, `ExamCard` and search keep linking to `/:provider/:exam`, which is now the landing page.

#### 7. Question editor (`frontend/src/components/editor/`)
- Form on the left, **live preview on the right using the existing `QuestionCard`** (with a "show answers" toggle), so what you build looks exactly like what you practice.
- Common fields: type selector, **area (required)**, stem (`MarkdownField`), explanation with links (`MarkdownField`), case study/scenario (`PanelPicker`: none / existing / write new).
- `MarkdownField`: textarea, **Insert image** button (uploads, then inserts `![](url)` at the cursor), write/preview tabs using `RichText`.
- Type editors, each a small component:
  - `ChoicesEditor`: add/remove choices, tick correct ones (multiple allowed).
  - `DropdownEditor`: layout (rows / code template / prose template). In template mode, a textarea with an **Insert dropdown** button that drops `{{blank_n}}` at the cursor; per blank, its options and the correct one.
  - `DragDropEditor`: item pool, targets (row labels or template placeholders), correct item per target, reuse toggle.
  - `StatementsEditor`: statements with Yes/No.
  - `AnswerRevealEditor`: answer as markdown with images.
- Pure logic in `src/questionDraft.js`: `emptyDraft(type)`, `draftToQuestion(draft)` (preview shape = API shape), `validateDraft(draft)` (mirrors the server rules for instant feedback). Tested with Vitest.
- On submit: POST, then redirect to the landing page with "Question #N submitted, pending verification".
- Reuse: `RichText.jsx`, `QuestionCard.jsx` + renderers, `Template.jsx` placeholder parsing, `api.js`, `useFetch.js`, the styles and tokens in `styles/base.css`.

### Delivery: one session per phase, each ends tested and committed
1. **Auth**: login API, protected API and media, `ensure_users`, Login page, AuthProvider, logout. *Check:* anonymous API → 403, login → 200, Playwright login flow.
2. **Model + admin**: Area migration (+ data migration), exam/provider fields, computed counts, importer changes, admin create/edit. *Check:* migration keeps 27,022 questions with their areas; re-import keeps a user question; admin can create a provider and an exam with areas.
3. **Landing page + verified-only filter**: new route, ExamLanding, runner moved, area-id filters. *Check:* Playwright: landing → area link → filtered runner; verified-only hides an unverified question.
4. **Submission API**: uploads, validation module, create endpoint, new panels. *Check:* Django tests for each type (valid plus one invalid case per rule), upload rejects non-images and files > 5 MB, status forced to Unverified.
5. **Editor UI**: editor components, live preview, submit. *Check:* Vitest for `questionDraft.js`; Playwright creates one question of each type (one with an uploaded image and a new case study). The question appears only with verified-only off; the admin verifies it and it then shows by default.

### Files touched (representative)
- Backend: `config/settings.py`, `config/urls.py`, `exams/models.py`, `exams/importer.py`, `exams/serializers.py`, `exams/views.py`, new `exams/auth_views.py`, `exams/question_validation.py`, `exams/uploads.py`, `management/commands/ensure_users.py`, `exams/admin.py`, `exams/tests/*`.
- Frontend: `App.jsx`, `api.js`, new `auth.jsx`, `pages/{Login,ExamLanding,QuestionEditor}.jsx`, `pages/ExamRunner.jsx`, `components/editor/*`, `questionDraft.js`, `styles/editor.css`.
- Infra/docs: `docker-compose.yml` (uploads volume, env), `.env.example`, `CLAUDE.md`, `ARCHITECTURE.md`.

### Verification (end to end)
- `docker compose exec backend python manage.py test` and `docker compose exec frontend npm test` are green after every phase.
- Playwright (scratchpad venv) after phases 1, 3 and 5 as listed above, in dark and light themes.
- After each frontend edit, check that the container's files match the ones on disk (Docker Desktop pitfall in `CLAUDE.md`).
- A commit after each phase, following the `CLAUDE.md` git rules.
