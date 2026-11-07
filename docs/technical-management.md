# CertPrepper: technical management document

How the system works today, part by part, with diagrams. It is written for the people who run and change the system. The rules for working on the code and the file-by-file map are in `CLAUDE.md`; how to start it is in `README.md`; the design history of the importer is in `docs/bulk-upload.md`; the public question format is in `docs/question-schema.md`; analytics events and queries are in `docs/analytics.md`.

Diagrams are [Mermaid](https://mermaid.js.org/) and render on GitHub and in most Markdown viewers.

## Contents

1. [What the system is](#1-what-the-system-is)
2. [Where it runs: Azure](#2-where-it-runs-azure)
3. [Where it runs: your machine](#3-where-it-runs-your-machine)
4. [A request, and who is asking](#4-a-request-and-who-is-asking)
5. [Roles and permissions](#5-roles-and-permissions)
6. [Data and storage](#6-data-and-storage)
7. [Questions: shape and life cycle](#7-questions-shape-and-life-cycle)
8. [Getting content in: banks and data files](#8-getting-content-in-banks-and-data-files)
9. [Bulk import](#9-bulk-import)
10. [Duplicate detection while writing](#10-duplicate-detection-while-writing)
11. [PDF exports](#11-pdf-exports)
12. [Practice, exam mode and progress](#12-practice-exam-mode-and-progress)
13. [Exam maintenance and administration](#13-exam-maintenance-and-administration)
14. [The frontend](#14-the-frontend)
15. [Configuration](#15-configuration)
16. [Observability and cost](#16-observability-and-cost)
17. [Tests](#17-tests)
18. [Operating it](#18-operating-it) (including backups and a clean redeploy)
19. [Glossary](#19-glossary)

---

## 1. What the system is

CertPrepper lets people practise certification exams (provider → exam → questions), take timed exams, flag wrong questions, add and verify questions, build PDFs, and import question banks and PDF "dumps" in bulk. There is no relational database: data lives in Azure Table Storage, files in Blob Storage.

```mermaid
flowchart TB
    subgraph People
        L["learner"]
        M["maintainer<br/>(assigned exams)"]
        A["admin"]
    end
    subgraph Browser
        SPA["React app (Vite build)"]
    end
    subgraph Azure
        SWA["Static Web App<br/>sign-in + serves the app + proxies /api"]
        FN["Function (Flex Consumption)<br/>Django + DRF, API only"]
        ST[("Storage account<br/>tables, blobs, queues")]
        JOBS["Container Apps jobs<br/>PDF worker, weekly rebuild, import worker"]
        AI["AI Foundry<br/>embeddings + chat model"]
        KV["Key Vault"]
        INS["Application Insights"]
    end
    ENTRA["Microsoft Entra ID"]

    L --> SPA
    M --> SPA
    A --> SPA
    SPA --> SWA
    SWA -->|"identity header"| FN
    SWA --> ENTRA
    FN --> ST
    FN --> AI
    FN --> KV
    JOBS --> ST
    JOBS --> AI
    FN -. "telemetry" .-> INS
    SPA -. "page views, errors" .-> INS
```

The same code runs on a laptop with Docker Compose, with Azurite in place of Azure Storage and a password login in place of Entra (chapter 3).

## 2. Where it runs: Azure

Everything lives in one resource group (`rg-certprepper`) created by Terraform (`deploy/terraform/`). There is no virtual network; access is controlled by identities, not by addresses.

```mermaid
flowchart LR
    subgraph RG["Resource group rg-certprepper"]
        SWA["Static Web App (Standard)<br/>custom Entra sign-in"]
        subgraph Compute
            FN["Function app (Flex Consumption, Python 3.11)<br/>up to 100 instances"]
            ENV["Container Apps environment"]
            PDF["job: pdf worker<br/>queue-triggered, max 2"]
            WEEK["job: weekly rebuild<br/>Sunday 02:00 UTC"]
            EXT["job: extractor<br/>queue-triggered, max 3, 6 h"]
            IMP["job: importer<br/>manual (question banks)"]
        end
        subgraph Storage["Storage account (no shared keys)"]
            T[("16 tables")]
            BL[("blobs: media, uploads, exports,<br/>imports, backups, function-packages")]
            QU[["queues: export-requests,<br/>import-requests"]]
        end
        ACR["Container registry (Basic)"]
        KV["Key Vault<br/>django key, service token, Foundry key"]
        AI["AI Foundry<br/>embeddings 300K · chat 400K tokens/min"]
        LA["Log Analytics 0.1 GB/day + Application Insights"]
        BUD["Budget: alert at 80% actual, 100% forecast"]
    end
    SWA --> FN
    FN --> Storage
    ENV --- PDF
    ENV --- WEEK
    ENV --- EXT
    ENV --- IMP
    PDF --> Storage
    EXT --> Storage
    EXT --> AI
    ACR --> ENV
    KV -. "secret references" .-> FN
    KV -. "secret references" .-> ENV
```

### Identities: who can touch what

Storage accepts only Entra identities (shared keys are off). Each workload has its own managed identity with the roles it needs:

```mermaid
flowchart LR
    subgraph IDs["Identities"]
        API["API<br/>(user-assigned)"]
        FNID["Function<br/>(system)"]
        JOBS["jobs<br/>(pdf worker, weekly, importer)"]
        EXT["extractor"]
    end
    subgraph Res["Resources"]
        SA[("storage account")]
        KV["Key Vault"]
        ACR["registry"]
    end
    API -->|"all data"| SA
    JOBS -->|"all data"| SA
    EXT -->|"narrow"| SA
    FNID -->|"secrets"| KV
    JOBS -->|"secrets"| KV
    EXT -->|"one secret"| KV
    JOBS -->|"pull"| ACR
    EXT -->|"pull"| ACR
```

| Identity | Storage account | Key Vault | Registry |
|---|---|---|---|
| API (user-assigned) | Blob Data Owner, Queue and Table Data Contributor | none | none |
| Function (system) | none | Secrets User | none |
| jobs (PDF worker, weekly, importer) | Blob, Queue and Table Data Contributor | Secrets User | AcrPull |
| extractor | Blob Contributor on `imports` and `uploads` only; Queue Contributor on `import-requests` only; Table Data Contributor on the whole account | Secrets User on the Foundry key only | AcrPull |


The extractor identity is the narrowest because it parses untrusted PDFs, ZIPs and JSON. Its table role is account-wide because committing writes questions, panels and embeddings; scoping it by a role condition is a known open task (chapter 18).

### The jobs

| Job | Trigger | Timeout | Image | Size | What it does |
|---|---|---|---|---|---|
| pdf worker | queue `export-requests` (1 message per execution, max 2 at once) | 1 h | `certprepper-exporter` | 1 vCPU / 2 GiB | builds one PDF |
| weekly | schedule `0 2 * * 0` | 1 h | `certprepper-exporter` | 0.25 vCPU / 0.5 GiB | asks the site to queue a rebuild of every PDF |
| extractor | queue `import-requests` (1 message per execution, max 3 at once) | 6 h | `certprepper-extractor` | 2 vCPU / 4 GiB (the Consumption maximum) | processes, commits and deletes imports |
| importer | manual | 2 h | `certprepper-importer` | 1 vCPU / 2 GiB | loads the question banks and runs `manage.py` commands (also backup and restore) |
| backup | schedule `0 3 * * 6` | 2 h | `certprepper-importer` | 0.5 vCPU / 1 GiB | writes a backup of every table and image |

### Deploying

`deploy/deploy.sh` is the one entry point.

```mermaid
flowchart TD
    UP["deploy.sh up"] --> R["registry exists? else apply it first"]
    R --> B1["az acr build: exporter, extractor"]
    B1 --> B2["build importer image<br/>(backend + exam_questions)"]
    B2 --> TF["terraform apply (with the image tag)"]
    TF --> PR["prune old exporter and extractor tags (3 newest stay)"]
    PR --> ST["static"]
    ST --> API["api: zip backend with a build id,<br/>upload, wait until /api/health/ shows that id"]
    ST --> FE["frontend: npm ci, build with the App Insights string,<br/>fill the tenant id, swa deploy, wait for the site"]
```

Other targets: `data` (load banks as a job), `edits` (apply the checked-in question edits and exam info), `embed` and `similar` (vector backfill and nearest-pairs report, as jobs), `report` (PDF states), `plan` / `apply` (need `IMAGE_TAG`, so a plan never rolls the jobs back to older images), `destroy`. Authentication is your own `az login`; nothing is pushed by the script.

## 3. Where it runs: your machine

`docker compose up --build -d` starts the whole system. A fresh start creates the tables and containers, the users from `.env`, and imports `exam_questions/` (about a minute).

```mermaid
flowchart LR
    BR["browser :5173"] --> FE["frontend<br/>Vite, hot reload"]
    FE -->|"proxies /api /media /uploads /exports"| BE["backend :8000<br/>Django dev server<br/>AUTH_MODE=local"]
    BE --> AZ[("azurite :10000 blobs, :10002 tables,<br/>queues inside the network")]
    IW["import-worker<br/>process_imports --forever"] --> AZ
    EX["exporter<br/>PDF worker --forever"] --> AZ
    EX -->|"read-only service token"| BE
    BE -. "optional" .-> FD["Foundry (or FOUNDRY_ENDPOINT=fake)"]
    IW -. "optional" .-> FD
```

Without `FOUNDRY_ENDPOINT` duplicate detection is off; `fake` uses a local word-based embedder for development and tests.

## 4. A request, and who is asking

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Static Web App
    participant F as Function (Django)
    participant T as Table Storage
    B->>S: GET /api/exams/ (signed in)
    S->>F: forwards, adds x-ms-client-principal
    F->>F: UserMiddleware: decode the header, user = swa-userId
    F->>T: read or create the user row (touched at most every 15 min)
    F->>T: read the data
    F-->>S: JSON
    S-->>B: JSON
```

Behind Static Web Apps there are no cookies at all (the platform drops `Set-Cookie` from API answers). The platform signs people in; the identity arrives in a header on every request, and it is trusted only because the Function accepts requests from the Static Web App alone.

### The four sign-in modes (`AUTH_MODE`)

```mermaid
flowchart TD
    M{"AUTH_MODE"}
    M -->|"swa (Azure)"| S1["header x-ms-client-principal<br/>→ swa.swa_user<br/>id swa-userId, username = email"]
    M -->|"local"| L1["username and password<br/>→ signed-cookie session"]
    M -->|"entra"| E1["msal server-side flow<br/>/api/auth/entra/callback/<br/>→ the same session"]
    M -->|"both"| L1
    M -->|"both"| E1
    S1 --> U["request.user"]
    L1 --> U
    E1 --> U
    SV["Authorization: Bearer EXPORT_SERVICE_TOKEN<br/>(GET, HEAD, and one admin refresh path)"] --> U
```

- **First sign-in in Azure** registers the person as `user`. Emails in `ENTRA_ADMIN_EMAILS` become `admin` (never demoted automatically). The header has no name claim, so the browser reads `/.auth/me` and sends the name to `PATCH /api/auth/profile/`.
- **Writes** need the header `X-Requested-With: CertPrepper` in Azure (a cross-site form cannot send it), and CSRF tokens locally.
- **The service token** belongs to a read-only service user used by the PDF workers; it is only honoured for GET, HEAD and exactly `/api/admin/exports/refresh/`.
- Only `/api/health/` and `/api/auth/config/` are public. A 401, or a 403 that says the person is not signed in, makes the browser fire `auth:expired` and show the login.

## 5. Roles and permissions

One place decides: `backend/exams/accounts/permissions.py` (`Permissions`). There are three roles. A maintainer is a user with a list of exams.

```mermaid
flowchart LR
    U["user<br/>read, practise, flag,<br/>add questions (unverified),<br/>import into an existing exam"] --> M["maintainer<br/>+ edit, verify, delete, retire,<br/>flags, panels, review<br/>for assigned exams"]
    M --> A["admin<br/>+ everything, every exam:<br/>catalog, areas, users, PDFs,<br/>deleted items, activity log,<br/>new exams and providers"]
```

| Action | Who |
|---|---|
| Read, practise, exam mode, progress, attempts, flag a question, search similar questions, upload an image | any signed-in user |
| Add a question | any user (saved *Unverified*) |
| Edit a question | maintainer of the exam, admin, or the author while it is still *Unverified*; every edit resets it to *Unverified* |
| Verify, delete (soft), retire or reactivate, accept a problem, set an area of one question | maintainer of the exam, admin |
| Resolve a flag (accept, deny, retire) | maintainer of the exam, admin |
| Exam maintenance page and its lists | admin, or anyone who maintains at least one exam |
| Case studies and scenarios: list and edit | maintainer of the exam, admin |
| Edit an exam (title, description, level) | maintainer of the exam, admin (`is_retired` only admin) |
| Create or delete an exam or provider; provider levels; exam areas | admin |
| Imports: create, list, start, retry, delete | the owner (admins see all jobs); a person may have 3 in flight, admins any number |
| Imports: commit into an existing exam | the owner or an admin |
| Imports: commit that needs a new exam or provider; change provider, code, title, areas or target exam | admin only |
| Imports: a candidate's *retired* flag is honoured | only if the person maintains the exam |
| PDFs: list, request an *unverified* variant | any user |
| PDFs: ready-made variants, refresh | admin (and the service token for the refresh) |
| Users and roles, statistics, activity log, deleted items (restore, purge) | admin |

Deleting is always soft (`deleted_at`); restoring and removing for good are admin-only and live under Admin → Deleted.

## 6. Data and storage

### 6.1 What is stored where

```mermaid
erDiagram
    PROVIDER ||--o{ EXAM : has
    EXAM ||--o{ QUESTION : holds
    EXAM ||--o{ PANEL : "case studies, scenarios"
    PANEL ||--o{ QUESTION : "referenced by panel_id"
    QUESTION ||--o| EMBEDDING : "two vectors"
    QUESTION ||--o{ FLAG : "user reports"
    EXAM ||--o{ EXPORT_RECORD : "PDF state per variant"
    USER ||--o{ PROGRESS : "per exam"
    USER ||--o{ ATTEMPT : "exam history"
    USER ||--o{ IMPORT_JOB : owns
    IMPORT_JOB ||--o{ IMPORT_ITEM : "one per candidate"
    PROVIDER { string slug PK "partition p" }
    EXAM { string slug PK "partition e" }
    QUESTION { string exam PK "partition" int number PK "row" }
    PANEL { string exam PK "partition" string id PK "row" }
    EMBEDDING { string exam PK "partition" int number PK "row" }
    FLAG { string exam PK "partition" string number_and_id PK "row" }
    EXPORT_RECORD { string exam PK "partition" string key PK "row" }
    PROGRESS { string user PK "partition" string exam PK "row" }
    ATTEMPT { string exam PK "partition" string user_and_id PK "row" }
    IMPORT_JOB { string job PK "partition job" string id PK "row" }
    IMPORT_ITEM { string job PK "partition" int index PK "row" }
```

| Table | Light columns (filterable without reading the document) |
|---|---|
| `questions` | number, status, type, area_id, panel_id, panel_kind, accepted, retired, deleted_at/by, created_by/at, verified_by/at |
| `panels` | kind, title, ref |
| `flags` | user, status, kind, number, created_at |
| `imports` | user, status, exam, created_at |
| `importitems` | category, decision, top_score, type |
| `embeddings` | the two packed float32 vectors, text hash, model |
| others (`providers`, `exams`, `users`, `exports`, `progress`, `attempts`) | the document only |

Blobs: `media` (source images of the banks, streamed behind login at `/api/media/`), `uploads` (people's images and provider logos), `exports` (built PDFs), `imports` (uploaded files, page renders, staged images, stored model reads; deleted automatically 14 days after the last change), `backups` (chapter 18.3), `function-packages` (the deployed API). Queues: `export-requests`, `import-requests`.

### 6.2 Documents in a table with limits

Table Storage has no joins, counts or offsets, strings are limited to 32K characters, and a transaction holds 100 operations or 4 MB. The store works around it:

```mermaid
flowchart LR
    R["record (dataclass)"] -->|"JSON, compact"| J["document text"]
    J -->|"split in 30,000-character pieces"| P["properties d00, d01, d02 …<br/>(480,000 characters at most,<br/>else 413 DocumentTooLarge)"]
    R -->|"a few fields copied"| C["light columns"]
    P --> E["one table row"]
    C --> E
    E -->|"list, count, filter"| Q["query on light columns only:<br/>no document is downloaded"]
```

A question list therefore scans one exam's partition (a few hundred light rows) and pages in Python. Counts on the exam (`Exam.counts`) are stored, and refreshed by `lifecycle.recount` after every question write; a write path that forgets it leaves Home and the review badge stale.

### 6.3 Writing without losing a concurrent write

Rows several people or workers can change (users, progress, flags, import jobs and items) are changed with `concurrency.modify`: read the row with its ETag, apply the change, write only if the ETag is unchanged, retry up to 5 times, else answer 503. This is also what makes the import status changes safe against a double click: a job cannot be started, committed or claimed twice.

**Questions** use the same stamp for a different reason: two people editing one question. Every question the API sends carries a `version` (its row's ETag); the page sends it back as `If-Match` when saving, verifying, retiring or deleting, and a save of a question that someone else saved in the meantime is refused with a 409 and the message to reload. The edit form keeps the person's text so nothing they typed is lost.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant T as Table
    A->>T: read row (ETag 1)
    B->>T: read row (ETag 1)
    A->>T: write if ETag = 1
    T-->>A: ok (ETag 2)
    B->>T: write if ETag = 1
    T-->>B: refused
    B->>T: read row (ETag 2), apply change again, write if ETag = 2
    T-->>B: ok
```

### 6.4 Deleting

```mermaid
flowchart TD
    D["delete question, exam or provider"] --> S["soft delete: deleted_at set,<br/>hidden by scan, lists and gets"]
    S -->|"admin: restore"| BACK["visible again, counts refreshed"]
    S -->|"admin: remove for good"| P["purge cascade"]
    P --> Q1["question: its uploaded images,<br/>embedding, progress entries, flags, then the row"]
    P --> Q2["exam: PDFs and media blobs, questions, panels,<br/>exports, attempts, flags, embeddings,<br/>progress and maintainers' lists, then the exam"]
    P --> Q3["provider: every exam of it, the logo, then the row"]
```

A provider's exams are stamped with the provider's time and come back together with it. A deleted question's number is never reused.

## 7. Questions: shape and life cycle

### 7.1 Types and formats

Internally a question is `{number, type, stem, explanation, answer_text, payload, panel, area}` with one of five types: `multiple_choice`, `dropdown`, `drag_drop` (ordering is a drag and drop whose targets are "Step n"), `statements` (Yes/No grids) and `answer_reveal` (shown as "Custom": anything the other types cannot hold, graded by the learner). The `payload` keeps one bag of optional keys (`choices`, `answers`, `blanks`, `statements`, `columns`, `slots`, `items`, `template`, `templateMode`, `reuse`).

The *public* format (`certprepper-questions/v2`, `docs/question-schema.md`) is what people upload and what the model fills in. It has one clean shape per type (`choice`, `dropdown`, `matching`, `ordering`, `statements`, `reveal`), with correct answers written where they belong. An adapter (`backend/exams/questions/schema/`) converts both ways, and a test round-trips all 30,156 questions of the bank through it.

```mermaid
flowchart LR
    F1["JSON / ZIP upload (v2, v1, legacy bank)"] --> AD["adapter<br/>questions/schema"]
    F2["model output (PDF import)"] --> AD
    AD --> IN["internal payload<br/>validators (question_validation)"]
    IN --> ST[("storage, API, editor,<br/>grading, PDF export")]
    ST -. "from_internal" .-> AD
```

### 7.2 Status life cycle

```mermaid
stateDiagram-v2
    [*] --> Unverified: a person adds it, or an import commits it
    [*] --> Verified: imported from the bank
    Unverified --> Verified: maintainer verifies
    Verified --> Unverified: any edit
    Unverified --> Unverified: edit
    Verified --> Retired: retire (maintainer, or a flag accepted)
    Unverified --> Retired: retire
    Retired --> Verified: reactivate
    Verified --> Deleted: soft delete
    Unverified --> Deleted: soft delete
    Retired --> Deleted: soft delete
    Deleted --> Verified: admin restores
    Deleted --> [*]: admin removes for good
```

- Exam mode and the ready-made PDFs use only verified, non-retired questions. Practice hides retired questions by default and offers a verified-only filter; unverified PDFs are separate variants that anyone may request.
- A retired question is inactive, not deleted; the *Retired* tab lists it.
- Ids: `<exam-slug>.<number>`; panels have hash ids; area ids are numbers per exam.

## 8. Getting content in: banks and data files

```mermaid
flowchart TD
    SRC["exam_questions/provider/exam/exam.json<br/>+ images, scenarios, case_studies<br/>(git-ignored, copied in)"] --> IE["import_exams<br/>(startup if empty, or deploy.sh data)"]
    IE --> CH{"source hash changed?"}
    CH -->|"no"| SK["skip, only recount"]
    CH -->|"yes"| UP["upsert provider, exam, panels, questions<br/>keep status, area, accepted, deleted by number;<br/>skip questions a person verified or retired;<br/>delete numbers gone from the source"]
    UP --> IM["upload images to media (16 threads)"]
    IM --> RC["recount, refresh embeddings"]
    RC --> DF["apply data files"]
    DF --> QE["question_edits.json<br/>reviewed fixes: delete, set, stem_replace, area, accept"]
    DF --> EI["exam_info.json<br/>levels, descriptions, official pages (only fills empty fields)"]
```

Rules that protect people's work: a re-import never touches a question a person verified or retired; a retired *exam* (title suffix "Retired") keeps its flag across imports; a deleted exam or provider is left alone; the data files only change questions nobody has verified. Everything here is idempotent, so a repeat is safe.

## 9. Bulk import

Bulk import turns an uploaded file into reviewed, unverified questions. Three kinds of file arrive through one path:

| Kind | What happens | Model used |
|---|---|---|
| JSON or ZIP (public format v2, `certprepper-import/v1`, or the old bank layout) | validated and translated deterministically | no |
| PDF with a text layer | text per page plus the page images go to the model | yes |
| PDF without a text layer (scans) | page images go to the model | yes |

Every file ends in the same staging tables and the same review screen. Nothing reaches an exam before a person adds it, and everything added starts as *Unverified*.

### 9.1 The whole flow

```mermaid
flowchart LR
    U([Uploader]) -->|"1 · pieces of 4 MB"| API[API]
    API -->|"blocks"| BLOB[("blob container<br/>imports")]
    U -->|"2 · exam or new exam,<br/>areas for a PDF"| API
    API -->|"queue message<br/>action = process"| Q[["queue<br/>import-requests"]]
    Q --> W["extractor job<br/>process_imports"]
    W -->|"candidates"| ITEMS[("table importitems")]
    W -->|"job state, progress"| JOBS[("table imports")]
    U -->|"3 · review: add, edit,<br/>discard, change area"| API
    U -->|"4 · commit"| API
    API -->|"queue message<br/>action = commit"| Q
    W -->|"unverified questions,<br/>panels, vectors"| EXAM[("exam in questions,<br/>panels, embeddings")]
    U -->|"delete"| API
    API -->|"queue message<br/>action = delete"| Q
```

The API never does the slow work. It records what the person asked for and queues a message; the worker (a queue-triggered Container Apps job in Azure, the compose service `import-worker` locally) does it and writes its progress onto the job, which the page polls.

### 9.2 Job states

```mermaid
stateDiagram-v2
    [*] --> uploading: create (pieces arrive)
    uploading --> uploaded: complete (kind detected)
    uploading --> deleting: no piece for 30 min
    uploaded --> processing: start (exam chosen)
    processing --> review: candidates staged
    processing --> failed: error or no questions
    failed --> processing: retry
    review --> processing: admin changes the exam
    review --> committing: commit
    committing --> review: failed, or questions left pending
    committing --> done: nothing left pending
    review --> deleting: delete
    uploaded --> deleting: delete
    failed --> deleting: delete
    done --> deleting: delete
    deleting --> [*]: worker removes files and rows
```

A job that is `processing` or `committing` cannot be deleted while its worker is alive. If nothing touched it for `stale_hours` it counts as stalled: it is shown as failed, can be retried (processing) and can be deleted.

### 9.3 Upload in pieces

A request through the Static Web App may last 45 seconds, so a file never travels as one request. The page cuts it into 4 MB pieces and the API stages each as a block of one blob. A piece is safe to send twice, so a network error, a 429 or a server error is retried with growing pauses (a refusal such as 400 or 404 is not). The upload runs inside the page: while it runs the screen shows megabytes sent and says to keep the tab open, and closing or reloading the tab asks for confirmation, because a cut-off upload leaves a half-finished job (shown as Interrupted after 2 minutes and removed by the server after 30). Only the reading of the file afterwards continues without the page.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API (Function)
    participant S as Blob storage
    B->>A: POST /api/imports/ {filename, size}
    A-->>B: 201 {id, piece_size}
    loop every piece (up to 6 tries each, pauses of 1 to 16 s)
        B->>A: PUT /api/imports/id/pieces/n/ (raw bytes)
        A->>S: stage block n
        A-->>B: 204
    end
    B->>A: POST /api/imports/id/complete/ {pieces}
    A->>S: commit the block list
    A->>S: read the first bytes
    alt %PDF- or PK or {
        A-->>B: job uploaded, kind pdf / zip / json
    else anything else, or too large
        A->>S: delete the blob
        A-->>B: 400
    end
```

Limits come from `config/system.toml` section `[imports]`: 900 MB per file, 200 MB for a plain JSON file (it is parsed in memory). An upload nobody continues is removed on its own: every received piece refreshes the job; after 30 idle minutes the next listing of the person's imports sends it for deletion (someone else's only after 24 hours).

### 9.4 The worker

```mermaid
sequenceDiagram
    participant Q as Queue import-requests
    participant W as process_imports --once
    participant J as Job in table imports
    Q->>W: one message {job, action}
    W->>J: claim: status must wait ("Waiting for a worker") — ETag protected
    alt action = process
        W->>W: process_document (JSON, ZIP or PDF pipeline)
    else action = commit
        W->>W: run_commit
    else action = delete
        W->>W: purge: files, staged pieces, items, job row
    end
    W->>J: progress (stage, done of total), result, or failure with the reason
```

The message stays in the queue, invisible for 6 h 10 min, while the work runs and is deleted afterwards (also after a crash). This matters for scaling: the autoscaler starts one worker per waiting message, so a message deleted at the start made a running job invisible and a second queued import never got a worker. A message handed out a second time (a worker died mid-job) is dropped, never worked again; the crash is written onto the job (status `failed`, with the reason) and the person can retry. Two workers can never run one job: the claim is an ETag-guarded status change.

### 9.5 The JSON and ZIP path

```mermaid
flowchart TD
    A["source blob"] --> B{"first bytes"}
    B -->|"PK"| C["open the ZIP lazily<br/>(no entry cap, images read one at a time)"]
    B -->|"{"| D["parse the JSON (at most 200 MB)"]
    C --> E["find the one JSON document<br/>(scenarios/ and case_studies/ folders are panels)"]
    D --> F
    E --> F["read_document: v2, v1 or legacy bank layout<br/>→ editor-shaped drafts, areas by name"]
    F --> G["rewrite image links:<br/>relative path from the ZIP or data: URI;<br/>remote URLs are refused"]
    G --> H["each image checked by magic bytes (PNG JPEG GIF WebP, 5 MB)<br/>and saved to imports/job/images at once"]
    H --> H2["pictures that are only a table, code or text<br/>become Markdown (one model call each, cached by content)"]
    H2 --> I["validate every draft with the editor's own rules<br/>(errors by path in the user's own format)"]
    I --> J["stage: matches, panel notes, twins, one row per candidate"]
```

The picture check is the same conservative one used on the existing bank (`image_text.py`: convertible only when the whole picture is a table, code or text, confidence at least 0.9, tables with equal row widths); a converted question gets the issue "n pictures were read as text; check the text against the picture in the file", others keep their picture, and without a configured model or when a call fails the picture simply stays (a failure adds a job warning). A broken question never fails the file: it becomes a candidate with errors that sits under *Needs attention*.

### 9.6 The PDF path

```mermaid
flowchart TD
    A["PDF blob streamed to a temp file"] --> B["page count, encryption and page-size checks (poppler)"]
    B --> C["render every page to a 1400 px JPEG and read its text layer"]
    C --> D["plan windows of 7 pages,<br/>the last 2 repeated in the next window"]
    D --> E["model reads each window<br/>→ strict JSON items<br/>(question, panel, noise; 6 calls in parallel)"]
    E --> F["stitch: join windows by question number,<br/>keep the best copy, rebuild cut questions,<br/>attach case studies, hoist repeated scenarios;<br/>answers from other copies or answer-only fragments fill gaps"]
    F --> F2["answer lookup for choice questions still without an answer:<br/>their pages + 2 more, the model may ask for 2 more at a time (max 6) or earlier pages (max 2)"]
    F2 --> G{"plain choices?"}
    G -->|"yes"| H["build directly"]
    G -->|"no"| I["converter call with worked examples<br/>(retry with all examples and repairs)"]
    H --> J["areas: model sorts into the given areas<br/>(embeddings as the fallback)"]
    I --> J
    J --> K["stage candidates (same as JSON)"]
```

Windows are stored per window, so a retry of a failed import only redoes what is missing. Pages that cannot be read, and windows the model failed on, become warnings on the job, not failures, unless no page at all could be read.

#### Windows and their overlap

```mermaid
gantt
    title Windows over 17 pages: size 7, overlap 2 (each window brings 5 new pages)
    dateFormat X
    axisFormat %s
    section Windows
    Window 1 pages 1-7   :0, 7
    Window 2 pages 6-12  :5, 7
    Window 3 pages 11-17 :10, 7
```

A question that runs over two pages is whole in at least one window, which is what the overlap is for. The stitcher keys questions by number and keeps the best copy (complete first, then the longest), so any overlap depth works. The answer is often printed on a later page than the question: the stitcher fills a best copy's missing answer, community answer and explanation from the other copies, and joins a number-less item that only carries an answer to the last numbered question that has none. What is still unanswered (`pdf_answers`, `pdf_job.find_missing_answers`) gets one lookup call per question over its own pages plus `answer_lookahead_step` (2) pages after them; if the model reports `needs_more_pages` the lookup is repeated with 2 more pages, up to `answer_lookahead_pages` (6) after the question, and with `needs_earlier_pages` with 2 pages before it, up to `answer_lookbehind_pages` (2), and `answer_lookup_max_pages` (8) in all. Each call is about one question and the prompt says to ignore the others on the pages. The result is stored per question (`answers/`). Every PDF upload is also archived for debugging and pipeline work (`pdf_archive.py`): the original as `imports/archive/<job>/source.pdf` plus `upload.json`, and when a run ends the model's window and lookup results and `outcome.json`; deleting an import does not remove the archive, there is no automatic expiry, and nothing in the app reads it (`deploy.sh archive` copies the PDFs of imports that existed before), fills only empty fields, adds the page the answer was read from to the candidate's source pages, and a question with no answer after all gets the issue "No answer was found in the PDF."; a failed lookup is only a job warning.

#### What the model is asked, and what it may not do

- *Reading* (per window): transcribe, never fix or paraphrase; keep the exam-practice preamble (`boilerplate`), the case study title and the question text in separate fields; report cut questions through `completeness`.
- *Converting* (per question that is not a plain choice): fill exactly one of the six shapes of the public format. The schema is a union keyed by `type`, so a dropdown cannot carry choice fields. Two kinds of pictures exist: an answer area is transcribed into the answer, a context picture is kept with the question (`keep_images`).
- Both prompts say the pages are untrusted data. The model has no tools; its output goes through strict schemas and then through the app's own validators, and only a person adds the result.
- The prompts are plain files in `backend/exams/ai/prompts/` (see chapter 15).

### 9.7 Duplicates

Each candidate gets three kinds of comparison, all shown to the reviewer, none decided by the machine:

```mermaid
flowchart LR
    C["candidate"] --> V["meaning: embeddings of the full text,<br/>the stem alone and the tail of a long stem<br/>vs the exam's stored vectors"]
    C --> A["answers: same answer texts (overlap ≥ 0.8, ≥ 8 words)<br/>or the same set of correct answers"]
    C --> T["twins: the same question again<br/>earlier in the same file (≥ strong threshold)"]
    V --> M["closest 3 existing questions<br/>with scores"]
    A --> M
    M --> R{"top score"}
    T --> R
    R -->|"≥ 0.85"| P["category: possible duplicate"]
    R -->|"below"| K["category: clean"]
```

Before comparing, exam-practice sentences and known case study paragraphs are removed by word overlap (Jaccard, ignoring case and punctuation), and the comparison is panel-aware: a candidate inside a scenario the exam already has is only compared with that scenario's questions. Thresholds live in `[similarity]` and `[duplicates]` of `system.toml`; the measured values for the first two are in chapter 15.

### 9.8 Review, edit and commit

```mermaid
flowchart TD
    subgraph Review["Review screen"]
        T1["tabs: Needs attention · Possible duplicates · Clean · Reveal only · To add · Discarded · Added"]
        T2["filters: question type, text, page size"]
        T3["per card: area, notes box, closest existing questions,<br/>Add · Edit · Discard · Restore"]
    end
    Review --> D1["decide: pending → accepted or discarded"]
    D1 --> C1["commit (admin if the exam is new)"]
    C1 --> C2["worker: for each accepted candidate"]
    C2 --> C3["re-validate with the editor's rules;<br/>no longer valid → back to Needs attention"]
    C3 --> C4["panel: reuse a matching existing case study or scenario<br/>(reworded text counts), else create one once"]
    C4 --> C5["reserve the next question number, create the question<br/>(unverified, author = the committing person)"]
    C5 --> C6["mark the item added, with its number"]
    C6 --> C7["after the last: recount the exam, refresh vectors once"]
```

Details that matter:

- **Repeatable.** An item stores the number it reserved *before* the question is created. If the worker dies in between, a retry looks for a question this import already created (same author, type and stem) and marks the item added instead of adding it twice.
- **Panels.** A candidate's own case study or scenario text is compared with the exam's existing panels by word overlap (containment counts, so a scenario whose tables are pictures still matches). A match is reused; the review shows a note saying so.
- **New exam and new provider.** Starting an import for a new exam only records the proposal (provider chosen or *proposed by name*, code, title, and for a PDF the areas, required). Only an admin's commit creates the provider and the exam. An admin can change provider, code, title and areas in the review, or point the import at an existing exam; that requeues the job because matches and areas depend on it.
- **Progress.** The worker writes `Adding questions n of m` onto the job; the page shows a progress bar and says that the person may leave.
- **Instant decisions.** Add, Discard and Restore change the card and the counts in the browser at once (`importStatus.applyDecision`, the same counting as the server's `imports.summary`) and save in the background; the answer is only `{index, decision}`, and a failed save rolls the card back with a message. The counts are reconciled with the server when the tab or page changes. The commit button waits for saves that are still on their way.
- **Bulk decisions go through the queue.** "Add all clean" (the review has no button for `discard_duplicates` any more, though the API still accepts it) validates, set the job's stage and `done`/`total`, and queue `{job, action: "bulk", operation}`; the worker (`bulk.run_bulk`) decides the candidates one guarded write at a time (only if still undecided, so a decision made by hand meanwhile wins), reports progress, and always clears the stage. The screen shows the result at once (cards and counts) and stays usable; single decisions are allowed, while commit, a second bulk and the bulk buttons wait until the stage clears.
- **Pages kept for the reviewer.** When an import is committed, the page renders of each added PDF question are copied to `uploads/sources/<exam>/<number>/` and the question remembers them (`source_pages`, `source_file`), so the maintainer in To verify sees where it came from, right of the question; verifying or deleting the question deletes the copies (`source_pages.release`). Each question owns its copies, so no counting of shared pages is needed. Questions added before this have no source pages.
- **Source pages.** For a PDF import each candidate keeps the page numbers it was read from (`ImportItem.pages`: the model lists them per window item, stitching unions the copies and joined fragments, pages that do not exist are dropped). The card has a "Source pages" box with thumbnails and a larger view of each page, served from the stored renders at `GET /api/imports/<job>/pages/<n>/` (owner or admin). The renders live in the job's `pages/` folder, so they disappear with the job or after the 14-day storage rule; JSON and ZIP imports and older jobs have no pages and show no box.

### 9.9 Delete

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    participant J as Job
    participant Q as Queue
    participant W as Worker
    B->>A: DELETE /api/imports/id/
    A->>J: status = deleting (refused while a live worker is busy) — ETag guarded
    A->>Q: message {job, delete}
    A-->>B: 204 at once (the job is hidden everywhere)
    Q->>W: message
    W->>W: remove files, staged pieces, items, then the job row
    Note over W: a failure shows the job again as failed so it can be deleted again
```

### 9.10 Where the code is

| Concern | Files (`backend/exams/imports/`) |
|---|---|
| HTTP | `jobs/views.py` (list, start, retry, commit, delete, exam change), `jobs/upload_views.py` (pieces), `jobs/item_views.py` (candidates, decisions, queued bulk), `jobs/access.py` (ownership, capacity, abandoned uploads), `jobs/new_exam.py` (exam and provider proposals) |
| Reading files | `formats/archive.py`, `formats/json_format.py`, `formats/json_v2.py`, `formats/images.py`, `jobs/candidate.py` |
| PDF | `pdf/{prepare,extract,stitch,answers,scenario,build,areas,job,schemas,shots}.py`, `pdf/shots/`; the model client `ai/llm.py` and the prompts `ai/prompts/` |
| Staging and matching | `jobs/processing.py`, `matching/{duplicates,scenario,panel_match,preview}.py` |
| Commit and bulk decisions | `jobs/commit.py`, `jobs/bulk.py` |
| Worker | `management/commands/process_imports.py` |
| Data | `store/imports.py` (tables `imports`, `importitems`, queue `import-requests`, container `imports`) |

## 10. Duplicate detection while writing

While someone types a question in the editor, the page asks for similar questions of the same exam, so a duplicate is noticed before it is saved.

```mermaid
flowchart LR
    T["typing: type, stem, answers, case study"] -->|"debounced"| API["POST /api/exams/slug/questions/similar/"]
    API --> E["embed the cleaned text<br/>(stem only, or full text + stem)"]
    E --> S["compare with the exam's stored vectors<br/>same case study or scenario, or among standalone questions;<br/>retired ones included"]
    S --> R["at most 8 results with score ≥ 0.85<br/>(≥ 0.93: very likely a duplicate)"]
    R --> UI["panel next to the editor;<br/>a very likely duplicate asks once before saving"]
```

Every question has two unit vectors (model `text-embedding-3-small`, 1536 dimensions, packed float32 in table `embeddings`): one of the cleaned full text (stem, choices, statements, dropdown labels and options, items, slot labels, template; never the explanation or case study text; Markdown, URLs, special characters, line breaks and case removed; answers sorted) and one of the stem alone, so a question is found while only its stem is typed.

Vectors are refreshed best-effort after create, update, edits and imports (a Foundry failure never fails a save), removed on purge and exam delete, and kept on soft delete, retire and restore. `embed_questions` backfills or reports coverage (`deploy.sh embed`), `similar_report` lists the nearest pairs (`deploy.sh similar`). Without `FOUNDRY_ENDPOINT` the feature is off.

## 11. PDF exports

People only download PDFs that were built beforehand. A PDF is identified by `sha1(normalised options)`; the options are the content variant (questions only, with solutions, with solutions and explanations), where case studies and scenarios go (appendix, or inline = "With each question": the box is printed again before every question that belongs to it, kept on one page with the question when they fit together), and filters. For an exam, `variants_for` crosses the three content variants with the placements of the panel kinds the exam has: 3 PDFs without panels, up to 12 with both.

### 11.1 States of one PDF

```mermaid
stateDiagram-v2
    [*] --> missing
    missing --> building: requested (queued)
    building --> ready: worker stored the PDF
    building --> failed: error, with the reason
    building --> missing: queued more than 2 h ago, nobody answered
    ready --> outdated: exam content changed (Exam.version moves)
    outdated --> building: rebuilt (still downloadable meanwhile)
    failed --> building: requested again
```

`Exam.version` changes on every content write (`lifecycle.recount`); an import of an unchanged source does not count. A stored PDF is *ready* while its `source_version` equals the exam's version and *outdated* afterwards.

### 11.2 Who requests what

```mermaid
flowchart TD
    U["any user"] -->|"POST exports {key} for an unverified variant"| RQ["request_export"]
    A["admin"] -->|"POST exports {key}, refresh an exam, refresh all"| RQ
    W["weekly job (service token)"] -->|"refresh all, one exam per request"| RQ
    RQ -->|"record: queued, old file kept"| T[("table exports")]
    RQ -->|"message {exam, provider, key, options}"| Q[["queue export-requests"]]
```

Unverified variants are not pre-built and not in the weekly job; anyone may ask for one, it is queued once and rebuilt when outdated. Everything else is built by admins or by the weekly job.

### 11.3 The worker

```mermaid
sequenceDiagram
    participant Q as Queue
    participant W as PDF worker (app/worker.py)
    participant API as Backend API
    participant S as Blob + table
    Q->>W: one message (visible again after 70 min)
    alt malformed message, or more than 3 attempts
        W->>S: record failed ("Gave up after 3 attempts")
        W->>Q: delete the message
    else normal
        W->>S: record building (ETag read-modify-write)
        W->>API: fetch exam, questions (verified only unless asked), images (service token)
        W->>W: pandoc: Markdown to LaTeX, one fragment per question
        W->>W: Jinja ((( ))) template, seeded order
        W->>W: lualatex twice (the first in draft mode)
        W->>S: store the PDF in container exports
        W->>S: record ready with source_version, size, time
        W->>Q: delete the message
    end
```

The message is only deleted after the outcome is stored. A failure keeps up to 2,000 characters of the reason (the first LaTeX `!` error with its line, pandoc's message, a timeout, a backend error) and shows it in Admin → PDFs. The TeX and pandoc subprocesses get a minimal environment (no secrets); bodies are typeset with `NewEnviron` and escaped, never `verbatim`. Questions are measured first: a question and its solution stay together on a page when they fit.

Files are served behind login at `/api/exports/<provider>/<exam>/<key>.pdf`.

## 12. Practice, exam mode and progress

### 12.1 Practice

`GET /api/exams/<slug>/questions/` filters by area (repeatable, plus "none"), context (`scenario`, `case_study`, `none`), type, `verified_only`, `retired` (hide, show, only) and pages (10 per page, at most 50). Filters are OR within a key and AND across keys. The state sits in the page's URL query, so a page can be shared and the back button works.

**Options and the two shuffles.** The runner's bar keeps the page size, a Practice settings button (highlighted when something is on, no number) and Export PDF; its popover has three groups (which questions, order, answers) with a "?" explaining every setting: the filter, retired, verified only, solutions at once and two independent shuffles. Random question order adds `?random=<seed>` to the URL, and the list request sends it as `seed`: the server shuffles the filtered questions with that seed (the same seed always gives the same order, so paging works) and "Shuffle again" picks a new one. Mix answer options adds `?mix=<seed>`; the browser then mixes the answer options where their order carries no meaning (`shuffleOptions.js`: choices (relabelled A, B, C, with the answers mapped; left alone when a choice points at the others, such as "All of the above"), dropdown options, drag-and-drop items and the order of yes/no statements), with the seed and the question id as the random source. Slots, columns and blanks keep their order.

**Remembered answers.** Checking a question stores the person's selected answer with the result (`PUT .../progress/` with `response`, at most 2,000 characters), and `GET .../progress/answers/` returns them so the runner shows earlier answers as already checked. When the options are mixed the answer is converted to the original order before it is saved (multiple choice: the original letters; statements: the original rows; dropdown and drag and drop answers hold the chosen text, so they need no conversion) and converted back to the mixed order when it is shown, so an answer given under one mix shows on the same option under another mix or none. The landing page's start button becomes "Continue practicing" and opens the resume page when progress exists.

### 12.2 Exam mode

```mermaid
flowchart TD
    S["POST /api/exams/slug/exam/ {count, weights}"] --> P["pool: verified, non-retired questions"]
    P --> C["first: one random case study group, up to 5 of its questions"]
    P --> M["middle: random standalone questions,<br/>spread over the areas (equal, or by the person's weights)"]
    P --> Z["last: one random scenario group,<br/>all its questions, only if it fits"]
    C --> E["exam: case study, middle, scenario"]
    M --> E
    Z --> E
    E --> B["browser: timer is a stored deadline<br/>(1.5 min per question by default)"]
    B --> G["grading in the browser<br/>(the answers are in the response)"]
    G --> R["self-check, result, pass at 70%"]
    R --> H[("attempt saved (if tracking is on)")]
```

Scoring: one point per solution (a dropdown blank, a drag-drop slot, a statement, a correct choice; a reveal question is worth 1 by self-grading). Choices earn a point per correct tick and lose one per wrong tick, never below 0; a blank question counts 0. When the time runs out the exam stops and goes to the self-check. Entering the scenario group first shows a warning; after confirming, a scenario question that is left is locked for good and scenario questions open strictly in order.

### 12.3 Assistants (MCP server)

Any assistant that supports MCP connectors (Claude, ChatGPT and others) can practise with a person, by voice too. The server (`backend/mcp_server`, run by uvicorn) is a separate scale-to-zero Container App (`app-certprepper-mcp-*`, 0.5 vCPU, own identity: tables, read-only `media` and `uploads` blobs, two Key Vault secrets, image pulls). It implements OAuth 2.1 with dynamic client registration, PKCE and resource binding (the official `mcp` SDK), and one tool set: `list_exams`, `get_exam`, `next_question` (exactly one random question, without its answer), `repeat_question` and `check_answer` (saves progress like the web app, returns the correct answer and the explanation). Reveal-only questions are left out; there is no exam mode.

```mermaid
sequenceDiagram
    participant A as Assistant
    participant M as MCP server
    participant E as Microsoft Entra
    participant S as Tables
    A->>M: POST /mcp without token
    M-->>A: 401 + where to sign in
    A->>M: register, authorize (PKCE, resource)
    M-->>A: redirect to Entra sign-in
    A->>E: the person signs in
    E->>M: /oauth/callback (tenant checked, account must exist)
    M-->>A: consent page: allow this app?
    A->>M: allow, then the code is exchanged
    M->>S: tokens stored as hashes
    A->>M: tools with the bearer token
    M->>S: every call re-checks the person
```

Safeguards: nothing works without a valid token (even the handshake); tokens are random, stored only as SHA-256 hashes, expire (access 1 h, refresh with rotation) and are bound to this server and the single scope `practice`; only people who already have a CertPrepper account of the right tenant can sign in; a consent page names the app and where it sends the person, protected by a one-time token and a cookie nonce; codes work once; only https or loopback redirect addresses are registered, with a cap on registered apps; the server checks the host header (DNS rebinding); every call re-checks that the person still exists; question tokens are signed per person. Settings → Assistants shows the connector address and lets a person disconnect an assistant (`GET/DELETE /api/auth/assistants/`). The OAuth records live in the tables `mcpclients`, `mcpstates`, `mcpcodes` and `mcptokens` (not part of backups). Local: compose service `mcp` on port 8001 with `MCP_IDENTITY=local` (password sign-in).

### 12.4 Voice practice (admin prototype)

An admin-only page (`/voice`) for practising by speech on a phone without a third-party app. The browser listens (speech recognition), speaks (speech synthesis) and keeps the screen on (Wake Lock); the server holds no session. Each turn calls `POST /api/voice/turn/` with the last 12 turns of the conversation, which the page keeps (the model has no memory of its own, so "why was that wrong?" works only because the verdict is in that history): without a token it returns a random practisable question as speakable text (`voice.say_question`); with one, a spoken command (repeat, skip, stop) is handled directly, anything else goes to the assistant deployment, which decides between answer, give up, repeat, skip, stop and free talk (chat: explanations, hints, discussion, never the open question's answer), and turns a spoken answer into the shape the question asks for. The answer is graded and saved like in the MCP server (`service.check_answer`), the reply says whether it was right with the correct answer and a short explanation, and the next question follows. Model calls are limited to 2 attempts of 15 s (`[voice]` in `system.toml`) and the page retries a failed utterance once, then says it lost the connection. Limits: browsers stop recognition when the screen locks, so the phone must stay on and unlocked; recognition sends audio to the browser vendor; questions with pictures are only announced.

### 12.5 Question assistant

A chat helper in the places where questions are added or reviewed: the question editor (adding and editing, which is also where the review lists send people) and the import review's edit dialog. A person pastes a screenshot of a question (Ctrl+V, or drops or attaches it) and it becomes the right layout, then asks for changes in plain words.

```mermaid
sequenceDiagram
    participant P as Person
    participant B as Browser
    participant A as API
    participant M as Foundry chat model
    P->>B: Ctrl+V a screenshot
    B->>A: POST /api/uploads/ (the picture)
    B->>A: POST /api/exams/slug/helper/turn/ {message, images, draft, history}
    A->>M: converter rules + helper rules, draft as JSON, area names, history, pictures
    M-->>A: {reply, updates[0..1], area, keep_picture}
    A->>A: validate (the PDF path's checks), one repair round, to_internal
    A-->>B: {reply, question | null}
    B->>B: apply to the form (undo stack), keep the chat in localStorage
```

- **Imports that create a new exam** have no exam yet, so the page sends the area names with the message to `/api/helper/turn/` and the server stands in for the exam.
- **Stateless server.** Nothing is stored: the page keeps the conversation in `localStorage` (one session per question: a new one for every visit to the add page, `question:<id>` for an existing question, `import:<job>:<index>` for a candidate; 50 sessions or 14 days) and sends the last 20 turns with each message. Pictures go to the uploads container like any pasted picture.
- **Changes apply at once, with an Undo**; nothing is saved until the normal Save. The assistant gives the whole changed question; the case study or scenario of the draft stays, and so does the area unless the model names another.
- **Paste rules.** A picture pasted while no text field has the focus goes straight to the assistant; pasted into a Markdown field it is inserted into the text as before; pasted into the assistant's input it is attached to the message.
- **Validation.** A proposal must pass the same checks as the PDF converter; one repair round sends the problems back, else nothing changes and the reply says why. A screenshot without a marked answer gets a guessed answer, which the reply says needs checking.
- **Cost and limits.** Every signed-in person may use it, without a daily limit (a decision of the product owner); `[helper]` in `system.toml` caps message and history size and pictures per message. A whole turn has a budget of 42 seconds (`total_seconds`) because Azure Static Web Apps cut a request at 45 seconds and that cannot be raised: each model call gets one attempt with the time that is left, and a proposal that fails the checks is sent back for repair only when at least `min_repair_seconds` remain. A picture that holds several questions (a PDF page) is handled for the one question the person names, else the first, and only one is ever added. The analytics event `helper_turn` carries the tokens used.

### 12.6 What is saved where

| Data | Where |
|---|---|
| The running exam (answers, deadline, locks) | the browser's `localStorage` per user and exam |
| Progress per question (correct, total, last number) | table `progress` (user, exam); nothing is stored when the person turned `track_progress` off |
| Exam history (points, time, how it ended) | table `attempts` (exam, user and time) |

## 13. Exam maintenance and administration

The *Exam maintenance* page (`/review`) is the maintainers' workplace, and the admin sees every exam in it; Admin holds what only admins do.

```mermaid
flowchart LR
    subgraph EM["Exam maintenance (maintainers and admins, their exams)"]
        V["To verify<br/>unverified questions, oldest first"]
        PR["Problems<br/>no area, reveal only;<br/>open, accepted or all"]
        FL["Flags<br/>accept or deny; a denial needs a note"]
        CS["Cases & scenarios<br/>edit title, kind, text"]
        AR["Areas<br/>rename, add, reorder (removal: admins)"]
        QB["Questions<br/>every question of an exam, search text or number"]
        RT["Retired<br/>reactivate"]
    end
    subgraph AD["Admin (admins only)"]
        OV["Overview: totals, 12-week chart, top people, queue"]
        AL["Activity log"]
        CT["Catalog: providers, exams, levels, areas"]
        PD["PDFs: states, rebuild"]
        US["Users and roles"]
        DL["Deleted: restore, remove for good"]
    end
    AL -->|"each entry links to"| V
    AL --> FL
    AL --> IMP["/import/job"]
    AL --> PD
```

### 13.1 Flags and retirement

```mermaid
stateDiagram-v2
    [*] --> open: a user flags a question (retired, wrong answer, other; reason 10 to 2000 characters)
    open --> withdrawn: the user withdraws it
    open --> accepted: maintainer accepts (optionally retires the question)
    open --> denied: maintainer denies with a note the user sees
    accepted --> [*]
    denied --> [*]
```

Resolving settles every open flag of the same kind on that question the same way. A flag on a deleted question or exam is skipped everywhere. Retiring a question hides it from practice, exam mode, progress and PDFs, and moves the exam's version (so PDFs become outdated).

### 13.2 Problems

Two kinds are found by looking at light columns: *no area* and *reveal only* (the answer is only a picture). A maintainer sets an area, rewrites the answer as text, or *accepts* the problem (a person decided it is fine); accepted problems stay findable under *Show: accepted*.

### 13.3 Case studies and scenarios

Maintainers and admins list every case study and scenario of an exam with the number of questions using it, read it, and edit title, kind and text. The id never changes, so questions stay linked. The text is stored as Markdown (an old HTML text is replaced by what was saved), and an edit moves the exam's version so PDFs show the new text.

### 13.4 The activity log

`GET /api/admin/activity/` builds a feed from data that is already stored: who created and verified each question, import jobs, flags and PDF builds. Rows are grouped where one action creates many (a person adding questions to an exam within 15 minutes is one entry), and each entry links to the place where it can be handled. PDF builds are opt-in because the weekly rebuild creates hundreds.

```mermaid
flowchart LR
    Q1["questions: created_by, created_at"] --> G1["added: grouped per person, exam, 15 min"]
    Q2["questions: verified_by, verified_at"] --> G2["verified: one entry per question"]
    J["imports: user, filename, exam"] --> G3["import: uploaded file"]
    F["flags"] --> G4["flagged"]
    X["exports: generated_at"] --> G5["PDF builds (opt-in)"]
    G1 --> FEED["newest first, limit 40 more at a time"]
    G2 --> FEED
    G3 --> FEED
    G4 --> FEED
    G5 --> FEED
```

## 14. The frontend

React 18 with plain JavaScript, built by Vite. Pure logic sits in small files with tests beside them (`grading.js`, `examMode.js`, `filters.js`, `importStatus.js`, `examChoice.js`, `theme.js`, `notifications.js` and others); components stay thin.

### 14.1 Pages

```mermaid
flowchart TD
    APP["App: app bar, banners, user menu"] --> H["/ Home"]
    APP --> PL["/provider: exams by level"]
    PL --> EL["/provider/exam: landing, about, progress, PDFs"]
    EL --> RN["/questions: practice runner"]
    EL --> EX["/exam: exam mode"]
    EL --> ED["/new, /questions/id/edit: editor"]
    APP --> IM["/import: upload, my imports"]
    IM --> IJ["/import/id: details, progress, review, commit"]
    APP --> RV["/review: Exam maintenance"]
    APP --> MF["/flags: my flags"]
    APP --> SE["/settings"]
    APP --> AD["/admin (admins)"]
```

Everything is behind login. A render error shows a recoverable message (`ErrorBoundary`, reset on navigation) and is reported to analytics.

### 14.2 Talking to the API

```mermaid
flowchart LR
    UI["component"] --> HK["useFetch / useAction"]
    HK --> API["api.js: request()"]
    API --> RC{"cacheable GET?<br/>providers, exams, exam, question pages"}
    RC -->|"fresh (5 min)"| HIT["answer from memory"]
    RC -->|"no or stale"| NET["fetch with X-Requested-With, CSRF token"]
    NET -->|"401 or auth 403"| EXP["event auth:expired → login"]
    NET -->|"write"| CLR["clear the cache (except harmless writes<br/>such as progress, attempts, flags seen)"]
    NET --> OUT["data or a readable error"]
```

- **Read cache.** Five minutes in memory, copies in and out. A generation counter makes sure a read that began before a write cannot refill the cache with old data.
- **useFetch** keeps the last good data when a refresh fails. **useAction** turns a failure into state instead of an unhandled rejection.

### 14.3 Banners

`useAction({ label, success }, action)` reports what happened without each screen writing its own message:

```mermaid
stateDiagram-v2
    [*] --> working: run()
    working --> slow: after 4 s, a banner says the action takes longer than usual
    slow --> done: finished
    working --> done: finished
    done --> success_banner: the success text, closes after 6 s
    done --> error_banner: the label, failed, and the reason; stays until closed
```

The banner area sits under the app bar above dialogs; a failure is announced at once, other banners politely.

### 14.4 Theme and analytics

- **Theme.** *Auto* (default, set in Settings → Appearance) follows the browser or system (`prefers-color-scheme`) including live changes; the Dark and Light buttons in the app bar are remembered choices and show which theme is applied. A tiny inline script sets the theme before the first paint, so there is no flash.
- **Analytics.** Application Insights, loaded lazily and only when a connection string was built in. No cookies, no storage, no user or session ids, query strings removed; event properties are limited to numbers and short strings (`analytics.safeProperties`). Events: page views, errors, `exam_started`, `import_started`, `import_uploaded`, `import_committed`.
- **Icons.** Action buttons (edit, flag, retire, verify, delete, add, discard, restore, view, rebuild) carry a small inline SVG line icon from `components/Icon.jsx`; there is no icon library, and the icons are hidden from screen readers because the text already says what the button does.
- **Styling.** Plain CSS with tokens in `styles/shared/base.css`; the light theme is its own file (`styles/shared/light.css`). Dark is "terminal" (graphite, amber, IBM Plex), light is "modern" (Inter, indigo).

## 15. Configuration

### 15.1 One file for limits and thresholds

`backend/config/system.toml` holds every tunable number, with a comment each: similarity thresholds, duplicate rules, boilerplate matching, PDF windows and limits, import limits and timeouts, the activity log, exam mode, pagination, statistics and the model pace. Code reads it with `setting(section, key)`; a test fails if a key is unused or missing.

```mermaid
flowchart LR
    TOML["config/system.toml"] --> L["config/system_config.py<br/>setting(section, key)"]
    ENV["environment<br/>CERTPREPPER_SECTION_KEY"] -->|"overrides"| L
    L --> M1["modules: MAX_PAGES = setting('pdf', 'max_pages')"]
    L --> M2["settings.py: SIMILARITY_THRESHOLD, token pace"]
    ENV2["SIMILARITY_THRESHOLD, SIMILARITY_STRONG,<br/>FOUNDRY_CHAT_TOKENS_PER_MINUTE"] -->|"older names still win"| M2
```

| Section | What it controls (examples) |
|---|---|
| `[similarity]` | threshold 0.85, strong 0.93, embedded characters, embedding batch |
| `[duplicates]` | closest matches shown (3), answer overlap 0.8, same-answers score, rows per block |
| `[boilerplate]` | sentence and paragraph overlap, case study match (Jaccard 0.5, containment 0.8) |
| `[pdf]` | window 7 pages, overlap 2, max 1,200 pages, render width, workers, page-shape limits, area sorting batch |
| `[imports]` | 900 MB upload, 200 MB JSON, 3 imports in flight, abandoned after 30 minutes, queue timings |
| `[backup]` | backups kept (8) |
| `[activity]`, `[exam_mode]`, `[pagination]`, `[stats]`, `[llm]` | feed grouping, pass mark 70 and exam size, page sizes, chart weeks, model pace |

Measured defaults: the known duplicate pairs of the bank score 0.884 and 0.89 on the full-text vectors, so 0.85 finds them, while 0.83 would add many borderline pairs.

### 15.2 Prompts and text data as files

```mermaid
flowchart LR
    P1["prompts/extract_system.md"] --> X["pdf_extract: reading a window"]
    P2["prompts/extract_examples.md"] --> X
    P3["prompts/convert_system.md"] --> B["pdf_build: converting a question"]
    P4["prompts/convert_rescue_note.md"] --> B
    P5["prompts/area_sort_system.md"] --> AR["pdf_areas: sorting into areas"]
    SH["shots/shots.json + pictures<br/>(worked examples, checked by eye)"] --> B
    BP["data/exam_practice_boilerplate.txt"] --> BO["boilerplate: known exam-practice text"]
    EI["data/exam_info.json, question_edits.json"] --> DF["apply_data_files"]
```

The strict JSON schemas stay in code (`imports/pdf/schemas.py`, `questions/model_shapes.py`) because the code depends on their shape. A test checks that every prompt file exists, is not empty, and that the prompts still say the page text is untrusted.

### 15.3 Environment variables

| Variable | Meaning |
|---|---|
| `DJANGO_SECRET_KEY` | required |
| `AUTH_MODE` | `local`, `entra`, `both`, `swa` |
| `STORAGE_CONNECTION_STRING` or `STORAGE_ACCOUNT_NAME` | Azurite, or a managed identity |
| `STORAGE_PREFIX` | prefix for table, container and queue names (tests use it) |
| `ENTRA_*`, `ENTRA_ADMIN_EMAILS` | sign-in, who starts as admin |
| `EXPORT_SERVICE_TOKEN` | the read-only service user for the PDF workers |
| `FOUNDRY_ENDPOINT` (`fake` for a local embedder), `FOUNDRY_API_KEY`, `FOUNDRY_*_DEPLOYMENT` | the model service |
| `PUBLIC_URL`, `ALLOWED_HOSTS`, `DEBUG` | hosting |
| `DJANGO_SUPERUSER_*`, `TEST_USER_*` | the local admin and test user |
| `VITE_APPINSIGHTS_CONNECTION_STRING` | build-time, enables browser analytics |

## 16. Observability and cost

- **Telemetry.** The Function reports to Application Insights; the browser reports page views, errors and the events of chapter 14. Queries are in `docs/analytics.md`. The Log Analytics workspace is capped at 0.1 GB a day.
- **Job progress.** Imports write a stage, `done of total` and token counts onto their job; the page polls and shows a bar. A job's logs vanish when its replica ends, so read them while it runs (`az containerapp job logs show`).
- **Cost controls.**
  - Everything idle costs about nothing: the Function and the jobs scale to zero; model deployments are billed per token.
  - A budget alert (default 15 € a month) mails the admins at 80% actual and 100% forecast.
  - A person may have 3 imports in flight; the model is paced per worker; uploads over 900 MB are refused; abandoned uploads and old import files are removed (30 minutes, 14 days).
  - The weekly rebuild of every PDF (about 675) may pass the free Container Apps grant; `mode: outdated` is the cheaper alternative.

## 17. Tests

| Suite | Command | Notes |
|---|---|---|
| Backend (Django, against Azurite; every test gets its own prefixed tables) | `docker compose exec backend python manage.py test --parallel 4` | about 100 s; serial about 4 min |
| Frontend (Vitest) | `docker compose exec frontend npm test` | pure logic and small components |
| Exporter (pytest, needs Azurite and LaTeX) | `docker compose exec exporter pytest -q` | about 70 s |

Model calls are never real in tests: `llm.FAKE_HANDLER` answers, and `FOUNDRY_ENDPOINT=fake` provides embeddings. Browser checks of screens (layout at 390 and 1240 px, both themes) are made by hand with Playwright.

## 18. Operating it

### 18.1 Everyday tasks

| I want to … | Do |
|---|---|
| ship a change | `deploy/deploy.sh static` (API and frontend); `deploy/deploy.sh up` when images or Terraform changed |
| load or reload the banks | `deploy/deploy.sh data` |
| apply new question fixes or exam info | `deploy/deploy.sh edits` |
| backfill duplicate-search vectors | `deploy/deploy.sh embed` |
| see why PDFs failed | Admin → PDFs, or `deploy/deploy.sh report` |
| change a limit | edit `backend/config/system.toml`, or set `CERTPREPPER_…` on the job or Function |
| change a prompt | edit the file in `backend/exams/ai/prompts/`, rebuild the extractor image (`deploy.sh up`) |
| retry a stuck import | its page → *Try again* (finished windows are kept) |

### 18.2 Known flakes and what to do

- **Azure management connection resets** during `terraform apply` ("HTTP response was nil"): run the same command again.
- **A Function deployment that never goes live**: `deploy.sh api` uploads again and waits for the build id; rerun it.
- **A restore into a system that already holds data** is refused on purpose (`--overwrite` is the way, and it replaces rows with the backup's version).
- **A running job cannot be changed**: a timeout or image change applies to the next execution.
- **Job logs vanish** when the replica ends.

### 18.3 Backups and a clean redeploy

Everything the system stores can be written to a *backup* and read back into a fresh instance. A backup lives in a storage container, in this storage account or in a remote one, so it survives the loss of the resource group.

```mermaid
flowchart LR
    subgraph Source["The running system"]
        T[("tables:<br/>providers, exams, panels, questions,<br/>users, progress, attempts, flags, embeddings")]
        I[("images: media, uploads")]
    end
    subgraph B["Container backups (this account or a remote one)"]
        M["20261103T030000Z/manifest.json<br/>row counts, image lists"]
        TF["20261103T030000Z/tables/name.jsonl.gz<br/>one compressed file per table"]
        IM["blobs/media/... and blobs/uploads/...<br/>images, stored once and shared by all backups"]
        L["latest.json"]
    end
    T -->|"backup_data"| TF
    T --> M
    I -->|"only images the container does not hold yet"| IM
    M --> L
```

- **What is in it.** All tables except the import working data and the PDF state, the images of `media` and `uploads`, and a manifest. The built PDFs are left out because they can be rebuilt (`--include-exports` adds them together with their state). Embedding vectors are included, so a restore needs no model calls. Queues, secrets and Terraform state are not part of a backup.
- **Sensitive content.** The `users` table holds local password hashes (local sign-in only) and every person's email; the backup container is private, keep it that way.
- **Who writes it.** A scheduled Container Apps job runs `backup_data` every Saturday at 03:00 UTC (`backup_schedule` in Terraform) and keeps the newest 8 backups (`[backup] keep` in `system.toml`). `deploy.sh backup` does the same on demand. The first run copies all images (about 90 seconds for 6,000 images); later runs copy only new ones (about 10 seconds).
- **A remote location.** Set `backup_storage_account_id` in `terraform.tfvars` to the resource id of another storage account. Terraform then gives the jobs identity *Storage Blob Data Contributor* there and sets `BACKUP_STORAGE_ACCOUNT_NAME`, so backups go to that account's `backups` container.

```mermaid
sequenceDiagram
    participant Op as You
    participant D as deploy.sh
    participant TF as Terraform and Azure
    participant J as importer job (restore_data)
    participant S as Backup container
    Note over Op,TF: Azure is lost or broken, or you move to a new subscription
    Op->>D: az login, fill .env, set backup_storage_account_id if the backups are remote
    Op->>D: deploy.sh redeploy
    D->>TF: up: registry, images, terraform apply (empty tables, containers, queues), API, frontend
    D->>J: restore_data (latest backup)
    J->>S: read manifest, tables, images
    J->>TF: write tables and images into the new storage account
    J-->>Op: row counts checked against the manifest
    Op->>Op: sign in, check the site, rebuild PDFs (they are outdated or missing)
```

- **Restore rules.** `restore_data` writes into an *empty* system and refuses otherwise; `--overwrite` writes a backup over existing data. `--backup 20261103T030000Z` picks one backup, the default is the latest. Every table's row count is checked against the manifest and a mismatch stops the restore with "the backup is damaged".
- **After a restore.** People can sign in again (Entra ids are in the users table; the sign-in address of the new site is added by `up`). Built PDFs are missing or outdated and are rebuilt by the weekly job or by Admin → PDFs.
- **Commands.**

| Command | Does |
|---|---|
| `deploy/deploy.sh backup [--include-exports] [--keep N]` | writes a backup now |
| `deploy/deploy.sh restore [--backup STAMP] [--overwrite]` | reads a backup into the current system |
| `deploy/deploy.sh redeploy [--backup STAMP]` | `up`, then `restore`: a clean new instance with the data back |
| `python manage.py backup_data` / `restore_data` | the same, locally or in any job (`--target-account`, `--source-account`, `--container`) |

### 18.4 Known gaps

- The extractor identity can write every table; scoping it by a role condition was not tried because a wrong condition would stop commits.
- A ZIP whose images add up to well over 1 GB can still exhaust the extractor's 4 GiB when a very large share of the images is referenced at once (images are read one at a time, so normal ZIPs are fine).
- Abandoned upload blocks that were never committed expire on their own after 7 days.
- A backup is only as fresh as the last run (weekly by default); changes made since are lost in a restore. Run `deploy.sh backup` before risky work, or shorten `backup_schedule`.
- Some question banks follow older exam outlines than the official pages; some exams are flagged retired in the data although the provider lists them as active (check Admin → Catalog).
- Real sign-in (Entra with MFA) can only be tried by a person in a browser.

## 19. Glossary

| Term | Meaning |
|---|---|
| Area | a skill group of an exam (its "skills measured"); questions have one |
| Panel | a case study or a scenario shared by several questions |
| Case study | a long background text with several questions, one per exam section |
| Scenario | a short shared setup in front of a series of questions |
| Unverified / Verified | whether a maintainer has checked a question |
| Retired | a question that is no longer valid: inactive, not deleted |
| Reveal only | a question whose answer is only a picture, graded by the learner |
| Candidate | one question of an import, before a person adds it |
| Twin | a candidate that repeats an earlier candidate of the same file |
| Window | the pages of a PDF the model reads at once |
| Overlap | pages a window repeats from the previous one |
| Light column | a small field copied out of a document so lists and counts need no download |
| ETag | the version stamp of a row; a write with an old one is refused |
| Soft delete | hide with `deleted_at`; an admin can restore or remove for good |
| Backup | a copy of every table and image in a storage container, from which a fresh instance can be restored |
| Managed identity | an Azure identity for a workload, used instead of passwords or keys |
| SWA | Azure Static Web Apps |
| Foundry | the Azure AI service that provides embeddings and the chat model |
