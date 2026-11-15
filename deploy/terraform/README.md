# Terraform

## Purpose

The infrastructure of the Azure deployment as code: one resource group, `rg-certprepper` by default, with a Static Web App (frontend and sign-in), a Flex Consumption Function running the Django API, a storage account reachable only with Entra identities, Container Apps jobs and an app for background work, an AI Foundry account, a Key Vault, a registry, monitoring and a budget alert. There is no virtual network. Run it through `deploy/deploy.sh` (see the [deploy README](../README.md)); calling `terraform` by hand needs the same environment variables.

## Where it fits

`deploy.sh` exports `TF_VAR_entra_client_id`, `TF_VAR_entra_client_secret`, `TF_VAR_entra_tenant_id` and `TF_VAR_image_tag` and runs `terraform -chdir=deploy/terraform`. Terraform builds the infrastructure; the code and images are put there by `deploy.sh` (`az acr build`, zip deploy, `swa deploy`). The tracked files besides `*.tf` are `.terraform.lock.hcl` (provider versions) and `terraform.tfvars.example`; copy the example to `terraform.tfvars`, which is git-ignored together with the local state (`terraform.tfstate*`, which contains secrets).

```mermaid
flowchart TD
  swa[Static Web App] -->|linked backend| func[Flex Function: Django API]
  func --> st[(Storage: tables, blobs, queues)]
  func --> kv[Key Vault]
  func --> ai[AI Foundry]
  func -->|queues| st
  st -->|queue triggers| jobs[Container Apps jobs: pdf, extract]
  mcp[MCP Container App] --> st
  reg[Registry] -.images.-> jobs
  reg -.-> mcp
```

## Files

| File | What it does |
|------|--------------|
| `main.tf` | Resource group, random suffix for names, Django secret key, shared locals and tags. |
| `versions.tf` | Terraform version, providers (azurerm, azapi, random) and the azurerm provider settings. |
| `variables.tf` | Input variables with defaults and descriptions. |
| `outputs.tf` | Values `deploy.sh` reads (names, URLs, deployment token) and prints. |
| `storage.tf` | Storage account (blob versioning and 14-day soft delete), tables, containers, the queues (one `for_each`), the retention and old-version rules and the API and jobs data roles. |
| `roles.tf` | `local.role_grants` and the one `azurerm_role_assignment.grants` that creates them (registry pull, Key Vault, Foundry project, deployer storage and Application Insights, OpenAI User), with the `moved` blocks of the old addresses. |
| `api.tf` | Static Web App, Function plan and app, the API identity, the link between them. |
| `entra.tf` | Adds the Static Web App's and the MCP app's callbacks to the Entra app registration (`terraform_data.entra_redirects`, one `for_each`). |
| `keyvault.tf` | Key Vault and the secrets (the roles are in `roles.tf`). |
| `registry.tf` | Container registry (the pull roles are in `roles.tf`). |
| `jobs.tf` | Container Apps environment, the jobs identity, the PDF worker, the weekly rebuild job (only when `scheduled_jobs` is true; the backup job no longer depends on it) and the importer job. |
| `agent.tf` | The Application Insights connection of the Foundry project (turns on Traces and Monitor, and injects the connection string into new agent versions); the roles around the hosted agents (AcrPull for the project identity, Foundry Agent Consumer, Foundry Project Manager, the deployer's storage and monitoring roles) are in `roles.tf` (the agents themselves are created by `deploy.sh agents`). |
| `mcp.tf` | The MCP server Container App and its identity and roles (its sign-in callback is in `entra.tf`). |
| `backup.tf` | The weekly backup job and the event-triggered backup-request job (both when `backup_enabled` is true, the default) and the jobs and API identities' access to another or the created backup account. |
| `backup_account.tf` | Optional separate backup account (`create_backup_account`): shared key off, versioning, 30-day soft delete, GRS or ZRS, container `backups`, the `age-backups` lifecycle policy, deployer read role. |
| `foundry.tf` | AI Foundry account (local keys off), project, three model deployments (the OpenAI User roles are in `roles.tf`). |
| `monitoring.tf` | Log Analytics workspace and Application Insights. |

## How it works

Names get a five-character random suffix (`main.tf`), which is why resource names differ per deployment.

- `main.tf`: the resource group (`var.resource_group_name`, region `var.location`), the suffix, a generated Django secret key and the tags (`project = certprepper` plus `var.extra_tags`, which declare the tags a subscription policy adds so plans stay quiet).
- `versions.tf`: azurerm 4, azapi 2, random 3.6. `storage_use_azuread = true` because shared keys are off, so data-plane reads need Entra.
- `storage.tf`: the account has shared-key access off and no public blobs. Tables and queues are created with `azapi` through the management API (so Terraform needs no data-plane access): the question and user tables, imports, MCP OAuth tables, `exports`, `progress`, `attempts`, `flags`, `embeddings`; table `backuprequests`; queues `export-requests`, `backup-requests`, `import-jobs`, `import-commit` and `import-embed`; containers `media`, `uploads`, `exports`, `function-packages`, `imports`, `backups`. A management policy (`imports`) deletes blobs under `imports/` 14 days after modification and ages backup archives (rule `age-backups`, below). Roles: the API identity owns blobs and writes queues and tables; the jobs identity writes tables, blobs and queues.
- `api.tf`: Static Web App Standard (custom Entra sign-in with the client id and secret as app settings), a Linux Flex Consumption plan (`FC1`) and a Python 3.11 Function whose app settings carry the storage account name, the Foundry endpoint and deployment names, and Key Vault references for secrets. `AUTH_MODE` is `swa`. `maximum_instance_count` is `var.function_max_instances`. The Function is linked as the Static Web App's backend by `azurerm_static_web_app_function_app_registration`, so the browser reaches `/api` through the Static Web App.
- `entra.tf`: runs `deploy/scripts/entra_redirect.sh` to append the callbacks `https://<swa host>/.auth/login/aad/callback` and `<mcp url>/oauth/callback` to the shared app registration and removes them on destroy; it never replaces the list.
- `keyvault.tf`: RBAC-based vault; secrets `django-secret-key`, `export-service-token` and `entra-client-secret` (no Foundry key: every caller uses its identity). The deployer is Secrets Officer, the API, jobs and MCP identities are Secrets Users.
- `registry.tf`: Basic registry without admin user.
- `roles.tf`: every role assignment that does not depend on the Function or the MCP app, as one map. The API's Key Vault role (`api_secrets` in `api.tf`) and the MCP roles (`mcp.tf`) stay apart because they need the function app or container app, and the jobs and secrets use `depends_on = [azurerm_role_assignment.grants]`.
- `jobs.tf`: a Container Apps environment and the `jobs` identity. The PDF worker (`azapi`, because the queue scale rule must use the identity; 1 vCPU, 2 GiB, 1 h timeout, 0 to 2 executions, one per queued message), the weekly job (cron `0 2 * * 0`, runs `app.weekly`), and the manual importer job (runs `import_exams`, also used by `deploy.sh` for the manage commands).
- `mcp.tf`: Container App (0.5 vCPU, 1 GiB, scale 0 to 3) with external ingress and its identity (tables, read access to `media` and `uploads`, secrets, pull).
- `backup.tf`: weekly job (`var.backup_enabled`, default true, independent of `scheduled_jobs`; `var.backup_schedule`, default Saturday 03:00 UTC) running `backup_data` from the importer image; with `var.backup_storage_account_id` (or the account below) the backups go to another account and the jobs identity gets blob write access there.
- `backup.tf` also holds `job-certprepper-backup-request-<suffix>` (`azapi_resource.backup_request`, same pattern as the PDF worker): an event-triggered job running `python manage.py run_backup_request --once` from the importer image with the weekly job's environment, scaled by an `azure-queue` rule on `backup-requests` (queueLength 1, jobs identity, 0 to 1 executions, polling 30 s, replica timeout 3600, no retry). Admins queue requests through `POST /api/admin/backups/`. The jobs identity already has queue and table roles on the account (`storage.tf`) and Contributor on a remote backup account (`backup_remote`); the API identity gets Storage Blob Data Contributor on a remote backup account (`backup_remote_api`) to list, download and delete backups, and `api_blobs` covers the main account. The Function app gets `BACKUP_SCHEDULE_TEXT` ("Saturdays at 03:00 UTC" for the default cron, else the cron text) and, with a remote account, `BACKUP_STORAGE_ACCOUNT_NAME`. Applying adds the queue, the table, the job, and the role when a remote account is set; the Function app setting changes in place.
- `backup_account.tf`: with `create_backup_account = true` a separate account `certprepperbk<suffix>` (shared key off, versioning, 30-day soft delete, `backup_account_replication` GRS by default or ZRS, private container `backups`) plus Storage Blob Data Reader for the deployer; the jobs identity's Contributor role is `backup_remote`. Setting `backup_storage_account_id` too fails a precondition. Applying adds: the backup job (when none exists), the account, its container and two role assignments, and the deployer's read role on this account's `backups` container (`roles.tf`, `deployer_backups_read`).
- `foundry.tf`: an AIServices account with a project and three deployments: `embeddings` (text-embedding-3-small), `pdf` (gpt-6.1-terra) and `assistant` (gpt-6-luna), all `GlobalStandard`, billed per token. They are chained with `depends_on` because the resource accepts one change at a time.
- `monitoring.tf`: Log Analytics (30 days, 0.1 GB per day cap) and Application Insights for the Function; the connection string is also built into the frontend.

## Interfaces

Variables: `backup_cool_after_days`, `backup_archive_after_days`, `backup_delete_after_days`, `backup_enabled` (weekly backup job, default true), `create_backup_account`, `backup_account_replication` (GRS or ZRS), `backup_storage_account_id`, `location`, `resource_group_name`, `entra_client_id`, `entra_client_secret` (sensitive), `entra_tenant_id`, `entra_admin_emails`, `entra_admin_oids` (object ids; when set they replace the weaker match by email), `image_tag`, `function_max_instances`, `import_agent_url` (empty switches the import dispatchers off), `verify_agent_url` (empty switches the verifier dispatcher off), outputs `foundry_account_name` and `foundry_project_name` (for `deploy.sh agents`), `function_always_ready` (default 0; each always-ready HTTP instance is billed for its 2 GB around the clock with no free grant, the baseline rate is below the on-demand $0.000026 per GB-s), `extra_tags`, `backup_storage_account_id`, `backup_schedule`, `scheduled_jobs` (false removes the weekly rebuild and backup jobs, for a temporary deployment; the `weekly_job_name` and `backup_job_name` outputs are then empty). Outputs (read by `deploy.sh`): `resource_group_name`, `site_url`, `static_web_app_name`, `static_web_deployment_token`, `function_app_name`, `worker_job_name`, `weekly_job_name`, `importer_job_name`, `registry_name`, `storage_account_name`, `key_vault_name`, `foundry_endpoint`, `foundry_deployments`, `appinsights_connection_string`, `backup_job_name`, `backup_location`, `mcp_url`.

## Tests

There are no automated tests; `deploy.sh plan` (with `IMAGE_TAG` set) shows what a change would do before `apply`.

## Backup lifecycle

Rule `age-backups` (in `azurerm_storage_management_policy.imports` of `storage.tf`, and in `azurerm_storage_management_policy.backup` of `backup_account.tf` when `create_backup_account`) applies to block blobs with prefix `backups/certprepper-` (the archives `certprepper-<stamp>.zip` in container `backups`), counted from the last modification: Cool after `backup_cool_after_days` (default 30), Archive after `backup_archive_after_days` (default 90), delete after `backup_delete_after_days` (default 365). `0` disables a step. Azure runs policies about once a day. The app reads Hot, Cool and Cold blobs; an Archive blob cannot be downloaded or restored until it is rehydrated (`az storage blob set-tier --tier Hot`, hours), and the app says so. The delete step is independent of the app's own `keep` pruning, and an archive missing for any reason breaks nothing. With `create_backup_account` the account also has 30-day soft delete (and versioning), so an archive deleted by hand is recoverable in that time.

## Gotchas

- `image_tag` must be the tag the jobs actually run: a plan with the default `latest` rolls the job images back. `deploy.sh plan` and `apply` therefore require `IMAGE_TAG`; find it with `az containerapp job show ... --query properties.template.containers[0].image`.
- The subscription adds tags (`createdBy`, `env`, `owner`) to every resource; declare them in `extra_tags` in `terraform.tfvars`, or every plan shows harmless changes.
- Foundry accepts one change at a time, hence the chained `depends_on`. The account has `local_auth_enabled = false`: the Function, the importer job and the hosted agents all call the models with their identity (`FOUNDRY_AUTH=entra`, role Cognitive Services OpenAI User); a local stack outside Azure keeps using the fake model or `az login` with `FOUNDRY_AUTH=entra`.
- The MCP identity holds `Storage Table Data Contributor` on the whole account (it writes progress and OAuth state); narrowing it by role condition was not tried because a wrong condition would stop commits.
- The jobs' scale rules and the MCP app are defined with `azapi` because `azurerm` cannot express identity-based queue scaling.
- The state is local and holds secrets; never commit it and never paste it into notes. Static Web Apps limits API requests to 45 s and needs the Standard plan for the linked backend and custom sign-in.
