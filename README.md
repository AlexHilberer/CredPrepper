# CertPrepper

Practice certification exams from your own question banks. Pick a provider, an exam and an area, answer questions the way the real exam asks them, take a timed mock exam, and download PDFs for offline study.

Runs on your machine with Docker Compose, or on Azure for a few euros a month. The repository folder is called `ExamPreparer`; the product, the Azure resources and the stored data all use the name CertPrepper.

## Contents

- [Features](#features) · [Quick start](#quick-start) · [How it fits together](#how-it-fits-together) · [Glossary](#glossary)
- [Repository map](#repository-map) · [Rules for the code](#rules-for-the-code) · [Commands](#commands)
- [Configuration](#configuration) · [Sign-in and roles](#sign-in-and-roles) · [Data format](#data-format)
- [Deployment to Azure](#deployment-to-azure) · [Backup and restore](#backup-and-restore) · [History](#history) · [Known gaps](#known-gaps)

## Features

- **Practice runner** for five question types (multiple choice, dropdown, drag and drop, yes/no statements, custom) with filters, paging, instant checking and progress tracking.
- **Exam mode**: a timed mock exam with a case study first and a scenario last, a pass mark, scoring per area and a history of attempts.
- **Exam pages** with a description, the official weighting of the skill areas where the provider publishes one, and a link to the official exam page. Provider pages group exams by the provider's own levels (for example Fundamentals, Associate, Expert, Specialty).
- **Community quality**: anyone can add questions or flag a question as retired or wrong; maintainers review, verify, retire or fix them. Any edit sends a question back to Unverified.
- **Question editor** with live preview, formatting buttons, pictures shown in place of their links and cropped with the mouse (the full original is kept so a crop can be widened again), duplicate detection while typing, and an assistant that turns a pasted picture or description into a question.
- **Bulk import** of questions from PDF dumps (read by a multimodal model, up to 900 MB) or JSON and ZIP files: every question is validated, compared with the exam's existing questions (closest three, with scores), reviewed and edited by the uploader, then added as unverified.
- **Assistants**: connect Claude, ChatGPT or any MCP client (Settings → Assistants shows the address) to practise one question at a time, by voice if you like; sign-in uses OAuth, and progress is shared with the web app.
- **Random order** in practice mixes the questions and, where it makes sense, the answer options; answers you gave are remembered with your progress.
- **Offline PDFs** typeset with LaTeX: questions only, with solutions, or with explanations, built in the background.
- **Admin page** for the catalog, levels, areas, users and roles, PDF builds, statistics and deleted items (every delete can be undone).
- Dark and light themes, Microsoft Entra sign-in in Azure, username and password locally.

## Quick start

You need Docker, and your question banks in `exam_questions/` (not part of the repository, see [Data format](#data-format)).

```bash
cp .env.example .env          # set the passwords
docker compose up --build -d
```

The first start creates the storage, the users from `.env` and queues every package in `exam_questions/` as an import job for the import worker, which reads the pictures and checks the questions with the model when `FOUNDRY_*` is set (all of it takes an hour or more for ~130 exams).

| What | Where |
|---|---|
| App | http://localhost:5173 |
| API | http://localhost:8000/api/ |
| MCP server for assistants | http://localhost:8001/mcp |
| Storage emulator (Azurite) | ports 10000 and 10002 |

Sign in with the `DJANGO_SUPERUSER_*` (admin) or `TEST_USER_*` account from `.env`. Password sign-in needs `AUTH_MODE=local` (or `both`) in `.env`; with `entra` the app sends you to Microsoft.

## How it fits together

```mermaid
flowchart TB
    B["Browser: React app"] --> SWA["Static Web App<br/>sign-in, serves the app, proxies /api"]
    SWA -->|"identity header"| FN["Function: Django + DRF, API only"]
    FN --> ST[("Azure Storage<br/>tables, blobs, queues")]
    FN --> AI["AI Foundry<br/>embeddings and two chat models"]
    FN -->|"queue messages"| JOBS["Container Apps jobs<br/>PDF worker, weekly rebuild, maintenance importer, backup"]
    JOBS --> ST
    JOBS --> AI
    MCP["MCP server<br/>assistants such as Claude"] --> ST
```

Locally Docker Compose runs the same code: Azurite instead of Azure Storage, a password login instead of Static Web Apps, and one container for each worker. There is **no relational database**: everything lives in Azure Table Storage (questions, users, progress, flags, imports), Blob Storage (pictures, uploads, PDFs, import files, backups) and Storage Queues (import and PDF requests).

Models: two chat deployments plus embeddings. The `pdf` deployment (Terra) reads PDFs, converts questions and turns pictures into Markdown; the `assistant` deployment (Luna) looks up PDF answers and drives the question assistant and the voice page; embeddings (`text-embedding-3-small`) power duplicate detection. Without `FOUNDRY_ENDPOINT` all of it is off; `FOUNDRY_ENDPOINT=fake` is a local stand-in for tests.

## Glossary

| Term | Meaning |
|---|---|
| Provider | A certification vendor (for example `microsoft`) with its own levels. |
| Exam | One certification exam of a provider, such as `az-900`. Questions belong to one exam; their ids are `<exam>.<number>`. |
| Package | One exam as an upload package: `exam_questions/<provider>/<exam>/exam.json` (public format) plus `images/`. |
| Area | A skill area of an exam (for example "Describe cloud concepts"); the exam's own list. |
| Panel | A case study or a scenario: text shared by several questions. |
| Question status | Unverified (new or edited) or Verified (checked by a maintainer). Retired questions are hidden from practice. |
| Maintainer | A user who may review, verify and edit the questions of the exams assigned to them. |
| Import job | One uploaded PDF, JSON or ZIP and everything derived from it. |
| Candidate | A question found in an import, waiting for review and a decision. |
| Window | A group of seven PDF pages (two repeated from the one before) sent to the model together. |
| Deployment | A named model endpoint in AI Foundry (`pdf`, `assistant`, `embeddings`). |
| Light column | A small table column that mirrors a field of a stored document so lists can be filtered without downloading the documents. |

## Repository map

Every folder with code has its own README; [`docs/README.md`](docs/README.md) lists them all with one line each. The main places:

| Path | Contents |
|---|---|
| [`backend/`](backend/README.md) | The Django API: [`exams/`](backend/exams/README.md) (the application, split into areas), [`config/`](backend/config/README.md) (settings and tunable limits), [`mcp_server/`](backend/mcp_server/README.md) (the MCP server) |
| [`frontend/`](frontend/README.md) | The React app: [`src/`](frontend/src/README.md), and [`uicheck/`](frontend/uicheck/README.md) with browser checks |
| [`exporter/`](exporter/README.md) | The PDF worker (pandoc and LuaLaTeX) |
| [`deploy/`](deploy/README.md) | `deploy.sh`, the Dockerfiles and [Terraform](deploy/terraform/README.md) |
| `docs/` | The documentation index and the README checker |
| `exam_questions/` | Your question banks (git-ignored) |
| `docker-compose.yml`, `ruff.toml`, `.env.example` | Local stack, Python formatting rules, environment template |

## Rules for the code

**Backend areas** (`backend/exams/`) depend on each other in one direction. A package may import only from the ones above it, never from a package at its own level:

```mermaid
flowchart TB
    core --> store
    store --> ai
    store --> accounts
    ai --> catalog
    accounts --> catalog
    catalog --> questions
    questions --> practice
    questions --> imports
    questions --> exports
    questions --> admin_api
    practice --> assistants
    imports --> assistants
    exports --> assistants
    admin_api --> assistants
    assistants --> media
```

`management/` commands, `backup/` and `tests/` are tooling on top. `tests/architecture/test_layers.py` fails on an upward import. Imports are absolute (`exams.<area>.<module>`). The separate `mcp_server/` package may use `core`, `store`, `ai`, `accounts`, `catalog`, `questions`, `practice` and `assistants`.

**Frontend** (`frontend/src/`): `shared/` imports nothing from the app; `domain/` may use `shared/`; each `features/<name>/` may use `shared/` and `domain/` and no other feature (the editor and the import screens may also use `features/question-form/`); `app/` and `main.jsx` may use everything. Relative imports only. `src/architecture.test.js` fails on a wrong import.

**Every tunable limit** (similarity thresholds, PDF windows, upload limits, timeouts, pagination, exam defaults) is in `backend/config/system.toml`; an environment variable `CERTPREPPER_<SECTION>_<KEY>` overrides a value.

**Style**: Python is formatted with `ruff` and JavaScript with Prettier, both at 120 columns; CSS keeps one rule per line and uses design tokens, never raw colours. After changing files, `python3 docs/check_readmes.py` checks that every folder README still lists its files.

## Commands

```bash
# run
docker compose up --build -d              # azurite, backend, exporter, frontend, import worker, MCP server
docker compose exec backend python manage.py upload_packages /data --auto-approve --no-match    # load the packages again (existing exams are skipped; --replace reloads them)

# test
docker compose up -d azurite
docker compose exec backend python manage.py test --parallel 4     # about a minute
docker compose exec backend python manage.py test exams.tests.questions   # one area
docker compose exec frontend npm test                              # Vitest
docker compose exec exporter pytest -q                             # PDF worker
python3 docs/check_readmes.py                                      # READMEs match the folders

# browser checks (the backend must run with AUTH_MODE=local)
AUTH_MODE=local docker compose up -d --force-recreate backend import-worker
frontend/uicheck/run.sh editor            # or runner, mobile, crop, review_flows ... see frontend/uicheck/README.md
docker compose up -d --force-recreate backend import-worker        # back to the configured sign-in

# format
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v "$PWD":/src -w /src python:3.12-slim sh -c 'pip install -q --user ruff && ~/.local/bin/ruff format backend exporter'
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v "$PWD/frontend":/app -w /app node:20 npx --yes prettier@3.3.3 --write "src/**/*.{js,jsx}" "uicheck/*.js"
```

Backend tests run against Azurite and give every test its own prefixed tables, so they can run in parallel. After editing `frontend/package.json`, refresh the lockfile with `npm install --package-lock-only` in a `node:20` container, rebuild the image and recreate the container with `docker compose up -d --force-recreate -V frontend`.

## Configuration

Local settings live in `.env` (copy `.env.example`).

| Variable | Purpose |
|---|---|
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD` | Admin account, created or updated on every start |
| `TEST_USER_USERNAME`, `TEST_USER_PASSWORD`, `TEST_USER_ROLE` | Second account (role `user`, `maintainer` or `admin`) |
| `AUTH_MODE` | `local`, `entra`, `both` (`swa` is set by the Azure deployment) |
| `PUBLIC_URL`, `ENTRA_*` | Microsoft sign-in, needed for `entra` and for deployment |
| `STORAGE_CONNECTION_STRING` | Empty uses Azurite; Azure uses `STORAGE_ACCOUNT_NAME` with a managed identity |
| `FOUNDRY_ENDPOINT`, `FOUNDRY_API_KEY` | The model service; empty turns every model feature off, `fake` is a test stand-in |
| `FOUNDRY_EMBEDDINGS_DEPLOYMENT`, `FOUNDRY_PDF_DEPLOYMENT`, `FOUNDRY_ASSISTANT_DEPLOYMENT` | The embeddings model, the PDF model (default `pdf`) and the assistant model (default `assistant`) |
| `SIMILARITY_THRESHOLD`, `SIMILARITY_STRONG` | Score from which a question counts as similar (0.85) or very likely a duplicate (0.93) |

[`backend/config/README.md`](backend/config/README.md) lists every setting the backend reads.

## Sign-in and roles

`AUTH_MODE` chooses how people sign in: `local` (username and password, a signed cookie), `entra` (Microsoft sign-in handled by the backend), `both`, or `swa` (Azure: the Static Web App signs people in and passes their identity in a header; the first sign-in registers them as a plain user). The PDF workers use a read-only service token. Everything except the health and auth-config endpoints needs a login.

Roles: **user** (practise, add questions, flag, edit their own unverified questions), **maintainer** (verify, edit and retire the questions of the exams assigned to them, review imports and flags) and **admin** (everything, including the catalog, users, PDF builds, deleted items and permanent deletion). [`backend/exams/accounts/`](backend/exams/accounts/README.md) has the exact rules.

## Data format

An exam package is a folder `exam_questions/<provider>/<exam>/` with `exam.json` in the public format (an `exam` block with code, title, level, official page, description and `retired`, `areas`, `case_studies` as `text` or `html`, and `questions`) and `images/`, referenced by relative links; `exam_questions/providers.json` names each provider and its levels. Zip one package folder and it can be uploaded by hand in the app. The format is specified in [`backend/exams/questions/schema/`](backend/exams/questions/schema/README.md); the loader and the pipeline are described in [`backend/exams/imports/`](backend/exams/imports/README.md).

Loading a package is an admin action: existing exams are skipped unless `--replace`, which deletes the exam's questions and loads the package fresh (alpha rule, nothing is merged).

## Deployment to Azure

`deploy/deploy.sh` builds and ships everything; Terraform in `deploy/terraform` describes one resource group:

- a Static Web App (React build and Entra sign-in) in front of a Flex Consumption Function running Django,
- a storage account that only Entra identities can use (tables, blobs, queues),
- Container Apps jobs for PDF builds, imports, backups and data loads, a Container Registry, a Key Vault, Application Insights, an AI Foundry account with the three deployments, and a budget alert.

```bash
az login
deploy/deploy.sh up          # first deployment: registry, images, infrastructure, site
deploy/deploy.sh static      # API and frontend only
manage.py upload_packages exam_questions --auto-approve --no-match   # load the packages (see deploy/README.md for the Azure settings)
```

It needs `az`, Terraform, Docker, Node and the `ENTRA_*` values in `.env`; `AUTO_APPROVE=1` skips confirmations. Every command and the gotchas are in [`deploy/README.md`](deploy/README.md). Terraform state is local and contains secrets; keep it out of version control.

## Backup and restore

Everything the app stores (all tables except the import state and the sign-in token tables, the pictures and the duplicate-search vectors) can be written to a backup and read back into a fresh instance, so a broken Azure setup is not the end.

```bash
deploy/deploy.sh backup                       # write a backup now (a weekly job does it too)
deploy/deploy.sh restore                      # read the latest backup into the current, empty system
deploy/deploy.sh snapshot                     # back up now, then read that backup back completely (fails loudly)
deploy/deploy.sh restore-check [stamp]        # verify the latest or a named backup without writing
deploy/deploy.sh bank-export [dir]            # write the question bank as portable v2 packages (from your machine)
deploy/deploy.sh redeploy                     # clean new instance: up + restore
python manage.py backup_data / restore_data   # the same commands, locally or in any job
```

Backups go to the `backups` container of the storage account, or to another account if `backup_storage_account_id` is set in `terraform.tfvars`. A restore refuses a system that already holds data unless you pass `--overwrite`. `deploy.sh up` takes a snapshot first when a deployment exists (`SKIP_SNAPSHOT=1` skips it). The weekly backup job runs even when `scheduled_jobs` is false (`backup_enabled`), and `create_backup_account = true` adds a separate GRS account for the backups. What a backup holds and the step-by-step recovery are in [`docs/runbook-recovery.md`](docs/runbook-recovery.md); the format is in [`backend/exams/backup/`](backend/exams/backup/README.md).

## History

The code was regrouped into the areas described above in one restructuring. The last commit before it is `7d7325498290d619a7039c571d78f3c35e27b205`, tagged `pre-restructure`. To look at the old layout run `git checkout pre-restructure`; to start a branch from it run `git switch -c old-layout pre-restructure`.

## Known gaps

- Snowflake publishes its domain weightings only in study-guide PDFs that could not be read, so SnowPro descriptions have no skills-measured list; ISTQB pages publish none either.
- Several question banks follow older outlines than the official pages, so area names can differ from the weighting in an exam description.
- Some exams are flagged retired in the data although the provider lists them as active or retiring later; check the flags in Admin → Catalog.
- Imports in Azure were deployed but not yet exercised with a real upload there.
- The MCP identity can write every table; scoping it by role condition was not tried.
- A ZIP whose pictures add up to well over 1 GB would exhaust the memory of the import agent's sandbox.
- The MCP server is untested with a real client (the author's plan blocks MCP connectors); the voice page was not tried on a phone.
- Backups are only as good as their last `deploy.sh restore-check`: no scheduled check exists, and a recovery of a lost deployment has not been rehearsed.
- The new Terra and Luna deployments were not exercised against AI Foundry; the request options (`reasoning_effort` of `low` or `medium`, strict JSON schemas, pictures) are assumed to be accepted.
- The browser analytics drop boolean properties, so `helper_turn.changed` and `question_edited.verified` never arrive (see [`frontend/src/shared/lib/`](frontend/src/shared/lib/README.md)).
