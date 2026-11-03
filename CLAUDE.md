# CLAUDE.md

Project context and rules for AI agents. This file is the single source of truth for the current state of the repo. Keep it current and concise.

Priority: explicit user instruction > this file > agent defaults.

---

## Project

- **Name:** CertPrepper (repository folder: ExamPreparer)
- **Purpose:** Practice certification exams (provider → exam → questions) from the JSON banks in `exam_questions/`.
- **Stack:** Django 5 + DRF (API only, no relational database), Azure Table Storage (data) + Blob Storage (images, uploads, PDFs) with Azurite as the local emulator, Vite + React 18 plain JS (frontend), all in Docker Compose. Azure: Static Web App (frontend + sign-in) → Flex Consumption Function running Django, a storage account reachable only with Entra identities, Container Apps jobs for PDFs, all in one resource group via Terraform (`deploy/terraform`).
- **Entry point(s):** `docker-compose.yml`. App at http://localhost:5173, API at http://localhost:8000/api/ (JSON only; the Django admin site is removed, everything is managed in the app's `/admin` page). Design: `ARCHITECTURE.md`.
- **Status:** Feature complete for practice, exam mode, review, flags and retired questions, levels and exam info, background PDFs, duplicate detection, bulk import of JSON/ZIP files and Azure hosting; last cleanup pass covered bugs, module splits, accessibility, README and Azure review. Docs: `README.md` (run, test, deploy), `ARCHITECTURE.md` (design).

## Commands

- **Dev:** `docker compose up --build -d` (azurite :10000/:10002, backend :8000, exporter, frontend :5173 with hot reload). A fresh start creates the tables and containers, the users from `.env` and imports `exam_questions/` (tables + images, ~1 min) automatically.
- **Import data:** `docker compose exec backend python manage.py import_exams /data` (idempotent, keeps `is_retired`, statuses and user questions; `--skip-images` skips the blob upload); startup runs it with `--if-empty`. Against Azure it runs as the importer job (`deploy.sh data`).
- **Users:** set `DJANGO_SUPERUSER_*` (admin) and `TEST_USER_*` (test user; `TEST_USER_ROLE`, currently admin) in `.env` (copy `.env.example`); the backend creates or updates both on every start (`ensure_users`).
- **Test:** `docker compose exec backend python manage.py test --parallel 4` (about 1 minute, serial about 4; always run it parallel); `docker compose exec frontend npm test`; `docker compose exec exporter pytest -q` (needs Azurite)
- **Lockfile:** after editing `frontend/package.json`, run `npm install` in a node:20 container, then rebuild the frontend image
- **Lint / format:** none yet
- **Build:** `docker compose exec frontend npm run build`
- **Deploy:** `deploy/deploy.sh plan|up|apply|api|frontend|static|data|edits|all|destroy` (`plan` and `apply` need `IMAGE_TAG`, the tag the jobs run) (needs `az login`, Terraform, Docker, Node, `ENTRA_*` in `.env`; `AUTO_APPROVE=1` skips confirmations). `up` = registry → `az acr build` of the exporter and importer images → `terraform apply` → `static` = `api` + `frontend` (zip-deploys the Django Function, builds and deploys the frontend with the tenant filled into `staticwebapp.config.json`). `data` builds the importer image with `exam_questions/` and runs it as a manual Container Apps job (it authenticates with the jobs' managed identity); `edits` runs only `apply_data_files` (question edits and exam info) from that image and `embed [--exam X] [--check]` and `similar --exam X` run `embed_questions` and `similar_report` as jobs, `report` prints the PDF export states with grouped failure reasons (`report_exports`), both through `run_manage_command`. `up` also prunes old exporter image tags (the three newest stay).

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
| `README.md`, `ARCHITECTURE.md` | How to run, test and deploy; how the system fits together |
| `exam_questions/<provider>/<exam>/` | Source data: `<exam>.json`, `images/`, `scenarios/`, `case_studies/`. Read-only input, git-ignored (373 MB); copy it in on a fresh clone |
| `backend/config/`, `backend/function_app.py`, `host.json` | Django settings (env: `DJANGO_SECRET_KEY` required, `DEBUG` off by default, `STORAGE_CONNECTION_STRING` for Azurite or `STORAGE_ACCOUNT_NAME` for a managed identity, `STORAGE_PREFIX`, `AUTH_MODE`, `PUBLIC_URL`, `ALLOWED_HOSTS`), root URLs (`/api/media/`, `/api/uploads/`, `/api/exports/` stream blobs for signed-in users), the Azure Functions WSGI entry point |
| `backend/exams/store/` | Data layer. `records.py` (dataclasses), `tables.py` (shared get/list/delete helpers, one `BATCH_SIZE`), `catalog.py` (providers, exams), `users.py`, `panels.py` (light columns `kind/title/ref`, `list_panel_summaries`), `lifecycle.py` (soft delete, restore, purge cascades, `recount`), `questions.py` (one partition per exam; JSON documents in chunked properties plus light columns `status/type/area_id/panel_kind/retired/...` so counts, filters and paging scan without downloading documents; `scan(retired=hide\|show\|only)`), `progress.py`, `attempts.py`, `flags.py`, `files.py` (blobs), `clients.py` (one cached client per service), `documents.py`, `concurrency.py` (`modify` with ETag and retries; `UpdateConflict` is a 503) |
| `backend/exams/{views,question_views,review_views,lookups,serializers,pagination,inputs,exceptions,urls}.py` | API under `/api/`: plain DRF views over the store, the DRF page envelope kept (`count/next/previous/results`). `inputs.py` (`body`, `parse_int`, `is_whole`) keeps odd input a 400; `exceptions.py` is the DRF exception handler (`DocumentTooLarge` 413, retries exhausted 503); `lookups.py` holds `load_exam`, `load_question`, `panels_of` |
| `backend/exams/accounts.py`, `swa.py`, `local_auth.py`, `activity.py`, `permissions.py` | Users live in the `users` table. `accounts.py`: middleware, service-token user, authentication classes; `swa.py`: the Static Web Apps principal; `local_auth.py`: password sign-in with signed-cookie sessions; `activity.py`: `last_seen_at`, written at most every 15 minutes. `permissions.py`: `Permissions`, `require_maintainer`, `IsAppAdmin`, `AdminOnlyForWrites` |
| `backend/exams/{catalog_serializers,user_admin,stats,problem_views,area_views,trash_views}.py` | Admin API: provider/exam serializers, users and roles, statistics, problem lists, areas, deleted items |
| `backend/exams/importer.py` | JSON → tables, images → the `media` blob container, rewrites image links to `/api/media/<provider>/<exam>/images/`. Stores `Exam.source_hash` (sha256 of the exam's JSON files, only when images were uploaded): an unchanged source is skipped and does not bump `Exam.version` |
| `backend/exams/{exam_mode,practice_views}.py`, `store/progress.py`, `store/attempts.py` | Exam mode, progress and attempt history. `exam_mode.build_exam` composes an exam from the verified, non-retired questions: one random case study first (up to 5 of its questions), one random scenario last (all its questions, only if it fits), the middle random and spread over the areas or by the user's weights (finite, 0–1000). `POST /api/exams/<slug>/exam/` `{count, weights?}`; `GET/POST/DELETE /api/exams/<slug>/attempts/`; `GET/PUT/DELETE /api/exams/<slug>/progress/` (`PUT` stores nothing when the preference `track_progress` is off and uses `concurrency.modify`) |
| `backend/exams/{question_validation,submissions}.py` | Per-type rules for submitted questions (errors keyed by field path, list and text length caps) and saving them as Unverified |
| `backend/exams/{uploads,blobs}.py` | `POST /api/uploads/` (PNG/JPEG/GIF/WebP ≤ 5 MB, detected by magic bytes, random names); `blobs.py` streams `/media/`, `/uploads/` and PDFs to signed-in users and refuses paths with `..`, backslashes, a leading `/` or control characters |
| `backend/exams/flags.py`, `flag_views.py`, `retirement.py` | Question flags and retired questions. `POST /api/questions/<id>/flags/` `{kind: retired\|wrong_answer\|other, reason, link?}`; `GET /api/flags/mine/` (`?exam=`, `?summary=1`), `POST /api/flags/seen/`, `DELETE /api/flags/<exam>/<id>/`; `GET /api/review/flags/` and `POST /api/flags/<exam>/<id>/resolve/` `{decision: accept\|deny, note, retire?}` (a denial needs a note and settles every open flag of that kind); `POST /api/questions/<id>/retire/`. Flags on deleted questions or exams are skipped everywhere. The badge counts live in `GET /api/auth/badges/` `{flag_review_count, unseen_flags}`, not in `/me`. `Question.retired` hides a question from practice, exam mode, progress and PDFs (default `retired=hide`; the Retire/Reactivate button exists only in Review, the **Retired** tab lists them) |
| `backend/exams/exam_info.py`, `data/exam_info.json`, `management/commands/apply_exam_info.py`, `apply_data_files.py` | Levels, descriptions and official pages. `Provider.levels` (ordered, the provider's own words) and `Exam.level`. `exam_info.json` holds per exam `level`, `official_url` (https) and a Markdown `description` with a **Skills measured** list copied from the official outline (only where one is published); `apply_exam_info` (run by `import_exams` and by `deploy.sh edits` through `apply_data_files`) fills only empty fields so edits made in the app win (`--overwrite` replaces). Admins edit provider levels (`PATCH /api/providers/<slug>/` `{levels: [{name, was?}]}`, a rename keeps the exams, a removed level moves them to Other) and exam levels in Admin → Catalog |
| `backend/exams/question_edits.py`, `data/question_edits.json`, `management/commands/apply_question_edits.py` | Checked-in fixes to imported questions, applied after every import. 325 entries from a one-by-one review (hotspots converted to other types, areas assigned by name, problems accepted, `delete` entries). An entry has `delete`, `set` (validated with the editor's validators), `stem_replace`, `area`, `accept`. Safe to repeat; questions a person verified or retired are skipped |
| `backend/exams/{similarity_text,foundry,embeddings,similar_views}.py`, `store/embeddings.py`, `management/commands/{embed_questions,similar_report}.py` | Duplicate detection. Every question has two unit vectors from Foundry (`text-embedding-3-small`, 1536 dims, packed float32 in table `embeddings`, partition = exam, row = number, with a text hash and the model): one of the cleaned full text (`similarity_text`: stem, choices, statements, dropdown labels and options, items, slot labels, template, hotspot answer; never explanation or case-study text; Markdown, URLs, special characters, line breaks and case removed; answers sorted) and one of the cleaned stem alone, so a question is found while only its stem is typed. `POST /api/exams/<slug>/questions/similar/` `{type, stem, answer_text?, payload?, panel_id?, exclude_number?}` (any signed-in user) returns `{enabled, threshold, strong_threshold, results: [{score, question}]}`: stem-only drafts compare stems, drafts with answers use the better of full and stem, only within the same case study or scenario (`panel_id`) or among standalone questions, retired ones included, at most 8, score >= `SIMILARITY_THRESHOLD` (0.85; `SIMILARITY_STRONG` 0.93 means very likely a duplicate). Vectors are refreshed best-effort after create, update, edits and imports (a Foundry failure never fails a save), removed on purge and exam delete, kept on soft delete, retire and restore. `embed_questions [--exam] [--check]` backfills or reports coverage, `similar_report --exam X` lists the nearest pairs (to calibrate the threshold). Without `FOUNDRY_ENDPOINT` everything is off; `FOUNDRY_ENDPOINT=fake` uses a local word-based embedder for development and tests; `foundry.py` is a stdlib client with retries on 429 and 5xx |
| `backend/exams/bulk_import/`, `store/imports.py`, `management/commands/process_imports.py` | Bulk import of scraper JSON/ZIP (design: `docs/bulk-upload.md`, full example `bulk_import/example.json`). `json_format` (translator to editor submissions, errors by field path, legacy bank keys accepted, choice labels and blank/slot ids filled), `archive` (safe ZIP/JSON reader: 25 MB upload, 3,000 entries, 100 MB inside, no path tricks, images by magic bytes), `images` (bounded link regex, relative or base64 only, remote URLs rejected, 120,000-character text cap), `processing` (`process_document`: claims a job in `processing`/"Waiting for a worker", stages images in the `imports` container, `duplicates.closest` = closest 3 existing questions per valid candidate with NumPy, category clean/attention/duplicate), `commit` (accepted candidates → unverified questions: re-validated, panels created once with deterministic ids, numbers reserved with retry, each item marked `added` right after creation so a failed commit can be repeated, `retired` honoured only for maintainers), `views`/`item_views` (`/api/imports/…`: create from multipart upload, `start` queues the job, items with preview + matches + `thresholds`, edit, decision, bulk `accept_clean`/`discard_duplicates`, `commit` (a new exam needs an admin and is created from the file's areas), delete), `access` (owner or admin, stalled jobs shown failed after 2 h), `llm` (chat client for the planned PDF pipeline: strict JSON schema, images, retries, token pacer, fake mode), `pdf_prepare` (poppler: pages, text or scan per page, renders, 10-page windows with 1 overlap; not wired up yet). Tables `imports` (partition `job`) and `importitems` (partition = job, light columns category/decision/top_score), queue `import-requests`, container `imports`. `process_imports --once\|--forever` deletes the message before working (deterministic, a hung job must not return) and stores a crash on the job. Local: compose service `import-worker`; set `FOUNDRY_ENDPOINT=fake` for duplicate matches |
| `backend/exams/problems.py`, `trash.py` | Problem kinds `no_area` and `reveal_only` (`Question.accepted`, `POST /api/questions/<id>/accept/`); deleted items (`GET /api/admin/deleted/`, `.../restore/`, `.../purge/`, `.../questions/<id>/`) with cascading purge |
| `backend/exams/tests/` | Django tests against Azurite: every test gets its own prefixed tables and containers (`support.StorageTestCase`), so they run in parallel; fixture bank in `fixtures/` |
| `exporter/` | PDF worker (no HTTP server): pandoc + LuaLaTeX. `app/worker.py` takes one request from the `export-requests` queue (`--forever` locally, `--once` as a queue-triggered job); a malformed message is dropped, a message is deleted only after the PDF is stored, dropped after 3 attempts; `storage.update_record` uses the ETag; the visibility timeout (70 min) exceeds the worst build. `app/weekly.py` asks the site, one exam per request with one retry, to queue a rebuild of every PDF and exits 1 if any exam failed. It reads data through the API with the `EXPORT_SERVICE_TOKEN` bearer. The TeX and pandoc subprocesses get only a minimal environment (`compile.tool_environment`). Pipeline `fetch.py` → `convert.py` → `model.py` → `render.py` (Jinja with `((( )))` delimiters) → `compile.py` |
| `deploy/` | `deploy.sh`, `scripts/entra_redirect.sh` (appends the Static Web App's callback to the shared registration, never replaces the list), `exporter.Dockerfile`, `importer.Dockerfile` (question banks for the import job), `extractor.Dockerfile` (backend + poppler running `process_imports --once`; not deployed yet) |
| `deploy/terraform/` | One resource group `rg-certprepper`, no virtual network. `api.tf` (Static Web App Standard with custom Entra sign-in, Flex Consumption plan and Function, `function_max_instances` default 100), `storage.tf` (shared-key access off), `jobs.tf` (Container Apps environment; PDF worker via `azapi`, weekly rebuild Sunday 02:00 UTC with a 1 h timeout and no retry, manual importer), `foundry.tf` (AI Foundry account with `embeddings` and `chat` deployments for later AI features, key in Key Vault), `budget.tf` (alert at 80% actual and 100% forecast of `monthly_budget`, default 15, to `entra_admin_emails`), `keyvault.tf`, `registry.tf`, `monitoring.tf` (Log Analytics 0.1 GB/day cap, Application Insights), `entra.tf`. `extra_tags` (in the git-ignored `terraform.tfvars`) declares the tags the subscription adds, so plans stay quiet |
| `frontend/src/` | `api.js` + `apiErrors.js` (401 or a 403 about authentication fires `auth:expired`; other 403s are normal errors), `requestCache.js` (generation counter), `auth.jsx` + `authStart.js` + `badges.js`. Pure logic with Vitest tests next to it: `grading.js`, `pagination.js`, `dragDrop.js`, `filters.js`, `filterGroups.js`, `search.js`, `levels.js`, `flags.js`, `format.js` (one locale), `listOps.js`, `draftConvert.js`, `draftValidate.js`, `examFlow.js`, `examMode.js`, `examSession.js`, `rebuildProgress.js`, `catalogPending.js`, `tabKeys.js`, `focusTrap.js` |
| `frontend/src/hooks/` | `useFetch` (returns `reload`), `useAction` (async actions that never leave a rejection), `usePopover`, `useBadges`, `useRunnerParams`, `useClampedPage`, `useProblemActions`, `useExamSession`, `useRebuildQueue`, `useCounter` |
| `frontend/src/components/` | Shared: `Dialog` (portalled, focus trap and restore, inert page), `ConfirmDialog`, `QuestionPreviewDialog`, `Switch`, `Segmented`, `Tabs` (roving tabindex, arrow keys), `Breadcrumbs`, `Status` (takes `fetch={x}`), `ErrorBoundary`, `ErrorNote`; `QuestionCard` (reports graded checks through `onChecked`), `questions/` (one renderer per type; drag and drop works by dragging or by tapping an item and then a target, also with the keyboard, via `dragDrop.tapAction`), `editor/` (`SectionCard`, `TypeSwitcher`, `EditorRail` with `SimilarPanel` and `PreviewPane`, `EditorFooter` with `ErrorSummary` and `DuplicateConfirm`, per-type forms, `Field` ties labels to controls; `hooks/useQuestionEditor.js` holds the draft, validation and save flow, `useSimilarQuestions` the debounced search; `similarity.js`, `editorProblems.js`, `draftDirty.js` are the tested pure parts), `exam/` (exam mode views), `FlagDialog/FlagActions/FlagReview`, `LevelAccordions`, `ExportDialog` |
| `frontend/src/pages/` | Home, ExamList (level accordions, all open at first, closed ones remembered), ExamLanding, ExamRunner (paging, filters, `retired=` select, state in the URL), ExamMode (setup, running, self-check, result; session in `localStorage`, the clock is a stored deadline; scenario lock after a warning; 70% passes; one point per solution), Review (tabs To verify, Problems, Flags, Retired), MyFlags, QuestionEditor (four numbered section cards, a sticky right rail with similar questions and the live preview, a footer with the problem list; a bottom sheet below 1100 px; an unsaved-changes guard; a very likely duplicate asks once before saving), Login, Settings, `admin/` (tabs in the URL: Overview, Catalog with levels editor, Questions with preview, PDFs, Users with last activity, Deleted) |
| `frontend/src/{pages/Imports,pages/ImportJob,components/import/,importStatus.js}` | Import screens at `/import` (user menu → Import questions): drop zone and list of imports, details step (existing exam or a new one), progress polling, review with filter tabs (All, Needs attention, Possible duplicates, Clean, To add, Discarded, Added), candidate cards (`QuestionCard` preview, issue chips, closest existing questions via `MatchCard`, Add/Edit/Discard), `CandidateEditDialog` (the editor's form parts), bulk buttons and a sticky commit bar. `importStatus.js` holds the tested pure logic |
| `frontend/public/staticwebapp.config.json` | SPA fallback (excluding `/api`, `/.auth` and files) and the custom Entra provider (`__ENTRA_TENANT_ID__` replaced at deploy time) |
| `frontend/src/styles/` | Plain CSS. Tokens in `base.css` (`:root` = dark, incl. `--overlay`, `--glow`, `--app-bar-height`, `--z-*`, `--series-*`, `--color-on-danger`); light tokens and overrides in `light.css` (imported last). Use tokens, never raw colors. Write files in place (see Workarounds) |
| `frontend/src/assets/providers/<slug>.svg` | Local provider logos, bundled by Vite via `import.meta.glob`. A missing logo falls back to the initial |

## Conventions

- **Language specifics:** Follow the path-scoped rules for each language (Python, JS/TS, Bash, Java, C#). Where they are silent, follow the language's standard style guide and the patterns already in the file.
- **Naming:** Use descriptive names over abbreviations, and the casing convention of the language. Booleans read as questions (`is_ready`, `hasAccess`). Functions are verbs, and types are nouns. Match the existing names in the codebase before introducing new patterns.
- **Error handling:** Validate input at system boundaries (CLI args, files, network, external APIs), and trust internal code. Fail fast with specific error types and messages that name the bad value. Keep the cause when wrapping errors. Never swallow errors silently (no empty catch blocks). Catch only what you can handle, and let the rest propagate.
- **Testing:** Use the test framework the project already uses. Every behavior change comes with a test. Tests are fast, deterministic, offline and independent of each other. Test behavior through public interfaces, not implementation details. Mock only at external boundaries (network, time, filesystem, subprocess).
- **Visual style:** both themes share layout and controls (pill theme toggle, real switches, pill segmented controls and chips, rounded cards, max width `--page-width` 1240px); labels are written in sentence case. Dark = terminal: graphite, amber accent, IBM Plex Sans + Mono, `##` headings, `# ` hints, `:~$` brand, title-bar question cards. Light = modern: Inter, indigo accent, soft shadows, no terminal cues (`styles/light.css`, all rules under `[data-theme='light']`; `--font-mono` maps to Inter there, real code uses `--font-code`). Deliberately distinct from hilberer.dev.
- **Roles:** `User.role` ∈ user/maintainer/admin; maintainers get exams assigned in `User.maintained_exams` (set on the Admin page). All rules live in `backend/exams/permissions.py` (`Permissions`): maintain = admin or listed maintainer; edit question = maintainer, or creator (by username) while Unverified; delete/verify = maintainer; deleting exams/providers = admin (typed confirmation in the UI); deleting is soft, restoring and deleting for good are admin-only (Admin → Deleted). Any edit resets a question to Unverified. Question ids are `<exam-slug>.<number>`, panel ids hashes; area ids are numbers per exam.
- **Auth:** `AUTH_MODE` = `local` (username/password users from `.env`, signed-cookie session), `entra` (msal server-side flow in `entra.py`, for local use against the real tenant), `both`, or `swa` (Azure). **Static Web Apps drops `Set-Cookie` from API responses**, so behind it there are no cookies at all: the Static Web App signs people in (`/.auth/login/aad`, `/.auth/logout`) and sends the identity in the `x-ms-client-principal` header, which `swa.swa_user` turns into a user (id `swa-<userId>`, username = email, first sign-in registers it as `user`, `ENTRA_ADMIN_EMAILS` are promoted, never demoted). The header is only trusted because the Function accepts requests from the Static Web App alone. Unsafe requests need `X-Requested-With: CertPrepper` (`UserAuthentication`; cross-site forms cannot send it) instead of CSRF tokens. The header has no name claim, so the frontend reads it from `/.auth/me` and `PATCH`es `/api/auth/profile/`. The PDF workers use the `EXPORT_SERVICE_TOKEN` bearer (read-only service user). The whole app needs a login; only `/api/health/` and `/api/auth/config/` are public. `api.js` fires `auth:expired` on 401 or an authentication 403.
- **Theme:** dark by default; `ThemeToggle` sets `data-theme` on `<html>` and stores it in `localStorage`; `index.html` applies it before first paint.
- **Filters:** `GET /api/exams/<slug>/questions/?area=<id>&area=none&context=case_study` — OR within a key, AND across keys, no param = all; `verified_only=1` hides unverified questions (also scopes exam-detail counts); `context` ∈ `scenario|case_study|none` (else 400). Exam detail returns `areas` and `contexts` with counts.
- **Exports:** `backend/exams/exports.py` (options validation, cache key, state, `variants_for`) and `export_views.py`. A PDF is identified by `sha1(normalized options)`. Users only download pre-built PDFs: `variants_for(exam)` crosses the three content variants (questions only / with solutions / with solutions and explanations) with `case_studies` and `scenarios` placement (appendix or inline), only for the panel kinds the exam has (`Exam.counts` carries `case_study` and `scenario`; 3 PDFs without panels, up to 12 with both). `Exam.version` changes on every content write (`lifecycle.recount`; an import of an unchanged source does not count), so a stored PDF is `ready` while its `source_version` matches, `outdated` (still downloadable) afterwards, `building` while queued, `failed` with the error. Unverified variants (`variants_for(exam, True)`, listed with `GET .../exports/?unverified=1`, options `unverified: true`) are not pre-built and not in the weekly job: any user may ask for one with `POST /api/exams/<slug>/exports/` `{key}` (queued once, rebuilt when outdated, polled through the same list, with a note in the dialog that it can take a while). Otherwise only admins build: the same `POST` for the ready-made keys, `POST /api/exams/<slug>/exports/refresh/` (all of an exam), `POST /api/admin/exports/refresh/` `{mode: outdated|all, exam?}` (also used by the weekly job). Files are served at `/api/exports/<provider>/<exam>/<key>.pdf` behind login.
- **Uploads:** user images and provider logos live in the `uploads` blob container, exam source images in `media`; both are streamed behind login at `/uploads/` and `/media/`.
- **Read cache:** `frontend/src/requestCache.js` keeps GET answers for providers, exam lists/details and question pages for 5 minutes in memory (copies in and out); any write except auth (not login/logout), progress, attempts, exam start and exports clears it, so your own edits show at once and other people's after at most 5 minutes. Progress, attempts, review, admin and auth reads are never cached. The "waking up" hint in `Status.jsx` appears after 15 s.
- **PDF failure reasons:** the worker stores up to 2,000 characters in `ExportRecord.error`: `compile.error_summary` (first LaTeX `!` error with its `l.<n>` line), pandoc's stderr (`ConvertError`), timeouts, backend errors; `exports.variant_status` returns it as `error` for failed PDFs.
- **Scenario lock:** entering the scenario group first shows a warning (`ScenarioWarning`, with "Not yet, go back"); after confirming, a scenario question that is left is locked for good (no Previous, navigator or overview access) and scenario questions open strictly in order; ordinary questions stay open until the end of the time (`reachableIndexes`, `lockAfterLeaving` in `examMode.js`; `locked` and `scenarioAcknowledged` live in the stored session).
- **Exam scoring:** every solution is one point (dropdown blank, drag-drop slot, statement, a correct choice; a reveal question is worth 1 by self-grading). Choices earn a point per correct tick and lose one per wrong tick, never below 0. Default time is 1.5 min per question, default size `min(60, available)`. Blank questions count 0; when time runs out the exam stops and goes to the self-check. Grading is client-side (answers are in the API response).
- **API shape:** questions are served as `{number, type, stem, explanation, answer_text, payload, flags, panel}`; `payload` keeps the source field names (`choices`, `blanks`, `templateMode`, …).
- **Dependencies:** Prefer the standard library, then existing dependencies. Add a new one only if it saves substantial code, is actively maintained, and has a compatible license. Declare it in the project's manifest (`pyproject.toml`, `package.json`, `pom.xml`/`build.gradle`, `.csproj`) with a version constraint, use the lock file of the existing package manager, and keep dev-only tools out of the runtime dependencies. Record every new dependency and why it was added in this file.
- **Current dependencies:** exporter: httpx (calls the API), azure-storage-* and azure-identity (queue, blobs, records), jinja2 (LaTeX templates), pillow (image checks/conversion); system: TeX Live LuaLaTeX + latex-extra, pandoc, Inter + JetBrains Mono fonts, poppler (tests). Django, djangorestframework (API), azure-data-tables + azure-storage-blob (storage), azure-identity (managed identity in Azure), msal (Entra sign-in, Microsoft's own client), azure-functions (WSGI adapter that runs Django on Functions); numpy (one matrix product for the closest-question search of bulk imports, imported lazily so the API's cold start is unaffected); pillow (crops the exhibits of PDF imports from page renders, imported lazily); react, react-dom, react-router-dom (routing), marked + dompurify (safe Markdown); dev: vite, @vitejs/plugin-react, vitest, @azure/static-web-apps-cli (deploy built frontend).

---

## Pitfalls

### Known issues

- Retired exams are marked only by a `" Retired"` suffix on `exam_title` (9 Microsoft exams); every question's `status` is `"Verified"`. The importer strips the suffix and sets `is_retired`, but never clears it, so retired toggles from the Admin page survive re-imports. Location: `backend/exams/importer.py`
- Re-importing upserts an exam's imported questions (readers never see a gap) and deletes only numbers gone from the source. A question a person verified (`verified_by` set) or retired is never touched by the import or by `question_edits`; unverified ones are overwritten, with status, area, accepted and deleted carried over by number. Location: `backend/exams/importer.py`
- Every delete is a soft delete (`deleted_at` on questions, exams and providers; deleted items are skipped by `questions.scan`, `catalog.list_*` and `get_*` unless `include_deleted=True`). A provider's exams are stamped with the provider's time and come back with it. The importer leaves deleted exams alone and keeps deleted imported questions deleted. A deleted question's number is never reused (`next_number` counts deleted rows). Location: `backend/exams/trash.py`, `store/lifecycle.py`, `store/questions.py`
- `topic` is null on 256 source questions; they get no `Area`. Location: `exam_questions/**`
- The importer only replaces imported questions (`created_by` empty), updates case studies in place (panel id = hash of `ref`), and fails if a source number is already used by a user submission. Exam counts (`Exam.counts`) are denormalized and refreshed by `lifecycle.recount` after every question write; a write path that forgets it leaves Home and the review badge stale. Location: `backend/exams/importer.py`, `store/lifecycle.py`
- Source questions whose data contradicted itself were answered from Microsoft Learn with new explanations (Unverified until a human checks them): az-801 #130 (Serial console + Boot diagnostics), sc-300 #335 (Auto apply + Remove access), mb-230 #174 (3/3/3; its requirements were lost, so the stem states the assumption). ai-901 #150 had no question text and is deleted by an edit entry. az-801 #103/#318 and ms-102 #67/#114 are the same task in two portal layouts.
- Table Storage has no joins, counts or offsets: question lists scan one exam partition (≤ ~600 light rows) and page in Python; the Admin statistics scan `created_by ne ''` / `verified_at ne ''` across the questions table. Property limits: 32K characters per string property (documents are chunked, max 480K characters), 100 operations / 4 MB per transaction, query parameters must be separated from parentheses by spaces. Location: `backend/exams/store/`
- Terraform state is local (`deploy/terraform/terraform.tfstate`, git-ignored, contains secrets); `terraform.tfvars` is git-ignored too. Storage accepts only Entra tokens (shared keys are off), so connection strings do not work anywhere; a dev machine reaches it with `az login` and the right data role (`DefaultAzureCredential` outside Docker), or through the importer job (`deploy.sh data`). Flex Consumption cold starts apply to the API; the free grants (Functions Flex, Container Apps 180,000 vCPU-s per month) cover normal use. Static Web Apps limits: API requests max 45 s, Standard plan needed for the linked backend and custom sign-in. The Azure management API from some networks resets connections now and then; rerun `deploy.sh apply` (with `IMAGE_TAG`) instead of rebuilding.
- The weekly full rebuild is about 675 PDFs at 60–120 s each on a 1 vCPU / 2 GiB worker (roughly 175,000–350,000 vCPU-s a month), which can pass the Container Apps free grant (180,000 vCPU-s); kept on purpose, the budget alert (15 €) is the safety net, and `mode: outdated` is the cheaper alternative. Location: `exporter/app/weekly.py`
- A Function deployment can take a few minutes to show up and sometimes never does: a `deploy.sh static` once printed success while the old code kept running, and extras around the upload broke it (appending a file to the zip, setting an app setting or restarting before or after the upload); a plain single-zip upload worked every time. `deploy.sh api` copies `backend/`, writes `exams/build_info.py` with a build id, zips once, uploads, and waits up to 15 minutes until `/api/health/` reports that id (failing loudly otherwise). Flex keeps no deployment logs (enable Application Insights). Location: `deploy/deploy.sh`, `exams/views.py`
- Running Terraform by hand needs `TF_VAR_image_tag` set to the tag the jobs actually run (`az containerapp job show ... --query properties.template.containers[0].image`), or the plan rolls the job images back to an older tag; `deploy.sh plan` and `apply` therefore require `IMAGE_TAG`. The subscription adds `createdBy`, `env` and `owner` tags to every resource; `extra_tags` in `terraform.tfvars` declares them, otherwise every plan shows 17 harmless changes. Foundry resources accept one change at a time (project, then deployments are chained with `depends_on`). The Foundry key is empty in Terraform's state while `local_auth_enabled` is off, so turning key access on needs its own apply before the Key Vault secret can hold it. The jobs do not get the key yet (add a Container Apps secret from Key Vault when a backfill needs it). Location: `deploy/terraform/foundry.tf`
- Local tests and the dev stack need Azurite running (`docker compose up -d azurite`); `docker compose run --rm --no-deps backend python manage.py test --parallel 4` is the fast way to run the suite. `store/clients.py` caches one storage client per service, because a new client per call opened a connection each time and exhausted local ports in parallel runs.
- **PDF export:** drag and drop always renders as lettered items box → optional template with dashed drop zones → targets table (solution: same table with correct item); dropdowns keep solid number badges, so the types never look alike. Case studies/scenarios go to an appendix (A.1, A.2, … with page references) by default, or before their first question with `panels=inline`. Questions are measured by LaTeX first: question (+ solution) are placed as one unbreakable unit when they fit on a page; otherwise the question stays whole and the solution follows; only a question taller than a page may split. Measured: MB-330 (439 q.) ~70 s, AZ-104 (593 q., 376 images) ~120 s.
- Exporter LaTeX pitfalls: no verbatim anywhere (bodies are captured with `NewEnviron` and typeset twice; code becomes `codetext`); terminate control words before template values (`\enspace{}((( x )))`); escape every plain string (`latex_escape`; single-line fields such as options, items and answers use `breakable_escape`, which also collapses line breaks); pandoc runs with raw TeX disabled and `--no-highlight`; `openin_any` cannot be restricted because luaotfload reads its cache by absolute path.
- The Entra app registration is the shared `open-webui-fabric-mcp` one (id in `.env`): CertPrepper only appends its callback URIs to `web.redirectUris`; never replace the list, the Open WebUI URIs live there too. Entra sign-in itself can only be tried by a person in a browser (MFA); tests mock msal.
- Vite proxies `/api`, `/media`, `/uploads` and `/exports` to the backend; a new backend URL prefix must be added to `frontend/vite.config.js` or the browser gets `index.html` instead.
- Playwright's first synthetic `drag_to` on a fresh page fires no HTML5 drag events, and drops under the sticky app bar miss. In UI checks do one warm-up drag and use a tall viewport.
- If containers fail with "network … not found" after the stack was deleted outside compose, run `docker compose down` (keeps volumes) and `up` again.

- `az containerapp job start --args` rejects arguments that start with a dash (`embed --check` failed with "unrecognized arguments"), a value is never split, so `run_manage_command` sets `MANAGE_ARGS` and runs `sh run_manage.sh` (the script is in the image). A job's logs vanish when its replica ends: capture them with `az containerapp job logs show` while it runs. The embeddings backfill job (`deploy.sh embed`) ended Failed three times on 2026-11-02 for an unknown reason; each run only fills what is missing.
- A Container Apps job start with `--command/--args` is ignored unless `--image` is given too, and an override replaces the job's whole environment (including `DJANGO_SECRET_KEY`), so `deploy.sh run_manage_command` passes the image and the job's env along. Job logs are not in Log Analytics; they can only be read with `az containerapp job logs show` while the replica runs.
- The exporter assumes every question has a complete payload (all of `choices, answers, blanks, statements, columns, slots, items, template, templateMode, reuse`); questions converted by `question_edits` once stored only their own keys and made whole exams fail with `KeyError: 'statements'`. `full_payload` now fills the keys in the API, in edits and (defensively) in the exporter, and the exporter retries 5xx and transport errors three times.
- `useFetch` keeps the last good data when a refresh fails; PDF status polling (admin PDFs tab, export dialog) continues after a failed poll. Before, one failed poll cleared the data and stopped the polling.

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

- [ ] Bulk import of PDF dumps (designed in `docs/bulk-upload.md`, spike results in section 14b): page windows read by a multimodal model, stitching, hotspot conversion, area mapping; needs the extractor image and job, direct-to-storage upload with SAS and CORS, Terraform, deploy targets. `llm.py` and `pdf_prepare.py` exist; nothing calls them yet.
- [ ] Later: use the multimodal chat model in Foundry to read the image of a reveal-only answer and propose the text for the reviewer.
- [ ] Calibrate `SIMILARITY_THRESHOLD` and `SIMILARITY_STRONG` on the real Foundry vectors (`deploy.sh similar --exam az-801`, known duplicate pairs az-801 #103/#318 and ms-102 #67/#114), then set the defaults in `config/settings.py`.
