# Plan: Azure SQL, hosted agents and identity-based access

Status: **proposal, nothing implemented.** First written 2026-11-14 as a base for discussion and revised the same day with the owner's decisions (six times). No code changes come with it. Open points are marked **[decide]**; facts that must be checked before committing are marked **[verify]**.

## 1. Decisions taken

| Question | Decision |
|---|---|
| Main goal | **Speed first**, a clean relational model as a welcome side effect. Phase 0 therefore measures where the time goes before and while SQL is built. |
| Network and access | **Keep it simple: managed identities everywhere (always preferred), Entra-only access, services not publicly open beyond what identity allows.** No virtual network, no private endpoints, no Network Security Perimeter (judged over-engineered for now). |
| Data access | **Django ORM** (`mssql-django`) with Django migrations, not hand-written SQL. |
| Embeddings | **Stay in the storage account** (the `embeddings` table and the NumPy lookup); they need no fast lookup. |
| Messaging | **Storage Queues stay**; Service Bus is too much for this application. |
| Question check | A new **verification job on Terra with the Microsoft Learn MCP server**: is the question still current, is the given answer right (or which given answer is best), and a rewritten explanation that **overwrites** the old one. The **PDF import runs the same check** on its candidates. |
| Question check scope | **Microsoft only for now.** Every other provider is skipped. The verifier takes its sources from configuration, so more MCP servers can be added later without code changes. |
| Question check trust | The agent **applies its changes at once but they are not approved**: a changed question becomes **Unverified and marked as an agent suggestion**. Maintainers **filter by agent suggestions only and bulk verify** them. An `outdated` verdict **retires** the question (also marked, and reversible in bulk). |
| CI/CD agents | **Self-hosted** Azure DevOps agents (probably). |
| Golden evaluation set | **In the repository**, managed by the team that owns the repository. |
| Stage isolation | **Resource groups** (one per stage), not separate subscriptions. |
| Old jobs | **No fallback period.** The Container Apps jobs and the Table code are wiped as soon as the replacements work; the app is early alpha with no active users. |
| Environments and CI/CD | **Three stages** (dev, automatic test, prod) on **Azure DevOps Pipelines** with workload-identity service connections, **as parallel as possible**. This is the **last step** of the programme. |
| PDF export | **Processing moves into Foundry hosted agents.** Pre-built PDFs live in the storage account and are fetched from there quickly; a **custom build** request runs on a hosted agent. |

## 2. Summary

| Topic | Plan |
|---|---|
| Data | Structured data (catalog, questions, users, progress, flags, attempts, import state, OAuth tokens) in **Azure SQL Database**, accessed through the Django ORM. Files, **embeddings** and queues stay in the storage account. The other Table Storage tables are retired. |
| Speed | Phase 0 measures cold start, query time and file delivery. Likely biggest wins: a warm API (no cold start), cacheable file delivery, indexed queries. |
| Jobs | PDF import, picture translation, assistant, voice and **PDF export** run as **Foundry hosted agents**. A small queue-triggered dispatcher (the existing Storage Queues) starts them. |
| Access | No VNet and no perimeter. Managed identities for every service, Entra-only SQL, shared keys off on Storage, Foundry API key removed, least-privilege roles. |
| Question check | One verifier (Terra plus Learn MCP) used by a batch job over the whole bank **and** by the PDF import. See 6. |
| Environments and CI/CD | Dev, test (unit, integration, smoke, model evaluation), prod; Azure DevOps Pipelines; parallel stages. Last step. See 9. |
| Stability | Remote Terraform state, a model evaluation set, a warm API. See 11. |

## 3. Premises checked against the code

- **LangGraph is not used.** The PDF pipeline in `backend/exams/imports/pdf/` is plain Python (`prepare` → `extract` → `stitch` → `answers` → `build` → `areas`) with each window's model answer stored as a blob, so a repeated run skips finished work. The old design document planned LangGraph and it was never built. Host the existing code as it is; add a framework only if branching or approval steps are wanted.
- **Everything storage-related goes through `backend/exams/store/`**, the lowest data layer, which keeps the migration contained.
- **Every picture and PDF is streamed through the API** (`media/blobs.py`, login required, `Cache-Control: private, max-age=86400`). A page with many pictures costs one Function request per picture the first time; a cold Function makes each of them slow. This may matter more than any query.
- **Django is pinned to 5.1** (`requirements.txt`). `mssql-django` 2.0 supports Django 5.2 to 6.1, so the move needs a Django upgrade first.
- **Jobs today:** import worker (queue-triggered, 2 vCPU / 4 GiB, up to 3 at once), PDF export worker (queue-triggered, 1 vCPU / 2 GiB, LaTeX), manual importer job (data load, picture translation, embeddings), weekly rebuild and backup (scheduled; removable with `scheduled_jobs`).
- **Models:** `pdf` (Terra), `assistant` (Luna) and embeddings in one Foundry account that already has a project.

## 4. Part A: Azure SQL with the Django ORM

### 4.1 What it fixes and what it does not

Table Storage has no joins, counts, offsets or secondary indexes. The code works around that: lists scan one exam partition of light columns and page in Python; statistics scan whole columns; `?q=` downloads documents; JSON is chunked over properties; concurrency is hand-made with ETags; the backup is custom code. SQL gives indexes, counts, joins, transactions, full-text search and built-in restore. Duplicate detection keeps its NumPy lookup over the vectors in the storage account.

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
| embeddings | **stay in the storage account** (`embeddings` table, packed vectors, NumPy lookup per exam); no change, no fast lookup needed |
| pictures, uploads, crop records, exported PDFs, import sources and page renders, window results, picture-translation cache, archive | Blob (record rows in SQL) |
| backups | SQL automated backups and long-term retention; blob versioning and soft delete for files; the existing backup of the remaining tables (embeddings) can stay as is; keep an occasional logical export for portability |
| queues | Storage Queues stay (decision: no Service Bus) |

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
2. Run the same suite against both stores until the SQL one is complete, so the cut-over changes only a setting.
3. **No data is carried over.** The app is early alpha with no active users, so the migration is a clean start: a new SQL database, `manage.py migrate`, then `import_exams` to load the banks, `apply_data_files` for the question edits and exam info, and the picture translation and embeddings steps as in the current runbook. Users are created again at first sign-in (and from `.env` locally). No copy command, no read-only window, no content hashes to compare; the check is that the SQL counts equal the bank files (132 exams, the same question and picture counts).
4. Delete the Table code (except the `embeddings` table and its code), the chunking and the light-column logic, and drop the old tables. No fallback period. If anything is worth keeping later, a one-off export from the old tables is possible before they are dropped, but none is planned.

### 4.6 Risks

- The suite needs a SQL Server container next to Azurite (embeddings, blobs and queues stay there); check run time.
- Any code that depended on partial entity updates or on the table's exact JSON needs a test pass.
- Full-text search leaves the ORM and needs raw SQL with its own tests.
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
| PDF import | Good | One session per import (isolation, parallelism without a worker pool); Invocations; poppler and Pillow in the image; existing blob checkpoints give crash safety; **also runs the question check (6) on each candidate of a Microsoft exam**, with the Learn MCP tool, before review |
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
- **Fast retrieval:** see 8.
- **Fit check [verify]:** the image (pandoc, TeX Live, fonts) must fit in the sandbox disk budget next to `$HOME`; 1 vCPU / 2 GiB equals today's worker, so build times of 60 to 120 s stay the same. Compute cost is the same order as today (billed while active); the warm-up shows only on custom builds, which already show a "building" state.
- **Honest trade-off:** compared with the queue-triggered Container Apps job, this gains one identity, tracing and versioned releases, and loses native queue scaling and cron (the dispatcher and timer replace them). The Container Apps jobs are removed once the agents work; there is no fallback period.

### 5.4 Other architecture changes

- **Identity:** the agent identity gets roles on Storage, SQL and Foundry, so `FOUNDRY_API_KEY` and its Key Vault secret go away, and Foundry's local auth can be switched off.
- **Observability:** traces in Application Insights replace the job logs that vanish when a replica ends.
- **Releases:** an image per agent version, an endpoint pinned to production, promote after a test.
- **Pacing:** the token pacer in `ai/llm.py` is per process; parallel sessions share one model quota (Terra 1000K tokens a minute here), so pacing must become per deployment aware, or rely on 429 retries.
- **Code:** new `agents/` folder with image definitions and handlers; the pipeline modules run unchanged inside handlers; the queue handling in `process_imports.py` becomes the dispatcher.

### 5.5 Risks

- Hosted agents are young: pin versions. There is no old path to fall back to once the jobs are removed, so the cut-over is gated by the Phase 0 spike and by the crash-recovery test.
- A 2 vCPU / 4 GiB sandbox equals today's extractor job, with no headroom for larger PDFs.
- Idle timeouts drive cost on interactive agents.
- Conversation history and background results live in Foundry: plan retention and deletion of personal data.

## 6. Part C: question check agent (Terra plus Microsoft Learn MCP)

### 6.1 What it does

For one question it answers three things with sources:

1. **Is it still current?** Does the question describe a product, feature, limit or exam objective that still exists in that form (renamed or retired services, changed defaults, objectives removed from the outline)?
2. **Is the given answer correct?** If not, which of the offered answers is the most correct, and why.
3. **A better explanation**, written from the sources, that **overwrites** the existing one.

The model is **Terra** (the more capable one). The agent must have the **Microsoft Learn MCP server** as a tool: remote endpoint `https://learn.microsoft.com/api/mcp`, no authentication, tools for documentation search, page fetch and code samples.

### 6.2 One verifier, two callers

- The verifier is one module and one prompt: input a question (type, stem, choices or other payload, current answer, current explanation, exam and areas), output a structured verdict. It lives next to the other model code (`ai/`) and runs inside a hosted agent.
- **Caller 1, the batch job:** walks an exam's questions (or a chosen list) and stores one verdict each. Started per exam, on demand and on a cadence.
- **Caller 2, the PDF import (and JSON/ZIP imports):** after the question has been built and matched, the import pipeline asks the verifier about each candidate of a Microsoft exam and **applies** the verdict to the candidate (answer, explanation), listing what the agent changed as an issue on the card so the person reviewing the import sees it. The reviewer still decides whether to add the candidate. This also helps where the PDF had no answer or a community answer disagreed with the site answer; today the answer lookup (`imports/pdf/answers.py`) only reads more PDF pages, it never consults documentation.
- Because both use the same code, a question that was checked at import time does not need an immediate re-check.

### 6.3 Coverage and sources

- **Microsoft only, for now.** The Learn MCP server covers Microsoft documentation, which is 59 of the 132 exams. Questions of every other provider are **skipped** and recorded as `not_checked` (never as `ok`).
- **Extensible by configuration, optional.** The verifier reads a table of *source adapters* per provider from the settings file: provider slug, MCP server URL, authentication kind (none or managed identity), allowed tools, and a short instruction for the model about how to use that source. Today there is one entry (`microsoft` with the Learn endpoint). Adding AWS, Google or others later means adding an entry and a golden-set slice, not changing the code. A provider without an entry stays `not_checked`.
- **Citations required.** The output schema requires source URLs and short quotes; "inconclusive" is a valid result and is never turned into a change.
- **Tool limits.** The MCP tool has a 100 second limit per non-streaming call in the Foundry agent runtime **[verify]**; the agent keeps each call short and bounded (a few searches, one or two fetches per question).

### 6.4 Result and how changes reach the bank

Stored per check (SQL, new tables `question_check`, `explanation_history` and `answer_history`): verdict (`ok`, `outdated`, `answer_differs`, `ambiguous`, `inconclusive`, `not_checked`), the proposed answer, the new explanation, sources (URL, title, quote), confidence, model and prompt version, run id, timestamp, and the Learn page versions seen.

Decision: the agent's work is **applied but not approved**.

- **What the agent writes.** A cited explanation overwrites the old one; a verdict `answer_differs` with citations changes the correct answer markers; the types the verifier cannot judge (custom, reveal-only without an answer) end as `inconclusive` and change nothing. Verdict `ok` with an unchanged explanation changes nothing at all.
- **Status.** As for any edit today, a changed question goes back to **Unverified**. It also carries an **agent suggestion marker** (`agent_state = suggested`, who and which run: `verified_by` stays empty, `last_changed_by = agent:verifier`, `agent_run_id`). Practice and exam mode keep showing it like any Unverified question (people who want only checked questions already use the "verified only" filter).
- **`outdated` retires** the question (`retired = true`, with the same agent marker and the sources). It leaves practice, exam mode and PDFs until a maintainer reactivates it. This is reversible per question or in bulk.
- **Maintainers filter and bulk verify.** The maintenance pages (To verify and Questions) get a filter **"Agent suggestions"** (all, answer changed, explanation only, retired by agent, per run) next to the existing filters, with the change shown as before and after and the cited sources. Actions on the filtered list: **bulk verify** (sets Verified by the maintainer and clears the marker), **bulk revert** (puts back the stored explanation and answer, clears the marker), and for retired ones **bulk keep retired** or **bulk reactivate**. The existing single-question verify and retire stay. The API gains the filter parameter (`?agent=suggested`) on the question list and one bulk endpoint taking the same filter or a list of ids.
- **Safety net.** Every overwrite stores the previous text and answer (`explanation_history`, `answer_history`); an audit record keeps model, prompt version and sources; a **run-level guard** stops a run whose answer-change rate is far above the golden-set baseline; a settings **kill switch** stops the agent writing while keeping the checks.

### 6.5 Running it

- **Where:** a hosted agent `verifier` (Invocations protocol), one session per exam; dispatch through a queue `verify-requests` and the same dispatcher Function as the other agents.
- **Quota:** Terra is one quota per model and region (1000K tokens a minute in the current subscription) shared by all Terra deployments; the PDF pipeline and the verifier would compete. Give the verifier its own deployment with its own capacity and schedule the bulk runs off-peak.
- **Size of the job:** every question needs reasoning plus several tool calls. As a rough guide a full pass over about 30,000 questions is hundreds of millions of tokens, hours at full quota, and a real cost; therefore **prioritise** (Microsoft exams first, non-retired, exams whose outline changed, questions with no or conflicting answers) and **cache** by question text hash plus the source page versions.
- **Cadence:** on import, on request for one exam, and periodically (for example quarterly) for exams still published by the provider.

### 6.6 Quality

- A golden set of questions with known good answers and known outdated ones drives an evaluation (see 9.5): accuracy of verdicts, citation validity (every URL resolves and contains the quote), false "answer differs" rate.
- The maintainers' agent-suggestion filter is the review surface; a random sample of each run is also reported to them with before and after and sources, and a run whose answer-change rate is far above the golden-set baseline stops itself (run-level guard).
- Log every model call and tool call with the question id for audit.

### 6.7 Risks

- A confident wrong verdict is applied immediately but only as an unverified suggestion: mitigated by required citations, the golden-set accuracy bar before the first bulk run, the maintainers' filter and bulk revert, history, the sample report and the run-level guard. A wrong `outdated` verdict hides a good question until a maintainer reactivates it (bulk action available).
- Practice shows suggestions like any Unverified question, so a wrong change can be seen by learners before a maintainer looks; the filter and revert shorten that window **[decide]** whether agent suggestions should be hidden from practice until verified.
- MCP server availability and rate limits are not documented in what was read **[verify]**; the agent must back off and record "inconclusive" rather than fail the run.
- Learn pages change: re-check verdicts older than the page version they cite.
- Cost and quota contention (above).

## 7. Access: simple and identity-based

Decision: no VNet, private endpoints or Network Security Perimeter. Security rests on identity, with the data services kept as closed as their own settings allow without any network design.

- **Managed identities everywhere** (always preferred): the Function, the Container Apps jobs and the MCP app each have one; hosted agents have their agent identity. Roles are least-privilege: Storage data roles per container or queue, SQL database users mapped to the identities with only the roles they need.
- **SQL:** Microsoft Entra authentication only (no SQL logins); TLS enforced; the server firewall limited to what is needed (the "allow Azure services" switch is the simple option and is acceptable because every login needs an identity) **[verify]** whether a narrower rule per identity is practical.
- **Storage:** shared keys stay off (already so); the firewall and "trusted Azure services" or resource-instance rules where the calling service supports them, otherwise identity alone **[verify]** per caller.
- **Foundry:** local (key) authentication off once the jobs and agents use identities; the `FOUNDRY_API_KEY` and its Key Vault secret are removed.
- **Key Vault:** only what cannot be an identity (the Entra client secret for sign-in; a federated credential can replace it later).
- **What this does not give:** network isolation. Services keep public endpoints, protected by identity and the services' own firewalls. This is a conscious trade-off for simplicity and can be tightened later (the plan does not block private endpoints).

## 8. Fast delivery of pictures and PDFs

Today every file passes through the API. Options, in order of preference:

1. **Make the API path fast** (a warm API; `Cache-Control: private, max-age` is already set; add `ETag` and `Last-Modified` for cheap revalidation; stream without buffering). No security change; the first fetch of each file still costs one API request.
2. **Embed time-limited links** in the question JSON (Entra-signed user-delegation SAS, bucketed by hour so URLs stay cacheable) so the browser fetches pictures and pre-built PDFs straight from Blob and never wakes the Function. Works on the single storage account because no perimeter blocks SAS; the login check moves to link creation.

Recommendation: 1 now and measure in Phase 0; add 2 if file delivery shows up as the main cost **[decide]**.

## 9. Part D: environments and CI/CD on Azure DevOps (last step)

### 9.1 Three stages

| Stage | Purpose | Data | Deploys |
|---|---|---|---|
| **dev** | Deploy on the fly, break things, try features | A handful of exams (including one picture-heavy exam) | From any branch, on demand |
| **test** | Automatic: tests are written and run here; **the model is evaluated on picture extraction** | A fixed fixture bank plus the golden evaluation set | Automatically on every merge to `main`, and nightly |
| **prod** | The real thing | The full bank | Promotes exactly what passed in test, after an approval |

Isolation: **one resource group per stage** in the same subscription (decision), named `rg-certprepper-dev`, `-test` and `-prod` with a stage suffix on every resource name. Consequences to plan for: (1) **model quota is per subscription and region, not per resource group**, so the three Foundry accounts share it (Terra 1000K tokens a minute, Luna 250K in the current subscription); give each stage a fixed share, for example prod the largest, test enough for the evaluation runs, dev a small one, and keep their sum under the quota; (2) roles are granted at resource-group scope so the dev pipeline identity cannot touch prod; (3) budgets and alerts are set per resource group; (4) dev and test use smaller sizes (SQL serverless with auto-pause is fine there, not in prod; low model capacity; `scheduled_jobs = false`).

### 9.2 Azure DevOps setup (done once, at the end)

- **Service connections:** Azure Resource Manager with **workload identity federation** backed by a **user-assigned managed identity per stage** (no secrets). One connection per stage, never "grant access to all pipelines", least-privilege roles at the **stage's resource group**. Terraform creates role assignments, so the identity needs a role that can do that, limited to the stage's scope; the sign-in redirect script in `entra.tf` needs permission on the app registration (or moves into the pipeline as an explicit step) **[verify]**.
- **Approvals and checks on the prod service connection**, not on the environment (checks on the connection cannot be bypassed from pipeline code); a required template so only the governed pipeline can use it; branch policies on `main` (pull request, build validation).
- **Terraform:** remote state in a storage account with Entra access and blob-lease locking, one container per stage; `plan` published as an artifact and the **same plan applied** after approval; a scheduled drift check per stage; environment values as non-secret `.tfvars` files per stage in the repository; secrets stay in Key Vault.
- **Agents: self-hosted (decision, probably).** Self-hosted parallel jobs have no time limit, and Azure DevOps charges for the number of jobs run at the same time, not the number of agents registered (one self-hosted parallel job is free; more are bought). Practical shape **[decide]**: a **Linux VM scale set** (or Managed DevOps Pools, the managed alternative) with Docker, Python, Node, Terraform and the Azure CLI, built from an image by a pipeline and patched regularly, with a managed identity for reading private resources and no stored credentials. Docker on the agent matters: the pull-request tests need **service containers** (SQL Server, Azurite), which agents running as Azure Container Apps jobs cannot provide, so that cheaper option is only suitable for the deployment jobs. Scale the pool to zero when idle; size it for the parallel graph in 9.3.
- **Licensing note:** Microsoft-hosted agents would give a free job with 1,800 minutes a month and a 60 minute job limit; the self-hosted route avoids the time limit that long model evaluations would hit.

### 9.3 Pipelines

- **Pull request pipeline (fast, all parallel jobs):** Python format and lint, frontend format check, backend tests split by area (`tests/<area>/`) as a matrix against SQL Server and Azurite service containers, frontend unit tests, exporter tests, README check, `terraform fmt` and `validate`, a dependency and secret scan. Result: minutes, not the sum of the parts.
- **Build once:** the images (API zip, import and export agents, verifier, MCP) are built in parallel on every merge and tagged with the commit; the same artifacts go to every stage.
- **Deploy a stage, as a dependency graph (not the serial `deploy.sh`):**
  1. Core resources the others need (resource group, registry) — one minute.
  2. **In parallel:** image builds (4 to 6 jobs) **and** the long infrastructure apply (SQL, Foundry deployments, Function, Static Web App; about 15 to 25 minutes, mostly waiting on Azure). Today these run one after the other.
  3. **In parallel:** database migration, API deploy, frontend build and upload, agent version creation.
  4. Smoke test, then (dev and test only) data load and picture translation, each sharded over exams like the manual run this month (six jobs finished the pictures in about 25 minutes).
- Splitting the Terraform into layers (foundation, platform, apps) keeps state locks short and lets independent layers apply at the same time; Foundry's one-change-at-a-time rule stays inside its own layer.
- **Rollback:** redeploy the previous artifact (images, API zip, agent versions are immutable and pinned); expand-and-contract database migrations so a rollback never needs a schema rollback; SQL point-in-time restore is the safety net for prod.

### 9.4 Test stage content

- **Unit tests:** the existing suite (no cloud), run in the pull request pipeline and again in test.
- **Integration tests:** against the deployed test stage with a service identity: API behaviour with real SQL and Storage, an import of a small PDF and a ZIP end to end with the real models, an export of one exam through the hosted agent, the question check on a small set, sign-in redirect, permission rules per role.
- **Smoke tests:** after every deployment of any stage: health with the build id, the page loads, a question page, a PDF download, one assistant turn.
- **Browser checks:** the existing `uicheck` scripts, run headless against the test stage.

### 9.5 Model evaluation (test stage)

A versioned **golden set** kept **in the repository** under `evaluation/golden/` and **managed by the team that owns the repository** (reviewed through pull requests, owners named in a `CODEOWNERS` file): picture cases (hundreds of pictures with the expected Markdown and the expected "convertible or keep"), PDF cases (a few PDFs with the expected questions and answers), verifier cases (questions with known verdicts). Keep it small and curated (a few hundred pictures, a handful of PDFs, a few dozen verifier cases) so the repository stays light. It is derived from exam material, so the repository must stay private; a README in `evaluation/` documents the format and how to add a case (the README checker applies).

- **Picture extraction metrics:** share of pictures classified as convertible/keep correctly; for tables, cell-level accuracy and exact-table match; code and text, character-level similarity; confidence calibration (how often confidence 0.9 or more is wrong).
- **Gates:** no drop beyond an agreed margin against the stored baseline; a model or prompt change fails the pipeline until the baseline is consciously updated.
- **Runs:** on merges that touch prompts, models or the pipeline code, and nightly; results published as a test report and trended (Application Insights or the Foundry evaluation views).
- **Long runs** exceed a free-tier job's 60 minutes: the pipeline starts the evaluation as a hosted-agent or container job and polls it (a check or a short loop), instead of holding an agent for the duration.

### 9.6 Keeping the escape hatch

`deploy.sh` stays as the local, manual path and calls the same scripts as the pipeline, so the two cannot drift; the READMEs of `deploy/` describe both. The lessons of this month's manual deployment (the API health check that cannot pass on a new site, per-subscription quotas, sharded imports and picture jobs) are encoded in the pipeline steps instead of being re-learned.

## 10. Phases

| Phase | Content | Exit criteria |
|---|---|---|
| 0 Measure and spike (about a week) | Cold and warm times per endpoint and per picture request; try an always-ready instance; spike driver in the Flex runtime and job image; spike `JSONField` and full-text from the ORM; one agent run end to end; check whether hosted agents can reach SQL and Storage with their identity | Measurements, a go/no-go with expected gain, chosen driver, an agent run reading SQL and Blob |
| 1 Foundations | Django 5.2 upgrade; a warm API; a manually created dev stage with its own Terraform workspace | Suite green on 5.2; dev stage reproducible from the Terraform |
| 2 SQL | Models, migrations, `store/` implementation behind a setting, tests on SQL Server | Suite green on both stores |
| 3 SQL cut-over | New SQL database, migrate, re-import the banks, edits and exam info, picture translation, embeddings; then removal of the Table code and tables | SQL counts equal the bank files; the full suite and smoke tests pass on SQL |
| 4 Identity hardening | Foundry local auth off and key removed; SQL Entra-only; storage and SQL firewalls tightened where the callers allow; roles reviewed | Everything runs on identities for a week |
| 5 Agents, interactive | Assistant and voice | Latency and cost within bounds for a month |
| 6 Agents, batch | Import, picture translation, **PDF export** (pre-built and custom) | Crash recovery tested by killing a run; PDFs served from Blob quickly |
| 7 Question check | The verifier agent with the Learn MCP tool; batch job over the Microsoft exams; the same check inside the PDF import; agent-suggestion marker, maintainer filter with bulk verify, bulk revert and bulk reactivate, explanation and answer history with revert per run | Golden-set accuracy meets the agreed bar; import shows the verdict; changes revertible per run |
| 8 Clean-up | Remove old jobs, Table code, key; update READMEs and the deploy guide | README checker and layer tests green |
| 9 **Environments and CI/CD (last)** | Test and prod stages in their subscriptions, remote Terraform state, Azure DevOps project, service connections with workload identity federation, approvals on prod, pull request and deployment pipelines, parallel graph, test stage with unit, integration, smoke and model evaluation | A merge flows dev to test to prod with the evaluation gate; rollback rehearsed once |

Each phase ends with the READMEs of the folders it touched updated and can be stopped without losing earlier gains.

## 11. Other suggestions, ranked by value for stability

1. Remote Terraform state with locking (today the state is local and holds secrets; a crashed session already left a half-finished deployment). It is part of the last step (9) but can come earlier on its own at little cost.
2. A warm API (always-ready instance, or Container Apps with a minimum replica): probably the largest user-visible speed-up for the least work.
3. A model evaluation set (see 9.5), which can be started before the pipelines exist and run by hand.
4. Blob versioning and soft delete, resource locks on the data accounts.
5. Guardrails (content safety) on the assistant and voice agents.
6. `ETag` and `Cache-Control` on list endpoints so the browser revalidates cheaply after SQL.

## 12. Open points

Settled by the owner on 2026-11-14 and now part of the plan: Microsoft-only question check with optional later sources; agent changes applied but unverified, with a maintainer filter and bulk verify; `outdated` retires the question; self-hosted pipeline agents; the golden set in the repository; resource groups for the stages; no fallback period for the old jobs and tables; **no data is migrated, everything is re-imported**.

Settled by the defaults the owner accepted: pictures and PDFs through the API first, with direct links only if Phase 0 shows file delivery dominates; the simple SQL firewall setting with Entra-only logins; agent suggestions shown in practice like any unverified question; a VM scale set with Docker for the pipeline agents, patched by a scheduled image build; about four parallel jobs to start.

Nothing is open that blocks a phase. What remains are the things Phase 0 and later phases must **verify** (listed in 13).

## 13. Facts used and what is unverified

Read in the documentation on 2026-11-14: hosted agents (containers, sessions, sandboxes, idle timeout, protocols, background mode, crash-recovery opt-in, limits, regions); Azure SQL serverless auto-pause; `mssql-django` 2.0 (Django 5.2 to 6.1, `JSONField`, `ActiveDirectoryMsi`, `mssql-python` option, test database limitation with managed identity); SQL full-text search is part of Azure SQL Database. The Network Security Perimeter was researched and **dropped by decision** (Azure SQL support was still in preview).

Also read: self-hosted parallel jobs have no time limit and are charged per job run at the same time, not per agent; the Microsoft Learn MCP server is a remote, unauthenticated endpoint (`https://learn.microsoft.com/api/mcp`) that can be added to a Foundry agent as a custom MCP tool; non-streaming MCP tool calls have a 100 second limit (preview note); Azure DevOps workload identity federation service connections (managed identity type) are generally available; approvals are best placed on the service connection; Microsoft-hosted agents have one free parallel job with 1,800 minutes a month and 60 minutes per job for private projects, paid parallel jobs lift the limits; self-hosted parallel jobs have no time limit.

To check in Phase 0: hosted-agent general availability and price; the SQL driver in the Function runtime; whether hosted-agent identities can reach SQL and Storage as planned; the SQL firewall options per caller; full-text options in the chosen tier; the PDF image's disk footprint in the sandbox; real cold-start numbers for the API. To check in Phase 7: how the Learn MCP tool is attached to a hosted agent (toolbox or MCP client in code), its rate limits, and whether any comparable source exists for the other providers. To check in Phase 9: the permissions the pipeline identity needs for Terraform role assignments and the sign-in app registration, and the cost of the parallel jobs.
