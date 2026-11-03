# CertPrepper architecture

How the system fits together today. Rules and the file-by-file map live in `CLAUDE.md`; how to run it is in `README.md`.

## Overview

```
browser ──▶ Static Web App (React build, Entra sign-in, proxies /api)
               │ x-ms-client-principal header
               ▼
            Flex Consumption Function ── Django + DRF (API only, no relational database)
               │ Entra identity (managed identity)
               ▼
            Storage account: Tables (data), Blobs (images, PDFs), Queue (PDF requests)
               ▲
            Container Apps jobs: PDF worker (queue-triggered), weekly rebuild, importer
```

Locally Docker Compose runs the same code with Azurite instead of Azure: `azurite`, `backend` (Django dev server, `AUTH_MODE=local`), `exporter` (PDF worker) and `frontend` (Vite with hot reload, proxying `/api`).

## Data format

An exam bank is `exam_questions/<provider>/<exam>/<exam>.json` with `exam_code, exam_title, provider, questions[]`, plus `images/`, `scenarios/` and `case_studies/`. A question has `number, type, stemRaw, explanation, answerText, topic, choices, answers, blanks, statements, columns, slots, items, template, templateMode, reuse` and optional case study or scenario references.

- Types: `multiple_choice`, `dropdown`, `drag_drop`, `statements` (Yes/No) and `answer_reveal` (hotspot, graded by the user).
- Text is Markdown with relative image links, rewritten by the importer to `/api/media/...`.
- A `topic` becomes an area of the exam; a retired exam is marked by a `" Retired"` suffix on its title.
- The API serves questions as `{number, type, stem, explanation, answer_text, payload, flags, panel}`; `payload` keeps the source field names.

## Storage

Tables hold JSON documents in chunked string properties (32K characters each, 480K maximum) plus a few light columns, so counts, filters and paging scan without downloading documents.

| Table | Partition / row | Content |
|---|---|---|
| `providers`, `exams` | fixed / slug | Provider (levels, logo), exam (areas, counts, version, description, level) |
| `panels` | exam / id | Case studies and scenarios |
| `questions` | exam / zero-padded number | Questions with light columns (status, type, area, panel kind, accepted, retired, deleted) |
| `users` | fixed / id | Role, maintained exams, preferences, last activity |
| `exports` | exam / key | PDF build state |
| `progress`, `attempts` | exam, user / ... | Per-user results and exam history |
| `flags` | exam / number and id | User flags on questions |

Table Storage has no joins, counts or offsets, so a question list scans one exam partition (a few hundred light rows) and pages in Python. Blobs: `media` (source images), `uploads` (user images, logos), `exports` (PDFs), `function-packages`. Everything is streamed to signed-in users only.

## Identity and permissions

- `AUTH_MODE`: `local` (username/password users from `.env`), `entra` (server-side Microsoft flow), `both`, or `swa` (Azure).
- Behind Static Web Apps there are no cookies: the platform signs people in and sends the identity in `x-ms-client-principal`, which is only trusted because the Function accepts requests from the Static Web App alone. Unsafe requests need `X-Requested-With: CertPrepper`.
- Roles: user, maintainer (assigned exams), admin. All rules live in `permissions.py`. Any edit resets a question to Unverified; deleting is soft; admins restore or purge.
- The PDF worker uses a read-only service token (`EXPORT_SERVICE_TOKEN`).
- Storage accepts only Entra identities (shared keys are off); the Key Vault holds the Django key, the service token and the Foundry key.

## Content workflow

- **Import** (`import_exams`, run as a job against Azure) upserts imported questions. Questions a person verified or retired are never touched again; unchanged sources are skipped.
- **Checked-in data files** are applied after every import and by `deploy.sh edits`: `question_edits.json` (reviewed fixes to imported questions) and `exam_info.json` (description with the official skill weighting where published, official exam page, level). Exam info only fills empty fields, so edits made in the app win.
- **Review**: Unverified questions, problems (no area, reveal-only; acceptable), user flags (retired or wrong answer, answered by maintainers), retired questions. A retired question is inactive, not deleted, and hidden from practice, exam mode, progress and PDFs unless the runner filter shows it.

## Duplicate detection

Every question has a vector of its cleaned text (and one of its stem alone) from the Foundry `embeddings` deployment, kept in the table `embeddings`. When someone writes a question, the editor searches the same exam while they type (stem alone first, full text once answers exist), only within the same case study or scenario or among standalone questions, and shows matches above a threshold, with a stronger band for near-certain duplicates. Vectors are refreshed after saves and imports and never block them; `embed_questions` backfills, `similar_report` helps calibrate the threshold. Search is a dot product in Python over one exam's vectors.

## Bulk import

Users upload a PDF, a JSON file or a ZIP (JSON plus an `images/` folder; format and a full example in `backend/exams/bulk_import/example.json`, design in `docs/bulk-upload.md`) at `/import`. The file is sent through the API in 4 MB pieces (up to 900 MB; the Static Web App cuts a request at 45 s) and lands in the `imports` blob container, the user picks an existing exam or proposes a new one, and a queue message (`import-requests`) starts a worker (`process_imports`, a compose service locally). The worker validates every question with the editor's own rules, stages the images, finds the closest three existing questions per candidate (one NumPy matrix product over the exam's vectors) and stores one row per candidate in `importitems`. The uploader (admins see every job) accepts, discards or edits candidates; committing is queued and run by the worker, with progress on the job (adding hundreds of questions outlasts a request), and adds the accepted ones as unverified questions in one pass (numbers reserved once, panels created once, images copied to `uploads`, counts and vectors refreshed once). A new exam is created by an admin at commit. Status changes (start, commit) are ETag-protected so a double click cannot run twice. PDF dumps go through the same staging after a multimodal pipeline: poppler renders the pages, a model reads windows of 7 pages, 2 of them repeated from the previous window, into raw items (the question text, the preamble and the case study kept apart), a deterministic stitcher joins the windows and hoists a scenario that consecutive questions repeat into a scenario panel, plain choices are built directly and everything else is converted by the model with worked examples into the public question format (`docs/question-schema.md`), with the app's own validators checking and repairing the result. Duplicates are found by meaning (panel-aware, ignoring exam boilerplate and case study background) and by identical answer texts. The page reads are stored per window, so a repeated run only redoes the later steps.

## Features

- **Practice runner** with filters (area, question type, verified only, retired), paging and progress tracking; **exam mode** (random case study first, spread over areas, scenario last, timer, scenario lock, 70% pass mark, history).
- **Exam pages**: description, official link, areas; provider pages group exams in accordions by the provider's own levels, with retired exams last.
- **Question editor** for every type with live preview and a sample of the chosen type; admins manage catalog, levels, areas, users, PDFs and deleted items on the Admin page.

## PDF export

Users only download PDFs built ahead of time: each content variant (questions, with solutions, with solutions and explanations) crossed with case-study and scenario placement, only for the kinds the exam has. An exam's `version` changes with its content, so a stored PDF is ready, outdated, building or failed. Unverified variants are built on demand. A request goes on the `export-requests` queue; the worker (`exporter/app/`) fetches the exam through the API, converts Markdown with pandoc, renders Jinja LaTeX templates and compiles with LuaLaTeX; a question that fits a page is never split. A weekly job queues a rebuild of everything, one exam per request.

## Hosting and deployment

One resource group, created by `deploy/terraform`: Static Web App (Standard), Flex Consumption Function, storage account, Container Apps environment with three jobs, Container Registry, Key Vault, Log Analytics and Application Insights, two managed identities, a budget alert, and the Foundry account kept for later AI features. `deploy/deploy.sh` builds and ships the Function package (verifying the live build id), the frontend and the importer image. Terraform state is local and holds secrets.

## Key design choices

- Table Storage instead of SQL: pennies a month and no sleeping database.
- Static Web Apps in front of a Function: custom Entra sign-in and a locked-down API, at the cost of the 45 s request limit (long work runs as jobs, one exam per request).
- Checked-in data files instead of one-off scripts, so reviewed fixes survive re-imports.
