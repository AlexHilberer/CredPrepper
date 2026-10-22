# CLAUDE.md

Project context and rules for AI agents. This file is the single source of truth for the current state of the repo. Keep it current and concise.

Priority: explicit user instruction > this file > agent defaults.

---

## Project

- **Name:** CertPrepper (repository folder: ExamPreparer)
- **Purpose:** Practice certification exams (provider → exam → questions) from the JSON banks in `exam_questions/`.
- **Stack:** Django 5 + DRF (API only, no relational database), Azure Table Storage (data) + Blob Storage (images, uploads, PDFs) with Azurite as the local emulator, Vite + React 18 plain JS (frontend), all in Docker Compose. Azure: Static Web App (frontend + sign-in) → Flex Consumption Function running Django, a storage account reachable only with Entra identities, Container Apps jobs for PDFs, all in one resource group via Terraform (`deploy/terraform`).
- **Entry point(s):** `docker-compose.yml`. App at http://localhost:5173, API at http://localhost:8000/api/ (JSON only; the Django admin site is removed, everything is managed in the app's `/admin` page). Design: `ARCHITECTURE.md`.
- **Status:** Iterations 1–7 done (see `ARCHITECTURE.md`; 6 = Static Web Apps hosting, 7 = pre-built PDFs, progress tracking, exam mode): Entra sign-in, roles, exam landing pages, review queue, admin page with statistics, catalog and PDF export management, question editor, background PDF exports, both themes, Azure Table/Blob storage, Static Web Apps + Functions hosting with Entra-only storage access.

## Commands

- **Dev:** `docker compose up --build -d` (azurite :10000/:10002, backend :8000, exporter, frontend :5173 with hot reload). A fresh start creates the tables and containers, the users from `.env` and imports `exam_questions/` (tables + images, ~1 min) automatically.
- **Import data:** `docker compose exec backend python manage.py import_exams /data` (idempotent, keeps `is_retired`, statuses and user questions; `--skip-images` skips the blob upload); startup runs it with `--if-empty`. Against Azure it runs as the importer job (`deploy.sh data`).
- **Users:** set `DJANGO_SUPERUSER_*` (admin) and `TEST_USER_*` (test user; `TEST_USER_ROLE`, currently admin) in `.env` (copy `.env.example`); the backend creates or updates both on every start (`ensure_users`).
- **Test:** `docker compose exec backend python manage.py test --parallel 4` (about 1 minute, serial about 4; always run it parallel); `docker compose exec frontend npm test`; `docker compose exec exporter pytest -q` (needs Azurite)
- **Lockfile:** after editing `frontend/package.json`, run `npm install` in a node:20 container, then rebuild the frontend image
- **Lint / format:** none yet
- **Build:** `docker compose exec frontend npm run build`
- **Deploy:** `deploy/deploy.sh plan|up|apply|api|frontend|static|data|all|destroy` (needs `az login`, Terraform, Docker, Node, `ENTRA_*` in `.env`; `AUTO_APPROVE=1` skips confirmations). `up` = registry → `az acr build` of the exporter and importer images → `terraform apply` → `static` = `api` + `frontend` (zip-deploys the Django Function, builds and deploys the frontend with the tenant filled into `staticwebapp.config.json`). `data` builds the importer image with `exam_questions/` and runs it as a manual Container Apps job (it authenticates with the jobs' managed identity).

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
| `exporter/` | PDF worker (no HTTP server): pandoc + LuaLaTeX. `app/worker.py` takes one request from the `export-requests` Storage Queue (`--forever` locally, `--once` as a queue-triggered job; a message is deleted only after the PDF is stored, so a crash means a retry, dropped after 3 attempts), builds it with `app/builder.py`, stores it in the `exports` blob container and updates the `exports` table; `app/weekly.py` asks the site, one exam per request, to queue a rebuild of every PDF. It reads data through the site's API with the `EXPORT_SERVICE_TOKEN` bearer (a read-only service user, see `accounts.py`). Pipeline `app/fetch.py` → `convert.py` (one pandoc run per format, Lua filter `fragments.lua`) → `model.py` → `render.py` (Jinja with `((( )))` delimiters, `templates/`) → `compile.py` |
| `frontend/src/components/ExportDialog.jsx` | The exam's PDFs: switches for solutions, explanations and unverified questions plus case-study/scenario placement (only for kinds the exam has) resolve to one PDF to download; unverified ones show an on-demand note and a Build button; opened from the exam landing page and runner toolbar. `pages/admin/ExportsManager.jsx` (the Admin **PDFs** tab): per-exam counts of up-to-date/outdated/missing/failed/building PDFs with a variant list; "Build outdated" and "Rebuild everything" queue one exam per request (a single request for all exams would pass the 45 s limit) with a queuing counter and a "Building X of Y" bar that polls every 8 s (`rebuildProgress.js`); a failed PDF shows its reason under "Why it failed" |
| `deploy/` | Azure deployment: `deploy.sh`, `scripts/entra_redirect.sh` (appends the Static Web App's `/.auth/login/aad/callback` to the shared registration and enables ID tokens; never replaces the list), `exporter.Dockerfile` (PDF worker image), `importer.Dockerfile` (image with the question banks for the import job) |
| `deploy/terraform/` | One resource group `rg-certprepper`, no virtual network. `api.tf`: Standard Static Web App (settings `AAD_CLIENT_ID/SECRET` for its custom Entra sign-in), Flex Consumption plan + Function (Application Insights, locked to the Static Web App by the registration). `storage.tf`: account with a public endpoint but **shared-key access off** (only Entra identities with a data role get in: the API's and jobs' managed identities, and admins via `az login`); containers `media/uploads/exports/function-packages`; tables and queue via `azapi`; role assignments. `jobs.tf`: Container Apps environment and three jobs (queue-triggered PDF worker defined through `azapi` because its scale rule authenticates with the jobs' identity, weekly Sunday 02:00 UTC rebuild of every PDF, manual importer). `foundry.tf`: Azure AI Foundry (`AIServices` account `ais-certprepper-<suffix>` with a default project `certprepper`; API-key access, the key lives in Key Vault as `foundry-api-key` and reaches the Function as `FOUNDRY_API_KEY` through a Key Vault reference, next to `FOUNDRY_ENDPOINT`, `FOUNDRY_EMBEDDINGS_DEPLOYMENT` and `FOUNDRY_CHAT_DEPLOYMENT`) and two `GlobalStandard` deployments, `embeddings` (`text-embedding-3-small`, 100K TPM) and `chat` (`gpt-5.5`, 50K TPM; pay per token, nothing while unused). `keyvault.tf`, `registry.tf`, `monitoring.tf`, `entra.tf`, `outputs.tf` |
| `backend/config/` | Django settings (env: `STORAGE_CONNECTION_STRING` for Azurite/an account or `STORAGE_ACCOUNT_NAME` for a managed identity, `STORAGE_PREFIX`, `AUTH_MODE`, `PUBLIC_URL`, `DEBUG`, `ALLOWED_HOSTS`), root URLs (`/api/media/`, `/api/uploads/`, `/api/exports/` stream blobs for signed-in users) |
| `backend/exams/store/` | The data layer: `records.py` (Provider, Exam with embedded areas and counts, Panel, Question, User dataclasses), `catalog.py` (providers, exams, panels, users), `questions.py` (one partition per exam; each question is a JSON document in chunked properties plus light columns `status/type/area_id/panel_kind/...` so counts, filters and paging scan without downloading documents), `files.py` (blobs), `clients.py`, `documents.py` |
| `backend/exams/importer.py` | JSON → tables, images → the `media` blob container (idempotent by size), rewrites image links to `/api/media/<provider>/<exam>/images/` |
| `backend/function_app.py`, `host.json` | Azure Functions WSGI entry point for the Django API; the function host passes `/api/*` to Django |
| `backend/exams/asset_urls.py` | Idempotent migration of stored `/media/` and `/uploads/` links to `/api/` paths; run with `python manage.py migrate_asset_urls` |
| `frontend/public/staticwebapp.config.json` | Static Web Apps SPA fallback (excluding `/api`, `/.auth` and files) and the custom Entra provider (`__ENTRA_TENANT_ID__` is replaced at deploy time) |
| `backend/exams/{views,question_views,serializers,pagination,urls}.py` | API under `/api/`: plain DRF views over the store, response builders in `serializers.py`, the DRF page envelope kept (`count/next/previous/results`) |
| `backend/exams/accounts.py`, `permissions.py` | Users live in the `users` table; sessions are signed cookies (`UserMiddleware` loads the user on every request); passwords hashed with Django's hashers |
| `backend/exams/exam_mode.py`, `practice_views.py`, `store/progress.py`, `store/attempts.py` | Exam mode, progress and attempt history. `exam_mode.build_exam` composes an exam from the verified questions (hotspot/`answer_reveal` included): one random case study first (up to 5 of its questions), one random scenario last (all its questions, only if it fits), the middle random and spread equally over the areas or by the user's weights (an area that runs out hands its share on; other panels' questions fill up last); the chosen total includes both groups. `POST /api/exams/<slug>/exam/` `{count, weights?}` returns the questions; `GET/POST/DELETE /api/exams/<slug>/attempts/` (+ `<id>/`) keep the user's history (table `attempts`, partition = exam, row = `<user>|<id>`; nothing is saved when tracking is off). Per-user progress: table `progress` (partition = user id, row = exam slug; `results` `{number: [correct, total]}`, `last_number`). `GET/PUT/DELETE /api/exams/<slug>/progress/` (`GET ?size=&verified_only=` returns `{enabled, total, answered, correct, last_number, resume_page}`); `PUT` stores nothing when the preference `track_progress` is off; deleting an exam removes everyone's progress in it |
| `backend/exams/question_validation.py`, `submissions.py` | Per-type rules for submitted questions (errors keyed by field path, e.g. `payload.blanks.0.answer`) and saving them as Unverified |
| `backend/exams/uploads.py`, `blobs.py` | `POST /api/uploads/` (PNG/JPEG/GIF/WebP ≤ 5 MB, detected by magic bytes, random names) stores to the `uploads` container; `blobs.py` streams `/media/` and `/uploads/` blobs to signed-in users |
| `backend/exams/tests/` | Django tests against Azurite: every test gets its own prefixed tables and containers (`support.StorageTestCase`); fixture bank in `fixtures/` |
| `frontend/src/pages/` | Home (search, stats, providers), ExamList, ExamLanding (`/:provider/:exam`: description, links, stats, areas), ExamRunner (`/:provider/:exam/questions`: paging, Filter menu, verified-only and reveal toggles; state in URL), Login |
| `frontend/src/components/QuestionCard.jsx` | Question shell: badges, panel, check/reveal, explanation; reports each graded check through `onChecked` (the runner saves it as progress) |
| `frontend/src/pages/ExamMode.jsx`, `components/exam/`, `AttemptHistory.jsx`, `examMode.js`, `examSession.js` | `/:provider/:exam/exam`: setup (questions, minutes, area weights), running (one question at a time, navigator, countdown, no solutions; the last "Next" is "Finish exam" and opens an overview of answered/open/locked questions, where the final "Finish exam" lives), self-check (reveal questions are shown again after the clock stops and the user says right/wrong), result (70% of the total passes, score by area with Case study and Scenario as groups, review). The exam in progress lives in `localStorage` (`examSession.js`; the clock is a stored deadline, so a reload resumes and an expired deadline finishes the exam); `examMode.js` holds the scoring and timer logic |
| `frontend/src/components/ProgressPanel.jsx` | On the exam landing page: "X of N checked, Y% correct", Continue (runner at `resume_page`), Reset progress |
| `frontend/src/components/questions/` | One renderer per question type |
| `frontend/src/pages/admin/` | `/admin` (admins, via user menu) is split into tabs kept in the URL (`?tab=`, `adminTabs.js`): **Overview** (KPI tiles, 12-week activity chart as plain SVG with a palette validated by the dataviz script, leaders, review queue, provider counts), **Catalog** (providers & exams manager: create, retire/activate with a save bar, delete; area editor), **Questions** (`QuestionProblems.jsx`: every question with a problem, filtered by exam, problem kind and open/accepted, with the same fix and Accept/Reopen actions as Review plus a **Preview** dialog (`QuestionPreviewDialog.jsx`, the question as users see it, with a link to the editor); backed by `GET /api/admin/problems/` in `problem_views.py`), **PDFs** (`ExportsManager.jsx`) and **Users** (users & roles with each person's last activity, `User.last_seen_at`, refreshed at most every 15 minutes at sign-in and while using the app, so "Never" means not seen since this was added; maintainers pick their exams in a checkbox dropdown). Backed by `backend/exams/admin_api.py` and `PATCH/DELETE /api/exams/<slug>/`. `/panel` redirects here |
| `backend/exams/area_views.py`, `frontend/src/pages/admin/AreasManager.jsx`, `areaDraft.js` | Areas: admins rename, add, reorder and remove an exam's areas on the Admin page (`GET/PUT /api/exams/<slug>/areas/`; a removed area's questions end up with no area); maintainers of the exam (and admins) set one question's area without changing its review status (`POST /api/exams/<slug>/questions/area/` `{number, area_id}`, used by the Problems tab) |
| `frontend/src/components/Dialog.jsx`, `components/admin/` | Shared modal shell; `NewProviderDialog` ("+" on Home) and `NewExamDialog` ("+" on a provider's exam list), admins only |
| `frontend/src/pages/Review.jsx`, `components/ProblemList.jsx`, `AreaPicker.jsx` | `/review` (maintainers see their exams, admins all): tabs **To verify** (unverified questions: verify/edit/delete) and **Problems** (questions with at least one open problem; each problem is a chip with what to do: area picker for "No area", a hint for "Reveal only", and **Accept**). `GET /api/review/?kind=unverified\|problems&exam=&problem=` (`problem` = `no_area\|reveal_only`, Problems tab only) returns `kinds` (tab counts), `problem_kinds` (open problems per kind), `exams` (with their areas) and results with `problems: [{id, label, accepted}]`; the page has an exam filter, a problem filter and pagination above and below the list, and a filter whose items are all fixed clears itself |
| `backend/exams/flags.py`, `flag_views.py`, `retirement.py`, `store/flags.py`, `frontend/src/components/{FlagDialog,FlagActions,FlagReview}.jsx`, `pages/MyFlags.jsx`, `flags.js` | Question flags and retired questions. `POST /api/questions/<id>/flags/` `{kind: retired\|wrong_answer, reason, link?}` (any user); `GET /api/flags/mine/` (`?exam=`, `?summary=1`), `POST /api/flags/seen/`, `DELETE /api/flags/<exam>/<id>/` (withdraw own open flag); `GET /api/review/flags/` and `POST /api/flags/<exam>/<id>/resolve/` `{decision: accept\|deny, note, retire?}` (maintainers; deny needs a note, resolves all open flags of that kind on the question); `POST /api/questions/<id>/retire/` `{retired, reason?}` (maintainers; the Retire/Reactivate button lives only in Review: every card has it, and the **Retired** tab lists retired questions; the question view for users has none). `Question.retired` hides a question everywhere users practise (`questions.scan(retired=hide\|show\|only)`, default hide; `include_deleted=True` shows all); runner filter `retired=` in the URL; `/api/auth/me/` carries `flag_review_count` and `unseen_flags` |
| `backend/exams/exam_info.py`, `data/exam_info.json`, `management/commands/apply_exam_info.py`, `apply_data_files.py`, `frontend/src/{levels.js,components/LevelAccordions.jsx,pages/admin/LevelsEditor.jsx}` | Levels, descriptions and official pages. `Provider.levels` (ordered names in the provider's own words, e.g. Microsoft Fundamentals/Associate/Expert/Specialty) and `Exam.level` (one of them or empty). The provider's exam list is one accordion per level in that order, then Other (no level), then Retired (retired exams only there); empty groups are not shown, open ones are remembered per provider and all open while searching. `data/exam_info.json` holds per exam `level`, `official_url` (https) and `description` (Markdown with a **Skills measured** list copied from the provider's official outline, only where one is published) plus each provider's `levels`; `apply_exam_info` (also run by `import_exams`, and by `deploy.sh edits` through `apply_data_files`) fills only fields that are still empty, so edits made in the app win (`--overwrite` replaces). Admins edit provider levels (`PATCH /api/providers/<slug>/` `{levels: [{name, was?}]}`, a rename keeps the exams, a removed level moves them to Other) and each exam's level in Admin → Catalog; maintainers edit description and official page in the exam's About panel |
| `backend/exams/trash.py`, `trash_views.py` | Deleted items: `GET /api/admin/deleted/`, `POST /api/admin/deleted/restore/` and `.../purge/` `{kind: question\|exam\|provider, id}` (admins only; only already-deleted items). Purging removes everything that points at the item: for a question its row, its entry in everyone's progress and uploaded images no other question uses; for an exam its questions, panels, PDFs and their blobs, source and uploaded images, progress, exam history and maintainer assignments; for a provider all its exams and its logo. `GET /api/admin/deleted/questions/<id>/` returns a deleted question in the exam page shape. The admin **Deleted** tab (`DeletedItems.jsx`) views (full question card in a dialog), restores or purges |
| `backend/exams/question_edits.py`, `data/question_edits.json`, `management/commands/apply_question_edits.py` | Checked-in fixes to imported questions, applied after every import (`import_exams` calls it) or on their own (`manage.py apply_question_edits`, `deploy.sh edits` on Azure). The file holds 325 entries from a one-by-one review of the flagged questions: 60 hotspot questions converted into multiple choice, dropdown, statements or drag-and-drop (checked against the screenshots; changed questions become Unverified for a human to confirm; az-104 #201 follows the case study requirement "as frequently as possible", not the marked image), 3 simulations whose answer images were transcribed to text, areas assigned by name for 210 questions, and problems accepted where nothing better fits; no question stays as an image answer that contradicts its explanation. An entry has `delete` (soft delete by the edits user, kept deleted by re-imports), `set` (type, stem, explanation, answer_text, payload; validated with the editor's own validators), `stem_replace`, `area` (by name) and `accept`. Safe to repeat: a question that already has the wanted values is left alone, so later verification stays. Changes made in the app to these questions are overwritten by the next import plus edits |
| `backend/exams/problems.py` | Problem kinds: `no_area` (`area_id == 0`) and `reveal_only` (type `answer_reveal`, a hotspot whose answer is an image); `problems_of`, `problem_rows` (one filtered table query), `has_open_problem`. `POST /api/questions/<id>/accept/` `{problem, accepted}` (maintainers of the exam, admins) stores the id in `Question.accepted` (also a light column); it changes neither the review status nor the exam version. A re-import keeps hand-set areas and accepted problems. New kinds go into `problems_of` and `PROBLEM_LABELS` |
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
- **Roles:** `User.role` ∈ user/maintainer/admin; maintainers get exams assigned in `User.maintained_exams` (set on the Admin page). All rules live in `backend/exams/permissions.py` (`Permissions`): maintain = admin or listed maintainer; edit question = maintainer, or creator (by username) while Unverified; delete/verify = maintainer; deleting exams/providers = admin (typed confirmation in the UI); deleting is soft, restoring and deleting for good are admin-only (Admin → Deleted). Any edit resets a question to Unverified. Question ids are `<exam-slug>.<number>`, panel ids hashes; area ids are numbers per exam.
- **Auth:** `AUTH_MODE` = `local` (username/password users from `.env`, signed-cookie session), `entra` (msal server-side flow in `entra.py`, for local use against the real tenant), `both`, or `swa` (Azure). **Static Web Apps drops `Set-Cookie` from API responses**, so behind it there are no cookies at all: the Static Web App signs people in (`/.auth/login/aad`, `/.auth/logout`) and sends the identity in the `x-ms-client-principal` header, which `accounts.swa_user` turns into a user (id `swa-<userId>`, username = email, first sign-in registers it as `user`, `ENTRA_ADMIN_EMAILS` are promoted, never demoted). The header is only trusted because the Function accepts requests from the Static Web App alone. Unsafe requests need `X-Requested-With: CertPrepper` (`UserAuthentication`; cross-site forms cannot send it) instead of CSRF tokens. The header has no name claim, so the frontend reads it from `/.auth/me` and `PATCH`es `/api/auth/profile/`. The PDF workers use the `EXPORT_SERVICE_TOKEN` bearer (read-only service user). The whole app needs a login; only `/api/health/` and `/api/auth/config/` are public. `api.js` fires `auth:expired` on 403.
- **Theme:** dark by default; `ThemeToggle` sets `data-theme` on `<html>` and stores it in `localStorage`; `index.html` applies it before first paint.
- **Filters:** `GET /api/exams/<slug>/questions/?area=<id>&area=none&context=case_study` — OR within a key, AND across keys, no param = all; `verified_only=1` hides unverified questions (also scopes exam-detail counts); `context` ∈ `scenario|case_study|none` (else 400). Exam detail returns `areas` and `contexts` with counts.
- **Exports:** `backend/exams/exports.py` (options validation, cache key, state, `variants_for`) and `export_views.py`. A PDF is identified by `sha1(normalized options)`. Users only download pre-built PDFs: `variants_for(exam)` crosses the three content variants (questions only / with solutions / with solutions and explanations) with `case_studies` and `scenarios` placement (appendix or inline), only for the panel kinds the exam has (`Exam.counts` carries `case_study` and `scenario`; 3 PDFs without panels, up to 12 with both). `Exam.version` changes on every content write (`catalog.recount`), so a stored PDF is `ready` while its `source_version` matches, `outdated` (still downloadable) afterwards, `building` while queued, `failed` with the error. Unverified variants (`variants_for(exam, True)`, listed with `GET .../exports/?unverified=1`, options `unverified: true`) are not pre-built and not in the weekly job: any user may ask for one with `POST /api/exams/<slug>/exports/` `{key}` (queued once, rebuilt when outdated, polled through the same list, with a note in the dialog that it can take a while). Otherwise only admins build: the same `POST` for the ready-made keys, `POST /api/exams/<slug>/exports/refresh/` (all of an exam), `POST /api/admin/exports/refresh/` `{mode: outdated|all, exam?}` (also used by the weekly job). Files are served at `/api/exports/<provider>/<exam>/<key>.pdf` behind login.
- **Uploads:** user images and provider logos live in the `uploads` blob container, exam source images in `media`; both are streamed behind login at `/uploads/` and `/media/`.
- **Read cache:** `frontend/src/requestCache.js` keeps GET answers for providers, exam lists/details and question pages for 5 minutes in memory (copies in and out); any write except auth (not login/logout), progress, attempts, exam start and exports clears it, so your own edits show at once and other people's after at most 5 minutes. Progress, attempts, review, admin and auth reads are never cached. The "waking up" hint in `Status.jsx` appears after 15 s.
- **PDF failure reasons:** the worker stores up to 2,000 characters in `ExportRecord.error`: `compile.error_summary` (first LaTeX `!` error with its `l.<n>` line), pandoc's stderr (`ConvertError`), timeouts, backend errors; `exports.variant_status` returns it as `error` for failed PDFs.
- **Scenario lock:** entering the scenario group first shows a warning (`ScenarioWarning`, with "Not yet, go back"); after confirming, a scenario question that is left is locked for good (no Previous, navigator or overview access) and scenario questions open strictly in order; ordinary questions stay open until the end of the time (`reachableIndexes`, `lockAfterLeaving` in `examMode.js`; `locked` and `scenarioAcknowledged` live in the stored session).
- **Exam scoring:** every solution is one point (dropdown blank, drag-drop slot, statement, a correct choice; a reveal question is worth 1 by self-grading). Choices earn a point per correct tick and lose one per wrong tick, never below 0. Default time is 1.5 min per question, default size `min(60, available)`. Blank questions count 0; when time runs out the exam stops and goes to the self-check. Grading is client-side (answers are in the API response).
- **API shape:** questions are served as `{number, type, stem, explanation, answer_text, payload, flags, panel}`; `payload` keeps the source field names (`choices`, `blanks`, `templateMode`, …).
- **Dependencies:** Prefer the standard library, then existing dependencies. Add a new one only if it saves substantial code, is actively maintained, and has a compatible license. Declare it in the project's manifest (`pyproject.toml`, `package.json`, `pom.xml`/`build.gradle`, `.csproj`) with a version constraint, use the lock file of the existing package manager, and keep dev-only tools out of the runtime dependencies. Record every new dependency and why it was added in this file.
- **Current dependencies:** exporter: httpx (calls the API), azure-storage-* and azure-identity (queue, blobs, records), jinja2 (LaTeX templates), pillow (image checks/conversion); system: TeX Live LuaLaTeX + latex-extra, pandoc, Inter + JetBrains Mono fonts, poppler (tests). Django, djangorestframework (API), azure-data-tables + azure-storage-blob (storage), azure-identity (managed identity in Azure), msal (Entra sign-in, Microsoft's own client), azure-functions (WSGI adapter that runs Django on Functions); react, react-dom, react-router-dom (routing), marked + dompurify (safe Markdown, as in `examples/`); dev: vite, @vitejs/plugin-react, vitest, @azure/static-web-apps-cli (deploy built frontend).

---

## Pitfalls

### Known issues

- Retired exams are marked only by a `" Retired"` suffix on `exam_title` (9 Microsoft exams); every question's `status` is `"Verified"`. The importer strips the suffix and sets `is_retired`, but never clears it, so retired toggles from the Admin page survive re-imports. Location: `backend/exams/importer.py`
- Re-importing upserts an exam's imported questions (readers never see a gap) and deletes only numbers gone from the source. A question a person verified (`verified_by` set) or retired is never touched by the import or by `question_edits`; unverified ones are overwritten, with status, area, accepted and deleted carried over by number. Location: `backend/exams/importer.py`
- Every delete is a soft delete (`deleted_at` on questions, exams and providers; deleted items are skipped by `questions.scan`, `catalog.list_*` and `get_*` unless `include_deleted=True`). A provider's exams are stamped with the provider's time and come back with it. The importer leaves deleted exams alone and keeps deleted imported questions deleted. A deleted question's number is never reused (`next_number` counts deleted rows). Location: `backend/exams/trash.py`, `store/catalog.py`, `store/questions.py`
- `topic` is null on 256 source questions; they get no `Area`. Location: `exam_questions/**`
- The importer only replaces imported questions (`created_by` empty), updates case studies in place (panel id = hash of `ref`), and fails if a source number is already used by a user submission. Exam counts (`Exam.counts`) are denormalized and refreshed by `catalog.recount` after every question write; a write path that forgets it leaves Home and the review badge stale. Location: `backend/exams/importer.py`, `store/catalog.py`
- Source questions whose data contradicted itself were answered from Microsoft Learn with new explanations (Unverified until a human checks them): az-801 #130 (Serial console + Boot diagnostics), sc-300 #335 (Auto apply + Remove access), mb-230 #174 (3/3/3; its requirements were lost, so the stem states the assumption). ai-901 #150 had no question text and is deleted by an edit entry. az-801 #103/#318 and ms-102 #67/#114 are the same task in two portal layouts.
- Table Storage has no joins, counts or offsets: question lists scan one exam partition (≤ ~600 light rows) and page in Python; the Admin statistics scan `created_by ne ''` / `verified_at ne ''` across the questions table. Property limits: 32K characters per string property (documents are chunked, max 480K characters), 100 operations / 4 MB per transaction, query parameters must be separated from parentheses by spaces. Location: `backend/exams/store/`
- Terraform state is local (`deploy/terraform/terraform.tfstate`, git-ignored, contains secrets); `terraform.tfvars` is git-ignored too. Storage accepts only Entra tokens (shared keys are off), so connection strings do not work anywhere; a dev machine reaches it with `az login` and the right data role (`DefaultAzureCredential` outside Docker), or through the importer job (`deploy.sh data`). Flex Consumption cold starts apply to the API; the free grants (Functions Flex, Container Apps 180,000 vCPU-s per month) cover normal use. Static Web Apps limits: API requests max 45 s, Standard plan needed for the linked backend and custom sign-in. The Azure management API from some networks resets connections now and then; rerun `deploy.sh apply` (with `IMAGE_TAG`) instead of rebuilding.
- The weekly full rebuild is about 675 PDFs at 60–120 s each on a 1 vCPU / 2 GiB worker (roughly 175,000–350,000 vCPU-s a month), which can pass the Container Apps free grant (180,000 vCPU-s); if the first runs show that, switch the weekly job to `mode: outdated`. Location: `exporter/app/weekly.py`
- A Function deployment can take a few minutes to show up and sometimes never does: a `deploy.sh static` once printed success while the old code kept running, and extras around the upload broke it (appending a file to the zip, setting an app setting or restarting before or after the upload); a plain single-zip upload worked every time. `deploy.sh api` copies `backend/`, writes `exams/build_info.py` with a build id, zips once, uploads, and waits up to 15 minutes until `/api/health/` reports that id (failing loudly otherwise). Flex keeps no deployment logs (enable Application Insights). Location: `deploy/deploy.sh`, `exams/views.py`
- Running Terraform by hand needs `TF_VAR_image_tag` set to the tag the jobs actually run (`az containerapp job show ... --query properties.template.containers[0].image`), or the plan rolls the job images back to an older tag. Foundry resources accept one change at a time (project, then deployments are chained with `depends_on`). The Foundry key is empty in Terraform's state while `local_auth_enabled` is off, so turning key access on needs its own apply before the Key Vault secret can hold it. The jobs do not get the key yet (add a Container Apps secret from Key Vault when a backfill needs it). Location: `deploy/terraform/foundry.tf`
- Local tests and the dev stack need Azurite running (`docker compose up -d azurite`); `docker compose run --rm --no-deps backend python manage.py test --parallel 4` is the fast way to run the suite. `store/clients.py` caches one storage client per service, because a new client per call opened a connection each time and exhausted local ports in parallel runs.
- **PDF export:** drag and drop always renders as lettered items box → optional template with dashed drop zones → targets table (solution: same table with correct item); dropdowns keep solid number badges, so the types never look alike. Case studies/scenarios go to an appendix (A.1, A.2, … with page references) by default, or before their first question with `panels=inline`. Questions are measured by LaTeX first: question (+ solution) are placed as one unbreakable unit when they fit on a page; otherwise the question stays whole and the solution follows; only a question taller than a page may split. Measured: MB-330 (439 q.) ~70 s, AZ-104 (593 q., 376 images) ~120 s.
- Exporter LaTeX pitfalls: no verbatim anywhere (bodies are captured with `NewEnviron` and typeset twice; code becomes `codetext`); terminate control words before template values (`\enspace{}((( x )))`); escape every plain string (`latex_escape`; single-line fields such as options, items and answers use `breakable_escape`, which also collapses line breaks); pandoc runs with raw TeX disabled and `--no-highlight`; `openin_any` cannot be restricted because luaotfload reads its cache by absolute path.
- The Entra app registration is the shared `open-webui-fabric-mcp` one (id in `.env`): CertPrepper only appends its callback URIs to `web.redirectUris`; never replace the list, the Open WebUI URIs live there too. Entra sign-in itself can only be tried by a person in a browser (MFA); tests mock msal.
- Vite proxies `/api`, `/media`, `/uploads` and `/exports` to the backend; a new backend URL prefix must be added to `frontend/vite.config.js` or the browser gets `index.html` instead.
- Playwright's first synthetic `drag_to` on a fresh page fires no HTML5 drag events, and drops under the sticky app bar miss. In UI checks do one warm-up drag and use a tall viewport.
- If containers fail with "network … not found" after the stack was deleted outside compose, run `docker compose down` (keeps volumes) and `up` again.

### Workarounds

- **Problem:** Docker Desktop's file sharing can keep a stale copy of a file that was *replaced* (new inode: `sed -i`, atomic-save editors, whole-file writes). The container then serves old code; the page goes blank or shows old components.
  **Workaround:** Vite polls (`server.watch.usePolling`). If a change still doesn't show, compare `md5sum` on host vs `docker compose exec frontend md5sum /app/<file>` and rewrite the file in place (same inode).
  **Location:** `frontend/vite.config.js`
  **Remove when:** the dev server no longer runs on a Docker Desktop bind mount

---

## Open Tasks

- [ ] Snowflake publishes its domain weightings only in study-guide PDFs that could not be read, so SnowPro descriptions have no **Skills measured** list; ISTQB pages publish none either. `snowpro-advanced-data-scientist` and `snowpro-associate-platform-sol-c01` link to the certification overview because Snowflake no longer lists a page for them.
- [ ] Several question banks follow older outlines than the official pages (for example az-120, az-204, az-400, ab-730, pl-400, sc-200, dp-420, ncp-aio, parts of Databricks and the Google exams updated in 2026), so area names can differ from the weighting in the description.
- [ ] Some exams are flagged retired in the data although the provider lists them as active or retiring later (for example ms-102 retires 2026-11-30, az-400 shows no retirement notice); az-204, az-500, az-800 and az-801 are retired per their pages. Check the flags in Admin → Catalog.

- [ ] Later: use the multimodal chat model in Foundry to read the image of a reveal-only answer and propose the text for the reviewer.
- [ ] Add a monthly budget alert (about €5) for the resource group in Terraform.
