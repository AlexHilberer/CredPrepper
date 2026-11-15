# Runbook: backups and recovery

How the question bank and the app's data are backed up, how to check a backup, and how to bring a new instance back. Commands are run from the repository root; `deploy/deploy.sh` needs `az login` and `.env` (see [`deploy/README.md`](../deploy/README.md)). Nothing here has been run against a lost deployment: the steps follow the code, and step 1 below says how to rehearse them.

## What is backed up

| Kind | Content | Made by | Use |
|---|---|---|---|
| Backup archive | One zip `certprepper-<UTC stamp>.zip`: `manifest.json` (row counts, image list), `tables/<name>.parquet` for every table except `imports`, `importitems`, `exports` and the four `mcp*` tables, and `images/<container>/<name>` for the pictures of `media` and `uploads` | `backup_data` (weekly job, the admin Back up now button, `deploy.sh backup`, `deploy.sh snapshot`) | Restoring everything into an empty system: users, progress, flags, attempts, checks, embeddings, questions |
| Bank packages | The question bank only, as v2 packages (`<provider>/<exam>/exam.json`, `images/`, `providers.json`), deterministic | `export_packages` (`deploy.sh bank-export`) | Loading the bank into any instance, or one exam, through the normal import path; readable without the app |

Details of the format are in [`backend/exams/backup/README.md`](../backend/exams/backup/README.md). Every archive is complete in itself; there is no index file, and "the latest backup" is the newest `certprepper-*.zip` in the container listing.

## Where backups live and how long

- Container `backups` of the app's storage account, or of the other account when `backup_storage_account_id` is set or `create_backup_account = true` (a separate GRS account with shared keys off, blob versioning and 30-day soft delete). Terraform output `backup_location` names it. A backup in the main account is lost together with the resource group: use the separate account for that case.
- The weekly job (`backup_enabled`, default true, Saturdays 03:00 UTC) keeps the newest 8 archives (`[backup] keep` in `system.toml`); `deploy.sh up` and `deploy.sh snapshot` add archives of their own, and these count towards the 8.
- The admin Backups tab lists the archives, deletes one, downloads one, and its Back up now button queues a request (queue `backup-requests`) that the queue-triggered job `job-certprepper-backup-request-<suffix>` handles; the result lands in the same container as the weekly ones.
- A lifecycle rule moves archives to Cool after 30 days, Archive after 90 and deletes them after 365 (`backup_cool_after_days`, `backup_archive_after_days`, `backup_delete_after_days`; 0 disables a step; see [`deploy/terraform/README.md`](../deploy/terraform/README.md)).
- Deleting archives is safe, in the admin tab or directly in blob storage: nothing keeps a pointer to them. Main account: deleted blobs are recoverable for 14 days; separate account: 30 days (soft delete) and versions.
- Bank packages are not stored in Azure: `bank-export` writes them to `exam_questions_backup/` on the machine that runs it (git-ignored); copy them somewhere safe yourself.

## Looking into a backup

- See which archives exist: the admin Backups tab, or `az storage blob list --auth-mode login --account-name <account> --container-name backups --prefix certprepper- -o table` (the deployer has Storage Blob Data Reader).
- Open a table without restoring: download the blob, unzip it, then `duckdb -c "select * from 'tables/questions.parquet' limit 10"` (or `pandas.read_parquet`). Embedding vectors come as bytes; a column of mixed values is JSON text.
- Check one completely: `deploy.sh restore-check [stamp]` (below).

## Checking a backup

```
deploy/deploy.sh restore-check            # the newest backup
deploy/deploy.sh restore-check 20261103T020000Z
deploy/deploy.sh snapshot                 # back up now, then verify that backup
```

`restore_data --verify` reads every table file and image completely without writing and exits non-zero on any problem; the job then fails and the command exits non-zero. A failing check means the backup cannot be trusted: fix the cause and run `snapshot` again. `deploy.sh up` takes a snapshot first when a deployment exists (`SKIP_SNAPSHOT=1` skips it, a failed snapshot stops `up`).

## Archive tier

An archive in the Archive tier cannot be read: download and restore fail with "has to be rehydrated first". Rehydrate it, then wait (up to about 15 hours for standard priority) until it is readable:

```
az storage blob set-tier --auth-mode login --account-name <account> --container-name backups --name certprepper-<stamp>.zip --tier Hot
az storage blob show --auth-mode login --account-name <account> --container-name backups --name certprepper-<stamp>.zip --query properties.blobTier   # Hot when done
```

Hot, Cool and Cold blobs are read directly. Archives are not rehydrated by the app or by `deploy.sh`.

## Recovery

### A redeploy restores the newest backup unless you say BANK=...

A redeploy restores the newest backup unless you say `BANK=...`: `deploy.sh redeploy` and `deploy.sh up` on a fresh deployment restore the newest archive into the new instance after the code is deployed, and print that choice first. Set `BANK` to change it:

| `BANK` | Effect |
|---|---|
| `latest` (default) | The newest archive in `backup_location`; says so and skips when none exists |
| `<stamp>` | `certprepper-<stamp>.zip`, such as `20261103T020000Z`; fails with "Backup <stamp> does not exist" when it is gone (a stamp in the Archive tier must be rehydrated first) |
| `packages:<dir>` | Loads the bank packages in `<dir>` from your machine (section 2) |
| `none` | No bank; also the default of `up` on an existing deployment, which keeps its data |

The restore never overwrites: a non-empty system refuses. To restore a named stamp by hand: `deploy.sh restore --backup <stamp>`.

### 1. A new instance in the same subscription after total loss

1. Backup archives must survive: they do only in a separate account or a copy. If the old resource group is gone, find the account (`create_backup_account` or `backup_storage_account_id`).
2. New Terraform state: `terraform -chdir=deploy/terraform workspace new <name>`, copy `terraform.tfvars` and set `backup_storage_account_id` to the backup account's id (this lets the new jobs identity read it, and `restore_data` reads from it by default). Use a new `resource_group_name` if the old group still exists. A new subscription needs its own model quota (see the Gotchas of `deploy/README.md`).
3. `TF_WORKSPACE=<name> deploy/deploy.sh up` (15 to 25 minutes for the apply, then the restore; the snapshot is skipped on a first deployment).
4. Nothing more to do: step 3 already restored the latest backup (`BANK=latest` is the default on a fresh deployment). To restore by hand, run `deploy.sh restore`; it refuses a system that already holds data unless `--overwrite` is passed, and fails when a row count differs from the manifest.
5. Recreate what is not in a backup (section 4), deploy the agents (`deploy.sh agents`, then set `TF_VAR_import_agent_url` and `TF_VAR_verify_agent_url` and `deploy.sh apply`).
6. Smoke test: open the site URL, sign in, check that `/api/health/` answers `"status":"ok"`, open an exam with pictures, answer a question, and compare the exam and question counts with the manifest of the restored archive (`deploy.sh report` and the Admin statistics).

Rehearse this once in a scratch workspace with `scheduled_jobs = false`, and destroy it afterwards.

### 2. Only the bank, into a fresh instance, from packages

1. `deploy.sh up`, then give yourself the blob, queue and table data roles on the account (Terraform does for the deployer).
2. `export STORAGE_ACCOUNT_NAME=<account>`; `cd backend && python manage.py upload_packages ../exam_questions_backup --no-match --auto-approve --max-parallel 3`.
3. The import agent processes one job per package; watch the jobs in the app. Then `deploy.sh embed` fills in the duplicate-search vectors.

Duration and cost are not measured for a full reload. Known figures from [`plans/azure-sql-and-hosted-agents.md`](plans/azure-sql-and-hosted-agents.md): the bank is 30,130 questions in 132 exams; a full load calls the Terra model for pictures, the completeness check and the area stage, at 1000K tokens a minute for the Terra deployment; the picture step alone took about 25 minutes with six parallel jobs. Treat anything beyond that as an estimate, and measure on the first rehearsal. A raw restore needs no model calls, so it is the cheaper and faster path when a backup exists.

### 3. One exam

`cd backend && STORAGE_ACCOUNT_NAME=<account> python manage.py upload_packages ../exam_questions_backup --exam <slug> --replace --auto-approve --no-match`. `--replace` deletes the exam's questions and loads the package again, so progress and flags on deleted questions are lost: export first (`deploy.sh bank-export <dir> --exam <slug>`) if the current state matters, and take a `snapshot`. A raw restore of one exam is not supported; `restore_data --overwrite` replaces everything.

### 4. What is not in a backup

| Missing | How it is recreated |
|---|---|
| Import jobs and items (`imports`, `importitems`) | Gone by design: upload the dump or package again |
| PDF exports (`exports` table and blobs) | Rebuilt on request or by the weekly rebuild; `backup_data --include-exports` can save them |
| MCP OAuth tables | Clients and tokens are reissued when an assistant connects again |
| Foundry model deployments and project | Terraform (`foundry.tf`); mind the quota |
| Hosted agents | `deploy.sh agents`, then the agent URLs into `terraform.tfvars` |
| Entra app registration | Terraform adds the redirect URIs; the registration itself and `ENTRA_*` in `.env` come from `deploy/scripts/entra_redirect.sh` and the Entra portal |
| Key Vault secrets | Terraform creates the secrets from its variables; the Entra client secret comes from `.env` |
| Queues | Terraform creates them empty; unprocessed messages are lost |
| Storage roles of agents and users | Terraform and `deploy.sh agents` grant them; user roles are in the `users` table |
