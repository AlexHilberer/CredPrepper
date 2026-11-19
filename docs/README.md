# Documentation

Every folder with code has its own README. This page is the map, and the rules for writing one.

## How to write a folder README

Write for a person who has never seen the repository and has no other notes. Check every statement against the code before writing it. Sections, in this order (leave out those that do not apply):

1. `## Purpose`: what the folder is for and who uses it, in one paragraph.
2. `## Where it fits`: its layer, what it may import and what imports it.
3. `## Files`: a table `| File | What it does |` with one row for every source file in the folder. The first column holds the bare file name; a sub-folder without its own README is listed with a trailing slash (`data/`). `docs/check_readmes.py` fails when a file is missing from the table or a listed name does not exist.
4. `## How it works`: the main flows and rules; a Mermaid diagram only where a flow is hard to follow in words.
5. `## Interfaces`: endpoints, tables, blob containers, queue messages, settings and environment variables the folder owns.
6. `## Tests`: where they are and the command that runs them.
7. `## Gotchas`: pitfalls and failed attempts that belong to this folder.

Keep it to 40 to 150 lines, in plain sentence-case English. Do not put a README in a folder whose files the code scans (`backend/exams/ai/prompts`, the data folders); describe such a folder in its parent's README.

Check the READMEs after changing files: `python3 docs/check_readmes.py`.

## Plans

- [`plans/azure-sql-and-hosted-agents.md`](plans/azure-sql-and-hosted-agents.md): the record of moving the model-heavy jobs to Foundry hosted agents (the import agent is built) and of the Azure SQL attempt that was measured and dropped.

## Runbooks

- [`runbook-recovery.md`](runbook-recovery.md): what is backed up, the single backup archive, how to inspect, check and rehydrate it (`deploy.sh restore-check`, `snapshot`) and how to bring back a new instance, the bank only, or one exam.

## Index

The root [`README.md`](../README.md) explains the whole project; each folder below explains itself.

### Backend

| Folder | What it is |
|---|---|
| [`backend/`](../backend/README.md) | The CertPrepper API: a Django 5 and Django REST Framework project that serves JSON only, with its entry points and requirements. |
| [`backend/exams/`](../backend/exams/README.md) | The Django application: one package per area with a fixed direction of dependencies, plus management commands, backup tooling and tests. |
| [`backend/config/`](../backend/config/README.md) | The Django project configuration: settings read from environment variables, the root URL file, the WSGI entry point, and `system.toml`, the one documented file that holds every tunable... |
| [`backend/exams/accounts/`](../backend/exams/accounts/README.md) | Who the caller is and what they may do: users stored in the `users` table, the four sign-in modes, the service token the PDF workers use, per-user preferences, user administration, and... |
| [`backend/exams/admin_api/`](../backend/exams/admin_api/README.md) | Read-only reports for the Admin page of the app: overall statistics and an activity log of what people did. |
| [`backend/exams/ai/`](../backend/exams/ai/README.md) | Everything that talks to the hosted models: the chat client with strict JSON answers, the embeddings client, duplicate detection by meaning, the conversion of text-only pictures to... |
| [`backend/exams/assistants/`](../backend/exams/assistants/README.md) | Everything that lets an AI model talk to a person on the app's behalf: the question assistant in the editor and the import review, the voice practice prototype, and the data layer that... |
| [`backend/exams/assistants/mcp_data/`](../backend/exams/assistants/mcp_data/README.md) | The data layer behind the assistants that practise with a person (the MCP server and the voice page): which exams exist, how far the person is, the next question as plain speakable text,... |
| [`backend/exams/assistants/question_helper/`](../backend/exams/assistants/question_helper/README.md) | An assistant for the question editor and the import review: a person describes a question or pastes pictures of it, and the model proposes the question as the editor's draft. |
| [`backend/exams/assistants/voice/`](../backend/exams/assistants/voice/README.md) | A prototype of practising by voice: the page listens (browser speech recognition), the server picks a question, understands what was said, grades the answer and says what comes next, and... |
| [`backend/exams/backup/`](../backend/exams/backup/README.md) | Backing up all of the app's data and restoring it into a fresh system: the Table Storage tables as compressed JSON lines, the picture containers as copies, and a manifest that lets a... |
| [`backend/exams/catalog/`](../backend/exams/catalog/README.md) | Providers, exams and their areas: the lists and detail pages the home screen and exam landing page show, the admin endpoints that create and edit providers and exams, the area editor,... |
| [`backend/exams/core/`](../backend/exams/core/README.md) | Small building blocks shared by every other backend area: request input helpers, the exception types and the API error handler, image rules, the page envelope for lists, Markdown to... |
| [`backend/exams/exports/`](../backend/exams/exports/README.md) | The API side of PDF export. |
| [`backend/exams/imports/`](../backend/exams/imports/README.md) | Everything that brings questions into the system in bulk. |
| [`backend/exams/imports/formats/`](../backend/exams/imports/formats/README.md) | Reads the JSON and ZIP files that people upload and turns them into candidate questions for the import review. |
| [`backend/exams/imports/jobs/`](../backend/exams/imports/jobs/README.md) | The lifecycle of one bulk import: the REST views that create, start, review, commit and delete a job, the rules about who may see and run it, and the worker functions that do the slow... |
| [`backend/exams/imports/matching/`](../backend/exams/imports/matching/README.md) | Tells the reviewer of an import how each candidate relates to what the exam already has: the closest existing questions (by meaning and by answer text), candidates that repeat an earlier... |
| [`backend/exams/imports/pdf/`](../backend/exams/imports/pdf/README.md) | Turns an uploaded PDF exam dump into candidate questions for the import review. |
| [`backend/exams/management/`](../backend/exams/management/README.md) | The `manage.py` commands of the backend: starting up a local stack (storage, users, first import), re-importing and patching question data, the import worker, AI backfills, reports and... |
| [`backend/exams/media/`](../backend/exams/media/README.md) | Moving files in and out of the blob storage on behalf of signed-in users: uploading pictures for questions and logos, remembering where a cropped picture was cut from, and streaming... |
| [`backend/exams/practice/`](../backend/exams/practice/README.md) | The server side of practising an exam: composing a timed exam from the verified questions, storing a person's progress (which questions they answered, how well, and the answer they... |
| [`backend/exams/questions/`](../backend/exams/questions/README.md) | Everything about a single question after it exists: listing and filtering questions of an exam, submitting and editing them, the maintainers' review (verify, problems, retire, delete),... |
| [`backend/exams/questions/schema/`](../backend/exams/questions/schema/README.md) | The public question format: what you upload as a ZIP with a JSON file, what a model is asked to produce when it converts a PDF question, and the single adapter that translates between it and the... |
| [`backend/exams/store/`](../backend/exams/store/README.md) | The data layer. |
| [`backend/exams/tests/`](../backend/exams/tests/README.md) | The Django test suite of the backend. |
| [`backend/mcp_server/`](../backend/mcp_server/README.md) | A server for the Model Context Protocol that lets an AI assistant (a chat app) practise certification questions with a person: list exams, show where they stand, read one question at a... |

### Frontend

| Folder | What it is |
|---|---|
| [`frontend/`](../frontend/README.md) | The CertPrepper web app: a Vite and React 18 single-page app written in plain JavaScript (no TypeScript). |
| [`frontend/src/`](../frontend/src/README.md) | All source code of the React app. |
| [`frontend/src/app/`](../frontend/src/app/README.md) | The application shell: the top bar, the route table, the user menu in the corner, the notification banners and the theme toggle. |
| [`frontend/src/assets/`](../frontend/src/assets/README.md) | Static files bundled into the app by Vite. |
| [`frontend/src/domain/`](../frontend/src/domain/README.md) | Building blocks that know what a question, an exam or a flag is, but that belong to no single screen: the question card with one renderer per question type, grading and scoring rules,... |
| [`frontend/src/domain/check/`](../frontend/src/domain/check/README.md) | The question check pieces shared by the editor and the review tabs: the Check action, the verdict display, polling and helpers. |
| [`frontend/src/domain/exam/`](../frontend/src/domain/exam/README.md) | Exam-level building blocks shared by several screens: scoring and the clock of exam mode, the exam in progress kept in the browser, the PDF export dialog, the area editor, and the... |
| [`frontend/src/domain/question/`](../frontend/src/domain/question/README.md) | Everything to show, answer, grade, flag and describe a single question: the card with its renderers, the grading rules, the drag and drop rules, flag and retire dialogs, the source pages... |
| [`frontend/src/features/account/`](../frontend/src/features/account/README.md) | Signing in and the person's own settings: the sign-in screen for each authentication mode, the Settings page (theme, practice defaults, link to Exam maintenance, assistants connected... |
| [`frontend/src/features/admin/`](../frontend/src/features/admin/README.md) | The admin page, for people with the admin role: statistics, the activity log, the catalog (providers, exams, levels, areas), the PDF exports, users and roles, and the list of deleted items. |
| [`frontend/src/features/catalog/`](../frontend/src/features/catalog/README.md) | The browsing part of the app: the home page with the provider cards and the exam search, a provider's exam list grouped by level, and the landing page of one exam (progress, exam... |
| [`frontend/src/features/editor/`](../frontend/src/features/editor/README.md) | The page where a question is added or edited. |
| [`frontend/src/features/exam-mode/`](../frontend/src/features/exam-mode/README.md) | A timed mock exam for one exam: the person chooses how many questions and how much time, answers without feedback, may leave a scenario only once, and gets a score, a self-check for... |
| [`frontend/src/features/imports/`](../frontend/src/features/imports/README.md) | The screens for bulk import of questions: upload a PDF or a ZIP (the questions as JSON, optionally with pictures), choose the exam, wait while the server reads and compares the questions,... |
| [`frontend/src/features/practice/`](../frontend/src/features/practice/README.md) | The question runner: a paged list of an exam's questions that the person answers and checks one by one, with filters, two independent shuffles, remembered answers, and flagging a faulty... |
| [`frontend/src/features/question-form/`](../frontend/src/features/question-form/README.md) | The form building blocks that the question editor and the import review's candidate dialog share: the per-type answer editors, the numbered section card, option examples, the type... |
| [`frontend/src/features/question-form/assistant/`](../frontend/src/features/question-form/assistant/README.md) | The chat panel that helps a person write a question: paste or attach a screenshot, ask for changes, and the assistant's proposed question is applied to the form at once, with an Undo. |
| [`frontend/src/features/review/`](../frontend/src/features/review/README.md) | What people who maintain exams use, and what readers use to follow their own flags. |
| [`frontend/src/features/voice/`](../frontend/src/features/voice/README.md) | An admin-only prototype of practising by voice: the page reads a question aloud, listens for the spoken answer, says whether it was right and goes on. |
| [`frontend/src/shared/`](../frontend/src/shared/README.md) | Code with no knowledge of exams or questions that every other layer can use: generic UI components, plain logic helpers, React hooks and the session providers (sign-in state and banners). |
| [`frontend/src/shared/hooks/`](../frontend/src/shared/hooks/README.md) | Reusable React hooks for loading data, running user actions with error and banner reporting, popovers, media queries, debounced values, the theme and leave warnings. |
| [`frontend/src/shared/lib/`](../frontend/src/shared/lib/README.md) | Plain JavaScript modules without React: the API client and its helpers, the read cache, optimistic updates, banner and theme logic, Markdown and picture helpers, list and page maths, and... |
| [`frontend/src/shared/session/`](../frontend/src/shared/session/README.md) | The two React context providers of the app: who is signed in (`AuthProvider`) and which banners are showing (`NotifyProvider`). |
| [`frontend/src/shared/ui/`](../frontend/src/shared/ui/README.md) | Generic React components that know nothing about exams: modal dialogs, tabs, switches, form rows, icons, pagination, a Markdown renderer and the Markdown text field with in-place picture... |
| [`frontend/src/styles/`](../frontend/src/styles/README.md) | All CSS of the app, written by hand as plain CSS (no preprocessor, no CSS-in-JS, no utility framework). |
| [`frontend/uicheck/`](../frontend/uicheck/README.md) | Browser checks that drive the real screens of the running dev stack with Playwright. |

### PDF exporter

| Folder | What it is |
|---|---|
| [`exporter/`](../exporter/README.md) | A queue-driven worker that turns an exam into a PDF booklet (questions, optional solutions and explanations, case studies and scenarios) with pandoc and LuaLaTeX. |
| [`exporter/app/templates/`](../exporter/app/templates/README.md) | The two Jinja templates that produce the LaTeX source of an exam booklet. |

### Deployment

| Folder | What it is |
|---|---|
| [`agents/common/`](../agents/common/README.md) | The code both hosted agents share: the Django start-up and the one-step Responses workflow scaffold. |
| [`agents/import_agent/`](../agents/import_agent/README.md) | The import pipeline as a Foundry hosted agent: one Agent Framework executor behind the Responses protocol, running the same code as the extractor job. |
| [`agents/verify_agent/`](../agents/verify_agent/README.md) | The question verifier as a Foundry hosted agent: a model with the Microsoft Learn tool that stores a verdict with sources per question (a pilot; it does not change questions). |
| [`deploy/`](../deploy/README.md) | Everything needed to put CertPrepper on Azure and to run maintenance jobs against the deployed data: the `deploy.sh` command, the Dockerfiles of the images that run as Container Apps... |
| [`deploy/terraform/`](../deploy/terraform/README.md) | The infrastructure of the Azure deployment as code: one resource group, `rg-certprepper` by default, with a Static Web App (frontend and sign-in), a Flex Consumption Function running the... |
| [`deploy/pipelines/`](../deploy/pipelines/README.md) | Preparation for the Azure DevOps pipelines: an untested pull-request check pipeline and what a pipeline must know about this deployment (not wired to a project). |

