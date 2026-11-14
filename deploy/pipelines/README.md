# deploy/pipelines

Preparation for the Azure DevOps pipelines (Phase 9 of the plan); nothing here is wired to a project, and nothing has been run.

## Purpose

Holds the pull-request check pipeline as a starting point, and records what a pipeline must know about this deployment.

## Where it fits

`deploy/deploy.sh` is the working deployment path and stays the manual escape hatch; a pipeline would call the same steps. The checks mirror what runs by hand today: `ruff`, the backend suite against Azurite, the frontend tests and build, the README checker, and `terraform fmt` and `validate`.

## Files

| File | Purpose |
|---|---|
| `pr-checks.yml` | Pull-request validation: backend (Azurite service container), frontend, Terraform format and validate. Untested skeleton. |

## What a pipeline needs that does not exist yet

- An Azure DevOps organization and project, with a self-hosted agent pool (the file names a placeholder pool `certprepper-agents`).
- A service connection with workload identity federation and a role that can create role assignments at the resource group.
- Terraform remote state in a storage account outside the workload (`use_azuread_auth = true`, the pipeline identity with blob data access); the state is local today.
- Approvals on the production service connection, and a stage layout (dev, test, prod) if wanted; today there is one deployment (`alh`).
- The exporter tests need the exporter image (TeX tools), so they are not in the skeleton; run them in a job that uses that image.

## Steps a deployment takes today (what `deploy.sh up` and its parts do)

1. Registry first, then image builds (exporter, MCP, maintenance importer) and the Terraform apply.
2. The API zip, then the frontend (the linked `/api` only answers once an app is deployed, so the frontend goes before the health check on a new site).
3. The hosted agents (`deploy.sh agents`): build, create a version through the Foundry REST API, wait until active, grant the agent identity its roles; the deployer needs Foundry Project Manager and the grants can take minutes.

## Gotchas

- A deployment or apply can leave an `AzureWebJobsStorage` connection string with an empty key that silences every queue trigger; `deploy.sh` removes it after each apply and API deploy, and a pipeline must do the same.
- `terraform apply` sometimes fails reading Static Web App settings or secrets; the state is accurate, so `-refresh=false` is the fallback.
- Foundry accepts one change at a time (chained `depends_on`), and role assignments take minutes to take effect.
- Azure SQL is gone: no SQL service container, migrations or point-in-time restore belong in a pipeline; the store is Table Storage, and backups use the backup job.
