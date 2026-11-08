# Plan: Azure SQL, hosted agents and a private-by-identity setup

Status: **proposal, nothing implemented.** First written 2026-11-14 as a base for discussion and revised the same day with the owner's decisions. No code changes come with it. Open points are marked **[decide]**; facts that must be checked before committing are marked **[verify]**.

## 1. Decisions taken

| Question | Decision |
|---|---|
| Main goal | **Speed first**, a clean relational model as a welcome side effect. Phase 0 therefore measures where the time goes before and while SQL is built. |
| Network | **Managed identity everywhere and Azure's private networking as far as possible, without designing subnets.** The plan uses a Network Security Perimeter (see 6), not a virtual network with private endpoints. |
| Data access | **Django ORM** (`mssql-django`) with Django migrations, not hand-written SQL. |
| PDF export | **Processing moves into Foundry hosted agents.** Pre-built PDFs live in the storage account and are fetched from there quickly; a **custom build** request runs on a hosted agent. |

## 2. Summary

| Topic | Plan |
|---|---|
| Data | Structured data (catalog, questions, users, progress, flags, attempts, import state, OAuth tokens, embeddings) in **Azure SQL Database**, accessed through the Django ORM. Files stay in **Blob Storage**. Queues stay (Storage Queues, or Service Bus later). Table Storage is retired. |
| Speed | Phase 0 measures cold start, query time and file delivery. Likely biggest wins: a warm API (no cold start), cacheable file delivery, indexed queries. |
| Jobs | PDF import, picture translation, assistant, voice and **PDF export** run as **Foundry hosted agents**. A small queue-triggered dispatcher starts them. |
| Network | No VNet. Entra-only access with managed identities for every service, and the data services (Storage, SQL, Key Vault, Foundry) inside one **Network Security Perimeter**. |
| Stability | Remote Terraform state, CI/CD with OIDC, a test environment, a model evaluation set. See 9. |

## 3. Premises checked against the code

- **LangGraph is not used.** The PDF pipeline in `backend/exams/imports/pdf/` is plain Python (`prepare` → `extract` → `stitch` → `answers` → `build` → `areas`) with each window's model answer stored as a blob, so a repeated run skips finished work. The old design document planned LangGraph and it was never built. Host the existing code as it is; add a framework only if branching or approval steps are wanted.
- **Everything storage-related goes through `backend/exams/store/`**, the lowest data layer, which keeps the migration contained.
- **Every picture and PDF is streamed through the API** (`media/blobs.py`, login required, `Cache-Control: private, max-age=86400`). A page with many pictures costs one Function request per picture the first time; a cold Function makes each of them slow. This may matter more than any query.
- **Django is pinned to 5.1** (`requirements.txt`). `mssql-django` 2.0 supports Django 5.2 to 6.1, so the move needs a Django upgrade first.
- **Jobs today:** import worker (queue-triggered, 2 vCPU / 4 GiB, up to 3 at once), PDF export worker (queue-triggered, 1 vCPU / 2 GiB, LaTeX), manual importer job (data load, picture translation, embeddings), weekly rebuild and backup (scheduled; removable with `scheduled_jobs`).
- **Models:** `pdf` (Terra), `assistant` (Luna) and embeddings in one Foundry account that already has a project.

## 4. Part A: Azure SQL with the Django ORM

### 4.1 What it fixes and what it does not

Table Storage has no joins, counts, offsets or secondary indexes. The code works around that: lists scan one exam partition of light columns and page in Python; statistics scan whole columns; `?q=` downloads documents; JSON is chunked over properties; concurrency is hand-made with ETags; duplicate detection runs NumPy over vectors read from a table; the backup is custom code. SQL gives indexes, counts, joins, transactions, full-text search, a native `vector` type and built-in restore.

It does **not** fix Flex Consumption cold starts, the Static Web App's 45 s request limit or model latency. Phase 0 measures first.

### 4.2 Where each kind of data goes

| Data today | Target |
|---|---|
| providers, exams, areas, panels, levels | SQL tables |
| questions (type, status, area, panel, retired, accepted, deleted, authors, timestamps, version) | SQL table with typed columns; the type-specific payload in a Django `JSONField` (stored as `nvarchar(max)`) |
| question search text | SQL full-text index on a plain-text column (stem and answers, never explanations), queried with raw `CONTAINS`/`FREETEXT` **[verify]** |
| users, roles, maintained exams, preferences | SQL |
| progress, attempts | SQL (the largest tables) |
| flags and review queues | SQL |
| imports, import items, decisions | SQL (the item document as a `JSONField`) |
| MCP OAuth clients, states, codes, tokens | SQL, hashed values, expiry column |
| embeddings | SQL `vector(1536)` column, exact `VECTOR_DISTANCE` per exam (far under the 50,000 vectors where exact search is recommended); needs a custom field and raw queries because the ORM has no vector type **[verify]** with both drivers |
| pictures, uploads, crop records, exported PDFs, import sources and page renders, window results, picture-translation cache, archive | Blob (record rows in SQL) |
| backups | SQL automated backups and long-term retention; blob versioning and soft delete for files; keep an occasional logical export for portability |
| queues | Storage Queues for now; Service Bus when dead-lettering is wanted **[decide]** |

### 4.3 How the ORM fits the existing architecture

- Models live in the data layer (`store/`), so the layer rules stay. Django finds models through the app's `models` module, so `exams/models.py` re-exports them (it counts as tooling in the layer test).
- The `store/` functions keep their signatures at first and return the existing record dataclasses, built from model instances; domain code and views do not change in the first step. Later steps let functions return model instances where that is simpler.
- Migrations are Django migrations, committed, run by `manage.py migrate` in a deploy step and at local start.
- **Concurrency:** an integer `version` column checked in the `UPDATE ... WHERE version = ...` replaces the ETag; the API's `If-Match` carries the integer.
- **Ids:** keep `<exam-slug>.<number>` question ids, per-exam area numbers and panel hashes so URLs, links and PDFs stay valid.
- **Tests:** Django `TestCase` with transaction rollback against a SQL Server container is faster and simpler than per-test tables. Azurite stays for blob and queue tests. Managed identity cannot create a test database, so tests use a local SQL login against the container (`--keepdb` is only needed in Azure).

### 4.4 Versions, driver and connection

- `mssql-django` 2.0 (Microsoft-maintained): Django 5.2 to 6.1, Python 3.10 to 3.14, Azure SQL Database, migrations, `JSONField`, bulk operations, built-in transient-error retry, Entra authentication.
- **Upgrade Django 5.1 to 5.2** first (and check Django REST Framework 3.16 against it) as its own, tested change.
- **Driver:** `pyodbc` with ODBC Driver 18 (the default; needs the driver installed in the Function runtime and job images) or `mssql-python` (no ODBC install; `OPTIONS = {"python_driver": "mssql_python"}`). **[verify]** which works in the Flex Consumption Python runtime and in the Dockerfiles; a one-day spike decides.
- **Authentication:** `Authentication=ActiveDirectoryMsi` (system- or user-assigned managed identity, token refreshed by the driver). No SQL passwords anywhere in Azure.
- **Connections:** short-lived requests on Functions need `CONN_MAX_AGE` tuned and a connection timeout of at least 60 s only if auto-pause is left on; with auto-pause off, retries still cover failovers.
- **Tier:** General Purpose serverless with **auto-pause disabled** (about a minute to resume would defeat the goal), minimum 0.5 to 1 vCore, or a small provisioned size **[decide]** from measured load.

### 4.5 Migration approach

1. Models and migrations, plus the SQL implementation of each `store/` module behind a setting, so both stores run in parallel for the same test suite.
2. A one-off management command copies Tables to SQL and verifies counts and a content hash per exam; it can be repeated until the cut-over.
3. Cut over per environment with a short read-only window.
4. Keep the Tables read-only for two weeks as the way back, then delete the Table code, the chunking and the light-column logic.

### 4.6 Risks

- The suite needs a SQL Server container; check run time.
- Any code that depended on partial entity updates or on the table's exact JSON needs a test pass.
- The vector and full-text parts leave the ORM and need raw SQL with their own tests.
- Fixed monthly SQL cost replaces pay-per-use Table Storage; accepted for predictability.

## 5. Part B: Foundry hosted agents

### 5.1 What they are (documentation read on 2026-11-14)

- Your own **container image** (Python or C#, linux/amd64) pushed to Azure Container Registry; Foundry gives each agent a dedicated **Entra agent identity** and an **endpoint**; deploy with `azd`, SDK, REST, **Terraform** or a source zip.
- **Per-session sandboxes** of 0.5, 1 or 2 vCPU with 1, 2 or 4 GiB; persistent `$HOME` (about 20 GiB total at 1 vCPU or more, 20 % reserved, shared with the image); compute scales to zero after an **idle timeout of 2 to 240 minutes** (default 15); session state kept 30 days.
- **Protocols:** Responses (chat, platform-managed history, background mode), Invocations (arbitrary JSON, batch, async), Invocations over WebSocket (voice).
- **Long-running work:** background execution survives the client disconnecting; **crash recovery is off by default** and must be enabled; the agent still has to be idempotent.
- **Limits:** 1,000 concurrent sessions per subscription and region by default; billing by CPU and memory while sessions are active; immutable versions with pinning; Application Insights tracing injected. West Europe is supported.
- **[verify]** general-availability status and price for this tenant; the pages read do not state it.

### 5.2 Fit per workload

| Workload | Fit | How |
|---|---|---|
| PDF import | Good | One session per import (isolation, parallelism without a worker pool); Invocations; poppler and Pillow in the image; existing blob checkpoints give crash safety |
| Picture translation, embeddings backfill, answer lookup | Good | Invocations, one session per exam |
| Question assistant, voice | Very good | Responses protocol (history, streaming, guardrails); voice over WebSocket; long idle timeout so the warm-up is rare |
| **PDF export (LaTeX)** | Acceptable, by decision | See 5.3 |
| MCP practice server | Possible later | Stays a Container App until the rest works |
| API (Django) | Not applicable | Stays a Function, or Container Apps with a minimum replica |

### 5.3 PDF export in Foundry

- **Two paths.** (1) *Pre-built PDFs*: the standard variants of each exam (questions only, with solutions, with explanations; panel placement) are built ahead of time by an agent and kept in Blob Storage; a download is a plain file fetch. (2) *Custom builds*: a user-requested variant (for example including unverified questions) is built on demand by an agent session and then stored like any other.
- **Session shape:** one session per exam rebuild (3 to 12 variants share one warm LaTeX and font cache, which `$HOME` keeps between runs); one session per custom build, reused for the same exam while it is warm.
- **Dispatch:** keep the `export-requests` queue as the buffer, with a small queue-triggered **dispatcher Function** that starts the agent in background mode, so retries and visibility timeouts stay. The weekly and "outdated" rebuilds come from a **timer** calling the existing refresh endpoint.
- **Records:** the `exports` rows (state `ready`, `outdated`, `building`, `failed`, error text, source version) move to SQL; the PDF itself stays in Blob.
- **Fast retrieval:** see 7.
- **Fit check [verify]:** the image (pandoc, TeX Live, fonts) must fit in the sandbox disk budget next to `$HOME`; 1 vCPU / 2 GiB equals today's worker, so build times of 60 to 120 s stay the same. Compute cost is the same order as today (billed while active); the warm-up shows only on custom builds, which already show a "building" state.
- **Honest trade-off:** compared with the queue-triggered Container Apps job, this gains one identity, tracing and versioned releases, and loses native queue scaling and cron (the dispatcher and timer replace them). Keep the job image buildable until the agent has run a month without incident.

### 5.4 Other architecture changes

- **Identity:** the agent identity gets roles on Storage, SQL and Foundry, so `FOUNDRY_API_KEY` and its Key Vault secret go away, and Foundry's local auth can be switched off.
- **Observability:** traces in Application Insights replace the job logs that vanish when a replica ends.
- **Releases:** an image per agent version, an endpoint pinned to production, promote after a test.
- **Pacing:** the token pacer in `ai/llm.py` is per process; parallel sessions share one model quota (Terra 1000K tokens a minute here), so pacing must become per deployment aware, or rely on 429 retries.
- **Code:** new `agents/` folder with image definitions and handlers; the pipeline modules run unchanged inside handlers; the queue handling in `process_imports.py` becomes the dispatcher.

### 5.5 Risks

- Hosted agents are young: pin versions, keep the old path until proven.
- A 2 vCPU / 4 GiB sandbox equals today's extractor job, with no headroom for larger PDFs.
- Idle timeouts drive cost on interactive agents.
- Conversation history and background results live in Foundry: plan retention and deletion of personal data.

## 6. Private by identity, without subnets

Goal from the owner: managed identity and Azure's private networking as far as possible, no subnet design. The tool for this is the **Network Security Perimeter (NSP)**: a logical boundary around PaaS resources outside any VNet (generally available in all public regions for supported resources).

- **Members:** Storage, Key Vault, Foundry (Azure OpenAI) and **Azure SQL Database, which is in preview** under NSP **[decide]** whether a preview feature is acceptable for the database; the fallback is Entra-only plus the SQL firewall and "allow Azure services" restricted by identity.
- **Behaviour:** members reach each other when authenticated by managed identity or role assignment; everything else is denied unless a rule allows it. Start in *transition mode* (logs only), read the access logs, then switch to *enforced*.
- **Callers outside the perimeter** (the Function, Container Apps jobs, hosted agents, the MCP app) are admitted by **inbound rules**: by subscription (managed identity), IP range or service tag. **[verify]** that each of these compute types matches a subscription rule; hosted agents run in Microsoft-managed infrastructure, so this is the part to test first. Fallback: IP and service-tag rules.
- **Limits:** SAS tokens are rejected for intra-perimeter and subscription-based inbound access, so browsers cannot be handed SAS links to a perimeter-protected storage account (see 7). Private endpoints are exempt from perimeter rules; we use none.
- **Secrets:** managed identity for Storage, SQL, Foundry and Key Vault; the Entra client secret for sign-in stays in Key Vault until that moves to a federated credential.
- **Later, if needed:** a VNet with private endpoints is still possible; the NSP is not a step backwards from it.

## 7. Fast delivery of pictures and PDFs

Today every file passes through the API. Options, in order of preference:

1. **Make the API path fast** (a warm API, `Cache-Control: private, max-age` already set, `ETag`/`Last-Modified` for revalidation, streaming without buffering). No security change; the first fetch of each file still costs one API request.
2. **Embed time-limited links** in the question JSON (user-delegation SAS, Entra-signed, hour-bucketed so URLs stay cacheable) so the browser fetches pictures directly from Blob and never wakes the Function. Needs the storage account reachable with SAS from the internet, which conflicts with section 6 for that account.
3. **A separate delivery storage account** for pictures and pre-built PDFs (SAS-reachable, holds nothing private), while the data account stays inside the perimeter. This keeps both goals and costs one more account and a publish step.

Recommendation: 1 now, measured in Phase 0; 3 if the numbers show file delivery dominates **[decide]**.

## 8. Phases

| Phase | Content | Exit criteria |
|---|---|---|
| 0 Measure and spike (about a week) | Cold and warm times per endpoint and per picture request; try an always-ready instance; spike driver in the Flex runtime and job image; spike `JSONField`, full-text and vector from the ORM; spike NSP with the Function and a hosted agent; one agent run end to end | Measurements, a go/no-go with expected gain, chosen driver, NSP caller test result |
| 1 Foundations | Django 5.2 upgrade; remote Terraform state and a pipeline; a test environment | Pipeline applies to the test environment; suite green on 5.2 |
| 2 SQL | Models, migrations, `store/` implementation behind a setting, copy command, tests on SQL Server | Suite green on both stores; counts and hashes match on a copy of production |
| 3 SQL cut-over | Production cut-over, two-week Table fallback, then removal | No rollback in two weeks |
| 4 Network | NSP in transition then enforced; Foundry local auth off; key removed | No denied legitimate traffic for a week |
| 5 Agents, interactive | Assistant and voice | Latency and cost within bounds for a month |
| 6 Agents, batch | Import, picture translation, **PDF export** (pre-built and custom) | Crash recovery tested by killing a run; PDFs served from Blob quickly |
| 7 Clean-up | Remove old jobs, Table code, key; update READMEs and the deploy guide | README checker and layer tests green |

Each phase ends with the READMEs of the folders it touched updated and can be stopped without losing earlier gains.

## 9. Other suggestions, ranked by value for stability

1. Remote Terraform state with locking and a pipeline (today the state is local and holds secrets; a crashed session already left a half-finished deployment).
2. CI/CD with OIDC: format, tests, README check, `plan` on pull requests, `apply` on approval.
3. A warm API (always-ready instance, or Container Apps with a minimum replica): probably the largest user-visible speed-up for the least work.
4. A second environment by workspace, in its own subscription or resource group; the deploy to a new subscription this month exposed what only works in an old setup.
5. A model evaluation set (a few PDFs with expected questions, picture cases with expected Markdown) run on demand, so a model change is measured.
6. Blob versioning and soft delete, resource locks on the data accounts.
7. Guardrails (content safety) on the assistant and voice agents.
8. `ETag` and `Cache-Control` on list endpoints so the browser revalidates cheaply after SQL.

## 10. Open points

1. Accept Azure SQL under NSP while that feature is in preview, or run SQL Entra-only without NSP at first?
2. Delivery of pictures and PDFs: API only, or a separate delivery account (7)?
3. Vector and full-text search: raw SQL inside the ORM layer, or keep vectors in a blob/NumPy path until the vector type is proven with the chosen driver?
4. Service Bus now or later?
5. How long to keep the Container Apps import and export jobs as a fallback after the agents are live?
6. Test environment: separate subscription or resource group?

## 11. Facts used and what is unverified

Read in the documentation on 2026-11-14: hosted agents (containers, sessions, sandboxes, idle timeout, protocols, background mode, crash-recovery opt-in, limits, regions); Azure SQL serverless auto-pause; `vector` type, `VECTOR_DISTANCE` and vector indexes generally available in Azure SQL Database; `mssql-django` 2.0 (Django 5.2 to 6.1, `JSONField`, `ActiveDirectoryMsi`, `mssql-python` option, test database limitation with managed identity); Network Security Perimeter (generally available, supported resources, SQL Database in preview, subscription-based inbound rules, SAS not accepted in those paths, Foundry can join).

To check in Phase 0: hosted-agent general availability and price; the SQL driver in the Function runtime; whether Function, Container Apps and hosted-agent identities match NSP subscription rules; full-text options in the chosen tier; vector use from the ORM; the PDF image's disk footprint in the sandbox; real cold-start numbers for the API.
