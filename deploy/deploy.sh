#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

test -f .env || { echo "Copy .env.example to .env and fill in the ENTRA_* values first" >&2; exit 2; }
set -a; source .env; set +a
for name in ENTRA_TENANT_ID ENTRA_BACKEND_CLIENT_ID ENTRA_BACKEND_CLIENT_SECRET; do
  test -n "${!name:-}" || { echo "$name is not set in .env" >&2; exit 2; }
done
export ARM_SUBSCRIPTION_ID="${ARM_SUBSCRIPTION_ID:-$(az account show --query id -o tsv)}"
export TF_VAR_entra_client_id="$ENTRA_BACKEND_CLIENT_ID"
export TF_VAR_entra_client_secret="$ENTRA_BACKEND_CLIENT_SECRET"
export TF_VAR_entra_tenant_id="$ENTRA_TENANT_ID"
terraform="terraform -chdir=deploy/terraform"
approve="${AUTO_APPROVE:+-auto-approve}"
tag="${IMAGE_TAG:-$(date +%Y%m%d%H%M%S)}"
output() { $terraform output -raw "$1"; }

tmp_dirs=()
trap 'rm -rf "${tmp_dirs[@]}"' EXIT
make_tmp() { TMP="$(mktemp -d)"; tmp_dirs+=("$TMP"); }

up() {
  $terraform init -input=false >/dev/null
  # A first deployment needs the registry before the images, and the images before the apps that run them.
  if ! $terraform state list 2>/dev/null | grep -qx azurerm_container_registry.main; then
    $terraform apply -target=azurerm_container_registry.main $approve
  fi
  local registry; registry="$(output registry_name)"
  build_image "$registry" exporter
  build_image "$registry" extractor
  build_image "$registry" mcp
  build_importer
  TF_VAR_image_tag="$tag" $terraform apply $approve
  prune_images "$registry"
  sql_setup
  static
}

# Creates the database users of the managed identities and applies the migrations; the jobs identity is the SQL admin, so the importer job can do both.
sql_setup() {
  [ "$(output sql_server_name)" != "" ] || return 0
  # The admin group membership and the server's admin take a few minutes to apply, so a failed first try is repeated.
  local attempt
  for attempt in 1 2 3 4; do
    # shellcheck disable=SC2046
    run_manage_command ensure_sql_users $(output sql_users) && break
    [ "$attempt" -lt 4 ] || return 1
    echo "SQL users not created yet (attempt $attempt), waiting 90 seconds" >&2
    sleep 90
  done
  run_manage_command migrate
}

# Uploads only what the image needs: the repository root would also send the question banks (hundreds of MB) with every build.
build_image() {
  local registry="$1" name="$2" context
  make_tmp; context="$TMP"
  mkdir "$context/deploy"
  cp -a backend exporter "$context/"
  cp "deploy/$name.Dockerfile" "$context/deploy/"
  az acr build --registry "$registry" --image "certprepper-$name:$tag" --file "deploy/$name.Dockerfile" "$context"
}

# A Basic registry has no retention policy, so keep only the three newest exporter tags.
prune_images() {
  local old tag_name
  old="$(az acr repository show-tags --name "$1" --repository certprepper-exporter --orderby time_desc --query '[3:]' -o tsv)"
  for tag_name in $old; do
    az acr repository delete --name "$1" --image "certprepper-exporter:$tag_name" --yes
    az acr repository delete --name "$1" --image "certprepper-extractor:$tag_name" --yes || true
    az acr repository delete --name "$1" --image "certprepper-mcp:$tag_name" --yes || true
  done
}

api() {
  local work build_id site attempt poll
  make_tmp; work="$TMP"
  build_id="$(date +%Y%m%d%H%M%S)"
  site="$(output site_url)"
  cp -r backend "$work/backend"
  echo "BUILD_ID = \"$build_id\"" > "$work/backend/exams/build_info.py"
  (cd "$work/backend" && zip -qr "$work/api.zip" . -x '*.pyc' '*/__pycache__/*' 'exams/tests/*')
  # An upload sometimes never goes live; uploading the same package again fixes it, so the live build id decides.
  for attempt in 1 2 3; do
    # The CLI's own follow-up health check needs a host key and can fail even though the package was deployed.
    az functionapp deployment source config-zip --resource-group "$(output resource_group_name)" --name "$(output function_app_name)" --src "$work/api.zip" --build-remote true \
      || echo "The CLI could not confirm the deployment itself; checking the live build next." >&2
    for poll in {1..24}; do
      if curl -fsS "$site/api/health/" | grep -q "\"build\":\"$build_id\""; then
        echo "The Function is running build $build_id."
        return
      fi
      sleep 15
    done
    echo "Build $build_id is not live after attempt $attempt." >&2
  done
  echo "The Function did not switch to build $build_id." >&2
  return 1
}

frontend() {
  npm ci --prefix frontend
  VITE_APPINSIGHTS_CONNECTION_STRING="$(output appinsights_connection_string 2>/dev/null || true)" npm run build --prefix frontend
  sed -i "s/__ENTRA_TENANT_ID__/$ENTRA_TENANT_ID/" frontend/dist/staticwebapp.config.json
  SWA_CLI_DEPLOYMENT_TOKEN="$(output static_web_deployment_token)" frontend/node_modules/.bin/swa deploy frontend/dist --env production
  local url; url="$(output site_url)"
  for attempt in {1..30}; do
    if curl -fsS "$url/" | grep -q '<title>CertPrepper</title>' && curl -fsS "$url/api/health/" | grep -q '"status":"ok"'; then
      echo "Static Web App and Function API are ready: $url"
      return
    fi
    sleep 15
  done
  echo "Static Web App or Function API did not become ready: $url" >&2
  return 1
}

static() { api; frontend; }

# Opens the SQL server to this machine's current public IP (it changes often), for manage commands such as upload_packages run locally.
sql_open() {
  local ip; ip="$(curl -fsS https://api.ipify.org)"
  az sql server firewall-rule create --resource-group "$(output resource_group_name)" --server "$(output sql_server_name)" --name deployer-machine --start-ip-address "$ip" --end-ip-address "$ip" >/dev/null
  echo "SQL server open to $ip; close it with: deploy/deploy.sh sql-close"
}

sql_close() {
  az sql server firewall-rule delete --resource-group "$(output resource_group_name)" --server "$(output sql_server_name)" --name deployer-machine
}

# Builds the import agent image, creates or updates the hosted agent, gives its identity access and prints its Responses URL.
agents() {
  local registry account project base token name=certprepper-import principal client storage foundry url status version n
  registry="$(output registry_name)"
  account="$(output foundry_account_name)"; project="$(output foundry_project_name)"
  base="https://$account.services.ai.azure.com/api/projects/$project"
  make_tmp; local context="$TMP"
  mkdir "$context/deploy"
  cp -a backend agents "$context/"
  cp deploy/agent.Dockerfile "$context/deploy/"
  az acr build --registry "$registry" --image "certprepper-agent:$tag" --file deploy/agent.Dockerfile "$context"
  agent_call() { az rest --resource https://ai.azure.com --url "$base/$2?api-version=v1" --method "$1" "${@:3}"; }
  agent_body() {
    CLIENT="${1:-}" IMAGE="$registry.azurecr.io/certprepper-agent:$tag" ENVIRONMENT="$(output agent_environment)" python3 -c '
import json, os
env = json.loads(os.environ["ENVIRONMENT"])
if os.environ["CLIENT"]:
    env["AZURE_CLIENT_ID"] = os.environ["CLIENT"]
print(json.dumps({"definition": {"kind": "hosted", "container_configuration": {"image": os.environ["IMAGE"]}, "cpu": "1", "memory": "2Gi", "protocol_versions": [{"protocol": "responses", "version": "2.0.0"}], "environment_variables": env}}))'
  }
  if ! agent_call GET "agents/$name" >/dev/null 2>&1; then
    agent_call POST agents --body "$(agent_body | python3 -c 'import json,sys; d=json.load(sys.stdin); d["name"]="'"$name"'"; print(json.dumps(d))')" >/dev/null
  fi
  for n in {1..20}; do
    principal="$(agent_call GET "agents/$name" --query instance_identity.principal_id -o tsv 2>/dev/null || true)"
    [ -n "$principal" ] && [ "$principal" != "None" ] && break
    sleep 15
  done
  test -n "$principal" || { echo "The agent identity did not appear" >&2; return 1; }
  client="$(agent_call GET "agents/$name" --query instance_identity.client_id -o tsv)"
  storage="$(az storage account show --name "$(output storage_account_name)" --query id -o tsv)"
  foundry="$(az cognitiveservices account show --resource-group "$(output resource_group_name)" --name "$account" --query id -o tsv)"
  grant() {
    # A new identity takes a moment to be known to role assignments.
    local attempt
    for attempt in 1 2 3 4 5 6; do
      az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal --role "$1" --scope "$2" >/dev/null && return
      sleep 30
    done
    return 1
  }
  for role in "Storage Blob Data Contributor" "Storage Queue Data Contributor" "Storage Table Data Contributor"; do
    grant "$role" "$storage"
  done
  grant "Cognitive Services OpenAI User" "$foundry"
  run_manage_command ensure_sql_users "id-import-agent:$client:db_datareader,db_datawriter"
  version="$(agent_call POST "agents/$name/versions" --body "$(agent_body "$client")" --query version -o tsv)"
  for n in {1..40}; do
    status="$(agent_call GET "agents/$name/versions/$version" --query status -o tsv 2>/dev/null || true)"
    [ "$status" = "active" ] && break
    [ "$status" = "failed" ] && { echo "The agent version failed" >&2; return 1; }
    sleep 15
  done
  url="$base/agents/$name/endpoint/protocols/openai/responses?api-version=v1"
  echo "Import agent $status. Set TF_VAR_import_runner=agent and TF_VAR_import_agent_url='$url' for the next apply."
}


# The maintenance image runs manage commands in Azure (migrate, ensure_sql_users, report); the question bank is not part of it.
build_importer() {
  local context
  make_tmp; context="$TMP"
  cp -a backend "$context/"
  cp deploy/importer.Dockerfile "$context/Dockerfile"
  az acr build --registry "$(output registry_name)" --image certprepper-importer:import --file "$context/Dockerfile" "$context"
}

run_import_job() {
  local group job execution state waited=0
  group="$(output resource_group_name)"
  job="$(output importer_job_name)"
  execution="$(az containerapp job start --resource-group "$group" --name "$job" "$@" --query name -o tsv)"
  test -n "$execution" || { echo "The import job did not return an execution name" >&2; exit 1; }
  while :; do
    state="$(az containerapp job execution show --resource-group "$group" --name "$job" --job-execution-name "$execution" --query properties.status -o tsv)"
    case "$state" in
      Succeeded) echo "Job completed: $execution"; break ;;
      Failed|Stopped|Degraded) echo "Job $state: $execution" >&2; exit 1 ;;
      *) sleep 15; waited=$((waited + 15)) ;;
    esac
    if [ "$waited" -ge 7200 ]; then echo "Job $execution did not finish within two hours" >&2; exit 1; fi
  done
}

# Runs a manage.py command in the importer image; an override needs the image and replaces the job's environment, so both are passed on.
run_manage_command() {
  local group job image env
  group="$(output resource_group_name)"
  job="$(output importer_job_name)"
  image="$(az containerapp job show --resource-group "$group" --name "$job" --query 'properties.template.containers[0].image' -o tsv)"
  env="$(az containerapp job show --resource-group "$group" --name "$job" --query "properties.template.containers[0].env[].join('=', [name, secretRef && join('', ['secretref:', secretRef]) || value])" -o tsv | tr '\n' ' ')"
  # shellcheck disable=SC2086
  # Workaround: az passes no argument that starts with a dash, so the flags travel in MANAGE_ARGS to run_manage.sh. See deploy/README.md
  run_import_job --container-name importer --image "$image" --env-vars $env "MANAGE_ARGS=$*" --command sh --args run_manage.sh
}

case "${1:-}" in
  plan) : "${IMAGE_TAG:?set IMAGE_TAG to the tag of the images already in the registry}"; $terraform init -input=false >/dev/null && TF_VAR_image_tag="$tag" $terraform plan ;;
  up) up ;;
  apply) : "${IMAGE_TAG:?set IMAGE_TAG to the tag of the images already in the registry}"; TF_VAR_image_tag="$tag" $terraform apply $approve ;;
  api) api ;;
  frontend) frontend ;;
  static) static ;;
  sql) sql_setup ;;
  agents) agents ;;
  sql-open) sql_open ;;
  sql-close) sql_close ;;
  report) run_manage_command report_exports ;;
  embed) build_importer; run_manage_command embed_questions "${@:2}" ;;
  backup) build_importer; run_manage_command backup_data "${@:2}" ;;
  restore) build_importer; run_manage_command restore_data "${@:2}" ;;
  redeploy) up; run_manage_command restore_data "${@:2}" ;;
  similar) build_importer; run_manage_command similar_report "${@:2}" ;;
  images) build_importer; run_manage_command convert_images "${@:2}" ;;
  archive) build_importer; run_manage_command archive_pdfs ;;
  all) up && echo "Open $(output site_url) and sign in with Entra ID; load the questions with manage.py upload_packages (see deploy/README.md)" ;;
  destroy) $terraform destroy $approve ;;
  *) echo "usage: $0 plan|up|apply|api|frontend|static|sql|sql-open|sql-close|agents|report|embed|similar|images|archive|backup|restore|redeploy|images|archive|all|destroy" >&2; exit 2 ;;
esac
