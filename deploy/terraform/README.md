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
| `sql.tf` | Azure SQL: an Entra admin group (the jobs identity and the deployer), the server in `var.sql_location` (Sweden Central, Entra-only, TLS 1.2), the serverless database through `azapi` (free offer by default: `GP_S_Gen5_1`, 0.5 vCore minimum, 15-minute auto-pause fixed, local backup redundancy), the "allow Azure services" firewall rule, and `local.sql_environment` (`STORE_BACKEND`, `SQL_HOST`, `SQL_DATABASE`, `SQL_AUTH=msi`) that the Function, importer, extractor, MCP and backup get. |
| `storage.tf` | Storage account, tables, containers, queues, the retention rule and the data roles. |
| `api.tf` | Static Web App, Function plan and app, the API identity, the link between them. |
| `entra.tf` | Adds the Static Web App's sign-in callback to the Entra app registration. |
| `keyvault.tf` | Key Vault, its roles and the secrets. |
| `registry.tf` | Container registry and the jobs' pull role. |
| `jobs.tf` | Container Apps environment, the jobs identity, the PDF worker, the weekly rebuild job (only when `scheduled_jobs` is true) and the importer job. |
| `agent.tf` | Roles around the import hosted agent: AcrPull for the Foundry project identity, Foundry Agent Consumer for the API identity, the Application Insights connection of the Foundry project (turns on Traces and Monitor, and injects the connection string into new agent versions), Monitoring Reader and Log Analytics Reader on Application Insights for the deployer, Foundry Project Manager and the storage data roles for the deployer (`upload_packages` runs on the deployer's machine; the agent itself is created by `deploy.sh agents`). |
| `extractor.tf` | The import extractor job (absent when `import_runner` is `agent`) and its own identity. |
| `mcp.tf` | The MCP server Container App, its identity and its sign-in callback. |
| `backup.tf` | The weekly backup job (only when `scheduled_jobs` is true) and optional access to another storage account. |
| `foundry.tf` | AI Foundry account, project and three model deployments. |
| `monitoring.tf` | Log Analytics workspace and Application Insights. |

## How it works

Names get a five-character random suffix (`main.tf`), which is why resource names differ per deployment.

- `main.tf`: the resource group (`var.resource_group_name`, region `var.location`), the suffix, a generated Django secret key and the tags (`project = certprepper` plus `var.extra_tags`, which declare the tags a subscription policy adds so plans stay quiet).
- `versions.tf`: azurerm 4, azapi 2, random 3.6. `storage_use_azuread = true` because shared keys are off, so data-plane reads need Entra.
- `storage.tf`: the account has shared-key access off and no public blobs. Tables and queues are created with `azapi` through the management API (so Terraform needs no data-plane access): the question and user tables, imports, MCP OAuth tables, `exports`, `progress`, `attempts`, `flags`, `embeddings`; queues `export-requests` and `import-requests`; containers `media`, `uploads`, `exports`, `function-packages`, `imports`, `backups`. A management policy deletes blobs under `imports/` 14 days after modification. Roles: the API identity owns blobs and writes queues and tables; the jobs identity writes tables, blobs and queues.
- `api.tf`: Static Web App Standard (custom Entra sign-in with the client id and secret as app settings), a Linux Flex Consumption plan (`FC1`) and a Python 3.11 Function whose app settings carry the storage account name, the Foundry endpoint and deployment names, and Key Vault references for secrets. `AUTH_MODE` is `swa`. `maximum_instance_count` is `var.function_max_instances`. The Function is linked as the Static Web App's backend by `azurerm_static_web_app_function_app_registration`, so the browser reaches `/api` through the Static Web App.
- `entra.tf`: runs `deploy/scripts/entra_redirect.sh` to append the callback `https://<swa host>/.auth/login/aad/callback` to the shared app registration and removes it on destroy; it never replaces the list.
- `keyvault.tf`: RBAC-based vault; secrets `django-secret-key`, `export-service-token`, `foundry-api-key` and `entra-client-secret`. The deployer is Secrets Officer, the API, jobs and MCP identities are Secrets Users.
- `registry.tf`: Basic registry without admin user; the jobs identity may pull.
- `jobs.tf`: a Container Apps environment and the `jobs` identity. The PDF worker (`azapi`, because the queue scale rule must use the identity; 1 vCPU, 2 GiB, 1 h timeout, 0 to 2 executions, one per queued message), the weekly job (cron `0 2 * * 0`, runs `app.weekly`), and the manual importer job (runs `import_exams`, also used by `deploy.sh` for the manage commands).
- `extractor.tf`: queue-triggered job with its own identity so untrusted PDFs are read with narrow rights: the `imports` and `uploads` containers, the import queue, tables, the Foundry key secret and image pulls. 2 vCPU, 4 GiB, 6 h timeout, up to 3 at once.
- `mcp.tf`: Container App (0.5 vCPU, 1 GiB, scale 0 to 3) with external ingress, its identity (tables, read access to `media` and `uploads`, secrets, pull) and the OAuth callback appended to the app registration.
- `backup.tf`: weekly job (`var.backup_schedule`, default Saturday 03:00 UTC) running `backup_data` from the importer image; with `var.backup_storage_account_id` the backups go to another account and the jobs identity gets blob write access there.
- `foundry.tf`: an AIServices account with a project and three deployments: `embeddings` (text-embedding-3-small), `pdf` (gpt-6.1-terra) and `assistant` (gpt-6-luna), all `GlobalStandard`, billed per token. They are chained with `depends_on` because the resource accepts one change at a time.
- `monitoring.tf`: Log Analytics (30 days, 0.1 GB per day cap) and Application Insights for the Function; the connection string is also built into the frontend.

## Interfaces

Variables: `location`, `resource_group_name`, `entra_client_id`, `entra_client_secret` (sensitive), `entra_tenant_id`, `entra_admin_emails`, `image_tag`, `function_max_instances`, `store_backend` (`sql` default or `table`), `sql_location`, `sql_free_tier` (default true: 100,000 vCore seconds and 32 GB a month), `sql_free_exhaustion` (`AutoPause` default: unreachable until next month; `BillOverUsage` bills the excess and cannot be undone), `sql_auto_pause_minutes` (-1 never pauses; paid database only), `import_runner` (`extractor` default or `agent`: the other one is switched off), `import_agent_url`, outputs `foundry_account_name` and `foundry_project_name` (for `deploy.sh agents`), `import_workers` (most extractor executions at once), `function_always_ready` (default 0; each always-ready HTTP instance is billed for its 2 GB around the clock with no free grant, the baseline rate is below the on-demand $0.000026 per GB-s), `extra_tags`, `backup_storage_account_id`, `backup_schedule`, `scheduled_jobs` (false removes the weekly rebuild and backup jobs, for a temporary deployment; the `weekly_job_name` and `backup_job_name` outputs are then empty). Outputs (read by `deploy.sh`): `resource_group_name`, `site_url`, `static_web_app_name`, `static_web_deployment_token`, `function_app_name`, `worker_job_name`, `weekly_job_name`, `importer_job_name`, `registry_name`, `storage_account_name`, `key_vault_name`, `foundry_endpoint`, `foundry_deployments`, `appinsights_connection_string`, `backup_job_name`, `backup_location`, `mcp_url`, `sql_server_name`, `sql_database_name`, `sql_users` (the `name:client-id:role` specs for `manage.py ensure_sql_users`).

## Tests

There are no automated tests; `deploy.sh plan` (with `IMAGE_TAG` set) shows what a change would do before `apply`.

## Gotchas

- `image_tag` must be the tag the jobs actually run: a plan with the default `latest` rolls the job images back. `deploy.sh plan` and `apply` therefore require `IMAGE_TAG`; find it with `az containerapp job show ... --query properties.template.containers[0].image`.
- The subscription adds tags (`createdBy`, `env`, `owner`) to every resource; declare them in `extra_tags` in `terraform.tfvars`, or every plan shows harmless changes.
- Foundry accepts one change at a time, hence the chained `depends_on`. Calls use the API key (`local_auth_enabled = true`) kept in Key Vault, and the key is also given to the importer and extractor jobs.
- The extractor and MCP identities hold `Storage Table Data Contributor` on the whole account (they write questions, panels, embeddings and progress); narrowing it by role condition was not tried because a wrong condition would stop commits.
- The jobs' scale rules and the MCP app are defined with `azapi` because `azurerm` cannot express identity-based queue scaling.
- The state is local and holds secrets; never commit it and never paste it into notes. Static Web Apps limits API requests to 45 s and needs the Standard plan for the linked backend and custom sign-in.
