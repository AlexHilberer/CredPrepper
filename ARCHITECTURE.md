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

---

## Iteration 3: Roles, maintainers, review queue, admin panel, simpler editor

**Progress:** all four steps done and verified end to end (Playwright: permission matrix with a regular user, review/verify flow, panel creation, every question type via type cards, paste/drop uploads, phone widths).

### Context
Iteration 2 (commits `e473a0d`…`ea905b0`) lets any logged-in user add questions, but only the Django admin can edit exams or verify questions, and the editor feels cramped. Now:
- **Roles**: user, maintainer, admin. An admin assigns maintainers to specific exams.
- **Maintainers** (for their exams): edit the exam description and official link, delete questions, edit and verify questions on a dedicated **review page**. The question records who verified it.
- **Admins**: everything a maintainer can do, on every exam, plus an in-app **panel** to create providers and exams and to assign roles and maintainers.
- **Everyone** can add questions. A question can be edited by its **creator while it is unverified**, or by a **maintainer of its exam** at any time. **Any edit sets it back to Unverified.**
- For now the test user is an **admin**, so it can do everything.
- The question editor becomes much roomier and simpler (user choice: a wide form, with the preview opening on demand).
- Everything editable is saved in the database.

### Data model (`backend/exams/models.py`, migration 0007)
- `Profile(user OneToOne, role: user|maintainer|admin)`. Created by a `post_save` signal on User; existing users are backfilled in the migration. Django superusers count as admin.
- `Exam.maintainers` (M2M → User, blank).
- `Question`: add `verified_by` (FK user, null), `verified_at`, `updated_by`, `updated_at`. Imported questions keep `verified_by=None` ("verified at import").
- `ensure_users`: new `TEST_USER_ROLE` (default `admin`) in `.env` / `.env.example`.

### Permissions (`backend/exams/permissions.py`, the single place for the rules)
- `can_maintain(user, exam)`: the user is an admin (role or superuser), or is a maintainer and is listed in `exam.maintainers`.
- `can_edit_question(user, question)`: `can_maintain(user, question.exam)`, or (`question.created_by == user` and the status is Unverified).
- `can_delete_question` = `can_verify_question` = `can_maintain`.
- `is_admin(user)`: for the panel endpoints.

### API
- `GET /api/auth/me/` → `{username, role, is_admin, maintained_exams: [slug…]}`.
- `GET /api/exams/<slug>/` adds `can_maintain`.
- Questions are addressed by id: `GET/PATCH/DELETE /api/questions/<id>/` and `POST /api/questions/<id>/verify/`.
  - PATCH reuses `validate_submission` from `question_validation.py`. It saves the content, sets `status=Unverified`, `updated_by`/`updated_at`, and clears `verified_by`. A new case study in the PATCH body is created the same way as in `create_submission` (`submissions.py`; refactor a shared `save_question` helper).
  - Verify sets `status=Verified`, `verified_by`, `verified_at`.
- `QuestionSerializer` adds `id`, `created_by`, `verified_by` (usernames), `verified_at`, and per-request `can_edit` / `can_delete` / `can_verify` flags.
- `PATCH /api/exams/<slug>/` (maintainer): `description`, `official_url` (validated URL).
- `GET /api/review/?exam=<slug>&page=` (maintainer): unverified questions from the exams the user maintains (all exams for admins), oldest first, with exam code/slug per question and per-exam counts for a filter.
- Admin only:
  - `POST /api/providers/` (name, website_url, optional logo upload reusing the PNG/JPEG/GIF/WebP checks in `uploads.py`; no SVG, since it can carry scripts).
  - `POST /api/exams/` (provider, code, title, description, official_url, areas[]).
  - `GET /api/users/`.
  - `PATCH /api/users/<id>/` (role, maintained exam slugs).
- Django admin: Profile inline on User, `filter_horizontal` for `Exam.maintainers`, and `verified_by` / `updated_by` columns on questions.

### Frontend
- `auth.jsx` exposes `role`, `isAdmin`, `maintainedExams`. A small `permissions.js` mirrors the rules for showing and hiding buttons; the server enforces them.
- **QuestionCard footer**: `added by X`, `verified by Y on <date>` (or `verified at import`), plus action links: **edit** (if `can_edit`) and **delete** (if `can_delete`, with a confirm dialog). After a delete, the list refetches.
- **Edit route** `/:provider/:exam/questions/:id/edit`: the same editor, prefilled via a new `questionToDraft(question)` in `questionDraft.js` (the inverse of `draftToSubmission`, unit-tested round trip). The banner says "saving sends this question back to review". From the review page it also offers **save & verify** to maintainers.
- **Exam landing**: maintainers get **edit** on the "about" panel (inline Markdown editor) and the official link (input). Saved through PATCH.
- **Review page** `/review` (app-bar link `review (N)` for maintainers): an exam filter, then the unverified questions shown as answer-revealed `QuestionCard`s with **verify**, **edit** and **delete** buttons. Verified ones drop out of the list.
- **Admin panel** `/panel` (app-bar link for admins), with three sections:
  1. New provider (name, website, logo).
  2. New exam (provider, code, title, official link, description, area list with add/remove/reorder).
  3. Users: role select per user, plus the exams they maintain (searchable multi-select). The success view links to the new exam's landing page.
- **Editor overhaul** (`pages/QuestionEditor.jsx`, `components/editor/*`, `styles/editor.css`):
  - Full-width page (editor container up to ~1400px). The form is a single wide column with generous spacing and taller textareas.
  - Step 1 is **type cards**: five large cards with an icon, name and one-line explanation ("Multiple choice: pick one or more answers") instead of a select. Area sits right below as a big select.
  - Sections in a natural order: Question → Answers (type editor) → Explanation → Case study (collapsed "optional" section).
  - **Paste or drag screenshots** straight into any Markdown field: it uploads and inserts the image at the cursor. The "+ image" button stays.
  - **Preview drawer**: a "preview" button in a sticky bottom action bar opens a right-side drawer with the live `QuestionCard`. The bar also holds **submit/save** and **cancel**, so they're always reachable.
  - Clearer copy: inline examples and placeholders in each type editor; errors scroll the first problem into view.

### Delivery (each step tested and committed)
1. **Backend roles and permissions**: models + migration, permissions module, me/exam detail flags, question detail/edit/delete/verify, exam PATCH, review endpoint, Django admin. *Check:* a Django test matrix of user / creator / maintainer-of-exam / maintainer-of-other-exam / admin × view/edit-unverified/edit-verified/delete/verify/exam PATCH/review; any edit resets to Unverified; verify records the user.
2. **Admin panel API + UI**: provider/exam creation, user roles and maintainers, the `/panel` page. *Check:* Django tests (non-admin → 403, exam with areas created, role and maintainer update); Playwright: tester creates a provider and an exam with areas, opens its landing page, adds a question.
3. **Question card actions, edit route, landing edits, review page**. *Check:* Vitest round trip `questionToDraft` ↔ `draftToSubmission`; Playwright: a regular user (temporary account created in the test) sees no edit on verified questions but can edit their own unverified one. The admin edits a verified question, it drops to unverified, verifies it on `/review`, and the card shows "verified by tester". The landing description edit survives a reload.
4. **Editor overhaul**. *Check:* Playwright: add a question of each type via the type cards; paste a PNG from the clipboard into the question text and see it uploaded and inserted; the preview drawer opens and closes; screenshots in both themes at 1400px and phone width.

### Verification (overall)
- `docker compose exec backend python manage.py test`, `docker compose exec frontend npm test`, and `vite build` green after every step.
- Playwright scripts in the scratchpad (existing `common.py` login helpers); clean up all test data afterwards.
- Check the container's files match the ones on disk after edits (Docker Desktop pitfall). Update `CLAUDE.md` and `ARCHITECTURE.md` and commit per step following the `CLAUDE.md` git rules.

---

## PDF export service

**Progress:** done and verified (pytest incl. page-break check, real exports of MB-330/AZ-104/PCA with 0 overflowing pages, Playwright download flow). Fonts: Inter + JetBrains Mono (IBM Plex is not packaged in Debian 13).

### Context
Users want to take questions offline. Add a separate **exporter service**: an HTTP API that takes provider + exam plus filters and returns a professional, LaTeX-typeset PDF. Users choose:
- with or without solutions (a solution is always its own separate box under the question)
- whether to include unverified questions
- the same filters as the runner: areas, case studies / scenarios / standalone, plus question type
- order: by area, or random

The export is started from each exam (landing page and question runner). Hard rule: **a question never splits across a page break.**

User decisions:
- The solution box goes directly under each question, inside the same unbreakable block.
- Case studies get their own section, printed once right before the first question that uses it. Questions reference it as "Case study: Contoso, p. 12".
- The user chooses the order: grouped by area (one chapter per area, plus a table of contents) or random (shuffled; a seed is printed on the title page so the same order can be reproduced).

### Architecture
```
browser ──/export/…──▶ exporter (FastAPI, :8001, internal only via Vite proxy)
                          │  forwards the user's session cookie
                          ▼
                       backend (Django API) ── questions, case studies, /media + /uploads images
```
- The new `exporter/` service (Python 3.12, FastAPI, Jinja2, **pandoc**, **LuaLaTeX** from TeX Live, IBM Plex fonts) has its own Dockerfile and runs in `docker-compose.yml`. No port is published; the Vite proxy forwards `/export`.
- **No duplicated auth or permission logic.** The exporter calls the Django API with the **user's cookie**, so Django enforces login and verified/unverified visibility. A logged-out request gets 403 from Django, which the exporter passes through as 401.
- Endpoint: `GET /export/{provider}/{exam}.pdf` with these parameters:
  - `solutions=0|1`, `explanations=0|1` (only with solutions)
  - `unverified=0|1`
  - `area=<id>…`, `context=case_study|scenario|none…`, `type=<question type>…`
  - `order=area|random`, `seed=<int>` (random)
  - It returns `application/pdf` named `AZ-104_questions_2026-10-30.pdf`. If nothing matches it returns 400 with a message. An unknown provider/exam pair returns 404, checked against the exam's provider.
- Backend change: add a repeatable `?type=` filter to `ExamQuestionList` (`backend/exams/views.py`), validated against `Question.Type` and tested. Everything else reuses the existing endpoints: `GET /api/exams/<slug>/` and `GET /api/exams/<slug>/questions/` (paged in 50s, `verified_only`, `area`, `context`).

### Exporter internals (`exporter/app/`, each file < 300 lines)
- `main.py`: FastAPI app, parameter validation, response streaming, `/health`.
- `fetch.py`: an httpx client to `BACKEND_URL` (env) that forwards the cookie. Fetches the exam detail and all question pages. Downloads every referenced image (`/media/…`, `/uploads/…`) into a temp dir, converts WebP/GIF to PNG with Pillow, and caps the count and size.
- `convert.py`: Markdown and HTML (case studies) to LaTeX with **one pandoc call per format per export**. Each fragment is wrapped in a fenced div / `<div id>`, and a small Lua filter (`fragments.lua`) turns the divs into raw-LaTeX start/end markers, so the output splits back per fragment. Image links are rewritten to the downloaded local files, and all plain strings (choices, options, labels) get a tested `latex_escape`.
- `render.py`: builds the ordered document model: area chapters or a shuffled list, and case studies placed before their first referencing question with page references via `\label` / `\pageref`. Renders the Jinja2 templates with LaTeX-safe delimiters.
- `compile.py`: runs `lualatex` twice (for TOC and page references) in a temp dir with a timeout. On failure it raises a clean 500 with the LaTeX log tail in the server log only.
- `templates/`:
  - `document.tex.j2`: KOMA-Script `scrartcl` on A4. IBM Plex Sans/Serif/Mono via `fontspec`. Amber accent used sparingly. `scrlayer-scrpage` headers (exam code, title) and footers ("page x of y").
  - The title page has the provider logo, exam code and title, a summary of the chosen filters, question count, date and seed.
  - A TOC for area order.
- **Question layout**: each question is one **unbreakable `tcolorbox`** with a header line (`Question 17 · Multiple choice · Area · verified/unverified`), the case-study reference, and the stem with images capped at `width=\linewidth, height=0.38\textheight, keepaspectratio`. Then by type:
  - **Multiple choice**: lettered choices with empty check boxes, plus "Choose two" when there are several answers.
  - **Dropdown**: code templates render in a monospaced listing with numbered boxes `[1]` in place of the dropdowns, followed by option lists "[1] create · delete". Row layout renders as a table of label → options.
  - **Drag and drop**: an item pool as framed tags, plus numbered targets with blank lines (or numbered boxes inside the template).
  - **Yes/No**: a statements table with empty boxes per column.
  - **Hotspot**: the stem and exhibit.
  - **Solution box** (separate, green-tinted, still inside the unbreakable question block): correct letters, filled-in dropdowns or targets, a ticked statement table, or the hotspot answer, plus the explanation if selected.
- **Never split**: unbreakable boxes. When a question alone is taller than a page (rare, e.g. huge exhibits), Python's size estimate (text length + image count) switches that one box to `breakable` so LaTeX doesn't fail or overflow.
- **Case-study section** (breakable): a full-width titled box with the HTML-converted content, always starting on a fresh page.

### Frontend
- A new `components/ExportDialog.jsx` modal opened by an **export pdf** button on the exam landing page and in the runner toolbar. It contains:
  - checkboxes: include solutions → include explanations; include unverified
  - area, context and type checkbox groups (reusing `filters.js` rules and labels from `questionTypes.js`), prefilled from the runner's current filters
  - order: by area / random
  - a live "N questions" count from `GET /api/exams/<slug>/questions/?page_size=1&…`
- Download via `fetch` → blob → `a[download]`, with a spinner and an "exporting… large exams take up to a minute" message, plus an error display.
- `vite.config.js`: proxy `/export` → `http://exporter:8001` (long timeout).

### Tests
- **Exporter (pytest, run in its container)**:
  - `latex_escape` and fragment splitting.
  - Each question type renders and **compiles** (fixture questions, including unicode, code, an image and a case study).
  - Filter parameters are forwarded to the backend (mocked httpx).
  - Random order is reproducible with a seed.
  - The not-logged-in path returns 401.
  - **Page-break check**: compile a fixture with many mixed questions, then use `pdftotext -layout` per page to assert each question's start marker and its last line (solution end) land on the same page.
- **Backend**: a Django test for the `type` filter.
- **Frontend**: a Vitest for the export-URL builder (`exportUrl(params)`).

### Delivery (each step tested and committed)
1. Exporter skeleton: Dockerfile (TeX Live LuaLaTeX + latex-extra + fonts-ibm-plex + pandoc), compose service, Vite proxy, `/health`, backend `type` filter.
2. Fetch + convert + render + compile pipeline with templates for all five types, the solution boxes, the case-study section, area/random order and the title page; pytest incl. the page-break check.
3. Export dialog in the frontend; end-to-end in Playwright as `tester`. Export MB-330 with and without solutions, case studies only, and random order. Check the downloaded PDF with `pdfinfo`/`pdftotext` (counts, solution text present or absent, no question split), and view rendered pages as PNG (`pdftoppm`) to check the visual quality.

### Verification
- `docker compose exec exporter pytest`, `docker compose exec backend python manage.py test`, `docker compose exec frontend npm test`, and `vite build` are all green.
- Visual review of the rendered pages (title page, an area chapter, every question type with and without solutions, a case study, light and long content) via `pdftoppm` PNGs before committing.
- A large exam (AZ-104, 593 questions) exports within a reasonable time. I'll record the measured duration in `CLAUDE.md`.
- Update `CLAUDE.md` (exporter service, commands, pitfalls) and `ARCHITECTURE.md`. Commit per step following the `CLAUDE.md` git rules; the Docker Desktop sync check applies to edits in `exporter/` as well.


---

## Iteration 5: Azure Table and Blob Storage (supersedes the PostgreSQL parts above)

The relational layer (Django models, migrations, Django auth and sessions) was replaced because the Azure free SQL tier sleeps after 15 minutes and allows only ~55 awake hours a month, while Table Storage costs pennies. The JSON API and the frontend are unchanged except that question and panel ids are strings.

- **Tables** (`backend/exams/store/`): `providers`, `exams` (areas and denormalized question counts embedded), `panels` (partition = exam), `questions` (partition = exam, row = zero-padded number), `users`. Every record is stored as a JSON document in chunked string properties (`d00`, `d01`, …; 32K characters each, 480K maximum) plus a few light columns on questions (`status`, `type`, `area_id`, `panel_kind`, `created_by`, `verified_at`, …) that queries can select without downloading the documents.
- **Reads:** an exam's question list scans its partition's light columns, filters and pages in Python, then fetches only the page's documents. Exam counts come from the denormalized `Exam.counts`, refreshed by `catalog.recount` after writes. The Admin statistics use server-side filtered scans.
- **Blobs:** `media` (exam source images, written by the importer) and `uploads` (user images, provider logos), streamed to signed-in users by `blobs.py`.
- **Auth:** `accounts.py` (signed-cookie sessions, `UserMiddleware`, password hashes for local users) and `entra.py` (Microsoft sign-in, user id = Entra object id). `AUTH_MODE` is `local`, `entra` or `both`.
- **Local:** Azurite in `docker-compose.yml` emulates tables and blobs; tests use a fresh prefix per test.
- **Azure:** one resource group (`deploy/terraform`): storage account (tables + blobs + queue, Entra-only access), Static Web App + Flex Function for the app, Container Apps jobs for PDFs and imports, Container Registry, Key Vault, Application Insights. Data is imported once from a dev machine with `import_exams`.
- **PDF exports** are built in the background: the site queues a request on a Storage Queue, a worker job builds it and stores the PDF in the `exports` blob container, and downloads stream from there. Users can only download PDFs that were built ahead of time (content variant × case-study/scenario placement, only where the exam has those kinds). An exam's `version` changes with its content, which marks its PDFs outdated on the Admin page; only admins build or rebuild, and a weekly job (Sunday 02:00 UTC) rebuilds everything.


---

## Iteration 6: Static Web Apps hosting

The frontend is a Standard Static Web App that signs people in itself (custom Entra provider, tenant-restricted) and proxies `/api` to a Flex Consumption Function running Django. Static Web Apps drops `Set-Cookie` from API responses, so the API runs in `AUTH_MODE=swa`: identity comes from the `x-ms-client-principal` header, state-changing requests need an `X-Requested-With: CertPrepper` header instead of CSRF tokens, and there are no sessions. Storage is reachable over its public endpoint only with Entra tokens (shared keys off); no virtual network. Background work (PDF builds, nightly rebuild, data import) runs as Container Apps jobs.

## Iteration 7: Pre-built PDFs, progress tracking, exam mode

- **PDFs.** Users only download PDFs built ahead of time: each content variant (questions, solutions, solutions + explanations) crossed with case-study and scenario placement, for the panel kinds the exam has (`exports.variants_for`). Admins build and rebuild on the Admin page; a weekly job (Sunday 02:00 UTC) rebuilds everything, one exam per request.
- **Progress.** Table `progress` per user and exam; the runner reports each graded check, the landing page shows progress, Continue and Reset. Preference `track_progress` turns it off (it also stops saving exam attempts).
- **Review problems.** The Review page has a Problems tab for questions that need a look (no area, reveal-only answers); a reviewer can fix them or accept them as they are (`Question.accepted`). Admins edit an exam's areas on the Admin page, which is split into Overview, Catalog, PDFs and Users tabs.
- **Question review pass.** A one-time review of the flagged questions is stored as `question_edits.json` and re-applied after each import, so the fixes are versioned and survive a re-import.
- **Soft delete.** Deleting a question, exam or provider only hides it (`deleted_at`); admins restore it or delete it for good, with every reference, on the Admin → Deleted tab.
- **Exam mode.** `exam_mode.build_exam` picks a random case study group first, a spread-over-areas random middle and one scenario group last; the page runs a timed exam without solutions (an overview before finishing; scenario questions lock once left, after a warning), lets the user grade hotspot questions themselves afterwards, scores one point per solution and passes at 70% of the total. Attempts (table `attempts`) form a history the user can delete.

- **Flags and retired questions.** Any user flags a question as `retired` (no longer valid) or `wrong_answer` with a reason (10–2,000 characters) and an optional http(s) proof link (table `flags`, partition = exam, row = `<number>|<id>`; one open flag per user, question and kind; 20 a day). Maintainers of the exam answer at Review → Flags: deny needs an explanation, accept can retire the question (the same decision settles every open flag of that kind, and open `retired` flags when the question is retired). Users follow their flags and the maintainers' answers at `/flags` (My flags; the menu shows unseen answers). A retired question (`Question.retired`) is inactive, not deleted: `store.questions.scan` hides it by default (so counts, exam mode, progress and PDFs skip it and retiring bumps `Exam.version`); the runner's "Retired questions" select shows or isolates them (`retired=hide|show|only`). Imports and `question_edits` never touch retired or person-verified questions.

- **Exam levels and descriptions.** Providers carry an ordered `levels` list in their own words and exams one `level`; the provider page groups exams into accordions by level (then Other, then Retired). `data/exam_info.json` ships a description with the official weighting of the skill areas (where published), the official exam page and the level for every exam; `apply_exam_info` only fills empty fields, so anything edited in the app stays. Admins manage levels in Admin → Catalog.

