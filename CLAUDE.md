# CLAUDE.md

Project context and rules for AI agents. This file is the single source of truth for the current state of the repo. Keep it current and concise.

Priority: explicit user instruction > this file > agent defaults.

---

## Project

- **Name:** CertPrepper (repository folder: ExamPreparer)
- **Purpose:** Practice certification exams (provider → exam → questions) from the JSON banks in `exam_questions/`.
- **Stack:** Django 5 + DRF + PostgreSQL 16 (backend), Vite + React 18 plain JS (frontend), all in Docker Compose. Azure managed services later.
- **Entry point(s):** `docker-compose.yml`. App at http://localhost:5173, API at http://localhost:8000/api/ (JSON only; the Django admin site is removed, everything is managed in the app's `/admin` page). Design: `ARCHITECTURE.md`.
- **Status:** Iterations 1–3 and the PDF exporter done (see `ARCHITECTURE.md`): login, roles, exam landing pages, review queue, admin panel, question editor, PDF export with case-study appendix.

## Commands

- **Dev:** `docker compose up --build -d` (db, backend :8000, exporter, frontend :5173 with hot reload). A fresh database is migrated, gets the users from `.env` and imports `exam_questions/` automatically on first start.
- **Import data:** `docker compose exec backend python manage.py import_exams /data` (idempotent, ~1 min, keeps `is_retired`); startup runs it with `--if-empty`
- **Users:** set `DJANGO_SUPERUSER_*` (admin) and `TEST_USER_*` (test user; `TEST_USER_ROLE`, currently admin) in `.env` (copy `.env.example`); the backend creates or updates both on every start (`ensure_users`).
- **Test:** `docker compose exec backend python manage.py test`; `docker compose exec frontend npm test`; `docker compose exec exporter pytest -q`
- **New migration:** `docker compose exec backend python manage.py makemigrations exams`
- **Lockfile:** after editing `frontend/package.json`, run `npm install` in a node:20 container, then rebuild the frontend image
- **Lint / format:** none yet
- **Build:** `docker compose exec frontend npm run build`

---

## Rules

Bias: caution over speed. For trivial tasks, use judgment.

### 1. Think before coding

- State your assumptions. If you are unsure, ask.
- If a request has several interpretations, list them. Don't pick one silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop, name what is confusing, and ask before writing code.

### 2. Simplicity

- Write the minimum code that solves the problem.
- No features, options, or configurability beyond what was asked.
- No abstractions for single-use code.
- No error handling for impossible cases.
- If it could be half the size, rewrite it. Test: would a senior engineer call this overcomplicated?
- Match the existing style, even if you would do it differently.

### 3. Verification

- Turn every task into a check you can run:
  - "Fix the bug" -> write a test that reproduces it, then make it pass.
  - "Add validation" -> write tests for invalid input, then make them pass.
  - "Refactor X" -> tests pass before and after.
- For multi-step tasks, state a short plan first:
  `1. <step> -> verify: <check>`
- Loop until every check passes. Only then commit.

### 4. Comments

- One short sentence max. No exceptions.
- Only where the code is not self-explanatory. Explain *why*, never *what*.
- No commented-out code, no TODOs, no history notes. Those go in [Pitfalls](#pitfalls) or [Open Tasks](#open-tasks).
- Workarounds are the only place a comment is mandatory (see rule 8).

### 5. File length

- Soft limit: **~300 lines**. Exceeding it means refactor.
- One responsibility per file. Split by responsibility, not by line count.
- A file must be readable top to bottom without jumping around.

### 6. Memory (this file)

- Update this file whenever you change structure, commands, dependencies, or conventions.
- Add anything new you discover about the repo.
- Delete outdated information. This file describes the current state, not history.
- Keep entries short. If a section grows too large, condense it.

### 7. Pitfalls

- Document known issues, failed attempts, and workarounds in [Pitfalls](#pitfalls), not in code.
- Exception: at a workaround site, add one line:
  `// Workaround: <reason>. See CLAUDE.md#pitfalls`

### 8. Git

**Pushing**
- **Never push.** No `git push` in any form, no exceptions, even if a task seems to require it. Only the user pushes.

**When to commit**
- Commit only if a git repo exists (`git rev-parse --is-inside-work-tree`). Never run `git init`.
- Commit after each completed, working change: one logical change per commit, with tests passing.
- Stage specific files. No `git add -A` or `git add .` without checking `git status` first.
- Never commit secrets or build artifacts.
- Never commit a `.env` file. Variants such as `.env.example` may be committed. Staging `.env` is fine when needed, but unstage it with `git restore --staged <file>` before committing. Make sure `.gitignore` lists `.env`.

**Commit messages**
- One line, imperative mood, max 72 characters. Example: `Split auth service into token and session modules`
- Add a body only if the change can't be understood without one. The body is max 2 short lines.
- Never mention AI, Claude, agents, or any assisting tool. No `Co-Authored-By`, no `Generated with`, no `Claude-Session` trailers, no emoji signatures.

**Fixing mistakes**
- If a commit message mentions an AI tool anyway, undo it immediately:
  `git reset --soft HEAD~1`, then recommit with a clean message.
- Check with `git log -1 --format=%B` after every commit.
- If the `commit-msg` hook rejects a commit, rewrite the message. Never bypass the hook.
- Only rewrite your own unpushed commits. Never force anything, never use `--no-verify`, never rewrite history the user already has.

**Subagents**
- Subagents never commit. The main agent reviews their changes and commits.

---

## Subagents

- `comment-cleaner`: run it on changed files after edits. Its changes go in their own commit. Merge its report into Open Tasks and Pitfalls.
- `file-refactorer`: run it when a file exceeds the line limit. One file per spawn. Merge its report into Architecture and Pitfalls.
- `code-reviewer`: run it on your changes before every commit. Fix its "Must fix" findings first.
- `security-auditor`: run it when a change touches auth, input handling, file paths, subprocesses or network code.
- `debugger`: use it when a failure's cause isn't obvious after one look. Merge its Pitfalls notes.
- `test-writer`: use it when new or changed behavior lacks tests.
- `explorer`: use it for broad searches, so file dumps stay out of your context.
- Subagents never edit this file. You merge their reports.

---

## Architecture

| Path | Purpose |
|------|---------|
| `ARCHITECTURE.md` | Data model, API, frontend design, milestone plan |
| `exam_questions/<provider>/<exam>/` | Source data: `<exam>.json`, `images/`, `scenarios/`, `case_studies/`. Read-only input, git-ignored (373 MB); copy it in on a fresh clone |
| `examples/` | Vanilla-JS reference renderer for all 5 question types. Port this behavior to React |
| `exporter/` | PDF export service: FastAPI + pandoc + LuaLaTeX on port 8001, reached via the Vite `/export` proxy. Calls Django with the user's cookie (no own auth). Pipeline `app/fetch.py` → `convert.py` (one pandoc run per format, Lua filter `fragments.lua`) → `model.py` → `render.py` (Jinja with `((( )))` delimiters, `templates/`) → `compile.py` |
| `frontend/src/components/ExportDialog.jsx` | Export options (solutions, explanations, unverified, order, case-study placement, area/kind/type) with live count; opened from the exam landing page and runner toolbar |
| `deploy/` | Azure deployment: `web.Dockerfile` (frontend build + Django/gunicorn, one image), `exporter.Dockerfile` (no dev deps), `web-start.sh` (migrate, import if empty, gunicorn). Production = `DEBUG=0`: needs `DJANGO_SECRET_KEY`, secure cookies, `FRONTEND_DIST` served by whitenoise plus an SPA fallback (`exams/spa.py`), and `/export/*` forwarded to `EXPORTER_URL` (`exams/export_proxy.py`, signed-in users only, their cookie passed on) |
| `backend/config/` | Django settings (env: `DATABASE_URL`, `DATA_DIR`, `DEBUG`, `ALLOWED_HOSTS`), root URLs, `/media/` serving |
| `backend/exams/models.py` | Provider, Exam, Area (exam sections), ContextPanel, Question (type-specific fields in `payload` JSON; `created_by` set for user submissions) |
| `backend/exams/importer.py` | JSON → DB import, rewrites image links to `/media/<provider>/<exam>/images/` |
| `backend/exams/{views,serializers,urls}.py` | API under `/api/` |
| `backend/exams/question_validation.py`, `submissions.py` | Per-type rules for submitted questions (errors keyed by field path, e.g. `payload.blanks.0.answer`) and saving them as Unverified |
| `backend/exams/uploads.py` | `POST /api/uploads/` (PNG/JPEG/GIF/WebP ≤ 5 MB, detected by magic bytes, random names) and `/uploads/` serving |
| `backend/exams/tests/` | Django tests, fixture bank in `fixtures/` |
| `frontend/src/pages/` | Home (search, stats, providers), ExamList, ExamLanding (`/:provider/:exam`: description, links, stats, areas), ExamRunner (`/:provider/:exam/questions`: paging, Filter menu, verified-only and reveal toggles; state in URL), Login |
| `frontend/src/components/QuestionCard.jsx` | Question shell: badges, panel, check/reveal, explanation |
| `frontend/src/components/questions/` | One renderer per question type |
| `frontend/src/pages/admin/` | `/admin` (admins, via user menu): KPI tiles, 12-week activity chart (plain SVG, palette validated with the dataviz script), leaders, review queue, provider counts, providers & exams manager (create, retire/activate with a save bar, delete), users & roles (maintainers pick their exams in a checkbox dropdown). Backed by `backend/exams/admin_api.py` and `PATCH/DELETE /api/exams/<slug>/`. `/panel` redirects here |
| `frontend/src/components/Dialog.jsx`, `components/admin/` | Shared modal shell; `NewProviderDialog` ("+" on Home) and `NewExamDialog` ("+" on a provider's exam list), admins only |
| `frontend/src/pages/Review.jsx` | `/review` (maintainers): unverified questions of maintained exams with verify/edit/delete |
| `frontend/src/pages/QuestionEditor.jsx`, `components/editor/` | `/:provider/:exam/new` and `/:provider/:exam/questions/:id/edit` (prefilled via `questionToDraft`): type cards, sticky action bar, preview drawer, paste/drop images into Markdown fields; form per question type with live `QuestionCard` preview; Markdown fields upload images |
| `frontend/src/grading.js`, `pagination.js`, `dragDrop.js`, `filters.js`, `search.js`, `questionDraft.js` | Pure logic, tested with Vitest (`questionDraft.js` = editor state ↔ API body/preview) |
| `frontend/src/styles/` | Plain CSS. Tokens in `base.css` (`:root` = dark); light tokens and overrides in `light.css` (imported last). Use tokens, never raw colors. Write files in place (see Workarounds) |
| `frontend/src/assets/providers/<slug>.svg` | Local provider logos (Wikimedia / Simple Icons), bundled by Vite via `import.meta.glob`. A missing logo falls back to the initial |

## Conventions

- **Language specifics:** Follow the path-scoped rules for each language (Python, JS/TS, Bash, Java, C#). Where they are silent, follow the language's standard style guide and the patterns already in the file.
- **Naming:** Use descriptive names over abbreviations, and the casing convention of the language. Booleans read as questions (`is_ready`, `hasAccess`). Functions are verbs, and types are nouns. Match the existing names in the codebase before introducing new patterns.
- **Error handling:** Validate input at system boundaries (CLI args, files, network, external APIs), and trust internal code. Fail fast with specific error types and messages that name the bad value. Keep the cause when wrapping errors. Never swallow errors silently (no empty catch blocks). Catch only what you can handle, and let the rest propagate.
- **Testing:** Use the test framework the project already uses. Every behavior change comes with a test. Tests are fast, deterministic, offline and independent of each other. Test behavior through public interfaces, not implementation details. Mock only at external boundaries (network, time, filesystem, subprocess).
- **Visual style:** both themes share layout and controls (pill theme toggle, real switches, pill segmented controls and chips, rounded cards, max width `--page-width` 1240px); labels are written in sentence case. Dark = terminal: graphite, amber accent, IBM Plex Sans + Mono, `##` headings, `# ` hints, `:~$` brand, title-bar question cards. Light = modern: Inter, indigo accent, soft shadows, no terminal cues (`styles/light.css`, all rules under `[data-theme='light']`; `--font-mono` maps to Inter there, real code uses `--font-code`). Deliberately distinct from hilberer.dev.
- **Roles:** `Profile.role` ∈ user/maintainer/admin (superusers count as admin); maintainers are assigned per exam via `Exam.maintainers`. All rules live in `backend/exams/permissions.py` (`Permissions`): maintain = admin or listed maintainer; edit question = maintainer, or creator while Unverified; delete/verify = maintainer; deleting exams/providers = admin (typed confirmation in the UI). Any edit resets a question to Unverified. API: `GET/PATCH/DELETE /api/questions/<id>/`, `POST /api/questions/<id>/verify/`, `PATCH /api/exams/<slug>/` (description, official_url), `DELETE /api/exams/<slug>/`, `DELETE /api/providers/<slug>/` (cascades, removes the logo), `GET /api/review/`.
- **Auth:** `AUTH_MODE` = `local` (username/password users from `.env`), `entra` (Microsoft sign-in only; password login returns 403) or `both` (dev default once Entra works, so a broken Entra setup never locks you out). Entra is a server-side auth-code flow with PKCE in `backend/exams/entra.py` (msal): `/api/auth/entra/login/` → Microsoft → `/api/auth/entra/callback/` (registered redirect URI is `$PUBLIC_URL/api/auth/entra/callback/`) → normal Django session. First sign-in creates the user with role `user` (matched later by `Profile.entra_oid`); emails in `ENTRA_ADMIN_EMAILS` are promoted to admin at sign-in, never demoted. `GET /api/auth/config/` tells the frontend the mode. The whole app needs a login. DRF uses session auth with `IsAuthenticated` by default; only `/api/health/` and `/api/auth/*` are public, and `/media/` is behind `login_required`. The frontend `AuthProvider` (`src/auth.jsx`) shows `Login` when there is no session; `api.js` sends `X-CSRFToken` on writes and fires `auth:expired` on 403.
- **Theme:** dark by default; `ThemeToggle` sets `data-theme` on `<html>` and stores it in `localStorage`; `index.html` applies it before first paint.
- **Filters:** `GET /api/exams/<slug>/questions/?area=<id>&area=none&context=case_study` — OR within a key, AND across keys, no param = all; `verified_only=1` hides unverified questions (also scopes exam-detail counts); `context` ∈ `scenario|case_study|none` (else 400). Exam detail returns `areas` and `contexts` with counts.
- **Uploads:** Django file storage lives in the `uploads` volume (`UPLOAD_ROOT=/uploads`), served at `/uploads/` behind login. Exam source images stay under `/media/`.
- **API shape:** questions are served as `{number, type, stem, explanation, answer_text, payload, flags, panel}`; `payload` keeps the source field names (`choices`, `blanks`, `templateMode`, …).
- **Dependencies:** Prefer the standard library, then existing dependencies. Add a new one only if it saves substantial code, is actively maintained, and has a compatible license. Declare it in the project's manifest (`pyproject.toml`, `package.json`, `pom.xml`/`build.gradle`, `.csproj`) with a version constraint, use the lock file of the existing package manager, and keep dev-only tools out of the runtime dependencies. Record every new dependency and why it was added in this file.
- **Current dependencies:** exporter: fastapi, uvicorn, httpx (calls Django), jinja2 (LaTeX templates), pillow (image checks/conversion); system: TeX Live LuaLaTeX + latex-extra, pandoc, Inter + JetBrains Mono fonts, poppler (tests). Django, djangorestframework (API), psycopg (Postgres), dj-database-url (DB config from env), msal (Entra sign-in, Microsoft's own client), gunicorn (production server), whitenoise (serves the built frontend); react, react-dom, react-router-dom (routing), marked + dompurify (safe Markdown, as in `examples/`); dev: vite, @vitejs/plugin-react, vitest.

---

## Pitfalls

### Known issues

- Retired exams are marked only by a `" Retired"` suffix on `exam_title` (9 Microsoft exams); every question's `status` is `"Verified"`. The importer strips the suffix and sets `is_retired`, but never clears it, so retired toggles from the Admin page survive re-imports. Location: `backend/exams/importer.py`
- Re-importing deletes and recreates an exam's questions. Question `status` values (Verified/Unverified) are carried over by question number. Location: `backend/exams/importer.py`
- Deleting an imported exam or provider is undone by a manual `import_exams /data` (startup's `--if-empty` doesn't re-import). Location: `backend/exams/importer.py`
- `topic` is null on 256 source questions; they get no `Area`. Location: `exam_questions/**`
- The importer only replaces imported questions (`created_by IS NULL`), updates case studies in place by `ref`, and fails if a source number is already used by a user submission. Question counts are computed (`annotate(Count)`), not stored. Location: `backend/exams/importer.py`
- **PDF export:** drag and drop always renders as lettered items box → optional template with dashed drop zones → targets table (solution: same table with correct item); dropdowns keep solid number badges, so the types never look alike. Case studies/scenarios go to an appendix (A.1, A.2, … with page references) by default, or before their first question with `panels=inline`. Questions are measured by LaTeX first: question (+ solution) are placed as one unbreakable unit when they fit on a page; otherwise the question stays whole and the solution follows; only a question taller than a page may split. Measured: MB-330 (439 q.) ~70 s, AZ-104 (593 q., 376 images) ~120 s.
- Exporter LaTeX pitfalls: no verbatim anywhere (bodies are captured with `NewEnviron` and typeset twice; code becomes `codetext`); terminate control words before template values (`\enspace{}((( x )))`); escape every plain string (`latex_escape`; single-line fields such as options, items and answers use `breakable_escape`, which also collapses line breaks); pandoc runs with raw TeX disabled and `--no-highlight`; `openin_any` cannot be restricted because luaotfload reads its cache by absolute path.
- The Entra app registration is the shared `open-webui-fabric-mcp` one (id in `.env`): CertPrepper only appends its callback URIs to `web.redirectUris`; never replace the list, the Open WebUI URIs live there too. Entra sign-in itself can only be tried by a person in a browser (MFA); tests mock msal.
- Vite proxies `/api`, `/media`, `/uploads` and `/export` to the backend; a new backend URL prefix must be added to `frontend/vite.config.js` or the browser gets `index.html` instead.
- Playwright's first synthetic `drag_to` on a fresh page fires no HTML5 drag events, and drops under the sticky app bar miss. In UI checks do one warm-up drag and use a tall viewport.
- Django ignores `Meta.ordering` on aggregated (`annotate(Count)`) querysets. Order explicitly. Location: `backend/exams/views.py`
- `/media/` is served by Django's `static.serve` regardless of `DEBUG`. Dev only; replace with Blob Storage/CDN before production. Location: `backend/config/urls.py`
- If containers fail with "network … not found" after the stack was deleted outside compose, run `docker compose down` (keeps volumes) and `up` again.

### Workarounds

- **Problem:** Docker Desktop's file sharing can keep a stale copy of a file that was *replaced* (new inode: `sed -i`, atomic-save editors, whole-file writes). The container then serves old code; the page goes blank or shows old components.
  **Workaround:** Vite polls (`server.watch.usePolling`). If a change still doesn't show, compare `md5sum` on host vs `docker compose exec frontend md5sum /app/<file>` and rewrite the file in place (same inode).
  **Location:** `frontend/vite.config.js`
  **Remove when:** the dev server no longer runs on a Docker Desktop bind mount

---

## Open Tasks

- [ ] Run a production setup (gunicorn, built frontend served statically, no `static.serve`) (reason: dev servers only today)
- [ ] Azure: Postgres Flexible Server via `DATABASE_URL`, images to Blob Storage via `MEDIA_URL` (reason: planned target platform)
