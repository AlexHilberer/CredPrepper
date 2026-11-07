# CertPrepper

Practice certification exams from your own question banks. Pick a provider, an exam and an area, answer questions the way the real exam asks them, take a timed mock exam, and download PDFs for offline study.

Runs on your machine with Docker Compose, or on Azure for a few euros a month.

## Features

- **Practice runner** for five question types (multiple choice, dropdown, drag and drop, yes/no statements, custom) with filters, paging, instant checking and progress tracking.
- **Exam mode**: a timed mock exam with a case study first and a scenario last, a pass mark, scoring per area and a history of attempts.
- **Exam pages** with a description, the official weighting of the skill areas where the provider publishes one, and a link to the official exam page. Provider pages group exams by the provider's own levels (for example Fundamentals, Associate, Expert, Specialty).
- **Community quality**: anyone can add questions or flag a question as retired or wrong; maintainers review, verify, retire or fix them.
- **Bulk import** of questions from PDF dumps (read by a multimodal model, up to 600 MB), or scraper JSON and ZIP files: every question is validated, compared with the exam's existing questions (closest three, with scores), reviewed and edited by the uploader, then added as unverified.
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

The first start creates the storage, the users from `.env` and imports every bank in `exam_questions/` (about a minute for ~130 exams).

| What | Where |
|---|---|
| App | http://localhost:5173 |
| API | http://localhost:8000/api/ |
| Storage emulator (Azurite) | ports 10000 and 10002 |

Sign in with the `DJANGO_SUPERUSER_*` (admin) or `TEST_USER_*` account from `.env`.

Import again after changing a bank:

```bash
docker compose exec backend python manage.py import_exams /data
```

The import keeps everything people did in the app: questions a person verified or retired are never overwritten, statuses and areas stay, and unchanged exams are skipped.

## Configuration

Local settings live in `.env` (copy `.env.example`).

| Variable | Purpose |
|---|---|
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_PASSWORD` | Admin account created on every start |
| `TEST_USER_USERNAME`, `TEST_USER_PASSWORD`, `TEST_USER_ROLE` | Second account (role `user`, `maintainer` or `admin`) |
| `AUTH_MODE` | `local`, `entra`, `both` (`swa` is set by the Azure deployment) |
| `PUBLIC_URL`, `ENTRA_*` | Microsoft sign-in, needed for `entra` and for deployment |
| `STORAGE_CONNECTION_STRING` | Empty uses Azurite; set to target an Azure storage account |
| `FOUNDRY_ENDPOINT`, `FOUNDRY_API_KEY`, `FOUNDRY_EMBEDDINGS_DEPLOYMENT` | Duplicate detection with Azure AI Foundry embeddings; empty turns it off, `FOUNDRY_ENDPOINT=fake` uses a local test embedder |
| `SIMILARITY_THRESHOLD`, `SIMILARITY_STRONG` | Score from which a question counts as similar (0.85) or very likely a duplicate (0.93) |

## Tests

```bash
docker compose up -d azurite
docker compose exec backend python manage.py test --parallel 4   # about a minute
docker compose exec backend python manage.py test exams.tests.questions   # one area only
docker compose exec frontend npm test                            # Vitest
docker compose exec exporter pytest -q                           # PDF worker
```

Backend tests run against Azurite and give every test its own tables, so they can run in parallel.

## Deployment to Azure

`deploy/deploy.sh` builds and ships everything; Terraform in `deploy/terraform` describes one resource group:

- a Static Web App (React build and Entra sign-in) in front of a Flex Consumption Function running Django,
- a storage account that only Entra identities can use (tables, blobs, a queue),
- Container Apps jobs for PDF builds and data imports, a Container Registry, a Key Vault, Application Insights, a budget alert.

```bash
az login
deploy/deploy.sh up          # first deployment: registry, images, infrastructure, site
deploy/deploy.sh static      # API and frontend only
deploy/deploy.sh data        # import the question banks as a job
deploy/deploy.sh edits       # apply the checked-in question edits and exam info
```

It needs `az`, Terraform, Docker, Node and the `ENTRA_*` values in `.env`; `AUTO_APPROVE=1` skips confirmations. Other targets: `plan`, `apply`, `api`, `frontend`, `all`, `destroy` (`plan` and `apply` need `IMAGE_TAG`, the tag of the images already in the registry). Terraform state is local and contains secrets, keep it out of version control.

## Data format

An exam bank is a folder `exam_questions/<provider>/<exam>/` with `<exam>.json` (`exam_code`, `exam_title`, `provider`, `questions[]`), and optional `images/`, `scenarios/` and `case_studies/`. Question text, answers and explanations are Markdown with relative image links. See [ARCHITECTURE.md](ARCHITECTURE.md#data-format) for the question fields.

## Project layout

| Path | Contents |
|---|---|
| `backend/` | Django + DRF API (`exams/` with the storage layer, views, importer), Azure Functions entry point |
| `frontend/` | React 18 + Vite app, Vitest tests |
| `exporter/` | PDF worker (pandoc + LuaLaTeX) |
| `docs/` | **Technical management document** (`technical-management.md`: how every part works, with diagrams), the public question format (`question-schema.md`), analytics events and queries (`analytics.md`), the importer's design history (`bulk-upload.md`) |
| `deploy/` | `deploy.sh`, Dockerfiles, Terraform |
| `exam_questions/` | Your question banks (git-ignored) |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | The short overview; the detail is in `docs/technical-management.md` |
| [`CLAUDE.md`](CLAUDE.md) | Conventions, commands and the file-by-file map |

## Assistants (MCP)

`docker compose up` also starts the MCP server on http://localhost:8001/mcp with password sign-in (the users from `.env`). In Azure it is a Container App (output `mcp_url`); Settings → Assistants shows the address to add as a custom connector in Claude, ChatGPT or any MCP client.

## Backup and restore

Everything the app stores (all tables, the images and the duplicate-search vectors) can be written to a backup and read back into a fresh instance, so a broken Azure setup is not the end.

```
deploy/deploy.sh backup                       # write a backup now (a weekly job does it too)
deploy/deploy.sh restore                      # read the latest backup into the current, empty system
deploy/deploy.sh redeploy                     # clean new instance: up + restore
python manage.py backup_data / restore_data   # the same commands, locally or in any job
```

Backups go to the `backups` container of the storage account; set `backup_storage_account_id` in `terraform.tfvars` to keep them in another account instead. A restore refuses a system that already holds data unless you pass `--overwrite`. Details and the recovery steps are in `docs/technical-management.md`, chapter 18.3.

## Stack

Django 5 and Django REST framework (API only, no relational database), Azure Table and Blob Storage with Azurite locally, React 18 with Vite in plain JavaScript, pandoc and LuaLaTeX for PDFs, Docker Compose for development, Terraform for Azure.
