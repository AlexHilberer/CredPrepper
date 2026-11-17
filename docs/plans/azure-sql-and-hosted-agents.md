# Plan: Azure SQL, hosted agents and identity-based access

Status: **partly implemented; the SQL parts were dropped (see the decision below), the import hosted agent is built and proven.** First written 2026-11-14 and revised: with the owner's decisions, against the Microsoft Learn documentation, and (2026-11-16) with the uniform upload path and area suggestion, refined the same day (every statement about an Azure service is checked; sources in section 15). No code changes come with it. Open points are marked **[decide]**; things only a test can settle are marked **[verify]**; proposed defaults the owner still has to confirm are marked **[confirm]**.

## Decision 2026-11-16: Azure SQL tried, measured and dropped

Phases 2 and 3 were built (hybrid store, SQL cut-over on `alh`, free-offer database in Sweden Central) and benchmarked against the Table store with the same data, from the same machine, medians in milliseconds.

| Operation (30,130 questions, 132 exams) | Table | SQL |
|---|---|---|
| List exams / get one exam | 168 / 52 | 306 / 223 |
| Question list of one exam (filtered) | 236 (243) | 154 (148) |
| One question / 20 questions | 89 / 118 | 120 / 142 |
| Every question into Python | 12,426 | 9,306 |
| Admin stats scan | 12,437 | 10,860 |
| Count inside the database | not possible | 60 to 130 |
| Write 30,130 questions | 229 s | 424 s |

Result: no gain for the user paths (lists 80 ms faster, lookups slower), a 100x gain only for aggregates that two admin pages use and that maintained counters can serve, and costs the owner did not want: the free tier pauses after 15 idle minutes, a firewall rule for the owner's machine, SQL users and permissions, and a status mismatch for the PDF worker (it writes Table records). **Decision:** the store stays on Table Storage and the SQL code, Terraform and scripts were removed. Phases 2 and 3 below are kept as the record of what was tried; the hosted-agent phases stand, and Phase 5 (import agent) was proven on `alh`.

## 0. What changed in this revision

**Corrections from the documentation check** (applied throughout):

- Hosted agents are **generally available** (only the Python Agent Framework hosting package is prerelease and the agent memory store is preview).
- Static Web Apps proxies only **HTTP** to its linked API (no WebSocket) and a linked backend **cannot be network-isolated**. The voice page therefore cannot use a WebSocket agent through the site, and the API Function stays publicly reachable while the Static Web App fronts it.
- The SQL setting "allow Azure services" admits **all of Azure, including other customers' subscriptions**; it is only acceptable together with Entra-only logins and least-privilege database users.
- The SQL driver is **`mssql-python`** (it ships the ODBC driver as a pip dependency; Linux App Service Python images do not include ODBC Driver 18).
- Storage resource-instance rules do not cover Functions or Container Apps, so without a VNet the storage account is protected by **identity only**.
- The Microsoft Learn MCP server is free and generally available but **rate-limited and not a fixed API**: clients must list its tools at runtime through an agent framework.
- Terraform remote state needs **`use_azuread_auth = true`** because shared keys are off on our storage.
- Model deployments have a **requests-per-minute limit tied to their tokens-per-minute**, which explains the embedding 429s seen this month.
- Switching off Foundry key authentication takes **minutes to several hours** to propagate.
- A Flex Consumption **timer trigger with a user-assigned identity needs "Monitoring Metrics Publisher"** on Application Insights or it never fires.

**Changes to earlier decisions, accepted by the owner on 2026-11-14:**

| # | Earlier decision | Now | Why |
|---|---|---|---|
| P1 | CI/CD is the last step | Split it: a **small pipeline early** (remote state, pull-request checks, automatic deploy to dev and test) and the **full CI/CD last** (prod approvals, evaluation gate, full parallel graph) | Phases 2 to 7 change the database, Django, the runtime and add an agent; doing that by hand repeats this month's crash and manual fixes |
| P2 | Any agent change makes the question Unverified | **Explanation-only rewrites keep Verified** (still marked as agent suggestion and listed in the filter); answer changes and retirements make it Unverified | All imported questions start Verified; a first run that rewrites ~13,000 explanations would otherwise empty the "verified only" view overnight |
| P3 | Assistant and voice move to hosted agents | **Keep the assistant and voice in the API**, calling the models directly as today; hosted agents for long-running and batch work only | Static Web Apps allows no WebSocket and cuts requests at 45 s; an extra hop plus a session cold start makes interactive turns slower, and both features already work |
| P4 | Self-hosted pipeline agents on a VM scale set | **Managed DevOps Pools** | They count as self-hosted (same licensing, no time limit) but Microsoft runs and patches the machines |

Also added: a measurable speed target (p95), a **pilot gate** before the bulk question check, the dispatcher inside the existing Function app, and a decision on the internal question format at the re-import.

**Added on 2026-11-16 (owner's requests):**

1. **One upload path for everything.** The initial load of the question banks goes through the same bulk-upload procedure as any user upload; the local `exam_questions/` layout is changed to match (each exam folder is an upload package in the public format). An **auto-approve toggle**, usable **by admins only** (in the upload screen of the app, and by the system identity for the first test-bank load), approves every uploaded question automatically. See section 10.
2. **Area suggestion by Terra, for all exam types.** The check agent also proposes an area when a question has none, for every provider; **for Microsoft exams it has the Microsoft Learn MCP server available**; **the area with the highest confidence wins**, i.e. what Terra suggests is applied. See 6.8.

## 1. Decisions taken

| Question | Decision |
|---|---|
| Main goal | **Speed first**, a clean relational model as a welcome side effect. Phase 0 measures against a target (section 3). |
| Network and access | **Simple: managed identities everywhere (always preferred), Entra-only access.** No VNet, private endpoints or Network Security Perimeter. |
| Data access | **Django ORM** (`mssql-django`) with Django migrations. |
| Embeddings | **Stay in the storage account** (`embeddings` table, NumPy lookup). |
| Messaging | **Storage Queues stay**; no Service Bus. |
| Question check | **Verification agent on Terra with the Microsoft Learn MCP server**: current or not, correct answer or the best given one, a rewritten explanation that overwrites the old one. **The PDF import runs the same check.** |
| Upload path | **One path for all questions**: the initial bank load is a bulk upload (packages in the public format). An **auto-approve toggle for admins only** (upload screen) and the system identity, meant for trusted bulk loads such as the initial test-bank load; with the toggle off (the default, and always for non-admins) every upload goes through review. The local layout changes to upload packages (section 10). |
| Area suggestion | **Terra suggests an area when none is given, for every provider and exam type; Microsoft exams get the Learn MCP tool for it; the highest-confidence area wins and is applied** as an agent suggestion (6.8). |
| Question check scope | **Microsoft only for now**; other providers skipped; sources configurable for later MCP servers. |
| Question check trust | Changes are **applied but not approved**: marked as agent suggestion, **maintainers filter by agent suggestions and bulk verify**. Answer changes and retirements make a question Unverified; **explanation-only rewrites keep Verified** (P2). **`outdated` retires** the question (reversible in bulk). |
| Stage isolation | **Resource groups** (one per stage) in one subscription. |
| Old jobs and data | **No fallback period; no data migrated, everything re-imported** (early alpha, no active users). |
| CI/CD | **Three stages** (dev, automatic test, prod) on **Azure DevOps Pipelines** with workload-identity service connections, as parallel as possible; **a small pipeline early, the full CI/CD last** (P1). |
| CI/CD agents | **Managed DevOps Pools** (self-hosted licensing, Microsoft-managed machines) (P4). |
| Assistant and voice | **Stay in the API**, calling the models directly (P3). |
| Golden evaluation set | **In the repository**, managed by the repository team. |
| PDF export | **Processing in Foundry hosted agents**; pre-built PDFs in Blob Storage and fetched from there; custom builds run on an agent. |
| Defaults accepted | API delivery of files first; "allow Azure services" with Entra-only logins (see 7); agent suggestions shown in practice like any unverified question; about four parallel jobs to start. |

**Decided 2026-11-16 (after the Phase 0 spikes):** the SQL database is created in **Sweden Central** (West Europe refuses new SQL servers on the subscription; the resource group may hold resources of several regions, so it stays in the one group). The question bank is imported **once, into SQL** (Phase 3); Phase 1b is built and tested locally on the Table store without loading the bank into Azure first. The speed baseline is therefore measured after Phase 3, on the loaded SQL store (and compared with the Table numbers from the local stack).

## 2. Summary

| Topic | Plan |
|---|---|
| Data | Catalog, questions, users, progress, flags, attempts, import state and OAuth tokens in **Azure SQL** through the Django ORM. Files, embeddings and queues stay in the storage account. |
| Speed | Measure first against a p95 target. Likely wins: always-ready API instance, cacheable file delivery, indexed queries. |
| Jobs | PDF import, picture translation, question check and **PDF export** as **Foundry hosted agents**, started by queue-triggered functions in the existing Function app. Assistant and voice stay in the API. |
| Access | Managed identities, Entra-only SQL, shared keys off, Foundry keys off, least privilege. Honest limit: services keep public endpoints (section 7). |
| Upload path | Initial load = bulk upload of packages in the public format; admin-only auto-approve toggle; one validation, picture, area and commit path (section 10). |
| Area suggestion | Terra proposes an area when none is set, for all providers (Learn MCP for Microsoft exams); highest confidence wins (6.8). |
| Question check | One verifier (Terra plus Learn MCP) used by a batch job and by the PDF import; pilot before the bulk run. |
| Environments and CI/CD | Dev, test (unit, integration, smoke, model evaluation), prod in resource groups; Azure DevOps; early small pipeline, full CI/CD last (P1). |

## 3. Premises and target

- **LangGraph is not used today** (decision 2026-11-16: it is combined with the Microsoft Agent Framework in the hosted agents where the framework cannot do the job alone, see 5.4). The PDF pipeline (`backend/exams/imports/pdf/`) is plain Python with per-window results stored as blobs, so a repeated run skips finished work. Host it as it is.
- **All storage access goes through `backend/exams/store/`**, which keeps the migration contained.
- **Every picture and PDF is streamed through the API** (`media/blobs.py`, login required, `Cache-Control: private, max-age=86400`): a page with many pictures costs one Function request per picture the first time.
- **Django is pinned to 5.2** (upgraded 2026-11-16, 778 backend tests green; `mssql-django` 2.0 needs Django 5.2 to 6.1) with Django REST Framework 3.16.
- **Jobs today:** import worker (queue-triggered, 2 vCPU / 4 GiB), PDF export worker (queue-triggered, 1 vCPU / 2 GiB), manual importer job; scheduled jobs are switched off for this deployment (`scheduled_jobs = false`).
- **Target [decide the numbers]:** for example, p95 under 1 s for the question page and lists when warm, under 3 s for the first request after idle, pictures of a page loaded within 2 s. Phase 0 measures today's values; every phase reports against them.

## 4. Part A: Azure SQL with the Django ORM

### 4.1 What it fixes and what it does not

Table Storage has no joins, counts, offsets or secondary indexes; an entity holds at most 1 MiB, a string about 32,000 characters, a batch 100 entities or 4 MiB. The code works around that (partition scans with paging in Python, column scans for statistics, `?q=` downloading documents, JSON chunked over properties, hand-made ETag concurrency, a custom backup). SQL gives indexes, counts, joins, transactions, full-text search and automatic backups. It does **not** fix Function cold starts, the 45 s Static Web Apps request limit or model latency.

### 4.2 Where each kind of data goes

| Data today | Target |
|---|---|
| providers, exams, areas, panels, levels | SQL |
| questions (type, status, area, panel, retired, accepted, deleted, authors, timestamps, version) | SQL with typed columns; the payload in a `JSONField` (`nvarchar(max)`) |
| question search text | SQL full-text index on a plain-text column (stem and answers), queried with raw `CONTAINS`/`FREETEXT` |
| users, roles, maintained exams, preferences; progress, attempts; flags; imports and import items; MCP OAuth tables | SQL |
| embeddings | storage account, unchanged |
| pictures, uploads, crop records, PDFs, import files, window results, picture-translation cache, archive | Blob (record rows in SQL) |
| backups | SQL automatic backups (point-in-time restore, 7 days by default, configurable 1 to 35) and long-term retention (up to 10 years); blob soft delete and versioning for files; the embeddings table keeps the existing backup command |
| queues | Storage Queues |

**Format decision at the re-import [decide]:** the internal payload still differs from the public format v2; because the database is built fresh, this is the cheapest moment to store v2 internally, or to decide deliberately not to.

### 4.3 How the ORM fits

- Models live in `store/` (the data layer), re-exported by `exams/models.py` (tooling in the layer test).
- `store/` functions keep their signatures first and return the existing record dataclasses; later steps may return model instances.
- Django migrations, committed, run by `manage.py migrate` as a deploy step.
- Concurrency: an integer `version` column checked in the update; the API's `If-Match` carries it.
- Ids stay (`<exam-slug>.<number>`, per-exam area numbers, panel hashes).
- Tests: Django `TestCase` with transaction rollback against a SQL Server container; Azurite stays for blobs, queues and embeddings. Managed identity cannot create a test database, so tests use a local SQL login on the container.

### 4.4 Versions, driver and connection

- `mssql-django` 2.0: Django 5.2 to 6.1, Python 3.10 to 3.14, migrations, `JSONField`, bulk operations, transient-error retry, Entra authentication.
- **Upgrade Django 5.1 to 5.2** first, as its own tested change. **Done 2026-11-16.**
- **Driver: `mssql-python`** (`OPTIONS = {"python_driver": "mssql_python"}`): it installs Microsoft ODBC Driver 18 as a pip dependency, so a zip deployment to Flex Consumption works without a custom image. It never enables MARS, which this app does not need. **[verify]** in the Flex runtime with a one-day spike.
- **Authentication:** managed identity (`ActiveDirectoryMsi`, or a token from `azure-identity`); Entra-only authentication switched on at the server, so no SQL login can connect.
- **Region:** Sweden Central (decided 2026-11-16); the Function and Foundry stay in West Europe unless a later measurement says otherwise.
- **Tier:** General Purpose serverless with **auto-pause disabled** in prod (resume takes about a minute); auto-pause is fine in dev and test (then use a 60 s connection timeout and retry error 40613).

### 4.5 Migration approach

1. Models, migrations and the SQL implementation of each `store/` module behind a setting; the same suite runs against both stores.
2. **No data is carried over:** new database, `migrate`, then the **uniform upload with auto-approve** (section 10: packages, edits and exam info, pictures read at load time, areas), embeddings. Users return at first sign-in.
3. Check: SQL counts equal the bank files (132 exams and the same question and picture counts); full suite and smoke tests green on SQL.
4. Delete the Table code (except embeddings), chunking and light columns; drop the old tables. No fallback period.

### 4.6 Risks

- The suite needs a SQL Server container next to Azurite.
- Full-text search leaves the ORM and needs raw SQL and its own tests.
- A fixed monthly SQL cost replaces pay-per-use Table Storage.

## 5. Part B: Foundry hosted agents

### 5.1 What they are (documented)

- **Generally available.** Your code as a container image (or a source zip that Foundry builds), Python or C#, linux/amd64; a dedicated Entra agent identity and endpoint per agent; deploy with `azd`, SDK, REST or Terraform.
- Per-session VM-isolated sandboxes of 0.5, 1 or 2 vCPU with 1, 2 or 4 GiB; persistent `$HOME` (up to 20 GiB at 1 vCPU or more, about 20 % reserved, shared with the image); scale to zero after an idle timeout of 2 to 240 minutes (default 15); sessions kept 30 days.
- Protocols: Responses (history, streaming, background mode), Invocations (any JSON, batch, async), Invocations over WebSocket.
- Long-running work: background execution survives a disconnect; **crash recovery is off by default** and must be enabled; the handler must be idempotent.
- 1,000 concurrent sessions per subscription and region by default; billing by CPU and memory while sessions run; immutable versions with pinning; Application Insights tracing injected; West Europe supported; optional outbound VNet through a delegated subnet (not used here).

### 5.2 Fit per workload

| Workload | Where | Notes |
|---|---|---|
| PDF import | Hosted agent (Invocations) | One session per import; poppler and Pillow in the image; blob checkpoints already make it restartable; runs the question check on Microsoft candidates |
| Picture translation, embeddings backfill | Hosted agent (Invocations) | One session per exam |
| Question check | Hosted agent `verifier` | See section 6 |
| PDF export | Hosted agent (Invocations), by decision | See 5.3 |
| Question assistant | **API (P3)** | Keeps its 42 s turn budget under the 45 s limit; no extra hop or cold start |
| Voice page | **API (P3)** | Static Web Apps cannot proxy WebSocket; HTTP turns as today |
| MCP practice server | Container App | Unchanged |

### 5.3 PDF export in Foundry

- **Pre-built PDFs** of each exam's standard variants are built by the agent and stored in Blob Storage; a download is a file fetch. **Custom builds** run on demand in an agent session and are stored the same way.
- One session per exam rebuild (3 to 12 variants share the warm LaTeX and font cache that `$HOME` keeps); a custom build reuses the exam's session while it is warm.
- The `exports` records move to SQL; states `ready`, `outdated`, `building`, `failed` stay.
- **[verify]** the image (pandoc, TeX Live, fonts) fits the sandbox disk next to `$HOME`; at 1 vCPU / 2 GiB build times stay at 60 to 120 s.
- Trade-off: one identity, tracing and versioned releases, against native queue scaling and cron, which the dispatcher and a timer replace.

### 5.4 Dispatch and other changes

- **Dispatcher inside the existing Function app:** queue-triggered functions read `import-requests`, `export-requests` and `verify-requests` and start the agent run in background mode, storing the run id on the job row (retries and visibility timeouts of the queue stay). A timer function covers scheduled rebuilds if they are switched on again. With a user-assigned identity, the app needs **Monitoring Metrics Publisher** on Application Insights, or timers silently never fire.
- **Identity:** agent identities get roles on Storage, SQL and Foundry; the Foundry key and its Key Vault secret go away and local auth is switched off (allow minutes to hours for it to take effect, and test that an old key gets 401).
- **Observability:** Application Insights traces replace job logs that vanish with a replica.
- **Pacing:** a deployment enforces tokens per minute **and** requests per minute; parallel sessions share both. The pacer in `ai/llm.py` must count requests too, or rely on 429 retries with back-off.
- **Code:** a new `agents/` folder with image definitions and handlers; the pipeline modules run unchanged inside handlers.
- **Microsoft Agent Framework (owner's decision, 2026-11-16):** hosted agents are written with the Microsoft Agent Framework and its Foundry hosting package wherever possible (agent loop, tools, MCP client for the Learn server, sessions, tracing) instead of hand-made protocol handlers; the Phase 0 spike used the bare `azure-ai-agentserver-invocations` host only to prove access. Notes: the Python hosting package is still prerelease (pin exact versions); plain batch work such as the import pipeline stays ordinary functions called from a framework agent so the code stays testable without Azure. **Combined with LangGraph (owner's decision, same day):** where the Agent Framework cannot express a workflow (stateful multi-step graphs with checkpoints and loops, for example the verifier's search-judge-rewrite loop or a resumable import graph) the agent is a LangGraph graph hosted through `langchain-azure-ai[hosting]`, which Foundry supports next to the Agent Framework; both run in the same hosted-agent images and share the same pipeline functions. Choose per agent in its phase and record the choice in the phase notes. **Structured output (checked in the Learn docs 2026-11-16):** our model calls already force a strict JSON schema (`ai/llm.py`); in the Agent Framework the same is the `response_format` run option (a Pydantic model or a JSON-schema mapping), read from `response.value`; since the January 2026 releases `value` raises a `ValidationError` when the answer does not fit (`try_parse_value` returns `None` instead), so verdict handling must catch it. LangChain and LangGraph offer the same through structured-output models. **Working rule (owner, same day):** these frameworks are new and change quickly, so every agent task starts by reading the current Microsoft Learn and framework documentation (Learn MCP search, fetch and code samples); nothing is written from memory.

### 5.5 Risks

- No old path once the Container Apps jobs are removed: the cut-over is gated by the Phase 0 spike and a crash-recovery test (kill a run, see it resume).
- The 2 vCPU / 4 GiB maximum equals today's import job: no headroom for larger PDFs.
- Background results and traces live in Foundry: plan retention of personal data.

## 6. Part C: question check agent (Terra plus Microsoft Learn MCP)

### 6.1 What it does

For one question, with sources: is it still current (renamed or retired services, changed limits, removed objectives); is the given answer correct, or which given answer is best; and a better explanation that **overwrites** the old one; and, when the question has **no area**, the best-fitting area of its exam (6.8). Model: **Terra**. Tool: the **Microsoft Learn MCP server** (`https://learn.microsoft.com/api/mcp`, streamable HTTP, no authentication, free, generally available).

### 6.2 One verifier, two callers

- One module and one prompt in `ai/`, run inside the `verifier` agent; structured verdict out.
- **Batch job:** per exam or for a list of questions, on demand and on a cadence.
- **Every import (PDF, JSON, ZIP, bank packages):** a shared **area stage** runs for all candidates without an area (6.8). After building and matching, Microsoft candidates are checked and the verdict is **applied to the candidate** (answer, explanation) and listed on its card; the reviewer still decides whether to add it. This fills the gap where today's answer lookup only reads more PDF pages.

### 6.3 Using the Learn MCP server correctly

- It is **not a fixed API**: connect through an agent framework (MCP client), call `tools/list` at start and let the model choose among the returned tools (today `microsoft_docs_search`, `microsoft_docs_fetch`, `microsoft_code_sample_search`); never hard-code tool names or schemas; on a 400 or 404 refresh the list and retry.
- **Rate limits exist and are not published:** back off, keep a few calls per question, and record `inconclusive` rather than fail.
- Cap search results with `?maxTokenBudget=` on the endpoint URL; fetch returns the whole page.
- The knowledge behind it refreshes incrementally and fully once a day. Pages expose no version, so a verdict stores each source's URL, **fetch time and a hash of the fetched text**; a later run re-checks when the hash changes.
- In the Foundry agent runtime a non-streaming MCP tool call has a 100 s limit (noted for long-running MCP, preview).
- Citations are required; `inconclusive` changes nothing.

### 6.4 Coverage

The **Learn check** covers Microsoft exams only (59 of 132); other providers are `not_checked` for it. **Area suggestion is independent of this scope** and runs for every provider (6.8). Sources come from a settings table per provider (MCP URL, auth kind, allowed tools, instruction), so another MCP server can be added later without code changes.

### 6.5 Result and how changes reach the bank

Stored per check (SQL `question_check`, `explanation_history`, `answer_history`): verdict (`ok`, `outdated`, `answer_differs`, `ambiguous`, `inconclusive`, `not_checked`), proposed answer, new explanation, sources (URL, title, quote, fetch time, hash), confidence, model and prompt version, run id, timestamp.

- **Applied but not approved:** a cited explanation overwrites the old one; `answer_differs` with citations changes the answer; unjudgeable types stay `inconclusive`.
- **Status:** the question carries an agent-suggestion marker (`agent_state = suggested`, `last_changed_by = agent:verifier`, `agent_run_id`). Answer changes make it Unverified; **explanation-only rewrites keep Verified** (P2) but stay listed in the filter.
- **Area suggestion** (6.8) is stored and applied the same way: marker, history, filter, bulk verify or revert; it never overwrites an existing area.
- **`outdated` retires** the question, with the same marker and sources; reversible.
- **Maintainers' filter** "Agent suggestions" (all, answer changed, explanation only, area suggested, retired by agent, per run) with before and after and sources; bulk verify, bulk revert, bulk keep retired, bulk reactivate. API: `?agent=suggested` on the question list and one bulk endpoint.
- **Safety net:** history and revert per run; a run-level guard that stops a run whose answer-change rate is far above the golden-set baseline; a kill switch for writing.

### 6.6 Running it

- Hosted agent `verifier`, one session per exam, dispatched from `verify-requests`.
- Terra quota is per subscription, region and model and shared by every Terra deployment (and by all three stages, section 9.1). Give the verifier its own deployment and capacity, and schedule bulk runs off-peak.
- **Pilot gate:** run one or two Microsoft exams first; measure tokens and time per question, verdict accuracy on the golden set, and the share of retirements and answer changes; only then decide the bulk run.
- Prioritise (non-retired Microsoft exams, outlines that changed, questions with no or conflicting answers); cache by question-text hash plus source hashes. A full pass is a large token volume, which the pilot quantifies.
- Cadence: on import, on request, and periodically for exams still published.

### 6.7 Quality and risks

- Golden-set evaluation (section 9.5, run through Foundry evaluations): verdict accuracy, citation validity (each URL resolves and contains the quote), false `answer_differs` rate.
- The maintainers' filter is the review surface; a random sample per run is reported as well.
- Risks: a wrong verdict is visible until reviewed (mitigated by citations, the pilot gate, the guard, bulk revert); a wrong `outdated` hides a good question until reactivated; Learn content changes (handled by hashes).

### 6.8 Area suggestion (all exam types)

- **What:** when a question has **no area**, Terra proposes the best-fitting area from the **exam's own area list** (catalog areas). It applies to **every provider and exam type**.
- **Microsoft exams have the Learn MCP tool for it.** The same `verifier` agent session gets the Microsoft Learn MCP server (6.3), so it can read the official skills outline and product pages to place a question, in addition to the exam description in the package's `exam` block (10.2). For Microsoft questions without an area the area suggestion is **part of the verifier call** (one call gives verdict, explanation and area), so no extra call is needed for questions that are checked anyway.
- **Other providers** have no source in this design, so their areas come from a **classification call without tools**; if a provider later gets an entry in the source table (6.4), area mapping for it uses that source as well.
- **Input and output:** stem, answers, a short explanation, the area names with descriptions or weights where known, the exam description. Strict schema: `area` as an **enum of the exam's area ids** (an invalid area can never be returned), `confidence`, `reason`, optionally `second_best`.
- **The highest-confidence area wins:** what Terra suggests is applied, with its confidence and reason stored; there is no minimum threshold and no "unmapped" bucket. If the exam has no areas defined, the result is `no_areas_defined` and nothing is applied. Maintainers see the confidence and can sort by it to review the weakest mappings.
- **Never overrides an existing area.**
- **Where it runs:** (1) a **shared stage in the import pipeline for every import kind** (PDFs already sort into given areas in `imports/pdf/areas.py`; JSON, ZIP and bank packages without a topic now get the same stage before matching and commit); (2) a **batch job over existing questions without an area**, which replaces the manual `no_area` problem queue and the hand-written area fixes (dropped with the edits file, 10.2).
- **How it shows:** on an import candidate as an issue chip "Area suggested: X (confidence)", already applied; on an existing question as an agent suggestion with the filter option "area suggested", included in bulk verify and bulk revert; `area_history` stores previous area, new area, confidence, reason and run id.
- **Cost:** classification-only calls are batched 20 to 40 questions per call (as `pdf/areas.py` does); Microsoft questions use the verifier call. **[verify]** accuracy of batched against single-question calls on the golden set.
- **Quality:** golden set with the expected area per exam; metrics are accuracy and confidence calibration.

## 7. Access: simple and identity-based

No VNet, private endpoints or perimeter. Security rests on identity.

- **Managed identities everywhere:** Function, Container Apps, MCP app; agent identities for hosted agents; least-privilege roles (Storage data roles, SQL database users with only the roles they need, Foundry user roles).
- **SQL:** Entra-only authentication on the server (no SQL login can connect); TLS enforced. The firewall uses **"allow Azure services"**, which admits connections from all of Azure **including other customers' subscriptions**; this is accepted only because no one can log in without an Entra identity that has a database user. Microsoft recommends private endpoints or service endpoints instead; they need a VNet, which is out of scope for now.
- **Storage:** shared keys off (already). Its firewall cannot admit Functions or Container Apps by resource rule (resource-instance rules and trusted-service exceptions cover listed services such as Foundry, Container Registry and AI Search), so the account stays reachable and is protected by Entra RBAC alone. Enable blob soft delete, container soft delete and versioning (Microsoft's recommended protection).
- **Foundry:** local (key) authentication off once every caller uses identities; Entra access uses the custom subdomain we already have.
- **Key Vault:** only for what cannot be an identity (the sign-in client secret, until a federated credential replaces it).
- **Limits of this design, stated plainly:** services keep public endpoints. The **API Function must stay publicly reachable** as long as the Static Web App fronts it, because a linked backend cannot be network-isolated; the Function only accepts requests from its Static Web App, which is the existing protection.

## 8. Fast delivery of pictures and PDFs

1. **Make the API path fast:** always-ready instance, `Cache-Control` (already set), `ETag`/`Last-Modified` for revalidation, streaming. No security change.
2. **Direct, time-limited links** if Phase 0 shows file delivery dominates: user delegation SAS signed with Entra (the API identity needs the key-generation permission; a key lives at most 7 days), bucketed by hour so URLs stay cacheable; the browser fetches from Blob without waking the Function. Works because the storage account is reachable (section 7).

## 9. Part D: environments and CI/CD on Azure DevOps

### 9.1 Three stages in resource groups

| Stage | Purpose | Data | Deploys |
|---|---|---|---|
| dev | Deploy on the fly, break things | A few exams, one picture-heavy | Any branch, on demand |
| test | Automatic tests and **model evaluation of picture extraction** | Fixture bank and golden set | Every merge to `main`, and nightly |
| prod | The real thing | Full bank | What passed in test, after approval |

`rg-certprepper-dev`, `-test`, `-prod` in one subscription, stage suffix on every resource. Consequences: **model quota is per subscription, region, model and deployment type**, so the stages share Terra (1000K tokens a minute) and Luna (250K) and each deployment also gets a proportional requests-per-minute limit; give prod the largest share and let dev use the fake model or a very small share. Roles at resource-group scope; budgets per resource group; dev and test smaller (`scheduled_jobs = false`). **Update 2026-11-16: the store is Table Storage, there is no SQL anywhere in this section's design.**

### 9.2 Azure DevOps setup

- **Service connections:** Azure Resource Manager with **workload identity federation backed by a user-assigned managed identity per stage** (generally available); never "grant access to all pipelines"; roles at the stage's resource group. Terraform creates role assignments, so the identity needs a role that can do that at that scope; the sign-in redirect script in `entra.tf` needs permission on the app registration or becomes an explicit step **[verify]**.
- **Approvals and checks on the prod service connection** (not on the environment, where pipeline code could bypass them); a required template; branch policies on `main`.
- **Terraform remote state:** a storage account outside the workload, one key per stage, Entra access with **`use_azuread_auth = true`** (without it the backend may ask for a storage key, and shared keys are off), the pipeline identity given Blob data access to it; locking is automatic; `plan` published and the same plan applied after approval; scheduled drift check.
- **Agents: Managed DevOps Pools** (P4; a VM scale set is the fallback). Both count as self-hosted: one self-hosted parallel job is free, more are bought, **no time limit**. Managed DevOps Pools run on Microsoft-managed machines and scale in steps of one. Docker on the agent is needed for service containers (Azurite); agents in Container Apps jobs cannot run Docker, so they would only suit deployment steps. Microsoft-hosted agents would cap a job at 60 minutes on the free tier (360 when paid).

### 9.3 Pipelines

- **Early small pipeline (P1):** pull-request checks (format, lint, tests by area against service containers, frontend and exporter tests, README check, `terraform fmt` and `validate`) and automatic deploy to dev and test.
- **Build once:** images and the API zip built in parallel, tagged with the commit, promoted unchanged.
- **Deploy graph:** (1) core resources (resource group, registry); (2) **in parallel** image builds and the long infrastructure apply; (3) **in parallel** API deploy, frontend upload, agent versions (import and verify; no migrations any more); (4) smoke test, then (dev and test) data load and picture translation sharded over exams.
- **Static Web Apps lesson:** a linked `/api` answers only after an app is deployed, so the pipeline deploys the frontend before checking API health on a new site.
- Terraform split into layers (foundation, platform, apps); Foundry's one-change-at-a-time rule inside its layer.
- **Rollback:** previous artifact and pinned agent versions (agent versions are immutable, a new version is a new deploy); data restore from the backup job and blob versioning, since Table Storage has no point-in-time restore.

### 9.4 Test stage content

Unit tests; integration tests against the deployed test stage (real Storage, a small PDF and ZIP import with real models, one export through the agent, the question check on a small set, permissions per role); smoke tests after every deployment; the `uicheck` browser scripts headless.

### 9.5 Model evaluation

Golden set **in the repository** under `evaluation/golden/`, owned through `CODEOWNERS`, kept small (a few hundred pictures, a handful of PDFs, a few dozen verifier cases); derived from exam material, so the repository stays private; a README documents the format.

- **Foundry evaluation as the engine (researched 2026-11-16, Learn docs):** Foundry evaluations score models and agents from the portal, the `azure-ai-projects` SDK (cloud evaluation), `azd`, or CI/CD (GitHub Actions, Azure DevOps). Use it like this: the golden set stays in the repository and is uploaded as a **versioned Foundry dataset** (JSONL) for each run; **built-in evaluators** where they fit (task adherence and completion for agents, groundedness for answers that cite Learn pages, similarity) and **custom or rubric evaluators** (LLM judge with our own criteria and a pass threshold) for what is ours: verdict accuracy, area accuracy, completeness-check false positives, picture-to-text quality; **continuous evaluation** can sample production traffic of the hosted agents (monitor settings, up to 1,000 requests an hour) once agents run; **human evaluation** can collect the maintainers' accept or reject judgments of agent suggestions as labelled data; an evaluation run can be started by the pipeline later and is a manual command before that. The Agent Framework also ships a `FoundryEvals` helper. Judge runs cost model tokens and need evaluation permissions on the project (see the Learn page on evaluation permissions) and a supported region (check Sweden Central, West Europe).
- Picture metrics: convertible-or-keep accuracy; table cell accuracy and exact match; text and code similarity; calibration of confidence 0.9 and above.
- Gate against a stored baseline; a model or prompt change fails until the baseline is consciously updated.
- Runs on merges touching prompts, models or pipeline code, and nightly; long runs start as an agent or container job that the pipeline polls.

### 9.7 State of the preparation (2026-11-16)

Phase 9 has not been started on Azure DevOps (this repository is not hosted there). `deploy/pipelines/` holds an untested pull-request check pipeline and a README with what a pipeline needs and the workarounds it must keep (the stray `AzureWebJobsStorage` setting, `-refresh=false` as the fallback for Static Web App read errors, one Foundry change at a time, role propagation, agents needing Foundry Project Manager). Open for the later step: organization and project, service connection with workload identity, remote Terraform state, agent pool, approvals, the stage layout, and the evaluation gate with its golden set.

### 9.6 Escape hatch

`deploy.sh` stays as the manual path and calls the same scripts as the pipeline.

## 10. Part E: one upload path and the auto-approve flag

### 10.1 Goal

Today there are two ways in. The **bank import** (`import_exams`, `imports/bank.py`) reads the legacy folder layout, copies pictures, upserts by number and applies the checked-in edits and exam info; it runs at start, from `deploy.sh data` and in the importer job. The **bulk upload** (jobs, formats, matching, commit) reads JSON, ZIP or PDF, validates with the editor's rules, reads pictures as text, matches duplicates, lets a person review, and commits. Two paths mean two sets of rules for validation, panels, ids, pictures and areas.

Decision: **the bank load is a bulk upload.** Every exam's files are an upload package in the public format v2 and go through the same job pipeline (read, validate, pictures read as text, area stage, matching, decision, commit). The separate bank code is removed once the conversion is done.

### 10.2 Local layout

- `exam_questions/<provider>/<exam>/` stays as the place, but each folder becomes **exactly one upload package**: `exam.json` in format v2 (panels inline as v2 `case_studies`, a short `exam` block with provider, code, title and, where known, level, official URL and description) plus `images/` referenced by relative links. A folder zipped as it is can be uploaded by hand in the app.
- A **one-time conversion** turns today's files (`<exam>.json`, `scenarios/`, `case_studies/`, `images/`) into packages: the legacy reader already exists (`formats/json_format`), so the conversion reads through it, writes v2 with the public-format converter and copies the pictures; verified by the same round-trip counts as before (all questions, same pictures).
- The checked-in **question edits** (`question_edits.json`, 325 fixes) and **exam info** (`exam_info.json`) are **folded into the packages** (decided): the files become the single source of truth, and `question_edits.json`, `exam_info.json` and the post-import step `apply_data_files` are removed. Area entries of the edits file are dropped because the area stage (6.8) now maps them.
- The legacy reader is **dropped after the conversion** (nothing else uses the old layout); keep it only if old files must still be accepted.

### 10.3 Commands and jobs

- `manage.py upload_packages <folder or zip> [--provider P] [--exam E] [--auto-approve] [--no-match]` creates one import job per package under a **system identity**, puts it on the same `import-requests` queue the app uses, and reports progress. Local start, `deploy.sh data` and the importer job call it instead of `import_exams`.
- Loading many exams is many jobs, started in parallel per exam (as this month's sharded runs); with hosted agents (Phase 5) they run as agent sessions like any import.

### 10.4 The auto-approve toggle

- **Purpose:** trusted bulk loads such as the **initial test-bank load**. Non-admins never see it, and with the toggle off every upload, PDFs included, goes through review.
- **Who:** **admins only.** The upload screen's details step shows the toggle ("Approve every question automatically") **only to admins**, with a confirmation dialog stating what it does; the API accepts the field `auto_approve` only from admins; the system identity (CLI or service token) can set it for the first load. Each use is written to the activity log with the job id. Default is off; an admin may use it on any upload kind, including a PDF.
- **Effect:** when processing ends, every candidate gets the decision `accept` (candidates with issues and possible duplicates included; the issues stay recorded) and the commit is queued automatically, with no review step. A candidate that fails validation is rejected individually and listed in the job summary; the job fails only if a file cannot be read.
- **Status of the committed questions:** Verified, with `verified_by = system:auto-approve` and the job id (today's bank load also produces Verified questions). Decided by the owner on 2026-11-16: Verified, attributed to the admin who used the toggle (one identifier, no separate system label).
- `--no-match` (CLI) and a checkbox next to the toggle skip duplicate detection against existing questions and within the file, a large saving on an empty store; embeddings are still created in batches after the commit.
- Per-person import caps do not apply to the system identity.

### 10.5 Re-runs: delete and reload (alpha rule)

Today's import upserts by number and protects verified and retired questions. For package loads the plan **drops those rules while the app is alpha**: commit mode `replace` **deletes every question of the exam and loads the package fresh**, whoever created them and whatever their status. Nothing is merged. User uploads use mode `add`.

- An exam whose package hash is unchanged may be skipped to save time (optional).
- This is an explicit alpha rule: **before real users exist**, replace it by the protective rules of today (identity `(exam, source_number)`, verified, retired and deleted questions untouched) or stop reloading banks.

### 10.6 What this gives

- Pictures are read as text **at load time** (the existing check for JSON and ZIP uploads), so `convert_images` is no longer a required separate step for new loads; it stays for re-runs and revert.
- The area stage (6.8) and later the question check apply to bank loads like any other upload.
- One validation, panel, id, picture and commit path; one test suite for it; the same code in dev, test and prod and in the CI evaluation.

### 10.7 Risks

- The job path does more per question (validation, model calls for pictures, optional matching), so the first load of about 30,000 questions must run as many parallel jobs; the time is **measured in Phase 1b**.
- The package load must give the same questions, pictures and counts as today's bank import; prove it on a fixture bank before switching, running old and new path side by side once.
- The toggle is powerful; keep it admin-only, confirmed and logged as above.
- Temporary candidate rows for 30,000 questions: purge the jobs and items of system loads after the commit (retention setting).

## 11. Phases

| Phase | Content | Exit criteria |
|---|---|---|
| 0 Measure and spike | **Done 2026-11-16 except the speed baseline** (measured after the bank is reloaded in Phase 1b); results in section 14: `mssql-python` and `mssql-django`, `JSONField`, full-text, Flex runtime, hosted agent reaching SQL and Blob all confirmed; SQL must be created in Germany West Central or Sweden Central (West Europe is refused) | Go for SQL, go for hosted agents; baseline pending |
| 1 Foundations | **Done 2026-11-16 (reduced):** Django 5.2 and DRF 3.16 (778 tests green); the warm API is a switch `function_always_ready`, default 0 (about $20 a month at 2 GB per instance, to be checked on the pricing page; switch on if Phase 0 shows the cold start matters). Dev and test resource groups and the small pipeline are deferred with the CI/CD work | Suite green on 5.2 |
| 1b Uniform upload path | **Done 2026-11-16, tested locally on the Table store with the real Terra (alh Foundry) on `az-104` only; the other 131 exams are imported once into alh after the SQL switch (owner's decision).** Built: `upload_packages` (admin, queued or inline, skips existing exams, `--replace`, `--no-match`), `mode=replace` and the admin-only `auto_approve` (committed Verified by the admin), the shared area stage, the Terra completeness gate (very tolerant; discards only severe defects, restorable under the review filter `incomplete`), the case-study rescue stage (offers the file's and the exam's case studies and scenarios to a discarded question, re-checks, then restores), HTML case studies and `description`/`retired` in the v2 package, the admin checkboxes in the upload screen, picture progress on the job. The bank is converted to packages (132 exams, 30,322 questions after one edit-delete; 379 source questions fail validation: 222 empty text, 135 no area, 22 other) and the old bank import, edits and exam-info files are removed. Measured on `az-104` (540 questions, 420 pictures, one worker, about 25 minutes): 522 loaded and 18 discarded in the first run; a second run with `--replace` loaded 526 and discarded 14, three of them rescued by a matching scenario (84, 294, 295); the gate's verdict varies a little between runs (about 3 % of questions) | The bank loads through the upload path; a rerun with `replace` gives the same exam again |
| 2 SQL | **Done 2026-11-16 (hybrid).** `STORE_BACKEND=sql` puts providers, exams and areas, users and their maintained exams, panels, questions (typed columns, `payload` and `flags` as JSON text, `version` integer for compare-and-swap), flags, attempts and export records in SQL Server through the Django ORM (models in `store/models.py`, migrations 0001 to 0003, implementations in `store/sql/`, the Table versions moved to `store/table/` behind thin public modules). By the owner's decision the rest stays on the storage account: `progress`, import jobs and items, MCP secrets, embeddings, blobs, queues. Typed filters replaced every OData string outside the store. Local SQL Server 2022 with full-text in compose (`--profile sql`). Suite: 780 tests green on the Table store (parallel, about 2 minutes) and on SQL (serial, about 5.7 minutes; 12 tests that read Table Storage directly are skipped, the backup command stays Table-only until the cut-over). Parity: the `az-104` package loaded without a model into both stores gives the same 564 rows (exam, questions, panels with status, area and panel kind; only the random upload names of pictures differ); the load takes 20 s on Table and 32 s on SQL. Full-text search for `?q=` (4g) is not done | Suite green on both stores |
| 3 SQL cut-over (order changed 2026-11-16: infrastructure and schema first; the bank is loaded only after the import agent of Phase 5 exists, from the owner's machine, not baked into an image) | New database, migrate, **load the packages through the uniform upload with auto-approve** (edits, info, pictures and areas included), embeddings; remove Table code | Counts equal the bank files; suite and smoke tests green on SQL **5d done 2026-11-16 on alh:** SQL server and the free-offer database (`GP_S_Gen5`, 1 vCore maximum, 0.5 minimum, `AutoPause` at the limit) in Sweden Central, users and migrations created by the importer job, API and frontend deployed, `/api/health/` 200. The bank is not loaded yet (waits for the import agent). |
| 4 Identity hardening | Foundry keys off and key removed; roles reviewed; blob soft delete and versioning | Everything runs on identities for a week **Applied on `alh` 2026-11-16:** the Foundry account has local keys off and the key secret is gone from Key Vault; the Function, the importer and extractor jobs and the agents call the models with their identity (Cognitive Services OpenAI User); blob versioning, 14-day soft delete and a 30-day old-version rule are on; the API's blob role dropped from Owner to Contributor. Not yet watched for a week. |
| 5 Agents, batch | Import and picture translation as hosted agents; dispatcher in the Function app; Container Apps import job removed | Crash recovery tested; imports and pictures run through agents **Queues (owner, 2026-11-16):** one queue per kind of work (`import-jobs`, `import-commit`, `import-embed`), each with its own trigger and concurrency cap, so embeddings never wait behind imports and the other way round; a batch load is already one job per exam, and a large exam later splits into chunk messages; built after the agent is proven on az-104 and before the full bank load. 7b to 7d built 2026-11-16: `agents/import_agent`, `deploy/agent.Dockerfile`, dispatcher in `function_app.py`, `import_runner` switch. **Import agent proven on alh 2026-11-16 (7b to 7e):** `certprepper-import` (container image, Responses protocol, background mode) runs the pipeline; `upload_packages --exam az-104 --auto-approve --no-match` from the owner's machine loaded 521 of 540 questions (all Verified, 19 discarded as incomplete) in about 14 minutes: queue message, Function dispatcher, agent; picture reading about 10 minutes, commit about 3. The extractor job is removed (`import_runner = agent` in the local tfvars). Fixes found on the way: Foundry reserves `FOUNDRY_*` and `AGENT_*` variables (the agent gets `MODEL_*`), the agent client id comes from the Foundry response, and a Function queue trigger needs the extension bundle in `host.json`. Not yet measured: model cost of the run and a sandbox kill during a job. Next: the queue split, `--max-parallel 3` for the full load (5e), Application Insights connection (committed, applied with the next agent version). **Crash test 2026-11-16:** a graceful session stop lets the running turn finish (the job completed); deleting the session (a hard kill) stops the work at once and nothing resumes by itself (the verifier stopped at 28 of 60 verdicts and the response stays `in_progress` for good), so recovery is by repeating the request: the import steps are idempotent (an interrupted job shows as stalled and can be retried) and `verify_questions` queues only the questions without a current check. **Bank loaded on `alh` 2026-11-16 through the import agent** (`upload_packages --auto-approve --no-match --max-parallel 3` from the owner's machine, queue split into jobs, commits and embeds): 131 exams in about 2 hours 20 minutes, 3 exams at a time, then dp-700. Final state 132 exams and 30,095 of 30,322 questions (99.25 %), no duplicates. The 227 missing: 208 still flagged by the completeness gate and 22 that fail format validation (template placeholders, empty choices or options; listed in `exam_questions/_still_missing_after_load.json`). Problems found and fixed on the way: prose-template dropdowns had no separate question text and the validator rejected 222 of them (now accepted; recovered with the new import option **add only new questions**, UI checkbox and `upload_packages --only-new`); the completeness gate could not see pictures and discarded about half of its discards wrongly (pictures are now marked `[PICTURE]` for it; 184 questions restored from the jobs' items); bank loads no longer count as submissions (`loaded_by`), which also made the admin stats scans fast. The extractor job, image and identity are removed; the import list was emptied after review. Speed on the full Table store (measured from the owner's machine): exam list 147 ms, one exam's question list 185 ms, 20 questions 103 ms, admin stats scans 0.5 s. **Incremental load of a second bank (owner's `new_question_bank_read_readme`, 137 exams, 30,723 questions, containing the old ones) on 2026-11-16:** 5 new exams loaded as ordinary adds with descriptions and levels written into their packages (ab-210, nca-genm, ncp-ousd, professional-agentic-architect, certified-context-engineer-associate; 308 of 310 questions) and 27 changed exams with "add only new" (about 300 genuinely new questions; the rest skipped as duplicates, e.g. aif-c01 62 added of 555 candidates). Result: 137 exams, 30,520 questions (99.3 % of the new bank), no failed job. One job (dop-c02) re-added its whole exam because the embedding call failed and the job carried on; that was removed and the job rerun, and an only-new job now stops when the duplicate check cannot run. Three exact copies slipped under the similarity threshold and were removed (README gotcha). The import list was emptied again. **Double-brace fix 2026-11-16:** unknown `{{...}}` in a template is now literal text (GitHub Actions, Azure CLI, ARM code); the import agent was redeployed and the five affected exams reloaded with only-new: 10 more questions (ai-200 1, ai-300 1, az-204 4, gh-600 4), 30,530 in total. **Review of the remaining 230 (2026-11-17):** every missing question was compared with its package: 122 were import errors, 103 are exporter problems (listed with source links in `exam_questions/_exporter_problems.md`, left for the exporter's author) and 5 are real source defects. Import errors fixed: the completeness check saw only 3,000 characters of a question, `{{` nested in `${{ }}` mis-parsed, and questions of one pasted case study counted as duplicates of each other (within the file and against the exam; tails of long stems are now compared). Reloads with only-new added about 105 questions; what remains missing are the exporter and source cases plus a few the gate still flags. |
| 6 Question check | Verifier with Learn MCP; inside the PDF import; **area suggestion moves into the verifier call with the Learn tool for Microsoft exams (6.8)**; marker, filter, bulk actions, history; **pilot on one or two exams, then decide the bulk run** | Golden-set bar met; pilot numbers reviewed **Pilot built and run 2026-11-16 (read-only):** hosted agent `certprepper-verify` (Terra `pdf` through the Responses API, Azure refuses tools on this reasoning model through Chat Completions; Microsoft Learn MCP with `microsoft_docs_search` and `microsoft_docs_fetch`; structured `Verdict`), queue `verify-requests`, `manage.py verify_questions` and `verify_report`, verdicts in the `qchecks` table with cited sources, failed checks stay pending. Pilot on 110 az-104 questions (8.7 s each, 3 at a time): 63 ok, 31 inconclusive (12 with an exhibit picture the model cannot see), 13 ambiguous, 2 outdated (both genuine: Basic Load Balancer and Basic public IPs retired 2025-09-30), 1 answer_differs (debatable); sources real and quotes fitting; no clear wrong answer found. **Decision (owner, 2026-11-16): it stays on demand, started by admins in the UI (single question and whole exam, built; maintainers read the results); no automatic triggers and no bulk run.** Pictures now go to the model with the text (a re-check of an exhibit question went from inconclusive to a real verdict). Time for all 15,895 Microsoft questions is about 13 hours at 3 at once and about 2 hours at the import's 18 at once, limited by the Terra quota, not measured in tokens. Earlier reading: pictures as model input, a check button per question and per exam in the admin UI, then narrow automatic triggers (new import, edited question). Since 2026-11-17 an on-demand check can apply the verifier's corrections: the question becomes unverified, keeps its previous version, and an admin compares old and new side by side in the Questions tab (the Verifier preset is the filter). The golden set, token cost and the bulk run wait for the owner's decision after a larger pilot. |
| 7 PDF export agent | Pre-built and custom builds on the agent; Container Apps export job removed; the multi-dropdown export layout (12.5) is already fixed | Image fits the sandbox; PDFs served from Blob; multi-dropdown questions show every correct choice **Dropped by decision (owner, 2026-11-16):** the export is deterministic LaTeX with no model, so it stays a Container Apps job; only work with model decisions becomes an agent. |
| 8 Clean-up | Remove leftover old jobs and settings; update READMEs and deploy guide | README checker and layer tests green **Done 2026-11-16:** the extractor, SQL and bank-in-image leftovers are gone from code, Terraform and deploy scripts; the last stale README lines (import worker, banks in the importer image, old bank importer) were corrected. The maintenance importer job stays for manage commands and backups. |
| 9 Full CI/CD (last) | Prod approvals, evaluation gate, full parallel graph, drift checks, rollback rehearsal | A merge flows dev to test to prod with the gate; rollback rehearsed once **Prepared 2026-11-16 (not started, by decision): `deploy/pipelines/` with an untested pull-request pipeline and the list of what is missing (section 9.7); no SQL in the design any more.** |

**Status 2026-11-17 (alh):** the Table store stays (SQL was built, benchmarked and dropped). The bank is loaded through the import agent: 137 exams, 30,547 questions, one set per provider, review queue clean. The verifier agent is deployed; a verifier change makes a question unverified and an admin compares old and new side by side in the Questions tab. Backups are one Parquet archive `certprepper-<stamp>.zip` per backup in the `backups` container (admin Backups tab with Back up now, list, download and delete; weekly job on Saturdays 03:00 UTC; lifecycle Cool 30 days, Archive 90, delete 365; `BANK` picks what a redeploy restores). Proven on alh: a pre-change snapshot read back completely, Back up now ran queue to event-triggered job to archive in about three minutes (archive about 616 MB), and an archive deleted directly in storage leaves the app working. Admin promotion can follow object ids (`entra_admin_oids`, set on alh); per-user daily quotas, MCP registration limits and a report-only CSP are live. The Phase 4 week of watching runs until 2026-11-23; the CSP stays report-only until its reports are read. After the deploy of the stored search column, `manage.py index_search` backfills existing questions.

Interactive agents are no longer a phase (P3). Each phase updates the READMEs of the folders it touches and can stop without losing earlier gains.

## 12. Other suggestions

1. Blob soft delete and versioning plus resource locks on the data accounts (now in Phase 4).
2. `ETag` and `Cache-Control` on list endpoints after SQL.
3. Guardrails (content safety) on the assistant and voice model calls.
4. Start the golden set early, by hand, before the pipelines exist.
5. **Done 2026-11-16: dropdown options in the LaTeX export are always boxes.** The answers were all printed; the defect was the layout (a question with several dropdown fields showed short options as boxes and long ones as bullets). All options are now boxes, in one style per question (a row of tags when every option is short, stacked full-width boxes otherwise). Test: `test_dropdown_options_are_always_boxes_even_when_long`, plus one for every field's correct choice.
6. **Done 2026-11-16 (percent now rounded down in the frontend and in the attempt API, boundary tests added).** Bug, independent of the phases: in the exam simulation a score shown as 70 % can be "Not passed".** Cause found: `percentOf` in `frontend/src/domain/exam/examMode.js` rounds to a whole percent (`Math.round`) for display, while the pass check compares the exact points (`points * 100 >= pass_percent * max`, also in `exams/practice/exam_mode.py`), so 69.5 to 69.99 % shows as 70 % and fails; the attempt history shows the same rounded value. Fix: show the percentage rounded **down** (floor) or with one decimal, so the displayed number never reaches the pass mark unless the exam passes; keep the check on exact points. Tests: the boundary cases 69.9 % (shows 69 % or 69.9 %, fails), exactly 70 % (passes) and a multiple-choice score with deductions, in the frontend, plus the attempt history value.

## 13. Open points

Settled by the owner on 2026-11-16: the auto-approve toggle is admin-only and meant for trusted bulk loads; question edits and exam info are folded into the packages; package loads delete and reload everything (alpha); the area with the highest confidence wins; Microsoft exams get the Learn MCP tool for area mapping.

1. The speed target numbers (section 3).
2. Internal question format at the re-import (section 4.2).
3. Delivery of pictures and PDFs: API only, or also direct links (after Phase 0).
4. Decided 2026-11-16: questions committed with auto-approve are Verified, attributed to the admin (10.4).
5. Decided 2026-11-16: the toggle can be used by an admin on any upload kind, PDFs included; off by default.

## 14. Things only a test settles

Measured on 2026-11-16 in a throw-away resource group (deleted afterwards), subscription `alh`:

| Item | Result |
|---|---|
| `mssql-python` 1.17 with `mssql-django` 2.0 on Django 5.2 | **Works.** Migrations, `JSONField` (round trip, `payload__type` and `payload__tags__0` filters), `bulk_create` of 30,000 rows (2.2 s on a local container, 23 s against Azure SQL from a laptop), `raw()` models and an optimistic `update(version=...)` all pass. Needs a trusted certificate locally (`TrustServerCertificate=yes`). |
| Native libraries | The wheel brings the ODBC driver but a slim Debian image also needs `libltdl7`, `libkrb5-3`, `libgssapi-krb5-2` (and `unixodbc` for `mssql-django`, which still imports pyodbc). The Flex Consumption runtime needed nothing extra. |
| Full-text search | **Works** on SQL Server 2022 (the stock container lacks the feature, so a custom image installs `mssql-server-fts`) and on Azure SQL: `CONTAINS` with phrases, `AND` and prefix terms, `FREETEXT`, `FREETEXTTABLE` ranking, through raw SQL. Index population needs a few seconds after bulk loads. |
| Entra authentication | `Authentication=ActiveDirectoryDefault` (developer) and `ActiveDirectoryMSI` (Function) work through `mssql-python`; Entra-only server with "allow Azure services". |
| Flex Consumption (West Europe) with a managed identity | **Works** with a zip build and no custom image: first request after idle about 1.5 s total (connect 0.95 s), warm 0.3 s; a 20-row list query takes 11 ms, a count over 30,000 rows 20 to 110 ms. |
| Region | **West Europe and North Europe refuse new SQL servers on this subscription**; Germany West Central and Sweden Central accept them. Resource groups can hold resources of several regions, so the database can sit in Germany West Central while the rest stays in West Europe: measured cross-region cost is small (11 ms for a page of questions). Terra, Luna and the embedding model are also offered in Sweden Central (quota not checked). |
| Hosted agent (West Europe, project `certprepper`) | **Works.** Container image from the registry, REST `POST /agents`, version `active` in under a minute, Invocations protocol, one dedicated agent identity per agent. The identity read a SQL table (database user created `FROM EXTERNAL PROVIDER`) and a blob (*Storage Blob Data Reader*). First call 15.7 s, later calls about 3 s; each call without a session header gets a new session. |
| Hosted agent prerequisites found | The deploying person needs *Foundry Project Manager* on the project (took about 5 minutes to take effect). The first version failed with `ImageError`: the project's managed identity needs **AcrPull** on the registry, *Container Registry Repository Reader* alone was not enough. Blob roles took one to two minutes to apply. |
| `mssql-django` on Flex (cut-over probe, 2026-11-16) | **Works.** Django 5.2.19 with `mssql-django`, `mssql-python` and `pyodbc` installs from a zip with a remote build on Flex Consumption (Python 3.11) and connects with the system-assigned managed identity (`Authentication=ActiveDirectoryMSI`, 0.57 s) to Azure SQL in Sweden Central after the database user exists; before that the login fails cleanly. `libodbc` is not a problem there. |
| Not tested | Crash recovery of a killed run, sandbox disk against the PDF image, Learn MCP behaviour under load, auto-pause resume time, pipeline identity rights (CI/CD is deferred). The speed baseline of today's API is measured after the bank is loaded again (step 3). |

## 15. Sources (Microsoft Learn, read 2026-11-14)

- Hosted agents (concepts, limits, regions, deployment, resilience): learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents; .../concepts/limits-quotas-regions; .../concepts/long-running-agent-resilience; general availability: learn.microsoft.com/agent-framework/hosting/foundry-hosted-agent
- Microsoft Learn MCP server: learn.microsoft.com/training/support/mcp; .../mcp-developer-reference; .../mcp-best-practices; .../mcp-faq; .../mcp-release-notes; Foundry MCP tool limits: learn.microsoft.com/azure/foundry/agents/how-to/tools/model-context-protocol
- Static Web Apps APIs (HTTP only, 45 s, no network-isolated backends, app must be deployed first): learn.microsoft.com/azure/static-web-apps/apis-overview; plans: .../plans
- Azure SQL: firewall and "allow Azure services": learn.microsoft.com/azure/azure-sql/database/firewall-configure; Entra-only authentication: .../authentication-azure-ad-only-authentication; serverless auto-pause: .../serverless-tier-auto-pause-resume; automated backups: .../automated-backups-overview; full-text search: learn.microsoft.com/sql/relational-databases/search/full-text-search
- `mssql-django` and `mssql-python`: learn.microsoft.com/sql/connect/python/mssql-django/python-sql-driver-mssql-django; .../limitations; .../microsoft-entra-authentication; learn.microsoft.com/sql/connect/python/mssql-python/installation; .../connection-strings
- Flex Consumption (always ready, VNet): learn.microsoft.com/azure/azure-functions/flex-consumption-plan; timer trigger: .../functions-bindings-timer
- Storage: limits: learn.microsoft.com/azure/storage/tables/scalability-targets; firewall and resource-instance rules: learn.microsoft.com/azure/storage/common/storage-network-security; trusted services: .../storage-network-security-trusted-azure-services; user delegation SAS: learn.microsoft.com/rest/api/storageservices/create-user-delegation-sas; data protection: learn.microsoft.com/azure/storage/blobs/data-protection-overview
- Foundry quota and local auth: learn.microsoft.com/azure/foundry/openai/how-to/quota; learn.microsoft.com/azure/ai-services/disable-local-auth
- Azure DevOps: parallel jobs: learn.microsoft.com/azure/devops/pipelines/licensing/concurrent-jobs; Microsoft-hosted agents: .../agents/hosted; Managed DevOps Pools pricing: learn.microsoft.com/azure/devops/managed-devops-pools/pricing; workload identity with managed identity: learn.microsoft.com/azure/devops/pipelines/release/configure-workload-identity; approvals on service connections: learn.microsoft.com/azure/cloud-adoption-framework/ready/considerations/security-considerations-overview; Container Apps agents without Docker: learn.microsoft.com/azure/container-apps/tutorial-ci-cd-runners-jobs
- Terraform state in Azure Storage: learn.microsoft.com/azure/developer/terraform/store-state-in-azure-storage; `use_azuread_auth`: learn.microsoft.com/azure/foundry/agents/how-to/set-up-ci-cd-cli

Not documented in what was read, therefore from our own measurements or estimates: about 220 picture calls a minute with six jobs, the picture run in about 25 minutes, an infrastructure apply of 15 to 25 minutes, and the verifier's token volume.
