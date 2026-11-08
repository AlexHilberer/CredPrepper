# Plan: Azure SQL and Foundry hosted agents

Status: **proposal, nothing implemented.** Written 2026-11-14 as a base for discussion; no code changes come with it. Decisions are marked **[decide]**, facts that must be checked before committing are marked **[verify]**.

## 1. Summary

| Topic | Recommendation |
|---|---|
| Data | Move the structured data (catalog, questions, users, progress, flags, attempts, import state, OAuth tokens, embeddings) into **Azure SQL Database**. Keep **Blob Storage** for files and **Storage Queues** (or move to Service Bus) for dispatch. Retire Table Storage. |
| Latency | **Measure first.** The slowest request is probably the Function's cold start, not the data layer. Fix that in the same project (always-ready instance), then judge what SQL still has to buy. |
| Jobs | Move the **LLM-heavy, long-running work** (PDF import, picture translation, assistant, voice, later the MCP practice agent) to **Foundry hosted agents**. Keep the **PDF export on Container Apps**: it is CPU work with no model, so an agent adds cold starts and nothing else. |
| Framework | The code does **not** use LangGraph today (see 2). Do not add a framework only to deploy. Host the existing Python behind the Invocations protocol; adopt Microsoft Agent Framework or LangGraph only if a graph (branching, human approval steps) is wanted. |
| Stability items | Remote Terraform state, CI/CD with OIDC, Entra-only access to Foundry and SQL, model evaluation set, staging environment. See 9. |

## 2. Premises checked against the code

- **LangGraph is not used.** The PDF pipeline in `backend/exams/imports/pdf/` is plain Python: `prepare` → `extract` → `stitch` → `answers` → `build` → `areas`, with each window's model answer stored as a blob so a repeated run skips finished work. No LangGraph or LangChain dependency exists; the old design document planned it and it was never built. The existing blob checkpoints are already the durable-execution mechanism a hosted agent would want.
- **Table Storage is the only database.** Everything goes through `backend/exams/store/`, the one layer that touches storage. That is what makes a data migration tractable: views and domain code do not change if the repository interface stays.
- **The jobs today:** import worker (queue-triggered Container Apps job, 2 vCPU / 4 GiB, up to 3 at once), PDF export worker (queue-triggered, 1 vCPU / 2 GiB, LaTeX), manual importer job (data load, picture translation, embeddings, backups), weekly rebuild and weekly backup (scheduled; switchable off with `scheduled_jobs`).
- **Models:** `pdf` (Terra) and `assistant` (Luna) deployments plus embeddings, all in one Foundry account that already has a project.

## 3. Goals and non-goals

Goals: faster, more predictable reads for questions and lists; fewer places where correctness lives in application code (counts, joins, concurrency, search); a runtime for model-heavy work that shows what each run did; no long-lived secrets; a repeatable, reviewable deployment.

Non-goals: changing the public API, the question format, URLs or the frontend; changing the layer rules (`store/` stays the only data layer); renaming anything stored.

## 4. Part A: Azure SQL

### 4.1 Why SQL, and what it will not fix

Table Storage has no joins, counts, offsets or secondary indexes, and the code works around that: list endpoints scan one exam partition of light columns (up to about 600 rows) and page in Python; the Admin statistics scan whole columns; `?q=` text search downloads documents; documents are chunked over string properties because of the 32K limit; concurrency uses ETags in `store/concurrency.py`; duplicate detection runs NumPy over vectors fetched from a table; the backup is custom code. SQL gives indexes, `COUNT`, joins, transactions, `rowversion`, full-text search, native `vector` columns and built-in point-in-time restore.

It will **not** fix: Flex Consumption cold starts, the Static Web App's 45 s request limit, or model latency. If the first request after idle takes seconds, that is the Function waking up, and a faster database cannot help it. **Phase 0 measures this** before any migration (see 8).

### 4.2 Where each kind of data goes

| Data today | Target | Why |
|---|---|---|
| providers, exams, areas, panels, levels | SQL | Small, relational, read on every page |
| questions (payload JSON, status, area, panel, retired, accepted, deleted) | SQL, typed columns plus an `NVARCHAR(MAX)` JSON payload with a CHECK `ISJSON` | Filters and counts become indexed queries; the payload stays flexible per question type |
| question text for search | SQL full-text index on a plain-text column (stem, answers; never explanations, as today) | Replaces the document scan behind `?q=` **[verify]** full-text availability and language settings |
| users, roles, maintained exams, preferences | SQL | Joins with progress and flags |
| progress, attempts | SQL (largest tables: user × question) | Per-user per-exam summaries by one query |
| flags and review queues | SQL | Queues become filtered, ordered queries |
| imports, import items, decisions, counts | SQL | Category tabs and counts are queries instead of scans; the `importitems` document stays a JSON column |
| MCP OAuth clients, states, codes, tokens | SQL (hashed values, expiry column) | Simple TTL cleanup |
| embeddings | SQL `vector(1536)` column; exact `VECTOR_DISTANCE` per exam | One exam has far under 50,000 vectors, the range where exact search is recommended; drops the NumPy path and the packed-float table **[verify]** version and index options in the chosen tier |
| pictures (`media`, `uploads`), crop records | Blob | Files |
| exported PDFs | Blob (record rows in SQL) | Files |
| import sources, page renders, window results, picture-translation cache and originals, archive | Blob | Write-once files; keep as is |
| backups | SQL built-in backups plus long-term retention; keep an occasional logical export to Blob for portability | Replaces `backup_data`/`restore_data` for the database; images are covered by blob soft delete and versioning |
| queues `import-requests`, `export-requests` | Keep Storage Queues for now; consider Service Bus | Service Bus adds dead-lettering and delivery counts that the workers emulate today **[decide]** |

### 4.3 Tier and connectivity

- **Service:** Azure SQL Database, one database. General Purpose, **serverless with auto-pause disabled** (minimum 0.5 to 1 vCore, maximum 2 to 4), or a small provisioned size. Auto-pause resume takes about a minute, which is the very latency we want to remove, and the driver docs advise a 60 s connection timeout with retries when it is on. Hyperscale is not needed at this size **[decide]** based on measured load.
- **Authentication:** Microsoft Entra only, no SQL logins. The Function, the Container Apps jobs and any hosted agent each use a managed identity mapped to a database user with the least role they need (`db_datareader`/`db_datawriter`, plus DDL only for the migration identity).
- **Network:** today there is no virtual network. Minimum: Entra-only plus the server firewall. Better for stability and security: VNet integration for the Function and the jobs and a **private endpoint** for SQL, with public access off. This is a bigger change (Flex Consumption supports VNet integration; the Container Apps environment needs a subnet; hosted agents can use a delegated subnet) **[decide]**.
- **Driver:** `mssql-python` (Microsoft's own driver, takes an `azure-identity` credential directly) or `pyodbc` with ODBC Driver 18. **[verify]** which one runs in the Flex Consumption Python runtime and in the job images without extra packages; this is a one-day spike.
- **Access layer:** two options. (1) Keep the dataclass records and write SQL in `store/` (a thin module per table, parameterised queries, a small connection pool). (2) Django models with `mssql-django` and Django migrations. Option 2 brings migrations and less hand-written SQL but pulls the ORM into a codebase that deliberately has none. **Recommendation:** option 1 with a migration tool (plain versioned `.sql` files applied by a management command), because it preserves the current architecture; revisit after the spike **[decide]**.
- **Concurrency:** `rowversion` replaces the ETag; the API keeps accepting `If-Match` with the version as before.
- **Ids:** keep `<exam-slug>.<number>` question ids, area numbers per exam and panel hashes so URLs, stored links and PDFs stay valid.

### 4.4 Migration approach

1. Define the schema and the `store/` implementation next to the Table one, selected by a setting. Run the existing backend test suite against both (SQL Server in Docker Compose for local tests; Azurite stays for blobs and queues).
2. A one-off command copies Tables to SQL and verifies counts and a content hash per exam. It can be repeated until the cut-over.
3. Cut over per environment with a short read-only window (writes return 503 while the final copy runs).
4. Keep the Tables read-only for two weeks as a rollback, then drop them.
5. Remove the Table code and the table-specific limits (chunking, light columns) in a follow-up.

### 4.5 Risks

- Test and local development now need a SQL Server container; the suite will be slower than against Azurite **[verify]** timing.
- Serverless and paused databases surface as connection errors (error 40613) while resuming: retries are mandatory even with auto-pause off, because of failovers.
- SQL cost is a fixed floor, unlike Table Storage; that is accepted for predictability.
- The model of "documents in properties" disappears: any code that relied on partial updates or on the exact JSON the table returned needs a test pass.

## 5. Part B: Foundry hosted agents

### 5.1 What they are (from the documentation read on 2026-11-14)

- Your own code in a **container image** (any framework, Python or C#, linux/amd64), pushed to Azure Container Registry; Foundry gives each agent a dedicated **Entra agent identity** and an **endpoint**. Deploy with `azd`, the SDK, REST or **Terraform**, also from a source zip.
- **Per-session sandboxes:** each session gets its own VM-isolated sandbox of 0.5/1/2 vCPU with 1/2/4 GiB, a persistent `$HOME` (about 20 GiB total disk at 1 vCPU or more, 20 % reserved, shared with the image), scale to zero after an **idle timeout of 2 to 240 minutes** (default 15), session state kept 30 days.
- **Protocols:** Responses (chat, platform-managed history, **background mode**), Invocations (arbitrary JSON, webhooks, batch, async), Invocations over WebSocket (voice). A2A and Activity (Teams/M365) exist.
- **Long-running work:** background execution lets work continue after the client disconnects; **crash recovery is off by default** and must be enabled (`resilient_background`, or the resilient task primitive for Invocations); the agent is still responsible for idempotent side effects.
- **Limits:** 1,000 concurrent sessions per subscription and region by default (2,000 in a few regions); billing by CPU and memory while sessions are active; versions are immutable with pinning and promotion; Application Insights tracing is injected. West Europe is a supported region.
- **[verify]** whether the features we need are generally available or preview in the account's region and tenant: the pages read do not state it clearly, and long-running MCP is marked preview.

### 5.2 Fit per workload

| Workload | Fit | Notes |
|---|---|---|
| PDF import (prepare, windows, extract, stitch, answers, build, areas, stage) | **Good** | Long-running, model-heavy, already checkpointed in blobs. One session per import gives isolation and parallelism without sizing a worker pool. Poppler and Pillow go in the image. Disk: a 900 MB upload plus page renders stays inside the budget, but check the largest real PDF **[verify]**. |
| Picture translation, embeddings backfill, answer lookup | **Good** | Batch work with model calls; Invocations protocol, one session per exam. |
| Question assistant, voice page | **Very good** | Interactive; Responses protocol gives conversation history, streaming and guardrails. Today the browser stores the history and the server is stateless; this moves it to the platform. Voice fits the WebSocket protocol. Keep the idle timeout long (hours) so the warm-up is rare. |
| MCP practice server | **Possible** | It is an agent in all but name (tools plus OAuth). Hosting it as a hosted agent could also publish it to Teams. Not a priority; keep the Container App until the rest works. |
| **PDF export (LaTeX)** | **Poor** | No model, pure CPU: pandoc and LuaLaTeX, 60 to 120 s per PDF, a big TeX Live image, 1 vCPU / 2 GiB. A sandbox per PDF adds a cold start and the idle billing for nothing. It needs a queue consumer and a weekly trigger, which hosted agents do not offer. Keep it on Container Apps. If one runtime is the goal, it can run behind Invocations, at the price of the warm-up per session. **[decide]** |
| API (Django) | Not applicable | Stays a Function (or moves to Container Apps/App Service, see 9). |

### 5.3 What changes in the architecture

- **Dispatch.** Hosted agents are called over HTTPS; they do not read queues or run on a schedule. The API (or a small queue-triggered Function) starts a run (`background=true` on Responses, or an Invocations call) and stores the run id on the import job; the existing job row and polling UI stay. The weekly rebuild and backup need a timer: an Azure Functions timer trigger or a GitHub Actions schedule calling the endpoint.
- **Retries and visibility.** Today the worker deletes the queue message after finishing and drops a message handed out twice. With agents, the platform's recovery re-enters the handler: enable `resilient_background`, keep every step idempotent (per-window results already are), and keep the job row as the source of truth.
- **Identity and secrets.** The agent identity gets roles on Foundry, Storage and SQL, so `FOUNDRY_API_KEY` and its Key Vault secret can be removed and Foundry local auth turned off. Today the jobs hold the key.
- **Observability.** Traces go to Application Insights automatically; the job logs that vanish when a Container Apps replica ends (a current pain) get replaced by queryable traces.
- **Releases.** Image per agent version, endpoint pinning, promote after a test: better than today's "rebuild the job image and hope".
- **Warm-up.** First request on a cold session pays sandbox provisioning. Acceptable for imports (minutes long); manage it for interactive agents with a long idle timeout.

### 5.4 Code impact

- `imports/pdf/job.py` and the process steps run unchanged inside an Invocations handler; the queue message handling in `management/commands/process_imports.py` becomes the handler's entry.
- `ai/llm.py` keeps its retries and pacer; the pacer is per process today and must become per-deployment aware if sessions run in parallel (the model quota is per deployment, 1000K tokens a minute for Terra in the current subscription).
- A new `agents/` folder for the image definitions and agent code, with its own README.
- `deploy/terraform`: a Foundry project exists already; add the hosted-agent resource per the Terraform guide and remove the extractor job when the agent replaces it.

### 5.5 Risks

- Hosted agents are young; behaviour and limits change. Pin versions, keep the Container Apps path available until the agent has run a month without incident.
- A session sandbox maximum of 2 vCPU / 4 GiB equals today's extractor job, so no headroom for bigger PDFs than today.
- Per-session billing means idle timeouts matter: a 240-minute timeout on a busy interactive agent costs real compute.
- Background results and conversation history live in Foundry; plan retention and deletion for personal data (the assistant sees user text).

## 6. Part C: Other suggestions, ranked by value for stability

1. **Remote Terraform state with locking** (a storage account container with Entra access), plus a pipeline. The state is local and contains secrets today, and a crashed session already left a half-finished deployment to untangle by hand.
2. **CI/CD with OIDC** (GitHub Actions or Azure DevOps): format, tests, the README checker, `terraform plan` on pull requests, `apply` on approval. Replaces most of `deploy.sh`.
3. **Cold-start fix first:** an always-ready instance on the Flex Consumption app, or hosting the API on Container Apps with a minimum replica. Probably the largest user-visible speed-up for the least work; do it in Phase 0.
4. **A second environment** (test) in its own subscription or resource group, created by the same Terraform with a different workspace. The deploy to a new subscription this month shows the pieces that only work in an old setup (the API health check on a new site, quotas that differ per subscription).
5. **Model evaluation set.** Keep a golden set (a few PDFs with expected questions, the picture cases with expected Markdown) and run it in CI or on demand with Foundry evaluations, so a model swap (we just moved to Terra and Luna) is measured instead of assumed.
6. **Entra-only Foundry** (local auth off) once agents and jobs use identities.
7. **Storage hardening:** blob versioning and soft delete, resource locks on the data accounts.
8. **Service Bus** for the import and export dispatch if dead-lettering or session ordering is wanted.
9. **Guardrails** (content safety) on the assistant and voice agents.
10. **Front-end caching:** the in-memory 5-minute cache is sound; after SQL, add `ETag`/`Cache-Control` on list endpoints so the Static Web App edge and the browser revalidate cheaply.

## 7. Target architecture (sketch)

```mermaid
flowchart TB
    B["Browser: React"] --> SWA["Static Web App"]
    SWA --> API["API: Django on Functions or Container Apps (always warm)"]
    API --> SQL[("Azure SQL<br/>catalog, questions, users, progress, imports, vectors")]
    API --> BLOB[("Blob<br/>pictures, PDFs, import files")]
    API -->|"start run"| AG["Foundry hosted agents<br/>import, pictures, assistant, voice"]
    AG --> SQL
    AG --> BLOB
    AG --> M["Foundry models<br/>Terra, Luna, embeddings"]
    API -->|"queue"| EXP["Container Apps job: PDF export"]
    EXP --> BLOB
    EXP --> SQL
    TIMER["Timer: weekly rebuild, backup"] --> API
```

## 8. Phases

| Phase | Content | Exit criteria |
|---|---|---|
| 0 Measure and spikes (about a week) | Time cold and warm requests per endpoint (list, detail, stats, search, review) and where the time goes; try the always-ready instance; spike `mssql-python` versus `pyodbc` in the Flex runtime and a job image; spike one hosted agent running the picture translation for one exam | A table of measurements; a go/no-go for SQL with the expected gain; a chosen driver; one agent run end to end |
| 1 Foundations | Remote state, CI/CD, test environment, Entra-only Foundry design | Pipeline applies to the test environment |
| 2 SQL | Schema, `store/` SQL implementation behind a setting, tests against SQL Server, migration command | Full suite green on both stores; counts and hashes match on a copy of production |
| 3 SQL cut-over | Production cut-over, two-week read-only Table fallback, then removal | No rollback needed for two weeks; Table code removed |
| 4 Agents, interactive | Assistant and voice as hosted agents | Latency and cost within agreed bounds for a month |
| 5 Agents, batch | PDF import and picture translation as agents; extractor job removed | Imports run through agents with crash recovery tested by killing a run |
| 6 Clean-up | Remove the API key, old jobs and Table code; update READMEs and the deploy guide | README checker and layer tests green |

Each phase ends with the READMEs of the folders it touched updated, and can be stopped without losing the earlier gains.

## 9. Decisions to take together

1. Is the goal "faster questions" first (then Phase 0 decides how much SQL is needed), or "a proper relational model" (then SQL regardless of the measurement)?
2. Private endpoint and VNet now, or Entra-only with firewall first?
3. SQL access: hand-written `store/` SQL (recommended) or Django ORM?
4. PDF export: stay on Container Apps (recommended) or move behind a hosted agent for one runtime?
5. Queue: stay on Storage Queues or move to Service Bus?
6. Keep the Container Apps import worker as a fallback after the agent is live, and for how long?
7. Test environment: separate subscription or resource group in the same one?

## 10. Facts used and what is unverified

Read in the documentation on 2026-11-14: hosted agents (containers, sandboxes, sessions, idle timeout, protocols, background mode, crash recovery opt-in, limits, regions including West Europe); Azure SQL serverless auto-pause (about a minute to resume; a 60 s connection timeout advised); vector data type, `VECTOR_DISTANCE` and vector indexes generally available in Azure SQL Database; the `mssql-python` driver with `azure-identity`; Flex Consumption with managed-identity access to Azure SQL.

Not verified, to be checked in Phase 0: hosted agents' general-availability status and pricing for this tenant; the SQL driver in the Function runtime; full-text search options; the exact disk footprint of the PDF image inside the sandbox budget; real cold-start numbers for the current API.
