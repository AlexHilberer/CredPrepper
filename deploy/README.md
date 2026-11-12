# Deploy

## Purpose

Everything needed to put CertPrepper on Azure and to run maintenance jobs against the deployed data: the `deploy.sh` command, the Dockerfiles of the images that run as Container Apps jobs and the MCP app, a helper script for the Entra app registration, and the Terraform that describes the Azure resources (it has its own [README](terraform/README.md)).

## Where it fits

The Azure layout: a Static Web App serves the frontend and signs people in with Entra ID, and links to a Flex Consumption Function that runs the Django API. Data lives in one storage account that accepts only Entra identities (tables for data, blobs for images, uploads, PDFs and backups, queues for work). Container Apps jobs do background work: PDFs (exporter image), import reading (extractor image), imports and maintenance commands (importer image), weekly PDF rebuild and weekly backup. An MCP server runs as a Container App. All of it is in one resource group.

```mermaid
flowchart LR
  user[Browser] --> swa[Static Web App]
  swa -->|/api| func[Function: Django]
  func --> st[(Storage account)]
  func -->|queue| st
  st -->|queue trigger| pdf[PDF job: exporter image]
  st -->|queue trigger| ext[Extract job: extractor image]
  imp[Importer job: importer image] --> st
  mcp[MCP app] --> st
  func --> ai[AI Foundry]
  ext --> ai
```

## Files

| File | What it does |
|------|--------------|
| `deploy.sh` | The deployment command; subcommands below. Loads `.env`, checks the `ENTRA_*` values, sets the `TF_VAR_*` variables and runs Terraform, `az` (image builds in the registry, Function and job calls), npm and the Static Web Apps CLI. |
| `exporter.Dockerfile` | PDF worker image: Python 3.12, TeX Live LuaLaTeX, pandoc, Inter and JetBrains Mono; runs `app.worker --once`. |
| `extractor.Dockerfile` | Import reading image: backend plus poppler; runs `manage.py process_imports --once`. |
| `agent.Dockerfile` | The import hosted agent (`agents/import_agent/`): backend, SQL system libraries and the pinned Agent Framework hosting packages; listens on port 8088. |
| `importer.Dockerfile` | The backend without the question banks; its default command is `manage.py check`; also used for every manage command run by `deploy.sh` and by the backup job. |
| `sqlserver.Dockerfile` | Local SQL Server 2022 with the full-text feature (the stock image lacks it) for `STORE_BACKEND=sql`; started with `docker compose --profile sql up -d sqlserver`. |
| `mcp.Dockerfile` | MCP server image: backend plus `requirements-mcp.txt`; runs `uvicorn mcp_server.asgi:application` on port 8001. |
| `scripts/` | `entra_redirect.sh`: adds or removes one redirect URI on the Entra app registration (described below). |

## How it works

### Prerequisites

`az login` (an account with rights on the subscription), Terraform 1.6 or newer, Node (the frontend build and the Static Web Apps CLI), `zip` and `curl`. `.env` (copied from `.env.example`) must define `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID` and `ENTRA_BACKEND_CLIENT_SECRET`; `deploy.sh` exits with a message if one is missing. `ARM_SUBSCRIPTION_ID` defaults to the current `az` subscription. Images are built in the registry with `az acr build`, so local Docker is not needed for deployment. `AUTO_APPROVE=1` skips Terraform confirmations. `IMAGE_TAG` sets the image tag; without it a timestamp is used. `up`, `data` and every manage command also need `exam_questions/` in the repository, because the importer image contains it. Copy `terraform/terraform.tfvars.example` to `terraform/terraform.tfvars` first.

### Subcommands

| Command | What it does |
|---------|--------------|
| `plan` | `terraform plan`; needs `IMAGE_TAG` (the tag already in the registry). |
| `apply` | `terraform apply`; needs `IMAGE_TAG`. |
| `up` | Full infrastructure deployment, order below. |
| `api` | Zips `backend/` (without tests and bytecode) with a build id in `exams/build_info.py`, deploys it to the Function with a remote build, and waits until `/api/health/` reports that build id. |
| `frontend` | `npm ci`, builds with the Application Insights connection string from Terraform, writes the tenant id into `staticwebapp.config.json`, deploys with `swa deploy`, waits until the site and `/api/health/` answer. |
| `static` | `api` then `frontend`. |
| `sql` | Runs `ensure_sql_users` (database users of the api, extractor and MCP identities) and `migrate` in the importer job, whose identity is the SQL admin; part of `up`; a failed first try is repeated up to four times because the admin group takes minutes to apply. |
| `sql-open`, `sql-close` | Adds or removes the firewall rule `deployer-machine` for this machine's current public IP (made with `az`, not Terraform, because the IP changes), so `upload_packages` can run locally against the deployed SQL database. |
| `agents` | Builds the import agent image, creates or updates the hosted agent `certprepper-import` through the Foundry REST API (api-version `v1`), grants its identity storage data roles and Cognitive Services OpenAI User, creates its SQL user, waits until the version is active and prints `TF_VAR_import_agent_url` for the switch to `import_runner=agent`. Needs Foundry Project Manager for the deployer (Terraform grants it; allow about 5 minutes). |
| `report` | Runs `report_exports`: PDF export states with grouped failure reasons. |
| `embed [args]` | Runs `embed_questions` (backfill or `--check` coverage of the duplicate-detection vectors). |
| `similar [args]` | Runs `similar_report` (nearest pairs, `--exam X`). |
| `images [args]` | Runs `convert_images` (pictures that are only text become Markdown; `--dry-run`, `--revert`, `--exam`, `--limit`). |
| `archive` | Runs `archive_pdfs` (copies the PDFs of existing imports to the archive). |
| `backup [args]`, `restore [args]` | Run `backup_data` or `restore_data` in the importer image. |
| `redeploy` | `up`, then `restore_data`: rebuilds the stack and restores the data. |
| `all` | `up`, then prints the site URL. |
| `destroy` | `terraform destroy`. |

### Order of `up`

```mermaid
flowchart TD
  a[terraform init] --> b{registry exists?}
  b -->|no| c[terraform apply -target registry]
  b -->|yes| d
  c --> d[az acr build: exporter, extractor, mcp]
  d --> e[build importer image with exam_questions]
  e --> f[terraform apply with IMAGE_TAG]
  f --> g[prune old image tags]
  g --> h[api: zip deploy and wait for build id]
  h --> i[frontend: build, swa deploy, wait]
```

### Details

- The manage commands go through `run_manage_command`: it reads the importer job's image and environment, then starts the job with `--command sh --args run_manage.sh` and the command in `MANAGE_ARGS`. Container Apps rejects arguments that start with a dash, so `--check` could not be passed as an argument; `backend/run_manage.sh` runs `python manage.py $MANAGE_ARGS`. The script waits up to two hours and exits non-zero when the execution fails.
- The importer image is tagged `import` and is rebuilt by each command that uses it; the exporter, extractor and MCP images use the build tag. `prune_images` keeps the three newest tags of each.
- `scripts/entra_redirect.sh add|remove <client-id> <uri>` appends or removes a single redirect URI on the shared app registration without touching the others (it reads the list, never replaces it), and turns on ID token issuance, which the Static Web App's hybrid flow needs. Terraform calls it for the Static Web App and MCP callbacks.

## Interfaces

Environment read by `deploy.sh`: `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID`, `ENTRA_BACKEND_CLIENT_SECRET`, `ARM_SUBSCRIPTION_ID`, `IMAGE_TAG`, `AUTO_APPROVE`. Usage: `deploy/deploy.sh plan|up|apply|api|frontend|static|data|edits|report|embed|similar|images|archive|backup|restore|redeploy|all|destroy`.

## Tests

None for the scripts. `deploy.sh api` and `deploy.sh frontend` check their own result against the live site; `deploy.sh plan` previews infrastructure changes.

## Gotchas

- A Function deployment can take minutes to show up and sometimes never does: a plain single zip upload works; extras around the upload (appending to the zip, changing app settings or restarting) broke it. `api` retries the upload up to three times and decides by the build id the live health endpoint reports. The CLI's own follow-up check needs a host key and may fail although the package was deployed; the script tolerates that.
- Flex Consumption keeps no deployment logs, so enable Application Insights (Terraform does) to see failures. Cold starts apply to the API.
- A job start with `--command` or `--args` is ignored unless `--image` is given too, and an override replaces the job's whole environment (including `DJANGO_SECRET_KEY`), so `run_manage_command` passes the image and environment along.
- Job logs vanish when the replica ends and are not in Log Analytics; read them with `az containerapp job logs show` while it runs.
- Embedding messages and imports share one queue, one worker run per message: a bulk operation must embed in batches, never one message per question.
- Terraform state is local and contains secrets; storage accepts only Entra tokens, so a dev machine needs `az login` and a data role, or runs commands through the importer job.
- The Azure management API from some networks resets connections now and then; rerun `deploy.sh apply` (with `IMAGE_TAG`) instead of rebuilding.
- Static Web Apps limits an API request to 45 seconds, which is why uploads travel in pieces and commit, bulk and rebuild work is queued.
- The full weekly PDF rebuild (about 675 PDFs) can pass the Container Apps free grant.
- **A new subscription needs a new state.** The local Terraform state lists the resources of the subscription it was created in. Use a workspace for another one (`terraform -chdir=deploy/terraform workspace new <name>`, then `TF_WORKSPACE=<name> deploy/deploy.sh up`); the old state stays untouched. `az account set` chooses the subscription, because the script reads it from `az account show`.
- **On a brand-new Static Web App the API check in `deploy.sh api` cannot pass.** It reads `/api/health/` through the site, and a site with no content answers 404 even though the Function is running. Run `deploy.sh frontend` instead (it deploys the app and then checks both); the `api` step's zip upload itself works.
- **Model quotas are per subscription and model.** Check them with `az cognitiveservices usage list -l <region>` before an apply: the Terra (`pdf`) deployment is set to 1000K tokens a minute and the Luna (`assistant`) one to 250K, the limits of the subscription it was written for. A deployment asking for more than the quota fails the apply.
- **After importing, embed.** Pictures are read as text by the import pipeline itself; `deploy.sh images` is only for banks loaded without it. `deploy.sh images --dry-run` shows what the Terra model would convert; `deploy.sh images` converts. Because one importer job reads 6 pictures at a time, a full run is faster as several jobs started with `az containerapp job start` over groups of exams (about 220 picture calls a minute with six jobs). `deploy.sh embed` then fills in what is missing. Importing many exams in parallel with the model service switched off is much faster than with it on, because the embeddings model rate-limits (429) quickly.
- **The bank is not in an image.** Packages are loaded from your own machine: set `STORE_BACKEND=sql`, `SQL_HOST`, `SQL_DATABASE`, `SQL_AUTH=password`-less Entra access (`SQL_EXTRA_PARAMS=Authentication=ActiveDirectoryDefault;Encrypt=yes`, your account is in the SQL admin group and needs a temporary firewall rule for your IP) and `STORAGE_ACCOUNT_NAME` (you need the blob, queue and table data roles on the account), then run `manage.py upload_packages exam_questions --auto-approve --no-match --max-parallel 3`. It queues one import job per package; the import workers do the work and show as jobs in the app. A full load calls the model for pictures, the completeness check and the area stage, so budget about an hour for 130 exams with several workers and watch the Foundry quota.
- Set `scheduled_jobs = false` in `terraform.tfvars` for a temporary deployment, so no weekly rebuild or backup job is created.
