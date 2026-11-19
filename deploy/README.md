# Deploy

## Purpose

Everything needed to put CertPrepper on Azure and to run maintenance jobs against the deployed data: the `deploy.sh` command, the Dockerfiles of the images that run as Container Apps jobs and the MCP app, a helper script for the Entra app registration, and the Terraform that describes the Azure resources (it has its own [README](terraform/README.md)).

## Where it fits

The Azure layout: a Static Web App serves the frontend and signs people in with Entra ID, and links to a Flex Consumption Function that runs the Django API. Data lives in one storage account that accepts only Entra identities (tables for data, blobs for images, uploads, PDFs and backups, queues for work). Container Apps jobs do background work (imports and question checks run as Foundry hosted agents instead): PDFs (exporter image), maintenance commands (importer image), weekly PDF rebuild, weekly backup and backups requested by admins in the app (a queue-triggered job). An MCP server runs as a Container App. All of it is in one resource group.

```mermaid
flowchart LR
  user[Browser] --> swa[Static Web App]
  swa -->|/api| func[Function: Django]
  func --> st[(Storage account)]
  func -->|queue| st
  st -->|queue trigger| pdf[PDF job: exporter image]
  st -->|queue trigger via Function| agent[Import and verify agents: Foundry]
  imp[Importer job: importer image] --> st
  mcp[MCP app] --> st
  func --> ai[AI Foundry]
  agent --> ai
```

## Files

| File | What it does |
|------|--------------|
| `deploy.sh` | The deployment command; subcommands below. Loads `.env`, checks the `ENTRA_*` values, sets the `TF_VAR_*` variables and runs Terraform, `az` (image builds in the registry, Function and job calls), npm and the Static Web Apps CLI. |
| `data.sh` | Manage commands in the importer job (`run_manage_command`, `run_import_job`, `build_importer`) and the backup steps built on them: `snapshot`, `snapshot_before_change`, `restore_check`, `bank_export`, and the `BANK` choice (`deployment_is_fresh`, `bank_choice`, `load_bank`; `load_bank` lists the `certprepper-<stamp>.zip` blobs of the backup container to find the newest or check a named one). |
| `lib.sh` | Helpers `deploy.sh` sources: `acr_build` (copies the named folders and a Dockerfile to a temporary context and runs `az acr build`), `poll tries seconds command...` (retry loop; status 1 from the command means retry, any other status stops), `page_has url pattern`, and the temporary-folder cleanup. |
| `tests/` | `test_lib.sh` runs the `lib.sh` helpers and `test_data.sh` the `data.sh` steps, against stub `az`, `curl`, `terraform`, `python3` and `sleep` commands that record their arguments. |
| `exporter.Dockerfile` | PDF worker image: Python 3.12, TeX Live LuaLaTeX, pandoc, Inter and JetBrains Mono; runs `app.worker --once`. |
| `agent.Dockerfile` | The model-driven hosted agents (`agents/import_agent/`, `agents/verify_agent/`, chosen by the build argument `AGENT`): backend, `agents/common`, poppler and the pinned Agent Framework hosting packages; listens on port 8088. |
| `importer.Dockerfile` | The backend without the question banks; its default command is `manage.py check`; also used for every manage command run by `deploy.sh` and by the backup job. |
| `mcp.Dockerfile` | MCP server image: backend plus `requirements-mcp.txt`; runs `uvicorn mcp_server.asgi:application` on port 8001. |
| `scripts/` | `entra_redirect.sh`: adds or removes one redirect URI on the Entra app registration (described below). |

## How it works

### Prerequisites

`az login` (an account with rights on the subscription), Terraform 1.6 or newer, Node (the frontend build and the Static Web Apps CLI), `zip` and `curl`. `.env` (copied from `.env.example`) must define `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID` and `ENTRA_BACKEND_CLIENT_SECRET`; `deploy.sh` exits with a message if one is missing. `ARM_SUBSCRIPTION_ID` defaults to the current `az` subscription. Images are built in the registry with `az acr build`, so local Docker is not needed for deployment. `AUTO_APPROVE=1` skips Terraform confirmations. `IMAGE_TAG` sets the image tag; without it a timestamp is used. Copy `terraform/terraform.tfvars.example` to `terraform/terraform.tfvars` first.

### Subcommands

| Command | What it does |
|---------|--------------|
| `plan` | `terraform plan`; needs `IMAGE_TAG` (the tag already in the registry). |
| `apply` | `terraform apply`; needs `IMAGE_TAG`. |
| `up` | Full infrastructure deployment, order below; takes a snapshot first when the importer job already exists (`SKIP_SNAPSHOT=1` skips it, a failed snapshot stops `up`). |
| `api` | Zips `backend/` (without tests and bytecode) with a build id in `exams/build_info.py`, deploys it to the Function with a remote build, and waits until `/api/health/` reports that build id. |
| `frontend` | `npm ci`, builds with the Application Insights connection string from Terraform, writes the tenant id into `staticwebapp.config.json`, deploys with `swa deploy`, waits until the site and `/api/health/` answer. |
| `static` | `api` then `frontend`. |
| `agents [import|verify]` | Builds the agent image (both without an argument), creates or updates the hosted agent (`certprepper-import`, `certprepper-verify`) through the Foundry REST API (api-version `v1`), grants its identity the storage data roles and Cognitive Services OpenAI User, waits until the version is active and prints the `TF_VAR_<kind>_agent_url` value (and for import `TF_VAR_import_runner=agent`) for the next apply. Needs Foundry Project Manager for the deployer (Terraform grants it; allow about 5 minutes). |
| `report` | Runs `report_exports`: PDF export states with grouped failure reasons. |
| `embed [args]` | Runs `embed_questions` (backfill or `--check` coverage of the duplicate-detection vectors). |
| `similar [args]` | Runs `similar_report` (nearest pairs, `--exam X`). |
| `images [args]` | Runs `convert_images` (pictures that are only text become Markdown; `--dry-run`, `--revert`, `--exam`, `--limit`). |
| `archive` | Runs `archive_pdfs` (copies the PDFs of existing imports to the archive). |
| `backup [args]`, `restore [args]` | Run `backup_data` or `restore_data` in the importer image. |
| `snapshot` | `backup_data` in the importer job, then `restore_data --verify` (reads the newest backup completely, writes nothing); fails loudly when either fails. |
| `restore-check [stamp]` | `restore_data --verify` for the latest or the named backup. |
| `bank-export [dir] [args]` | Runs `manage.py export_packages` on your machine (needs Python with `backend/requirements.txt` and the blob and table data roles); `STORAGE_ACCOUNT_NAME` defaults to the Terraform output. `dir` defaults to `exam_questions_backup`; the other arguments (`--exam`, `--provider`, `--zip`, `--only-verified`, `--include-retired`) go to the command. Without Django it prints the command to run. |
| `redeploy [restore_data args]` | `up` with `BANK=latest` unless `BANK` is set: rebuilds the stack and restores the newest backup (see below). |
| `all` | `up`, then prints the site URL. |
| `destroy` | `terraform destroy`. |

### The question bank on `up` and `redeploy`

`BANK` says what happens to the data after the apply and the code deployment; `up` prints the choice before it starts.

| `BANK` | Effect |
|---|---|
| `latest` | Restores the newest backup of `backup_location` with `restore_data` (no `--overwrite`: a system that holds data refuses; extra arguments to `redeploy` go to `restore_data`). Default for `redeploy` and for `up` on a fresh deployment (no importer job in the Terraform state before the apply). With no archive in the container it says so and leaves the instance empty. |
| `<stamp>` such as `20261103T020000Z` | Restores `certprepper-<stamp>.zip`; fails with "Backup <stamp> does not exist" when that archive is not in the container (for example deleted). |
| `packages:<dir>` | `upload_packages <dir> --auto-approve --no-match --max-parallel 3` from your machine (like `bank-export`, needs Python with the backend requirements and the data roles); the import agent then processes the packages. |
| `none` | No bank. Default for `up` on an existing deployment, which keeps its data (it only snapshots first). |

### Order of `up`

```mermaid
flowchart TD
  a[terraform init] --> b{registry exists?}
  b -->|no| c[terraform apply -target registry]
  b -->|yes| d
  c --> d[az acr build: exporter, mcp]
  d --> e[build maintenance importer image]
  e --> f[terraform apply with IMAGE_TAG]
  f --> g[prune old image tags]
  g --> h[api: zip deploy and wait for build id]
  h --> i[frontend: build, swa deploy, wait]
```

### Details

- `export_packages` writes to a local folder only, and a job cannot hand a folder to your machine, so `bank-export` runs on the owner's machine like `upload_packages` does; there is no job-side export.
- The manage commands go through `run_manage_command`: it reads the importer job's image and environment, then starts the job with `--command sh --args run_manage.sh` and the command in `MANAGE_ARGS`. Container Apps rejects arguments that start with a dash, so `--check` could not be passed as an argument; `backend/run_manage.sh` runs `python manage.py $MANAGE_ARGS`. The script waits up to two hours and exits non-zero when the execution fails.
- The importer image is tagged `import` and is rebuilt by each command that uses it; the exporter and MCP images use the build tag. `prune_images` keeps the three newest tags of each.
- `scripts/entra_redirect.sh add|remove <client-id> <uri>` appends or removes a single redirect URI on the shared app registration without touching the others (it reads the list, never replaces it), and turns on ID token issuance, which the Static Web App's hybrid flow needs. Terraform calls it for the Static Web App and MCP callbacks.

## Interfaces

Environment read by `deploy.sh`: `ENTRA_TENANT_ID`, `ENTRA_BACKEND_CLIENT_ID`, `ENTRA_BACKEND_CLIENT_SECRET`, `ARM_SUBSCRIPTION_ID`, `IMAGE_TAG`, `AUTO_APPROVE`, `SKIP_SNAPSHOT`, `PYTHON` (interpreter for `bank-export` and `BANK=packages:`), `BANK`, `BANK_ARGS` (set by `redeploy`). Usage: `deploy/deploy.sh plan|up|apply|api|frontend|static|agents|report|embed|similar|images|archive|backup|restore|snapshot|restore-check|bank-export|redeploy|all|destroy`.

## Tests

`bash deploy/tests/test_lib.sh` checks the `lib.sh` helpers and `bash deploy/tests/test_data.sh` the snapshot, restore-check, bank-export and `BANK` steps, with stub `az`, `curl`, `terraform`, `python3` and `sleep` (nothing touches Azure); `deploy.sh` itself has no test. `deploy.sh api` and `deploy.sh frontend` check their own result against the live site; `deploy.sh plan` previews infrastructure changes.

## Gotchas

- A Function deployment can take minutes to show up and sometimes never does: a plain single zip upload works; extras around the upload (appending to the zip, changing app settings or restarting) broke it. `api` retries the upload up to three times and decides by the build id the live health endpoint reports. The CLI's own follow-up check needs a host key and may fail although the package was deployed; the script tolerates that.
- Flex Consumption keeps no deployment logs, so enable Application Insights (Terraform does) to see failures. Cold starts apply to the API.
- A job start with `--command` or `--args` is ignored unless `--image` is given too, and an override replaces the job's whole environment (including `DJANGO_SECRET_KEY`), so `run_manage_command` passes the image and environment along.
- Job logs vanish when the replica ends and are not in Log Analytics; read them with `az containerapp job logs show` while it runs.
- Embedding messages and imports share one queue, one worker run per message: a bulk operation must embed in batches, never one message per question.
- Terraform state is local and contains secrets; storage accepts only Entra tokens, so a dev machine needs `az login` and a data role, or runs commands through the importer job.
- The Azure management API from some networks resets connections now and then; rerun `deploy.sh apply` (with `IMAGE_TAG`) instead of rebuilding.
- Static Web Apps limits an API request to 45 seconds, which is why uploads travel in pieces and commit, bulk and rebuild work is queued.
- The weekly PDF job rebuilds only missing, outdated and failed PDFs; a full rebuild (about 675 PDFs) can pass the Container Apps free grant.
- **A new subscription needs a new state.** The local Terraform state lists the resources of the subscription it was created in. Use a workspace for another one (`terraform -chdir=deploy/terraform workspace new <name>`, then `TF_WORKSPACE=<name> deploy/deploy.sh up`); the old state stays untouched. `az account set` chooses the subscription, because the script reads it from `az account show`.
- **A stray `AzureWebJobsStorage` setting silences the queue triggers.** The Function app can end up with an `AzureWebJobsStorage` connection string with an empty account key (shared keys are off) next to the identity-based `AzureWebJobsStorage__*` settings; it wins, the host reports `webjobs.storage` as unhealthy with `AuthenticationFailed`, and no queue trigger fires while the HTTP API still works. `deploy.sh` removes it after `up`, `apply` and `api` (`drop_stray_webjobs_setting`); an apply that ran with `-refresh=false` from stale state brought it back once.
- **On a brand-new Static Web App the API check in `deploy.sh api` cannot pass.** It reads `/api/health/` through the site, and a site with no content answers 404 even though the Function is running. Run `deploy.sh frontend` instead (it deploys the app and then checks both); the `api` step's zip upload itself works.
- **Model quotas are per subscription and model.** Check them with `az cognitiveservices usage list -l <region>` before an apply: the Terra (`pdf`) deployment is set to 1000K tokens a minute and the Luna (`assistant`) one to 250K, the limits of the subscription it was written for. A deployment asking for more than the quota fails the apply.
- **After importing, embed.** Pictures are read as text by the import pipeline itself; `deploy.sh images` is only for banks loaded without it. `deploy.sh images --dry-run` shows what the Terra model would convert; `deploy.sh images` converts. Because one importer job reads 6 pictures at a time, a full run is faster as several jobs started with `az containerapp job start` over groups of exams (about 220 picture calls a minute with six jobs). `deploy.sh embed` then fills in what is missing. Importing many exams in parallel with the model service switched off is much faster than with it on, because the embeddings model rate-limits (429) quickly.
- **The bank is not in an image.** Packages are loaded from your own machine: set `STORAGE_ACCOUNT_NAME` (you need the blob, queue and table data roles on the account), then run `manage.py upload_packages exam_questions --auto-approve --no-match --max-parallel 3`. It queues one import job per package; the import agent does the work and the jobs show in the app. A full load calls the model for pictures, the completeness check and the area stage, so watch the Foundry quota.
- Set `scheduled_jobs = false` in `terraform.tfvars` for a temporary deployment, so no weekly PDF rebuild is created; the weekly backup job stays unless `backup_enabled = false`.

## Backups

The weekly backup job (`backup_enabled`), `snapshot`, `restore-check` and `bank-export` are described above; what a backup holds, where it lives and how to recover a new instance, the bank only or one exam is in [`docs/runbook-recovery.md`](../docs/runbook-recovery.md).
